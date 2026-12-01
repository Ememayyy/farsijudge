-- FarsiJudge 016: separated user administration, account suspension and feature grants.
begin;

alter table public.profiles
  add column if not exists is_suspended boolean not null default false,
  add column if not exists suspension_reason text,
  add column if not exists account_features jsonb not null default '{}'::jsonb;

create index if not exists profiles_is_suspended_idx on public.profiles(is_suspended);

create or replace function public.admin_list_users()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_users jsonb;
begin
  if not coalesce((select public.is_admin()), false) then
    raise exception 'دسترسی مدیر لازم است.';
  end if;

  select coalesce(
    jsonb_agg(
      (to_jsonb(p) - 'password' - 'encrypted_password')
      || jsonb_build_object(
        'email', u.email,
        'phone', u.phone,
        'created_at_auth', u.created_at,
        'last_sign_in_at', u.last_sign_in_at,
        'email_confirmed_at', u.email_confirmed_at,
        'phone_confirmed_at', u.phone_confirmed_at,
        'banned_until', u.banned_until
      )
      order by u.created_at desc
    ),
    '[]'::jsonb
  )
  into v_users
  from auth.users u
  left join public.profiles p on p.id = u.id;

  return v_users;
end;
$$;

create or replace function public.admin_set_user_suspension(
  p_user_id uuid,
  p_suspended boolean,
  p_reason text default null
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not coalesce((select public.is_admin()), false) then
    raise exception 'دسترسی مدیر لازم است.';
  end if;
  if p_user_id is null or p_user_id = (select auth.uid()) then
    raise exception 'تعلیق حساب خود مدیر مجاز نیست.';
  end if;
  if char_length(coalesce(p_reason, '')) > 500 then
    raise exception 'توضیح تعلیق بیش از حد طولانی است.';
  end if;

  update public.profiles
  set is_suspended = p_suspended,
      suspension_reason = case when p_suspended then nullif(btrim(p_reason), '') else null end,
      updated_at = pg_catalog.now()
  where id = p_user_id;

  if not found then
    raise exception 'کاربر پیدا نشد.';
  end if;

  update auth.users
  set banned_until = case
    when p_suspended then pg_catalog.now() + interval '100 years'
    else null
  end
  where id = p_user_id;
end;
$$;

create or replace function public.admin_update_user_features(
  p_user_id uuid,
  p_features jsonb
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not coalesce((select public.is_admin()), false) then
    raise exception 'دسترسی مدیر لازم است.';
  end if;
  if p_user_id is null or p_user_id = (select auth.uid()) then
    raise exception 'تغییر ویژگی‌های حساب خود مدیر از این بخش مجاز نیست.';
  end if;
  if jsonb_typeof(p_features) <> 'object'
     or exists (
       select 1
       from jsonb_each(p_features) as item(key, value)
       where item.key not in ('verified', 'contest_designer', 'advanced_statistics')
          or jsonb_typeof(item.value) <> 'boolean'
     ) then
    raise exception 'فهرست ویژگی‌های حساب معتبر نیست.';
  end if;

  update public.profiles
  set account_features = p_features,
      updated_at = pg_catalog.now()
  where id = p_user_id;

  if not found then
    raise exception 'کاربر پیدا نشد.';
  end if;
end;
$$;

create or replace function public.admin_delete_user(p_user_id uuid)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not coalesce((select public.is_admin()), false) then
    raise exception 'دسترسی مدیر لازم است.';
  end if;
  if p_user_id is null or p_user_id = (select auth.uid()) then
    raise exception 'حذف حساب خود مدیر مجاز نیست.';
  end if;

  delete from auth.users where id = p_user_id;
  if not found then
    raise exception 'کاربر پیدا نشد.';
  end if;
end;
$$;

revoke all on function public.admin_list_users() from public, anon;
revoke all on function public.admin_set_user_suspension(uuid, boolean, text) from public, anon;
revoke all on function public.admin_update_user_features(uuid, jsonb) from public, anon;
revoke all on function public.admin_delete_user(uuid) from public, anon;
grant execute on function public.admin_list_users() to authenticated;
grant execute on function public.admin_set_user_suspension(uuid, boolean, text) to authenticated;
grant execute on function public.admin_update_user_features(uuid, jsonb) to authenticated;
grant execute on function public.admin_delete_user(uuid) to authenticated;

commit;
