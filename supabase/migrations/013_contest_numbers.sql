begin;

-- Keep the existing UUID primary key and all foreign-key relationships intact.
-- contest_number is the short, public-facing identifier (like a Codeforces ID).
create sequence if not exists public.exams_contest_number_seq as bigint start with 1;

alter table public.exams
  add column if not exists contest_number bigint;

with numbered as (
  select
    id,
    row_number() over (order by created_at asc nulls first, id asc)::bigint as number
  from public.exams
  where contest_number is null
)
update public.exams e
set contest_number = numbered.number
from numbered
where e.id = numbered.id;

select pg_catalog.setval(
  'public.exams_contest_number_seq'::regclass,
  coalesce(max(contest_number), 1),
  max(contest_number) is not null
)
from public.exams;

alter table public.exams
  alter column contest_number
  set default nextval('public.exams_contest_number_seq'::regclass);

alter sequence public.exams_contest_number_seq
  owned by public.exams.contest_number;

alter table public.exams
  alter column contest_number set not null;

do $$
begin
  if not exists (
    select 1
    from pg_catalog.pg_constraint
    where conrelid = 'public.exams'::regclass
      and conname = 'exams_contest_number_key'
  ) then
    alter table public.exams
      add constraint exams_contest_number_key unique (contest_number);
  end if;
end;
$$;

grant usage, select on sequence public.exams_contest_number_seq to authenticated;

-- Preserve the existing public feed contract and append the numeric ID.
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
  order by e.starts_at desc, e.contest_number desc;
$$;

revoke all on function public.get_public_contests() from public;
grant execute on function public.get_public_contests() to anon, authenticated;

commit;
