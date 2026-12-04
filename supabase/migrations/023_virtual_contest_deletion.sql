-- FarsiJudge 023: allow a user to remove only their own private virtual contest.
begin;

create or replace function public.delete_my_virtual_contest(
  p_virtual_exam_id uuid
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
    raise exception 'برای حذف شبیه‌سازی ابتدا وارد حساب کاربری شوید.';
  end if;

  if p_virtual_exam_id is null then
    raise exception 'شناسهٔ شبیه‌سازی معتبر نیست.';
  end if;

  -- Both the private session row and its cloned exam must belong to this user.
  -- Deleting the exam cascades to its attempts, answers, results and session row.
  delete from public.exams e
  using public.virtual_contest_sessions v
  where e.id = p_virtual_exam_id
    and e.is_virtual is true
    and e.virtual_owner_id = v_uid
    and v.virtual_exam_id = e.id
    and v.user_id = v_uid;

  if not found then
    raise exception 'شبیه‌سازی پیدا نشد یا اجازهٔ حذف آن را ندارید.';
  end if;
end;
$$;

revoke all on function public.delete_my_virtual_contest(uuid) from public, anon;
grant execute on function public.delete_my_virtual_contest(uuid) to authenticated;

commit;
