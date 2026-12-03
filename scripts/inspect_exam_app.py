#!/usr/bin/env python3
from pathlib import Path
import re

path = Path("farsijudge/src/App.tsx")
s = path.read_text(encoding="utf-8")
lines = s.splitlines()

def show(label, start, end):
    print(f"\\n===== {label} (lines {start+1}-{end}) =====")
    for i in range(start, min(end, len(lines))):
        print(f"{i+1}: {lines[i]}")

def find(pattern, label, before=0, after=0):
    m = re.search(pattern, s)
    if not m:
        print(f"\\n===== {label}: NOT FOUND =====")
        return
    start = s.count("\\n", 0, m.start())
    end = s.count("\\n", 0, m.end())
    show(label, max(0, start-before), min(len(lines), end+after))

find(r"function ExamPage\\(", "ExamPage", 0, 170)
find(r"function ExamQuestionStatements\\(", "ExamQuestionStatements", 0, 60)
find(r"function AdminPage\\(", "AdminPage", 0, 115)
for term in ("type AdminQuestion", "type Question", "const [answerValues", "const loadExamForEdit"):
    pos = s.find(term)
    if pos >= 0:
        row = s.count("\\n", 0, pos)
        show(term, max(0,row-5), min(len(lines),row+28))
print(f"\\nAPP_SOURCE_LINES={len(lines)}")
