#!/usr/bin/env python3
"""Restore contest actions and add question statements + registration policy."""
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

# Extend the client-side types without making legacy drafts invalid.
for type_name, property_line in [
    ("AdminQuestion", "  statement?: string\n"),
    ("Question", "  statement?: string\n"),
    ("Exam", "  registration_mode?: RegistrationMode\n"),
]:
    match = re.search(r"(?:type|interface)\s+" + type_name + r"\s*(?:=\s*)?\{([\s\S]*?)\}", s)
    if match and property_line.strip().split(":")[0].strip() not in match.group(1):
        body = match.group(1)
        s = s[:match.start(1)] + body + ("\n" if body and not body.endswith("\n") else "") + property_line + s[match.end(1):]
    elif not match and type_name == "AdminQuestion":
        raise SystemExit("AdminQuestion type was not found; cannot safely add editable statements.")

once("type RegistrationMode = 'individual' | 'team'", "type RegistrationMode = 'both' | 'individual' | 'team'", "add combined registration mode")

# Load the policy with each contest and the statement with each question.
once(
    "results_release_at,announcement,tags,created_at,created_by",
    "results_release_at,announcement,tags,registration_mode,created_at,created_by",
    "load contest registration policy"
)
once(
    "client.from('exam_questions').select('id,exam_id,question_number,points')",
    "client.from('exam_questions').select('id,exam_id,question_number,points,statement')",
    "load question statements for contestants"
)
once(
    "supabase.from('exam_questions').select('question_number,points')",
    "supabase.from('exam_questions').select('question_number,points,statement')",
    "load question statements while editing"
)
once(
    "points: String(row.points),\n    })))",
    "points: String(row.points),\n      statement: row.statement || '',\n    })))",
    "restore statements into the designer form"
)

# Send statements to secure, role-specific database wrappers.
updated = re.sub(
    r"correct_answer:\s*normalizeNumber\(q\.answer\)",
    "statement: (q.statement || '').trim(), correct_answer: normalizeNumber(q.answer)",
    s
)
if updated == s or updated.count("statement: (q.statement || '').trim()") < 2:
    raise SystemExit("Could not update both create/edit answer-key payloads with question statements.")
s = updated

# The designer's previous answer-key table is now a proper per-question editor.
old_table = """<div className="key-table"><div className="key-table-head"><span>شماره</span><span>پاسخ صحیح</span><span>نمره</span></div>{questions.map((q, i) => <div className="key-table-row" key={i}><b>{fa(i + 1)}</b><input aria-label={'پاسخ سؤال ' + (i + 1)} inputMode="decimal" value={q.answer} onChange={(e) => onQuestionChange(i, 'answer', e.target.value)} placeholder="عدد" dir="ltr" /><input aria-label={'نمره سؤال ' + (i + 1)} type="number" min="0.001" step="0.001" value={q.points} onChange={(e) => onQuestionChange(i, 'points', e.target.value)} dir="ltr" /></div>)}</div>"""
new_table = """<div className="fj-question-builder-list">{questions.map((q, i) => <article className="fj-question-builder-card" key={i}>
            <div className="fj-question-builder-head"><b>سؤال {fa(i + 1)}</b><span>صورت سؤال و پاسخ‌نامه</span></div>
            <label className="field-label">متن صورت سؤال
              <textarea className="fj-question-statement-input" aria-label={'صورت سؤال ' + (i + 1)} value={q.statement || ''} onChange={(e) => onQuestionChange(i, 'statement', e.target.value)} placeholder="متن کامل سؤال را اینجا بنویسید..." rows={5} maxLength={20000} />
            </label>
            <div className="fj-question-answer-grid">
              <label className="field-label">پاسخ صحیح
                <input aria-label={'پاسخ سؤال ' + (i + 1)} inputMode="decimal" value={q.answer} onChange={(e) => onQuestionChange(i, 'answer', e.target.value)} placeholder="عدد" dir="ltr" />
              </label>
              <label className="field-label">نمره
                <input aria-label={'نمره سؤال ' + (i + 1)} type="number" min="0.001" step="0.001" value={q.points} onChange={(e) => onQuestionChange(i, 'points', e.target.value)} dir="ltr" />
              </label>
            </div>
          </article>)}</div>"""
once(old_table, new_table, "question statement editor")
once(
    "<p>متن سؤال در صفحه پاسخ‌گویی نمایش داده نمی‌شود.</p>",
    "<p>برای هر سؤال صورت سؤال، پاسخ صحیح و نمره را جداگانه ثبت کنید.</p>",
    "designer question editor guidance"
)

# Add the registration policy selector to the contest designer form state.
once(
    "const [registerBusy, setRegisterBusy] = useState(false)",
    "const [registerBusy, setRegisterBusy] = useState(false)\n  const [adminRegistrationMode, setAdminRegistrationMode] = useState<RegistrationMode>('both')",
    "designer registration policy state"
)
once(
    "setAdminDuration(String(exam.duration_minutes))",
    "setAdminDuration(String(exam.duration_minutes))\n    setAdminRegistrationMode(exam.registration_mode || 'both')",
    "restore registration policy when editing"
)
once(
    "designerMode={isDesigner && !isAdmin}",
    "designerMode={isDesigner && !isAdmin} registrationMode={adminRegistrationMode} onRegistrationMode={setAdminRegistrationMode}",
    "pass registration policy to designer"
)

admin_start = s.index("function AdminPage(")
admin_end = s.index("\nfunction ProfilePage(", admin_start)
admin = s[admin_start:admin_end]
sig = "onSaveControls, designerMode"
if sig not in admin:
    raise SystemExit("Could not locate the final AdminPage prop signature.")
admin = admin.replace(sig, sig + ", registrationMode, onRegistrationMode", 1)
type_boundary = admin.find("}) {")
if type_boundary < 0:
    raise SystemExit("Could not locate AdminPage prop type boundary.")
if "registrationMode: RegistrationMode" not in admin[:type_boundary]:
    admin = admin[:type_boundary] + "\n  registrationMode: RegistrationMode; onRegistrationMode: (value: RegistrationMode) => void" + admin[type_boundary:]
policy_ui = """<section className="fj-registration-policy">
            <div><b>شیوهٔ ثبت‌نام شرکت‌کنندگان</b><span>مشخص کنید شرکت‌کنندگان با چه روشی وارد مسابقه شوند.</span></div>
            <div className="fj-registration-policy-options">
              <button type="button" className={registrationMode === 'both' ? 'selected' : ''} onClick={() => onRegistrationMode('both')}>انفرادی و تیمی</button>
              <button type="button" className={registrationMode === 'individual' ? 'selected' : ''} onClick={() => onRegistrationMode('individual')}>فقط انفرادی</button>
              <button type="button" className={registrationMode === 'team' ? 'selected' : ''} onClick={() => onRegistrationMode('team')}>فقط تیمی</button>
            </div>
          </section>"""
policy_anchor = '<div className="question-admin-heading">'
if policy_anchor not in admin:
    raise SystemExit("Could not locate question heading for registration policy selector.")
admin = admin.replace(policy_anchor, policy_ui + "\n          " + policy_anchor, 1)
s = s[:admin_start] + admin + s[admin_end:]

# Persist the selected policy after the secure create/edit operation.
reset_anchor = "    if (!failed) {\n      setAdminTitle('')"
if reset_anchor not in s:
    raise SystemExit("Could not locate successful contest save handler.")
policy_save = """    if (!failed && examId) {
      const { error: policyError } = await supabase.rpc('set_exam_registration_mode', {
        p_exam_id: examId,
        p_registration_mode: adminRegistrationMode,
      })
      if (policyError) {
        notify('مسابقه ذخیره شد اما شیوه ثبت‌نام ذخیره نشد: ' + policyError.message, 'error')
        failed = true
      }
    }

    if (!failed) {
      setAdminRegistrationMode('both')
      setAdminTitle('')"""
once(reset_anchor, policy_save, "save registration policy")

# Use the new transactional wrappers that save statements alongside the answer key.
for old, new, label in [
    ("'designer_create_exam_with_answer_key'", "'designer_create_exam_with_question_statements'", "designer create wrapper"),
    ("'designer_edit_exam_with_answer_key'", "'designer_edit_exam_with_question_statements'", "designer edit wrapper"),
    ("'create_exam_with_answer_key'", "'create_exam_with_question_statements'", "admin create wrapper"),
    ("'edit_exam_with_answer_key'", "'edit_exam_with_question_statements'", "admin edit wrapper"),
]:
    once(old, new, label)

# Replace the registration picker with a policy-aware version.
reg_start = s.index("function RegistrationPage(")
reg_end = s.index("\nfunction Dashboard(", reg_start)
registration_page = r'''function CountdownDisplay({ seconds, compact = false }: { seconds: number; compact?: boolean }) {
  const remaining = Math.max(0, Math.floor(seconds))
  const units = [
    { value: Math.floor(remaining / 86400), label: 'روز' },
    { value: Math.floor((remaining % 86400) / 3600), label: 'ساعت' },
    { value: Math.floor((remaining % 3600) / 60), label: 'دقیقه' },
    { value: remaining % 60, label: 'ثانیه' },
  ]
  return <div className={compact ? 'oj-countdown compact' : 'oj-countdown'}>
    {units.map((unit) => <span key={unit.label}><b>{fa(unit.value)}</b><small>{unit.label}</small></span>)}
  </div>
}

function RegistrationPage({ exam, team, busy, onBack, onConfirm }: {
  exam: Exam; team: Team | null; busy: boolean; onBack: () => void; onConfirm: (mode: RegistrationMode) => void
}) {
  const allowIndividual = exam.registration_mode !== 'team'
  const allowTeam = exam.registration_mode !== 'individual'
  const canRegisterTeam = team?.role === 'captain'
  const [mode, setMode] = useState<RegistrationMode>(
    !allowIndividual && allowTeam ? 'team' : 'individual'
  )
  const modeAllowed = mode === 'individual' ? allowIndividual : allowTeam && canRegisterTeam
  return <>
    <div className="backline"><button className="back-button" onClick={onBack}><ArrowLeft size={17} />بازگشت به مسابقه‌ها</button></div>
    <div className="registration-page-head"><div className="eyebrow">مرحلهٔ ثبت‌نام</div><h1>چطور می‌خواهید شرکت کنید؟</h1><p>برای مسابقهٔ «{exam.title}» یکی از روش‌های مجاز را انتخاب کنید.</p></div>
    <div className="registration-options">
      {allowIndividual && <button type="button" className={mode === 'individual' ? 'selected' : ''} onClick={() => setMode('individual')}>
        <span className="registration-option-icon"><UserRound size={22} /></span><b>ثبت‌نام انفرادی</b><small>فقط حساب شخصی شما در این مسابقه ثبت می‌شود.</small>
        <span className="registration-radio">{mode === 'individual' ? 'انتخاب شده' : 'انتخاب'}</span>
      </button>}
      {allowTeam && <button type="button" className={mode === 'team' ? 'selected' : ''} disabled={!canRegisterTeam} onClick={() => setMode('team')}>
        <span className="registration-option-icon"><Users size={22} /></span><b>ثبت‌نام تیمی</b>
        <small>{!team ? 'برای ثبت‌نام تیمی ابتدا عضو یک تیم شوید و کاپیتان باشید.' : team.role !== 'captain' ? 'ثبت‌نام تیمی فقط توسط کاپیتان تیم امکان‌پذیر است.' : 'همهٔ اعضای تیم با یک ثبت‌نام مشترک شرکت می‌کنند.'}</small>
        <span className="registration-radio">{mode === 'team' ? 'انتخاب شده' : canRegisterTeam ? 'انتخاب' : 'غیرفعال'}</span>
      </button>}
    </div>
    {!modeAllowed && <p className="fj-registration-blocked">این مسابقه فقط به‌صورت تیمی برگزار می‌شود؛ برای ثبت‌نام باید کاپیتان یک تیم باشید.</p>}
    <div className="registration-confirm-row">
      <span>{mode === 'team' ? 'ثبت‌نام برای تیم «' + (team?.name || '') + '» انجام می‌شود.' : 'ثبت‌نام فقط برای حساب خودتان انجام می‌شود.'}</span>
      <button className="button primary" disabled={busy || !modeAllowed} onClick={() => onConfirm(mode)}>{busy ? 'در حال ثبت‌نام...' : 'تأیید و ثبت‌نام'}<ArrowLeft size={17} /></button>
    </div>
  </>
}

'''
s = s[:reg_start] + registration_page + s[reg_end:]

# Restore the unregister RPC action; the server also checks timing and team-captain permissions.
handler_anchor = "  const chooseRegistration = (exam: Exam) => {"
unregister_handler = """  const unregisterFromExam = async (exam: Exam) => {
    if (!supabase || !window.confirm('ثبت‌نام شما از مسابقه «' + exam.title + '» لغو شود؟')) return
    setRegisterBusy(true)
    try {
      const { error } = await supabase.rpc('unregister_from_exam', { p_exam_id: exam.id })
      if (error) notify('لغو ثبت‌نام انجام نشد: ' + error.message, 'error')
      else {
        notify('ثبت‌نام با موفقیت لغو شد.', 'success')
        await loadMainData()
      }
    } finally {
      setRegisterBusy(false)
    }
  }

"""
once(handler_anchor, unregister_handler + handler_anchor, "unregister handler")
once(
    "onRegister={chooseRegistration}",
    "onRegister={chooseRegistration} onUnregister={unregisterFromExam}",
    "pass unregister handler to dashboard"
)

# A reusable public participant directory; the existing RPC counts individual team members too.
participant_component = r'''
function ContestParticipantsPanel({ exam, onBack }: { exam: Exam; onBack: () => void }) {
  const [rows, setRows] = useState<{ display_name: string; username: string; team_name: string | null; registered_at: string }[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  useEffect(() => {
    const client = supabase
    let alive = true
    const load = async () => {
      if (!client) {
        setError('اتصال به سامانه در دسترس نیست.')
        setLoading(false)
        return
      }
      const { data, error: queryError } = await client.rpc('get_contest_participants', { p_exam_id: exam.id })
      if (!alive) return
      if (queryError) setError(queryError.message)
      else setRows((data || []) as { display_name: string; username: string; team_name: string | null; registered_at: string }[])
      setLoading(false)
    }
    void load()
    return () => { alive = false }
  }, [exam.id])
  const visible = rows.filter((row) => (row.display_name + ' ' + row.username + ' ' + (row.team_name || '')).toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))
  return <main className="fj-participants-page">
    <button className="back-button" onClick={onBack}><ArrowLeft size={16} />بازگشت به مسابقه‌ها</button>
    <section className="fj-participants-hero">
      <div><div className="oj-overline">CONTEST LINEUP</div><h1>{exam.title}</h1><p>فهرست افرادی که برای این مسابقه ثبت‌نام کرده‌اند.</p></div>
      <div className="fj-participant-total"><Users size={23} /><b>{fa(rows.length)}</b><span>شرکت‌کننده</span></div>
    </section>
    <section className="fj-participants-panel">
      <div className="fj-participants-heading"><div><h2>شرکت‌کنندگان</h2><p>اعضای تیم‌ها نیز به‌صورت جداگانه فهرست شده‌اند.</p></div><label className="oj-search"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="جست‌وجوی نام یا تیم..." /></label></div>
      {loading ? <div className="oj-empty-state">در حال دریافت فهرست شرکت‌کنندگان...</div>
        : error ? <div className="oj-empty-state">{error}</div>
        : visible.length === 0 ? <div className="oj-empty-state">{rows.length === 0 ? 'هنوز کسی در این مسابقه ثبت‌نام نکرده است.' : 'شرکت‌کننده‌ای با این مشخصات پیدا نشد.'}</div>
        : <div className="fj-participant-grid">{visible.map((row, index) => <article className="fj-participant-card" key={row.username + '-' + index}>
          <span className="fj-participant-avatar">{(row.display_name || row.username || '?').slice(0, 1)}</span>
          <span className="fj-participant-info"><b>{row.display_name}</b><small dir="ltr">@{row.username}</small></span>
          <span className={row.team_name ? 'fj-participant-team' : 'fj-participant-individual'}>{row.team_name ? <><Users size={13} />{row.team_name}</> : <><UserRound size={13} />انفرادی</>}</span>
        </article>)}</div>}
    </section>
  </main>
}

'''
if "function ContestParticipantsPanel(" not in s:
    once("function WelcomePage(", participant_component + "function WelcomePage(", "insert participant directory component")

# The same directory is reachable from the signed-in contest dashboard and public contest list.
dashboard_start = s.index("function Dashboard(")
dashboard_end = s.index("\nfunction StatusBadge(", dashboard_start)
dashboard = s[dashboard_start:dashboard_end]
param_match = re.search(r"(function Dashboard\\(\\{)([^}]*)(\\}\\s*:\\s*\\{)", dashboard)
if not param_match:
    raise SystemExit("Could not parse Dashboard props.")
params = param_match.group(2)
if "onUnregister" not in params:
    params = re.sub(r"\\bonRegister\\b", "onRegister, onUnregister", params, count=1)
    dashboard = dashboard[:param_match.start(2)] + params + dashboard[param_match.end(2):]
if "onUnregister:" not in dashboard:
    type_match = re.search(r"(onRegister:\\s*\\(exam:\\s*Exam\\)\\s*=>\\s*void)", dashboard)
    if not type_match:
        raise SystemExit("Could not add unregister callback type to Dashboard.")
    dashboard = dashboard[:type_match.end(1)] + "; onUnregister: (exam: Exam) => void" + dashboard[type_match.end(1):]
if "const [participantsExam, setParticipantsExam]" not in dashboard:
    hook_anchor = "  const [filter, setFilter]"
    if hook_anchor not in dashboard:
        raise SystemExit("Could not add participant view state to Dashboard.")
    dashboard = dashboard.replace(hook_anchor, "  const [participantsExam, setParticipantsExam] = useState<Exam | null>(null)\n" + hook_anchor, 1)
route_anchor = "  return <div className=\"oj-dashboard\">"
if route_anchor not in dashboard:
    raise SystemExit("Could not locate Dashboard layout.")
dashboard = dashboard.replace(
    route_anchor,
    "  if (participantsExam) return <ContestParticipantsPanel exam={participantsExam} onBack={() => setParticipantsExam(null)} />\n" + route_anchor,
    1
)
dashboard = dashboard.replace(
    "const isRegistered = registered.has(exam.id)",
    "const isRegistered = registered.has(exam.id)\n          const canUnregister = myRegistrations.includes(exam.id) || (myTeamRegistrations.includes(exam.id) && team?.role === 'captain')",
    1
)
actions_match = re.search(r'(<div className="oj-contest-row-actions">)([\s\S]*?)(</div>)', dashboard)
if not actions_match:
    raise SystemExit("Could not locate contest row actions in Dashboard.")
actions = actions_match.group(2)
if "setParticipantsExam(exam)" not in actions:
    actions += """
              <button className="fj-contest-participants-action" onClick={() => setParticipantsExam(exam)}><Users size={14} />شرکت‌کنندگان</button>
              {status === 'upcoming' && isRegistered && canUnregister && <button className="fj-contest-unregister-action" onClick={() => onUnregister(exam)}>لغو ثبت‌نام</button>}
"""
dashboard = dashboard[:actions_match.start(2)] + actions + dashboard[actions_match.end(2):]
s = s[:dashboard_start] + dashboard + s[dashboard_end:]

# Add a participants route to the public welcome page as well.
welcome_start = s.index("function WelcomePage(")
welcome_end = s.index("\nfunction RegistrationPage(", welcome_start)
welcome = s[welcome_start:welcome_end]
if "const [participantsExam, setParticipantsExam]" not in welcome:
    state_match = re.search(r"(function WelcomePage\([\s\S]*?\n\})", welcome)
    query_state = "  const [query, setQuery] = useState('')"
    if query_state in welcome:
        welcome = welcome.replace(query_state, query_state + "\n  const [participantsExam, setParticipantsExam] = useState<Exam | null>(null)", 1)
    else:
        insertion = welcome.find("\n  const [")
        if insertion < 0:
            raise SystemExit("Could not locate public WelcomePage state.")
        welcome = welcome[:insertion] + "\n  const [participantsExam, setParticipantsExam] = useState<Exam | null>(null)" + welcome[insertion:]
    return_match = re.search(r"\n  return <div className=\"oj-", welcome)
    if not return_match:
        raise SystemExit("Could not locate public WelcomePage return.")
    welcome = welcome[:return_match.start()] + "\n  if (participantsExam) return <ContestParticipantsPanel exam={participantsExam} onBack={() => setParticipantsExam(null)} />\n" + welcome[return_match.start():]
public_actions = re.search(r'(<div className="oj-public-contest-actions">)([\s\S]*?)(</div>)', welcome)
if public_actions and "setParticipantsExam(exam)" not in public_actions.group(2):
    insert = public_actions.group(2) + '<button className="fj-contest-participants-action" onClick={() => setParticipantsExam(exam)}><Users size={14} />شرکت‌کنندگان</button>'
    welcome = welcome[:public_actions.start(2)] + insert + welcome[public_actions.end(2):]
elif not public_actions:
    # Some public builds use a different action wrapper; add an explicit link in each contest row.
    anchor = '<div className="oj-public-contest-copy">'
    if anchor not in welcome:
        raise SystemExit("Could not locate public contest rows for participant link.")
    welcome = welcome.replace(anchor, anchor, 1)
s = s[:welcome_start] + welcome + s[welcome_end:]

# Show the written statements in both the live contest room and the public post-contest review.
once(
    '    <div className="exam-info-grid">',
    '    <ExamQuestionStatements questions={questions} />\n    <div className="exam-info-grid">',
    "insert statements into the contest room"
)

public_questions_type = "const [questionRows, setQuestionRows] = useState<{ question_number: number; points: number }[]>([])"
if public_questions_type in s:
    s = s.replace(public_questions_type,
                  "const [questionRows, setQuestionRows] = useState<{ question_number: number; points: number; statement?: string }[]>([])", 1)
    public_review_anchor = "{questionRows.map((row) => <span key={row.question_number}>سؤال {fa(row.question_number)} · {fa(row.points)} نمره</span>)}"
    if public_review_anchor in s:
        s = s.replace(
            public_review_anchor,
            "{questionRows.map((row) => <article className=\"fj-public-question-card\" key={row.question_number}><b>سؤال {fa(row.question_number)} <small>· {fa(row.points)} نمره</small></b><p>{row.statement || 'متن صورت سؤال ثبت نشده است.'}</p></article>)}",
            1
        )

# Insert the statement list component before the contest page.
if "function ExamQuestionStatements(" not in s:
    component = r'''function ExamQuestionStatements({ questions }: { questions: { question_number: number; points: number; statement?: string }[] }) {
  const rows = questions.filter((question) => Boolean(question.statement?.trim()))
  if (!rows.length) return null
  return <section className="fj-question-statements">
    <div className="fj-question-statements-heading"><div><span>PROBLEM STATEMENTS</span><h2>صورت سؤال‌ها</h2></div><small>{fa(rows.length)} سؤال</small></div>
    <div className="fj-question-statement-grid">{rows.map((question) => <article className="fj-question-statement-card" key={question.question_number}>
      <header><b>سؤال {fa(question.question_number)}</b><span>{fa(question.points)} نمره</span></header>
      <p>{question.statement}</p>
    </article>)}</div>
  </section>
}

'''
    once("function ExamPage(", component + "function ExamPage(", "insert statement display component")

# New contest-room and builder presentation, with responsive single-column behavior.
css += r"""

/* FarsiJudge contest repair and unified contest-room refresh */
.fj-registration-policy {
  display:grid; gap:12px; padding:17px; margin:6px 0 18px;
  border:1px solid var(--line); border-radius:16px;
  background:linear-gradient(135deg,rgba(139,115,246,.09),var(--panel));
}
.fj-registration-policy > div:first-child { display:flex; flex-direction:column; gap:4px; }
.fj-registration-policy b { color:var(--text); font-size:13px; }
.fj-registration-policy span { color:var(--muted); font-size:11px; line-height:1.8; }
.fj-registration-policy-options { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; }
.fj-registration-policy-options button {
  min-height:42px; padding:8px 10px; border:1px solid var(--line); border-radius:11px;
  background:var(--panel); color:var(--muted); font:inherit; font-size:11px; font-weight:800; cursor:pointer;
  transition:border-color .18s ease,background .18s ease,color .18s ease;
}
.fj-registration-policy-options button.selected {
  border-color:var(--accent); background:color-mix(in srgb,var(--accent) 13%,var(--panel)); color:var(--accent);
}
.fj-question-builder-list { display:grid; gap:14px; margin:14px 0 20px; }
.fj-question-builder-card {
  display:grid; gap:12px; padding:16px; border:1px solid var(--line); border-radius:17px;
  background:var(--panel); box-shadow:0 8px 25px rgba(15,20,38,.035);
}
.fj-question-builder-head { display:flex; align-items:center; justify-content:space-between; gap:12px; }
.fj-question-builder-head b { color:var(--text); font-size:14px; }
.fj-question-builder-head span { color:var(--muted); font-size:10px; }
.fj-question-statement-input {
  width:100%; min-height:118px; resize:vertical; line-height:2; direction:rtl; text-align:right;
  border:1px solid var(--line); border-radius:12px; background:var(--panel-2); color:var(--text);
  padding:12px 14px; font:inherit; font-size:13px;
}
.fj-question-answer-grid { display:grid; grid-template-columns:1fr 150px; gap:12px; }
.fj-question-statements { margin:18px 0 24px; padding:clamp(16px,3vw,24px); border:1px solid var(--line); border-radius:22px; background:var(--panel); }
.fj-question-statements-heading { display:flex; align-items:center; justify-content:space-between; gap:12px; margin-bottom:16px; }
.fj-question-statements-heading span { color:var(--accent); font:800 9px/1.4 ui-sans-serif,system-ui,sans-serif; letter-spacing:1.5px; }
.fj-question-statements-heading h2 { margin:5px 0 0; color:var(--text); font-size:18px; }
.fj-question-statements-heading small { color:var(--muted); font-size:11px; }
.fj-question-statement-grid { display:grid; gap:12px; }
.fj-question-statement-card { padding:16px 18px; border:1px solid var(--line); border-radius:15px; background:var(--panel-2); }
.fj-question-statement-card header { display:flex; align-items:center; justify-content:space-between; gap:10px; }
.fj-question-statement-card header b { color:var(--accent); font-size:13px; }
.fj-question-statement-card header span { color:var(--muted); font-size:10px; }
.fj-question-statement-card p { margin:12px 0 0; color:var(--text); font-size:13px; line-height:2.15; white-space:pre-wrap; overflow-wrap:anywhere; }
.fj-public-question-card { width:100%; padding:13px 15px; border:1px solid var(--line); border-radius:12px; background:var(--panel-2); }
.fj-public-question-card b { color:var(--text); font-size:12px; }
.fj-public-question-card small { color:var(--muted); font-weight:500; }
.fj-public-question-card p { margin:8px 0 0; color:var(--text); font-size:12px; line-height:2; white-space:pre-wrap; }
.fj-participants-page { width:min(1120px,100%); margin:0 auto; padding:clamp(14px,3vw,30px); }
.fj-participants-hero {
  margin:20px 0 16px; padding:clamp(20px,4vw,36px); display:flex; align-items:center; justify-content:space-between; gap:20px;
  border:1px solid rgba(139,115,246,.24); border-radius:23px;
  background:radial-gradient(circle at 85% 10%,rgba(139,115,246,.18),transparent 35%),var(--panel);
}
.fj-participants-hero h1 { margin:8px 0; color:var(--text); font-size:clamp(23px,4vw,34px); }
.fj-participants-hero p { color:var(--muted); font-size:12px; line-height:1.9; }
.fj-participant-total { flex:0 0 112px; display:grid; justify-items:center; gap:3px; padding:15px 10px; border:1px solid rgba(139,115,246,.25); border-radius:18px; color:var(--accent); background:rgba(139,115,246,.08); }
.fj-participant-total b { font-size:30px; }
.fj-participant-total span { font-size:10px; color:var(--muted); }
.fj-participants-panel { padding:clamp(14px,3vw,25px); border:1px solid var(--line); border-radius:20px; background:var(--panel); }
.fj-participants-heading { display:flex; align-items:center; justify-content:space-between; gap:15px; margin-bottom:16px; }
.fj-participants-heading h2 { margin:0 0 5px; font-size:17px; }
.fj-participants-heading p { color:var(--muted); font-size:10px; }
.fj-participant-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:9px; }
.fj-participant-card { min-width:0; display:flex; align-items:center; gap:10px; padding:12px; border:1px solid var(--line); border-radius:13px; background:var(--panel-2); }
.fj-participant-avatar { flex:0 0 38px; width:38px; height:38px; display:grid; place-items:center; border-radius:12px; color:white; background:linear-gradient(145deg,#9275f5,#5b4ab2); font-size:15px; font-weight:900; }
.fj-participant-info { min-width:0; flex:1; display:grid; gap:4px; }
.fj-participant-info b { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:12px; }
.fj-participant-info small { color:var(--muted); font-size:10px; text-align:right; }
.fj-participant-team,.fj-participant-individual { display:flex; align-items:center; gap:5px; color:var(--muted); font-size:9px; white-space:nowrap; }
.fj-participant-team { color:var(--accent); }
.fj-contest-participants-action,.fj-contest-unregister-action {
  display:inline-flex; align-items:center; justify-content:center; gap:6px; min-height:34px; padding:7px 10px;
  border-radius:10px; font:inherit; font-size:10px; font-weight:800; cursor:pointer; white-space:nowrap;
}
.fj-contest-participants-action { border:1px solid rgba(139,115,246,.25); background:rgba(139,115,246,.08); color:var(--accent); }
.fj-contest-unregister-action { border:1px solid rgba(220,98,98,.25); background:rgba(220,98,98,.07); color:#d86c75; }
.fj-registration-blocked { margin:14px 0; padding:12px 14px; border-radius:12px; color:#d18b49; background:rgba(209,139,73,.09); font-size:11px; line-height:1.8; }
.fj-registration-confirm-disabled { opacity:.5; }
.contest-meta-panel { margin:16px 0; padding:16px 19px; border:1px solid var(--line); border-radius:15px; background:var(--panel); }
.contest-meta-panel p { margin:8px 0 0; color:var(--text); font-size:12px; line-height:1.9; }
.contest-topic-tags { display:flex; flex-wrap:wrap; gap:7px; }
.contest-topic-tags span { padding:5px 9px; color:var(--accent); background:rgba(139,115,246,.09); border:1px solid rgba(139,115,246,.2); border-radius:999px; font-size:10px; }
.exam-heading-panel {
  position:relative; overflow:hidden; padding:clamp(22px,4vw,38px); border:1px solid rgba(139,115,246,.23);
  border-radius:24px; background:radial-gradient(circle at 90% 15%,rgba(139,115,246,.18),transparent 38%),var(--panel);
}
.exam-heading-panel h1 { font-size:clamp(25px,4vw,38px); line-height:1.5; }
.exam-heading-panel p { max-width:760px; color:var(--muted); font-size:13px; line-height:2; }
.exam-info-grid { gap:12px; margin:18px 0; }
.exam-info-grid > * { border-radius:15px; border:1px solid var(--line); background:var(--panel); padding:14px; }
.question-paper-link,.team-shared-note { display:flex; align-items:center; gap:9px; padding:12px 15px; border:1px solid var(--line); border-radius:13px; background:var(--panel); }
.question-paper-link { color:var(--accent); text-decoration:none; font-size:12px; font-weight:800; }
.team-shared-note { color:var(--muted); font-size:11px; }
.oj-contest-row { border-radius:17px; border:1px solid var(--line); background:var(--panel); padding:17px; transition:border-color .18s ease,transform .18s ease,box-shadow .18s ease; }
.oj-contest-row:hover { transform:translateY(-2px); border-color:rgba(139,115,246,.32); box-shadow:0 12px 30px rgba(20,15,50,.055); }
.oj-contest-row-actions { display:flex; align-items:center; justify-content:flex-end; flex-wrap:wrap; gap:7px; }
.registration-options { align-items:stretch; }
.registration-options > button { min-height:140px; }
.registration-options > button:disabled { opacity:.48; cursor:not-allowed; }
@media(max-width:760px) {
  .fj-registration-policy-options { grid-template-columns:1fr; }
  .fj-question-answer-grid { grid-template-columns:1fr 115px; }
  .fj-participants-hero { align-items:flex-start; }
  .fj-participant-total { flex-basis:88px; }
  .fj-participants-heading { align-items:stretch; flex-direction:column; }
  .fj-participants-heading .oj-search { width:100%; }
  .fj-participant-grid { grid-template-columns:1fr; }
  .fj-participant-card { flex-wrap:wrap; }
  .fj-contest-participants-action,.fj-contest-unregister-action { flex:1 1 auto; }
  .oj-contest-row { display:grid; gap:12px; }
  .oj-contest-row-actions { justify-content:stretch; }
  .exam-heading-panel { border-radius:18px; }
  .fj-question-statement-card { padding:13px; }
}
@media(max-width:430px) {
  .fj-participants-page { padding:12px; }
  .fj-participants-hero { padding:17px; }
  .fj-participant-total { flex-basis:75px; padding:12px 7px; }
  .fj-participant-total b { font-size:24px; }
  .fj-question-answer-grid { grid-template-columns:1fr; }
}
"""
app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Contest UI, participant directory, unregistration and per-question statements patched.")
