-- Code Axe 027: public problem bank, safe editor access and server-side practice submissions.
-- Run after migration 026 in Supabase SQL Editor.
begin;

-- Multiple-choice options are public statement data; answer keys stay in problem_private_data.
alter table public.problems
  add column if not exists options jsonb not null default '[]'::jsonb;

do $$
begin
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.problems'::regclass and conname = 'problems_options_array'
  ) then
    alter table public.problems add constraint problems_options_array
      check (pg_catalog.jsonb_typeof(options) = 'array');
  end if;
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.problems'::regclass and conname = 'problems_slug_format'
  ) then
    alter table public.problems add constraint problems_slug_format
      check (slug is null or slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$');
  end if;
end;
$$;

-- Save the private answer key only when the caller owns the problem or is an administrator.
create or replace function public.set_problem_private_data(
  p_problem_id uuid,
  p_expected_answer jsonb,
  p_answer_tolerance numeric default null,
  p_rubric jsonb default '[]'::jsonb
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_problem public.problems%rowtype;
begin
  if v_uid is null then
    raise exception 'برای ذخیره کلید پاسخ ابتدا وارد حساب کاربری شوید.';
  end if;

  select * into v_problem
  from public.problems p
  where p.id = p_problem_id
  for update;

  if not found or (v_problem.created_by <> v_uid and not (select public.is_admin())) then
    raise exception 'اجازه ویرایش کلید پاسخ این مسئله را ندارید.';
  end if;

  if v_problem.grading_mode = 'automatic' and p_expected_answer is null then
    raise exception 'برای تصحیح خودکار باید پاسخ صحیح ثبت شود.';
  end if;
  if p_answer_tolerance is not null and p_answer_tolerance < 0 then
    raise exception 'تلورانس پاسخ نمی‌تواند منفی باشد.';
  end if;
  if p_rubric is not null and pg_catalog.jsonb_typeof(p_rubric) <> 'array' then
    raise exception 'معیارهای تصحیح باید به‌صورت فهرست ثبت شوند.';
  end if;

  if v_problem.answer_type in ('single_choice', 'multiple_choice')
     and (pg_catalog.jsonb_array_length(v_problem.options) < 2 or pg_catalog.jsonb_array_length(v_problem.options) > 10) then
    raise exception 'برای سؤال تستی باید بین دو تا ده گزینه ثبت شود.';
  end if;

  if v_problem.grading_mode = 'automatic' then
    if v_problem.answer_type = 'answer_only' and pg_catalog.jsonb_typeof(p_expected_answer) not in ('number', 'string') then
      raise exception 'پاسخ صحیح این نوع مسئله باید عددی باشد.';
    elsif v_problem.answer_type = 'single_choice' and pg_catalog.jsonb_typeof(p_expected_answer) <> 'string' then
      raise exception 'پاسخ صحیح سؤال تک‌گزینه‌ای باید شناسه گزینه باشد.';
    elsif v_problem.answer_type = 'multiple_choice' and pg_catalog.jsonb_typeof(p_expected_answer) <> 'array' then
      raise exception 'پاسخ صحیح سؤال چندگزینه‌ای باید فهرست شناسه گزینه‌ها باشد.';
    elsif v_problem.answer_type = 'short_answer' and pg_catalog.jsonb_typeof(p_expected_answer) <> 'string' then
      raise exception 'پاسخ صحیح سؤال کوتاه‌پاسخ باید متنی باشد.';
    elsif v_problem.answer_type not in ('answer_only', 'single_choice', 'multiple_choice', 'short_answer') then
      raise exception 'تصحیح خودکار برای این نوع پاسخ هنوز فعال نشده است.';
    end if;

    if v_problem.answer_type = 'single_choice' then
      if coalesce(p_expected_answer #>> '{}', '') !~ '^[1-9][0-9]*$' then
        raise exception 'شناسه گزینه صحیح برای سؤال تک‌گزینه‌ای معتبر نیست.';
      end if;
      if pg_catalog.length(p_expected_answer #>> '{}') > 2 then
        raise exception 'شناسه گزینه صحیح برای سؤال تک‌گزینه‌ای معتبر نیست.';
      end if;
      if (p_expected_answer #>> '{}')::integer > pg_catalog.jsonb_array_length(v_problem.options) then
        raise exception 'شناسه گزینه صحیح برای سؤال تک‌گزینه‌ای معتبر نیست.';
      end if;
    elsif v_problem.answer_type = 'multiple_choice' then
      if pg_catalog.jsonb_array_length(p_expected_answer) = 0
         or exists (
           select 1
           from pg_catalog.jsonb_array_elements_text(p_expected_answer) as selected(value)
           where case
             when selected.value ~ '^[1-9][0-9]*$' and pg_catalog.length(selected.value) <= 2
               then selected.value::integer > pg_catalog.jsonb_array_length(v_problem.options)
             else true
           end
         ) then
        raise exception 'شناسه گزینه‌های صحیح برای سؤال چندگزینه‌ای معتبر نیست.';
      end if;
    end if;
  end if;

  insert into public.problem_private_data(problem_id, expected_answer, answer_tolerance, rubric, judge_provider, updated_at)
  values (p_problem_id, p_expected_answer, p_answer_tolerance, coalesce(p_rubric, '[]'::jsonb), 'builtin', pg_catalog.now())
  on conflict (problem_id) do update
    set expected_answer = excluded.expected_answer,
        answer_tolerance = excluded.answer_tolerance,
        rubric = excluded.rubric,
        judge_provider = 'builtin',
        updated_at = pg_catalog.now();
end;
$$;
revoke all on function public.set_problem_private_data(uuid, jsonb, numeric, jsonb) from public, anon;
grant execute on function public.set_problem_private_data(uuid, jsonb, numeric, jsonb) to authenticated;

-- Return a private answer key to its author only; ordinary readers never receive it.
create or replace function public.get_problem_editor_private_data(p_problem_id uuid)
returns table (
  expected_answer jsonb,
  answer_tolerance numeric,
  rubric jsonb
)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
begin
  if v_uid is null or not exists (
    select 1 from public.problems p
    where p.id = p_problem_id
      and (p.created_by = v_uid or (select public.is_admin()))
  ) then
    raise exception 'اجازه مشاهده کلید پاسخ این مسئله را ندارید.';
  end if;

  return query
  select d.expected_answer, d.answer_tolerance, d.rubric
  from public.problem_private_data d
  where d.problem_id = p_problem_id;
end;
$$;
revoke all on function public.get_problem_editor_private_data(uuid) from public, anon;
grant execute on function public.get_problem_editor_private_data(uuid) to authenticated;

-- Check practice answers inside the database; never return expected_answer to the browser.
create or replace function public.submit_practice_problem_answer(
  p_problem_id uuid,
  p_answer_text text default null,
  p_answer_data jsonb default null
)
returns table (
  submission_id uuid,
  status text,
  verdict text,
  score numeric,
  max_score numeric,
  feedback text,
  submitted_at timestamptz
)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_problem public.problems%rowtype;
  v_private public.problem_private_data%rowtype;
  v_expected_text text;
  v_answer_text text := pg_catalog.btrim(coalesce(p_answer_text, ''));
  v_expected_numeric numeric;
  v_answer_numeric numeric;
  v_correct boolean := false;
  v_status text;
  v_verdict text;
  v_score numeric := 0;
  v_feedback text;
  v_id uuid;
  v_expected_set jsonb;
  v_answer_set jsonb;
  v_recent_count integer;
  v_daily_count integer;
begin
  if v_uid is null then
    raise exception 'برای ارسال پاسخ ابتدا وارد حساب کاربری شوید.';
  end if;

  select * into v_problem
  from public.problems p
  where p.id = p_problem_id
    and p.status = 'published'
    and p.visibility = 'public';

  if not found then
    raise exception 'مسئله پیدا نشد یا در دسترس عموم نیست.';
  end if;
  -- Serialize attempts for this account/problem pair before checking rate limits.
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(v_uid::text || ':' || p_problem_id::text, 0)
  );
  select
    count(*) filter (where s.submitted_at >= pg_catalog.now() - interval '1 hour')::integer,
    count(*)::integer
  into v_recent_count, v_daily_count
  from public.problem_submissions s
  where s.problem_id = p_problem_id
    and s.user_id = v_uid
    and s.attempt_mode = 'practice'
    and s.submitted_at >= pg_catalog.now() - interval '24 hours';

  if v_recent_count >= 15 then
    raise exception 'برای جلوگیری از حدس‌زدن پاسخ، حداکثر ۱۵ ارسال در هر ساعت مجاز است.';
  end if;
  if v_daily_count >= 80 then
    raise exception 'سهمیه روزانه ارسال این مسئله به پایان رسیده است.';
  end if;

  if v_problem.answer_type in ('single_choice', 'multiple_choice')
     and (pg_catalog.jsonb_array_length(v_problem.options) < 2 or pg_catalog.jsonb_array_length(v_problem.options) > 10) then
    raise exception 'گزینه‌های این مسئله به‌درستی توسط طراح تنظیم نشده‌اند.';
  end if;
  if v_problem.answer_type in ('code', 'output_only', 'file_upload') then
    raise exception 'ارسال کد، خروجی یا فایل تا زمان راه‌اندازی Judge امن فعال نیست.';
  end if;
  if v_problem.answer_type not in ('answer_only', 'single_choice', 'multiple_choice', 'short_answer', 'essay') then
    raise exception 'نوع پاسخ این مسئله پشتیبانی نمی‌شود.';
  end if;
  if v_problem.answer_type <> 'multiple_choice' and v_answer_text = '' then
    raise exception 'پاسخ نمی‌تواند خالی باشد.';
  end if;
  if v_problem.answer_type = 'multiple_choice' then
    if p_answer_data is null or pg_catalog.jsonb_typeof(p_answer_data) <> 'array' then
      raise exception 'پاسخ چندگزینه‌ای باید فهرست گزینه‌ها باشد.';
    end if;
    if pg_catalog.jsonb_array_length(p_answer_data) = 0
       or pg_catalog.jsonb_array_length(p_answer_data) > pg_catalog.jsonb_array_length(v_problem.options) then
      raise exception 'تعداد گزینه‌های انتخاب‌شده معتبر نیست.';
    end if;
    if exists (
      select 1
      from pg_catalog.jsonb_array_elements_text(p_answer_data) as selected(value)
      where case
        when selected.value ~ '^[1-9][0-9]*$' and pg_catalog.length(selected.value) <= 2
          then selected.value::integer > pg_catalog.jsonb_array_length(v_problem.options)
        else true
      end
    ) then
      raise exception 'شناسه گزینه انتخاب‌شده معتبر نیست.';
    end if;
  elsif v_problem.answer_type = 'single_choice' then
    if v_answer_text !~ '^[1-9][0-9]*$' then
      raise exception 'شناسه گزینه انتخاب‌شده معتبر نیست.';
    end if;
    if pg_catalog.length(v_answer_text) > 2 then
      raise exception 'شناسه گزینه انتخاب‌شده معتبر نیست.';
    end if;
    if v_answer_text::integer > pg_catalog.jsonb_array_length(v_problem.options) then
      raise exception 'شناسه گزینه انتخاب‌شده معتبر نیست.';
    end if;
  end if;
  if v_problem.answer_type = 'essay' and v_problem.grading_mode = 'automatic' then
    raise exception 'پاسخ تشریحی باید با تصحیح دستی یا ترکیبی تنظیم شود.';
  end if;

  select * into v_private
  from public.problem_private_data d
  where d.problem_id = p_problem_id;

  if v_problem.grading_mode = 'automatic' then
    if v_private.expected_answer is null then
      raise exception 'کلید پاسخ این مسئله هنوز توسط طراح تنظیم نشده است.';
    end if;

    if v_problem.answer_type = 'answer_only' then
      begin
        v_answer_numeric := v_answer_text::numeric;
        v_expected_numeric := (v_private.expected_answer #>> '{}')::numeric;
      exception when invalid_text_representation or numeric_value_out_of_range then
        raise exception 'پاسخ باید یک عدد معتبر باشد.';
      end;
      v_correct := pg_catalog.abs(v_answer_numeric - v_expected_numeric) <= coalesce(v_private.answer_tolerance, 0);
    elsif v_problem.answer_type in ('single_choice', 'short_answer') then
      v_expected_text := coalesce(v_private.expected_answer #>> '{}', '');
      v_correct := pg_catalog.lower(pg_catalog.regexp_replace(pg_catalog.btrim(v_answer_text), '[[:space:]]+', ' ', 'g'))
        = pg_catalog.lower(pg_catalog.regexp_replace(pg_catalog.btrim(v_expected_text), '[[:space:]]+', ' ', 'g'));
    elsif v_problem.answer_type = 'multiple_choice' then
      if pg_catalog.jsonb_typeof(v_private.expected_answer) <> 'array' then
        raise exception 'کلید پاسخ چندگزینه‌ای توسط طراح به‌درستی تنظیم نشده است.';
      end if;
      select coalesce(pg_catalog.jsonb_agg(to_jsonb(x) order by x), '[]'::jsonb) into v_expected_set
      from (
        select distinct pg_catalog.lower(pg_catalog.btrim(value)) as x
        from pg_catalog.jsonb_array_elements_text(v_private.expected_answer)
      ) normalized_expected;
      select coalesce(pg_catalog.jsonb_agg(to_jsonb(x) order by x), '[]'::jsonb) into v_answer_set
      from (
        select distinct pg_catalog.lower(pg_catalog.btrim(value)) as x
        from pg_catalog.jsonb_array_elements_text(p_answer_data)
      ) normalized_answer;
      v_correct := v_expected_set = v_answer_set;
    end if;

    v_status := 'finished';
    v_verdict := case when v_correct then 'accepted' else 'wrong_answer' end;
    v_score := case when v_correct then v_problem.default_points else 0 end;
    v_feedback := case when v_correct then 'پاسخ درست است.' else 'پاسخ ثبت شد؛ پاسخ صحیح نیست.' end;
  else
    v_status := 'needs_review';
    v_verdict := 'pending';
    v_score := 0;
    v_feedback := 'پاسخ ثبت شد و در صف بررسی طراح قرار گرفت.';
  end if;

  insert into public.problem_submissions(
    problem_id, user_id, attempt_mode, answer_type, answer_text, answer_data,
    judge_provider, status, verdict, score, max_score, feedback, judged_at
  ) values (
    p_problem_id, v_uid, 'practice', v_problem.answer_type,
    nullif(v_answer_text, ''), p_answer_data,
    'builtin', v_status, v_verdict, v_score, v_problem.default_points,
    v_feedback, case when v_status = 'finished' then pg_catalog.now() else null end
  ) returning id, problem_submissions.submitted_at into v_id, submitted_at;

  submission_id := v_id;
  status := v_status;
  verdict := v_verdict;
  score := v_score;
  max_score := v_problem.default_points;
  feedback := v_feedback;
  return next;
end;
$$;
revoke all on function public.submit_practice_problem_answer(uuid, text, jsonb) from public, anon;
grant execute on function public.submit_practice_problem_answer(uuid, text, jsonb) to authenticated;

-- A user's own history is readable without exposing answer keys or another user's submissions.
create or replace function public.get_my_problem_submissions(p_problem_id uuid default null)
returns table (
  id uuid,
  problem_id uuid,
  answer_type text,
  answer_text text,
  answer_data jsonb,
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
declare
  v_uid uuid := (select auth.uid());
begin
  if v_uid is null then
    raise exception 'برای مشاهده تاریخچه ارسال‌ها ابتدا وارد حساب کاربری شوید.';
  end if;

  return query
  select s.id, s.problem_id, s.answer_type, s.answer_text, s.answer_data,
    s.status, s.verdict, s.score, s.max_score, s.feedback, s.submitted_at
  from public.problem_submissions s
  where s.user_id = v_uid
    and (p_problem_id is null or s.problem_id = p_problem_id)
  order by s.submitted_at desc
  limit 100;
end;
$$;
revoke all on function public.get_my_problem_submissions(uuid) from public, anon;
grant execute on function public.get_my_problem_submissions(uuid) to authenticated;

commit;
