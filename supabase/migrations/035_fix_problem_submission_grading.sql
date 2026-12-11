-- Code Axe 035: fix ambiguous submission_id in the manual grading RPC.
-- Run after migration 034. Existing grades and audit events are preserved.
begin;

create or replace function public.grade_problem_submission(
  p_submission_id uuid,
  p_score numeric,
  p_feedback text default null,
  p_is_final boolean default true
)
returns table (
  submission_id uuid,
  status text,
  verdict text,
  score numeric,
  max_score numeric,
  feedback text
)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_submission public.problem_submissions%rowtype;
  v_problem public.problems%rowtype;
  v_verdict text;
  v_status text;
  v_feedback text := nullif(pg_catalog.btrim(p_feedback), '');
begin
  if v_uid is null then
    raise exception 'ابتدا وارد حساب کاربری شوید.';
  end if;
  if p_submission_id is null or p_score is null or p_score < 0 then
    raise exception 'امتیاز یا شناسهٔ ارسال معتبر نیست.';
  end if;
  if pg_catalog.char_length(coalesce(p_feedback, '')) > 4000 then
    raise exception 'بازخورد بیش از حد طولانی است.';
  end if;

  -- Locking the submission serializes grading attempts for the same ID.
  select * into v_submission
  from public.problem_submissions s
  where s.id = p_submission_id
  for update;
  if not found then
    raise exception 'ارسال پیدا نشد.';
  end if;

  select * into v_problem
  from public.problems p
  where p.id = v_submission.problem_id;
  if not found then
    raise exception 'مسئله پیدا نشد.';
  end if;
  if v_problem.created_by is distinct from v_uid
     and not coalesce((select public.is_admin()), false) then
    raise exception 'فقط طراح مسئله یا مدیر می‌تواند این پاسخ را تصحیح کند.';
  end if;
  if v_submission.status not in ('needs_review', 'finished') then
    raise exception 'وضعیت این ارسال قابل تصحیح دستی نیست.';
  end if;
  if p_score > v_submission.max_score then
    raise exception 'امتیاز نمی‌تواند از سقف امتیاز مسئله بیشتر باشد.';
  end if;

  v_verdict := case
    when not coalesce(p_is_final, true) then 'pending'
    when p_score >= v_submission.max_score then 'accepted'
    when p_score > 0 then 'partial'
    else 'wrong_answer'
  end;
  v_status := case when coalesce(p_is_final, true) then 'finished' else 'needs_review' end;

  -- Avoid an unqualified unique-conflict target: submission_id is also a PL/pgSQL
  -- OUT variable from RETURNS TABLE and PostgreSQL considers it ambiguous.
  -- The locked problem_submissions row prevents concurrent grade upserts
  -- for this same submission.
  update public.problem_manual_grades as mg
  set grader_id = v_uid,
      score = p_score,
      feedback = v_feedback,
      is_final = coalesce(p_is_final, true),
      graded_at = pg_catalog.now()
  where mg.submission_id = v_submission.id;

  if not found then
    insert into public.problem_manual_grades(
      submission_id, grader_id, score, feedback, is_final, graded_at
    )
    values (
      v_submission.id, v_uid, p_score, v_feedback,
      coalesce(p_is_final, true), pg_catalog.now()
    );
  end if;

  insert into public.problem_manual_grade_events(
    submission_id, grader_id, score, max_score, feedback, is_final
  ) values (
    v_submission.id, v_uid, p_score, v_submission.max_score, v_feedback, coalesce(p_is_final, true)
  );

  update public.problem_submissions as s
  set status = v_status,
      verdict = v_verdict,
      score = p_score,
      feedback = v_feedback,
      judged_at = case when coalesce(p_is_final, true) then pg_catalog.now() else null end
  where s.id = v_submission.id;

  return query
  select v_submission.id, v_status, v_verdict, p_score, v_submission.max_score, v_feedback;
end;
$$;

revoke all on function public.grade_problem_submission(uuid, numeric, text, boolean) from public, anon;
grant execute on function public.grade_problem_submission(uuid, numeric, text, boolean) to authenticated;

notify pgrst, 'reload schema';
commit;
