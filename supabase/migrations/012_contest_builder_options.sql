-- Contest builder: problem statements and per-contest registration policy.
begin;

alter table public.exam_questions
  add column if not exists statement text not null default '';

alter table public.exams
  add column if not exists registration_mode text not null default 'both';

do $$
begin
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.exams'::regclass
      and conname = 'exams_registration_mode_allowed'
  ) then
    alter table public.exams
      add constraint exams_registration_mode_allowed
      check (registration_mode in ('both', 'individual', 'team'));
  end if;
end;
$$;

-- The mode is checked inside the database so direct RPC calls cannot bypass
-- the designer's choice in the browser.
create or replace function public.enforce_exam_registration_mode()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_mode text;
begin
  select e.registration_mode into v_mode
  from public.exams e
  where e.id = new.exam_id and e.is_published is true;

  if v_mode is null then
    raise exception 'مسابقه پیدا نشد یا برای ثبت‌نام منتشر نشده است.';
  end if;

  if tg_table_name = 'exam_registrations' and v_mode = 'team' then
    raise exception 'این مسابقه فقط ثبت‌نام تیمی می‌پذیرد.';
  end if;
  if tg_table_name = 'exam_team_registrations' and v_mode = 'individual' then
    raise exception 'این مسابقه فقط ثبت‌نام انفرادی می‌پذیرد.';
  end if;

  return new;
end;
$$;

drop trigger if exists enforce_individual_contest_registration_mode on public.exam_registrations;
create trigger enforce_individual_contest_registration_mode
before insert or update of exam_id on public.exam_registrations
for each row execute function public.enforce_exam_registration_mode();

drop trigger if exists enforce_team_contest_registration_mode on public.exam_team_registrations;
create trigger enforce_team_contest_registration_mode
before insert or update of exam_id on public.exam_team_registrations
for each row execute function public.enforce_exam_registration_mode();

-- Admin wrapper: the underlying function retains the existing admin check.
create or replace function public.create_exam_with_question_statements(
  p_title text,
  p_description text,
  p_starts_at timestamptz,
  p_duration_minutes integer,
  p_questions jsonb
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_exam_id uuid;
begin
  v_exam_id := public.create_exam_with_answer_key(
    p_title, p_description, p_starts_at, p_duration_minutes, p_questions
  );

  update public.exam_questions q
  set statement = coalesce(x.value ->> 'statement', '')
  from pg_catalog.jsonb_array_elements(p_questions) as x(value)
  where q.exam_id = v_exam_id
    and q.question_number = (x.value ->> 'question_number')::integer;

  return v_exam_id;
end;
$$;
revoke all on function public.create_exam_with_question_statements(text, text, timestamptz, integer, jsonb) from public, anon;
grant execute on function public.create_exam_with_question_statements(text, text, timestamptz, integer, jsonb) to authenticated;

create or replace function public.edit_exam_with_question_statements(
  p_exam_id uuid,
  p_title text,
  p_description text,
  p_starts_at timestamptz,
  p_duration_minutes integer,
  p_questions jsonb,
  p_question_pdf_url text,
  p_question_file_path text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  perform public.edit_exam_with_answer_key(
    p_exam_id, p_title, p_description, p_starts_at,
    p_duration_minutes, p_questions, p_question_pdf_url, p_question_file_path
  );

  update public.exam_questions q
  set statement = coalesce(x.value ->> 'statement', '')
  from pg_catalog.jsonb_array_elements(p_questions) as x(value)
  where q.exam_id = p_exam_id
    and q.question_number = (x.value ->> 'question_number')::integer;
end;
$$;
revoke all on function public.edit_exam_with_question_statements(uuid, text, text, timestamptz, integer, jsonb, text, text) from public, anon;
grant execute on function public.edit_exam_with_question_statements(uuid, text, text, timestamptz, integer, jsonb, text, text) to authenticated;

-- Designer wrappers preserve the existing owner-scoped authorization.
create or replace function public.designer_create_exam_with_question_statements(
  p_title text,
  p_description text,
  p_starts_at timestamptz,
  p_duration_minutes integer,
  p_questions jsonb
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_exam_id uuid;
begin
  v_exam_id := public.designer_create_exam_with_answer_key(
    p_title, p_description, p_starts_at, p_duration_minutes, p_questions
  );

  update public.exam_questions q
  set statement = coalesce(x.value ->> 'statement', '')
  from pg_catalog.jsonb_array_elements(p_questions) as x(value)
  where q.exam_id = v_exam_id
    and q.question_number = (x.value ->> 'question_number')::integer;

  return v_exam_id;
end;
$$;
revoke all on function public.designer_create_exam_with_question_statements(text, text, timestamptz, integer, jsonb) from public, anon;
grant execute on function public.designer_create_exam_with_question_statements(text, text, timestamptz, integer, jsonb) to authenticated;

create or replace function public.designer_edit_exam_with_question_statements(
  p_exam_id uuid,
  p_title text,
  p_description text,
  p_starts_at timestamptz,
  p_duration_minutes integer,
  p_questions jsonb,
  p_question_pdf_url text,
  p_question_file_path text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  perform public.designer_edit_exam_with_answer_key(
    p_exam_id, p_title, p_description, p_starts_at,
    p_duration_minutes, p_questions, p_question_pdf_url, p_question_file_path
  );

  update public.exam_questions q
  set statement = coalesce(x.value ->> 'statement', '')
  from pg_catalog.jsonb_array_elements(p_questions) as x(value)
  where q.exam_id = p_exam_id
    and q.question_number = (x.value ->> 'question_number')::integer;
end;
$$;
revoke all on function public.designer_edit_exam_with_question_statements(uuid, text, text, timestamptz, integer, jsonb, text, text) from public, anon;
grant execute on function public.designer_edit_exam_with_question_statements(uuid, text, text, timestamptz, integer, jsonb, text, text) to authenticated;

-- Only the admin or the owner-designer can change a contest registration mode.
create or replace function public.set_exam_registration_mode(
  p_exam_id uuid,
  p_registration_mode text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_registration_mode not in ('both', 'individual', 'team') then
    raise exception 'شیوه ثبت‌نام نامعتبر است.';
  end if;

  if not (select public.can_manage_exam(p_exam_id)) then
    raise exception 'اجازه تغییر شیوه ثبت‌نام این مسابقه را ندارید.';
  end if;

  update public.exams
  set registration_mode = p_registration_mode
  where id = p_exam_id;

  if not found then
    raise exception 'مسابقه پیدا نشد.';
  end if;
end;
$$;
revoke all on function public.set_exam_registration_mode(uuid, text) from public, anon;
grant execute on function public.set_exam_registration_mode(uuid, text) to authenticated;

-- Recreate the public question RPC with statement text, preserving the
-- post-contest-only visibility rule.
drop function if exists public.get_public_exam_questions(uuid);
create function public.get_public_exam_questions(p_exam_id uuid)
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

commit;
