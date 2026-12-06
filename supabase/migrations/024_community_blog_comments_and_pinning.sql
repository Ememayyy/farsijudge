-- Code Axe 024: community-authored blog posts, admin pinning and public comments.
-- Run once after migration 023 in Supabase SQL Editor.
begin;

-- Every authenticated user may publish and manage their own posts. Admins retain full control.
-- Drafts remain visible only to their author and administrators.
drop policy if exists blog_posts_read_authenticated on public.blog_posts;
create policy blog_posts_read_authenticated on public.blog_posts
  for select to authenticated
  using (
    is_published
    or created_by = (select auth.uid())
    or (select public.is_admin())
  );

drop policy if exists blog_posts_insert_admin on public.blog_posts;
drop policy if exists blog_posts_update_admin on public.blog_posts;
drop policy if exists blog_posts_delete_admin on public.blog_posts;
drop policy if exists blog_posts_insert_owner on public.blog_posts;
drop policy if exists blog_posts_update_owner_or_admin on public.blog_posts;
drop policy if exists blog_posts_delete_owner_or_admin on public.blog_posts;

create policy blog_posts_insert_owner on public.blog_posts
  for insert to authenticated
  with check (
    (select auth.uid()) is not null
    and created_by = (select auth.uid())
  );

create policy blog_posts_update_owner_or_admin on public.blog_posts
  for update to authenticated
  using (
    created_by = (select auth.uid())
    or (select public.is_admin())
  )
  with check (
    created_by = (select auth.uid())
    or (select public.is_admin())
  );

create policy blog_posts_delete_owner_or_admin on public.blog_posts
  for delete to authenticated
  using (
    created_by = (select auth.uid())
    or (select public.is_admin())
  );

-- Authors may attach existing tags or create new ones through ensure_blog_tag().
drop policy if exists blog_tags_insert_admin on public.blog_tags;
drop policy if exists blog_tags_insert_authenticated on public.blog_tags;
create policy blog_tags_insert_authenticated on public.blog_tags
  for insert to authenticated
  with check ((select auth.uid()) is not null);

-- Post/tag links are writable only by the post owner or an administrator.
drop policy if exists blog_post_tags_insert_admin on public.blog_post_tags;
drop policy if exists blog_post_tags_delete_admin on public.blog_post_tags;
drop policy if exists blog_post_tags_insert_owner_or_admin on public.blog_post_tags;
drop policy if exists blog_post_tags_delete_owner_or_admin on public.blog_post_tags;

create policy blog_post_tags_insert_owner_or_admin on public.blog_post_tags
  for insert to authenticated
  with check (
    exists (
      select 1 from public.blog_posts p
      where p.id = post_id
        and (p.created_by = (select auth.uid()) or (select public.is_admin()))
    )
  );

create policy blog_post_tags_delete_owner_or_admin on public.blog_post_tags
  for delete to authenticated
  using (
    exists (
      select 1 from public.blog_posts p
      where p.id = post_id
        and (p.created_by = (select auth.uid()) or (select public.is_admin()))
    )
  );

-- Owners and administrators can also read tags attached to their own drafts.
drop policy if exists blog_post_tags_read_authenticated on public.blog_post_tags;
create policy blog_post_tags_read_authenticated on public.blog_post_tags
  for select to authenticated
  using (
    exists (
      select 1 from public.blog_posts p
      where p.id = post_id
        and (
          p.is_published
          or p.created_by = (select auth.uid())
          or (select public.is_admin())
        )
    )
  );

-- Safe tag creation: do not expose global tag updates to ordinary users.
create or replace function public.ensure_blog_tag(p_name text, p_slug text)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_name text := nullif(pg_catalog.btrim(p_name), '');
  v_slug text := nullif(pg_catalog.btrim(p_slug), '');
  v_id uuid;
begin
  if v_uid is null then
    raise exception 'برای افزودن برچسب ابتدا وارد حساب کاربری شوید.';
  end if;
  if v_name is null or pg_catalog.char_length(v_name) > 48
     or v_slug is null or pg_catalog.char_length(v_slug) > 80 then
    raise exception 'نام یا شناسهٔ برچسب معتبر نیست.';
  end if;

  insert into public.blog_tags(name, slug)
  values (v_name, v_slug)
  on conflict (slug) do nothing
  returning id into v_id;

  if v_id is null then
    select t.id into v_id
    from public.blog_tags t
    where t.slug = v_slug;
  end if;
  return v_id;
end;
$$;
revoke all on function public.ensure_blog_tag(text, text) from public, anon;
grant execute on function public.ensure_blog_tag(text, text) to authenticated;

-- A blog post can be pinned only by an administrator. A partial unique index enforces
-- the one-pinned-post rule even if two admin sessions attempt to pin simultaneously.
alter table public.blog_posts
  add column if not exists is_pinned boolean not null default false;
create unique index if not exists blog_posts_single_pinned_idx
  on public.blog_posts (is_pinned)
  where is_pinned = true and is_published = true;

-- Prevent ordinary post owners from bypassing the admin-only pin RPC by updating is_pinned directly.
create or replace function public.guard_blog_pin_changes()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if new.is_pinned is distinct from coalesce(old.is_pinned, false)
     and not coalesce((select public.is_admin()), false) then
    raise exception 'فقط مدیر سامانه می‌تواند مطلبی را سنجاق کند.';
  end if;
  return new;
end;
$$;

drop trigger if exists blog_posts_guard_pin_changes on public.blog_posts;
create trigger blog_posts_guard_pin_changes
before insert or update of is_pinned on public.blog_posts
for each row execute function public.guard_blog_pin_changes();

create or replace function public.clear_blog_pin_when_unpublished()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if not new.is_published then
    new.is_pinned := false;
  end if;
  return new;
end;
$$;

drop trigger if exists blog_posts_clear_pin_when_unpublished on public.blog_posts;
create trigger blog_posts_clear_pin_when_unpublished
before update of is_published on public.blog_posts
for each row execute function public.clear_blog_pin_when_unpublished();

create or replace function public.admin_set_blog_post_pin(
  p_post_id uuid,
  p_is_pinned boolean
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not coalesce((select public.is_admin()), false) then
    raise exception 'فقط مدیر سامانه می‌تواند مطلبی را سنجاق کند.';
  end if;
  if p_post_id is null or p_is_pinned is null then
    raise exception 'اطلاعات مطلب معتبر نیست.';
  end if;

  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('code-axe-single-pinned-blog-post', 0));

  if p_is_pinned then
    if not exists (
      select 1 from public.blog_posts p
      where p.id = p_post_id and p.is_published = true
    ) then
      raise exception 'فقط مطلب منتشرشده را می‌توان سنجاق کرد.';
    end if;
    update public.blog_posts set is_pinned = false where is_pinned = true;
    update public.blog_posts set is_pinned = true where id = p_post_id;
  else
    update public.blog_posts set is_pinned = false where id = p_post_id;
  end if;
end;
$$;
revoke all on function public.admin_set_blog_post_pin(uuid, boolean) from public, anon;
grant execute on function public.admin_set_blog_post_pin(uuid, boolean) to authenticated;

-- Public discussion. Readers may view comments on published posts; only signed-in users
-- may create comments, and they can only create comments under their own identity.
create table if not exists public.blog_comments (
  id uuid primary key default gen_random_uuid(),
  post_id uuid not null references public.blog_posts(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  content text not null check (char_length(btrim(content)) between 1 and 3000),
  created_at timestamptz not null default pg_catalog.now(),
  updated_at timestamptz not null default pg_catalog.now()
);

create index if not exists blog_comments_post_created_idx
  on public.blog_comments(post_id, created_at, id);
create index if not exists blog_comments_user_idx
  on public.blog_comments(user_id, created_at desc);

alter table public.blog_comments enable row level security;
revoke all on public.blog_comments from public;
grant select on public.blog_comments to anon, authenticated;
grant insert, update, delete on public.blog_comments to authenticated;

drop policy if exists blog_comments_read_published on public.blog_comments;
drop policy if exists blog_comments_insert_authenticated on public.blog_comments;
drop policy if exists blog_comments_update_owner on public.blog_comments;
drop policy if exists blog_comments_delete_owner_or_admin on public.blog_comments;

create policy blog_comments_read_published on public.blog_comments
  for select to anon, authenticated
  using (
    exists (
      select 1 from public.blog_posts p
      where p.id = post_id and p.is_published = true
    )
  );

create policy blog_comments_insert_authenticated on public.blog_comments
  for insert to authenticated
  with check (
    user_id = (select auth.uid())
    and (select auth.uid()) is not null
    and exists (
      select 1 from public.blog_posts p
      where p.id = post_id and p.is_published = true
    )
  );

create policy blog_comments_update_owner on public.blog_comments
  for update to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

create policy blog_comments_delete_owner_or_admin on public.blog_comments
  for delete to authenticated
  using (
    user_id = (select auth.uid())
    or (select public.is_admin())
  );

-- Public, privacy-safe comment feed: expose a display name and username only, never email.
create or replace function public.get_public_blog_comments(p_post_id uuid)
returns table (
  id uuid,
  author_name text,
  username text,
  content text,
  created_at timestamptz
)
language sql
stable
security definer
set search_path = ''
as $$
  select
    c.id,
    coalesce(nullif(pg_catalog.btrim(pr.full_name), ''), 'کاربر کداَکس') as author_name,
    pr.username,
    c.content,
    c.created_at
  from public.blog_comments c
  join public.blog_posts p on p.id = c.post_id and p.is_published = true
  left join public.profiles pr on pr.id = c.user_id
  where c.post_id = p_post_id
  order by c.created_at asc, c.id asc;
$$;
revoke all on function public.get_public_blog_comments(uuid) from public;
grant execute on function public.get_public_blog_comments(uuid) to anon, authenticated;

-- Replace the public blog feed with pinned-first ordering, author attribution and comment counts.
-- Drop is required because PostgreSQL does not permit changing a function's OUT-row type in place.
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
  my_vote smallint,
  is_pinned boolean,
  author_name text,
  author_username text,
  comments_count integer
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
    ) as my_vote,
    p.is_pinned,
    coalesce(nullif(pg_catalog.btrim(pr.full_name), ''), 'کاربر کداَکس') as author_name,
    pr.username as author_username,
    (
      select count(*)::integer
      from public.blog_comments c
      where c.post_id = p.id
    ) as comments_count
  from public.blog_posts p
  left join public.profiles pr on pr.id = p.created_by
  where p.is_published = true
  order by p.is_pinned desc, coalesce(p.published_at, p.created_at) desc, p.created_at desc;
$$;
revoke all on function public.get_public_blog_posts() from public;
grant execute on function public.get_public_blog_posts() to anon, authenticated;

commit;
