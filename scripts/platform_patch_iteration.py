from pathlib import Path
import re

app_path = Path("src/App.tsx")
css_path = Path("src/style.css")
s = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

def once(old, new, label, expected=1):
    global s
    n = s.count(old)
    if n != expected:
        raise SystemExit(f"{label}: expected {expected} anchors, found {n}")
    s = s.replace(old, new)

# Persian terminology and remove English-only interface labels.
s = s.replace("نمره", "امتیاز")
for old, new in (
    ("CONTEST WORKSPACE", "مسابقه‌ها و تمرین"),
    ("CONTEST DIRECTORY", "فهرست مسابقه‌ها"),
    ("ONLINE JUDGE & CONTESTS", "مسابقه‌ها و تمرین"),
    ("FARSIJUDGE · ONLINE CONTESTS", "فارسی جاج"),
    ("CONTEST PARTICIPANTS", "شرکت‌کنندگان مسابقه"),
    ("CONTEST LINEUP", "فهرست شرکت‌کنندگان"),
    ("THE LINEUP", "فهرست شرکت‌کنندگان"),
    ("REGISTERED", "ثبت‌نام‌شده"),
):
    s = s.replace(old, new)

# The old dashboard URL and every in-app return path now lead to the contest directory.
s = s.replace("setPage('dashboard')", "setPage('contests')")
s = s.replace("if (parts[0] === 'dashboard') return { page: 'dashboard'", "if (parts[0] === 'dashboard') return { page: 'contests'")
s = s.replace("if (page === 'dashboard' || page === 'contests' || page === 'welcome') return '/contests'",
              "if (page === 'dashboard' || page === 'contests' || page === 'welcome') return '/contests'")

# Render the same contest directory for signed-in and signed-out visitors.
s = s.replace("if (!isLoggedIn && page === 'contests') {", "if (page === 'contests') {")
s = s.replace(
"""      onLogin={() => { setAuthMode('login'); setPage('auth') }}
      onRegister={() => { setAuthMode('register'); setPage('auth') }}""",
"""      onLogin={() => { if (!isLoggedIn) { setAuthMode('login'); setPage('auth') } }}
      onRegister={(exam) => { if (isLoggedIn) chooseRegistration(exam); else { setAuthMode('register'); setPage('auth') } }}
      onOpen={(exam) => { if (isLoggedIn) openExam(exam); else { setAuthMode('login'); setPage('auth') } }}
      isLoggedIn={isLoggedIn}
      registeredIds={[...myRegistrations, ...myTeamRegistrations]}"""
)

# Replace the directory component with three permanent, Codeforces-style partitions.
directory = r'''function PublicContestDirectory({ exams, now, onLogin, onRegister, onOpen, isLoggedIn, registeredIds, onParticipants, onReviewQuestions, onLeaderboard }: {
  exams: Exam[]; now: number; onLogin: () => void; onRegister: (exam: Exam) => void
  onOpen: (exam: Exam) => void; isLoggedIn: boolean; registeredIds: string[]
  onParticipants: (exam: Exam) => void; onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void
}) {
  const [query, setQuery] = useState('')
  const publicExams = exams.filter((exam) => exam.is_published)
  const matches = (exam: Exam) => (exam.title + ' ' + (exam.description || '') + ' ' + (exam.tags || []).join(' '))
    .toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())
  const upcoming = publicExams.filter((exam) => getStatus(exam, now) === 'upcoming' && matches(exam))
    .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime())
  const active = publicExams.filter((exam) => getStatus(exam, now) === 'active' && matches(exam))
    .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime())
  const ended = publicExams.filter((exam) => getStatus(exam, now) === 'ended' && matches(exam))
    .sort((a, b) => new Date(b.starts_at).getTime() - new Date(a.starts_at).getTime())
  const registered = new Set(registeredIds)
  const renderRows = (items: Exam[]) => items.map((exam) => {
    const status = getStatus(exam, now)
    const isRegistered = registered.has(exam.id)
    return <article className="oj-public-contest-row" key={exam.id}>
      <div className="oj-public-contest-indicator"><StatusBadge status={status} /></div>
      <div className="oj-public-contest-copy"><b>{exam.title}</b><p>{exam.description || 'مسابقهٔ علمی فارسی جاج'}</p><ContestTagList tags={exam.tags} compact /><small><CalendarDays size={12} />{dateText(exam.starts_at)} · {fa(exam.duration_minutes)} دقیقه</small></div>
      <div className="oj-public-contest-actions">
        {status === 'upcoming' && <button className="primary" onClick={() => onRegister(exam)}>{isRegistered ? 'مدیریت ثبت‌نام' : 'ثبت‌نام'} <ArrowLeft size={14} /></button>}
        {status === 'active' && <button className="primary" onClick={() => onOpen(exam)}>{isRegistered ? 'ورود به مسابقه' : 'مشاهدهٔ جزئیات'} <ArrowLeft size={14} /></button>}
        {status === 'ended' && <><button onClick={() => onReviewQuestions(exam)}>صورت سؤال</button><button onClick={() => onLeaderboard(exam)}>رتبه‌بندی</button></>}
        <button onClick={() => onParticipants(exam)}><Users size={14} />شرکت‌کنندگان</button>
      </div>
    </article>
  })
  const partition = (title: string, description: string, items: Exam[], kind: string) => <section className="fj-contest-partition" key={kind}>
    <header><div><h2>{title}</h2><p>{description}</p></div><span>{fa(items.length)} مسابقه</span></header>
    <div className="oj-public-contest-list">
      {renderRows(items)}
      {items.length === 0 && <div className="oj-empty-state"><CalendarDays size={22} /><b>مسابقه‌ای در این بخش پیدا نشد</b></div>}
    </div>
  </section>
  return <div className="oj-public-home">
    <header className="oj-public-header">
      <a className="oj-brand" href={import.meta.env.BASE_URL + 'home'}><span className="oj-brand-mark"><img src={import.meta.env.BASE_URL + 'fj-logo.svg'} alt="فارسی جاج" /></span><span><b>فارسی جاج</b><small>مسابقه‌ها و تمرین</small></span></a>
      <nav className="oj-public-nav"><a href={import.meta.env.BASE_URL + 'home'}>خانه</a><a className="active" href={import.meta.env.BASE_URL + 'contests'}>داشبورد</a></nav>
      <div className="oj-public-actions"><button className="oj-login-button" onClick={onLogin}>{isLoggedIn ? 'حساب کاربری' : 'ورود'}</button>{!isLoggedIn && <button className="oj-signup-button" onClick={onLogin}>ورود / ثبت‌نام <ArrowLeft size={15} /></button>}</div>
    </header>
    <main className="oj-public-main">
      <section id="contest-directory" className="oj-public-directory">
        <div className="oj-public-directory-heading"><div><div className="oj-overline">مسابقه‌ها</div><h1>فهرست مسابقه‌ها</h1><p>رقابت‌های در حال برگزاری، برنامهٔ مسابقه‌های آینده و آرشیو مسابقه‌های گذشته</p></div><label className="oj-search"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="جست‌وجوی عنوان یا موضوع..." /></label></div>
        <div className="fj-contest-partitions">
          {partition('در حال برگزاری', 'مسابقه‌هایی که همین حالا در جریان هستند', active, 'active')}
          {partition('مسابقه‌های آینده', 'برای شرکت در این رقابت‌ها ثبت‌نام کن', upcoming, 'upcoming')}
          {partition('مسابقه‌های برگزارشده', 'صورت سؤال‌ها و رتبه‌بندی مسابقه‌های گذشته', ended, 'ended')}
        </div>
      </section>
    </main>
    <footer className="oj-public-footer"><b>فارسی جاج</b><span>پلتفرمی برای فکر کردن، رقابت کردن و پیشرفت.</span><span>© {new Date().getFullYear()} FarsiJudge</span></footer>
  </div>
}
'''
start = s.find("function PublicContestDirectory(")
if start < 0:
    raise SystemExit("PublicContestDirectory component not found")
end = s.find("\nfunction WelcomePage(", start)
if end < 0:
    raise SystemExit("PublicContestDirectory end marker not found")
s = s[:start] + directory + "\n" + s[end:]

# The previous landing-page introduction and feature cards are restored above the blog feed.
home_intro = r'''function HomeIntroduction({ onLogin, onRegister }: { onLogin: () => void; onRegister: () => void }) {
  return <section className="fj-home-introduction">
    <div className="fj-home-intro-copy">
      <span className="eyebrow">سامانهٔ رقابت و یادگیری</span>
      <h1>فکر کن. حل کن. <span>پیشرفت کن.</span></h1>
      <p>فارسی جاج فضایی برای برگزاری مسابقه‌های علمی و برنامه‌نویسی، تمرین حل مسئله و دنبال‌کردن مسیر پیشرفت است. در رقابت‌های انفرادی یا تیمی شرکت کن و نتیجهٔ تلاش خودت را در کارنامه ببین.</p>
      <div className="fj-home-intro-actions"><button className="button primary" onClick={onRegister}>شروع رقابت <ArrowLeft size={16} /></button><button className="button soft" onClick={onLogin}>ورود به حساب</button></div>
    </div>
    <div className="fj-home-intro-features">
      <article><span><Clock3 size={20} /></span><b>مسابقه‌های زمان‌بندی‌شده</b><p>زمان شروع، پایان و مهلت ثبت‌نام هر رقابت مشخص است.</p></article>
      <article><span><Users size={20} /></span><b>رقابت انفرادی و تیمی</b><p>به‌تنهایی یا همراه اعضای تیمت در مسابقه‌ها شرکت کن.</p></article>
      <article><span><Award size={20} /></span><b>کارنامه و امتیازها</b><p>پس از انتشار نتایج، جزئیات عملکرد و امتیازها را ببین.</p></article>
    </div>
  </section>
}
'''
if "function HomeIntroduction(" not in s:
    anchor = "function BlogHomePage("
    if s.count(anchor) != 1:
        raise SystemExit("BlogHomePage insertion point not found")
    s = s.replace(anchor, home_intro + "\n" + anchor, 1)
    # Render the introduction inside the existing home/blog page.
    home_start = s.index('function BlogHomePage(')
    home_end = s.index('\nfunction BlogPostPage(', home_start)
    home_block = s[home_start:home_end]
    main_marker = '    <main className="fj-blog-main">'
    if main_marker not in home_block:
        raise SystemExit('BlogHomePage main container was not found')
    home_block = home_block.replace(main_marker, main_marker + '\n      <HomeIntroduction onLogin={onLogin} onRegister={onContests} />', 1)
    s = s[:home_start] + home_block + s[home_end:]

# Keep blog editing reachable from the home/blog section, not as a separate admin sidebar item.
s = re.sub(r"\{isAdmin\s*&&\s*<button\b(?:(?!</button>).)*مدیریت بلاگ(?:(?!</button>).)*</button>\s*\}", "", s, flags=re.S)
s = s.replace("بلاگ‌ها", "نوشته‌ها").replace("بلاگ ها", "نوشته‌ها").replace("وبلاگ", "نوشته‌ها")
s = s.replace("FARSI JUDGE JOURNAL", "تازه‌های فارسی جاج")
s = s.replace("ARTICLES & NOTES", "نوشته‌ها")
s = s.replace("خانهٔ فارسی جاج", "یادداشت‌ها و تازه‌ها")
s = s.replace("مدیریت بلاگ", "مدیریت نوشته‌ها").replace("بلاگ فارسی جاج", "نوشته‌های فارسی جاج").replace("نوشتن بلاگ", "مدیریت نوشته‌ها").replace("نوشتن اولین بلاگ", "مدیریت نوشته‌ها")

# Add a dedicated user-management route and page.
page_match = re.search(r"^type Page = (.+)$", s, re.M)
if not page_match:
    raise SystemExit("Page type declaration missing")
if "'users'" not in page_match.group(1):
    s = s[:page_match.start()] + page_match.group(0) + " | 'users'" + s[page_match.end():]

s = s.replace(
    "if (parts[0] === 'admin') return { page: parts[1] === 'users' ? 'users' : 'admin', contestNumber: null, authMode: null }",
    "if (parts[0] === 'admin') return { page: parts[1] === 'users' ? 'users' : 'admin', contestNumber: null, authMode: null }"
)
s = s.replace(
    "if (page === 'admin') return '/admin'",
    "if (page === 'admin') return '/admin'\n    if (page === 'users') return '/admin/users'"
)
s = s.replace("const routes: Page[] = ['welcome', 'auth', 'dashboard', 'contests',", "const routes: Page[] = ['welcome', 'auth', 'dashboard', 'users', 'contests',")

users_component = r'''function AdminUsersPage({ onBack, onNotify }: { onBack: () => void; onNotify: (message: string, type: 'success' | 'error' | 'info') => void }) {
  const [users, setUsers] = useState<any[]>([])
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [reason, setReason] = useState<Record<string, string>>({})
  const [savingId, setSavingId] = useState('')
  const load = async () => {
    if (!supabase) { setError('اتصال به پایگاه داده برقرار نیست.'); setBusy(false); return }
    setBusy(true); setError('')
    const { data, error: loadError } = await supabase.rpc('admin_list_users')
    if (loadError) setError(loadError.message)
    else setUsers(Array.isArray(data) ? data : [])
    setBusy(false)
  }
  useEffect(() => { void load() }, [])
  const run = async (id: string, action: () => Promise<{ error: any }>, success: string) => {
    setSavingId(id)
    const result = await action()
    setSavingId('')
    if (result.error) { setError(result.error.message); return }
    onNotify(success, 'success')
    await load()
  }
  const setRole = (user: any, role: string) => run(user.id,
    async () => await supabase!.rpc('admin_set_profile_role', { p_user_id: user.id, p_role: role }),
    'سطح دسترسی کاربر به‌روزرسانی شد.')
  const setSuspended = (user: any, suspended: boolean) => run(user.id,
    async () => await supabase!.rpc('admin_set_user_suspension', { p_user_id: user.id, p_suspended: suspended, p_reason: reason[user.id] || null }),
    suspended ? 'حساب کاربر تعلیق شد.' : 'تعلیق حساب برداشته شد.')
  const setFeatures = (user: any, key: string, value: boolean) => {
    const next = { ...(user.account_features || {}), [key]: value }
    return run(user.id, async () => await supabase!.rpc('admin_update_user_features', { p_user_id: user.id, p_features: next }), 'ویژگی‌های حساب ذخیره شد.')
  }
  const removeUser = async (user: any) => {
    if (!window.confirm('حساب «' + (user.full_name || user.username || user.email || user.id) + '» و اطلاعات وابسته به آن حذف شود؟ این کار برگشت‌پذیر نیست.')) return
    await run(user.id, async () => await supabase!.rpc('admin_delete_user', { p_user_id: user.id }), 'حساب کاربر حذف شد.')
  }
  const visible = users.filter((user) => [user.full_name, user.username, user.email, user.phone, user.organization, user.city, user.id]
    .some((value) => String(value || '').toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())))
  const featureLabels: Record<string, string> = { verified: 'حساب تأییدشده', contest_designer: 'دسترسی طراحی مسابقه', advanced_statistics: 'آمار پیشرفته' }
  return <section className="fj-admin-users-page">
    <div className="fj-admin-users-heading"><div><span className="eyebrow">بخش مدیریت</span><h1>مدیریت کاربران</h1><p>مشاهدهٔ مشخصات حساب‌ها، مدیریت دسترسی و رسیدگی به وضعیت کاربران</p></div><button className="button soft" onClick={onBack}>بازگشت به مدیریت مسابقه‌ها</button></div>
    <div className="fj-admin-users-toolbar"><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="جست‌وجو بر اساس نام، نام کاربری، ایمیل یا شناسه..." /><span>{fa(visible.length)} کاربر</span><button className="button soft small" onClick={() => void load()}>به‌روزرسانی</button></div>
    {error && <div className="notice error">{error}</div>}
    {busy ? <div className="mini-empty">در حال دریافت اطلاعات کاربران...</div> : visible.length === 0 ? <div className="mini-empty">کاربری پیدا نشد.</div> :
      <div className="fj-admin-user-list">{visible.map((user) => <article className="fj-admin-user-card" key={user.id}>
        <header><div><h2>{user.full_name || 'بدون نام'}</h2><p>{user.username ? '@' + user.username : 'نام کاربری ثبت نشده'} · {user.email || 'ایمیل ثبت نشده'}</p></div><span className={user.is_suspended ? 'fj-user-state suspended' : 'fj-user-state'}>{user.is_suspended ? 'تعلیق‌شده' : 'فعال'}</span></header>
        <div className="fj-admin-user-details">
          {Object.entries(user).filter(([key, value]) => value !== null && value !== undefined && value !== '' && !/password|secret|token|credential|otp|recovery/i.test(key) && !['full_name','username','role','email','is_suspended','account_features'].includes(key)).map(([key, value]) =>
            <div key={key}><small>{({id:'شناسه',phone:'شماره تماس',country_code:'کد کشور',city:'شهر',organization:'سازمان',bio:'معرفی',website_url:'وب‌سایت',github_handle:'گیت‌هاب',codeforces_handle:'کدفورسز',created_at_auth:'تاریخ ایجاد حساب',last_sign_in_at:'آخرین ورود',email_confirmed_at:'تأیید ایمیل',phone_confirmed_at:'تأیید تلفن',banned_until:'پایان تعلیق',suspension_reason:'علت تعلیق'} as Record<string,string>)[key] || key}</small><span>{typeof value === 'object' ? JSON.stringify(value) : String(value)}</span></div>)}
        </div>
        <div className="fj-admin-user-controls">
          <label>سطح دسترسی<select value={user.role || 'participant'} disabled={savingId === user.id} onChange={(event) => void setRole(user, event.target.value)}>
            <option value="participant">شرکت‌کننده</option><option value="designer">طراح مسابقه</option><option value="admin">مدیر</option>
          </select></label>
          <div className="fj-admin-user-features"><b>ویژگی‌های حساب</b>{Object.entries(featureLabels).map(([key, label]) =>
            <label key={key}><input type="checkbox" checked={Boolean(user.account_features?.[key])} disabled={savingId === user.id} onChange={(event) => void setFeatures(user, key, event.target.checked)} />{label}</label>)}</div>
          <label className="fj-admin-suspension-reason">توضیح تعلیق<input value={reason[user.id] ?? user.suspension_reason ?? ''} onChange={(event) => setReason((old) => ({ ...old, [user.id]: event.target.value }))} placeholder="اختیاری" /></label>
          <div className="fj-admin-user-actions">
            <button className="button soft small" disabled={savingId === user.id} onClick={() => void setSuspended(user, !user.is_suspended)}>{user.is_suspended ? 'رفع تعلیق' : 'تعلیق حساب'}</button>
            <button className="button danger small" disabled={savingId === user.id} onClick={() => void removeUser(user)}>حذف حساب</button>
          </div>
        </div>
      </article>)}</div>}
  </section>
}
'''
if "function AdminUsersPage(" not in s:
    anchor = "function ProfilePage("
    if s.count(anchor) != 1:
        raise SystemExit("ProfilePage insertion point for users page missing")
    s = s.replace(anchor, users_component + "\n" + anchor, 1)

# Separate the user-management page from the contest-management page.
admin_nav = """{isAdmin && <button className={page === 'admin' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('admin')}><ShieldCheck size={19} />مدیریت مسابقه‌ها</button>}"""
if admin_nav in s and "مدیریت کاربران" not in s:
    s = s.replace(admin_nav, admin_nav + "\n        {isAdmin && <button className={page === 'users' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('users')}><Users size={19} />مدیریت کاربران</button>}", 1)
else:
    # The sidebar's exact markup may differ between the two layouts; inject beside the admin action.
    m = re.search(r"\{isAdmin\s*&&\s*<button\b(?:(?!</button>).)*مدیریت مسابقه‌ها(?:(?!</button>).)*</button>\s*\}", s, re.S)
    if m and "page === 'users'" not in s:
        s = s[:m.end()] + "\n        {isAdmin && <button className={page === 'users' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('users')}><Users size={19} />مدیریت کاربران</button>}" + s[m.end():]

render_anchor = "{page === 'admin' && canManageContests && <AdminPage"
if render_anchor not in s:
    raise SystemExit("AdminPage render point missing")
if "page === 'users' && <AdminUsersPage" not in s:
    s = s.replace(render_anchor, "{page === 'users' && isAdmin && <AdminUsersPage onBack={() => setPage('admin')} onNotify={notify} />}\n        " + render_anchor, 1)

# Keep the contest manager focused on contests; user cards are shown only on the new page.
css += """
/* FarsiJudge home, contest partitions and separate user administration */
.fj-home-introduction { max-width:1180px; margin:0 auto 28px; padding:34px 28px 22px; }
.fj-home-intro-copy { max-width:820px; margin:0 auto; text-align:center; }
.fj-home-intro-copy h1 { margin:12px 0; font-size:clamp(32px,5vw,54px); line-height:1.45; font-weight:950; }
.fj-home-intro-copy h1 span { color:#9a78ff; }
.fj-home-intro-copy p { max-width:760px; margin:0 auto; color:var(--muted); line-height:2.1; }
.fj-home-intro-actions { display:flex; justify-content:center; flex-wrap:wrap; gap:9px; margin-top:20px; }
.fj-home-intro-features { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:30px; }
.fj-home-intro-features article { padding:18px; border:1px solid var(--line); border-radius:14px; background:var(--panel); }
.fj-home-intro-features article>span { display:grid; place-items:center; width:38px; height:38px; margin-bottom:10px; border-radius:11px; background:rgba(145,115,255,.13); color:#a88cff; }
.fj-home-intro-features b { display:block; font-size:13px; }
.fj-home-intro-features p { margin:6px 0 0; color:var(--muted); font-size:11px; line-height:1.9; }
.fj-contest-partitions { display:flex; flex-direction:column; gap:20px; padding:14px; }
.fj-contest-partition { border:1px solid var(--line); border-radius:13px; overflow:hidden; background:var(--panel); }
.fj-contest-partition>header { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:15px 17px; border-bottom:1px solid var(--line); background:var(--panel-2); }
.fj-contest-partition>header h2 { margin:0; font-size:15px; }
.fj-contest-partition>header p { margin:4px 0 0; color:var(--muted); font-size:10px; }
.fj-contest-partition>header>span { color:var(--muted); white-space:nowrap; font-size:10px; }
.fj-contest-partition .oj-public-contest-list { padding:0 16px; }
.fj-admin-users-page { width:100%; min-width:0; }
.fj-admin-users-heading { display:flex; justify-content:space-between; align-items:center; gap:14px; margin-bottom:17px; }
.fj-admin-users-heading h1 { margin:5px 0; font-size:25px; }
.fj-admin-users-heading p { margin:0; color:var(--muted); font-size:11px; }
.fj-admin-users-toolbar { display:flex; align-items:center; gap:10px; margin-bottom:14px; }
.fj-admin-users-toolbar input { flex:1; min-width:0; min-height:42px; padding:9px 12px; border:1px solid var(--line); border-radius:10px; background:var(--panel); color:var(--text); font:inherit; }
.fj-admin-users-toolbar>span { color:var(--muted); white-space:nowrap; font-size:11px; }
.fj-admin-user-list { display:flex; flex-direction:column; gap:12px; }
.fj-admin-user-card { padding:17px; border:1px solid var(--line); border-radius:13px; background:var(--panel); }
.fj-admin-user-card>header { display:flex; align-items:center; justify-content:space-between; gap:12px; }
.fj-admin-user-card h2 { margin:0; font-size:15px; }
.fj-admin-user-card header p { margin:5px 0 0; color:var(--muted); font-size:10px; }
.fj-user-state { padding:5px 9px; border-radius:20px; background:rgba(45,180,125,.12); color:#2caf80; font-size:10px; }
.fj-user-state.suspended { background:rgba(220,70,80,.12); color:#df6870; }
.fj-admin-user-details { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:9px; margin-top:14px; }
.fj-admin-user-details>div { min-width:0; padding:9px; border:1px solid var(--line); border-radius:8px; }
.fj-admin-user-details small { display:block; margin-bottom:4px; color:var(--muted); font-size:9px; }
.fj-admin-user-details span { display:block; overflow-wrap:anywhere; font-size:10px; }
.fj-admin-user-controls { display:grid; grid-template-columns:minmax(150px,.7fr) minmax(200px,1fr) minmax(150px,1fr); gap:12px; align-items:end; margin-top:14px; padding-top:14px; border-top:1px solid var(--line); }
.fj-admin-user-controls>label { display:flex; flex-direction:column; gap:6px; color:var(--muted); font-size:10px; }
.fj-admin-user-controls select,.fj-admin-user-controls input:not([type=checkbox]) { min-height:38px; min-width:0; padding:7px 9px; border:1px solid var(--line); border-radius:8px; background:var(--panel-2); color:var(--text); font:inherit; }
.fj-admin-user-features { display:flex; flex-wrap:wrap; gap:9px; }
.fj-admin-user-features>b { flex-basis:100%; color:var(--muted); font-size:10px; }
.fj-admin-user-features label { display:flex; align-items:center; gap:5px; font-size:10px; }
.fj-admin-user-actions { display:flex; flex-wrap:wrap; gap:7px; grid-column:1/-1; }
.fj-admin-users-page .admin-users { display:none !important; }
@media(max-width:760px) {
  .fj-home-introduction { padding:23px 14px 14px; }
  .fj-home-intro-features { grid-template-columns:1fr; gap:8px; }
  .fj-admin-users-heading { align-items:flex-start; flex-direction:column; }
  .fj-admin-users-toolbar { flex-wrap:wrap; }
  .fj-admin-users-toolbar input { flex-basis:100%; }
  .fj-admin-user-details { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .fj-admin-user-controls { grid-template-columns:1fr; }
  .fj-admin-user-actions { grid-column:auto; }
}
"""
# Hide the legacy user list inside contest administration, not the new dedicated page.
css += "\n.oj-app-shell .admin-users { display:none !important; }\n"

# Browser tab title follows the current section.
page_state = re.search(r"^\s*const \[page, setPage\] = useState<Page>\([^\n]+\)\s*$", s, re.M)
if page_state and "document.title = 'FarsiJudge - '" not in s:
    title_effect = """
  useEffect(() => {
    const section = page === 'home' ? 'خانه'
      : page === 'contests' || page === 'dashboard' ? 'مسابقه‌ها'
      : page === 'exam' ? 'مسابقه'
      : page === 'registration' ? 'ثبت‌نام'
      : page === 'admin' ? 'مدیریت مسابقه‌ها'
      : page === 'users' ? 'مدیریت کاربران'
      : page === 'profile' ? 'پروفایل'
      : page === 'team' ? 'تیم'
      : page === 'participants' ? 'شرکت‌کنندگان'
      : page === 'leaderboard' ? 'رتبه‌بندی'
      : page === 'public-questions' ? 'صورت سؤال‌ها'
      : page === 'auth' ? 'ورود و ثبت‌نام' : 'فارسی جاج'
    document.title = 'FarsiJudge - ' + section
  }, [page])
"""
    s = s[:page_state.end()] + "\n" + title_effect + s[page_state.end():]

# Breadcrumb wording is Persian and includes the new users section.
s = s.replace("page === 'admin' ? 'مدیریت مسابقه‌ها' :", "page === 'users' ? 'مدیریت کاربران' : page === 'admin' ? 'مدیریت مسابقه‌ها' :")
s = s.replace("page === 'dashboard' ? 'داشبورد' :", "page === 'dashboard' ? 'مسابقه‌ها' :")

# Final integration fixes for legacy navigation, route handling and profile updates.
s = s.replace("if (parts[0] === 'admin') return { page: 'admin', contestNumber: null, authMode: null, blogSlug: null }", "if (parts[0] === 'admin') return { page: parts[1] === 'users' ? 'users' : 'admin', contestNumber: null, authMode: null, blogSlug: null }")
route_match = re.search(r"const routes: Page.*", s)
if route_match and "'users'" not in route_match.group(0):
    route_line = route_match.group(0).replace("'admin',", "'admin', 'users',")
    s = s[:route_match.start()] + route_line + s[route_match.end():]
s = s.replace("if (saved.page === 'welcome') return 'home'", "if (saved.page === 'welcome') return 'home'\n    if (saved.page === 'dashboard') return 'contests'")

# There should be one section switcher in the sidebar: the Dashboard entry.
s = s.replace("""        <button className='nav-item' onClick={() => setPage('home')}><BookOpen size={19} />خانه</button>
        <button className={(page === 'dashboard' || page === 'contests' || page === 'exam' || page === 'registration') ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('contests')}><LayoutDashboard size={19} />مسابقه‌ها</button>""", "")
s = s.replace("<button className={(page === 'dashboard' || page === 'contests') ? 'nav-item' : 'nav-item'} onClick={() => setPage('contests')}><LayoutDashboard size={19} />داشبورد</button>", "<button className={['dashboard','contests','exam','registration'].includes(page) ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('contests')}><LayoutDashboard size={19} />داشبورد</button>")
s = s.replace("<nav className=\"fj-app-section-nav\" aria-label=\"بخش‌های اصلی\"><button className='fj-nav-home' onClick={() => setPage('home')}>خانه</button><button className={['dashboard','contests','exam','registration'].includes(page) ? 'active' : ''} onClick={() => setPage('contests')}>مسابقه‌ها</button></nav>", "<nav className=\"fj-app-section-nav\" aria-label=\"بخش‌های اصلی\"><button className='fj-nav-home' onClick={() => setPage('home')}>خانه</button><button className={['dashboard','contests','exam','registration'].includes(page) ? 'active' : ''} onClick={() => setPage('contests')}>داشبورد</button></nav>")
s = s.replace('<nav className="oj-public-nav"><button className="active" onClick={onHome}>خانه</button><button onClick={onContests}>مسابقه‌ها</button></nav>', '<nav className="oj-public-nav"><button className="active" onClick={onHome}>خانه</button><button onClick={onDashboard}>داشبورد</button></nav>')

# Apply a page-aware browser title even though the page-state initializer spans multiple lines.
if "document.title = 'FarsiJudge - '" not in s:
    title_anchor = "  const [sidebarOpen, setSidebarOpen] = useState(false)"
    if title_anchor not in s:
        raise SystemExit('Sidebar state anchor for page titles was not found')
    title_effect = """
  useEffect(() => {
    const section = page === 'home' ? 'خانه'
      : page === 'contests' || page === 'dashboard' ? 'داشبورد'
      : page === 'exam' ? 'مسابقه'
      : page === 'registration' ? 'ثبت‌نام'
      : page === 'admin' ? 'مدیریت مسابقه‌ها'
      : page === 'users' ? 'مدیریت کاربران'
      : page === 'blog-admin' ? 'مدیریت نوشته‌ها'
      : page === 'blog-post' ? 'نوشته'
      : page === 'profile' ? 'پروفایل'
      : page === 'team' ? 'تیم'
      : page === 'participants' ? 'شرکت‌کنندگان'
      : page === 'leaderboard' ? 'رتبه‌بندی'
      : page === 'public-questions' ? 'صورت سؤال‌ها'
      : page === 'auth' ? 'ورود و ثبت‌نام' : 'فارسی جاج'
    document.title = 'FarsiJudge - ' + section
  }, [page])
"""
    s = s.replace(title_anchor, title_anchor + "\n" + title_effect, 1)

# Keep the separate user manager and blog editor free of password material.
if "function ProfileSettings({ profile, onSaved }" not in s:
    s = s.replace("<ProfileSettings profile={profile} />", "<ProfileSettings profile={profile} onSaved={setProfile} />")
    s = s.replace("function ProfileSettings({ profile }: { profile: Profile | null }) {", "function ProfileSettings({ profile, onSaved }: { profile: Profile | null; onSaved: (profile: Profile) => void }) {")
    old_save = """    setNameBusy(true)
    const { error } = await supabase.rpc('update_my_display_name', { p_full_name: displayName.trim() })
    setNameBusy(false)
    if (error) window.alert('ذخیره نام نمایشی ناموفق بود: ' + error.message)
    else window.location.reload()"""
    new_save = """    const cleanedName = displayName.trim()
    if (!profile?.id) { window.alert('پروفایل حساب پیدا نشد. دوباره وارد حساب شوید.'); return }
    setNameBusy(true)
    const { error } = await supabase.rpc('update_my_display_name', { p_full_name: cleanedName })
    if (error) { setNameBusy(false); window.alert('ذخیره نام نمایشی ناموفق بود: ' + error.message); return }
    const refreshed = await supabase.from('profiles').select('id,full_name,role,username').eq('id', profile.id).single()
    setNameBusy(false)
    if (refreshed.error || !refreshed.data || refreshed.data.full_name !== cleanedName) { window.alert('نام جدید از پایگاه داده تأیید نشد. لطفاً دوباره تلاش کنید.'); return }
    setDisplayName(cleanedName)
    onSaved(refreshed.data as Profile)
    window.alert('نام نمایشی با موفقیت تغییر کرد.')"""
    if old_save not in s:
        raise SystemExit('Display-name save block was not found')
    s = s.replace(old_save, new_save, 1)

# Convert all remaining public English labels and blog-management terms to Persian.
s = s.replace('مدیریت بلاگ', 'مدیریت نوشته‌ها').replace('بلاگ فارسی جاج', 'نوشته‌های فارسی جاج')
s = s.replace('FARSI JUDGE JOURNAL', 'تازه‌های فارسی جاج').replace('ARTICLES & NOTES', 'نوشته‌ها')

# Ensure admins can actually navigate to the separate users screen.
admin_nav_new = "{canManageContests && <button className={page === 'admin' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('admin')}><ShieldCheck size={19} />{isAdmin ? 'مدیریت مسابقه‌ها' : 'طراحی مسابقه'}</button>}"
if admin_nav_new in s and "page === 'users' ? 'nav-item selected'" not in s:
    s = s.replace(admin_nav_new, admin_nav_new + "\n        {isAdmin && <button className={page === 'users' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('users')}><Users size={19} />مدیریت کاربران</button>}", 1)

# Resolve three TypeScript issues caused by retiring the old dashboard view.
welcome_start = s.find('<WelcomePage')
if welcome_start >= 0:
    welcome_end = s.find('/>', welcome_start)
    welcome_block = s[welcome_start:welcome_end if welcome_end >= 0 else len(s)]
    welcome_block = welcome_block.replace("onRegister={(exam) => { if (isLoggedIn) chooseRegistration(exam); else { setAuthMode('register'); setPage('auth') } }}", "onRegister={() => { setAuthMode('register'); setPage('auth') }}")
    welcome_block = re.sub(r"\\s+onOpen=\\{\\(exam\\) => \\{ if \\(isLoggedIn\\) openExam\\(exam\\); else \\{ setAuthMode\\('login'\\); setPage\\('auth'\\) \\} \\}\\}", "", welcome_block)
    welcome_block = welcome_block.replace("      isLoggedIn={isLoggedIn}\\n", "")
    welcome_block = welcome_block.replace("      registeredIds={[...myRegistrations, ...myTeamRegistrations]}\\n", "")
    s = s[:welcome_start] + welcome_block + s[welcome_end if welcome_end >= 0 else len(s):]
s = s.replace("(page === 'dashboard' || page === 'contests') && <Dashboard", "page === 'dashboard' && <Dashboard")
s = s.replace("function BlogNavigation({ theme, onToggleTheme, onHome, onContests, onLogin,", "function BlogNavigation({ theme, onToggleTheme, onHome, onLogin,")

app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Applied dashboard removal, home introduction, points terminology, contest partitions, section titles and user administration UI.")
