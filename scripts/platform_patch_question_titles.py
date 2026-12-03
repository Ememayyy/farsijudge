#!/usr/bin/env python3
"""Add Codeforces-style titled question navigation to legacy exams."""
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

# Titles are optional in drafts but persisted for every saved question.
for type_name in ("Question", "AdminQuestion"):
    match = re.search(r"(?:type|interface)\s+" + type_name + r"\s*(?:=\s*)?\{([\s\S]*?)\}", s)
    if not match:
        raise SystemExit(f"{type_name} type was not found.")
    body = match.group(1)
    if "title?:" not in body:
        s = s[:match.start(1)] + body + "\n  title?: string\n" + s[match.end(1):]

# Select and restore titles alongside each question statement.
once(
    "client.from('exam_questions').select('id,exam_id,question_number,points,statement')",
    "client.from('exam_questions').select('id,exam_id,question_number,points,title,statement')",
    "participant question title query",
)
once(
    "supabase.from('exam_questions').select('question_number,points,statement')",
    "supabase.from('exam_questions').select('question_number,points,title,statement')",
    "designer question title query",
)
once(
    "points: String(row.points),\n      statement: row.statement || '',\n    })))",
    "points: String(row.points),\n      title: row.title || '',\n      statement: row.statement || '',\n    })))",
    "restore saved question titles",
)

# Send titles through the same secured create/edit RPCs as the existing answer key.
payload_old = "statement: (q.statement || '').trim(), correct_answer: normalizeNumber(q.answer)"
payload_new = "title: (q.title || '').trim(), statement: (q.statement || '').trim(), correct_answer: normalizeNumber(q.answer)"
if s.count(payload_old) != 2:
    raise SystemExit(f"Expected two secured create/edit question payloads; found {s.count(payload_old)}.")
s = s.replace(payload_old, payload_new)

# Add a title field to every question in the admin/designer form.
title_anchor = '<label className="field-label">متن صورت سؤال'
title_input = """<label className="field-label">عنوان سؤال
              <input className="fj-question-title-input" aria-label={'عنوان سؤال ' + (i + 1)} value={q.title || ''} onChange={(e) => onQuestionChange(i, 'title', e.target.value)} placeholder={'مثلاً سؤال ' + (i + 1)} maxLength={100} />
            </label>
            <label className="field-label">متن صورت سؤال"""
once(title_anchor, title_input, "designer question title input")

# Replace the all-at-once statement preview with an interactive single-question workspace.
component_start = s.find("function ExamQuestionStatements(")
component_end = s.find("function ExamPage(", component_start)
if component_start < 0 or component_end < 0:
    raise SystemExit("Could not locate the existing question statement component and ExamPage.")

component = r'''function ExamQuestionWorkspace({ questions, answers, saving, onAnswer }: {
  questions: Question[]
  answers: Record<number, string>
  saving: boolean
  onAnswer: (questionNumber: number, value: string) => void
}) {
  const [selectedQuestionNumber, setSelectedQuestionNumber] = useState<number | null>(null)
  const examId = questions[0]?.exam_id
  useEffect(() => setSelectedQuestionNumber(null), [examId])

  const answered = (question: Question) => {
    const value = answers[question.question_number] || ''
    return value.trim().length > 0 && validNumber(value)
  }
  const questionTitle = (question: Question) => question.title?.trim() || 'سؤال ' + fa(question.question_number)
  const answeredCount = questions.filter(answered).length
  const activeIndex = questions.findIndex((question) => question.question_number === selectedQuestionNumber)
  const activeQuestion = activeIndex >= 0 ? questions[activeIndex] : null

  if (!questions.length) {
    return <div className="empty-state"><div className="spinner" /><b>در حال دریافت فهرست سؤال‌ها...</b></div>
  }

  const questionButton = (question: Question, compact = false) => (
    <button
      type="button"
      key={question.id}
      className={'fj-question-list-row' + (selectedQuestionNumber === question.question_number ? ' active' : '') + (answered(question) ? ' answered' : '') + (compact ? ' compact' : '')}
      onClick={() => setSelectedQuestionNumber(question.question_number)}
    >
      <span className="fj-question-list-number">{fa(question.question_number)}</span>
      <span className="fj-question-list-copy">
        <b>{questionTitle(question)}</b>
        <small>{fa(question.points)} امتیاز</small>
      </span>
      <span className="fj-question-list-state">{answered(question) ? 'پاسخ‌داده‌شده' : 'بی‌پاسخ'}</span>
    </button>
  )

  if (!activeQuestion) {
    return <section className="fj-question-area fj-question-list-page">
      <header className="fj-question-area-header">
        <div><span className="eyebrow">فهرست مسئله‌ها</span><h2>سؤال‌های مسابقه</h2><p>برای مشاهدهٔ صورت سؤال و ثبت پاسخ، عنوان آن را انتخاب کنید.</p></div>
        <div className="fj-question-progress"><b>{fa(answeredCount)} / {fa(questions.length)}</b><span>پاسخ ثبت‌شده</span></div>
      </header>
      <div className="fj-question-title-list">{questions.map((question) => questionButton(question))}</div>
    </section>
  }

  const goToOffset = (offset: number) => {
    const next = questions[activeIndex + offset]
    if (next) setSelectedQuestionNumber(next.question_number)
  }

  return <section className="fj-question-area fj-question-detail-layout">
    <aside className="fj-question-navigation">
      <header><div><b>سؤال‌های مسابقه</b><small>{fa(answeredCount)} از {fa(questions.length)} پاسخ داده شده</small></div>
        <button type="button" className="fj-question-back-list" onClick={() => setSelectedQuestionNumber(null)}>فهرست کامل</button>
      </header>
      <div className="fj-question-navigation-list">{questions.map((question) => questionButton(question, true))}</div>
    </aside>
    <article className="fj-question-detail">
      <div className="fj-question-detail-top">
        <button type="button" className="fj-question-back-list" onClick={() => setSelectedQuestionNumber(null)}>← فهرست سؤال‌ها</button>
        <span>سؤال {fa(activeIndex + 1)} از {fa(questions.length)}</span>
        <span className="fj-question-points">{fa(activeQuestion.points)} امتیاز</span>
      </div>
      <h2>{questionTitle(activeQuestion)}</h2>
      <div className="fj-question-statement">
        {activeQuestion.statement?.trim() || 'صورت سؤال برای این مورد ثبت نشده است.'}
      </div>
      <label className="fj-question-answer-field">
        <span>پاسخ نهایی</span>
        <input
          type="text"
          inputMode="decimal"
          dir="ltr"
          autoComplete="off"
          value={answers[activeQuestion.question_number] ?? ''}
          onChange={(event) => onAnswer(activeQuestion.question_number, event.target.value)}
          placeholder="پاسخ عددی را وارد کنید"
        />
      </label>
      <div className="fj-question-save-state">
        {saving ? <><span className="saving-dot" />در حال ذخیره پاسخ...</> : answered(activeQuestion) ? 'پاسخ شما به‌صورت خودکار ذخیره شده است.' : 'پس از وارد کردن پاسخ، ذخیره‌سازی خودکار انجام می‌شود.'}
      </div>
      <footer className="fj-question-detail-footer">
        <button type="button" className="button soft" disabled={activeIndex <= 0} onClick={() => goToOffset(-1)}>سؤال قبلی</button>
        <button type="button" className="button primary" disabled={activeIndex >= questions.length - 1} onClick={() => goToOffset(1)}>سؤال بعدی</button>
      </footer>
    </article>
  </section>
}

'''
s = s[:component_start] + component + s[component_end:]

once(
    "{status === 'active' && <ExamQuestionStatements questions={questions} />}",
    "",
    "remove old question preview",
)

answer_start = s.find('<div className="question-intro"><div><h2>پاسخ‌نامه</h2>')
answer_end = s.find('<div className="exam-footnote">', answer_start)
if answer_start < 0 or answer_end < 0:
    raise SystemExit("Could not locate the old answer grid in ExamPage.")
s = s[:answer_start] + '<ExamQuestionWorkspace questions={questions} answers={answers} saving={saving} onAnswer={onAnswer} />\n      ' + s[answer_end:]

css += r"""

/* Codeforces-style problem list and single-question workspace */
.fj-question-title-input {
  width:100%; min-height:44px; direction:rtl; text-align:right;
  border:1px solid var(--line); border-radius:12px; background:var(--panel-2);
  color:var(--text); padding:10px 13px; font:inherit; font-size:13px;
}
.fj-question-area {
  margin:18px 0 24px; border:1px solid var(--line); border-radius:20px;
  overflow:hidden; background:var(--panel); min-width:0;
}
.fj-question-area-header {
  display:flex; align-items:center; justify-content:space-between; gap:18px;
  padding:clamp(16px,3vw,24px); border-bottom:1px solid var(--line);
}
.fj-question-area-header h2 { margin:5px 0; color:var(--text); font-size:19px; }
.fj-question-area-header p { color:var(--muted); font-size:11px; line-height:1.9; }
.fj-question-progress {
  flex:0 0 auto; display:grid; gap:4px; justify-items:center; min-width:92px;
  padding:11px 14px; border:1px solid var(--line); border-radius:14px; background:var(--panel-2);
}
.fj-question-progress b { color:var(--accent); font-size:18px; direction:ltr; }
.fj-question-progress span { color:var(--muted); font-size:9px; }
.fj-question-title-list { display:grid; gap:0; }
.fj-question-list-row {
  width:100%; display:flex; align-items:center; gap:12px; min-width:0;
  padding:14px 18px; border:0; border-bottom:1px solid var(--line);
  background:transparent; color:var(--text); text-align:right; font:inherit; cursor:pointer;
  transition:background .15s ease;
}
.fj-question-list-row:last-child { border-bottom:0; }
.fj-question-list-row:hover,.fj-question-list-row.active { background:color-mix(in srgb,var(--accent) 8%,var(--panel)); }
.fj-question-list-row.active { box-shadow:inset -3px 0 0 var(--accent); }
.fj-question-list-number {
  flex:0 0 38px; width:38px; height:38px; display:grid; place-items:center;
  border:1px solid var(--line); border-radius:11px; color:var(--muted);
  background:var(--panel-2); font-size:12px; font-weight:850;
}
.fj-question-list-row.answered .fj-question-list-number {
  border-color:color-mix(in srgb,#22a06b 45%,var(--line)); color:#22a06b;
  background:color-mix(in srgb,#22a06b 10%,var(--panel));
}
.fj-question-list-copy { display:grid; gap:4px; flex:1; min-width:0; }
.fj-question-list-copy b { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:13px; }
.fj-question-list-copy small { color:var(--muted); font-size:10px; }
.fj-question-list-state { flex:0 0 auto; color:var(--muted); font-size:10px; }
.fj-question-list-row.answered .fj-question-list-state { color:#22a06b; }
.fj-question-detail-layout { display:grid; grid-template-columns:minmax(210px,280px) minmax(0,1fr); direction:rtl; }
.fj-question-navigation { min-width:0; border-left:1px solid var(--line); background:var(--panel-2); }
.fj-question-navigation > header {
  display:flex; align-items:center; justify-content:space-between; gap:9px;
  padding:15px; border-bottom:1px solid var(--line);
}
.fj-question-navigation > header > div { display:grid; gap:4px; }
.fj-question-navigation > header b { color:var(--text); font-size:12px; }
.fj-question-navigation > header small { color:var(--muted); font-size:9px; }
.fj-question-back-list {
  border:0; border-radius:9px; padding:7px 10px; background:color-mix(in srgb,var(--accent) 9%,var(--panel));
  color:var(--accent); font:inherit; font-size:10px; font-weight:800; cursor:pointer;
}
.fj-question-navigation-list { display:grid; max-height:650px; overflow:auto; }
.fj-question-list-row.compact { padding:11px 12px; gap:8px; }
.fj-question-list-row.compact .fj-question-list-number { flex-basis:31px; width:31px; height:31px; font-size:10px; }
.fj-question-list-row.compact .fj-question-list-copy b { font-size:11px; }
.fj-question-list-row.compact .fj-question-list-copy small { font-size:9px; }
.fj-question-list-row.compact .fj-question-list-state { display:none; }
.fj-question-detail { min-width:0; padding:clamp(16px,3vw,28px); }
.fj-question-detail-top { display:flex; flex-wrap:wrap; align-items:center; gap:10px; color:var(--muted); font-size:10px; }
.fj-question-points {
  margin-right:auto; border:1px solid var(--line); border-radius:8px;
  padding:5px 9px; color:var(--accent); background:var(--panel-2);
}
.fj-question-detail h2 { margin:20px 0 14px; color:var(--text); font-size:clamp(18px,3vw,23px); line-height:1.7; }
.fj-question-statement {
  min-height:160px; padding:clamp(15px,2.6vw,23px); border:1px solid var(--line);
  border-radius:14px; background:var(--panel-2); color:var(--text);
  font-size:13px; line-height:2.2; white-space:pre-wrap; overflow-wrap:anywhere;
}
.fj-question-answer-field { display:grid; gap:8px; margin-top:22px; }
.fj-question-answer-field > span { color:var(--text); font-size:12px; font-weight:800; }
.fj-question-answer-field input {
  width:100%; min-height:48px; border:1px solid var(--line); border-radius:12px;
  background:var(--panel); color:var(--text); padding:10px 14px; font:inherit; font-size:16px;
}
.fj-question-answer-field input:focus,.fj-question-title-input:focus,.fj-question-statement-input:focus {
  outline:2px solid color-mix(in srgb,var(--accent) 28%,transparent); border-color:var(--accent);
}
.fj-question-save-state { min-height:26px; display:flex; align-items:center; gap:7px; margin-top:10px; color:var(--muted); font-size:10px; }
.fj-question-save-state .saving-dot { width:7px; height:7px; border-radius:50%; background:var(--accent); animation:pulse 1s infinite; }
.fj-question-detail-footer { display:flex; align-items:center; justify-content:space-between; gap:10px; margin-top:20px; padding-top:16px; border-top:1px solid var(--line); }
.fj-question-detail-footer button:disabled { opacity:.4; cursor:not-allowed; }
@media (max-width:760px) {
  .fj-question-detail-layout { grid-template-columns:minmax(0,1fr); }
  .fj-question-navigation { border-left:0; border-bottom:1px solid var(--line); }
  .fj-question-navigation-list { grid-template-columns:repeat(2,minmax(0,1fr)); max-height:250px; overflow:auto; }
  .fj-question-list-row.compact { border-bottom:1px solid var(--line); }
  .fj-question-navigation > header { position:sticky; top:0; z-index:2; background:var(--panel-2); }
}
@media (max-width:480px) {
  .fj-question-area-header { align-items:flex-start; }
  .fj-question-progress { min-width:72px; padding:9px; }
  .fj-question-list-row { padding:11px 12px; gap:9px; }
  .fj-question-list-state { font-size:9px; }
  .fj-question-navigation-list { grid-template-columns:minmax(0,1fr); max-height:220px; }
  .fj-question-detail { padding:15px; }
}
"""
app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Question-title editor and Codeforces-style question workspace installed.")
