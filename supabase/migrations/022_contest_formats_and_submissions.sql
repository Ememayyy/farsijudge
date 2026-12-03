-- 022: contest formats, announcements and Project-Euler-style numeric submissions.
begin;

alter table public.exams
  add column if not exists answer_mode text not null default 'short_answer',
  add column if not exists announcement_url text;

do $$
begin
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.exams'::regclass
      and conname = 'exams_answer_mode_allowed'
  ) then
    alter table public.exams
      add constraint exams_answer_mode_allowed
      check (answer_mode in ('short_answer', 'multiple_choice', 'submission'));
  end if;
end;
$$;

alter table public.exam_questions
  add column if not exists question_options jsonb not null default '[]'::jsonb,
  add column if not exists submission_limit integer not null default 1;

do $$
begin
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.exam_questions'::regclass
      and conname = 'exam_questions_submission_limit_allowed'
  ) then
    alter table public.exam_questions
      add constraint exam_questions_submission_limit_allowed
      check (submission_limit between 1 and 100);
  end if;
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.exam_questions'::regclass
      and conname = 'exam_questions_options_array'
  ) then
    alter table public.exam_questions
      add constraint exam_questions_options_array
      check (pg_catalog.jsonb_typeof(question_options) = 'array');
  end if;
end;
$$;

create unique index if not exists exam_questions_exam_question_number_uidx
  on public.exam_questions(exam_id, question_number);

create table if not exists public.exam_submissions (
  submission_number bigint generated always as identity primary key,
  exam_id uuid not null references public.exams(id) on delete cascade,
  question_number integer not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  team_id uuid references public.teams(id) on delete cascade,
  answer numeric not null,
  verdict text not null check (verdict in ('accepted', 'wrong_answer')),
  submitted_at timestamptz not null default pg_catalog.now(),
  constraint exam_submissions_question_fk
    foreign key (exam_id, question_number)
    references public.exam_questions(exam_id, question_number)
    on delete cascade
);

create index if not exists exam_submissions_contest_recent_idx
  on public.exam_submissions(exam_id, submitted_at desc, submission_number desc);
create index if not exists exam_submissions_user_history_idx
  on public.exam_submissions(exam_id, user_id, submitted_at desc, submission_number desc);
create index if not exists exam_submissions_team_history_idx
  on public.exam_submissions(exam_id, team_id, submitted_at desc, submission_number desc)
  where team_id is not null;

alter table public.exam_submissions enable row level security;
revoke all on public.exam_submissions from public, anon, authenticated;
grant usage, select on sequence public.exam_submissions_submission_number_seq to authenticated;

-- The answer key is only consulted inside this SECURITY DEFINER function.
create or replace function public.submit_exam_numeric_answer(
  p_exam_id uuid,
  p_question_number integer,
  p_answer text
)
returns table (
  submission_number bigint,
  verdict text,
  submitted_at timestamptz,
  remaining_attempts integer
)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_team_id uuid;
  v_captain_id uuid;
  v_answer numeric;
  v_correct numeric;
  v_limit integer;
  v_used integer;
  v_end_at timestamptz;
  v_submission_number bigint;
  v_verdict text;
  v_answer_mode text;
begin
  if v_uid is null then
    raise exception 'برای ارسال پاسخ ابتدا وارد حساب کاربری شوید.';
  end if;

  if nullif(pg_catalog.btrim(p_answer), '') is null then
    raise exception 'پاسخ نمی‌تواند خالی باشد.';
  end if;

  begin
    v_answer := btrim(p_answer)::numeric;
  exception when invalid_text_representation or numeric_value_out_of_range then
    raise exception 'پاسخ باید یک عدد معتبر باشد.';
  end;

  select coalesce(e.end_at_override, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.answer_mode
    into v_end_at, v_answer_mode
  from public.exams e
  where e.id = p_exam_id and e.is_published is true;

  if v_answer_mode <> 'submission' then
    raise exception 'این مسابقه از نوع ارسال پاسخ نیست.';
  end if;

  if v_end_at is null then
    raise exception 'مسابقه پیدا نشد یا منتشر نشده است.';
  end if;
  if pg_catalog.now() < (select e.starts_at from public.exams e where e.id = p_exam_id)
     or pg_catalog.now() >= v_end_at then
    raise exception 'ارسال پاسخ فقط در زمان برگزاری مسابقه مجاز است.';
  end if;

  select etr.team_id, t.captain_id into v_team_id, v_captain_id
  from public.exam_team_registrations etr
  join public.teams t on t.id = etr.team_id
  join public.team_members tm on tm.team_id = etr.team_id
  where etr.exam_id = p_exam_id and tm.user_id = v_uid
  limit 1;

  if v_team_id is null and not exists (
    select 1 from public.exam_registrations er
    where er.exam_id = p_exam_id and er.user_id = v_uid
  ) then
    raise exception 'برای ارسال پاسخ باید در مسابقه ثبت‌نام کرده باشید.';
  end if;

  if v_team_id is not null then
    if not exists (
      select 1 from public.exam_attempts a
      where a.exam_id = p_exam_id and a.team_id = v_team_id
    ) then
      raise exception 'ابتدا مسابقه را باز کنید.';
    end if;
  elsif not exists (
    select 1 from public.exam_attempts a
    where a.exam_id = p_exam_id and a.user_id = v_uid and a.team_id is null
  ) then
    raise exception 'ابتدا مسابقه را باز کنید.';
  end if;

  select q.submission_limit into v_limit
  from public.exam_questions q
  where q.exam_id = p_exam_id and q.question_number = p_question_number
  for update;

  if v_limit is null then
    raise exception 'شماره سؤال نامعتبر است.';
  end if;

  select k.correct_answer into v_correct
  from public.exam_answer_keys k
  where k.exam_id = p_exam_id and k.question_number = p_question_number;

  if v_correct is null then
    raise exception 'کلید پاسخ این سؤال تنظیم نشده است.';
  end if;

  if v_team_id is not null then
    select count(*)::integer into v_used
    from public.exam_submissions s
    where s.exam_id = p_exam_id and s.question_number = p_question_number and s.team_id = v_team_id;
  else
    select count(*)::integer into v_used
    from public.exam_submissions s
    where s.exam_id = p_exam_id and s.question_number = p_question_number
      and s.team_id is null and s.user_id = v_uid;
  end if;

  if v_used >= v_limit then
    raise exception 'تعداد مجاز ارسال برای این سؤال به پایان رسیده است.';
  end if;

  v_verdict := case when v_answer = v_correct then 'accepted' else 'wrong_answer' end;

  insert into public.exam_submissions(exam_id, question_number, user_id, team_id, answer, verdict)
  values (p_exam_id, p_question_number, v_uid, v_team_id, v_answer, v_verdict)
  returning exam_submissions.submission_number, exam_submissions.submitted_at
    into v_submission_number, submitted_at;

  -- Only Accepted submissions are promoted to the existing answer table,
  -- so the regular contest scoreboard awards points without counting drafts
  -- or Wrong Answer attempts.
  if v_verdict = 'accepted' then
    if v_team_id is not null then
      insert into public.exam_answers(exam_id, user_id, team_id, question_number, answer)
      values (p_exam_id, v_captain_id, v_team_id, p_question_number, v_answer)
      on conflict (exam_id, team_id, question_number) where team_id is not null
      do update set answer = excluded.answer, updated_at = pg_catalog.now();
    else
      insert into public.exam_answers(exam_id, user_id, question_number, answer)
      values (p_exam_id, v_uid, p_question_number, v_answer)
      on conflict (exam_id, user_id, question_number)
      do update set answer = excluded.answer, updated_at = pg_catalog.now();
    end if;
  end if;

  submission_number := v_submission_number;
  verdict := v_verdict;
  remaining_attempts := greatest(0, v_limit - v_used - 1);
  return next;
end;
$$;
revoke all on function public.submit_exam_numeric_answer(uuid, integer, text) from public, anon;
grant execute on function public.submit_exam_numeric_answer(uuid, integer, text) to authenticated;

create or replace function public.get_my_exam_submissions(p_exam_id uuid)
returns table (
  submission_number bigint,
  question_number integer,
  answer numeric,
  verdict text,
  submitted_at timestamptz,
  correct_answer numeric
)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_team_id uuid;
begin
  if v_uid is null then
    raise exception 'ابتدا وارد حساب کاربری شوید.';
  end if;

  select etr.team_id into v_team_id
  from public.exam_team_registrations etr
  join public.team_members tm on tm.team_id = etr.team_id
  where etr.exam_id = p_exam_id and tm.user_id = v_uid
  limit 1;

  if v_team_id is null and not exists (
    select 1 from public.exam_registrations er
    where er.exam_id = p_exam_id and er.user_id = v_uid
  ) then
    raise exception 'به ارسال‌های این مسابقه دسترسی ندارید.';
  end if;

  return query
  select s.submission_number, s.question_number, s.answer, s.verdict, s.submitted_at,
    case when s.verdict = 'accepted' then k.correct_answer else null end
  from public.exam_submissions s
  left join public.exam_answer_keys k
    on k.exam_id = s.exam_id and k.question_number = s.question_number
  where s.exam_id = p_exam_id
    and ((v_team_id is not null and s.team_id = v_team_id)
      or (v_team_id is null and s.team_id is null and s.user_id = v_uid))
  order by s.submitted_at desc, s.submission_number desc;
end;
$$;
revoke all on function public.get_my_exam_submissions(uuid) from public, anon;
grant execute on function public.get_my_exam_submissions(uuid) to authenticated;

create or replace function public.get_exam_submissions_for_manager(p_exam_id uuid)
returns table (
  submission_number bigint,
  username text,
  display_name text,
  question_number integer,
  answer numeric,
  verdict text,
  submitted_at timestamptz,
  team_name text
)
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  if not public.can_manage_exam(p_exam_id) then
    raise exception 'اجازه مشاهده ارسال‌های این مسابقه را ندارید.';
  end if;

  return query
  select s.submission_number, coalesce(p.username, ''), coalesce(nullif(btrim(p.full_name), ''), p.username, 'کاربر'),
    s.question_number, s.answer, s.verdict, s.submitted_at, t.name
  from public.exam_submissions s
  left join public.profiles p on p.id = s.user_id
  left join public.teams t on t.id = s.team_id
  where s.exam_id = p_exam_id
  order by s.submitted_at desc, s.submission_number desc;
end;
$$;
revoke all on function public.get_exam_submissions_for_manager(uuid) from public, anon;
grant execute on function public.get_exam_submissions_for_manager(uuid) to authenticated;

create or replace function public.set_exam_answer_mode(
  p_exam_id uuid,
  p_answer_mode text,
  p_announcement_url text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not public.can_manage_exam(p_exam_id) then
    raise exception 'اجازه ویرایش این مسابقه را ندارید.';
  end if;
  if p_answer_mode not in ('short_answer', 'multiple_choice', 'submission') then
    raise exception 'نوع مسابقه نامعتبر است.';
  end if;
  if nullif(btrim(p_announcement_url), '') is not null
     and btrim(p_announcement_url) !~* '^https?://' then
    raise exception 'لینک اطلاعیه باید با http:// یا https:// شروع شود.';
  end if;

  update public.exams
  set answer_mode = p_answer_mode,
      announcement_url = nullif(btrim(p_announcement_url), '')
  where id = p_exam_id;
end;
$$;
revoke all on function public.set_exam_answer_mode(uuid, text, text) from public, anon;
grant execute on function public.set_exam_answer_mode(uuid, text, text) to authenticated;

create or replace function public.set_exam_question_delivery_settings(
  p_exam_id uuid,
  p_questions jsonb
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_item jsonb;
  v_number integer;
  v_limit integer;
  v_options jsonb;
  v_answer_mode text;
  v_correct_answer numeric;
begin
  if not public.can_manage_exam(p_exam_id) then
    raise exception 'اجازه ویرایش سؤال‌های این مسابقه را ندارید.';
  end if;
  if pg_catalog.jsonb_typeof(p_questions) <> 'array' then
    raise exception 'تنظیمات سؤال‌ها نامعتبر است.';
  end if;
  select e.answer_mode into v_answer_mode from public.exams e where e.id = p_exam_id;

  for v_item in select value from pg_catalog.jsonb_array_elements(p_questions)
  loop
    v_number := (v_item ->> 'question_number')::integer;
    v_limit := coalesce((v_item ->> 'submission_limit')::integer, 1);
    v_options := coalesce(v_item -> 'options', '[]'::jsonb);
    if v_limit < 1 or v_limit > 100 then
      raise exception 'تعداد ارسال مجاز هر سؤال باید بین ۱ تا ۱۰۰ باشد.';
    end if;
    if pg_catalog.jsonb_typeof(v_options) <> 'array' then
      raise exception 'گزینه‌های سؤال باید به‌صورت فهرست ثبت شوند.';
    end if;
    if pg_catalog.jsonb_array_length(v_options) > 10 then
      raise exception 'هر سؤال حداکثر می‌تواند ۱۰ گزینه داشته باشد.';
    end if;
    if v_answer_mode = 'multiple_choice' then
      if pg_catalog.jsonb_array_length(v_options) < 2 then
        raise exception 'هر سؤال تستی باید حداقل دو گزینه داشته باشد.';
      end if;
      select k.correct_answer into v_correct_answer from public.exam_answer_keys k
      where k.exam_id = p_exam_id and k.question_number = v_number;
      if v_correct_answer is null or v_correct_answer <> pg_catalog.trunc(v_correct_answer)
         or v_correct_answer < 1 or v_correct_answer > pg_catalog.jsonb_array_length(v_options) then
        raise exception 'پاسخ صحیح باید شماره یکی از گزینه‌های سؤال باشد.';
      end if;
    end if;
    update public.exam_questions
    set submission_limit = v_limit,
        question_options = v_options
    where exam_id = p_exam_id and question_number = v_number;
    if not found then
      raise exception 'یکی از سؤال‌های ارسالی در این مسابقه وجود ندارد.';
    end if;
  end loop;
end;
$$;
revoke all on function public.set_exam_question_delivery_settings(uuid, jsonb) from public, anon;
grant execute on function public.set_exam_question_delivery_settings(uuid, jsonb) to authenticated;

-- Publish only the author-selected announcement URL to the public contest directory.
drop function if exists public.get_public_contests();
create function public.get_public_contests()
returns table (
  id uuid,
  title text,
  description text,
  starts_at timestamptz,
  duration_minutes integer,
  is_published boolean,
  end_at_override timestamptz,
  tags text[],
  contest_number bigint,
  announcement_url text
)
language sql
stable
security definer
set search_path = ''
as $contest_feed$
  select
    e.id,
    e.title,
    e.description,
    e.starts_at,
    e.duration_minutes,
    e.is_published,
    e.end_at_override,
    coalesce(e.tags, '{}'::text[]),
    e.contest_number,
    e.announcement_url
  from public.exams e
  where e.is_published is true
    and e.is_virtual is false
  order by e.starts_at desc, e.contest_number desc;
$contest_feed$;
revoke all on function public.get_public_contests() from public;
grant execute on function public.get_public_contests() to anon, authenticated;

commit;
