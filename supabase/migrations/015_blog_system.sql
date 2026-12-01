-- Independent FarsiJudge blog: posts and tags are separate from contest tags.
create table if not exists public.blog_posts (
  id uuid primary key default gen_random_uuid(),
  title text not null check (char_length(btrim(title)) between 1 and 180),
  slug text not null unique check (char_length(btrim(slug)) between 1 and 180),
  excerpt text,
  content_html text not null default '',
  cover_image_url text,
  is_published boolean not null default false,
  published_at timestamptz,
  created_by uuid references auth.users(id) on delete set null default auth.uid(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.blog_tags (
  id uuid primary key default gen_random_uuid(),
  name text not null unique check (char_length(btrim(name)) between 1 and 48),
  slug text not null unique check (char_length(btrim(slug)) between 1 and 80),
  created_at timestamptz not null default now()
);

create table if not exists public.blog_post_tags (
  post_id uuid not null references public.blog_posts(id) on delete cascade,
  tag_id uuid not null references public.blog_tags(id) on delete cascade,
  primary key (post_id, tag_id)
);

create index if not exists blog_posts_publication_idx
  on public.blog_posts (is_published, published_at desc, created_at desc);
create index if not exists blog_post_tags_tag_idx
  on public.blog_post_tags (tag_id);

alter table public.blog_posts enable row level security;
alter table public.blog_tags enable row level security;
alter table public.blog_post_tags enable row level security;

revoke all on public.blog_posts, public.blog_tags, public.blog_post_tags from public, anon;
grant select, insert, update, delete on public.blog_posts, public.blog_tags, public.blog_post_tags to authenticated;

drop policy if exists blog_posts_read_authenticated on public.blog_posts;
create policy blog_posts_read_authenticated on public.blog_posts
  for select to authenticated
  using (is_published or (select public.is_admin()));

drop policy if exists blog_posts_insert_admin on public.blog_posts;
create policy blog_posts_insert_admin on public.blog_posts
  for insert to authenticated
  with check ((select public.is_admin()));

drop policy if exists blog_posts_update_admin on public.blog_posts;
create policy blog_posts_update_admin on public.blog_posts
  for update to authenticated
  using ((select public.is_admin()))
  with check ((select public.is_admin()));

drop policy if exists blog_posts_delete_admin on public.blog_posts;
create policy blog_posts_delete_admin on public.blog_posts
  for delete to authenticated
  using ((select public.is_admin()));

drop policy if exists blog_tags_read_authenticated on public.blog_tags;
create policy blog_tags_read_authenticated on public.blog_tags
  for select to authenticated using (true);

drop policy if exists blog_tags_insert_admin on public.blog_tags;
create policy blog_tags_insert_admin on public.blog_tags
  for insert to authenticated with check ((select public.is_admin()));

drop policy if exists blog_tags_update_admin on public.blog_tags;
create policy blog_tags_update_admin on public.blog_tags
  for update to authenticated using ((select public.is_admin()))
  with check ((select public.is_admin()));

drop policy if exists blog_tags_delete_admin on public.blog_tags;
create policy blog_tags_delete_admin on public.blog_tags
  for delete to authenticated using ((select public.is_admin()));

drop policy if exists blog_post_tags_read_authenticated on public.blog_post_tags;
create policy blog_post_tags_read_authenticated on public.blog_post_tags
  for select to authenticated
  using (
    exists (
      select 1 from public.blog_posts p
      where p.id = post_id and (p.is_published or (select public.is_admin()))
    )
  );

drop policy if exists blog_post_tags_insert_admin on public.blog_post_tags;
create policy blog_post_tags_insert_admin on public.blog_post_tags
  for insert to authenticated with check ((select public.is_admin()));

drop policy if exists blog_post_tags_delete_admin on public.blog_post_tags;
create policy blog_post_tags_delete_admin on public.blog_post_tags
  for delete to authenticated using ((select public.is_admin()));

-- Public response intentionally excludes created_by and every author/profile field.
create or replace function public.get_public_blog_posts()
returns table (
  id uuid,
  title text,
  slug text,
  excerpt text,
  content_html text,
  cover_image_url text,
  published_at timestamptz,
  created_at timestamptz,
  tags text[]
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
    ) as tags
  from public.blog_posts p
  where p.is_published = true
  order by coalesce(p.published_at, p.created_at) desc, p.created_at desc;
$$;

revoke all on function public.get_public_blog_posts() from public;
grant execute on function public.get_public_blog_posts() to anon, authenticated;
