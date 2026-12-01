begin;

-- New questions start at 500 points unless the contest author chooses another value.
-- Existing question scores are intentionally preserved.
alter table public.exam_questions
  alter column points set default 500;

-- Only contest managers can inspect problem rows at all times. Registered
-- competitors may read them only while their contest is actually running.
-- The SECURITY DEFINER function checks registrations independently of RLS.
create or replace function public.can_view_exam_questions(p_exam_id uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select
    (select public.can_manage_exam(p_exam_id))
    or exists (
      select 1
      from public.exams e
      where e.id = p_exam_id
        and e.is_published is true
        and pg_catalog.now() >= e.starts_at
        and pg_catalog.now() < coalesce(
          e.end_at_override,
          e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)
        )
        and (
          exists (
            select 1
            from public.exam_registrations er
            where er.exam_id = e.id
              and er.user_id = (select auth.uid())
          )
          or exists (
            select 1
            from public.exam_team_registrations etr
            join public.team_members tm on tm.team_id = etr.team_id
            where etr.exam_id = e.id
              and tm.user_id = (select auth.uid())
          )
        )
    );
$$;

revoke all on function public.can_view_exam_questions(uuid) from public, anon;
grant execute on function public.can_view_exam_questions(uuid) to authenticated;

alter table public.exam_questions enable row level security;

-- A permissive policy provides the intended access path; the restrictive
-- policy intersects with every older SELECT/ALL policy, closing any legacy
-- permissive policy that allowed registered users to read before the start.
drop policy if exists exam_questions_active_access on public.exam_questions;
create policy exam_questions_active_access
on public.exam_questions
as permissive
for select
to authenticated
using ((select public.can_view_exam_questions(exam_id)));

drop policy if exists exam_questions_active_access_guard on public.exam_questions;
create policy exam_questions_active_access_guard
on public.exam_questions
as restrictive
for select
to authenticated
using ((select public.can_view_exam_questions(exam_id)));

-- Anonymous users must use the separately guarded post-contest review RPC.
revoke select on public.exam_questions from public, anon;
grant select on public.exam_questions to authenticated;

commit;
