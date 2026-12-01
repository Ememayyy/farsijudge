-- FarsiJudge 017: make display-name changes consistent and immediately visible.
begin;

create or replace function public.update_my_display_name(p_full_name text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_uid uuid := (select auth.uid());
  v_name text := nullif(pg_catalog.btrim(p_full_name), '');
begin
  if v_uid is null then
    raise exception 'ابتدا وارد حساب کاربری شوید.';
  end if;

  if v_name is null or pg_catalog.char_length(v_name) < 2 or pg_catalog.char_length(v_name) > 60 then
    raise exception 'نام نمایشی باید بین ۲ تا ۶۰ نویسه باشد.';
  end if;

  update public.profiles
  set full_name = v_name,
      updated_at = pg_catalog.now()
  where id = v_uid;

  if not found then
    raise exception 'پروفایل کاربر پیدا نشد.';
  end if;

  update auth.users
  set raw_user_meta_data = coalesce(raw_user_meta_data, '{}'::jsonb)
                           || pg_catalog.jsonb_build_object('full_name', v_name),
      updated_at = pg_catalog.now()
  where id = v_uid;
end;
$$;

revoke all on function public.update_my_display_name(text) from public, anon;
grant execute on function public.update_my_display_name(text) to authenticated;

commit;
