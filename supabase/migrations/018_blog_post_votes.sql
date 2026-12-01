-- FarsiJudge 018: secure upvotes and downvotes for published posts.
begin;

create table if not exists public.blog_post_votes (
  post_id uuid not null references public.blog_posts(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  vote smallint not null check (vote in (-1, 1)),
  created_at timestamptz not null default pg_catalog.now(),
  updated_at timestamptz not null default pg_catalog.now(),
  primary key (post_id, user_id)
);

create index if not exists blog_post_votes_post_vote_idx
  on public.blog_post_votes(post_id, vote);
create index if not exists blog_post_votes_user_idx
  on public.blog_post_votes(user_id);

alter table public.blog_post_votes enable row level security;

-- Vote records are accessible only through the guarded RPC functions below.
revoke all on public.blog_post_votes from public, anon, authenticated;

create or replace function public.vote_blog_post(
  p_post_id uuid,
  p_vote smallint
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
begin
  if v_uid is null then
    raise exception 'برای رأی دادن ابتدا وارد حساب کاربری شوید.';
  end if;

  if p_post_id is null or p_vote is null or p_vote not in (-1, 0, 1) then
    raise exception 'اطلاعات رأی معتبر نیست.';
  end if;

  if not exists (
    select 1
    from public.blog_posts p
    where p.id = p_post_id
      and p.is_published = true
  ) then
    raise exception 'مطلب منتشرشده پیدا نشد.';
  end if;

  if p_vote = 0 then
    delete from public.blog_post_votes
    where post_id = p_post_id and user_id = v_uid;
  else
    insert into public.blog_post_votes(post_id, user_id, vote)
    values (p_post_id, v_uid, p_vote)
    on conflict (post_id, user_id)
    do update set vote = excluded.vote, updated_at = pg_catalog.now();
  end if;
end;
$$;

revoke all on function public.vote_blog_post(uuid, smallint) from public, anon;
grant execute on function public.vote_blog_post(uuid, smallint) to authenticated;

-- Recreate the feed RPC with aggregate vote counts and the current viewer's vote.
drop function if exists public.get_public_blog_posts();

create function public.get_public_blog_posts()
returns table (
  id uuid,
  title text,
  slug text,
  excerpt text,
  content_html text,
  cover_image_url text,
  published_at timestamptz,
  created_at timestamptz,
  tags text[],
  upvotes integer,
  downvotes integer,
  my_vote smallint
)
language sql
stable
security definer
set search_path = ''
as $$
  select
    p.id,
    p.title,
    p.slug,
    p.excerpt,
    p.content_html,
    p.cover_image_url,
    p.published_at,
    p.created_at,
    coalesce(
      (
        select array_agg(t.name order by t.name)
        from public.blog_post_tags pt
        join public.blog_tags t on t.id = pt.tag_id
        where pt.post_id = p.id
      ),
      array[]::text[]
    ) as tags,
    (
      select count(*)::integer
      from public.blog_post_votes v
      where v.post_id = p.id and v.vote = 1
    ) as upvotes,
    (
      select count(*)::integer
      from public.blog_post_votes v
      where v.post_id = p.id and v.vote = -1
    ) as downvotes,
    (
      select v.vote
      from public.blog_post_votes v
      where v.post_id = p.id and v.user_id = (select auth.uid())
    ) as my_vote
  from public.blog_posts p
  where p.is_published = true
  order by coalesce(p.published_at, p.created_at) desc, p.created_at desc;
$$;

revoke all on function public.get_public_blog_posts() from public;
grant execute on function public.get_public_blog_posts() to anon, authenticated;

commit;
