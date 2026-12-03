#!/usr/bin/env python3
"""Contest workspace, answer modes, and Codeforces-style numeric submissions."""
from pathlib import Path
import re

app_path = Path("src/App.tsx")
css_path = Path("src/style.css")
s = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

def once(old, new, label, expected=1):
    global s
    count = s.count(old)
    if count != expected:
        raise SystemExit(f"{label}: expected {expected} matches, found {count}")
    s = s.replace(old, new)

def add_type_field(type_name, field):
    global s
    match = re.search(r"(?:type|interface)\s+" + type_name + r"\s*(?:=\s*)?\{([\s\S]*?)\}", s)
    if not match:
        raise SystemExit(f"{type_name} type was not found.")
    body = match.group(1)
    field_name = field.split(":")[0].strip()
    if not re.search(r"\b" + re.escape(field_name) + r"\??\s*:", body):
        s = s[:match.start(1)] + body + "\n  " + field + "\n" + s[match.end(1):]

add_type_field("Exam", "answer_mode?: 'short_answer' | 'multiple_choice' | 'submission'")
add_type_field("Exam", "announcement_url?: string | null")
add_type_field("Question", "question_options?: string[]")
add_type_field("Question", "submission_limit?: number")
add_type_field("AdminQuestion", "options_text?: string")
add_type_field("AdminQuestion", "submission_limit?: string")

# A draft in a submission contest must never be auto-saved as an official answer.
once(
    "if (!answerDirty || !selectedExam || page !== 'exam' || selectedStatus !== 'active' || Object.keys(pendingAnswerChanges).length === 0) return",
    "if (!answerDirty || !selectedExam || selectedExam.answer_mode === 'submission' || page !== 'exam' || selectedStatus !== 'active' || Object.keys(pendingAnswerChanges).length === 0) return",
    "do not auto-save unsubmitted numeric submissions",
)

# Carry contest delivery settings through the existing queries.
# The final route patch adds contest_number to both the primary and legacy query.
query_anchor = "results_release_at,announcement,tags,contest_number,created_at"
if query_anchor not in s:
    raise SystemExit("Contest query with contest_number was not found.")
s = s.replace(query_anchor, "results_release_at,announcement,tags,answer_mode,announcement_url,contest_number,created_at")
legacy_start = s.find("const legacyExamResponse = await supabase.from('exams')")
if legacy_start >= 0:
    legacy_end = s.find("if (profileResponse.data)", legacy_start)
    legacy_query = s[legacy_start:legacy_end]
    legacy_query = legacy_query.replace(",answer_mode,announcement_url", "")
    s = s[:legacy_start] + legacy_query + s[legacy_end:]
once(
    "client.from('exam_questions').select('id,exam_id,question_number,points,title,statement')",
    "client.from('exam_questions').select('*')",
    "load participant delivery settings",
)
once(
    "supabase.from('exam_questions').select('question_number,points,title,statement')",
    "supabase.from('exam_questions').select('*')",
    "load designer delivery settings",
)
once(
    "title: row.title || '',\n      statement: row.statement || '',\n    })))",
    "title: row.title || '',\n      statement: row.statement || '',\n      options_text: Array.isArray(row.question_options) ? row.question_options.join('\\n') : '',\n      submission_limit: String(row.submission_limit || 1),\n    })))",
    "restore delivery settings into designer",
)

# State for the format and the optional announcement URL.
once(
    "const [adminRegistrationMode, setAdminRegistrationMode] = useState<RegistrationMode>('both')",
    "const [adminRegistrationMode, setAdminRegistrationMode] = useState<RegistrationMode>('both')\n  const [adminAnswerMode, setAdminAnswerMode] = useState<'short_answer' | 'multiple_choice' | 'submission'>('short_answer')\n  const [adminAnnouncementUrl, setAdminAnnouncementUrl] = useState('')",
    "answer mode designer state",
)
once(
    "setAdminRegistrationMode(exam.registration_mode || 'both')",
    "setAdminRegistrationMode(exam.registration_mode || 'both')\n    setAdminAnswerMode(exam.answer_mode || 'short_answer')\n    setAdminAnnouncementUrl(exam.announcement_url || '')",
    "restore contest format while editing",
)
once(
    "setAdminQuestions((questionResponse.data || []).map((row) => ({",
    "setAdminQuestions((questionResponse.data || []).map((row) => ({",
    "question editor restore anchor",
)

# Persist contest-level format and question-level options/attempt limits after the existing secure save.
once(
    "if (!failed) {\n      setAdminRegistrationMode('both')",
    """let formatMigrationMissing = false
    if (!failed && examId) {
      const { error: formatError } = await supabase.rpc('set_exam_answer_mode', {
        p_exam_id: examId,
        p_answer_mode: adminAnswerMode,
        p_announcement_url: adminAnnouncementUrl.trim() || null,
      })
      if (formatError) {
        if (formatError.code === 'PGRST202') {
          formatMigrationMissing = true
          notify('آزمون ذخیره شد؛ برای فعال‌کردن نوع مسابقه و لینک اطلاعیه، ابتدا Migration 022 را در Supabase اجرا کنید.', 'success')
        } else {
          notify('ذخیره نوع مسابقه یا لینک اطلاعیه ناموفق بود: ' + formatError.message, 'error')
          failed = true
        }
      }
    }
    if (!failed && examId && !formatMigrationMissing) {
      const { error: questionSettingsError } = await supabase.rpc('set_exam_question_delivery_settings', {
        p_exam_id: examId,
        p_questions: adminQuestions.map((q, i) => ({
          question_number: i + 1,
          submission_limit: Number(q.submission_limit || 1),
          options: (q.options_text || '').split('\\n').map((option) => option.trim()).filter(Boolean),
        })),
      })
      if (questionSettingsError) {
        notify('ذخیره تنظیمات ارسال سؤال‌ها ناموفق بود: ' + questionSettingsError.message, 'error')
        failed = true
      }
    }

    if (!failed) {
      setAdminAnswerMode('short_answer')
      setAdminAnnouncementUrl('')
      setAdminRegistrationMode('both')""",
    "save contest delivery settings",
)

# Validate quiz choices and numeric submission limits before any write.
once(
    "    setAdminBusy(true)\n    let examId = editingExamId",
    """    if (adminAnswerMode === 'multiple_choice' && adminQuestions.some((q) => {
      const options = (q.options_text || '').split('\\n').map((option) => option.trim()).filter(Boolean)
      const correct = Number(q.answer)
      return options.length < 2 || options.length > 10 || !Number.isInteger(correct) || correct < 1 || correct > options.length
    })) return notify('برای هر سؤال تستی حداقل دو گزینه وارد کنید و پاسخ صحیح را شماره یکی از گزینه‌ها قرار دهید.', 'error')
    if (adminAnswerMode === 'submission' && adminQuestions.some((q) => !Number.isInteger(Number(q.submission_limit || 1)) || Number(q.submission_limit || 1) < 1 || Number(q.submission_limit || 1) > 100)) {
      return notify('حداکثر تعداد ارسال هر سؤال باید بین ۱ تا ۱۰۰ باشد.', 'error')
    }

    setAdminBusy(true)
    let examId = editingExamId""",
    "validate quiz options and submission limits",
)

# Extend AdminPage props with format fields and a clean new-contest action.
admin_start = s.index("function AdminPage(")
admin_end = s.index("\nfunction ", admin_start + 10)
admin = s[admin_start:admin_end]
if "answerMode, onAnswerMode, announcementUrl, onAnnouncementUrl, onNewExam" not in admin:
    head_end = admin.find("}: {")
    if head_end < 0:
        raise SystemExit("AdminPage prop destructuring boundary not found.")
    head = admin[:head_end]
    if "onRegistrationMode" in head:
        head = head.replace("onRegistrationMode", "onRegistrationMode, answerMode, onAnswerMode, announcementUrl, onAnnouncementUrl, onNewExam", 1)
    elif "onSaveControls" in head:
        head = head.replace("onSaveControls", "onSaveControls, answerMode, onAnswerMode, announcementUrl, onAnnouncementUrl, onNewExam", 1)
    else:
        raise SystemExit("AdminPage prop destructuring anchor not found.")
    admin = head + admin[head_end:]
    type_anchor = "onSaveControls: (values: AdminControlValues) => Promise<void>"
    if type_anchor not in admin:
        raise SystemExit("AdminPage live-controls prop type not found.")
    admin = admin.replace(
        type_anchor,
        type_anchor + "\n  answerMode: 'short_answer' | 'multiple_choice' | 'submission'; onAnswerMode: (value: 'short_answer' | 'multiple_choice' | 'submission') => void\n  announcementUrl: string; onAnnouncementUrl: (value: string) => void; onNewExam: () => void",
        1,
    )

# Add the format picker and announcement URL to the builder.
builder_anchor = '<div className="question-admin-heading">'
builder_ui = """<section className="fj-contest-format-box">
            <label className="field-label">نوع مسابقه
              <select value={answerMode} onChange={(event) => onAnswerMode(event.target.value as 'short_answer' | 'multiple_choice' | 'submission')}>
                <option value="short_answer">کوتاه‌پاسخ</option>
                <option value="multiple_choice">تستی</option>
                <option value="submission">ارسالی</option>
              </select>
            </label>
            <label className="field-label">لینک اطلاعیه مسابقه
              <input type="url" value={announcementUrl} onChange={(event) => onAnnouncementUrl(event.target.value)} placeholder="https://code-axe.ir/posts/..." dir="ltr" />
              <small>با کلیک روی لینک اطلاعیه، صفحه مطلب باز می‌شود.</small>
            </label>
          </section>"""
if builder_anchor not in admin:
    raise SystemExit("Question builder heading not found in AdminPage.")
if "fj-contest-format-box" not in admin:
    admin = admin.replace(builder_anchor, builder_ui + "\n          " + builder_anchor, 1)

# Add per-question options and submission limits to the current problem editor.
question_anchor = '<div className="fj-question-answer-grid">'
question_ui = """{answerMode === 'multiple_choice' && <label className="field-label">گزینه‌ها (هر گزینه در یک خط)
              <textarea rows={3} value={q.options_text || ''} onChange={(e) => onQuestionChange(i, 'options_text', e.target.value)} placeholder={'گزینه اول\\nگزینه دوم\\nگزینه سوم\\nگزینه چهارم'} />
              <small>پاسخ صحیح را با شماره گزینه وارد کنید؛ گزینه اول شماره ۱ است.</small>
            </label>}
            {answerMode === 'submission' && <label className="field-label">حداکثر تعداد ارسال این سؤال
              <input type="number" min="1" max="100" value={q.submission_limit || '1'} onChange={(e) => onQuestionChange(i, 'submission_limit', e.target.value)} />
              <small>ارسال‌های نادرست نیز از سهمیه این سؤال کم می‌کنند.</small>
            </label>}"""
if question_anchor not in admin:
    raise SystemExit("Question answer grid not found.")
if "حداکثر تعداد ارسال این سؤال" not in admin:
    admin = admin.replace(question_anchor, question_ui + "\n            " + question_anchor, 1)

# Replace the current inline management layout with three distinct workspaces.
if "const [adminView, setAdminView]" not in admin:
    admin = admin.replace(
        "  const names = new Map(profiles.map((p) => [p.id, p.full_name] as const))",
        """  const names = new Map(profiles.map((p) => [p.id, p.full_name] as const))
  const [adminView, setAdminView] = useState<'overview' | 'builder' | 'live'>('overview')
  const [liveExamId, setLiveExamId] = useState<string | null>(null)
  const liveExam = exams.find((exam) => exam.id === liveExamId) || null""",
        1,
    )
    admin = admin.replace(
        '<div className="page-title-row"><div><div className="eyebrow">پنل مدیریت پیشرفته</div><h1>مدیریت سامانه</h1>',
        """<div className="page-title-row"><div><div className="eyebrow">پنل مدیریت مسابقات</div><h1>{adminView === 'overview' ? 'مدیریت آزمون‌ها' : adminView === 'builder' ? (editingExamId ? 'ویرایش آزمون' : 'طراحی آزمون جدید') : 'مدیریت زنده مسابقه'}</h1>""",
        1,
    )
    admin = admin.replace(
        '<div className="admin-layout">',
        """{adminView === 'overview' && <section className="panel-card fj-admin-contest-overview">
      <div className="panel-title"><div><h2>آزمون‌های طراحی‌شده</h2><p>برای هر مسابقه، ویرایش یا ورود به پنل مدیریت زنده را انتخاب کنید.</p></div><span className="private-chip">{fa(exams.length)} مسابقه</span></div>
      <div className="fj-admin-contest-list">{exams.map((exam) => <article className="fj-admin-contest-row" key={exam.id}>
        <div className="fj-admin-contest-copy">{exam.announcement_url ? <a href={exam.announcement_url} target="_blank" rel="noreferrer"><b>{exam.title}</b></a> : <b>{exam.title}</b>}<small>{dateText(exam.starts_at)} · {exam.is_published ? 'منتشرشده' : 'پیش‌نویس'}</small></div>
        <div className="fj-admin-contest-actions">
          <button className="button soft small" onClick={() => { setLiveExamId(exam.id); setAdminView('live') }}>مدیریت زنده</button>
          <button className="button soft small" onClick={() => { onEditExam(exam); setAdminView('builder') }}>ویرایش</button>
          <button className="icon-button danger" title="حذف مسابقه" onClick={() => onDeleteExam(exam)}><Trash2 size={16}/></button>
        </div>
      </article>)}</div>
      <button className="button primary fj-admin-new-contest" onClick={() => { onNewExam(); setAdminView('builder') }}><Plus size={17}/>طراحی آزمون جدید</button>
    </section>}
    {adminView === 'live' && <div className="fj-admin-live-workspace">
      <button className="back-button" onClick={() => setAdminView('overview')}><ArrowLeft size={16}/>بازگشت به فهرست آزمون‌ها</button>
      {liveExam ? <><LiveControlPanel exams={[liveExam]} onSave={onSaveControls}/><ManagerSubmissionTable examId={liveExam.id}/></> : <div className="mini-empty">آزمون انتخاب‌شده پیدا نشد.</div>}
    </div>}
    {adminView === 'builder' && <div className="fj-admin-builder-workspace"><button className="back-button" onClick={() => setAdminView('overview')}><ArrowLeft size={16}/>بازگشت به فهرست آزمون‌ها</button>
    <div className="admin-layout">""",
        1,
    )
    # The original LiveControlPanel was at the top of AdminPage; keep it only in the live workspace.
    admin = admin.replace('<LiveControlPanel exams={exams} onSave={onSaveControls} />', '', 1)
    # Close the builder workspace after the existing admin content. Later
    # patches may move user administration into its own route.
    final = admin.rfind("  </>\n}")
    if final < 0:
        raise SystemExit("AdminPage final fragment boundary not found.")
    admin = admin[:final] + "    </div>}\n" + admin[final:]
s = s[:admin_start] + admin + s[admin_end:]

# Add the fresh-draft handler and pass the new props to AdminPage.
once(
    "  const deleteExam = async (exam: Exam) => {",
    """  const startNewExam = () => {
    setEditingExamId(null)
    setAdminTitle('')
    setAdminDescription('')
    setAdminQuestions([{ answer: '', points: '1', options_text: '', submission_limit: '1' }])
    setAdminAnswerMode('short_answer')
    setAdminAnnouncementUrl('')
    setQuestionPdfUrl('')
    setQuestionFile(null)
    setQuestionFilePath(null)
  }

  const deleteExam = async (exam: Exam) => {""",
    "new contest handler",
)
once(
    "onSaveControls={saveContestControls}",
    "onSaveControls={saveContestControls} answerMode={adminAnswerMode} onAnswerMode={setAdminAnswerMode} announcementUrl={adminAnnouncementUrl} onAnnouncementUrl={setAdminAnnouncementUrl} onNewExam={startNewExam}",
    "pass format controls to AdminPage",
)

# Make the contest title itself open the announcement in the public directory.
dir_start = s.find("function PublicContestDirectory(")
dir_end = s.find("\nfunction ", dir_start + 10)
if dir_start >= 0 and dir_end > dir_start:
    directory = s[dir_start:dir_end]
    title_anchor = "<b>{exam.title}</b>"
    title_link = "{exam.announcement_url ? <a className='fj-contest-announcement-title' href={exam.announcement_url} target='_blank' rel='noreferrer'><b>{exam.title}</b></a> : <b>{exam.title}</b>}"
    if "fj-contest-announcement-title" not in directory:
        if directory.count(title_anchor) != 1:
            raise SystemExit(f"Could not uniquely locate public contest title: {directory.count(title_anchor)}")
        directory = directory.replace(title_anchor, title_link, 1)
        s = s[:dir_start] + directory + s[dir_end:]

# Keep the existing app usable if the administrator has not run migration 022 yet.
s = s.replace(
    "if (examResponse.error?.message?.includes('contest_number')) {",
    "if (examResponse.error?.message?.includes('contest_number') || examResponse.error?.message?.includes('answer_mode') || examResponse.error?.message?.includes('announcement_url')) {",
    1,
)

# Show announcement links on the participant contest page.
once(
    '<div className="exam-heading-panel"><div><div className="eyebrow">مسابقه آنلاین</div><h1>{exam.title}</h1>',
    '<div className="exam-heading-panel"><div><div className="eyebrow">مسابقه آنلاین</div><h1>{exam.title}</h1>',
    "exam header anchor",
)
exam_component_start = s.find("function ExamPage(")
exam_component_end = s.find("\nfunction ", exam_component_start + 10)
exam_component = s[exam_component_start:exam_component_end]
if "exam.announcement_url" not in exam_component:
    anchor = '<div className="exam-info-grid">'
    if anchor not in exam_component:
        raise SystemExit("Exam page metadata anchor not found.")
    exam_component = exam_component.replace(
        anchor,
        '{exam.announcement_url && <a className="fj-exam-announcement-link" href={exam.announcement_url} target="_blank" rel="noreferrer">مشاهده اطلاعیه مسابقه <ExternalLink size={15}/></a>}\n    ' + anchor,
        1,
    )
    s = s[:exam_component_start] + exam_component + s[exam_component_end:]

# Add an isolated manager submission table.
manager_component = r'''
function ManagerSubmissionTable({ examId }: { examId: string }) {
  const [rows, setRows] = useState<{ submission_number: number; username: string; display_name: string; question_number: number; answer: number; verdict: string; submitted_at: string; team_name: string | null }[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let alive = true
    const load = async () => {
      if (!supabase) { setError('اتصال پایگاه داده در دسترس نیست.'); setLoading(false); return }
      const { data, error: loadError } = await supabase.rpc('get_exam_submissions_for_manager', { p_exam_id: examId })
      if (!alive) return
      if (loadError) setError(loadError.message)
      else setRows((data || []) as typeof rows)
      setLoading(false)
    }
    void load()
    const timer = window.setInterval(() => { void load() }, 15000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [examId])
  return <section className="panel-card fj-submissions-panel">
    <div className="panel-title"><div><div className="eyebrow">SUBMISSION STREAM</div><h2>ارسال‌های شرکت‌کنندگان</h2><p>جدیدترین ارسال‌ها در ابتدا نمایش داده می‌شوند.</p></div><span className="private-chip">{fa(rows.length)} ارسال</span></div>
    {loading ? <div className="mini-empty">در حال دریافت ارسال‌ها...</div> : error ? <div className="notice error">{error}</div> : rows.length === 0 ? <div className="mini-empty">هنوز ارسالی ثبت نشده است.</div> :
      <div className="fj-submissions-table-wrap"><table className="fj-submissions-table"><thead><tr><th>شماره</th><th>کاربر</th><th>سؤال</th><th>جواب</th><th>وضعیت</th><th>تاریخ</th></tr></thead><tbody>
        {rows.map((row) => <tr key={row.submission_number}><td dir="ltr">#{row.submission_number}</td><td><b>{row.display_name}</b><small dir="ltr">@{row.username}</small>{row.team_name && <small>{row.team_name}</small>}</td><td>{fa(row.question_number)}</td><td dir="ltr">{row.answer}</td><td><span className={row.verdict === 'accepted' ? 'fj-verdict accepted' : 'fj-verdict wrong'}>{row.verdict === 'accepted' ? 'Accepted' : 'Wrong Answer'}</span></td><td dir="ltr">{new Date(row.submitted_at).toLocaleString('fa-IR')}</td></tr>)}
      </tbody></table></div>}
  </section>
}

'''
if "function ManagerSubmissionTable(" not in s:
    once("function ProfilePage(", manager_component + "function ProfilePage(", "insert manager submission table")

# Participant submission history is returned by a protected RPC; answer key is present only for Accepted.
participant_history = r'''
function MySubmissionHistory({ examId, refresh }: { examId: string; refresh: number }) {
  const [rows, setRows] = useState<{ submission_number: number; question_number: number; answer: number; verdict: string; submitted_at: string; correct_answer: number | null }[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let alive = true
    const load = async () => {
      if (!supabase) { setError('اتصال پایگاه داده در دسترس نیست.'); setLoading(false); return }
      const { data, error: loadError } = await supabase.rpc('get_my_exam_submissions', { p_exam_id: examId })
      if (!alive) return
      if (loadError) setError(loadError.message)
      else setRows((data || []) as typeof rows)
      setLoading(false)
    }
    void load()
    return () => { alive = false }
  }, [examId, refresh])
  return <section className="fj-my-submissions">
    <div className="fj-my-submissions-head"><b>ارسال‌های من</b><span>{fa(rows.length)} ارسال</span></div>
    {loading ? <small>در حال دریافت سوابق...</small> : error ? <small className="error-text">{error}</small> : rows.length === 0 ? <small>هنوز پاسخی ارسال نکرده‌اید.</small> :
      <div className="fj-my-submissions-list">{rows.map((row) => <article key={row.submission_number}>
        <b dir="ltr">#{row.submission_number}</b><span>سؤال {fa(row.question_number)}</span><span dir="ltr">{row.answer}</span>
        <strong className={row.verdict === 'accepted' ? 'accepted' : 'wrong'}>{row.verdict === 'accepted' ? 'Accepted' : 'Wrong Answer'}</strong>
        {row.verdict === 'accepted' && row.correct_answer !== null && <span>پاسخ صحیح: <b dir="ltr">{row.correct_answer}</b></span>}
        <time>{new Date(row.submitted_at).toLocaleString('fa-IR')}</time>
      </article>)}</div>}
  </section>
}

'''
if "function MySubmissionHistory(" not in s:
    once("function ExamQuestionWorkspace(", participant_history + "function ExamQuestionWorkspace(", "insert participant submission history")

# Add answer mode to the workspace and a submit action that creates an immutable submission.
once(
    "function ExamQuestionWorkspace({ questions, answers, saving, onAnswer }: {\n  questions: Question[]\n  answers: Record<number, string>\n  saving: boolean\n  onAnswer: (questionNumber: number, value: string) => void\n}) {",
    """function ExamQuestionWorkspace({ questions, answers, saving, onAnswer, answerMode = 'short_answer' }: {
  questions: Question[]
  answers: Record<number, string>
  saving: boolean
  onAnswer: (questionNumber: number, value: string) => void
  answerMode?: 'short_answer' | 'multiple_choice' | 'submission'
}) {""",
    "workspace answer mode",
)
once(
    "  const [selectedQuestionNumber, setSelectedQuestionNumber] = useState<number | null>(null)",
    "  const [selectedQuestionNumber, setSelectedQuestionNumber] = useState<number | null>(null)\n  const [submitBusy, setSubmitBusy] = useState(false)\n  const [submitNotice, setSubmitNotice] = useState('')\n  const [submissionRefresh, setSubmissionRefresh] = useState(0)\n  const [showSubmissionsPage, setShowSubmissionsPage] = useState(false)",
    "workspace submission state",
)
once(
    "      <label className=\"fj-question-answer-field\">\n        <span>پاسخ نهایی</span>\n        <input\n          type=\"text\"\n          inputMode=\"decimal\"\n          dir=\"ltr\"\n          autoComplete=\"off\"\n          value={answers[activeQuestion.question_number] ?? ''}\n          onChange={(event) => onAnswer(activeQuestion.question_number, event.target.value)}\n          placeholder=\"پاسخ عددی را وارد کنید\"\n        />\n      </label>",
    """      <label className="fj-question-answer-field">
        <span>{answerMode === 'multiple_choice' ? 'گزینهٔ انتخابی' : 'پاسخ نهایی'}</span>
        {answerMode === 'multiple_choice' && activeQuestion.question_options?.length ? <select value={answers[activeQuestion.question_number] ?? ''} onChange={(event) => onAnswer(activeQuestion.question_number, event.target.value)}>
          <option value="">یک گزینه انتخاب کنید</option>
          {activeQuestion.question_options.map((option, index) => <option key={index} value={String(index + 1)}>{fa(index + 1)}. {option}</option>)}
        </select> : <input type="text" inputMode="decimal" dir="ltr" autoComplete="off" value={answers[activeQuestion.question_number] ?? ''} onChange={(event) => onAnswer(activeQuestion.question_number, event.target.value)} placeholder="پاسخ عددی را وارد کنید" />}
      </label>
      {answerMode === 'submission' && <div className="fj-submit-answer-box">
        <button type="button" className="button primary" disabled={submitBusy || !validNumber(answers[activeQuestion.question_number] || '')} onClick={async () => {
          if (!supabase || !examId) return
          setSubmitBusy(true); setSubmitNotice('')
          const { data, error } = await supabase.rpc('submit_exam_numeric_answer', { p_exam_id: examId, p_question_number: activeQuestion.question_number, p_answer: answers[activeQuestion.question_number] })
          if (error) setSubmitNotice(error.message)
          else {
            const row = Array.isArray(data) ? data[0] : data
            setSubmitNotice(row ? 'ارسال #' + row.submission_number + (row.verdict === 'accepted' ? ' · Accepted' : ' · Wrong Answer') : 'پاسخ ارسال شد.')
            setSubmissionRefresh((value) => value + 1)
            setShowSubmissionsPage(true)
          }
          setSubmitBusy(false)
        }}>{submitBusy ? 'در حال ارسال...' : 'ارسال پاسخ'}<ArrowLeft size={16}/></button>
        {submitNotice && <small>{submitNotice}</small>}
      </div>}
""",
    "add explicit submit action and history",
)

once(
    "useEffect(() => setSelectedQuestionNumber(null), [examId])",
    "useEffect(() => { setSelectedQuestionNumber(null); setShowSubmissionsPage(false) }, [examId])",
    "reset submission page when changing contests",
)

# Give the participant a dedicated full-page submission history view.
workspace_page_patch = """  if (showSubmissionsPage && answerMode === 'submission') {
    return <section className="fj-question-area fj-submission-page">
      <header className="fj-question-area-header">
        <div><span className="eyebrow">SUBMISSION HISTORY</span><h2>ارسال‌های من</h2><p>سوابق ارسال پاسخ‌های شما در این مسابقه، از جدیدترین به قدیمی‌ترین</p></div>
        <button type="button" className="button soft" onClick={() => { setShowSubmissionsPage(false); setSelectedQuestionNumber(null) }}>بازگشت به سؤال‌ها</button>
      </header>
      <MySubmissionHistory examId={examId} refresh={submissionRefresh}/>
    </section>
  }"""
question_guard = """  if (!questions.length) {
    return <div className="empty-state"><div className="spinner" /><b>در حال دریافت فهرست سؤال‌ها...</b></div>
  }

  const questionButton"""
question_guard_new = question_guard.replace(
    "\n\n  const questionButton",
    "\n\n" + workspace_page_patch + "\n\n  const questionButton",
)
once(question_guard, question_guard_new, "dedicated participant submissions page")

once(
    """        <div className="fj-question-progress"><b>{fa(answeredCount)} / {fa(questions.length)}</b><span>پاسخ ثبت‌شده</span></div>
      </header>""",
    """        <div className="fj-question-progress"><b>{fa(answeredCount)} / {fa(questions.length)}</b><span>پاسخ ثبت‌شده</span></div>
        {answerMode === 'submission' && <button type="button" className="button soft" onClick={() => setShowSubmissionsPage(true)}>ارسال‌های من</button>}
      </header>""",
    "open submissions from question list",
)
once(
    """        <span className="fj-question-points">{fa(activeQuestion.points)} امتیاز</span>
      </div>""",
    """        <span className="fj-question-points">{fa(activeQuestion.points)} امتیاز</span>
        {answerMode === 'submission' && <button type="button" className="button soft small" onClick={() => setShowSubmissionsPage(true)}>ارسال‌های من</button>}
      </div>""",
    "open submissions from question detail",
)

# Add announcement link and answer mode into ExamPage.
once(
    '<ExamQuestionWorkspace questions={questions} answers={answers} saving={saving} onAnswer={onAnswer} />',
    """<ExamQuestionWorkspace questions={questions} answers={answers} saving={saving} onAnswer={onAnswer} answerMode={exam.answer_mode || 'short_answer'} />""",
    "pass answer mode to question workspace",
)

# Improve exam page focus after start by suppressing redundant metadata while active.
exam_start = s.find("function ExamPage(")
exam_end = s.find("\nfunction ", exam_start + 10)
exam_component = s[exam_start:exam_end]
if "fj-exam-announcement-link" not in exam_component:
    exam_component = exam_component.replace(
        '<div className="exam-info-grid">',
        "{exam.announcement_url && <a className='fj-exam-announcement-link' href={exam.announcement_url} target='_blank' rel='noreferrer'>اطلاعیهٔ مسابقه <ExternalLink size={15}/></a>}\\n    <div className={'exam-info-grid' + (status === 'active' ? ' is-hidden' : '')}>",
        1,
    )
else:
    exam_component = exam_component.replace(
        '<div className="exam-info-grid">',
        "<div className={'exam-info-grid' + (status === 'active' ? ' is-hidden' : '')}>",
        1,
    )
exam_component = exam_component.replace(
    "<p>{exam.description || 'پاسخ هر سؤال را به‌صورت عددی وارد کنید.'}</p>",
    "<p className={status === 'active' ? 'is-hidden' : ''}>{exam.description || 'پاسخ هر سؤال را به‌صورت عددی وارد کنید.'}</p>",
    1,
)
exam_component = exam_component.replace(
    """{(exam.tags?.length || exam.announcement) && <div className="contest-meta-panel">""",
    """{status !== 'active' && (exam.tags?.length || exam.announcement) && <div className="contest-meta-panel">""",
    1,
)
s = s[:exam_start] + exam_component + s[exam_end:]

css += r"""

/* Code Axe contest management workspaces and submission stream */
.exam-info-grid.is-hidden,.exam-heading-panel p.is-hidden{display:none!important}
 .fj-contest-announcement-title{color:inherit;text-decoration:none}.fj-contest-announcement-title:hover{color:var(--accent);text-decoration:underline}
.fj-contest-format-box{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;padding:15px;margin:12px 0 18px;border:1px solid var(--line);border-radius:13px;background:var(--panel-2)}
.fj-admin-contest-overview,.fj-admin-live-workspace,.fj-admin-builder-workspace{display:grid;gap:16px}
.fj-admin-contest-list{display:grid}
.fj-admin-contest-row{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:15px 0;border-bottom:1px solid var(--line)}
.fj-admin-contest-copy{display:grid;gap:5px;min-width:0}
.fj-admin-contest-copy b{font-size:13px}
.fj-admin-contest-copy small{color:var(--muted);font-size:10px}
.fj-admin-contest-actions{display:flex;flex-wrap:wrap;gap:7px}
.fj-admin-new-contest{justify-self:start;margin-top:8px}
.fj-admin-builder-workspace .admin-side{display:none}
.fj-admin-builder-workspace .admin-layout{grid-template-columns:minmax(0,1fr)}
.fj-admin-live-workspace .live-controls-panel{margin-top:0}
.fj-exam-announcement-link{display:inline-flex;align-items:center;gap:8px;width:max-content;max-width:100%;padding:9px 13px;border:1px solid color-mix(in srgb,var(--accent) 28%,var(--line));border-radius:10px;background:color-mix(in srgb,var(--accent) 8%,var(--panel));color:var(--accent);font-size:11px;font-weight:850}
.fj-submissions-panel{min-width:0}
.fj-submissions-table-wrap{overflow:auto}
.fj-submissions-table{width:100%;border-collapse:collapse;min-width:680px}
.fj-submissions-table th,.fj-submissions-table td{padding:11px 12px;border-bottom:1px solid var(--line);text-align:right;font-size:11px;white-space:nowrap}
.fj-submissions-table td small{display:block;color:var(--muted);font-size:9px}
.fj-verdict{display:inline-flex;padding:4px 8px;border-radius:7px;font-size:10px;font-weight:850}
.fj-verdict.accepted,.fj-my-submissions-list .accepted{color:#15966c;background:rgba(21,150,108,.1)}
.fj-verdict.wrong,.fj-my-submissions-list .wrong{color:#d65e6b;background:rgba(214,94,107,.1)}
.fj-submit-answer-box{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-top:12px}
.fj-submit-answer-box small{color:var(--muted);font-size:10px}
.fj-submission-page .fj-my-submissions{margin:0;padding:16px 20px 20px;border-top:0}
.fj-my-submissions{margin-top:22px;padding-top:16px;border-top:1px solid var(--line)}
.fj-my-submissions-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;font-size:12px}
.fj-my-submissions-head span,.fj-my-submissions>small{color:var(--muted);font-size:10px}
.fj-my-submissions-list{display:grid;gap:7px}
.fj-my-submissions-list article{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--panel-2);font-size:10px}
.fj-my-submissions-list time{margin-inline-start:auto;color:var(--muted);font-size:9px}
.fj-my-submissions-list strong{padding:4px 7px;border-radius:6px}
@media(max-width:700px){.fj-contest-format-box{grid-template-columns:1fr}.fj-admin-contest-row{align-items:flex-start;flex-direction:column}.fj-admin-contest-actions{width:100%}.fj-admin-contest-actions .button{flex:1}.fj-my-submissions-list time{width:100%;margin-inline-start:0}}
"""
app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Contest formats, separate management views, numeric submissions and history installed.")
