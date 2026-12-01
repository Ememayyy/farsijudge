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

def edit_dashboard(block: str) -> str:
    block = block.replace("onReviewQuestions, onLeaderboard }:", "onReviewQuestions, onLeaderboard, onParticipants }:", 1)
    block = block.replace(
        "onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void",
        "onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void; onParticipants: (exam: Exam) => void",
        1
    )
    block = block.replace("  const [participantsExam, setParticipantsExam] = useState<Exam | null>(null)\n", "", 1)
    block = block.replace("  if (participantsExam) return <ContestParticipantsPanel exam={participantsExam} onBack={() => setParticipantsExam(null)} />\n", "", 1)
    block = block.replace("setParticipantsExam(exam)", "onParticipants(exam)")
    return block

def edit_welcome(block: str) -> str:
    block = block.replace("onReviewQuestions, onLeaderboard }:", "onReviewQuestions, onLeaderboard, onParticipants }:", 1)
    block = block.replace(
        "onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void",
        "onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void; onParticipants: (exam: Exam) => void",
        1
    )
    block = block.replace("  const [participantsExam, setParticipantsExam] = useState<Exam | null>(null)\n", "", 1)
    block = block.replace("  if (participantsExam) return <ContestParticipantsPanel exam={participantsExam} onBack={() => setParticipantsExam(null)} />\n", "", 1)
    block = block.replace("setParticipantsExam(exam)", "onParticipants(exam)")
    return block

edit_component("Dashboard", "\nfunction StatusBadge(", edit_dashboard)
edit_component("WelcomePage", "\nfunction RegistrationPage(", edit_welcome)

# Wire participant actions from both contest directories to the App-level route.
once(
    "onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}",
    "onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}\n      onParticipants={(exam) => { setSelectedParticipantsExam(exam); setPage('participants') }}",
    "public directory participant navigation",
    2
)
once(
    "onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}",
    "onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}\n          onParticipants={(exam) => { setSelectedParticipantsExam(exam); setPage('participants') }}",
    "signed-in directory participant navigation"
)

# /contests is the signed-in contest dashboard and the public contest catalogue.
once(
    "if (!isLoggedIn && page === 'welcome') {",
    "if (!isLoggedIn && (page === 'welcome' || page === 'contests')) {",
    "public contest directory route"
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
