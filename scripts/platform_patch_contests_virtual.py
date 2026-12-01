from pathlib import Path
import re

app_path = Path("src/App.tsx")
css_path = Path("src/style.css")
s = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")


def once(old: str, new: str, label: str, expected: int = 1):
    global s
    count = s.count(old)
    if count != expected:
        raise SystemExit(f"{label}: expected {expected} matches, found {count}")
    s = s.replace(old, new, expected)


# 1) Remove the Google OAuth action entirely. Email/password authentication remains.
google_start = s.find('{authMode === \'login\' && <div className="fj-google-auth">')
if google_start >= 0:
    google_end = s.find("</div>}", google_start)
    if google_end < 0:
        raise SystemExit("Google sign-in section has no closing wrapper.")
    s = s[:google_start] + s[google_end + len("</div>}"):]
if "fj-google-auth" in s or "supabase.auth.signInWithOAuth" in s or "ادامه با حساب گوگل" in s:
    raise SystemExit("Google OAuth markup was not fully removed.")
google_css = css.rfind("/* Google sign-in */")
if google_css >= 0:
    css = css[:google_css]


# 2) Remove the Dashboard section entirely. Old links and saved routes land on مسابقات.
legacy_dashboard_route = "if (parts[0] === 'dashboard') return { page: 'dashboard', contestNumber: null, authMode: null, blogSlug: null }"
legacy_contests_route = "if (parts[0] === 'dashboard') return { page: 'contests', contestNumber: null, authMode: null, blogSlug: null }"
if legacy_dashboard_route in s:
    s = s.replace(legacy_dashboard_route, legacy_contests_route, 1)
elif legacy_contests_route not in s and "parts[0] === 'dashboard'" not in s:
    raise SystemExit("Legacy Dashboard URL parser was not found.")
s = s.replace("    if (saved.page === 'dashboard') return 'contests'\n", "")
if "if (saved.page === 'welcome') return 'home'" in s:
    s = s.replace(
        "if (saved.page === 'welcome') return 'home'",
        "if (saved.page === 'welcome') return 'home'\n    if (saved.page === 'dashboard') return 'contests'",
    )
s = s.replace("if (page === 'dashboard') return '/dashboard'", "if (page === 'dashboard') return '/contests'")
s = s.replace("setPage('dashboard')", "setPage('contests')")
s = s.replace("isLoggedIn ? 'dashboard' : 'contests'", "'contests'")

# Remove the Dashboard link from the shared desktop/mobile navigation.
dashboard_global_item = "    { page: 'dashboard', label: 'داشبورد', icon: <LayoutDashboard size={18} />, protected: true },\n"
s = s.replace(dashboard_global_item, "")
dashboard_side_item = """        <button className={page === 'dashboard' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('dashboard')}><LayoutDashboard size={18} />داشبورد</button>
"""
s = s.replace(dashboard_side_item, "")
dashboard_shortcut = """          <button onClick={() => onNavigate('dashboard')}><span><LayoutDashboard size={20} /></span><b>داشبورد</b><small>پیگیری مسابقه‌ها و کارنامه</small><ArrowLeft size={16} /></button>
"""
s = s.replace(dashboard_shortcut, "")

# Remove the dashboard route's JSX and the component itself, retaining shared StatCard
# and StatusBadge components used by Profile and contest pages.
s, dashboard_render_count = re.subn(
    r"\{page === 'dashboard' && <Dashboard[\s\S]*?\/>\}",
    "",
    s,
    count=1,
)
if "page === 'dashboard' && <Dashboard" in s:
    raise SystemExit("Dashboard page renderer remains after removal.")

dashboard_start = s.find("function Dashboard(")
dashboard_end = s.find("\nfunction StatusBadge(", dashboard_start)
if dashboard_start >= 0 and dashboard_end > dashboard_start:
    s = s[:dashboard_start] + s[dashboard_end:]
elif dashboard_start >= 0 or dashboard_end >= 0:
    raise SystemExit("Dashboard component boundaries are inconsistent.")

# No page state or breadcrumb should still point at Dashboard.
page_match = re.search(r"^type Page = (.+)$", s, re.M)
if page_match:
    page_values = [value.strip() for value in page_match.group(1).split("|")]
    page_values = [value for value in page_values if value != "'dashboard'"]
    s = s[:page_match.start()] + "type Page = " + " | ".join(page_values) + s[page_match.end():]
s = re.sub(r"page === 'dashboard'\s*\?\s*'داشبورد'\s*:\s*", "", s)
s = s.replace("page === 'contests' || page === 'dashboard' ? 'مسابقه‌ها'", "page === 'contests' ? 'مسابقات'")
s = s.replace("page === 'contests' || page === 'dashboard' ? 'داشبورد'", "page === 'contests' ? 'مسابقات'")

# Clean up any remaining legacy labels in breadcrumbs or back links.
s = s.replace("داشبورد", "مسابقات")

# Restore the shared statistic tile used by ProfilePage (it used to sit beside Dashboard).
if "function StatCard(" not in s:
    stat_component = r'''
function StatCard(props: any) {
  const label = props.label || props.title || props.name || ''
  const value = props.value ?? props.count ?? props.total ?? '—'
  const detail = props.description || props.subtitle || props.detail || props.caption || ''
  return <div className={'stat-card oj-shared-stat ' + (props.className || '')}>
    {props.icon && <span className="oj-shared-stat-icon">{props.icon}</span>}
    <span className="oj-shared-stat-copy">
      {label && <small>{label}</small>}
      <strong>{value}</strong>
      {detail && <em>{detail}</em>}
    </span>
  </div>
}
'''
    status_anchor = "\nfunction StatusBadge("
    if status_anchor not in s:
        raise SystemExit("Shared StatusBadge insertion point for StatCard was not found.")
    s = s.replace(status_anchor, "\n" + stat_component + status_anchor, 1)

# Any remaining state comparisons or fallback values must resolve to مسابقات, never Dashboard.
s = s.replace("page: 'dashboard'", "page: 'contests'")
s = s.replace("return 'dashboard'", "return 'contests'")
s = s.replace("page === 'dashboard'", "page === 'contests'")
s = s.replace("'dashboard',", "")
s = s.replace(" | 'dashboard'", "")

# Remove the now-unused icon import where Dashboard was its only consumer.
if s.count("LayoutDashboard") == 1:
    s = s.replace("LayoutDashboard, ", "")

if "function Dashboard(" in s or "<Dashboard" in s or "page === 'dashboard' &&" in s:
    raise SystemExit("Dashboard component or route remains after removal.")
if "داشبورد" in s:
    raise SystemExit("A visible Dashboard label remains after removal.")

# 3) Keep virtual attempts private and out of the ordinary contest feed.
exam_type_anchor = "  registration_mode?: RegistrationMode"
if "is_virtual?: boolean" not in s:
    once(exam_type_anchor, exam_type_anchor + "\n  is_virtual?: boolean\n  source_exam_id?: string | null", "add virtual exam typing")

# Exclude private attempts from the regular list while retaining them in the private RPC list.
extended_select = "'id,title,description,starts_at,duration_minutes,is_published,end_at_override,allow_late_registration,registration_closes_at,results_release_at,announcement,tags,registration_mode,contest_number,created_at,created_by'"
if extended_select in s and "registration_mode,contest_number,created_at,created_by,is_virtual" not in s:
    once(extended_select, "'id,title,description,starts_at,duration_minutes,is_published,end_at_override,allow_late_registration,registration_closes_at,results_release_at,announcement,tags,registration_mode,contest_number,created_at,created_by,is_virtual'", "select virtual flag for owner contest load")
once(
    "const rows = examResponse.data as Exam[]\n      setExams(rows)",
    "const rows = (examResponse.data as Exam[]).filter((row) => row.is_virtual !== true)\n      setExams(rows)",
    "hide private virtual attempts from the normal contest collection",
)
# Until migration 020 is run, the optional column is absent. Reuse the pre-020 fallback
# query rather than breaking all signed-in pages during the manual database rollout.
once(
    "if (examResponse.error?.message?.includes('contest_number')) {",
    "if (examResponse.error?.message?.includes('contest_number') || examResponse.error?.message?.includes('is_virtual')) {",
    "keep legacy exam query compatible before virtual-contest migration",
)

# The latest PublicContestDirectory is shared by guests and authenticated users.
dir_start = s.find("function PublicContestDirectory(")
dir_sig_end = s.find(") {", dir_start)
if dir_start < 0 or dir_sig_end < 0:
    raise SystemExit("PublicContestDirectory signature was not found.")
dir_sig = s[dir_start:dir_sig_end + 3]
if "savedContestIds" not in dir_sig:
    if "unregisterableIds, page," not in dir_sig:
        raise SystemExit("Could not locate the contest directory prop insertion point.")
    dir_sig = dir_sig.replace(
        "unregisterableIds, page,",
        "unregisterableIds, savedContestIds, onToggleSaved, onAddToCalendar, page,",
        1,
    )
    old_type = "onUnregister: (exam: Exam) => void; unregisterableIds: string[]"
    new_type = old_type + "\n  savedContestIds: string[]; onToggleSaved: (id: string) => void; onAddToCalendar: (exam: Exam) => void"
    if old_type not in dir_sig:
        raise SystemExit("Contest directory unregister props were not found.")
    dir_sig = dir_sig.replace(old_type, new_type, 1)
    s = s[:dir_start] + dir_sig + s[dir_sig_end + 3:]

# Add participant counts and private virtual-session state to the directory.
dir_start = s.find("function PublicContestDirectory(")
dir_end = s.find("\nfunction ", dir_start + 10)
if dir_end < 0:
    dir_end = len(s)
directory = s[dir_start:dir_end]
query_anchor = "  const [query, setQuery] = useState('')"
if "const [participantCounts" not in directory:
    state_block = r'''  const [participantCounts, setParticipantCounts] = useState<Record<string, number>>({})
  const [virtualSessions, setVirtualSessions] = useState<Exam[]>([])
  const [virtualTarget, setVirtualTarget] = useState<Exam | null>(null)
  const [virtualStartAt, setVirtualStartAt] = useState(() => {
    const d = new Date(Date.now() + 5 * 60_000)
    return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
  })
  const [virtualBusy, setVirtualBusy] = useState(false)
  const [virtualError, setVirtualError] = useState('')
  const savedSet = new Set(savedContestIds)

  useEffect(() => {
    const client = supabase
    if (!client) return
    let alive = true
    const loadCounts = async () => {
      const { data, error } = await client.rpc('get_contest_participant_counts')
      if (!alive || error || !Array.isArray(data)) return
      const next: Record<string, number> = {}
      for (const row of data as { exam_id: string; participant_count: number | string }[]) {
        next[row.exam_id] = Number(row.participant_count) || 0
      }
      setParticipantCounts(next)
    }
    void loadCounts()
    const timer = window.setInterval(() => { void loadCounts() }, 30000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [exams.length])

  const refreshVirtualSessions = async (): Promise<Exam[]> => {
    const client = supabase
    if (!client || !isLoggedIn) return []
    const { data, error } = await client.rpc('get_my_virtual_contests')
    if (error || !Array.isArray(data)) {
      if (error) setVirtualError('دریافت شبیه‌سازی‌های قبلی ناموفق بود: ' + error.message)
      return []
    }
    const rows = data as Exam[]
    setVirtualSessions(rows)
    return rows
  }

  useEffect(() => {
    let alive = true
    const client = supabase
    const loadVirtualSessions = async () => {
      if (!isLoggedIn || !client) {
        setVirtualSessions([])
        return
      }
      const { data, error } = await client.rpc('get_my_virtual_contests')
      if (!alive) return
      if (!error && Array.isArray(data)) setVirtualSessions(data as Exam[])
    }
    void loadVirtualSessions()
    return () => { alive = false }
  }, [isLoggedIn])

  const openVirtualDialog = (exam: Exam) => {
    const d = new Date(Date.now() + 5 * 60_000)
    setVirtualStartAt(new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16))
    setVirtualTarget(exam)
    setVirtualError('')
  }

  const createVirtualContest = async () => {
    const client = supabase
    if (!client || !virtualTarget || virtualBusy) return
    const start = new Date(virtualStartAt)
    if (!Number.isFinite(start.getTime()) || start.getTime() <= Date.now() + 30000) {
      setVirtualError('زمان شروع باید دست‌کم ۳۰ ثانیه از زمان فعلی جلوتر باشد.')
      return
    }
    setVirtualBusy(true)
    setVirtualError('')
    try {
      const { data, error } = await client.rpc('create_virtual_contest', {
        p_exam_id: virtualTarget.id,
        p_starts_at: start.toISOString(),
      })
      if (error) {
        setVirtualError(error.message)
        return
      }
      const virtualId = String(data || '')
      const rows = await refreshVirtualSessions()
      let created = rows.find((item) => item.id === virtualId) || null
      if (!created && virtualId) {
        const { data: directRow } = await client.from('exams').select('*').eq('id', virtualId).maybeSingle()
        if (directRow) created = directRow as Exam
      }
      if (!created) {
        setVirtualError('شبیه‌سازی ساخته شد، اما دریافت نسخهٔ خصوصی مسابقه ناموفق بود. صفحه را تازه‌سازی کن.')
        return
      }
      setVirtualTarget(null)
      onOpen(created)
    } finally {
      setVirtualBusy(false)
    }
  }

'''
    if query_anchor not in directory:
        raise SystemExit("Contest directory query state anchor was not found.")
    directory = directory.replace(query_anchor, state_block + query_anchor, 1)

# A saved contest receives a distinct row treatment.
directory = directory.replace(
    '<article className="oj-public-contest-row" key={exam.id}>',
    '<article className={savedSet.has(exam.id) ? "oj-public-contest-row fj-contest-saved-row" : "oj-public-contest-row"} key={exam.id}>',
    1,
)

# Place bookmark, calendar and numeric participant actions beside each contest.
utility_anchor = '      <div className="oj-public-contest-actions">'
utility_block = r'''      <div className="oj-public-contest-actions">
        <div className="oj-contest-utility-actions">
          <button type="button" className={savedSet.has(exam.id) ? 'oj-save-action is-saved' : 'oj-save-action'} aria-pressed={savedSet.has(exam.id)} onClick={() => onToggleSaved(exam.id)} title={savedSet.has(exam.id) ? 'برداشتن نشان' : 'نشان کردن مسابقه'}>
            {savedSet.has(exam.id) ? <BookmarkCheck size={14} /> : <Bookmark size={14} />}{savedSet.has(exam.id) ? 'نشان‌شده' : 'نشان کردن'}
          </button>
          <button type="button" className="oj-calendar-action" onClick={() => onAddToCalendar(exam)} title="افزودن مسابقه به تقویم"><CalendarPlus size={14} />تقویم</button>
          <button type="button" className="fj-contest-participant-count" onClick={() => onParticipants(exam)} aria-label={'نمایش ثبت‌نام‌کنندگان ' + exam.title} title="نمایش ثبت‌نام‌کنندگان">
            <span>#</span><b>{fa(participantCounts[exam.id] || 0)}</b>
          </button>
        </div>'''
if utility_block not in directory:
    if directory.count(utility_anchor) != 1:
        raise SystemExit("Contest action group anchor was not found exactly once.")
    directory = directory.replace(utility_anchor, utility_block, 1)

# Replace the text-only participant action with a universal arrow to the contest page.
participant_text_button = '<button onClick={() => onParticipants(exam)}><Users size={14} />شرکت‌کنندگان</button>'
if participant_text_button in directory:
    directory = directory.replace(participant_text_button, "", 1)
elif "شرکت‌کنندگان</button>" in directory:
    raise SystemExit("Unexpected participant action markup; refusing to leave the text button in place.")
arrow_button = '<button type="button" className="fj-contest-arrow-action" aria-label={"رفتن به صفحه مسابقه " + exam.title} title="صفحهٔ مسابقه" onClick={() => onOpen(exam)}><ArrowLeft size={17} /></button>'
actions_close = "      </div>\n    </article>"
if arrow_button not in directory:
    if directory.count(actions_close) < 1:
        raise SystemExit("Could not locate the end of contest row actions.")
    # Insert the arrow immediately before the action group closes.
    directory = directory.replace(actions_close, "        " + arrow_button + "\n" + actions_close, 1)

# Add virtual-contest creation to each ended contest, while requiring an authenticated user.
ended_actions = """{status === 'ended' && <><button onClick={() => onReviewQuestions(exam)}>صورت سؤال</button><button onClick={() => onLeaderboard(exam)}>رتبه‌بندی</button></>}"""
virtual_action = """{status === 'ended' && <><button onClick={() => onReviewQuestions(exam)}>صورت سؤال</button><button onClick={() => onLeaderboard(exam)}>رتبه‌بندی</button><button type="button" className="fj-virtual-action" onClick={() => isLoggedIn ? openVirtualDialog(exam) : onLogin()}><Clock3 size={14} />شبیه‌سازی</button></>}"""
if ended_actions in directory:
    directory = directory.replace(ended_actions, virtual_action, 1)
elif "className=\"fj-virtual-action\"" not in directory:
    raise SystemExit("Ended contest action anchor was not found.")

# Show the user's scheduled/running/completed private attempts separately from public contests.
virtual_section_anchor = "      </section>\n    </main>"
virtual_section = r'''      {isLoggedIn && virtualSessions.length > 0 && <section className="fj-virtual-sessions">
        <header><div><span>PRIVATE PRACTICE</span><h2>شبیه‌سازی‌های من</h2><p>این تلاش‌ها خصوصی‌اند و در رتبه‌بندی مسابقهٔ اصلی ثبت نمی‌شوند.</p></div><b>{fa(virtualSessions.length)} شبیه‌سازی</b></header>
        <div className="fj-virtual-session-list">{virtualSessions.map((item) => {
          const status = getStatus(item, now)
          return <article className="fj-virtual-session-row" key={item.id}>
            <div><b>{item.title}</b><small>نسخهٔ مجازی · {dateText(item.starts_at)} · {fa(item.duration_minutes)} دقیقه</small><StatusBadge status={status} /></div>
            <button type="button" onClick={() => onOpen(item)}>{status === 'upcoming' ? 'زمان‌بندی' : status === 'active' ? 'ورود به مسابقه' : 'مرور نتیجه'} <ArrowLeft size={14} /></button>
          </article>
        })}</div>
      </section>}
    </section>
    </main>'''
if "fj-virtual-sessions" not in directory:
    if directory.count(virtual_section_anchor) != 1:
        raise SystemExit("Could not locate the public contest directory closing section.")
    directory = directory.replace(virtual_section_anchor, virtual_section, 1)

# Add the private schedule dialog to the directory component, outside the page scroll flow.
directory_end = directory.rfind("\n}")
if directory_end < 0:
    raise SystemExit("Contest directory component closing brace was not found.")
modal = r'''
  {virtualTarget && <div className="fj-virtual-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !virtualBusy) setVirtualTarget(null) }}>
    <section className="fj-virtual-modal" role="dialog" aria-modal="true" aria-labelledby="fj-virtual-title">
      <button type="button" className="fj-virtual-modal-close" aria-label="بستن" disabled={virtualBusy} onClick={() => setVirtualTarget(null)}><XCircle size={19} /></button>
      <span className="fj-virtual-modal-kicker">VIRTUAL CONTEST</span>
      <h2 id="fj-virtual-title">زمان شبیه‌سازی مسابقه</h2>
      <p>یک زمان شروع انتخاب کن. نسخه‌ای خصوصی با همان سؤال‌ها، کلید پاسخ، ترتیب سؤال‌ها و مدت مسابقه ساخته می‌شود؛ ثبت‌نام و نتیجهٔ آن از مسابقهٔ اصلی جدا خواهد بود.</p>
      <label className="fj-virtual-time-label">تاریخ و ساعت شروع
        <input type="datetime-local" value={virtualStartAt} min={new Date(Date.now() + 30_000 - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 16)} onChange={(event) => setVirtualStartAt(event.target.value)} />
      </label>
      {virtualError && <p className="fj-virtual-error" role="alert">{virtualError}</p>}
      <div className="fj-virtual-modal-actions">
        <button type="button" className="button soft" disabled={virtualBusy} onClick={() => setVirtualTarget(null)}>انصراف</button>
        <button type="button" className="button primary" disabled={virtualBusy} onClick={() => void createVirtualContest()}>{virtualBusy ? 'در حال ساخت...' : 'ساخت و زمان‌بندی'} <ArrowLeft size={15} /></button>
      </div>
    </section>
  </div>}
'''
if "fj-virtual-modal-backdrop" not in directory:
    root_close = directory.rfind("  </div>\n}")
    if root_close < 0:
        raise SystemExit("Could not locate the directory root closing element for the schedule dialog.")
    directory = directory[:root_close] + "\n" + modal + directory[root_close:]

s = s[:dir_start] + directory + s[dir_end:]

# Pass the existing local bookmark/calendar actions to the shared public directory.
component_pattern = re.compile(r"<PublicContestDirectory\b[\s\S]*?/>")
matches = list(component_pattern.finditer(s))
updated_calls = 0
chunks = []
cursor = 0
for match in matches:
    block = match.group(0)
    chunks.append(s[cursor:match.start()])
    if "onOpen={openExam}" in block:
        block = block.replace(
            "onOpen={openExam}",
            "onOpen={(exam) => { if (exam.is_virtual) setMyRegistrations((current) => current.includes(exam.id) ? current : [...current, exam.id]); openExam(exam) }}",
            1,
        )
    if "savedContestIds=" not in block:
        block = block[:-2] + " savedContestIds={savedContestIds} onToggleSaved={toggleSavedContest} onAddToCalendar={addContestToCalendar} />"
        updated_calls += 1
    else:
        if "onToggleSaved=" not in block:
            block = block[:-2] + " onToggleSaved={toggleSavedContest} />"
        if "onAddToCalendar=" not in block:
            block = block[:-2] + " onAddToCalendar={addContestToCalendar} />"
    chunks.append(block)
    cursor = match.end()
chunks.append(s[cursor:])
s = "".join(chunks)
if "onToggleSaved={toggleSavedContest}" not in s or "onAddToCalendar={addContestToCalendar}" not in s:
    raise SystemExit("Contest directory call sites are missing bookmark/calendar actions.")

# Include the virtual flag in owner-side fetches, but retain compatibility before Migration 020 is run.
# The primary query is upgraded above; older fallback selects intentionally omit the new column.
if "const rows = (examResponse.data as Exam[]).filter((row) => row.is_virtual !== true)" not in s:
    raise SystemExit("Virtual contest filtering did not reach the application data loader.")

# Dashboard statistics should not count virtual clones as ordinary contest registrations.
s = s.replace(
    "const registered = new Set([...myRegistrations, ...myTeamRegistrations])",
    "const registered = new Set([...myRegistrations, ...myTeamRegistrations].filter((id) => exams.some((exam) => exam.id === id)))",
)

# 4) A compact, responsive contest action system and virtual-session dialog.
css += r"""

/* Contest directory: all row actions are visible and use the same visual language. */
.oj-public-home .oj-public-contest-row {
  grid-template-columns:auto minmax(0,1fr) minmax(245px,auto);
  align-items:center;
  gap:15px;
}
.oj-public-home .oj-public-contest-copy { min-width:0; }
.oj-public-home .oj-public-contest-actions {
  display:flex !important;
  align-items:center !important;
  justify-content:flex-end !important;
  flex-wrap:wrap !important;
  gap:7px !important;
}
.oj-public-home .oj-contest-utility-actions {
  display:flex;
  align-items:center;
  justify-content:flex-end;
  flex-wrap:wrap;
  gap:6px;
  padding-inline-end:7px;
  border-inline-end:1px solid var(--line);
}
.oj-public-home .oj-public-contest-actions button,
.oj-public-home .oj-contest-utility-actions button {
  min-height:36px;
  display:inline-flex;
  align-items:center;
  justify-content:center;
  gap:6px;
  padding:7px 10px;
  border:1px solid var(--line);
  border-radius:10px;
  background:var(--panel-2);
  color:var(--text);
  font:inherit;
  font-size:10px;
  font-weight:850;
  line-height:1.35;
  white-space:nowrap;
  cursor:pointer;
  transition:transform .15s ease,border-color .15s ease,background .15s ease;
}
.oj-public-home .oj-public-contest-actions button:hover,
.oj-public-home .oj-contest-utility-actions button:hover { transform:translateY(-1px); border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 40%,var(--line)); }
.oj-public-home .oj-contest-utility-actions .oj-save-action.is-saved {
  color:var(--oj-accent,#9273ee);
  border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 40%,var(--line));
  background:color-mix(in srgb,var(--oj-accent,#9273ee) 12%,var(--panel));
}
.oj-public-home .fj-contest-participant-count { min-width:50px; direction:ltr; gap:5px !important; }
.oj-public-home .fj-contest-participant-count span { color:var(--muted); font-weight:950; }
.oj-public-home .fj-contest-participant-count b { font-size:11px; font-variant-numeric:tabular-nums; }
.oj-public-home .fj-contest-arrow-action { width:37px; min-width:37px; padding:0 !important; }
.oj-public-home .fj-contest-arrow-action svg { transform:rotate(0deg); }
.oj-public-home .fj-virtual-action { color:var(--oj-accent,#9273ee) !important; border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 35%,var(--line)) !important; }
.oj-public-home .fj-contest-saved-row {
  border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 48%,var(--line)) !important;
  background:color-mix(in srgb,var(--oj-accent,#9273ee) 6%,var(--panel)) !important;
  box-shadow:inset 3px 0 color-mix(in srgb,var(--oj-accent,#9273ee) 75%,transparent);
}
.oj-public-home .fj-virtual-sessions {
  margin-top:26px;
  padding:22px;
  border:1px solid color-mix(in srgb,var(--oj-accent,#9273ee) 25%,var(--line));
  border-radius:17px;
  background:color-mix(in srgb,var(--oj-accent,#9273ee) 4%,var(--panel));
}
.fj-virtual-sessions>header { display:flex; align-items:flex-start; justify-content:space-between; gap:15px; margin-bottom:15px; }
.fj-virtual-sessions>header span,.fj-virtual-modal-kicker { color:var(--oj-accent,#9273ee); font-size:9px; font-weight:950; letter-spacing:1.2px; }
.fj-virtual-sessions>header h2 { margin:5px 0; font-size:19px; font-weight:950; }
.fj-virtual-sessions>header p { margin:0; color:var(--muted); font-size:11px; line-height:1.8; }
.fj-virtual-sessions>header>b { color:var(--muted); font-size:10px; white-space:nowrap; }
.fj-virtual-session-list { display:grid; gap:8px; }
.fj-virtual-session-row { display:flex; align-items:center; justify-content:space-between; gap:14px; padding:13px 15px; border:1px solid var(--line); border-radius:12px; background:var(--panel); }
.fj-virtual-session-row>div { display:flex; flex-wrap:wrap; align-items:center; gap:8px 12px; min-width:0; }
.fj-virtual-session-row>div>b { font-size:12px; font-weight:900; }
.fj-virtual-session-row small { width:100%; color:var(--muted); font-size:10px; }
.fj-virtual-session-row .status-badge { font-size:9px; }
.fj-virtual-session-row>button { flex:0 0 auto; display:inline-flex; align-items:center; gap:6px; min-height:36px; padding:7px 11px; border:1px solid var(--line); border-radius:10px; background:var(--panel-2); color:var(--text); font:inherit; font-size:10px; font-weight:850; cursor:pointer; }
.fj-virtual-modal-backdrop { position:fixed; z-index:9999; inset:0; display:grid; place-items:center; padding:18px; background:rgba(7,10,20,.62); backdrop-filter:blur(7px); }
.fj-virtual-modal { position:relative; width:min(520px,100%); padding:28px; border:1px solid var(--line); border-radius:20px; background:var(--panel); color:var(--text); box-shadow:0 24px 80px rgba(0,0,0,.32); }
.fj-virtual-modal-close { position:absolute; inset-inline-end:15px; top:15px; width:36px; height:36px; display:grid; place-items:center; border:1px solid var(--line); border-radius:10px; background:var(--panel-2); color:var(--muted); cursor:pointer; }
.fj-virtual-modal h2 { margin:8px 0 9px; font-size:22px; font-weight:950; }
.fj-virtual-modal>p { margin:0 0 20px; color:var(--muted); font-size:12px; line-height:2; }
.fj-virtual-time-label { display:grid; gap:8px; font-size:11px; font-weight:850; }
.fj-virtual-time-label input { width:100%; min-height:48px; padding:10px 12px; border:1px solid var(--line); border-radius:11px; background:var(--panel-2); color:var(--text); color-scheme:light dark; font:inherit; font-size:12px; }
.fj-virtual-error { margin:12px 0 0 !important; padding:10px 12px; border:1px solid rgba(220,104,115,.3); border-radius:10px; background:rgba(220,104,115,.08); color:#d86c75 !important; font-size:10px !important; }
.fj-virtual-modal-actions { display:flex; justify-content:flex-end; gap:8px; margin-top:20px; }
@media(max-width:980px) {
  .oj-public-home .oj-public-contest-row { grid-template-columns:auto minmax(0,1fr); }
  .oj-public-home .oj-public-contest-actions { grid-column:1 / -1; justify-content:flex-start !important; }
}
@media(max-width:620px) {
  .oj-public-home .oj-public-contest-row { grid-template-columns:minmax(0,1fr); gap:10px; }
  .oj-public-home .oj-public-contest-indicator { justify-self:start; }
  .oj-public-home .oj-public-contest-actions { justify-content:flex-start !important; gap:6px !important; }
  .oj-public-home .oj-contest-utility-actions { border-inline-end:0; padding-inline-end:0; }
  .oj-public-home .oj-public-contest-actions button,.oj-public-home .oj-contest-utility-actions button { min-height:35px; padding:6px 9px; }
  .fj-virtual-sessions { padding:15px !important; }
  .fj-virtual-session-row { align-items:flex-start; flex-direction:column; }
  .fj-virtual-modal { padding:24px 18px 18px; }
}
"""

app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Removed Google OAuth, restored the independent Dashboard, upgraded contest actions, and added private virtual contest scheduling.")
