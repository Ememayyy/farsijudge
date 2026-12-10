#!/usr/bin/env python3
"""Contest operations workspace, participant clarifications, live scoreboard and mobile polish."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
app_path = root / "src" / "App.tsx"
css_path = root / "src" / "style.css"
app = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

marker = "/* CODE AXE CONTEST OPERATIONS WORKSPACE V1 */"
components = r'''
type ContestClarificationRow = {
  id: string
  username?: string
  display_name?: string
  question_number: number | null
  message: string
  answer: string | null
  answered_at: string | null
  created_at: string
}

type ContestStandingRow = {
  rank: number
  display_name: string
  team_name: string | null
  score: number
  max_score: number
  correct_count: number
  wrong_count: number
  question_count: number
  is_team: boolean
}

function ContestClarificationManager({ examId }: { examId: string }) {
  const [rows, setRows] = useState<ContestClarificationRow[]>([])
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const [busyId, setBusyId] = useState('')
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const load = async () => {
    if (!supabase) { setBusy(false); setError('اتصال پایگاه داده در دسترس نیست.'); return }
    const { data, error: loadError } = await supabase.rpc('get_exam_clarifications_for_manager', { p_exam_id: examId })
    if (loadError) setError(loadError.message)
    else { setRows((data || []) as ContestClarificationRow[]); setError('') }
    setBusy(false)
  }
  useEffect(() => {
    let alive = true
    const refresh = async () => {
      if (!supabase) { if (alive) { setBusy(false); setError('اتصال پایگاه داده در دسترس نیست.') }; return }
      const { data, error: loadError } = await supabase.rpc('get_exam_clarifications_for_manager', { p_exam_id: examId })
      if (!alive) return
      if (loadError) setError(loadError.message)
      else { setRows((data || []) as ContestClarificationRow[]); setError('') }
      setBusy(false)
    }
    void refresh()
    const timer = window.setInterval(() => { void refresh() }, 12000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [examId])
  const answer = async (id: string) => {
    const value = (drafts[id] || '').trim()
    if (!value) { setNotice('پاسخ را بنویسید.'); return }
    if (!supabase) return
    setBusyId(id); setNotice('')
    const { error: saveError } = await supabase.rpc('answer_exam_clarification', { p_clarification_id: id, p_answer: value })
    setBusyId('')
    if (saveError) { setNotice(saveError.message); return }
    setDrafts(current => ({ ...current, [id]: '' }))
    setNotice('پاسخ ثبت شد و برای شرکت‌کننده اعلان فرستاده شد.')
    await load()
  }
  const unanswered = rows.filter(row => !row.answer).length
  return <section className="fj-ops-panel fj-ops-clarifications" aria-label="پرسش‌های شرکت‌کنندگان">
    <header className="fj-ops-section-head">
      <div><span className="eyebrow">PARTICIPANT QUESTIONS</span><h2>پرسش‌های شرکت‌کنندگان</h2><p>پیام‌ها فقط برای طراحان و مدیران مجاز این مسابقه نمایش داده می‌شوند.</p></div>
      <span className="private-chip">{fa(unanswered)} پاسخ‌داده‌نشده</span>
    </header>
    {notice && <div className="notice info">{notice}</div>}
    {busy ? <div className="mini-empty">در حال دریافت پرسش‌ها...</div> : error ? <div className="notice error">{error}</div> : rows.length === 0 ? <div className="mini-empty">هنوز پرسشی ثبت نشده است.</div> :
      <div className="fj-ops-clarification-list">
        {rows.map(row => <article className="fj-ops-clarification-card" key={row.id}>
          <div className="fj-ops-clarification-meta">
            <b>{row.display_name || row.username || 'شرکت‌کننده'}</b>
            {row.username && <small dir="ltr">@{row.username}</small>}
            <span>{row.question_number === null ? 'سؤال کلی مسابقه' : 'سؤال ' + fa(row.question_number)}</span>
            <time dir="ltr">{new Date(row.created_at).toLocaleString('fa-IR')}</time>
          </div>
          <p className="fj-ops-clarification-message">{row.message}</p>
          {row.answer ? <div className="fj-ops-clarification-answer"><b>پاسخ شما</b><p>{row.answer}</p><time>{row.answered_at ? new Date(row.answered_at).toLocaleString('fa-IR') : ''}</time></div> :
            <div className="fj-ops-reply">
              <textarea rows={2} value={drafts[row.id] || ''} onChange={event => setDrafts(current => ({ ...current, [row.id]: event.target.value }))} placeholder="پاسخ خود را بنویسید..." maxLength={2000}/>
              <button className="button primary small" type="button" disabled={busyId === row.id || !(drafts[row.id] || '').trim()} onClick={() => void answer(row.id)}>{busyId === row.id ? 'در حال ثبت...' : 'ارسال پاسخ'}</button>
            </div>}
        </article>)}
      </div>}
  </section>
}

function ContestClarificationParticipant({ examId, questions }: { examId: string; questions: { question_number: number }[] }) {
  const [rows, setRows] = useState<ContestClarificationRow[]>([])
  const [question, setQuestion] = useState('general')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    let alive = true
    const load = async () => {
      if (!supabase) return
      const { data, error: loadError } = await supabase.rpc('get_my_exam_clarifications', { p_exam_id: examId })
      if (!alive) return
      if (loadError) setError(loadError.message)
      else { setRows((data || []) as ContestClarificationRow[]); setError('') }
    }
    void load()
    const timer = window.setInterval(() => { void load() }, 15000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [examId])
  const submit = async () => {
    const text = message.trim()
    if (text.length < 3) { setNotice('متن پرسش باید حداقل ۳ نویسه باشد.'); return }
    if (!supabase) return
    setBusy(true); setNotice(''); setError('')
    const { error: sendError } = await supabase.rpc('ask_exam_clarification', {
      p_exam_id: examId,
      p_question_number: question === 'general' ? null : Number(question),
      p_message: text
    })
    setBusy(false)
    if (sendError) { setError(sendError.message); return }
    setMessage('')
    setNotice('پرسش شما برای طراح و مدیر مسابقه فرستاده شد.')
    const { data } = await supabase.rpc('get_my_exam_clarifications', { p_exam_id: examId })
    setRows((data || []) as ContestClarificationRow[])
  }
  return <section className="fj-ops-panel fj-ops-ask" aria-label="پرسیدن سؤال از طراح">
    <header className="fj-ops-section-head"><div><span className="eyebrow">ASK THE ORGANIZERS</span><h2>پرسیدن سؤال از طراح</h2><p>می‌توانید دربارهٔ یک سؤال مشخص یا دربارهٔ کل مسابقه سؤال بپرسید.</p></div></header>
    <div className="fj-ops-ask-form">
      <label className="field-label">موضوع پرسش
        <select value={question} onChange={event => setQuestion(event.target.value)}>
          <option value="general">سؤال کلی دربارهٔ مسابقه</option>
          {questions.map(item => <option value={String(item.question_number)} key={item.question_number}>سؤال {fa(item.question_number)}</option>)}
        </select>
      </label>
      <label className="field-label">متن پرسش
        <textarea rows={3} maxLength={2000} value={message} onChange={event => setMessage(event.target.value)} placeholder="پرسش خود را واضح و کوتاه بنویسید..."/>
      </label>
      <div className="fj-ops-ask-actions"><small>{fa(message.length)} / ۲۰۰۰</small><button type="button" className="button primary" onClick={() => void submit()} disabled={busy || message.trim().length < 3}>{busy ? 'در حال ارسال...' : 'ارسال پرسش'}</button></div>
    </div>
    {notice && <div className="notice success">{notice}</div>}
    {error && <div className="notice error">{error}</div>}
    <div className="fj-ops-my-questions">
      <div className="fj-ops-my-questions-title"><b>پرسش‌های من</b><span>{fa(rows.length)} مورد</span></div>
      {rows.length === 0 ? <p className="mini-empty">هنوز پرسشی ارسال نکرده‌اید.</p> : rows.map(row => <article className="fj-ops-my-question" key={row.id}>
        <div className="fj-ops-clarification-meta"><b>{row.question_number === null ? 'سؤال کلی مسابقه' : 'سؤال ' + fa(row.question_number)}</b><time>{new Date(row.created_at).toLocaleString('fa-IR')}</time></div>
        <p>{row.message}</p>
        {row.answer ? <div className="fj-ops-clarification-answer"><b>پاسخ طراح</b><p>{row.answer}</p></div> : <span className="fj-ops-pending">در انتظار پاسخ طراح</span>}
      </article>)}
    </div>
  </section>
}

function LiveExamLeaderboard({ examId, compact = false }: { examId: string; compact?: boolean }) {
  const [rows, setRows] = useState<ContestStandingRow[]>([])
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let alive = true
    const load = async () => {
      if (!supabase) { if (alive) { setBusy(false); setError('اتصال پایگاه داده در دسترس نیست.') }; return }
      const { data, error: loadError } = await supabase.rpc('get_live_exam_leaderboard', { p_exam_id: examId })
      if (!alive) return
      if (loadError) setError(loadError.message)
      else { setRows((data || []) as ContestStandingRow[]); setError('') }
      setBusy(false)
    }
    void load()
    const timer = window.setInterval(() => { void load() }, 12000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [examId])
  return <section className={'fj-ops-panel fj-ops-standings' + (compact ? ' compact' : '')}>
    <header className="fj-ops-section-head"><div><span className="eyebrow">LIVE STANDINGS</span><h2>جدول امتیازات زنده</h2><p>جدول هر ۱۲ ثانیه به‌روزرسانی می‌شود.</p></div><span className="fj-ops-live-indicator"><i/>زنده</span></header>
    {busy ? <div className="mini-empty">در حال دریافت جدول...</div> : error ? <div className="notice error">{error}</div> : rows.length === 0 ? <div className="mini-empty">هنوز شرکت‌کننده‌ای در جدول نیست.</div> :
      <div className="fj-ops-table-wrap"><table className="fj-ops-table fj-ops-standings-table"><thead><tr><th>رتبه</th><th>شرکت‌کننده</th><th>امتیاز</th><th>Accepted</th><th>Wrong Answer</th><th>نوع</th></tr></thead><tbody>
        {rows.map(row => <tr key={String(row.rank) + ':' + row.display_name}><td><b className="fj-ops-rank">{fa(row.rank)}</b></td><td><b>{row.display_name}</b>{row.team_name && <small>{row.team_name}</small>}</td><td dir="ltr"><b>{fa(row.score)}</b><small> / {fa(row.max_score)}</small></td><td><span className="fj-ops-accepted-count">{fa(row.correct_count)}</span></td><td>{fa(row.wrong_count)}</td><td>{row.is_team ? 'تیمی' : 'انفرادی'}</td></tr>)}
      </tbody></table></div>}
  </section>
}

function ContestProblemSubmissionsTable({ examId }: { examId: string }) {
  const [rows, setRows] = useState<any[]>([])
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let alive = true
    const load = async () => {
      if (!supabase) { if (alive) { setError('اتصال پایگاه داده در دسترس نیست.'); setBusy(false) }; return }
      const { data, error: queryError } = await supabase.from('problem_submissions')
        .select('id,problem_id,user_id,answer_type,answer_text,answer_data,storage_file_name,status,verdict,score,max_score,submitted_at')
        .eq('exam_id', examId).order('submitted_at', { ascending: false }).limit(100)
      if (!alive) return
      if (queryError) { setError(queryError.message); setBusy(false); return }
      const items = data || []
      const userIds = [...new Set(items.map((row: any) => row.user_id).filter(Boolean))]
      const problemIds = [...new Set(items.map((row: any) => row.problem_id).filter(Boolean))]
      const [profileResponse, problemResponse] = await Promise.all([
        userIds.length ? supabase.from('profiles').select('id,username,full_name').in('id', userIds) : Promise.resolve({ data: [], error: null } as any),
        problemIds.length ? supabase.from('problems').select('id,title').in('id', problemIds) : Promise.resolve({ data: [], error: null } as any)
      ])
      if (!alive) return
      const profileMap = new Map<string, any>()
      for (const profile of profileResponse.data || []) profileMap.set(profile.id, profile)
      const problemMap = new Map<string, any>()
      for (const problem of problemResponse.data || []) problemMap.set(problem.id, problem)
      setRows(items.map((row: any) => ({
        ...row,
        username: profileMap.get(row.user_id)?.username || '',
        display_name: profileMap.get(row.user_id)?.full_name || profileMap.get(row.user_id)?.username || 'شرکت‌کننده',
        problem_title: problemMap.get(row.problem_id)?.title || 'مسئلهٔ مسابقه'
      })))
      setError('')
      setBusy(false)
    }
    void load()
    const timer = window.setInterval(() => { void load() }, 15000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [examId])
  const answerLabel = (row: any) => {
    if (row.storage_file_name) return 'فایل: ' + row.storage_file_name
    if (row.answer_text) return row.answer_text.slice(0, 140)
    if (row.answer_data !== null && row.answer_data !== undefined) return JSON.stringify(row.answer_data).slice(0, 140)
    return '—'
  }
  const statusLabel = (row: any) => row.status === 'needs_review' ? 'در انتظار بررسی' : row.status === 'finished' ? (row.verdict === 'accepted' ? 'Accepted' : row.verdict === 'partial' ? 'Partial' : 'بررسی‌شده') : row.status === 'queued' ? 'در صف' : row.status
  return <section className="fj-ops-panel fj-ops-contest-problem-submissions">
    <header className="fj-ops-section-head"><div><span className="eyebrow">CODE & FILE SUBMISSIONS</span><h2>ارسال‌های کد و فایل</h2><p>ارسال‌های دستی و فایل‌محور مسابقه؛ فایل اصلی در صف بررسی خصوصی باقی می‌ماند.</p></div><span className="private-chip">{fa(rows.length)} ارسال</span></header>
    {busy ? <div className="mini-empty">در حال دریافت ارسال‌ها...</div> : error ? <div className="notice error">{error}</div> : rows.length === 0 ? <div className="mini-empty">برای این مسابقه ارسال کد یا فایلی ثبت نشده است.</div> :
      <div className="fj-ops-table-wrap"><table className="fj-ops-table fj-ops-manual-table"><thead><tr><th>زمان</th><th>کاربر</th><th>سؤال</th><th>پاسخ / فایل</th><th>نتیجه</th><th>امتیاز</th></tr></thead><tbody>
        {rows.map((row: any) => <tr key={row.id}>
          <td dir="ltr">{new Date(row.submitted_at).toLocaleString('fa-IR')}</td>
          <td><b>{row.display_name}</b>{row.username && <small dir="ltr">@{row.username}</small>}</td>
          <td>{row.problem_title}</td>
          <td><span className="fj-ops-answer-preview">{answerLabel(row)}</span></td>
          <td><span className={'fj-ops-submission-state ' + (row.status === 'needs_review' ? 'pending' : row.verdict === 'accepted' ? 'accepted' : 'graded')}>{statusLabel(row)}</span></td>
          <td dir="ltr">{fa(row.score)} / {fa(row.max_score)}</td>
        </tr>)}
      </tbody></table></div>}
  </section>
}

function ContestOperationsWorkspace({ exam, onSave }: { exam: Exam; onSave: (values: AdminControlValues) => Promise<void> }) {
  const [tab, setTab] = useState<'submissions' | 'clarifications' | 'standings' | 'controls'>('submissions')
  const tabs: { id: typeof tab; label: string }[] = [
    { id: 'submissions', label: 'آخرین ارسال‌ها' },
    { id: 'clarifications', label: 'پرسش‌ها' },
    ...(exam.answer_mode === 'submission' ? [{ id: 'standings' as const, label: 'جدول زنده' }] : []),
    { id: 'controls', label: 'کنترل مسابقه' }
  ]
  return <div className="fj-ops-workspace">
    <header className="fj-ops-workspace-header"><div><span className="eyebrow">CONTEST CONTROL ROOM</span><h2>{exam.title}</h2><p>پنل خصوصی طراح و مدیر برای پیگیری مسابقه و پاسخ‌گویی به شرکت‌کنندگان.</p></div><span className="fj-ops-secure"><ShieldCheck size={15}/>پنل خصوصی</span></header>
    <nav className="fj-ops-tabs" aria-label="بخش‌های مدیریت مسابقه">
      {tabs.map(item => <button type="button" key={item.id} className={tab === item.id ? 'active' : ''} onClick={() => setTab(item.id)}><span>{item.label}</span></button>)}
    </nav>
    {tab === 'submissions' && <><ManagerSubmissionTable examId={exam.id}/><ContestProblemSubmissionsTable examId={exam.id}/></>}
    {tab === 'clarifications' && <ContestClarificationManager examId={exam.id}/>}
    {tab === 'standings' && (exam.answer_mode === 'submission' ? <LiveExamLeaderboard examId={exam.id}/> : <div className="mini-empty">جدول زنده فقط برای مسابقه‌های با قالب «ارسالی» فعال است.</div>)}
    {tab === 'controls' && <LiveControlPanel exams={[exam]} onSave={onSave}/>}
  </div>
}

'''
if marker not in css:
    anchor = "function ProfilePage("
    if anchor not in app:
        raise SystemExit("ProfilePage insertion anchor not found.")
    app = app.replace(anchor, components + "\n" + anchor, 1)

# Replace the existing two-widget live view with a focused contest control room.
old_live = "{liveExam ? <><LiveControlPanel exams={[liveExam]} onSave={onSaveControls}/><ManagerSubmissionTable examId={liveExam.id}/></> : <div className=\"mini-empty\">آزمون انتخاب‌شده پیدا نشد.</div>}"
new_live = "{liveExam ? <ContestOperationsWorkspace exam={liveExam} onSave={onSaveControls}/> : <div className=\"mini-empty\">آزمون انتخاب‌شده پیدا نشد.</div>}"
if old_live in app:
    app = app.replace(old_live, new_live, 1)
elif "ContestOperationsWorkspace exam={liveExam}" not in app:
    raise SystemExit("Existing manager live-workspace render anchor not found.")

# Update the entry action's copy without removing the original capability.
app = app.replace("}}>مدیریت زنده</button>", "}}>ورود به پنل مسابقه</button>", 1)

# Participant Q&A and a live standings view are available while the contest is active.
workspace_call = "<ExamQuestionWorkspace questions={questions} answers={answers} saving={saving} onAnswer={onAnswer} answerMode={exam.answer_mode || 'short_answer'} />"
participant_tools = """<ExamQuestionWorkspace questions={questions} answers={answers} saving={saving} onAnswer={onAnswer} answerMode={exam.answer_mode || 'short_answer'} />
    {status === 'active' && <section className="fj-exam-ops-tools">
      <ContestClarificationParticipant examId={exam.id} questions={questions}/>
      {exam.answer_mode === 'submission' && <LiveExamLeaderboard examId={exam.id} compact />}
    </section>}"""
if workspace_call in app and "ContestClarificationParticipant examId={exam.id}" not in app:
    app = app.replace(workspace_call, participant_tools, 1)
elif "ContestClarificationParticipant examId={exam.id}" not in app:
    raise SystemExit("Participant workspace insertion anchor not found.")

# Contest-origin status rows do not have a problem-bank slug; keep their title visible
# without sending users to an empty problem-detail route.
status_type_old = "type PublicStatusRow={submission_id:string;username:string;display_name:string;problem_title:string;problem_slug:string;submitted_at:string;answer_type:string;status:string;verdict:string|null;score:number;max_score:number}"
status_type_new = status_type_old.replace("problem_slug:string", "problem_slug:string|null")
if status_type_old in app:
    app = app.replace(status_type_old, status_type_new, 1)
status_link_old = '<td><button className="fj-table-link" onClick={()=>onOpenProblem(row.problem_slug)}>{row.problem_title}</button></td>'
status_link_new = '<td>{row.problem_slug ? <button className="fj-table-link" onClick={()=>onOpenProblem(row.problem_slug!)}>{row.problem_title}</button> : <span className="fj-table-link">{row.problem_title}</span>}</td>'
if status_link_old in app:
    app = app.replace(status_link_old, status_link_new, 1)


# Group the admin/designer destinations behind one compact menu. Keep every route available.
nav_start = app.find("function BlogNavigation(")
nav_end = app.find("\\nfunction BlogVoteControls(", nav_start)
if nav_start >= 0 and nav_end > nav_start:
    nav = app[nav_start:nav_end]
    old_admin_items = """    ...(canManageContests ? [{ page: 'admin' as Page, label: isAdmin ? 'مدیریت مسابقه‌ها' : 'طراحی مسابقه', icon: <ShieldCheck size={18} />, protected: true }] : []),
    ...(isAdmin ? [{ page: 'users' as Page, label: 'مدیریت کاربران', icon: <Users size={18} />, protected: true }] : []),"""
    if old_admin_items in nav:
        nav = nav.replace(old_admin_items, "", 1)
        management_block = """  const managementItems: Array<{ page: Page; label: string; icon: React.ReactNode; protected?: boolean }> = [
    ...(canManageContests ? [
      { page: 'admin' as Page, label: isAdmin ? 'مدیریت مسابقه‌ها' : 'طراحی مسابقه', icon: <ShieldCheck size={18} />, protected: true },
      { page: 'problem-reviews' as Page, label: 'بررسی پاسخ‌ها', icon: <ListChecks size={18} />, protected: true },
    ] : []),
    ...(isAdmin ? [
      { page: 'users' as Page, label: 'مدیریت کاربران', icon: <Users size={18} />, protected: true },
      { page: 'moderation' as Page, label: 'گزارش‌ها و نظارت', icon: <ShieldCheck size={18} />, protected: true },
    ] : []),
  ]
  const renderManagement = (mobile = false) => managementItems.length ? <details className={'fj-global-management' + (mobile ? ' mobile' : '')}>
    <summary><ShieldCheck size={18}/><span>مدیریت</span><ChevronDown size={14}/></summary>
    <div className="fj-global-management-items">{managementItems.map(item => <button key={item.page} type="button" className={(page === item.page ? 'active ' : '') + (mobile ? 'fj-global-mobile-link' : 'fj-global-link')} onClick={() => navigate(item.page)}>{item.icon}<span>{item.label}</span></button>)}</div>
  </details>
  : null
"""
        nav_anchor = "  const navigate = (target: Page) => {"
        if nav_anchor in nav:
            nav = nav.replace(nav_anchor, management_block + nav_anchor, 1)
        nav = nav.replace(
            '<nav className="fj-global-links" aria-label="بخش‌های سامانه">{renderItems()}</nav>',
            '<nav className="fj-global-links" aria-label="بخش‌های سامانه">{renderItems()}{renderManagement()}</nav>',
            1
        )
        nav = nav.replace(
            '<nav>{renderItems(true)}</nav>',
            '<nav>{renderItems(true)}{renderManagement(true)}</nav>',
            1
        )
        app = app[:nav_start] + nav + app[nav_end:]
    else:
        # A previous run may already have applied the grouping.
        if "renderManagement" not in nav:
            raise SystemExit("Admin navigation item group could not be located.")
else:
    raise SystemExit("BlogNavigation component not found for admin grouping.")

# Group the app-shell sidebar as well; all existing destinations remain reachable.
side_start = app.find('<nav className="side-nav" aria-label="بخش‌های سامانه" onClick={() => setSidebarOpen(false)}>')
side_end = app.find('</nav>', side_start) + len('</nav>') if side_start >= 0 else -1
if side_start >= 0 and side_end > side_start:
    existing_side = app[side_start:side_end]
    if "nav-group-management" not in existing_side:
        compact_side = r'''<nav className="side-nav" aria-label="بخش‌های سامانه" onClick={() => setSidebarOpen(false)}>
        <button className={page === 'home' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('home')}><BookOpen size={18} />خانه</button>
        <button className={page === 'dashboard' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('dashboard')}><LayoutDashboard size={18} />داشبورد</button>
        <button className={page === 'contests' || page === 'exam' || page === 'registration' || page === 'participants' || page === 'leaderboard' || page === 'public-questions' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('contests')}><Trophy size={18} />مسابقات</button>
        <button className={page === 'problems' || page === 'problem-detail' || page === 'problem-editor' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('problems')}><BookOpen size={18} />بانک مسائل</button>
        <button className={page === 'posts' || page === 'blog-post' || page === 'blog-admin' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('posts')}><FileText size={18} />مطالب</button>
        <details className="nav-group nav-group-account" open={['team','notifications','profile','profile-edit','submissions','submission-detail'].includes(page)}>
          <summary className="nav-item" onClick={event => event.stopPropagation()}><UserRound size={18}/>حساب کاربری<span className="nav-caret">⌄</span></summary>
          <div className="nav-submenu">
            <button className={page === 'team' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('team')}><Users size={17}/>تیم و دعوت‌ها{teamInvitations.length > 0 && <span className='team-notification-badge'>{fa(teamInvitations.length)}</span>}</button>
            {isLoggedIn && <button className={page === 'notifications' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('notifications')}><Bell size={17}/>اعلان‌ها{unreadNotificationCount > 0 && <span className='team-notification-badge'>{fa(unreadNotificationCount)}</span>}</button>}
            <button className={page === 'profile' || page === 'profile-edit' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('profile')}><UserRound size={17}/>پروفایل</button>
            <button className={page === 'submissions' || page === 'submission-detail' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('submissions')}><FileText size={17}/>ارسال‌های من</button>
          </div>
        </details>
        {(canManageContests || isAdmin) && <details className="nav-group nav-group-management" open={['admin','problem-reviews','users','moderation'].includes(page)}>
          <summary className="nav-item" onClick={event => event.stopPropagation()}><ShieldCheck size={18}/>مدیریت<span className="nav-caret">⌄</span></summary>
          <div className="nav-submenu">
            {canManageContests && <button className={page === 'problem-reviews' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('problem-reviews')}><CheckCircle2 size={17}/>بررسی پاسخ‌ها</button>}
            {canManageContests && <button className={page === 'admin' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('admin')}><ShieldCheck size={17}/>{isAdmin ? 'مدیریت مسابقه‌ها' : 'طراحی مسابقه'}</button>}
            {isAdmin && <button className={page === 'users' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('users')}><Users size={17}/>مدیریت کاربران</button>}
            {isAdmin && <button className={page === 'moderation' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('moderation')}><ShieldAlert size={17}/>گزارش‌ها و نظارت</button>}
          </div>
        </details>}
      </nav>'''
        app = app[:side_start] + compact_side + app[side_end:]

# Remove the always-visible user/content search box from the app header; search pages/RPCs remain intact.
search_start = app.find('<GlobalSearchBox onOpen={async (item) => {')
if search_start >= 0:
    search_end = app.find('        }} />', search_start)
    if search_end < 0:
        raise SystemExit("GlobalSearchBox closing anchor not found.")
    app = app[:search_start] + app[search_end + len('        }} />'):]
elif "GlobalSearchBox onOpen" in app:
    raise SystemExit("Global search header was found but its safe removal boundary changed.")

# Clarification notifications should return to the contest directory, not the blog.
report_route_anchor = "else if(item.notification_type==='report_update') onNavigate('notifications')"
if report_route_anchor in app and "item.notification_type==='exam_clarification'" not in app:
    app = app.replace(
        report_route_anchor,
        report_route_anchor + "\\n    else if(item.notification_type==='exam_clarification' || item.notification_type==='exam_clarification_answer') onNavigate('contests')",
        1
    )
app = app.replace(
    "item.notification_type==='submission_graded'?<CheckCircle2 size={18}/>:<Flag size={18}/>",
    "item.notification_type==='submission_graded'?<CheckCircle2 size={18}/>:item.notification_type==='exam_clarification'||item.notification_type==='exam_clarification_answer'?<MessageCircle size={18}/>:<Flag size={18}/>",
    1
)
app = app.replace(
    "دعوت تیم، دنبال‌کننده‌ها، پاسخ‌های در انتظار تصحیح و نتیجهٔ ارسال‌ها.",
    "دعوت تیم، دنبال‌کننده‌ها، پرسش‌های مسابقه، پاسخ‌های در انتظار تصحیح و نتیجهٔ ارسال‌ها.",
    1
)

# Keep the global search function and RPC intact for future use, but remove its always-visible header.
css_add = r"""
/* CODE AXE CONTEST OPERATIONS WORKSPACE V1 */
/* The always-visible people/content search is intentionally removed from the global header. */
.fj-global-search{display:none!important}
/* Compact account/admin navigation groups */
.fj-global-management{position:relative;display:inline-flex;align-items:center}
.fj-global-management>summary{display:inline-flex;align-items:center;gap:7px;list-style:none;cursor:pointer;white-space:nowrap}
.fj-global-management>summary::-webkit-details-marker{display:none}
.fj-global-management-items{position:absolute;z-index:180;top:calc(100% + 10px);inset-inline-end:0;min-width:190px;padding:7px;border:1px solid var(--fj-soft-line);border-radius:13px;background:var(--panel);box-shadow:0 16px 40px rgba(0,0,0,.15);display:grid;gap:4px}
.fj-global-management-items .fj-global-link{width:100%;justify-content:flex-start}
.fj-global-management.mobile{display:block}
.fj-global-management.mobile>summary{width:100%;min-height:46px;padding:8px 12px;border-radius:10px}
.fj-global-management.mobile .fj-global-management-items{position:static;min-width:0;margin:4px 9px 7px;padding:5px;border:0;border-inline-start:2px solid var(--line);border-radius:0;background:transparent;box-shadow:none}
.fj-global-management.mobile .fj-global-mobile-link{width:100%;justify-content:flex-start;padding-inline:13px}
.oj-app-shell .sidebar .side-nav .nav-group{position:relative;display:inline-flex;align-items:center}
.oj-app-shell .sidebar .side-nav .nav-group>summary{min-height:43px;padding:0 13px;border:1px solid transparent;border-radius:11px;font-size:11px;font-weight:850}
.oj-app-shell .sidebar .side-nav .nav-group[open]>summary{color:var(--text);background:color-mix(in srgb,var(--oj-accent,#9273ee) 13%,var(--panel));border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 27%,var(--line))}
.oj-app-shell .sidebar .side-nav .nav-caret{margin-inline-start:4px;opacity:.65}
.oj-app-shell .sidebar .side-nav .nav-group>summary{list-style:none;cursor:pointer;display:inline-flex;align-items:center;gap:7px;white-space:nowrap}
.oj-app-shell .sidebar .side-nav .nav-group>summary::-webkit-details-marker{display:none}
.oj-app-shell .sidebar .side-nav .nav-submenu{position:absolute;z-index:180;top:calc(100% + 8px);inset-inline-end:0;min-width:190px;padding:7px;border:1px solid var(--line);border-radius:12px;background:var(--panel);box-shadow:0 14px 34px rgba(0,0,0,.14);display:grid;gap:4px}
.oj-app-shell .sidebar .side-nav .nav-submenu .nav-item{width:100%;justify-content:flex-start}
@media(max-width:760px){
 .oj-app-shell .sidebar .side-nav .nav-group{display:block;width:100%}
 .oj-app-shell .sidebar .side-nav .nav-group>summary{width:100%;justify-content:flex-start}
 .oj-app-shell .sidebar .side-nav .nav-group>summary{min-height:44px;padding:0 12px}
 .oj-app-shell .sidebar .side-nav .nav-group[open] .nav-submenu{display:grid}
 .oj-app-shell .sidebar .side-nav .nav-submenu{position:static;min-width:0;margin:4px 10px 8px;padding:5px;border:0;border-inline-start:2px solid var(--line);border-radius:0;background:transparent;box-shadow:none}
}
.fj-ops-workspace{display:grid;gap:16px;min-width:0}
.fj-ops-workspace-header{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;padding:18px;border:1px solid var(--line);border-radius:16px;background:var(--panel)}
.fj-ops-workspace-header h2{margin:4px 0;font-size:20px}
.fj-ops-workspace-header p,.fj-ops-section-head p{margin:0;color:var(--muted);font-size:10px;line-height:1.8}
.fj-ops-secure,.fj-ops-live-indicator{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;padding:7px 10px;border-radius:99px;background:color-mix(in srgb,var(--accent) 10%,var(--panel));color:var(--accent);font-size:10px;font-weight:850}
.fj-ops-tabs{display:flex;gap:7px;overflow-x:auto;padding:4px 1px 8px;scrollbar-width:thin}
.fj-ops-tabs button{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:42px;padding:0 13px;border:1px solid var(--line);border-radius:11px;background:var(--panel);color:var(--muted);white-space:nowrap;font-size:11px;font-weight:800;cursor:pointer}
.fj-ops-tabs button.active{border-color:var(--accent);background:color-mix(in srgb,var(--accent) 10%,var(--panel));color:var(--accent)}
.fj-ops-panel{display:grid;gap:14px;min-width:0;padding:16px;border:1px solid var(--line);border-radius:15px;background:var(--panel)}
.fj-ops-section-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.fj-ops-section-head h2{margin:4px 0;font-size:15px}
.fj-ops-live-indicator i{width:7px;height:7px;border-radius:50%;background:#1aa776;box-shadow:0 0 0 4px rgba(26,167,118,.12)}
.fj-ops-table-wrap{width:100%;overflow-x:auto;overscroll-behavior-x:contain}
.fj-ops-manual-table{min-width:850px}
.fj-ops-manual-table th:nth-child(1){width:160px}
.fj-ops-manual-table th:nth-child(2){width:150px}
.fj-ops-manual-table th:nth-child(3){width:190px}
.fj-ops-manual-table th:nth-child(4){width:220px}
.fj-ops-manual-table th:nth-child(5){width:120px}
.fj-ops-manual-table th:nth-child(6){width:100px}
.fj-ops-answer-preview{display:block;max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;direction:auto}
.fj-ops-submission-state{display:inline-flex;align-items:center;border-radius:7px;padding:5px 8px;font-size:10px;font-weight:850;background:var(--panel-2);color:var(--muted)}
.fj-ops-submission-state.pending{background:rgba(214,153,44,.12);color:#ba7b13}
.fj-ops-submission-state.accepted{background:rgba(21,150,108,.12);color:#15966c}
.fj-ops-submission-state.graded{background:color-mix(in srgb,var(--accent) 10%,var(--panel));color:var(--accent)}
.fj-my-submissions-list{display:grid;gap:8px}
.fj-my-submissions-list article{display:grid;grid-template-columns:76px minmax(90px,.8fr) minmax(90px,1.1fr) auto 190px;align-items:center;gap:10px;padding:12px;border:1px solid var(--line);border-radius:11px;background:var(--panel-2)}
.fj-my-submissions-list article>*{min-width:0}
.fj-my-submissions-list article time{grid-column:5;grid-row:2;justify-self:end;font-size:10px;color:var(--muted);white-space:nowrap}
.fj-my-submissions-list article>span{overflow-wrap:anywhere;font-size:11px}
.fj-my-submissions-list article>strong{justify-self:start}

.fj-ops-table{width:100%;min-width:700px;border-collapse:collapse;table-layout:fixed}
.fj-ops-table th,.fj-ops-table td{padding:11px 12px;border-bottom:1px solid var(--line);text-align:right;vertical-align:middle;font-size:11px}
.fj-ops-table th{color:var(--muted);font-size:10px;font-weight:850}
.fj-ops-table td b,.fj-ops-table td small{display:block}
.fj-ops-table td small{margin-top:3px;color:var(--muted);font-size:9px}
.fj-ops-table th:nth-child(1){width:62px}
.fj-ops-table th:nth-child(2){width:34%}
.fj-ops-table th:nth-child(3){width:100px}
.fj-ops-table th:nth-child(4),.fj-ops-table th:nth-child(5){width:110px}
.fj-ops-table th:nth-child(6){width:90px}
.fj-ops-rank{display:inline-grid;place-items:center;min-width:27px;min-height:27px;border-radius:8px;background:var(--panel-2)}
.fj-ops-accepted-count{color:#15966c;font-weight:900}
.fj-ops-clarification-list,.fj-ops-my-questions{display:grid;gap:10px}
.fj-ops-clarification-card,.fj-ops-my-question{display:grid;gap:11px;padding:13px;border:1px solid var(--line);border-radius:12px;background:var(--panel-2)}
.fj-ops-clarification-meta{display:flex;align-items:center;flex-wrap:wrap;gap:7px;font-size:10px}
.fj-ops-clarification-meta small,.fj-ops-clarification-meta time{color:var(--muted);font-size:9px}
.fj-ops-clarification-meta time{margin-inline-start:auto}
.fj-ops-clarification-meta span{padding:4px 7px;border-radius:7px;background:color-mix(in srgb,var(--accent) 10%,var(--panel));color:var(--accent)}
.fj-ops-clarification-message,.fj-ops-clarification-answer p,.fj-ops-my-question>p{margin:0;font-size:12px;line-height:1.9;white-space:pre-wrap}
.fj-ops-reply{display:flex;align-items:flex-end;gap:9px}
.fj-ops-reply textarea{flex:1;min-width:0;resize:vertical}
.fj-ops-clarification-answer{display:grid;gap:5px;padding:10px 12px;border-inline-start:3px solid var(--accent);border-radius:8px;background:color-mix(in srgb,var(--accent) 7%,var(--panel))}
.fj-ops-clarification-answer b,.fj-ops-clarification-answer time{font-size:10px;color:var(--muted)}
.fj-ops-clarification-answer time{justify-self:end}
.fj-ops-ask-form{display:grid;gap:12px;padding:14px;border:1px solid var(--line);border-radius:12px;background:var(--panel-2)}
.fj-ops-ask-form textarea{resize:vertical}
.fj-ops-ask-actions{display:flex;align-items:center;justify-content:space-between;gap:12px}
.fj-ops-ask-actions small,.fj-ops-my-questions-title span,.fj-ops-pending{color:var(--muted);font-size:10px}
.fj-ops-my-questions-title{display:flex;justify-content:space-between;align-items:center}
.fj-ops-pending{width:max-content;padding:5px 8px;border-radius:7px;background:var(--panel)}
.fj-exam-ops-tools{display:grid;gap:14px;margin-top:24px}
.fj-ops-standings.compact{padding:13px}
.fj-ops-standings.compact .fj-ops-section-head h2{font-size:13px}
.fj-ops-clarification-answer,.fj-ops-clarification-message{overflow-wrap:anywhere}
.fj-submissions-table-wrap{overflow-x:auto;overscroll-behavior-x:contain}
.fj-submissions-table{width:100%;min-width:700px;table-layout:fixed;border-collapse:collapse}
.fj-submissions-table th,.fj-submissions-table td{vertical-align:middle;white-space:nowrap}
.fj-submissions-table th:nth-child(1){width:80px}
.fj-submissions-table th:nth-child(2){width:190px}
.fj-submissions-table th:nth-child(3){width:80px}
.fj-submissions-table th:nth-child(4){width:100px}
.fj-submissions-table th:nth-child(5){width:120px}
.fj-submissions-table th:nth-child(6){width:170px}
@media(max-width:700px){
  .fj-ops-workspace-header{padding:13px;flex-direction:column}
  .fj-ops-workspace-header h2{font-size:17px}
  .fj-ops-secure{align-self:flex-start}
  .fj-ops-tabs{margin-inline:-3px}
  .fj-ops-tabs button{min-height:40px;padding:0 11px;font-size:10px}
  .fj-ops-panel{padding:12px;border-radius:12px}
  .fj-ops-section-head{align-items:center}
  .fj-ops-section-head h2{font-size:13px}
  .fj-ops-section-head p{max-width:260px}
  .fj-ops-reply{align-items:stretch;flex-direction:column}
  .fj-ops-reply .button{align-self:flex-start}
  .fj-ops-clarification-meta time{width:100%;margin-inline-start:0}
  .fj-ops-table{min-width:680px}
  .fj-exam-ops-tools{gap:10px;margin-top:16px}
}
"""
if marker not in css:
    css = css.rstrip() + "\n" + css_add
app_path.write_text(app, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Code Axe contest operations workspace, Q&A and live standings applied.")
