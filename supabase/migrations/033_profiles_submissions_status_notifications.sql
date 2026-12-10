-- Code Axe 033: Codeforces-style profile activity, private manual uploads,
-- submission history/detail pages, public status feed, and live notifications.
-- Run after migration 032. Additive; does not delete existing submissions or profiles.
begin;

-- Keep user-submitted source files in a private bucket. Never expose a public URL.
alter table public.problem_submissions
  add column if not exists storage_file_name text,
  add column if not exists storage_mime_type text,
  add column if not exists storage_size_bytes bigint;

do $$
begin
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.problem_submissions'::regclass
      and conname = 'problem_submissions_storage_size_limit'
  ) then
    alter table public.problem_submissions
      add constraint problem_submissions_storage_size_limit
      check (storage_size_bytes is null or storage_size_bytes between 0 and 10485760);
  end if;
end;
$$;

insert into storage.buckets(id, name, public, file_size_limit, allowed_mime_types)
values (
  'problem-submissions',
  'problem-submissions',
  false,
  10485760,
  array[
    'text/plain','text/x-c','text/x-csrc','text/x-c++','text/x-c++src',
    'text/x-python','application/x-python-code','text/x-java-source','text/x-java',
    'text/javascript','application/javascript','text/typescript','text/x-go','text/x-rust','text/x-rustsrc',
    'application/pdf','application/zip','application/x-zip','application/x-zip-compressed',
    'application/octet-stream','application/json','text/csv','text/markdown',
    'application/msword','application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/vnd.ms-excel','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'image/png','image/jpeg','image/webp'
  ]::text[]
)
on conflict (id) do update
set public = false,
    file_size_limit = 10485760,
    allowed_mime_types = excluded.allowed_mime_types;

-- Users may upload only into their own UID folder. They cannot read files directly
-- unless a matching submission row grants owner/author/admin access below.
drop policy if exists problem_submissions_upload_owner on storage.objects;
create policy problem_submissions_upload_owner
on storage.objects for insert to authenticated
with check (
  bucket_id = 'problem-submissions'
  and (storage.foldername(name))[1] = (select auth.uid())::text
);

drop policy if exists problem_submissions_read_owner_or_setter on storage.objects;
create policy problem_submissions_read_owner_or_setter
on storage.objects for select to authenticated
using (
  bucket_id = 'problem-submissions'
  and exists (
    select 1
    from public.problem_submissions s
    join public.problems p on p.id = s.problem_id
    where s.storage_path = name
      and (
        s.user_id = (select auth.uid())
        or p.created_by = (select auth.uid())
        or coalesce((select public.is_admin()), false)
      )
  )
);

drop policy if exists problem_submissions_cleanup_unattached on storage.objects;
create policy problem_submissions_cleanup_unattached
on storage.objects for delete to authenticated
using (
  bucket_id = 'problem-submissions'
  and (storage.foldername(name))[1] = (select auth.uid())::text
  and not exists (
    select 1 from public.problem_submissions s where s.storage_path = name
  )
);

-- Activity statistics: count unique accepted problems, not repeated accepted resubmissions.
create or replace function public.get_public_profile_problem_stats(p_username text)
returns table (solved_count bigint, attempt_count bigint)
language sql
stable
security definer
set search_path = ''
as $$
  with target as (
    select p.id
    from public.profiles p
    where pg_catalog.lower(p.username) = pg_catalog.lower(pg_catalog.btrim(pg_catalog.regexp_replace(coalesce(p_username, ''), '^@', '')))
      and (p.profile_visibility is true or p.id = (select auth.uid()))
  )
  select
    (select pg_catalog.count(distinct s.problem_id)
     from public.problem_submissions s
     join public.problems pr on pr.id = s.problem_id
     join target t on t.id = s.user_id
     where s.attempt_mode in ('practice', 'contest', 'virtual')
       and s.verdict = 'accepted'
       and pr.status = 'published'
       and pr.visibility = 'public'),
    (select pg_catalog.count(*)
     from public.problem_submissions s
     join public.problems pr on pr.id = s.problem_id
     join target t on t.id = s.user_id
     where s.attempt_mode in ('practice', 'contest', 'virtual')
       and pr.status = 'published'
       and pr.visibility = 'public');
$$;
revoke all on function public.get_public_profile_problem_stats(text) from public;
grant execute on function public.get_public_profile_problem_stats(text) to anon, authenticated;

create or replace function public.get_public_profile_tag_stats(p_username text)
returns table (tag_id uuid, tag_name text, solved_count bigint)
language sql
stable
security definer
set search_path = ''
as $$
  with target as (
    select p.id
    from public.profiles p
    where pg_catalog.lower(p.username) = pg_catalog.lower(pg_catalog.btrim(pg_catalog.regexp_replace(coalesce(p_username, ''), '^@', '')))
      and (p.profile_visibility is true or p.id = (select auth.uid()))
  ), solved as (
    select distinct s.problem_id
    from public.problem_submissions s
    join public.problems p on p.id = s.problem_id
    join target t on t.id = s.user_id
    where s.attempt_mode in ('practice', 'contest', 'virtual')
      and s.verdict = 'accepted'
      and p.status = 'published'
      and p.visibility = 'public'
  )
  select t.id, t.name, pg_catalog.count(distinct l.problem_id)
  from solved s
  join public.problem_tag_links l on l.problem_id = s.problem_id
  join public.problem_tags t on t.id = l.tag_id
  group by t.id, t.name
  order by pg_catalog.count(distinct l.problem_id) desc, t.name;
$$;
revoke all on function public.get_public_profile_tag_stats(text) from public;
grant execute on function public.get_public_profile_tag_stats(text) to anon, authenticated;

create or replace function public.get_public_profile_activity(p_username text, p_days integer default 365)
returns table (activity_date date, solved_count integer)
language sql
stable
security definer
set search_path = ''
as $$
  with target as (
    select p.id
    from public.profiles p
    where pg_catalog.lower(p.username) = pg_catalog.lower(pg_catalog.btrim(pg_catalog.regexp_replace(coalesce(p_username, ''), '^@', '')))
      and (p.profile_visibility is true or p.id = (select auth.uid()))
  ), first_solves as (
    select distinct on (s.problem_id)
      s.problem_id,
      (s.submitted_at at time zone 'UTC')::date as activity_date
    from public.problem_submissions s
    join public.problems p on p.id = s.problem_id
    join target t on t.id = s.user_id
    where s.attempt_mode in ('practice', 'contest', 'virtual')
      and s.verdict = 'accepted'
      and p.status = 'published'
      and p.visibility = 'public'
    order by s.problem_id, s.submitted_at asc
  )
  select fs.activity_date, pg_catalog.count(*)::integer
  from first_solves fs
  where fs.activity_date >= ((pg_catalog.now() at time zone 'UTC')::date - greatest(1, least(coalesce(p_days, 365), 730)))
  group by fs.activity_date
  order by fs.activity_date;
$$;
revoke all on function public.get_public_profile_activity(text, integer) from public;
grant execute on function public.get_public_profile_activity(text, integer) to anon, authenticated;

-- File submissions are accepted only for manual/hybrid code and file-upload questions.
create or replace function public.submit_problem_file(
  p_problem_id uuid,
  p_storage_path text,
  p_file_name text,
  p_mime_type text,
  p_byte_size bigint
)
returns table (
  submission_id uuid,
  status text,
  verdict text,
  score numeric,
  max_score numeric,
  submitted_at timestamptz
)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_problem public.problems%rowtype;
  v_recent_count integer;
  v_daily_count integer;
  v_id uuid;
  v_actual_size bigint;
begin
  if v_uid is null then raise exception 'برای ارسال فایل ابتدا وارد حساب کاربری شوید.'; end if;
  if p_problem_id is null or p_storage_path is null or p_file_name is null then
    raise exception 'اطلاعات فایل ارسالی کامل نیست.';
  end if;
  if pg_catalog.char_length(p_file_name) < 1 or pg_catalog.char_length(p_file_name) > 255
     or p_byte_size is null or p_byte_size < 1 or p_byte_size > 10485760 then
    raise exception 'فایل باید نام معتبر و حجم حداکثر ۱۰ مگابایت داشته باشد.';
  end if;
  if (pg_catalog.split_part(p_storage_path, '/', 1) <> v_uid::text)
     or p_storage_path ~ '(^|/)\.\.(/|$)' or p_storage_path like '%//%' then
    raise exception 'مسیر فایل متعلق به حساب شما نیست.';
  end if;

  select * into v_problem
  from public.problems p
  where p.id = p_problem_id and p.status = 'published' and p.visibility = 'public';
  if not found then raise exception 'مسئله پیدا نشد یا منتشر نشده است.'; end if;
  if v_problem.answer_type not in ('code', 'file_upload')
     or v_problem.grading_mode not in ('manual', 'hybrid') then
    raise exception 'ارسال فایل فقط برای مسئله‌های کدنویسی یا فایل‌محور با تصحیح دستی/ترکیبی فعال است.';
  end if;

  select case when coalesce(o.metadata ->> 'size', '') ~ '^[0-9]+$' then (o.metadata ->> 'size')::bigint else null end into v_actual_size
  from storage.objects o
  where o.bucket_id = 'problem-submissions' and o.name = p_storage_path;
  if not found then raise exception 'فایل ابتدا باید در فضای خصوصی ارسال‌ها بارگذاری شود.'; end if;
  if v_actual_size is not null and v_actual_size <> p_byte_size then
    raise exception 'حجم فایل با اطلاعات ذخیره‌شده مطابقت ندارد.';
  end if;

  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(v_uid::text || ':' || p_problem_id::text, 0)
  );
  select
    pg_catalog.count(*) filter (where s.submitted_at >= pg_catalog.now() - interval '1 hour')::integer,
    pg_catalog.count(*)::integer
  into v_recent_count, v_daily_count
  from public.problem_submissions s
  where s.problem_id = p_problem_id and s.user_id = v_uid
    and s.attempt_mode = 'practice'
    and s.submitted_at >= pg_catalog.now() - interval '24 hours';
  if v_recent_count >= 15 then raise exception 'حداکثر ۱۵ ارسال در هر ساعت مجاز است.'; end if;
  if v_daily_count >= 80 then raise exception 'سهمیه روزانه ارسال این مسئله به پایان رسیده است.'; end if;

  insert into public.problem_submissions(
    problem_id, user_id, attempt_mode, answer_type, storage_path,
    storage_file_name, storage_mime_type, storage_size_bytes,
    judge_provider, status, verdict, score, max_score, feedback
  ) values (
    p_problem_id, v_uid, 'practice', v_problem.answer_type, p_storage_path,
    pg_catalog.left(pg_catalog.btrim(p_file_name), 255),
    nullif(pg_catalog.left(coalesce(p_mime_type, ''), 120), ''),
    p_byte_size, 'builtin', 'needs_review', 'pending', 0,
    v_problem.default_points, 'فایل ارسال شد و در صف بررسی طراح قرار گرفت.'
  ) returning id, problem_submissions.submitted_at into v_id, submitted_at;

  submission_id := v_id;
  status := 'needs_review';
  verdict := 'pending';
  score := 0;
  max_score := v_problem.default_points;
  return next;
end;
$$;
revoke all on function public.submit_problem_file(uuid, text, text, text, bigint) from public, anon;
grant execute on function public.submit_problem_file(uuid, text, text, text, bigint) to authenticated;

-- Replace the owner history function with a richer but still owner-only projection.
drop function if exists public.get_my_problem_submissions(uuid);
create function public.get_my_problem_submissions(p_problem_id uuid default null)
returns table (
  id uuid,
  problem_id uuid,
  problem_title text,
  problem_slug text,
  answer_type text,
  answer_text text,
  answer_data jsonb,
  storage_path text,
  storage_file_name text,
  storage_mime_type text,
  storage_size_bytes bigint,
  status text,
  verdict text,
  score numeric,
  max_score numeric,
  feedback text,
  submitted_at timestamptz
)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare v_uid uuid := (select auth.uid());
begin
  if v_uid is null then raise exception 'برای مشاهده تاریخچه ارسال‌ها ابتدا وارد حساب کاربری شوید.'; end if;
  return query
  select s.id, s.problem_id, p.title, p.slug, s.answer_type, s.answer_text, s.answer_data,
    s.storage_path, s.storage_file_name, s.storage_mime_type, s.storage_size_bytes,
    s.status, s.verdict, s.score, s.max_score, s.feedback, s.submitted_at
  from public.problem_submissions s
  join public.problems p on p.id = s.problem_id
  where s.user_id = v_uid and (p_problem_id is null or s.problem_id = p_problem_id)
  order by s.submitted_at desc
  limit 300;
end;
$$;
revoke all on function public.get_my_problem_submissions(uuid) from public, anon;
grant execute on function public.get_my_problem_submissions(uuid) to authenticated;

create or replace function public.get_my_problem_submission_detail(p_submission_id uuid)
returns table (
  id uuid,
  problem_id uuid,
  problem_title text,
  problem_slug text,
  answer_type text,
  answer_text text,
  answer_data jsonb,
  storage_path text,
  storage_file_name text,
  storage_mime_type text,
  storage_size_bytes bigint,
  status text,
  verdict text,
  score numeric,
  max_score numeric,
  feedback text,
  submitted_at timestamptz,
  is_owner boolean
)
language sql
stable
security definer
set search_path = ''
as $$
  select s.id, s.problem_id, p.title, p.slug, s.answer_type, s.answer_text, s.answer_data,
    s.storage_path, s.storage_file_name, s.storage_mime_type, s.storage_size_bytes,
    s.status, s.verdict, s.score, s.max_score, s.feedback, s.submitted_at, true
  from public.problem_submissions s
  join public.problems p on p.id = s.problem_id
  where s.id = p_submission_id and s.user_id = (select auth.uid());
$$;
revoke all on function public.get_my_problem_submission_detail(uuid) from public, anon;
grant execute on function public.get_my_problem_submission_detail(uuid) to authenticated;

-- Public status pages expose metadata only: no answer text, file path, storage key, or private feedback.
create or replace function public.get_public_submission_status(p_limit integer default 100)
returns table (
  submission_id uuid,
  username text,
  display_name text,
  problem_title text,
  problem_slug text,
  submitted_at timestamptz,
  answer_type text,
  status text,
  verdict text,
  score numeric,
  max_score numeric
)
language sql
stable
security definer
set search_path = ''
as $$
  select s.id, pr.username, coalesce(nullif(pg_catalog.btrim(pr.full_name), ''), pr.username),
    p.title, p.slug, s.submitted_at, s.answer_type, s.status, s.verdict, s.score, s.max_score
  from public.problem_submissions s
  join public.problems p on p.id = s.problem_id
  join public.profiles pr on pr.id = s.user_id
  where s.attempt_mode in ('practice', 'contest', 'virtual')
    and p.status = 'published' and p.visibility = 'public'
    and pr.profile_visibility is true
  order by s.submitted_at desc, s.id desc
  limit greatest(1, least(coalesce(p_limit, 100), 200));
$$;
revoke all on function public.get_public_submission_status(integer) from public;
grant execute on function public.get_public_submission_status(integer) to anon, authenticated;

create or replace function public.get_public_problem_submission(p_submission_id uuid)
returns table (
  submission_id uuid,
  username text,
  display_name text,
  problem_id uuid,
  problem_title text,
  problem_slug text,
  submitted_at timestamptz,
  answer_type text,
  status text,
  verdict text,
  score numeric,
  max_score numeric
)
language sql
stable
security definer
set search_path = ''
as $$
  select s.id, pr.username, coalesce(nullif(pg_catalog.btrim(pr.full_name), ''), pr.username),
    p.id, p.title, p.slug, s.submitted_at, s.answer_type, s.status, s.verdict, s.score, s.max_score
  from public.problem_submissions s
  join public.problems p on p.id = s.problem_id
  join public.profiles pr on pr.id = s.user_id
  where s.id = p_submission_id
    and s.attempt_mode in ('practice', 'contest', 'virtual')
    and p.status = 'published' and p.visibility = 'public'
    and pr.profile_visibility is true;
$$;
revoke all on function public.get_public_problem_submission(uuid) from public;
grant execute on function public.get_public_problem_submission(uuid) to anon, authenticated;

-- This function is intentionally narrower than the review queue: only the problem author/admin
-- can request a private Storage key for an attached submission file.
create or replace function public.get_problem_submission_file(p_submission_id uuid)
returns table (storage_path text, file_name text, mime_type text, byte_size bigint)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare v_uid uuid := (select auth.uid());
begin
  if v_uid is null then raise exception 'ابتدا وارد حساب کاربری شوید.'; end if;
  return query
  select s.storage_path, s.storage_file_name, s.storage_mime_type, s.storage_size_bytes
  from public.problem_submissions s
  join public.problems p on p.id = s.problem_id
  where s.id = p_submission_id
    and s.storage_path is not null
    and (p.created_by = v_uid or coalesce((select public.is_admin()), false));
  if not found then raise exception 'فایل وجود ندارد یا اجازهٔ مشاهدهٔ آن را ندارید.'; end if;
end;
$$;
revoke all on function public.get_problem_submission_file(uuid) from public, anon;
grant execute on function public.get_problem_submission_file(uuid) to authenticated;

-- Notifications: a manual submission notifies its setter; a final grade notifies the submitter.
alter table public.user_notifications
  drop constraint if exists user_notifications_notification_type_check;
alter table public.user_notifications
  add constraint user_notifications_notification_type_check
  check (notification_type in (
    'team_invitation','blog_comment','new_follower','report_update',
    'problem_submission','submission_graded'
  ));

create or replace function public.notify_problem_submission_created()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare v_owner uuid; v_problem_title text;
begin
  if new.status <> 'needs_review' then return new; end if;
  select p.created_by, p.title into v_owner, v_problem_title
  from public.problems p where p.id = new.problem_id;
  if v_owner is null or v_owner = new.user_id then return new; end if;
  insert into public.user_notifications(user_id, actor_id, notification_type, title, body, target_url, entity_type, entity_id)
  values (v_owner, new.user_id, 'problem_submission', 'ارسال جدید برای بررسی',
    'یک پاسخ برای مسئلهٔ «' || coalesce(v_problem_title, 'مسئله') || '» ارسال شده است.',
    '/problem-reviews', 'submission', new.id);
  return new;
end;
$$;
revoke all on function public.notify_problem_submission_created() from public, anon, authenticated;
drop trigger if exists problem_submission_created_notification on public.problem_submissions;
create trigger problem_submission_created_notification
after insert on public.problem_submissions
for each row execute function public.notify_problem_submission_created();

create or replace function public.notify_problem_submission_graded()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare v_problem_title text;
begin
  if new.status <> 'finished' or old.status = 'finished'
     or new.verdict not in ('accepted','wrong_answer','partial','time_limit','memory_limit','runtime_error','compilation_error') then
    return new;
  end if;
  select p.title into v_problem_title from public.problems p where p.id = new.problem_id;
  insert into public.user_notifications(user_id, actor_id, notification_type, title, body, target_url, entity_type, entity_id)
  values (new.user_id, null, 'submission_graded', 'نتیجهٔ ارسال شما آماده شد',
    'نتیجهٔ مسئلهٔ «' || coalesce(v_problem_title, 'مسئله') || '» ثبت شد: ' || coalesce(new.verdict, 'نامشخص'),
    '/submissions/' || new.id::text, 'submission', new.id);
  return new;
end;
$$;
revoke all on function public.notify_problem_submission_graded() from public, anon, authenticated;
drop trigger if exists problem_submission_graded_notification on public.problem_submissions;
create trigger problem_submission_graded_notification
after update of status, verdict on public.problem_submissions
for each row execute function public.notify_problem_submission_graded();

-- Enable realtime delivery for the user's own notification feed where the publication exists.
do $$
begin
  if exists (select 1 from pg_catalog.pg_publication where pubname = 'supabase_realtime')
     and not exists (
       select 1 from pg_catalog.pg_publication_tables
       where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'user_notifications'
     ) then
    alter publication supabase_realtime add table public.user_notifications;
  end if;
end;
$$;

notify pgrst, 'reload schema';
commit;
