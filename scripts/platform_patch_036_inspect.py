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

# Temporary audit: print the root JSX by using a literal search to avoid regex escaping.
app_start = app.find("export default function App()")
if app_start >= 0:
    app_tail = app[app_start:]
    pos = app_tail.rfind("\\n  return (")
    if pos < 0:
        pos = app_tail.rfind("\\n  return <")
    print("\\n===== APP ROOT RETURN JSX =====\\n")
    print(app_tail[pos:pos + 28000] if pos >= 0 else app_tail[-28000:])
