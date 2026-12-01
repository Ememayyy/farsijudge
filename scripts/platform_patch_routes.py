#!/usr/bin/env python3
"""Add history-backed, deep-linkable routes for FarsiJudge on GitHub Pages."""
from pathlib import Path
import re

app_path = Path("src/App.tsx")
s = app_path.read_text(encoding="utf-8")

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

# useRef is used to distinguish browser back/forward navigation from app navigation.
react_import = re.search(r"(import\s*(?:React,\s*)?\{)([^}]*)(\}\s*from\s*['\"]react['\"])", s)
if not react_import:
    raise SystemExit("Could not locate the React hooks import.")
if not re.search(r"\buseRef\b", react_import.group(2)):
    replacement = react_import.group(1) + react_import.group(2).rstrip() + ", useRef " + react_import.group(3)
    s = s[:react_import.start()] + replacement + s[react_import.end():]

once(
    "const [selectedPublicExam, setSelectedPublicExam] = useState<Exam | null>(null)\n  const [routeSnapshotReady, setRouteSnapshotReady] = useState(false)",
    "const [selectedPublicExam, setSelectedPublicExam] = useState<Exam | null>(null)\n  const [selectedParticipantsExam, setSelectedParticipantsExam] = useState<Exam | null>(null)\n  const [routeSnapshotReady, setRouteSnapshotReady] = useState(false)\n  const [pendingRoute, setPendingRoute] = useState<{ page: Page; examId: string } | null>(null)\n  const historyPopRef = useRef(false)",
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
  const parseAppPath = (pathname = window.location.pathname): { page: Page; examId: string | null; authMode: 'login' | 'register' | null } => {
    const parts = readAppPath(pathname).split('/').filter(Boolean)
    if (parts.length === 0) return { page: 'welcome', examId: null, authMode: null }
    if (parts[0] === 'contests') {
      if (parts.length === 1) return { page: 'contests', examId: null, authMode: null }
      const examId = decodeURIComponent(parts[1])
      const suffix = parts[2] || ''
      const page: Page = suffix === 'register' ? 'registration'
        : suffix === 'participants' ? 'participants'
        : suffix === 'leaderboard' ? 'leaderboard'
        : suffix === 'questions' ? 'public-questions'
        : 'exam'
      return { page, examId, authMode: null }
    }
    if (parts[0] === 'login') return { page: 'auth', examId: null, authMode: 'login' }
    if (parts[0] === 'register') return { page: 'auth', examId: null, authMode: 'register' }
    if (parts[0] === 'admin') return { page: 'admin', examId: null, authMode: null }
    if (parts[0] === 'profile') return { page: 'profile', examId: null, authMode: null }
    if (parts[0] === 'team') return { page: 'team', examId: null, authMode: null }
    if (parts[0] === 'dashboard') return { page: 'dashboard', examId: null, authMode: null }
    return { page: 'welcome', examId: null, authMode: null }
  }
  const currentRouteUrl = () => {
    if (page === 'auth') return authMode === 'register' ? '/register' : '/login'
    if (page === 'dashboard' || page === 'contests') return '/contests'
    if (page === 'admin') return '/admin'
    if (page === 'profile') return '/profile'
    if (page === 'team') return '/team'
    if (page === 'registration') return selectedExam ? '/contests/' + selectedExam.id + '/register' : '/contests'
    if (page === 'exam') return selectedExam ? '/contests/' + selectedExam.id : '/contests'
    if (page === 'participants') return selectedParticipantsExam ? '/contests/' + selectedParticipantsExam.id + '/participants' : '/contests'
    if (page === 'leaderboard') return selectedPublicExam ? '/contests/' + selectedPublicExam.id + '/leaderboard' : '/contests'
    if (page === 'public-questions') return selectedPublicExam ? '/contests/' + selectedPublicExam.id + '/questions' : '/contests'
    return '/'
  }
  const applyBrowserRoute = () => {
    const route = parseAppPath()
    historyPopRef.current = true
    setPage(route.page)
    if (route.authMode) setAuthMode(route.authMode)
    if (route.examId) {
      setPendingRoute({ page: route.page, examId: route.examId })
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
  }, [routeSnapshotReady, pendingRoute, page, selectedExam?.id, selectedPublicExam?.id, selectedParticipantsExam?.id, authMode])
  useEffect(() => {
    if (!pendingRoute) return
    let alive = true
    const loadRouteExam = async () => {
      let exam = exams.find((item) => item.id === pendingRoute.examId) || null
      if (!exam && supabase) {
        const { data: publicRows } = await supabase.rpc('get_public_contests')
        if (!alive) return
        exam = ((publicRows || []) as Exam[]).find((item) => item.id === pendingRoute.examId) || null
      }
      if (!exam && supabase && session?.user.id) {
        const { data } = await supabase.from('exams').select('*').eq('id', pendingRoute.examId).maybeSingle()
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

app_path.write_text(s, encoding="utf-8")
print("History routing, direct-link restoration and contest participant routes added.")
