#!/usr/bin/env python3
"""Add history-backed, deep-linkable routes for FarsiJudge on GitHub Pages."""
from pathlib import Path
import re

app_path = Path("src/App.tsx")
css_path = Path("src/style.css")
s = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

def once(old: str, new: str, label: str, expected: int = 1) -> None:
    global s
    count = s.count(old)
    if count != expected:
        raise SystemExit(f"{label}: expected {expected} matches, found {count}")
    s = s.replace(old, new)

# Existing routes remain the source of truth for rendered content; these two
# aliases make the contest directory and participant directory addressable.
page_match = re.search(r"^type Page = (.+)$", s, re.M)
if not page_match:
    raise SystemExit("Page type declaration was not found.")
page_line = page_match.group(0)
for page_name in ("contests", "participants"):
    if "'" + page_name + "'" not in page_line:
        page_line = page_line.replace("'", "'", 1)
        page_line = page_line + " | '" + page_name + "'"
if page_line != page_match.group(0):
    s = s.replace(page_match.group(0), page_line, 1)

exam_match = re.search(r"^(?:export\s+)?(?:type|interface)\s+Exam\s*(?:=\s*)?\{", s, re.M)
if not exam_match:
    raise SystemExit("Exam type declaration was not found.")
exam_end = s.find("}", exam_match.end())
if exam_end < 0:
    raise SystemExit("Exam type declaration is not closed.")
if "contest_number" not in s[exam_match.end():exam_end]:
    s = s[:exam_match.end()] + "\n  contest_number?: number" + s[exam_match.end():]

# useRef is used to distinguish browser back/forward navigation from app navigation.
react_import = re.search(r"(import\s*(?:React,\s*)?\{)([^}]*)(\}\s*from\s*['\"]react['\"])", s)
if not react_import:
    raise SystemExit("Could not locate the React hooks import.")
if not re.search(r"\buseRef\b", react_import.group(2)):
    replacement = react_import.group(1) + react_import.group(2).rstrip() + ", useRef " + react_import.group(3)
    s = s[:react_import.start()] + replacement + s[react_import.end():]

once(
    "const [selectedPublicExam, setSelectedPublicExam] = useState<Exam | null>(null)\n  const [routeSnapshotReady, setRouteSnapshotReady] = useState(false)",
    "const [selectedPublicExam, setSelectedPublicExam] = useState<Exam | null>(null)\n  const [selectedParticipantsExam, setSelectedParticipantsExam] = useState<Exam | null>(null)\n  const [routeSnapshotReady, setRouteSnapshotReady] = useState(false)\n  const [pendingRoute, setPendingRoute] = useState<{ page: Page; contestNumber: number } | null>(null)\n  const historyPopRef = useRef(false)",
    "global participants route state"
)

# Extend the existing tab-resume snapshot with participant routes and aliases.
once(
    "const routes: Page[] = ['welcome', 'auth', 'dashboard', 'registration', 'exam', 'admin', 'profile', 'team', 'leaderboard', 'public-questions']",
    "const routes: Page[] = ['welcome', 'auth', 'dashboard', 'contests', 'registration', 'exam', 'admin', 'profile', 'team', 'leaderboard', 'public-questions', 'participants']",
    "persisted route allowlist"
)
once(
    "if (saved.selectedPublicExam && typeof saved.selectedPublicExam.id === 'string') setSelectedPublicExam(saved.selectedPublicExam as Exam)",
    "if (saved.selectedPublicExam && typeof saved.selectedPublicExam.id === 'string') setSelectedPublicExam(saved.selectedPublicExam as Exam)\n        if (saved.selectedParticipantsExam && typeof saved.selectedParticipantsExam.id === 'string') setSelectedParticipantsExam(saved.selectedParticipantsExam as Exam)",
    "restore participant selection"
)
once(
    "sessionStorage.setItem('farsijudge-route', JSON.stringify({ page, selectedExam, selectedPublicExam }))",
    "sessionStorage.setItem('farsijudge-route', JSON.stringify({ page, selectedExam, selectedPublicExam, selectedParticipantsExam }))",
    "persist participant selection"
)
once(
    "if (['exam', 'registration'].includes(page) && !selectedExam) setPage('dashboard')\n    if (['leaderboard', 'public-questions'].includes(page) && !selectedPublicExam) setPage(isLoggedIn ? 'dashboard' : 'welcome')",
    "if (['exam', 'registration'].includes(page) && !selectedExam && !pendingRoute) setPage('dashboard')\n    if (['leaderboard', 'public-questions'].includes(page) && !selectedPublicExam && !pendingRoute) setPage(isLoggedIn ? 'dashboard' : 'welcome')\n    if (page === 'participants' && !selectedParticipantsExam && !pendingRoute) setPage(isLoggedIn ? 'dashboard' : 'contests')",
    "route restore guards"
)
once(
    "  }, [routeSnapshotReady, page, selectedExam, selectedPublicExam, isLoggedIn])",
    "  }, [routeSnapshotReady, page, selectedExam, selectedPublicExam, selectedParticipantsExam, pendingRoute, isLoggedIn])",
    "route guard dependencies"
)

# Move participant selection out of child-local state so it can be restored by URL.
def edit_component(name: str, end_marker: str, edit):
    global s
    start = s.index("function " + name + "(")
    end = s.index(end_marker, start)
    block = s[start:end]
    block = edit(block)
    s = s[:start] + block + s[end:]

def add_participant_callback(block: str, component_name: str) -> str:
    signature = re.search(r"(function " + component_name + r"\(\{)([^}]*)(\}\s*:\s*\{)", block)
    if not signature:
        raise SystemExit("Could not parse " + component_name + " component props.")
    params = signature.group(2)
    if not re.search(r"\bonParticipants\b", params):
        params = params.rstrip() + ", onParticipants"
        block = block[:signature.start(2)] + params + block[signature.end(2):]

    signature = re.search(r"(function " + component_name + r"\(\{)([^}]*)(\}\s*:\s*\{)", block)
    close = re.search(r"\}\s*\)\s*\{", block[signature.end():])
    if not close:
        raise SystemExit("Could not find " + component_name + " prop type boundary.")
    type_end = signature.end() + close.start()
    type_body = block[signature.end():type_end]
    if "onParticipants:" not in type_body:
        block = block[:type_end].rstrip() + "; onParticipants: (exam: Exam) => void " + block[type_end:]

    block = block.replace("  const [participantsExam, setParticipantsExam] = useState<Exam | null>(null)\n", "", 1)
    block = block.replace("  if (participantsExam) return <ContestParticipantsPanel exam={participantsExam} onBack={() => setParticipantsExam(null)} />\n", "", 1)
    block = block.replace("setParticipantsExam(exam)", "onParticipants(exam)")
    if "onParticipants(exam)" in block and "onParticipants" not in params:
        raise SystemExit(component_name + " participant callback is not destructured.")
    return block

def edit_dashboard(block: str) -> str:
    return add_participant_callback(block, "Dashboard")

def edit_welcome(block: str) -> str:
    return add_participant_callback(block, "WelcomePage")

edit_component("Dashboard", "\nfunction StatusBadge(", edit_dashboard)
edit_component("WelcomePage", "\nfunction RegistrationPage(", edit_welcome)

public_contest_component = r'''
function PublicContestDirectory({ exams, now, onLogin, onRegister, onParticipants, onReviewQuestions, onLeaderboard }: {
  exams: Exam[]; now: number; onLogin: () => void; onRegister: () => void
  onParticipants: (exam: Exam) => void; onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void
}) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<'all' | 'upcoming' | 'active' | 'ended'>('all')
  const publicExams = exams.filter((exam) => exam.is_published)
  const upcoming = publicExams.filter((exam) => getStatus(exam, now) === 'upcoming')
  const active = publicExams.filter((exam) => getStatus(exam, now) === 'active')
  const ended = publicExams.filter((exam) => getStatus(exam, now) === 'ended')
  const visible = (filter === 'upcoming' ? upcoming : filter === 'active' ? active : filter === 'ended' ? ended : publicExams)
    .filter((exam) => (exam.title + ' ' + (exam.description || '') + ' ' + (exam.tags || []).join(' ')).toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))
    .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime())
  return <div className="oj-public-home">
    <header className="oj-public-header">
      <a className="oj-brand" href={import.meta.env.BASE_URL}><span className="oj-brand-mark"><img src={import.meta.env.BASE_URL + 'fj-logo.svg'} alt="FJ" /></span><span><b>فارسی جاج</b><small>ONLINE JUDGE & CONTESTS</small></span></a>
      <nav className="oj-public-nav"><a href={import.meta.env.BASE_URL}>خانه</a><a className="active" href="#contest-directory">مسابقه‌ها</a></nav>
      <div className="oj-public-actions"><button className="oj-login-button" onClick={onLogin}>ورود</button><button className="oj-signup-button" onClick={onRegister}>ساخت حساب <ArrowLeft size={15} /></button></div>
    </header>
    <main className="oj-public-main">
      <section id="contest-directory" className="oj-public-directory">
        <div className="oj-public-directory-heading"><div><div className="oj-overline">CONTEST DIRECTORY</div><h1>فهرست مسابقه‌ها</h1><p>مسابقه‌های منتشرشده، رقابت‌های پیش‌رو و آرشیو نتایج</p></div><label className="oj-search"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="جست‌وجوی عنوان یا موضوع..." /></label></div>
        <div className="oj-directory-toolbar"><div className="oj-filter-tabs">{([['all','همه'],['upcoming','پیش‌رو'],['active','فعال'],['ended','پایان‌یافته']] as const).map(([value,label]) => <button key={value} className={filter === value ? 'active' : ''} onClick={() => setFilter(value)}>{label}<span>{value === 'all' ? publicExams.length : value === 'upcoming' ? upcoming.length : value === 'active' ? active.length : ended.length}</span></button>)}</div><span className="oj-results-count">{fa(visible.length)} مسابقه</span></div>
        <div className="oj-public-contest-list">
          {visible.map((exam) => {
            const status = getStatus(exam, now)
            return <article className="oj-public-contest-row" key={exam.id}>
              <div className="oj-public-contest-indicator"><StatusBadge status={status} /></div>
              <div className="oj-public-contest-copy"><b>{exam.title}</b><p>{exam.description || 'مسابقهٔ علمی فارسی جاج'}</p><ContestTagList tags={exam.tags} compact /><small><CalendarDays size={12} />{dateText(exam.starts_at)} · {fa(exam.duration_minutes)} دقیقه</small></div>
              <div className="oj-public-contest-actions">
                {status === 'ended'
                  ? <><button onClick={() => onReviewQuestions(exam)}>صورت سؤال</button><button onClick={() => onLeaderboard(exam)}>رتبه‌بندی</button></>
                  : <button className="primary" onClick={status === 'upcoming' ? onRegister : onLogin}>{status === 'upcoming' ? 'ثبت‌نام' : 'ورود به مسابقه'} <ArrowLeft size={14} /></button>}
                <button onClick={() => onParticipants(exam)}><Users size={14} />شرکت‌کنندگان</button>
              </div>
            </article>
          })}
          {visible.length === 0 && <div className="oj-empty-state"><CalendarDays size={25} /><b>{publicExams.length ? 'مسابقه‌ای با این مشخصات پیدا نشد' : 'هنوز مسابقه‌ای منتشر نشده است'}</b><p>فیلتر یا عبارت جست‌وجو را تغییر بده یا بعداً دوباره سر بزن.</p></div>}
        </div>
      </section>
    </main>
    <footer className="oj-public-footer"><b>FARSI JUDGE</b><span>پلتفرمی برای فکر کردن، رقابت کردن و پیشرفت.</span><span>© {new Date().getFullYear()} FarsiJudge</span></footer>
  </div>
}
'''
if "function PublicContestDirectory(" not in s:
    once("function WelcomePage(", public_contest_component + "\nfunction WelcomePage(", "standalone public contest directory component")

# Wire participant actions from both contest directories to the App-level route.
once(
    "onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}",
    "onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}\n      onParticipants={(exam) => { setSelectedParticipantsExam(exam); setPage('participants') }}",
    "public directory participant navigation",
    2
)
# /contests is the signed-in contest dashboard and the public contest catalogue.
once(
    '<a href="#oj-public-contests">مسابقه‌ها</a>',
    '<a href={import.meta.env.BASE_URL + "contests"}>مسابقه‌ها</a>',
    "public navigation uses dedicated contests route"
)
once(
    "if (!isLoggedIn && page === 'welcome') {",
    """if (!isLoggedIn && page === 'contests') {
    return <PublicContestDirectory
      exams={exams} now={now}
      onLogin={() => { setAuthMode('login'); setPage('auth') }}
      onRegister={() => { setAuthMode('register'); setPage('auth') }}
      onParticipants={(exam) => { setSelectedParticipantsExam(exam); setPage('participants') }}
      onReviewQuestions={(exam) => { setSelectedPublicExam(exam); setPage('public-questions') }}
      onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}
    />
  }

  if (!isLoggedIn && page === 'welcome') {""",
    "standalone public contest directory route"
)
once(
    "{page === 'dashboard' && <Dashboard",
    "{(page === 'dashboard' || page === 'contests') && <Dashboard",
    "dashboard contest route"
)
# Keep the contest item selected in the sidebar for both aliases.
s = s.replace("page === 'dashboard' ? 'nav-item selected' : 'nav-item'",
              "(page === 'dashboard' || page === 'contests') ? 'nav-item selected' : 'nav-item'")

# A participant directory is a first-class App route rather than child-only state.
once(
    "  if (!isLoggedIn && selectedPublicExam && page === 'leaderboard') {",
    "  if (page === 'participants' && selectedParticipantsExam) {\n    return <ContestParticipantsPanel exam={selectedParticipantsExam} onBack={() => { setSelectedParticipantsExam(null); setPage(isLoggedIn ? 'dashboard' : 'contests') }} />\n  }\n\n  if (!isLoggedIn && selectedPublicExam && page === 'leaderboard') {",
    "render participant route"
)

# Map app routes to clean, stable URLs under Vite's current base path.
routing_code = r'''
  const routeBasePath = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '')
  const routeUrl = (path: string) => (routeBasePath || '') + (path.startsWith('/') ? path : '/' + path)
  const readAppPath = (pathname = window.location.pathname) => {
    let localPath = pathname
    if (routeBasePath && localPath.startsWith(routeBasePath)) localPath = localPath.slice(routeBasePath.length) || '/'
    if (!localPath.startsWith('/')) localPath = '/' + localPath
    return localPath.replace(/\/+$/, '') || '/'
  }
  const parseAppPath = (pathname = window.location.pathname): { page: Page; contestNumber: number | null; authMode: 'login' | 'register' | null } => {
    const parts = readAppPath(pathname).split('/').filter(Boolean)
    if (parts.length === 0) return { page: 'contests', contestNumber: null, authMode: null }
    if (parts[0] === 'contests') {
      if (parts.length === 1) return { page: 'contests', contestNumber: null, authMode: null }
      if (!/^[0-9]+$/.test(parts[1])) return { page: 'contests', contestNumber: null, authMode: null }
      const contestNumber = Number(parts[1])
      if (!Number.isSafeInteger(contestNumber) || contestNumber < 1) return { page: 'contests', contestNumber: null, authMode: null }
      const suffix = parts[2] || ''
      const page: Page = suffix === 'register' ? 'registration'
        : suffix === 'participants' ? 'participants'
        : suffix === 'leaderboard' ? 'leaderboard'
        : suffix === 'questions' ? 'public-questions'
        : 'exam'
      return { page, contestNumber, authMode: null }
    }
    if (parts[0] === 'login') return { page: 'auth', contestNumber: null, authMode: 'login' }
    if (parts[0] === 'register') return { page: 'auth', contestNumber: null, authMode: 'register' }
    if (parts[0] === 'admin') return { page: 'admin', contestNumber: null, authMode: null }
    if (parts[0] === 'profile') return { page: 'profile', contestNumber: null, authMode: null }
    if (parts[0] === 'team') return { page: 'team', contestNumber: null, authMode: null }
    if (parts[0] === 'dashboard') return { page: 'dashboard', contestNumber: null, authMode: null }
    return { page: 'contests', contestNumber: null, authMode: null }
  }
  const contestPath = (exam: Exam | null, suffix = '') =>
    exam?.contest_number ? '/contests/' + exam.contest_number + suffix : '/contests'
  const currentRouteUrl = () => {
    if (page === 'auth') return authMode === 'register' ? '/register' : '/login'
    if (page === 'dashboard' || page === 'contests' || page === 'welcome') return '/contests'
    if (page === 'admin') return '/admin'
    if (page === 'profile') return '/profile'
    if (page === 'team') return '/team'
    if (page === 'registration') return contestPath(selectedExam, '/register')
    if (page === 'exam') return contestPath(selectedExam)
    if (page === 'participants') return contestPath(selectedParticipantsExam, '/participants')
    if (page === 'leaderboard') return contestPath(selectedPublicExam, '/leaderboard')
    if (page === 'public-questions') return contestPath(selectedPublicExam, '/questions')
    return '/contests'
  }
  const applyBrowserRoute = () => {
    const route = parseAppPath()
    historyPopRef.current = true
    setPage(route.page)
    if (route.authMode) setAuthMode(route.authMode)
    if (route.contestNumber !== null) {
      setPendingRoute({ page: route.page, contestNumber: route.contestNumber })
    } else {
      setPendingRoute(null)
      setSelectedExam(null)
      setSelectedPublicExam(null)
      setSelectedParticipantsExam(null)
    }
  }
  useEffect(() => {
    if (!routeSnapshotReady) return
    applyBrowserRoute()
    const onPopState = () => applyBrowserRoute()
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [routeSnapshotReady])
  useEffect(() => {
    if (!routeSnapshotReady || pendingRoute) return
    const destination = routeUrl(currentRouteUrl())
    if (window.location.pathname !== destination) {
      if (historyPopRef.current) window.history.replaceState({ farsiJudge: true }, '', destination)
      else window.history.pushState({ farsiJudge: true }, '', destination)
    }
    historyPopRef.current = false
  }, [routeSnapshotReady, pendingRoute, page, selectedExam?.contest_number, selectedPublicExam?.contest_number, selectedParticipantsExam?.contest_number, authMode])
  useEffect(() => {
    if (!pendingRoute) return
    let alive = true
    const loadRouteExam = async () => {
      let exam = exams.find((item) => Number(item.contest_number) === pendingRoute.contestNumber) || null
      if (!exam && supabase) {
        const { data: publicRows } = await supabase.rpc('get_public_contests')
        if (!alive) return
        exam = ((publicRows || []) as Exam[]).find((item) => Number(item.contest_number) === pendingRoute.contestNumber) || null
      }
      if (!exam && supabase && session?.user.id) {
        const { data } = await supabase.from('exams').select('*').eq('contest_number', pendingRoute.contestNumber).maybeSingle()
        if (!alive) return
        if (data) exam = data as Exam
      }
      if (!alive) return
      if (!exam) {
        setPendingRoute(null)
        setPage(session?.user.id ? 'dashboard' : 'contests')
        return
      }
      if (pendingRoute.page === 'leaderboard' || pendingRoute.page === 'public-questions') {
        setSelectedPublicExam(exam)
      } else if (pendingRoute.page === 'participants') {
        setSelectedParticipantsExam(exam)
      } else {
        setSelectedExam(exam)
      }
      setPendingRoute(null)
    }
    void loadRouteExam()
    return () => { alive = false }
  }, [pendingRoute, exams, session?.user.id])
'''
once(
    "  const chooseRegistration = (exam: Exam) => {",
    routing_code + "\n  const chooseRegistration = (exam: Exam) => {",
    "browser routing and direct-link hydration"
)

# Add the stable public ID to the existing contest query.
s = s.replace("results_release_at,announcement,tags,created_at", "results_release_at,announcement,tags,contest_number,created_at")

# Keep legacy dashboards usable until Migration 013 is applied.
once(
    "    if (profileResponse.data) {",
    """    if (examResponse.error?.message?.includes('contest_number')) {
      const legacyExamResponse = await supabase.from('exams')
        .select('id,title,description,starts_at,duration_minutes,is_published,end_at_override,allow_late_registration,registration_closes_at,results_release_at,announcement,tags,created_at')
        .order('starts_at', { ascending: false })
      if (!legacyExamResponse.error) Object.assign(examResponse, { data: legacyExamResponse.data, error: null })
    }
    if (profileResponse.data) {""",
    "legacy contest query fallback"
)


# A separate desktop visual panel; the working login/register form remains shared.
auth_anchor = '<div className="auth-form-wrap">'
if 'className="fj-auth-visual"' not in s:
    if s.count(auth_anchor) != 1:
        raise SystemExit("Could not locate the single authentication form wrapper.")
    auth_visual = r'''<div className="fj-auth-visual">
      <div className="fj-auth-brand"><img src={import.meta.env.BASE_URL + 'fj-logo.svg'} alt="FarsiJudge" /><span><b>فارسی جاج</b><small>FARSIJUDGE · ONLINE CONTESTS</small></span></div>
      <div className="fj-auth-visual-main">
        <span className="fj-auth-eyebrow">THINK · SOLVE · COMPETE</span>
        <h1>{authMode === 'login' ? 'خوش برگشتی به دنیای رقابت.' : 'مسیر رقابتت را از اینجا شروع کن.'}</h1>
        <p>{authMode === 'login' ? 'وارد حساب خودت شو و مسابقه‌ها، تیم و نتایجت را در یک فضای یکپارچه دنبال کن.' : 'حساب بساز، در مسابقه‌های علمی شرکت کن، تیم تشکیل بده و پیشرفتت را قدم‌به‌قدم ببین.'}</p>
      </div>
      <div className="fj-auth-feature-list"><span>مسابقه‌های منظم و زمان‌بندی‌شده</span><span>رقابت انفرادی و تیمی</span><span>نتایج و آرشیو قابل پیگیری</span></div>
    </div>
    '''
    s = s.replace(auth_anchor, auth_visual + auth_anchor, 1)

# Display the short numeric ID wherever a contest is listed.
dashboard_title = '<div className="oj-contest-row-main"><button className="oj-contest-title"'
if dashboard_title in s and "CONTEST #{exam.contest_number}" not in s:
    s = s.replace(dashboard_title, '<div className="oj-contest-row-main">{exam.contest_number && <span className="fj-contest-id">CONTEST #{exam.contest_number}</span>}<button className="oj-contest-title"', 1)
public_title = '<div className="oj-public-contest-copy"><b>{exam.title}</b>'
if public_title in s and 'className="fj-public-contest-title"' not in s:
    s = s.replace(public_title, '<div className="oj-public-contest-copy"><div className="fj-public-contest-title"><b>{exam.title}</b>{exam.contest_number && <span className="fj-contest-id">#{exam.contest_number}</span>}</div>')
participant_title = '<div><div className="oj-overline">CONTEST LINEUP</div><h1>{exam.title}</h1>'
if participant_title in s and "CONTEST #{exam.contest_number}" not in s:
    s = s.replace(participant_title, '<div><div className="oj-overline">CONTEST LINEUP</div><h1>{exam.title}</h1>{exam.contest_number && <span className="fj-contest-id">CONTEST #{exam.contest_number}</span>}', 1)

# Replace the old countdown with a clearer, non-zero-units design.
countdown_start = s.index("function CountdownDisplay(")
countdown_end = s.index("\nfunction RegistrationPage(", countdown_start)
countdown_component = """function CountdownDisplay({ seconds, compact = false }: { seconds: number; compact?: boolean }) {
  const remaining = Math.max(0, Math.floor(seconds))
  const units = [
    { value: Math.floor(remaining / 86400), label: 'روز' },
    { value: Math.floor((remaining % 86400) / 3600), label: 'ساعت' },
    { value: Math.floor((remaining % 3600) / 60), label: 'دقیقه' },
    { value: remaining % 60, label: 'ثانیه' },
  ].filter((unit) => unit.value > 0)
  const visibleUnits = units.length ? units : [{ value: 0, label: 'ثانیه' }]
  return <div className={compact ? 'oj-countdown compact' : 'oj-countdown'} aria-label="زمان باقی‌مانده تا شروع مسابقه">
    <span className="oj-countdown-caption">تا شروع مسابقه</span>
    <div className="oj-countdown-units">
      {visibleUnits.map((unit) => <span className="oj-countdown-unit" key={unit.label}><b>{fa(unit.value)}</b><small>{unit.label}</small></span>)}
    </div>
  </div>
}
"""
s = s[:countdown_start] + countdown_component + s[countdown_end:]

# Add the stable public ID to the existing contest query.
s = s.replace("results_release_at,announcement,tags,created_at", "results_release_at,announcement,tags,contest_number,created_at")

# A separate desktop visual panel; the working login/register form remains shared.
auth_anchor = '<div className="auth-form-wrap">'
if 'className="fj-auth-visual"' not in s:
    if s.count(auth_anchor) != 1:
        raise SystemExit("Could not locate the single authentication form wrapper.")
    auth_visual = r'''<div className="fj-auth-visual">
      <div className="fj-auth-brand"><img src={import.meta.env.BASE_URL + 'fj-logo.svg'} alt="FarsiJudge" /><span><b>فارسی جاج</b><small>FARSIJUDGE · ONLINE CONTESTS</small></span></div>
      <div className="fj-auth-visual-main">
        <span className="fj-auth-eyebrow">THINK · SOLVE · COMPETE</span>
        <h1>{authMode === 'login' ? 'خوش برگشتی به دنیای رقابت.' : 'مسیر رقابتت را از اینجا شروع کن.'}</h1>
        <p>{authMode === 'login' ? 'وارد حساب خودت شو و مسابقه‌ها، تیم و نتایجت را در یک فضای یکپارچه دنبال کن.' : 'حساب بساز، در مسابقه‌های علمی شرکت کن، تیم تشکیل بده و پیشرفتت را قدم‌به‌قدم ببین.'}</p>
      </div>
      <div className="fj-auth-feature-list"><span>مسابقه‌های منظم و زمان‌بندی‌شده</span><span>رقابت انفرادی و تیمی</span><span>نتایج و آرشیو قابل پیگیری</span></div>
    </div>
    '''
    s = s.replace(auth_anchor, auth_visual + auth_anchor, 1)

css += "\n/* FJ UX FRIENDLY FINISH v1 — clear contest IDs, countdowns and responsive auth */\n.fj-contest-id {\n  display:inline-flex; align-items:center; width:fit-content; direction:ltr;\n  padding:4px 8px; border:1px solid rgba(145,112,255,.25); border-radius:8px;\n  color:var(--fj-violet,var(--accent)); background:rgba(145,112,255,.08);\n  font:800 9px/1.2 ui-monospace,SFMono-Regular,Consolas,monospace; letter-spacing:.35px;\n}\n.fj-public-contest-title { display:flex; align-items:center; flex-wrap:wrap; gap:9px; }\n.fj-public-contest-title b { min-width:0; }\n.oj-contest-row-main .fj-contest-id { margin-bottom:5px; }\n.fj-participants-hero .fj-contest-id { margin-top:5px; }\n\n.oj-next-contest { position:relative; overflow:hidden; }\n.oj-next-contest::before {\n  content:\"\"; position:absolute; inset:-45% -15% auto 45%; height:150px; pointer-events:none;\n  background:radial-gradient(ellipse,rgba(145,112,255,.16),transparent 68%);\n}\n.oj-countdown { position:relative; display:grid; gap:6px; margin-top:13px; }\n.oj-countdown-caption { color:var(--muted); font-size:9px; font-weight:800; }\n.oj-countdown-units { display:grid; grid-template-columns:repeat(auto-fit,minmax(55px,1fr)); gap:6px; }\n.oj-countdown-unit {\n  min-width:0; min-height:58px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:4px;\n  padding:8px 4px; border:1px solid rgba(145,112,255,.22); border-radius:12px;\n  background:linear-gradient(155deg,rgba(145,112,255,.14),rgba(83,190,224,.055));\n  box-shadow:inset 0 1px rgba(255,255,255,.08),0 6px 16px rgba(80,60,150,.045);\n}\n.oj-countdown-unit b {\n  color:var(--text); font:900 20px/1.1 ui-monospace,SFMono-Regular,Consolas,monospace;\n  font-variant-numeric:tabular-nums; letter-spacing:-.7px;\n}\n.oj-countdown-unit small { color:var(--muted); font-size:9px; font-weight:750; }\n.oj-countdown.compact { margin-top:12px; }\n.oj-countdown.compact .oj-countdown-units { gap:5px; }\n.oj-countdown.compact .oj-countdown-unit { min-height:48px; padding:6px 3px; border-radius:10px; }\n.oj-countdown.compact .oj-countdown-unit b { font-size:17px; }\n.oj-countdown.compact .oj-countdown-unit small { font-size:8px; }\n.start-countdown .oj-countdown { min-width:min(100%,290px); margin:0; }\n@media(max-width:520px) {\n  .oj-countdown-unit { min-height:49px; }\n  .oj-countdown-unit b { font-size:17px; }\n}\n\n/* Desktop authentication: split visual + form. Mobile/tablet: one focused column. */\n@media(min-width:901px) {\n  .auth-shell {\n    width:min(1220px,calc(100% - 48px)); min-height:min(790px,calc(100svh - 56px)); height:auto;\n    margin:28px auto; padding:0; grid-template-columns:minmax(0,1.02fr) minmax(420px,.98fr);\n    gap:0; border:1px solid var(--fj-border,var(--line)); border-radius:26px; overflow:hidden;\n    background:var(--panel); box-shadow:0 28px 90px rgba(0,0,0,.17),0 4px 18px rgba(100,75,180,.07);\n  }\n  .auth-shell > .fj-auth-visual {\n    position:relative; isolation:isolate; display:flex; flex-direction:column; justify-content:space-between;\n    min-width:0; min-height:100%; overflow:hidden; padding:clamp(34px,5vw,68px);\n    color:#f7f5ff; background:\n      radial-gradient(ellipse at 18% 15%,rgba(145,112,255,.38),transparent 28rem),\n      radial-gradient(ellipse at 90% 92%,rgba(69,192,218,.19),transparent 25rem),\n      linear-gradient(145deg,#19172c,#111827 76%);\n  }\n  .fj-auth-visual::after {\n    content:\"\"; position:absolute; z-index:-1; width:390px; height:390px; left:-155px; bottom:-210px;\n    border:1px solid rgba(194,177,255,.18); border-radius:50%;\n    box-shadow:0 0 0 35px rgba(194,177,255,.035),0 0 0 75px rgba(194,177,255,.025);\n  }\n  .fj-auth-brand { display:flex; align-items:center; gap:13px; }\n  .fj-auth-brand img { width:52px; height:52px; border-radius:16px; }\n  .fj-auth-brand span { display:flex; flex-direction:column; gap:4px; }\n  .fj-auth-brand b { color:#fff; font-size:17px; font-weight:950; }\n  .fj-auth-brand small { color:rgba(232,228,255,.62); font-size:8px; letter-spacing:1.35px; direction:ltr; }\n  .fj-auth-visual-main { max-width:540px; margin-block:auto; padding-block:50px; }\n  .fj-auth-eyebrow { color:#bba8ff; font:850 10px/1.4 ui-sans-serif,system-ui,sans-serif; letter-spacing:1.45px; }\n  .fj-auth-visual-main h1 { margin:20px 0 14px; color:#fff; font-size:clamp(34px,4vw,51px); font-weight:950; line-height:1.45; letter-spacing:-1px; }\n  .fj-auth-visual-main p { max-width:470px; color:rgba(235,232,248,.72); font-size:13px; line-height:2.2; }\n  .fj-auth-feature-list { display:flex; flex-wrap:wrap; gap:8px; }\n  .fj-auth-feature-list span { padding:8px 11px; border:1px solid rgba(221,214,255,.15); border-radius:999px; color:rgba(244,241,255,.82); background:rgba(255,255,255,.055); font-size:9px; font-weight:750; }\n  .auth-shell .mobile-brand { display:none; }\n  .auth-shell > .auth-form-wrap {\n    width:100%; max-width:none; min-height:100%; margin:0; padding:clamp(36px,4.4vw,66px);\n    justify-content:center; border:0; border-radius:0; box-shadow:none;\n  }\n}\n@media(max-width:900px) {\n  .auth-shell { display:grid; grid-template-columns:minmax(0,1fr); align-content:center; }\n  .auth-shell > .fj-auth-visual { display:none; }\n  .auth-shell > .auth-form-wrap { width:min(100%,700px); max-width:700px; margin:0 auto; }\n  .auth-shell .mobile-brand { display:flex; }\n}\n\n/* Friendlier keyboard navigation, feedback and responsive contest cards. */\n.oj-app-shell button:focus-visible,\n.oj-public-home button:focus-visible,\n.oj-public-home a:focus-visible,\n.auth-shell button:focus-visible,\n.auth-shell a:focus-visible,\n.fj-participants-page button:focus-visible {\n  outline:3px solid color-mix(in srgb,var(--fj-violet,var(--accent)) 65%,transparent);\n  outline-offset:3px;\n}\n.oj-app-shell .button, .oj-public-home button, .auth-shell button {\n  transition:transform .16s ease,box-shadow .16s ease,border-color .16s ease,background .16s ease;\n}\n.oj-app-shell .button:not(:disabled):hover,\n.oj-public-home button:hover,\n.auth-shell button:hover { transform:translateY(-1px); }\n.oj-app-shell .oj-contest-row,\n.oj-public-home .oj-public-contest-row {\n  transition:border-color .18s ease,box-shadow .18s ease,transform .18s ease;\n}\n.oj-app-shell .oj-contest-row:hover,\n.oj-public-home .oj-public-contest-row:hover {\n  border-color:color-mix(in srgb,var(--fj-violet) 42%,var(--line));\n  box-shadow:0 13px 34px rgba(50,35,110,.07);\n}\n.oj-app-shell .page-content { scroll-margin-top:135px; }\n.oj-app-shell .oj-dashboard-heading p,\n.oj-app-shell .oj-directory-head p,\n.oj-public-home .oj-public-directory-heading p { max-width:680px; line-height:2; }\n.oj-public-home .oj-public-contest-actions { display:flex; flex-wrap:wrap; gap:7px; }\n.oj-public-home .oj-public-contest-actions button { min-height:38px; border-radius:10px; }\n.oj-app-shell input:focus-visible,\n.oj-app-shell textarea:focus-visible,\n.oj-app-shell select:focus-visible,\n.oj-public-home input:focus-visible,\n.auth-shell input:focus-visible {\n  outline:2px solid rgba(145,112,255,.62); outline-offset:2px;\n}\n@media(prefers-reduced-motion:reduce) {\n  .oj-app-shell *, .oj-public-home *, .auth-shell * { transition-duration:.01ms !important; }\n}\n"
app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("History routing, direct-link restoration and contest participant routes added.")
