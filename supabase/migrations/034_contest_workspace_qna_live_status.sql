-- 034: contest operations workspace data, clarification Q&A, live standings,
-- and a unified personal/public activity stream for contest and problem submissions.
begin;

-- Give contest submissions a stable UUID so one submissions page can link to
-- both practice/problem submissions and numeric contest submissions.
alter table public.exam_submissions
  add column if not exists id uuid default gen_random_uuid();
update public.exam_submissions set id = gen_random_uuid() where id is null;
alter table public.exam_submissions alter column id set not null;
create unique index if not exists exam_submissions_id_uidx on public.exam_submissions(id);

-- Private participant-to-organizer clarifications. A NULL question_number means
-- the question is about the contest in general.
create table if not exists public.exam_clarifications (
  id uuid primary key default gen_random_uuid(),
  exam_id uuid not null references public.exams(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  question_number integer,
  message text not null check (char_length(btrim(message)) between 3 and 2000),
  answer text,
  answered_by uuid references auth.users(id) on delete set null,
  answered_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint exam_clarifications_answer_pair check (
    (answer is null and answered_by is null and answered_at is null)
    or
    (answer is not null and answered_by is not null and answered_at is not null)
  )
);
create index if not exists exam_clarifications_exam_recent_idx
  on public.exam_clarifications(exam_id, created_at desc);
create index if not exists exam_clarifications_user_recent_idx
  on public.exam_clarifications(user_id, exam_id, created_at desc);
alter table public.exam_clarifications enable row level security;
revoke all on public.exam_clarifications from public, anon, authenticated;
grant select, insert, update on public.exam_clarifications to authenticated;

-- RPC-only access keeps messages private and makes role/registration checks atomic.
create or replace function public.ask_exam_clarification(
  p_exam_id uuid,
  p_question_number integer,
  p_message text
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_exam public.exams%rowtype;
  v_team_id uuid;
  v_id uuid;
  v_recent_count integer;
begin
  if v_uid is null then raise exception 'برای پرسیدن سؤال ابتدا وارد حساب کاربری شوید.'; end if;
  if p_exam_id is null or char_length(btrim(coalesce(p_message, ''))) not between 3 and 2000 then
    raise exception 'متن سؤال باید بین ۳ تا ۲۰۰۰ نویسه باشد.';
  end if;
  select * into v_exam from public.exams e where e.id = p_exam_id and e.is_published is true;
  if not found then raise exception 'مسابقه پیدا نشد یا منتشر نشده است.'; end if;
  if now() < v_exam.starts_at or now() >= coalesce(
    v_exam.end_at_override,
    v_exam.starts_at + make_interval(mins => v_exam.duration_minutes)
  ) then
    raise exception 'ارسال پرسش فقط در زمان برگزاری مسابقه فعال است.';
  end if;

  if p_question_number is not null and not exists (
    select 1 from public.exam_questions q
    where q.exam_id = p_exam_id and q.question_number = p_question_number
  ) then
    raise exception 'سؤال انتخاب‌شده در این مسابقه وجود ندارد.';
  end if;

  select etr.team_id into v_team_id
  from public.exam_team_registrations etr
  join public.team_members tm on tm.team_id = etr.team_id
  where etr.exam_id = p_exam_id and tm.user_id = v_uid
  limit 1;

  if v_team_id is null and not exists (
    select 1 from public.exam_registrations er
    where er.exam_id = p_exam_id and er.user_id = v_uid
  ) and not exists (
    select 1 from public.exam_attempts a
    where a.exam_id = p_exam_id and a.user_id = v_uid
  ) then
    raise exception 'برای پرسیدن سؤال باید در مسابقه ثبت‌نام کرده باشید.';
  end if;

  perform pg_advisory_xact_lock(hashtextextended(v_uid::text || ':' || p_exam_id::text || ':clarification', 0));
  select count(*)::integer into v_recent_count
  from public.exam_clarifications c
  where c.exam_id = p_exam_id and c.user_id = v_uid
    and c.created_at >= now() - interval '24 hours';
  if v_recent_count >= 20 then raise exception 'سهمیه پرسش روزانه شما به پایان رسیده است.'; end if;

  insert into public.exam_clarifications(exam_id, user_id, question_number, message)
  values (p_exam_id, v_uid, p_question_number, btrim(p_message))
  returning id into v_id;
  return v_id;
end;
$$;
revoke all on function public.ask_exam_clarification(uuid, integer, text) from public, anon;
grant execute on function public.ask_exam_clarification(uuid, integer, text) to authenticated;

create or replace function public.get_my_exam_clarifications(p_exam_id uuid)
returns table (
  id uuid,
  question_number integer,
  message text,
  answer text,
  answered_at timestamptz,
  created_at timestamptz,
  updated_at timestamptz
)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare v_uid uuid := (select auth.uid());
begin
  if v_uid is null then raise exception 'ابتدا وارد حساب کاربری شوید.'; end if;
  return query
  select c.id, c.question_number, c.message, c.answer, c.answered_at, c.created_at, c.updated_at
  from public.exam_clarifications c
  where c.exam_id = p_exam_id and c.user_id = v_uid
  order by c.created_at desc;
end;
$$;
revoke all on function public.get_my_exam_clarifications(uuid) from public, anon;
grant execute on function public.get_my_exam_clarifications(uuid) to authenticated;

create or replace function public.get_exam_clarifications_for_manager(p_exam_id uuid)
returns table (
  id uuid,
  username text,
  display_name text,
  question_number integer,
  message text,
  answer text,
  answered_at timestamptz,
  created_at timestamptz
)
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  if not (select public.can_manage_exam(p_exam_id)) then
    raise exception 'اجازه مشاهده پرسش‌های این مسابقه را ندارید.';
  end if;
  return query
  select c.id, coalesce(p.username, ''), coalesce(nullif(btrim(p.full_name), ''), p.username, 'شرکت‌کننده'),
    c.question_number, c.message, c.answer, c.answered_at, c.created_at
  from public.exam_clarifications c
  join public.profiles p on p.id = c.user_id
  where c.exam_id = p_exam_id
  order by (c.answered_at is null) desc, c.created_at desc;
end;
$$;
revoke all on function public.get_exam_clarifications_for_manager(uuid) from public, anon;
grant execute on function public.get_exam_clarifications_for_manager(uuid) to authenticated;

create or replace function public.answer_exam_clarification(p_clarification_id uuid, p_answer text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_exam_id uuid;
begin
  if v_uid is null then raise exception 'ابتدا وارد حساب کاربری شوید.'; end if;
  if char_length(btrim(coalesce(p_answer, ''))) not between 1 and 2000 then
    raise exception 'پاسخ باید بین ۱ تا ۲۰۰۰ نویسه باشد.';
  end if;
  select exam_id into v_exam_id
  from public.exam_clarifications
  where id = p_clarification_id
  for update;
  if v_exam_id is null then raise exception 'پرسش پیدا نشد.'; end if;
  if not (select public.can_manage_exam(v_exam_id)) then
    raise exception 'فقط طراح همان مسابقه یا مدیر می‌تواند پاسخ دهد.';
  end if;
  update public.exam_clarifications
  set answer = btrim(p_answer), answered_by = v_uid,
      answered_at = now(), updated_at = now()
  where id = p_clarification_id;
end;
$$;
revoke all on function public.answer_exam_clarification(uuid, text) from public, anon;
grant execute on function public.answer_exam_clarification(uuid, text) to authenticated;

-- Notify both organizers and participants about clarification activity.
alter table public.user_notifications
  drop constraint if exists user_notifications_notification_type_check;
alter table public.user_notifications
  add constraint user_notifications_notification_type_check
  check (notification_type in (
    'team_invitation','blog_comment','new_follower','report_update',
    'problem_submission','submission_graded',
    'exam_clarification','exam_clarification_answer'
  ));

create or replace function public.notify_exam_clarification_created()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_title text;
  v_number bigint;
  v_question_label text;
begin
  select e.title, e.contest_number into v_title, v_number
  from public.exams e where e.id = new.exam_id;
  v_question_label := case when new.question_number is null then 'سؤال کلی مسابقه'
                            else 'سؤال ' || new.question_number::text end;

  insert into public.user_notifications(user_id, actor_id, notification_type, title, body, target_url, entity_type, entity_id)
  select distinct p.id, new.user_id, 'exam_clarification',
    'پرسش جدید در مسابقه',
    'دربارهٔ «' || coalesce(v_title, 'مسابقه') || '» — ' || v_question_label || ' پرسش جدیدی ثبت شده است.',
    '/contests/' || coalesce(v_number::text, new.exam_id::text) || '/manage?tab=clarifications',
    'exam_clarification', new.id
  from public.profiles p
  where p.role = 'admin'
     or (p.id = (select e.created_by from public.exams e where e.id = new.exam_id));

  return new;
end;
$$;
revoke all on function public.notify_exam_clarification_created() from public, anon, authenticated;
drop trigger if exists exam_clarification_created_notification on public.exam_clarifications;
create trigger exam_clarification_created_notification
after insert on public.exam_clarifications
for each row execute function public.notify_exam_clarification_created();

create or replace function public.notify_exam_clarification_answered()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare v_title text; v_number bigint;
begin
  if new.answer is null or new.answer is not distinct from old.answer then return new; end if;
  select e.title, e.contest_number into v_title, v_number
  from public.exams e where e.id = new.exam_id;
  insert into public.user_notifications(user_id, actor_id, notification_type, title, body, target_url, entity_type, entity_id)
  values (
    new.user_id, new.answered_by, 'exam_clarification_answer',
    'پاسخ پرسش مسابقه آماده است',
    'طراح به پرسش شما دربارهٔ «' || coalesce(v_title, 'مسابقه') || '» پاسخ داد.',
    '/contests/' || coalesce(v_number::text, new.exam_id::text) || '?tab=clarifications',
    'exam_clarification', new.id
  );
  return new;
end;
$$;
revoke all on function public.notify_exam_clarification_answered() from public, anon, authenticated;
drop trigger if exists exam_clarification_answered_notification on public.exam_clarifications;
create trigger exam_clarification_answered_notification
after update of answer on public.exam_clarifications
for each row execute function public.notify_exam_clarification_answered();

-- Live standings are available only during submission-format contests; other
-- contest formats keep their existing end-of-contest result-release policy.
create or replace function public.get_live_exam_leaderboard(p_exam_id uuid)
returns table (
  rank bigint,
  display_name text,
  team_name text,
  score numeric,
  max_score numeric,
  correct_count integer,
  wrong_count integer,
  question_count integer,
  is_team boolean
)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_starts_at timestamptz;
  v_end_at timestamptz;
  v_answer_mode text;
  v_team_id uuid;
begin
  select e.starts_at,
    coalesce(e.end_at_override, e.starts_at + make_interval(mins => e.duration_minutes)),
    e.answer_mode
  into v_starts_at, v_end_at, v_answer_mode
  from public.exams e
  where e.id = p_exam_id and e.is_published is true;
  if not found then raise exception 'مسابقه پیدا نشد یا منتشر نشده است.'; end if;
  if v_answer_mode <> 'submission' then
    raise exception 'جدول زنده فقط برای مسابقه‌های قالب ارسالی فعال است.';
  end if;
  if v_uid is null then raise exception 'برای مشاهده جدول زنده وارد حساب کاربری شوید.'; end if;
  if not (select public.can_manage_exam(p_exam_id)) then
    if now() < v_starts_at or now() >= v_end_at then
      raise exception 'جدول زنده فقط در زمان برگزاری مسابقه در دسترس است.';
    end if;
    select etr.team_id into v_team_id
    from public.exam_team_registrations etr
    join public.team_members tm on tm.team_id = etr.team_id
    where etr.exam_id = p_exam_id and tm.user_id = v_uid
    limit 1;
    if v_team_id is null and not exists (
      select 1 from public.exam_registrations er where er.exam_id = p_exam_id and er.user_id = v_uid
    ) then
      raise exception 'برای مشاهده جدول زنده باید در مسابقه ثبت‌نام کرده باشید.';
    end if;
  end if;

  return query
  with participants as (
    select er.user_id, null::uuid as team_id
    from public.exam_registrations er where er.exam_id = p_exam_id
    union
    select a.user_id, null::uuid as team_id
    from public.exam_attempts a
    where a.exam_id = p_exam_id and a.team_id is null
    union
    select t.captain_id as user_id, etr.team_id
    from public.exam_team_registrations etr
    join public.teams t on t.id = etr.team_id
    where etr.exam_id = p_exam_id
  ), scored as (
    select
      case when p.team_id is not null then t.name
           else coalesce(nullif(btrim(pr.full_name), ''), nullif(pr.username, ''), 'شرکت‌کننده') end as display_name,
      case when p.team_id is not null then t.name else null end as team_name,
      coalesce(sum(case when a.answer = k.correct_answer then q.points else 0 end), 0) as score,
      coalesce(sum(q.points), 0) as max_score,
      count(*) filter (where a.answer is not null and a.answer = k.correct_answer)::integer as correct_count,
      max(coalesce(attempt_stats.wrong_count, 0))::integer as wrong_count,
      count(*)::integer as question_count,
      (p.team_id is not null) as is_team
    from participants p
    cross join public.exam_questions q
    left join public.exam_answers a
      on a.exam_id = p_exam_id and a.question_number = q.question_number
      and ((p.team_id is null and a.team_id is null and a.user_id = p.user_id)
        or (p.team_id is not null and a.team_id = p.team_id))
    left join public.exam_answer_keys k
      on k.exam_id = p_exam_id and k.question_number = q.question_number
    left join lateral (
      select count(*) filter (where s.verdict = 'wrong_answer')::integer as wrong_count
      from public.exam_submissions s
      where s.exam_id = p_exam_id
        and ((p.team_id is null and s.team_id is null and s.user_id = p.user_id)
          or (p.team_id is not null and s.team_id = p.team_id))
    ) attempt_stats on true
    left join public.profiles pr on pr.id = p.user_id
    left join public.teams t on t.id = p.team_id
    where q.exam_id = p_exam_id
    group by p.user_id, p.team_id, pr.full_name, pr.username, t.name
  )
  select row_number() over (order by s.score desc, s.wrong_count asc, s.display_name collate "C" asc),
    s.display_name, s.team_name, s.score, s.max_score, s.correct_count, s.wrong_count,
    s.question_count, s.is_team
  from scored s
  order by s.score desc, s.wrong_count asc, s.display_name collate "C" asc;
end;
$$;
revoke all on function public.get_live_exam_leaderboard(uuid) from public, anon;
grant execute on function public.get_live_exam_leaderboard(uuid) to authenticated;

-- One personal history now includes ordinary problem submissions and accepted/wrong
-- numeric submissions from active contests, including teammates' shared attempts.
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
  select h.id, h.problem_id, h.problem_title, h.problem_slug, h.answer_type, h.answer_text, h.answer_data,
    h.storage_path, h.storage_file_name, h.storage_mime_type, h.storage_size_bytes,
    h.status, h.verdict, h.score, h.max_score, h.feedback, h.submitted_at
  from (
    select s.id, s.problem_id, p.title as problem_title, p.slug as problem_slug, s.answer_type,
      s.answer_text, s.answer_data, s.storage_path, s.storage_file_name, s.storage_mime_type,
      s.storage_size_bytes, s.status, s.verdict, s.score, s.max_score, s.feedback, s.submitted_at
    from public.problem_submissions s
    join public.problems p on p.id = s.problem_id
    where s.user_id = v_uid and (p_problem_id is null or s.problem_id = p_problem_id)
    union all
    select s.id, null::uuid, e.title || ' — سؤال ' || s.question_number::text, null::text,
      'numeric'::text, s.answer::text, null::jsonb, null::text, null::text, null::text,
      null::bigint, 'finished'::text, s.verdict, case when s.verdict = 'accepted' then q.points else 0::numeric end,
      q.points, null::text, s.submitted_at
    from public.exam_submissions s
    join public.exams e on e.id = s.exam_id
    join public.exam_questions q on q.exam_id = s.exam_id and q.question_number = s.question_number
    where p_problem_id is null
      and (
        s.user_id = v_uid
        or (s.team_id is not null and exists (
          select 1 from public.team_members tm where tm.team_id = s.team_id and tm.user_id = v_uid
        ))
      )
  ) h
  order by h.submitted_at desc
  limit 300;
end;
$$;
revoke all on function public.get_my_problem_submissions(uuid) from public, anon;
grant execute on function public.get_my_problem_submissions(uuid) to authenticated;

-- Extend the personal detail page to resolve the stable contest-submission UUID too.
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
  where s.id = p_submission_id and s.user_id = (select auth.uid())
  union all
  select s.id, null::uuid, e.title || ' — سؤال ' || s.question_number::text, null::text,
    'numeric'::text, s.answer::text, null::jsonb, null::text, null::text, null::text,
    null::bigint, 'finished'::text, s.verdict,
    case when s.verdict = 'accepted' then q.points else 0::numeric end, q.points,
    null::text, s.submitted_at, (s.user_id = (select auth.uid()))
  from public.exam_submissions s
  join public.exams e on e.id = s.exam_id
  join public.exam_questions q on q.exam_id = s.exam_id and q.question_number = s.question_number
  where s.id = p_submission_id
    and (s.user_id = (select auth.uid()) or exists (
      select 1 from public.team_members tm where tm.team_id = s.team_id and tm.user_id = (select auth.uid())
    ));
$$;
revoke all on function public.get_my_problem_submission_detail(uuid) from public, anon;
grant execute on function public.get_my_problem_submission_detail(uuid) to authenticated;

-- Public feed includes only finalized manual file submissions and contest answers.
-- No answer text, file path, storage key or private feedback is returned.
drop function if exists public.get_public_submission_status(integer);
create function public.get_public_submission_status(p_limit integer default 100)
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
  select s.id, pr.username, coalesce(nullif(btrim(pr.full_name), ''), pr.username),
    p.title, p.slug, s.submitted_at, s.answer_type, s.status, s.verdict, s.score, s.max_score
  from public.problem_submissions s
  join public.problems p on p.id = s.problem_id
  join public.profiles pr on pr.id = s.user_id
  where s.attempt_mode in ('practice', 'contest', 'virtual')
    and p.status = 'published' and p.visibility = 'public'
    and pr.profile_visibility is true
    and not (s.storage_path is not null and s.status = 'needs_review')
  union all
  select s.id, pr.username, coalesce(nullif(btrim(pr.full_name), ''), pr.username),
    e.title || ' — سؤال ' || s.question_number::text, null::text, s.submitted_at,
    'numeric'::text, 'finished'::text, s.verdict,
    case when s.verdict = 'accepted' then q.points else 0::numeric end, q.points
  from public.exam_submissions s
  join public.exams e on e.id = s.exam_id
  join public.exam_questions q on q.exam_id = s.exam_id and q.question_number = s.question_number
  join public.profiles pr on pr.id = s.user_id
  where e.is_published is true and pr.profile_visibility is true
  order by submitted_at desc
  limit greatest(1, least(coalesce(p_limit, 100), 200));
$$;
revoke all on function public.get_public_submission_status(integer) from public;
grant execute on function public.get_public_submission_status(integer) to anon, authenticated;

-- The public submission detail page resolves both problem and contest submission UUIDs.
drop function if exists public.get_public_problem_submission(uuid);
create function public.get_public_problem_submission(p_submission_id uuid)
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
  select s.id, pr.username, coalesce(nullif(btrim(pr.full_name), ''), pr.username),
    p.id, p.title, p.slug, s.submitted_at, s.answer_type, s.status, s.verdict, s.score, s.max_score
  from public.problem_submissions s
  join public.problems p on p.id = s.problem_id
  join public.profiles pr on pr.id = s.user_id
  where s.id = p_submission_id and s.attempt_mode in ('practice', 'contest', 'virtual')
    and p.status = 'published' and p.visibility = 'public' and pr.profile_visibility is true
    and not (s.storage_path is not null and s.status = 'needs_review')
  union all
  select s.id, pr.username, coalesce(nullif(btrim(pr.full_name), ''), pr.username),
    null::uuid, e.title || ' — سؤال ' || s.question_number::text, null::text, s.submitted_at,
    'numeric'::text, 'finished'::text, s.verdict,
    case when s.verdict = 'accepted' then q.points else 0::numeric end, q.points
  from public.exam_submissions s
  join public.exams e on e.id = s.exam_id
  join public.exam_questions q on q.exam_id = s.exam_id and q.question_number = s.question_number
  join public.profiles pr on pr.id = s.user_id
  where s.id = p_submission_id and e.is_published is true and pr.profile_visibility is true;
$$;
revoke all on function public.get_public_problem_submission(uuid) from public;
grant execute on function public.get_public_problem_submission(uuid) to anon, authenticated;

-- Enable Realtime for the question queue; notifications are already published by 033.
do $$
begin
  if exists (select 1 from pg_catalog.pg_publication where pubname = 'supabase_realtime')
     and not exists (
       select 1 from pg_catalog.pg_publication_tables
       where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'exam_clarifications'
     ) then
    alter publication supabase_realtime add table public.exam_clarifications;
  end if;
end;
$$;

notify pgrst, 'reload schema';
commit;
