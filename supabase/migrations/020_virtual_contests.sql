-- FarsiJudge 020: private virtual contests.
-- Run once AFTER migration 019. Virtual copies use the same contest engine,
-- but have independent exam IDs, registrations, answers and results.
begin;

alter table public.exams
  add column if not exists is_virtual boolean not null default false,
  add column if not exists virtual_owner_id uuid references auth.users(id) on delete cascade,
  add column if not exists source_exam_id uuid references public.exams(id) on delete cascade;

do $$
begin
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.exams'::regclass
      and conname = 'exams_virtual_owner_source_consistency'
  ) then
    alter table public.exams
      add constraint exams_virtual_owner_source_consistency
      check (
        (is_virtual is false and virtual_owner_id is null and source_exam_id is null)
        or
        (is_virtual is true and virtual_owner_id is not null and source_exam_id is not null)
      );
  end if;
end;
$$;

create index if not exists exams_virtual_owner_idx
  on public.exams(virtual_owner_id, starts_at desc)
  where is_virtual is true;
create index if not exists exams_source_exam_idx
  on public.exams(source_exam_id)
  where source_exam_id is not null;

create table if not exists public.virtual_contest_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  source_exam_id uuid not null references public.exams(id) on delete cascade,
  virtual_exam_id uuid not null unique references public.exams(id) on delete cascade,
  scheduled_at timestamptz not null,
  duration interval not null,
  created_at timestamptz not null default pg_catalog.now()
);
create index if not exists virtual_contest_sessions_user_schedule_idx
  on public.virtual_contest_sessions(user_id, scheduled_at desc);

alter table public.virtual_contest_sessions enable row level security;
revoke all on public.virtual_contest_sessions from public, anon, authenticated;
grant select on public.virtual_contest_sessions to authenticated;

drop policy if exists virtual_contest_sessions_read_own on public.virtual_contest_sessions;
create policy virtual_contest_sessions_read_own
on public.virtual_contest_sessions
for select to authenticated
using (user_id = (select auth.uid()));

-- A permissive policy gives the owner a direct read path needed by ExamPage.
drop policy if exists virtual_exams_owner_read on public.exams;
create policy virtual_exams_owner_read
on public.exams
for select to authenticated
using (
  is_virtual is true
  and virtual_owner_id = (select auth.uid())
);

-- Restrictive policies intersect with all legacy permissive exam policies.
-- Even if an older policy exposes all published exams, virtual copies remain private.
drop policy if exists virtual_exams_authenticated_guard on public.exams;
create policy virtual_exams_authenticated_guard
on public.exams
as restrictive
for select to authenticated
using (
  is_virtual is false
  or virtual_owner_id = (select auth.uid())
  or (select public.is_admin())
);

drop policy if exists virtual_exams_anon_guard on public.exams;
create policy virtual_exams_anon_guard
on public.exams
as restrictive
for select to anon
using (is_virtual is false);

create or replace function public.get_my_virtual_contests()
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
  created_by uuid,
  created_at timestamptz,
  is_virtual boolean,
  source_exam_id uuid
)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
begin
  if v_uid is null then
    raise exception 'برای مشاهدهٔ شبیه‌سازی‌ها ابتدا وارد حساب کاربری شوید.';
  end if;

  return query
  select
    e.id, e.title, e.description, e.starts_at, e.duration_minutes,
    e.is_published, e.end_at_override, coalesce(e.tags, '{}'::text[]),
    e.contest_number, e.created_by, e.created_at, e.is_virtual, e.source_exam_id
  from public.virtual_contest_sessions v
  join public.exams e on e.id = v.virtual_exam_id
  where v.user_id = v_uid
    and e.is_virtual is true
    and e.virtual_owner_id = v_uid
  order by v.scheduled_at desc, v.created_at desc;
end;
$$;
revoke all on function public.get_my_virtual_contests() from public, anon;
grant execute on function public.get_my_virtual_contests() to authenticated;

create or replace function public.create_virtual_contest(
  p_exam_id uuid,
  p_starts_at timestamptz
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_source public.exams%rowtype;
  v_virtual_id uuid;
  v_source_end timestamptz;
  v_duration interval;
  v_virtual_end timestamptz;
  v_question_count integer;
  v_key_count integer;
begin
  if v_uid is null then
    raise exception 'برای ساخت شبیه‌سازی ابتدا وارد حساب کاربری شوید.';
  end if;
  if p_exam_id is null or p_starts_at is null then
    raise exception 'مسابقه و زمان شروع باید مشخص باشند.';
  end if;
  if p_starts_at <= pg_catalog.now() + interval '30 seconds' then
    raise exception 'زمان شروع باید دست‌کم ۳۰ ثانیه از زمان فعلی جلوتر باشد.';
  end if;
  if p_starts_at > pg_catalog.now() + interval '90 days' then
    raise exception 'زمان شبیه‌سازی نمی‌تواند بیش از ۹۰ روز آینده باشد.';
  end if;

  select e.*
  into v_source
  from public.exams e
  where e.id = p_exam_id
    and e.is_published is true
    and e.is_virtual is false
  for share;

  if not found then
    raise exception 'مسابقهٔ اصلی پیدا نشد یا قابل شبیه‌سازی نیست.';
  end if;
  if coalesce(v_source.allow_virtual, true) is false then
    raise exception 'طراح این مسابقه شبیه‌سازی را غیرفعال کرده است.';
  end if;

  v_source_end := coalesce(
    v_source.end_at_override,
    v_source.starts_at + pg_catalog.make_interval(mins => v_source.duration_minutes)
  );
  if pg_catalog.now() < v_source_end then
    raise exception 'فقط مسابقه‌های برگزارشده را می‌توان شبیه‌سازی کرد.';
  end if;

  v_duration := v_source_end - v_source.starts_at;
  if v_duration <= interval '0 seconds' then
    raise exception 'مدت واقعی مسابقهٔ اصلی معتبر نیست.';
  end if;
  v_virtual_end := p_starts_at + v_duration;

  select count(*)::integer into v_question_count
  from public.exam_questions q
  where q.exam_id = p_exam_id;
  select count(*)::integer into v_key_count
  from public.exam_answer_keys k
  where k.exam_id = p_exam_id;

  if v_question_count = 0 then
    raise exception 'این مسابقه سؤال قابل شبیه‌سازی ندارد.';
  end if;
  if v_question_count <> v_key_count then
    raise exception 'کلید پاسخ مسابقه کامل نیست؛ شبیه‌سازی ممکن نیست.';
  end if;

  -- Do not let one account schedule overlapping private sessions.
  if exists (
    select 1
    from public.virtual_contest_sessions v
    join public.exams e on e.id = v.virtual_exam_id
    where v.user_id = v_uid
      and p_starts_at < coalesce(
        e.end_at_override,
        e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)
      )
      and v_virtual_end > e.starts_at
  ) then
    raise exception 'این بازه با یکی از شبیه‌سازی‌های قبلی شما هم‌پوشانی دارد.';
  end if;

  -- Copy the contest settings. The new exam ID makes its answers/results independent.
  insert into public.exams (
    title,
    description,
    starts_at,
    duration_minutes,
    is_published,
    created_by,
    end_at_override,
    tags,
    results_release_at,
    allow_late_registration,
    registration_closes_at,
    announcement,
    registration_mode,
    contest_type,
    scoring_mode,
    rating_mode,
    allow_virtual,
    is_virtual,
    virtual_owner_id,
    source_exam_id
  )
  values (
    v_source.title,
    v_source.description,
    p_starts_at,
    v_source.duration_minutes,
    true,
    v_uid,
    v_virtual_end,
    coalesce(v_source.tags, '{}'::text[]),
    case
      when v_source.results_release_at is null then v_virtual_end
      else p_starts_at + (v_source.results_release_at - v_source.starts_at)
    end,
    false,
    null,
    v_source.announcement,
    'individual',
    coalesce(v_source.contest_type, 'legacy'),
    coalesce(v_source.scoring_mode, 'points'),
    'unrated',
    false,
    true,
    v_uid,
    p_exam_id
  )
  returning id into v_virtual_id;

  insert into public.exam_questions (exam_id, question_number, points, statement)
  select v_virtual_id, q.question_number, q.points, q.statement
  from public.exam_questions q
  where q.exam_id = p_exam_id
  order by q.question_number;

  insert into public.exam_answer_keys (exam_id, question_number, correct_answer)
  select v_virtual_id, k.question_number, k.correct_answer
  from public.exam_answer_keys k
  where k.exam_id = p_exam_id
  order by k.question_number;

  insert into public.exam_question_resources (exam_id, question_pdf_url, question_file_path)
  select v_virtual_id, r.question_pdf_url, r.question_file_path
  from public.exam_question_resources r
  where r.exam_id = p_exam_id;

  -- The owner is the only competitor, registered before the scheduled start.
  insert into public.exam_registrations (exam_id, user_id)
  values (v_virtual_id, v_uid);

  insert into public.virtual_contest_sessions (
    user_id, source_exam_id, virtual_exam_id, scheduled_at, duration
  )
  values (
    v_uid, p_exam_id, v_virtual_id, p_starts_at, v_duration
  );

  return v_virtual_id;
end;
$$;
revoke all on function public.create_virtual_contest(uuid, timestamptz) from public, anon;
grant execute on function public.create_virtual_contest(uuid, timestamptz) to authenticated;

-- Public discovery and participant RPCs must never include private copies.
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
  contest_number bigint
)
language sql
stable
security definer
set search_path = ''
as $$
  select
    e.id,
    e.title,
    e.description,
    e.starts_at,
    e.duration_minutes,
    e.is_published,
    e.end_at_override,
    coalesce(e.tags, '{}'::text[]),
    e.contest_number
  from public.exams e
  where e.is_published is true
    and e.is_virtual is false
  order by e.starts_at desc, e.contest_number desc;
$$;
revoke all on function public.get_public_contests() from public;
grant execute on function public.get_public_contests() to anon, authenticated;

create or replace function public.get_contest_participant_counts()
returns table (exam_id uuid, participant_count bigint)
language sql
stable
security definer
set search_path = ''
as $$
  with registered_people as (
    select er.exam_id, er.user_id
    from public.exam_registrations er
    join public.exams e on e.id = er.exam_id
    where e.is_published is true and e.is_virtual is false

    union all

    select etr.exam_id, tm.user_id
    from public.exam_team_registrations etr
    join public.exams e on e.id = etr.exam_id
    join public.team_members tm on tm.team_id = etr.team_id
    where e.is_published is true and e.is_virtual is false
  )
  select e.id, count(rp.user_id)
  from public.exams e
  left join registered_people rp on rp.exam_id = e.id
  where e.is_published is true
    and e.is_virtual is false
  group by e.id;
$$;
revoke all on function public.get_contest_participant_counts() from public;
grant execute on function public.get_contest_participant_counts() to anon, authenticated;

create or replace function public.get_contest_participants(p_exam_id uuid)
returns table (
  display_name text,
  username text,
  team_name text,
  registered_at timestamptz
)
language sql
stable
security definer
set search_path = ''
as $$
  select
    participant_rows.display_name,
    participant_rows.username,
    participant_rows.team_name,
    participant_rows.registered_at
  from (
    select
      coalesce(nullif(btrim(p.full_name), ''), nullif(p.username, ''), 'شرکت‌کننده') as display_name,
      coalesce(nullif(p.username, ''), 'user') as username,
      null::text as team_name,
      er.registered_at as registered_at
    from public.exam_registrations er
    join public.exams e on e.id = er.exam_id and e.is_published is true and e.is_virtual is false
    join public.profiles p on p.id = er.user_id
    where er.exam_id = p_exam_id

    union all

    select
      coalesce(nullif(btrim(p.full_name), ''), nullif(p.username, ''), 'شرکت‌کننده') as display_name,
      coalesce(nullif(p.username, ''), 'user') as username,
      t.name as team_name,
      etr.registered_at as registered_at
    from public.exam_team_registrations etr
    join public.exams e on e.id = etr.exam_id and e.is_published is true and e.is_virtual is false
    join public.teams t on t.id = etr.team_id
    join public.team_members tm on tm.team_id = etr.team_id
    join public.profiles p on p.id = tm.user_id
    where etr.exam_id = p_exam_id
  ) as participant_rows
  order by participant_rows.registered_at asc, participant_rows.username asc;
$$;
revoke all on function public.get_contest_participants(uuid) from public;
grant execute on function public.get_contest_participants(uuid) to anon, authenticated;

-- Public question/statement and results review endpoints reject all virtual IDs.
create or replace function public.get_public_exam_question_resource(p_exam_id uuid)
returns table(question_pdf_url text, question_file_path text)
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  if not exists (
    select 1 from public.exams e
    where e.id = p_exam_id
      and e.is_published is true
      and e.is_virtual is false
      and pg_catalog.now() >= coalesce(
        e.end_at_override,
        e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)
      )
  ) then
    raise exception 'صورت سؤال پس از پایان مسابقه در دسترس قرار می‌گیرد.';
  end if;
  return query
  select r.question_pdf_url, r.question_file_path
  from public.exam_question_resources r
  where r.exam_id = p_exam_id;
end;
$$;
revoke all on function public.get_public_exam_question_resource(uuid) from public;
grant execute on function public.get_public_exam_question_resource(uuid) to anon, authenticated;

create or replace function public.get_public_exam_questions(p_exam_id uuid)
returns table(question_number integer, points numeric, statement text)
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  if not exists (
    select 1 from public.exams e
    where e.id = p_exam_id
      and e.is_published is true
      and e.is_virtual is false
      and pg_catalog.now() >= coalesce(
        e.end_at_override,
        e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)
      )
  ) then
    raise exception 'سؤال‌های مسابقه پس از پایان آن در دسترس قرار می‌گیرند.';
  end if;

  return query
  select q.question_number, q.points, q.statement
  from public.exam_questions q
  where q.exam_id = p_exam_id
  order by q.question_number;
end;
$$;
revoke all on function public.get_public_exam_questions(uuid) from public;
grant execute on function public.get_public_exam_questions(uuid) to anon, authenticated;

create or replace function public.get_public_exam_leaderboard(p_exam_id uuid)
returns table(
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
volatile
security definer
set search_path = ''
as $$
declare v_release_at timestamptz;
begin
  select greatest(
    coalesce(e.results_release_at, coalesce(e.end_at_override, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes))),
    coalesce(e.end_at_override, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes))
  )
  into v_release_at
  from public.exams e
  where e.id = p_exam_id
    and e.is_published is true
    and e.is_virtual is false;

  if v_release_at is null then
    raise exception 'مسابقه پیدا نشد یا منتشر نشده است.';
  end if;
  if pg_catalog.now() < v_release_at then
    raise exception 'جدول امتیازات پس از انتشار نتایج در دسترس قرار می‌گیرد.';
  end if;

  perform public.finalize_exam_internal(p_exam_id);

  return query
  with scored as (
    select
      case when r.team_id is not null then t.name
           else coalesce(nullif(btrim(p.full_name), ''), nullif(p.username, ''), 'شرکت‌کننده')
      end as display_name,
      case when r.team_id is not null then t.name else null end as team_name,
      r.score,
      r.max_score,
      r.correct_count,
      coalesce((
        select count(*)::integer
        from public.exam_answers a
        join public.exam_answer_keys k
          on k.exam_id = a.exam_id
         and k.question_number = a.question_number
        where a.exam_id = r.exam_id
          and a.answer is not null
          and a.answer <> k.correct_answer
          and (
            (r.team_id is not null and a.team_id = r.team_id)
            or (r.team_id is null and a.team_id is null and a.user_id = r.user_id)
          )
      ), 0) as wrong_count,
      r.question_count,
      (r.team_id is not null) as is_team
    from public.exam_results r
    left join public.profiles p on p.id = r.user_id
    left join public.teams t on t.id = r.team_id
    where r.exam_id = p_exam_id
  )
  select
    row_number() over (
      order by s.score desc, s.wrong_count asc, s.display_name collate "C" asc
    ) as rank,
    s.display_name,
    s.team_name,
    s.score,
    s.max_score,
    s.correct_count,
    s.wrong_count,
    s.question_count,
    s.is_team
  from scored s
  order by s.score desc, s.wrong_count asc, s.display_name collate "C" asc;
end;
$$;
revoke all on function public.get_public_exam_leaderboard(uuid) from public;
grant execute on function public.get_public_exam_leaderboard(uuid) to anon, authenticated;

commit;
