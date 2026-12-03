#!/usr/bin/env python3
from pathlib import Path

path = Path("farsijudge/src/App.tsx")
s = path.read_text(encoding="utf-8")
lines = s.splitlines()

def show(label, start, end):
    print(f"\\n===== {label} (lines {start+1}-{min(end,len(lines))}) =====")
    for i in range(max(0,start), min(end, len(lines))):
        print(f"{i+1}: {lines[i]}")

def find(needle, label, before=0, after=0):
    for i,line in enumerate(lines):
        if needle in line:
            show(label, max(0,i-before), min(len(lines),i+after))
            return
    print(f"\\n===== {label}: NOT FOUND =====")

find("function ExamPage(", "ExamPage", 0, 170)
find("function ExamQuestionStatements(", "ExamQuestionStatements", 0, 60)
find("function AdminPage(", "AdminPage", 0, 115)
find("question-admin-heading", "Question editor", 12, 32)
find("fj-question-builder-list", "Question builder list", 4, 25)
for term in ("type AdminQuestion", "type Question", "const [answerValues", "const loadExamForEdit"):
    find(term, term, 5, 28)
print(f"\\nAPP_SOURCE_LINES={len(lines)}")
