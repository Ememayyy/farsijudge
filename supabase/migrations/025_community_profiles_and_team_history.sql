-- Code Axe 025: public profiles, avatars, handle search and durable team registration history.
-- Run once after migration 024 in Supabase SQL Editor.
begin;

-- Extra profile fields used by the public profile and its privacy controls.
alter table public.profiles
  add column if not exists headline text,
  add column if not exists currently_learning text,
  add column if not exists favorite_topics text[] not null default '{}',
  add column if not exists profile_visibility boolean not null default true,
  add column if not exists show_contest_history boolean not null default true;

-- Validate public profile fields at the database boundary.
do $$
begin
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.profiles'::regclass and conname = 'profiles_headline_length'
  ) then
    alter table public.profiles add constraint profiles_headline_length
      check (headline is null or char_length(headline) <= 100);
  end if;
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.profiles'::regclass and conname = 'profiles_currently_learning_length'
  ) then
    alter table public.profiles add constraint profiles_currently_learning_length
      check (currently_learning is null or char_length(currently_learning) <= 100);
  end if;
  if not exists (
    select 1 from pg_catalog.pg_constraint
    where conrelid = 'public.profiles'::regclass and conname = 'profiles_favorite_topics_count'
  ) then
    alter table public.profiles add constraint profiles_favorite_topics_count
      check (pg_catalog.cardinality(favorite_topics) <= 8);
  end if;
end;
$$;

-- Public bucket; uploads are constrained to the authenticated user's own folder.
insert into storage.buckets(id, name, public, file_size_limit, allowed_mime_types)
values ('profile-avatars', 'profile-avatars', true, 2097152, array['image/jpeg','image/png','image/webp']::text[])
on conflict (id) do update
set public = excluded.public,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists profile_avatars_public_read on storage.objects;
create policy profile_avatars_public_read
on storage.objects for select to public
using (bucket_id = 'profile-avatars');

drop policy if exists profile_avatars_owner_insert on storage.objects;
create policy profile_avatars_owner_insert
on storage.objects for insert to authenticated
with check (
  bucket_id = 'profile-avatars'
  and (storage.foldername(name))[1] = (select auth.uid())::text
);

drop policy if exists profile_avatars_owner_update on storage.objects;
create policy profile_avatars_owner_update
on storage.objects for update to authenticated
using (
  bucket_id = 'profile-avatars'
  and (storage.foldername(name))[1] = (select auth.uid())::text
)
with check (
  bucket_id = 'profile-avatars'
  and (storage.foldername(name))[1] = (select auth.uid())::text
);

drop policy if exists profile_avatars_owner_delete on storage.objects;
create policy profile_avatars_owner_delete
on storage.objects for delete to authenticated
using (
  bucket_id = 'profile-avatars'
  and (storage.foldername(name))[1] = (select auth.uid())::text
);

-- Profile extras are only editable by the owner through this guarded RPC.
create or replace function public.update_my_profile_extras(
  p_headline text,
  p_currently_learning text,
  p_favorite_topics text[],
  p_profile_visibility boolean,
  p_show_contest_history boolean
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_topics text[] := coalesce(p_favorite_topics, '{}'::text[]);
begin
  if v_uid is null then
    raise exception 'ابتدا وارد حساب کاربری شوید.';
  end if;
  if pg_catalog.char_length(coalesce(pg_catalog.btrim(p_headline), '')) > 100
     or pg_catalog.char_length(coalesce(pg_catalog.btrim(p_currently_learning), '')) > 100
     or pg_catalog.cardinality(v_topics) > 8
     or exists (
       select 1 from pg_catalog.unnest(v_topics) as topic
       where pg_catalog.char_length(pg_catalog.btrim(topic)) < 1
          or pg_catalog.char_length(pg_catalog.btrim(topic)) > 32
     ) then
    raise exception 'اطلاعات تکمیلی پروفایل معتبر نیست یا بیش از حد طول دارد.';
  end if;
  if p_profile_visibility is null or p_show_contest_history is null then
    raise exception 'تنظیمات حریم خصوصی معتبر نیست.';
  end if;

  update public.profiles
  set headline = nullif(pg_catalog.btrim(p_headline), ''),
      currently_learning = nullif(pg_catalog.btrim(p_currently_learning), ''),
      favorite_topics = coalesce(
        (select array_agg(distinct pg_catalog.btrim(topic) order by pg_catalog.btrim(topic))
         from pg_catalog.unnest(v_topics) as topic),
        '{}'::text[]
      ),
      profile_visibility = p_profile_visibility,
      show_contest_history = p_show_contest_history,
      updated_at = pg_catalog.now()
  where id = v_uid;

  if not found then
    raise exception 'پروفایل کاربر پیدا نشد.';
  end if;
end;
$$;
revoke all on function public.update_my_profile_extras(text, text, text[], boolean, boolean) from public, anon;
grant execute on function public.update_my_profile_extras(text, text, text[], boolean, boolean) to authenticated;

-- Capture team members at the exact moment the team enters a contest. This table deliberately
-- has no FK to team_members, teams, or auth.users so leaving/dissolving/deleting those rows
-- cannot erase the historical registration snapshot.
create table if not exists public.team_registration_members (
  exam_id uuid not null references public.exams(id) on delete cascade,
  team_id uuid not null,
  user_id uuid not null,
  username_snapshot text not null,
  display_name_snapshot text not null,
  team_name_snapshot text not null,
  member_role text not null check (member_role in ('captain','member')),
  registered_at timestamptz not null,
  primary key (exam_id, team_id, user_id)
);
create index if not exists team_registration_members_user_idx
  on public.team_registration_members(user_id, registered_at desc);
create index if not exists team_registration_members_exam_idx
  on public.team_registration_members(exam_id, team_id);

alter table public.team_registration_members enable row level security;
revoke all on public.team_registration_members from public, anon, authenticated;

-- Backfill registrations while their active roster is still available.
insert into public.team_registration_members(
  exam_id, team_id, user_id, username_snapshot, display_name_snapshot,
  team_name_snapshot, member_role, registered_at
)
select
  etr.exam_id,
  etr.team_id,
  tm.user_id,
  coalesce(nullif(pg_catalog.btrim(p.username), ''), 'user'),
  coalesce(nullif(pg_catalog.btrim(p.full_name), ''), nullif(pg_catalog.btrim(p.username), ''), 'شرکت‌کننده'),
  t.name,
  tm.role,
  etr.registered_at
from public.exam_team_registrations etr
join public.teams t on t.id = etr.team_id
join public.team_members tm on tm.team_id = etr.team_id
left join public.profiles p on p.id = tm.user_id
on conflict (exam_id, team_id, user_id) do nothing;

-- For registrations belonging to teams dissolved before this migration, their roster may
-- already have been deleted. Recover the captain at minimum from the retained teams row.
insert into public.team_registration_members(
  exam_id, team_id, user_id, username_snapshot, display_name_snapshot,
  team_name_snapshot, member_role, registered_at
)
select
  etr.exam_id,
  etr.team_id,
  t.captain_id,
  coalesce(nullif(pg_catalog.btrim(p.username), ''), 'user'),
  coalesce(nullif(pg_catalog.btrim(p.full_name), ''), nullif(pg_catalog.btrim(p.username), ''), 'کاپیتان تیم'),
  t.name,
  'captain',
  etr.registered_at
from public.exam_team_registrations etr
join public.teams t on t.id = etr.team_id
left join public.profiles p on p.id = t.captain_id
where not exists (
  select 1 from public.team_registration_members trm
  where trm.exam_id = etr.exam_id and trm.team_id = etr.team_id
)
on conflict (exam_id, team_id, user_id) do nothing;

create or replace function public.capture_team_registration_members()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_team_name text;
  v_count integer;
  v_captain uuid;
begin
  select t.name, t.captain_id into v_team_name, v_captain
  from public.teams t
  where t.id = new.team_id;
  if v_team_name is null then
    raise exception 'تیم ثبت‌نام‌شده پیدا نشد.';
  end if;

  insert into public.team_registration_members(
    exam_id, team_id, user_id, username_snapshot, display_name_snapshot,
    team_name_snapshot, member_role, registered_at
  )
  select
    new.exam_id,
    new.team_id,
    tm.user_id,
    coalesce(nullif(pg_catalog.btrim(p.username), ''), 'user'),
    coalesce(nullif(pg_catalog.btrim(p.full_name), ''), nullif(pg_catalog.btrim(p.username), ''), 'شرکت‌کننده'),
    v_team_name,
    tm.role,
    new.registered_at
  from public.team_members tm
  left join public.profiles p on p.id = tm.user_id
  where tm.team_id = new.team_id
  on conflict (exam_id, team_id, user_id) do nothing;

  get diagnostics v_count = row_count;
  if v_count = 0 then
    insert into public.team_registration_members(
      exam_id, team_id, user_id, username_snapshot, display_name_snapshot,
      team_name_snapshot, member_role, registered_at
    )
    select
      new.exam_id, new.team_id, v_captain,
      coalesce(nullif(pg_catalog.btrim(p.username), ''), 'user'),
      coalesce(nullif(pg_catalog.btrim(p.full_name), ''), nullif(pg_catalog.btrim(p.username), ''), 'کاپیتان تیم'),
      v_team_name, 'captain', new.registered_at
    from public.profiles p
    where p.id = v_captain
    on conflict (exam_id, team_id, user_id) do nothing;
  end if;
  return new;
end;
$$;

drop trigger if exists exam_team_registration_snapshot on public.exam_team_registrations;
create trigger exam_team_registration_snapshot
after insert on public.exam_team_registrations
for each row execute function public.capture_team_registration_members();

-- A genuine cancellation removes the snapshot; merely leaving or dissolving a team does not.
create or replace function public.clear_team_registration_snapshot()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  delete from public.team_registration_members
  where exam_id = old.exam_id and team_id = old.team_id;
  return old;
end;
$$;

drop trigger if exists exam_team_registration_snapshot_delete on public.exam_team_registrations;
create trigger exam_team_registration_snapshot_delete
after delete on public.exam_team_registrations
for each row execute function public.clear_team_registration_snapshot();

-- Search only public profiles by username prefix, in the same lightweight style as Codeforces handle search.
create or replace function public.search_public_profiles(p_query text, p_limit integer default 8)
returns table (
  username text,
  full_name text,
  avatar_path text,
  country_code text,
  city text,
  organization text
)
language sql
stable
security definer
set search_path = ''
as $$
  select p.username, p.full_name, p.avatar_path, p.country_code, p.city, p.organization
  from public.profiles p
  where p.profile_visibility is true
    and p.username is not null
    and pg_catalog.length(pg_catalog.btrim(pg_catalog.regexp_replace(coalesce(p_query, ''), '^@', ''))) between 2 and 24
    and pg_catalog.left(pg_catalog.lower(p.username), pg_catalog.length(pg_catalog.btrim(pg_catalog.regexp_replace(p_query, '^@', ''))))
        = pg_catalog.lower(pg_catalog.btrim(pg_catalog.regexp_replace(p_query, '^@', '')))
  order by case when pg_catalog.lower(p.username) = pg_catalog.lower(pg_catalog.btrim(pg_catalog.regexp_replace(p_query, '^@', ''))) then 0 else 1 end,
           pg_catalog.lower(p.username)
  limit greatest(1, least(coalesce(p_limit, 8), 12));
$$;
revoke all on function public.search_public_profiles(text, integer) from public;
grant execute on function public.search_public_profiles(text, integer) to anon, authenticated;

create or replace function public.get_public_profile(p_username text)
returns table (
  id uuid,
  username text,
  full_name text,
  role text,
  country_code text,
  city text,
  organization text,
  bio text,
  website_url text,
  github_handle text,
  codeforces_handle text,
  avatar_path text,
  headline text,
  currently_learning text,
  favorite_topics text[],
  is_verified boolean,
  created_at timestamptz,
  show_contest_history boolean
)
language sql
stable
security definer
set search_path = ''
as $$
  select
    p.id,
    p.username,
    p.full_name,
    p.role::text,
    p.country_code,
    p.city,
    p.organization,
    p.bio,
    p.website_url,
    p.github_handle,
    p.codeforces_handle,
    p.avatar_path,
    p.headline,
    p.currently_learning,
    p.favorite_topics,
    coalesce((p.account_features ->> 'verified')::boolean, false) as is_verified,
    u.created_at,
    p.show_contest_history
  from public.profiles p
  left join auth.users u on u.id = p.id
  where pg_catalog.lower(p.username) = pg_catalog.lower(pg_catalog.btrim(pg_catalog.regexp_replace(coalesce(p_username, ''), '^@', '')))
    and (p.profile_visibility is true or p.id = (select auth.uid()));
$$;
revoke all on function public.get_public_profile(text) from public;
grant execute on function public.get_public_profile(text) to anon, authenticated;

-- Public contest history combines individual registrations and team snapshots. Scores are
-- returned only after the contest deadline or an explicitly configured results release time.
create or replace function public.get_public_profile_contest_history(p_username text)
returns table (
  exam_id uuid,
  contest_number bigint,
  title text,
  starts_at timestamptz,
  registered_at timestamptz,
  team_name text,
  score numeric,
  max_score numeric,
  correct_count integer,
  question_count integer,
  is_team boolean
)
language sql
stable
security definer
set search_path = ''
as $$
  with target as (
    select p.id, p.show_contest_history
    from public.profiles p
    where pg_catalog.lower(p.username) = pg_catalog.lower(pg_catalog.btrim(pg_catalog.regexp_replace(coalesce(p_username, ''), '^@', '')))
      and (p.profile_visibility is true or p.id = (select auth.uid()))
  ),
  individual_rows as (
    select
      e.id as exam_id,
      e.contest_number,
      e.title,
      e.starts_at,
      er.registered_at,
      null::text as team_name,
      case when pg_catalog.now() >= greatest(coalesce(e.results_release_at, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)) then result.score else null end as score,
      case when pg_catalog.now() >= greatest(coalesce(e.results_release_at, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)) then result.max_score else null end as max_score,
      case when pg_catalog.now() >= greatest(coalesce(e.results_release_at, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)) then result.correct_count else null end as correct_count,
      case when pg_catalog.now() >= greatest(coalesce(e.results_release_at, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)) then result.question_count else null end as question_count,
      false as is_team
    from target t
    join public.exam_registrations er on er.user_id = t.id
    join public.exams e on e.id = er.exam_id and e.is_published is true and e.is_virtual is false
    left join public.exam_results result on result.exam_id = e.id and result.user_id = t.id and result.team_id is null
    where t.show_contest_history is true or t.id = (select auth.uid())
  ),
  team_rows as (
    select
      e.id as exam_id,
      e.contest_number,
      e.title,
      e.starts_at,
      trm.registered_at,
      trm.team_name_snapshot as team_name,
      case when pg_catalog.now() >= greatest(coalesce(e.results_release_at, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)) then result.score else null end as score,
      case when pg_catalog.now() >= greatest(coalesce(e.results_release_at, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)) then result.max_score else null end as max_score,
      case when pg_catalog.now() >= greatest(coalesce(e.results_release_at, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)) then result.correct_count else null end as correct_count,
      case when pg_catalog.now() >= greatest(coalesce(e.results_release_at, e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)), e.starts_at + pg_catalog.make_interval(mins => e.duration_minutes)) then result.question_count else null end as question_count,
      true as is_team
    from target t
    join public.team_registration_members trm on trm.user_id = t.id
    join public.exam_team_registrations etr on etr.exam_id = trm.exam_id and etr.team_id = trm.team_id
    join public.exams e on e.id = etr.exam_id and e.is_published is true and e.is_virtual is false
    left join public.exam_results result on result.exam_id = e.id and result.team_id = etr.team_id
    where t.show_contest_history is true or t.id = (select auth.uid())
  )
  select * from individual_rows
  union all
  select * from team_rows
  order by starts_at desc, registered_at desc;
$$;
revoke all on function public.get_public_profile_contest_history(text) from public;
grant execute on function public.get_public_profile_contest_history(text) to anon, authenticated;

-- Keep public participant counts stable after a member leaves or a team dissolves.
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
    union
    select trm.exam_id, trm.user_id
    from public.team_registration_members trm
    join public.exams e on e.id = trm.exam_id
    where e.is_published is true and e.is_virtual is false
  )
  select e.id, count(rp.user_id)
  from public.exams e
  left join registered_people rp on rp.exam_id = e.id
  where e.is_published is true and e.is_virtual is false
  group by e.id;
$$;
revoke all on function public.get_contest_participant_counts() from public;
grant execute on function public.get_contest_participant_counts() to anon, authenticated;

-- Use registration-time snapshots for contest participant directories too.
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
  select * from (
    select
      coalesce(nullif(pg_catalog.btrim(p.full_name), ''), nullif(p.username, ''), 'شرکت‌کننده') as display_name,
      coalesce(nullif(pg_catalog.btrim(p.username), ''), 'user') as username,
      null::text as team_name,
      er.registered_at
    from public.exam_registrations er
    join public.exams e on e.id = er.exam_id and e.is_published is true and e.is_virtual is false
    join public.profiles p on p.id = er.user_id
    where er.exam_id = p_exam_id

    union all

    select
      trm.display_name_snapshot,
      trm.username_snapshot,
      trm.team_name_snapshot,
      trm.registered_at
    from public.team_registration_members trm
    join public.exams e on e.id = trm.exam_id and e.is_published is true and e.is_virtual is false
    where trm.exam_id = p_exam_id
  ) participant_rows
  order by participant_rows.registered_at asc, participant_rows.username asc;
$$;
revoke all on function public.get_contest_participants(uuid) from public;
grant execute on function public.get_contest_participants(uuid) to anon, authenticated;

commit;