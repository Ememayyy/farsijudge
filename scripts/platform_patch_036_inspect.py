#!/usr/bin/env python3
"""Temporary source inspection for the contest workspace redesign."""
from pathlib import Path
import re

app_path = Path(__file__).resolve().parents[1] / "src" / "App.tsx"
app = app_path.read_text(encoding="utf-8")
terms = [
    "function ProfilePage(", "function ProfileSettings(", "get_public_submission_status",
    "function ProblemSubmission", "function Admin", "function AdminPage",
    "get_exam_submissions_for_manager", "showSubmissionsPage", "fj-admin",
    "GlobalSearch", "global_search", "function TopBar", "function Navigation",
    "function Contest", "ContestWorkspace", "ExamSubmissionWorkspace",
    "function ExamPage", "function ExamReview", "function ExamQuestionWorkspace",
    "submit_exam_numeric_answer", "answer_mode", "is_contest_designer",
    "onEnterContest", "question clarification", "submit_exam",
    "function AppRoot", "function AppLayout", "function MainApp", "function AppShell",
    "const [currentPage", "setCurrentPage", "GlobalSearchBox(", "AdminUsersPage(",
    "AdminPage(", "function MainNavigation", "function UserMenu", "function Dashboard",
    "admin-users", "adminView", "showAdmin", "adminTab", "activeTab", "setActiveTab",
    "currentSection", "selectedSection", "adminMode", "designerMode",
    "onOpenAdminUsers", "onAdminUsers", "isAdmin", "isDesigner", "onEnterContest",
    "const [page", "setPage", "fj-global-search", "fj-global-nav", "header-actions",
]
for term in terms:
    positions = [m.start() for m in re.finditer(re.escape(term), app, re.I)]
    print(f"\\n===== {term}: {len(positions)} matches =====")
    for pos in positions[:6]:
        start, end = max(0, pos-800), min(len(app), pos+2200)
        print(app[start:end].replace("\\n", "\\n"))
        print("---")

# Temporary audit: capture the whole root App block and list all root-level return candidates.
app_start = app.find("export default function App()")
if app_start >= 0:
    app_end = app.find("\\nexport ", app_start + 1)
    if app_end < 0:
        app_end = len(app)
    app_body = app[app_start:app_end]
    print(f"\\n===== APP BLOCK SIZE {len(app_body)} =====\\n")
    for token in ("\\n  return", "\\n    return", "return (", "GlobalSearchBox", "isAdmin", "isDesigner", "setPage("):
        positions = []
        cursor = 0
        while len(positions) < 80:
            position = app_body.find(token, cursor)
            if position < 0:
                break
            positions.append(position)
            cursor = position + len(token)
        print(f"\\n===== TOKEN {token!r}: {positions} =====\\n")
        for position in positions[-12:]:
            print(app_body[max(0, position - 850):position + 1800])
            print("---")
    print("\\n===== APP BLOCK TAIL =====\\n")
    print(app_body[-65000:])
