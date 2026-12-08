-- Move textual questions from ended public contests into the public problem bank.
-- Safe to run once after migrations 011, 021, 022, 027, 028, 029 and 030.
begin;

-- Keep the existing five-point internal range but expose only Easy / Medium / Hard.
update public.problems
set difficulty = case
  when difficulty <= 2 then 1
  when difficulty = 3 then 3
  else 5
end
where difficulty is not null
  and difficulty not in (1, 3, 5);

-- The archive marker is also the idempotency key for each source contest question.
create unique index if not exists problems_legacy_exam_question_uidx
  on public.problems (legacy_exam_id, (metadata ->> 'source_question_number'))
  where legacy_exam_id is not null
    and metadata ? 'source_question_number';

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
  -- Authenticated callers must be contest managers. The scheduled job has no
  -- end-user JWT and is permitted to perform the same archival task.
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
      and coalesce(
        e.end_at_override,
        e.starts_at + (e.duration_minutes * interval '1 minute')
      ) <= pg_catalog.now()
    order by e.starts_at, e.id
  loop
    -- One transaction at a time imports a given exam; repeated calls are harmless.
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

      -- Reuse existing problem tags when a contest tag has the same name.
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

-- On Supabase projects with pg_cron enabled, run the archive every minute even
-- when nobody has the website open. The app also calls the RPC periodically as
-- a fallback on projects where pg_cron is not enabled.
do $$
declare
  v_job_exists boolean := false;
  v_job_id bigint;
begin
  if exists (
    select 1 from pg_catalog.pg_extension where extname = 'pg_cron'
  ) then
    begin
      execute 'select exists (select 1 from cron.job where jobname = ''code-axe-archive-ended-contest-questions'')'
        into strict v_job_exists;
    exception
      when undefined_table or undefined_function then
        v_job_exists := false;
      when others then
        raise notice 'pg_cron is installed but its job table is not accessible; app polling remains enabled.';
        v_job_exists := true;
    end;

    if not v_job_exists then
      begin
        execute 'select cron.schedule(''code-axe-archive-ended-contest-questions'', ''* * * * *'', ''select public.archive_ended_contest_questions();'')'
          into v_job_id;
      exception
        when undefined_table or undefined_function or insufficient_privilege then
          raise notice 'Could not schedule pg_cron automatically; app polling remains enabled.';
      end;
    end if;
  end if;
end;
$$;

commit;
