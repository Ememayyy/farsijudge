-- 021: Add editable titles to legacy contest questions.
begin;

alter table public.exam_questions
  add column if not exists title text not null default '';

update public.exam_questions
set title = 'سؤال ' || question_number::text
where pg_catalog.btrim(title) = '';

-- Persist title and statement together with the existing admin permission checks.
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
  set
    title = coalesce(nullif(pg_catalog.btrim(x.value ->> 'title'), ''), 'سؤال ' || q.question_number::text),
    statement = coalesce(x.value ->> 'statement', '')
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
  set
    title = coalesce(nullif(pg_catalog.btrim(x.value ->> 'title'), ''), 'سؤال ' || q.question_number::text),
    statement = coalesce(x.value ->> 'statement', '')
  from pg_catalog.jsonb_array_elements(p_questions) as x(value)
  where q.exam_id = p_exam_id
    and q.question_number = (x.value ->> 'question_number')::integer;
end;
$$;
revoke all on function public.edit_exam_with_question_statements(uuid, text, text, timestamptz, integer, jsonb, text, text) from public, anon;
grant execute on function public.edit_exam_with_question_statements(uuid, text, text, timestamptz, integer, jsonb, text, text) to authenticated;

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
  set
    title = coalesce(nullif(pg_catalog.btrim(x.value ->> 'title'), ''), 'سؤال ' || q.question_number::text),
    statement = coalesce(x.value ->> 'statement', '')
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
  set
    title = coalesce(nullif(pg_catalog.btrim(x.value ->> 'title'), ''), 'سؤال ' || q.question_number::text),
    statement = coalesce(x.value ->> 'statement', '')
  from pg_catalog.jsonb_array_elements(p_questions) as x(value)
  where q.exam_id = p_exam_id
    and q.question_number = (x.value ->> 'question_number')::integer;
end;
$$;
revoke all on function public.designer_edit_exam_with_question_statements(uuid, text, text, timestamptz, integer, jsonb, text, text) from public, anon;
grant execute on function public.designer_edit_exam_with_question_statements(uuid, text, text, timestamptz, integer, jsonb, text, text) to authenticated;

-- Keep the post-contest public review API compatible while adding the title field.
drop function if exists public.get_public_exam_questions(uuid);
create function public.get_public_exam_questions(p_exam_id uuid)
returns table(question_number integer, points numeric, title text, statement text)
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
  select q.question_number, q.points, q.title, q.statement
  from public.exam_questions q
  where q.exam_id = p_exam_id
  order by q.question_number;
end;
$$;
revoke all on function public.get_public_exam_questions(uuid) from public;
grant execute on function public.get_public_exam_questions(uuid) to anon, authenticated;

commit;
