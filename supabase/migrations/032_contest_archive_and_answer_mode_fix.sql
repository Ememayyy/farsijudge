-- 032: Keep contest questions out of the public problem bank until their source contest has actually ended.
-- Also expose answer_mode in the public contest feed so all clients render the selected contest format.
begin;

-- A SECURITY DEFINER predicate keeps the RLS policy independent of the caller's
-- visibility into the exams table and hides prematurely imported legacy rows.
create or replace function public.problem_source_contest_has_ended(p_legacy_exam_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.exams e
    where e.id = p_legacy_exam_id
      and e.starts_at <= pg_catalog.now()
      and coalesce(
        e.end_at_override,
        e.starts_at + (e.duration_minutes * interval '1 minute')
      ) <= pg_catalog.now()
  );
$$;

revoke all on function public.problem_source_contest_has_ended(uuid) from public, anon;
grant execute on function public.problem_source_contest_has_ended(uuid) to anon, authenticated;

-- RESTRICTIVE is intentional: it is AND-ed with the existing public/owner
-- policies, so no other permissive policy can expose an imported row early.
drop policy if exists problems_source_contest_ended_read on public.problems;
create policy problems_source_contest_ended_read
on public.problems
as restrictive
for select
to anon, authenticated
using (
  legacy_exam_id is null
  or public.problem_source_contest_has_ended(legacy_exam_id)
);

-- Replace the archive worker with a stricter start+end guard. The independent
-- RLS rule above also protects the public bank if an older row was imported early.
create or replace function public.archive_ended_contest_questions()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_exam record;
  v_question record;
  v_problem_id uuid;
  v_author_name text;
  v_options jsonb;
  v_expected_answer jsonb;
  v_answer_type text;
  v_grading_mode text;
  v_inserted boolean;
  v_created integer := 0;
begin
  if v_uid is not null
    and not ((select public.is_admin()) or (select public.is_contest_designer())) then
    raise exception 'فقط مدیر یا طراح مسابقه می‌تواند آرشیو سؤال‌های مسابقات را اجرا کند.';
  end if;

  for v_exam in
    select
      e.id,
      e.title,
      e.created_by,
      e.tags,
      coalesce(e.answer_mode, 'short_answer') as answer_mode
    from public.exams e
    where e.is_published = true
      and e.created_by is not null
      and coalesce(e.answer_mode, 'short_answer') in ('short_answer', 'multiple_choice')
      and e.starts_at <= pg_catalog.now()
      and coalesce(
        e.end_at_override,
        e.starts_at + (e.duration_minutes * interval '1 minute')
      ) <= pg_catalog.now()
    order by e.starts_at, e.id
  loop
    perform pg_catalog.pg_advisory_xact_lock(
      pg_catalog.hashtextextended(v_exam.id::text, 31031)
    );

    select coalesce(p.full_name, 'Code Axe')
    into v_author_name
    from public.profiles p
    where p.id = v_exam.created_by;
    v_author_name := coalesce(v_author_name, 'Code Axe');

    for v_question in
      select
        q.question_number,
        q.title,
        q.statement,
        q.points,
        q.question_options,
        k.correct_answer
      from public.exam_questions q
      left join public.exam_answer_keys k
        on k.exam_id = q.exam_id
       and k.question_number = q.question_number
      where q.exam_id = v_exam.id
        and nullif(pg_catalog.btrim(coalesce(q.statement, '')), '') is not null
      order by q.question_number
    loop
      if v_exam.answer_mode = 'multiple_choice' then
        v_answer_type := 'single_choice';
        v_options := coalesce(v_question.question_options, '[]'::jsonb);
        if pg_catalog.jsonb_typeof(v_options) <> 'array'
          or pg_catalog.jsonb_array_length(v_options) < 2
          or pg_catalog.jsonb_array_length(v_options) > 10 then
          continue;
        end if;
        if v_question.correct_answer is null
          or v_question.correct_answer < 1
          or v_question.correct_answer > pg_catalog.jsonb_array_length(v_options) then
          v_expected_answer := null;
          v_grading_mode := 'manual';
        else
          v_expected_answer := pg_catalog.to_jsonb(v_question.correct_answer::text);
          v_grading_mode := 'automatic';
        end if;
      else
        v_answer_type := 'answer_only';
        v_options := '[]'::jsonb;
        if v_question.correct_answer is null then
          v_expected_answer := null;
          v_grading_mode := 'manual';
        else
          v_expected_answer := pg_catalog.to_jsonb(v_question.correct_answer);
          v_grading_mode := 'automatic';
        end if;
      end if;

      v_problem_id := null;
      v_inserted := false;
      insert into public.problems (
        title,
        statement_md,
        answer_type,
        grading_mode,
        difficulty,
        default_points,
        visibility,
        status,
        author_name,
        created_by,
        legacy_exam_id,
        metadata,
        options
      ) values (
        coalesce(
          nullif(pg_catalog.btrim(v_question.title), ''),
          'سؤال ' || v_question.question_number::text || ' - ' || v_exam.title
        ),
        v_question.statement,
        v_answer_type,
        v_grading_mode,
        null,
        coalesce(v_question.points, 100),
        'public',
        'published',
        v_author_name,
        v_exam.created_by,
        v_exam.id,
        pg_catalog.jsonb_build_object(
          'source_exam_id', v_exam.id,
          'source_exam_title', v_exam.title,
          'source_question_number', v_question.question_number
        ),
        v_options
      )
      on conflict do nothing
      returning id into v_problem_id;

      if v_problem_id is not null then
        v_inserted := true;
      else
        select p.id
        into v_problem_id
        from public.problems p
        where p.legacy_exam_id = v_exam.id
          and p.metadata ->> 'source_question_number' = v_question.question_number::text
        limit 1;
      end if;

      if v_problem_id is null then
        continue;
      end if;

      insert into public.problem_private_data (
        problem_id,
        expected_answer,
        answer_options,
        rubric
      ) values (
        v_problem_id,
        v_expected_answer,
        v_options,
        '[]'::jsonb
      )
      on conflict (problem_id) do nothing;

      insert into public.exam_problems (
        exam_id,
        problem_id,
        problem_order,
        points,
        is_required,
        scoring_config
      ) values (
        v_exam.id,
        v_problem_id,
        v_question.question_number,
        coalesce(v_question.points, 100),
        true,
        '{}'::jsonb
      )
      on conflict do nothing;

      insert into public.problem_tag_links (problem_id, tag_id)
      select v_problem_id, t.id
      from public.problem_tags t
      where exists (
        select 1
        from pg_catalog.unnest(coalesce(v_exam.tags, array[]::text[])) as contest_tag(name)
        where pg_catalog.lower(pg_catalog.btrim(contest_tag.name)) = pg_catalog.lower(pg_catalog.btrim(t.name))
      )
      on conflict do nothing;

      if v_inserted then
        v_created := v_created + 1;
      end if;
    end loop;
  end loop;

  return v_created;
end;
$$;

revoke all on function public.archive_ended_contest_questions() from public, anon;
grant execute on function public.archive_ended_contest_questions() to authenticated;

-- get_public_contests previously omitted answer_mode, causing every contest to
-- load as short_answer for clients using this public RPC.
drop function if exists public.get_public_contests();
create function public.get_public_contests()
returns table (
  id uuid,
  title text,
  description text,
  starts_at timestamptz,
  duration_minutes integer,
  is_published boolean,
  answer_mode text,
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
    coalesce(e.answer_mode, 'short_answer'),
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

notify pgrst, 'reload schema';
commit;
