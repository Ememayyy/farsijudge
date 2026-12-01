#!/usr/bin/env python3
"""Final contest visibility, scoring, typography and public-ID fixes."""
from pathlib import Path
import re

app_path = Path("src/App.tsx")
css_path = Path("src/style.css")
app = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

def once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    return source.replace(old, new, 1)

# The earlier contest-builder patch adds registration_mode to this SELECT.
# The route patch used an older anchor and therefore never selected contest_number.
app = once(
    app,
    "results_release_at,announcement,tags,registration_mode,created_at,created_by",
    "results_release_at,announcement,tags,registration_mode,contest_number,created_at,created_by",
    "authenticated contest list numeric ID SELECT"
)

# Keep the statement renderer hidden outside the active contest window.
app = once(
    app,
    "    <ExamQuestionStatements questions={questions} />",
    "    {status === 'active' && <ExamQuestionStatements questions={questions} />}",
    "gate live statements on active contest status"
)

# The public-facing term for each problem's score is "امتیاز".
for old, new in [
    ("نمره سؤال", "امتیاز سؤال"),
    ("نمرهٔ هر سؤال", "امتیاز هر سؤال"),
    ("نمره هر سؤال", "امتیاز هر سؤال"),
    ("نمره آن را وارد کنید", "امتیاز آن را وارد کنید"),
    ("نمره مثبت", "امتیاز مثبت"),
    ("label className=\"field-label\">نمره", "label className=\"field-label\">امتیاز"),
    ("{fa(row.points)} نمره", "{fa(row.points)} امتیاز"),
    ("{fa(question.points)} نمره", "{fa(question.points)} امتیاز"),
]:
    app = app.replace(old, new)

# Update only literal defaults on question objects, preserving already-saved scores.
question_objects = re.compile(r"\{[^{}]*\banswer\s*:[^{}]*\}", re.S)
updated_defaults = 0

def set_question_default(match: re.Match[str]) -> str:
    global updated_defaults
    obj = match.group(0)
    changed, count = re.subn(
        r"(\bpoints\s*:\s*['\"])\d+(?:\.\d+)?(['\"])",
        r"\g<1>500\2",
        obj,
    )
    updated_defaults += count
    return changed

app = question_objects.sub(set_question_default, app)
if updated_defaults < 1:
    raise SystemExit("No default question points were found to change to 500.")

# Use the site's Persian-friendly typeface for timer digits instead of forcing
# a Latin monospace font that renders Persian numerals poorly.
css = once(
    css,
    "color:var(--text); font:900 20px/1.1 ui-monospace,SFMono-Regular,Consolas,monospace;\n  font-variant-numeric:tabular-nums; letter-spacing:-.7px;",
    "color:var(--text); font-family:inherit; font-size:20px; font-weight:900; line-height:1.2;\n  font-variant-numeric:tabular-nums; letter-spacing:0;",
    "countdown Persian font"
)

app_path.write_text(app, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print(f"Applied final contest fixes; updated {updated_defaults} question-point defaults.")
