-- FarsiJudge migration 019: captain-managed teams.
-- Keep historical team registrations, attempts and results when a team is dissolved.
begin;

alter table public.teams
  add column if not exists disbanded_at timestamptz;

create or replace function public.remove_team_member(p_user_id uuid)
returns void
language plpgsql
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

  if p_user_id is null or p_user_id = v_uid then
    raise exception 'کاپیتان نمی‌تواند خودش را از این روش حذف کند؛ برای پایان دادن به تیم از گزینه انحلال استفاده کنید.';
  end if;

  select tm.team_id
  into v_team_id
  from public.team_members tm
  where tm.user_id = v_uid and tm.role = 'captain';

  if v_team_id is null then
    raise exception 'فقط کاپیتان تیم می‌تواند اعضا را حذف کند.';
  end if;

  perform 1
  from public.teams t
  where t.id = v_team_id and t.disbanded_at is null
  for update;

  if not found then
    raise exception 'تیم فعال پیدا نشد.';
  end if;

  if not exists (
    select 1
    from public.team_members tm
    where tm.team_id = v_team_id
      and tm.user_id = p_user_id
      and tm.role = 'member'
  ) then
    raise exception 'این کاربر عضو عادی تیم شما نیست.';
  end if;

  if exists (
    select 1
    from public.exam_team_registrations etr
    join public.exams e on e.id = etr.exam_id
    where etr.team_id = v_team_id
      and pg_catalog.now() < coalesce(
        e.end_at_override,
        e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)
      )
  ) then
    raise exception 'تا پایان مسابقه‌ای که تیم در آن ثبت‌نام کرده، امکان تغییر اعضا وجود ندارد.';
  end if;

  delete from public.team_members
  where team_id = v_team_id and user_id = p_user_id;
end;
$$;

create or replace function public.dissolve_team()
returns void
language plpgsql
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

  select tm.team_id
  into v_team_id
  from public.team_members tm
  where tm.user_id = v_uid and tm.role = 'captain';

  if v_team_id is null then
    raise exception 'فقط کاپیتان می‌تواند تیم را منحل کند.';
  end if;

  perform 1
  from public.teams t
  where t.id = v_team_id and t.disbanded_at is null
  for update;

  if not found then
    raise exception 'تیم فعال پیدا نشد.';
  end if;

  if exists (
    select 1
    from public.exam_team_registrations etr
    join public.exams e on e.id = etr.exam_id
    where etr.team_id = v_team_id
      and pg_catalog.now() < coalesce(
        e.end_at_override,
        e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)
      )
  ) then
    raise exception 'تا پایان مسابقه‌ای که تیم در آن ثبت‌نام کرده، امکان انحلال تیم وجود ندارد.';
  end if;

  update public.team_invitations
  set status = 'cancelled', responded_at = pg_catalog.now()
  where team_id = v_team_id and status = 'pending';

  -- Remove active memberships but retain the team row and historical contest data.
  delete from public.team_members
  where team_id = v_team_id;

  update public.teams
  set disbanded_at = pg_catalog.now()
  where id = v_team_id;
end;
$$;

revoke all on function public.remove_team_member(uuid) from public, anon;
revoke all on function public.dissolve_team() from public, anon;
grant execute on function public.remove_team_member(uuid) to authenticated;
grant execute on function public.dissolve_team() to authenticated;

commit;
