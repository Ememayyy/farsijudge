#!/usr/bin/env python3
"""Static release checks for Code Axe's built frontend and SQL contracts."""
from __future__ import annotations

import json
import colorsys
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path("farsijudge")
DIST = ROOT / "dist"
APP = ROOT / "src" / "App.tsx"
MIGRATIONS = ROOT / "supabase" / "migrations"
BASE_PATH = os.environ.get("VITE_BASE_PATH", "./")
if not BASE_PATH.endswith("/"):
    BASE_PATH += "/"

errors: list[str] = []
checks = 0


def check(condition: bool, message: str) -> None:
    global checks
    checks += 1
    if not condition:
        errors.append(message)


def has_legacy_purple_colors(source: str) -> bool:
    def is_purple(rgb: tuple[int, int, int]) -> bool:
        red, green, blue = (component / 255 for component in rgb)
        hue, saturation, _ = colorsys.rgb_to_hsv(red, green, blue)
        return 235 <= hue * 360 <= 335 and saturation >= 0.22

    hex_pattern = re.compile(r"(?<![A-Za-z0-9_-])#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})(?![0-9a-fA-F])")
    for match in hex_pattern.finditer(source):
        value = match.group(1)
        if len(value) in (3, 4):
            value = "".join(char * 2 for char in value)
        rgb = tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))
        if is_purple(rgb):
            return True

    rgb_pattern = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})", re.I)
    for match in rgb_pattern.finditer(source):
        if is_purple(tuple(int(match.group(index)) for index in (1, 2, 3))):
            return True

    hsl_pattern = re.compile(r"hsla?\(\s*([\d.]+)(?:deg)?\s*,\s*([\d.]+)%", re.I)
    for match in hsl_pattern.finditer(source):
        hue, saturation = float(match.group(1)) % 360, float(match.group(2))
        if 235 <= hue <= 335 and saturation >= 22:
            return True
    return False


class AssetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        for key in ("src", "href"):
            value = values.get(key)
            if value:
                self.refs.append(value)


def is_external(value: str) -> bool:
    parsed = urlsplit(value)
    return bool(parsed.scheme or parsed.netloc) or value.startswith(("#", "data:", "blob:"))


def check_asset(ref: str, origin: str, base_dir: Path = DIST) -> None:
    value = unquote(urlsplit(ref).path)
    if not value or is_external(ref):
        return
    if value.startswith("/"):
        if not value.startswith(BASE_PATH):
            errors.append(f"{origin}: absolute asset is outside the configured base path: {ref}")
            return
        candidate = DIST / value[len(BASE_PATH):]
    else:
        candidate = base_dir / value
    candidate = candidate.resolve()
    try:
        candidate.relative_to(DIST.resolve())
    except ValueError:
        errors.append(f"{origin}: asset escapes the deployment directory: {ref}")
        return
    check(candidate.is_file(), f"{origin}: referenced file does not exist: {ref} -> {candidate}")


check(DIST.is_dir(), "Build output directory farsijudge/dist is missing.")
index_path = DIST / "index.html"
manifest_path = DIST / "manifest.webmanifest"
check(index_path.is_file(), "Built index.html is missing.")
check(manifest_path.is_file(), "Built manifest.webmanifest is missing.")
check((DIST / "sw.js").is_file(), "Service worker sw.js is missing.")
if (DIST / "sw.js").is_file():
    sw_result = subprocess.run(["node", "--check", str(DIST / "sw.js")], capture_output=True, text=True, check=False)
    check(sw_result.returncode == 0, f"Service worker JavaScript syntax check failed: {sw_result.stderr.strip()}")
check((DIST / "404.html").is_file(), "GitHub Pages SPA fallback 404.html is missing.")

if index_path.is_file():
    html = index_path.read_text(encoding="utf-8")
    parser = AssetParser()
    parser.feed(html)
    for ref in parser.refs:
        check_asset(ref, "index.html")
    check("farsijudge-logo.webp" not in html, "index.html still refers to the missing farsijudge-logo.webp.")
    check("code-axe-favicon.svg" in html, "index.html does not use the versioned Code Axe favicon.")
    check("Code Axe | رقابت، تمرین، پیشرفت" in html, "index.html title is not branded as Code Axe.")
    check("viewport-fit=cover" in html, "The page viewport must support modern mobile safe areas.")
    check('id="code-axe-theme-bootstrap"' in html, "The initial theme must be applied before the first render.")
    check("code-axe-legacy-worker-cleanup" in html, "The one-time legacy service-worker cleanup is missing.")
    check((DIST / "code-axe-favicon.svg").is_file(), "The versioned Code Axe favicon SVG is missing.")
    check("code-axe-root-home-redirect" in html, "The site root does not redirect to the Home page.")
    check("window.history.replaceState" in html and "%BASE_URL%" not in html, "The root-to-home history route base path was not resolved at build time.")
    check("apple-touch-icon.png" in html, "index.html is missing the Code Axe Apple touch icon.")
    check((DIST / "code-axe-app.svg").is_file(), "The Code Axe app-icon SVG is missing.")
    for icon_file in ("code-axe-icon-192.png", "code-axe-icon-512.png", "code-axe-icon-maskable-512.png", "apple-touch-icon.png", "favicon.ico"):
        check((DIST / icon_file).is_file(), f"The Code Axe app icon is missing: {icon_file}.")
    fallback_path = DIST / "404.html"
    if fallback_path.is_file():
        fallback_html = fallback_path.read_text(encoding="utf-8")
        check(fallback_html == html, "404.html must be an exact copy of the built application shell.")
        fallback_parser = AssetParser()
        fallback_parser.feed(fallback_html)
        for ref in fallback_parser.refs:
            check_asset(ref, "404.html")

if manifest_path.is_file():
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for item in manifest.get("icons", []):
            if item.get("src"):
                check_asset(item["src"], "manifest.webmanifest")
        check(manifest.get("name") == "Code Axe", "PWA manifest is not branded as Code Axe.")
        check(any(urlsplit(item.get("src", "")).path.endswith("code-axe-icon-192.png") for item in manifest.get("icons", [])), "PWA manifest is missing the 192px Code Axe icon.")
        check(any(urlsplit(item.get("src", "")).path.endswith("code-axe-icon-maskable-512.png") for item in manifest.get("icons", [])), "PWA manifest is missing the maskable Code Axe icon.")
        check(manifest.get("start_url") in ("./", BASE_PATH, BASE_PATH.rstrip("/")), "PWA start_url is not scoped to the deployed app.")
        check(manifest.get("scope") in ("./", BASE_PATH, BASE_PATH.rstrip("/")), "PWA scope is not scoped to the deployed app.")
    except (json.JSONDecodeError, OSError) as exc:
        errors.append(f"manifest.webmanifest could not be parsed: {exc}")

for css_path in (DIST / "assets").glob("*.css"):
    css = css_path.read_text(encoding="utf-8")
    for match in re.finditer(r"url\(\s*['\"]?([^'\"\)]+)", css):
        check_asset(match.group(1).strip(), css_path.name, css_path.parent)

js_files = sorted((DIST / "assets").glob("*.js"))
check(bool(js_files), "No built JavaScript bundle was found.")
bundle = "\n".join(path.read_text(encoding="utf-8") for path in js_files)
for required in (
    "get_public_exam_leaderboard",
    "get_public_exam_questions",
    "get_public_exam_question_resource",
    "designer_create_exam_with_question_statements",
    "designer_edit_exam_with_question_statements",
    "create_exam_with_question_statements",
    "edit_exam_with_question_statements",
    "set_exam_registration_mode",
    "designer_update_contest_controls",
    "get_my_team_pending_invitation_count",
    "update_my_display_name",
):
    check(required in bundle, f"Built frontend is missing expected RPC contract: {required}")

for js_path in js_files:
    result = subprocess.run(
        ["node", "--check", str(js_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    check(result.returncode == 0, f"JavaScript syntax check failed for {js_path.name}: {result.stderr.strip()}")

if APP.is_file():
    app = APP.read_text(encoding="utf-8")
    for new_ui_contract in (
        "function ProblemManualReviewPage(",
        "function ContentReportButton(",
        "function NotificationsPage(",
        "function ModerationPage(",
        "function ContestOperationsWorkspace(",
        "function ContestClarificationManager(",
        "function ContestClarificationParticipant(",
        "function LiveExamLeaderboard(",
    ):
        check(new_ui_contract in app, f"New problem/community/search UI contract is missing: {new_ui_contract}")
    check(not has_legacy_purple_colors(app), "Legacy purple color values remain in the application markup.")
    full_redesign_css = (ROOT / "src" / "style.css").read_text(encoding="utf-8")
    vite_config = (ROOT / "vite.config.ts").read_text(encoding="utf-8")
    service_worker = (ROOT / "public" / "sw.js").read_text(encoding="utf-8")
    for worker_contract in ("code-axe-shell-v4", "cacheAppShell", "CORE_ASSETS", "request.mode", "request.destination", "cache.match(SHELL_URL)", "response.status === 404", "fetch(SHELL_URL, { cache: 'no-store' })"):
        check(worker_contract in service_worker, f"Offline PWA cache contract is missing: {worker_contract}.")

    index_html_path = ROOT / "index.html"
    check(index_html_path.is_file(), "Application HTML template is missing.")
    if index_html_path.is_file():
        index_html = index_html_path.read_text(encoding="utf-8")
        check("/sw.js?v=20261211b" in index_html, "The service worker registration is not versioned.")
        check("updateViaCache: 'none'" in index_html, "The service worker registration can reuse a stale script cache.")
        check("registration.update()" in index_html, "The application does not explicitly request a service worker update.")
        check("register('./sw.js'" not in index_html, "A duplicate legacy service worker registration remains.")
    for chunk_contract in ("vendor-react", "vendor-supabase", "vendor-icons", "manualChunks"):
        check(chunk_contract in vite_config, f"Production dependency chunking is missing: {chunk_contract}.")
    check("prefers-color-scheme: light" in app and "farsijudge-theme" in app, "First-visit theme selection must respect the operating-system preference and retain explicit user choices.")
    check("fj-skip-link" in app and 'id="main-content"' in app and "tabIndex={-1}" in app, "The main app must provide keyboard skip navigation.")
    check('aria-controls="app-navigation-drawer"' in app and 'id="app-navigation-drawer"' in app and 'aria-label="بخش‌های سامانه"' in app, "Mobile navigation must expose a named, controlled navigation landmark.")
    check("CODE AXE MOBILE ACCESSIBILITY & SAFE AREA PASS" in full_redesign_css and "env(safe-area-inset-top" in full_redesign_css and "env(safe-area-inset-bottom" in full_redesign_css, "The final safe-area and mobile accessibility styles are missing.")
    for home_contract in (".fj-cf-active-panel", ".fj-cf-top-contributors", ".fj-cf-contributor-row", ".fj-cf-live-dot"):
        check(home_contract in full_redesign_css, f"Codeforces-style sidebar panel is missing: {home_contract}.")
    check("function PinnedBlogPostCard(" in app and "sanitizeBlogHtml(post.content_html)" in app
          and "pinnedPost && <PinnedBlogPostCard" in app,
          "Pinned community posts must render their complete sanitized content on home and blog pages.")
    check("window.scrollTo({ top: 0, left: 0, behavior: 'auto' })" in app,
          "Navigating to a new route must reset the viewport to the top.")
    check('className="fj-cf-upcoming-menu"' in app and "setUpcomingOpen(open => !open)" in app
          and 'grid-template-areas:"sidebar feed"' in full_redesign_css
          and 'grid-template-areas:"feed" "sidebar"' in full_redesign_css,
          "Upcoming contests must use a collapsible hamburger control in the opposite desktop sidebar.")
    check("fj-admin-users-summary" in app and "statusFilter" in app
          and "fj-admin-user-more" in app and "fj-admin-user-avatar" in app,
          "The user administration page must use the organized summary, filters and expandable account details.")
    check(not has_legacy_purple_colors(full_redesign_css), "Legacy purple color values remain in the final stylesheet.")
    check("CODE AXE — final palette pass" in full_redesign_css, "The final teal/blue/gold palette override is missing.")
    check(".contest-tag--geometry" in full_redesign_css and "#3478c8" in full_redesign_css, "Geometry topic color was not moved off purple.")
    check(".contest-tag--mathematics" in full_redesign_css and "#168a87" in full_redesign_css, "Mathematics topic color was not moved to the Code Axe palette.")
    check("team.role === 'captain' && members.length + pendingInvitationCount < 3" in app,
          "New team invitations must enforce a three-person total capacity, including the captain.")
    check("از ۳ عضو" in app and "ترکیب قبلی" in app, "The team UI must explain the three-person limit and preserve grandfathered teams.")
    check("members.length > 3" in app, "Legacy four-person teams must remain visibly identifiable instead of being silently truncated.")
    check("team.role === 'captain' && members.length + pendingInvitationCount < 4" not in app,
          "The old four-person invitation limit remains in the UI.")
    check("onSetRole(p.id, 'designer')" in app, "Administrator UI is missing the control to assign designer role.")
    check("طراح مسابقه" in app, "Designer role label is missing from the administrator UI.")
    check("setPage((current) => current === 'auth' ? 'home' : current)" in app,
          "Auth listener must not reset the current route when a session is refreshed.")
    check("setSelectedPublicExam" in app and "page === 'public-questions'" in app and "page === 'leaderboard'" in app,
          "Public review pages must use the top-level route state.")
    check("farsijudge-route" in app and "routeSnapshotReady" in app,
          "Active route and selected contest must survive tab suspension or reload.")
    for route_contract in ("parseAppPath", "currentRouteUrl", "window.addEventListener('popstate', onPopState)", "window.history.pushState", "selectedParticipantsExam", "pendingRoute", "/contests/", "/leaderboard", "/participants", "/questions", "/admin", "/profile", "/team"):
        check(route_contract in app, f"Browser routing is missing route contract: {route_contract}.")
    check("page === 'dashboard' && <Dashboard" not in app and "function Dashboard(" not in app
          and "page === 'contests' && <PublicContestDirectory" in app,
          "The Dashboard component must be fully removed while the contests directory remains.")
    check("if (parts[0] === 'dashboard') return { page: 'contests'" in app
          and "{ page: 'dashboard', label: 'داشبورد'" not in app
          and "onNavigate('dashboard')" not in app
          and "setPage('dashboard')" not in app
          and "return '/dashboard'" not in app,
          "Legacy Dashboard links must redirect to مسابقات without exposing a Dashboard page.")
    check("supabase.auth.signInWithOAuth" not in app and "provider: 'google'" not in app
          and "ادامه با حساب گوگل" not in app,
          "Google OAuth controls must be removed from the sign-in page.")
    check("onParticipants(exam)" in app and "page === 'participants'" in app
          and "fj-contest-participant-count" in app and "participantCounts[exam.id]" in app
          and "fj-contest-arrow-action" in app and "onOpen(exam)" in app,
          "Contest rows must expose a numeric participant link and a direct contest arrow.")
    check("savedSet.has(exam.id)" in app and "onToggleSaved(exam.id)" in app
          and "onAddToCalendar(exam)" in app and "fj-contest-saved-row" in app,
          "Contest rows must support persistent bookmarks, highlighted saved rows and calendar export.")
    contest_directory = app.split("function PublicContestDirectory(", 1)[1].split("\nfunction ", 1)[0] if "function PublicContestDirectory(" in app else ""
    check("لغو ثبت‌نام" in contest_directory and "ثبت‌نام" in contest_directory and "fj-contest-unregister-action" in contest_directory
          and "شرکت‌کنندگان</button>" not in contest_directory,
          "Contest rows must keep register/unregister controls and remove the textual participants action.")
    check("fj-virtual-modal-backdrop" in app and "create_virtual_contest" in app
          and "get_my_virtual_contests" in app and "is_virtual" in app
          and "شبیه‌سازی‌های من" in app,
          "Private virtual contest scheduling and owner-only sessions are missing.")
    for numeric_route_contract in ("contest_number?: number", "contestNumber: number", "exam.contest_number", "Number(item.contest_number)", "contestPath", "page: 'contests', contestNumber: null"):
        check(numeric_route_contract in app, f"Numeric contest routing is missing: {numeric_route_contract}.")
    check("fj-auth-visual" in app and "fj-auth-visual" in full_redesign_css,
          "Large-screen authentication must have its own visual panel.")
    check("oj-countdown-unit" in app and ".oj-countdown-unit" in full_redesign_css,
          "The graphical countdown component or its styles are missing.")
    check("FJ UX FRIENDLY FINISH v1" in full_redesign_css,
          "The final user-friendly interaction layer is missing.")
    check("parts.length === 0 || parts[0] === 'home') return { page: 'home', contestNumber: null, authMode: null, blogSlug: null }" in app,
          "Opening the app root must route to the contest workspace.")

    check("registered={myRegistrations.includes(selectedExam.id) || myTeamRegistrations.includes(selectedExam.id)}" in app and "canRegister={activeExamStatus === 'upcoming'" in app,
          "Contest detail page must expose pre-start registration to users who are not registered.")
    check("parts[0] === 'home'" in app and "parts[0] === 'contests'" in app and "return '/home'" in app,
          "Home and contest directory must be separate, addressable sections.")
    check("function BlogVoteControls(" in app and "vote_blog_post" in app and "upvotes" in app and "downvotes" in app and "my_vote" in app,
          "The مطالب section must include upvote/downvote controls and vote totals.")
    check('className="side-nav"' in app and "nav-group-management" in app and "nav-group-account" in app
          and "مطالب" in app and "مسابقات" in app and "مدیریت کاربران" in app
          and "{ page: 'dashboard', label: 'داشبورد'" not in app
          and "setPage('dashboard')" not in app,
          "The grouped persistent navigation must expose all destinations without a dashboard or global search item.")
    check("parts[0] === 'dashboard'" in app and "return '/contests'" in app and "return '/dashboard'" not in app
          and "parts[0] === 'posts'" in app and "return '/posts'" in app,
          "Legacy Dashboard URLs must redirect to مسابقات and مطالب must keep its own route.")
    check("function BlogHomePage(" in app and "function BlogPostPage(" in app and "function BlogAdminPage(" in app,
          "Public blog home, article page and admin editor are required.")
    check("fontSize" in app and "command('insertHTML'" in app and "blog_post_tags" in app and "get_public_blog_posts" in app,
          "Rich blog formatting, URL images and independent blog tags are required.")
    check("fj-app-section-nav" not in app and "className=\"side-nav\"" in app and all(label in app for label in ("خانه", "مسابقات", "مطالب", "مدیریت کاربران")),
          "The persistent unified navigation must expose all destinations from the top bar and mobile drawer.")
    check("function BlogNavigation(" in app and "function BlogVoteControls(" in app and "vote_blog_post" in app and "upvotes" in app and "downvotes" in app and "my_vote" in app,
          "The مطالب section must include persistent navigation and functional upvote/downvote controls.")
    check("page === 'participants' && selectedParticipantsExam" in app and "fj-review-standalone" in app,
          "Participant and contest review routes must preserve the global navigation.")
    check("parts[0] === 'dashboard'" in app and "return '/contests'" in app and "return '/dashboard'" not in app
          and "parts[0] === 'posts'" in app and "return '/posts'" in app,
          "Legacy Dashboard URLs must redirect to مسابقات and مطالب must keep its own route.")
    check("function AdminUsersPage(" in app and "admin_list_users" in app and "admin_set_user_suspension" in app and "admin_update_user_features" in app and "admin_delete_user" in app,
          "Secure user administration controls are missing.")
    check("document.title = 'Code Axe - ' + section" in app,
          "The browser title must show the current Code Axe section.")
    check("function HomeIntroduction(" in app and "function HomeLandingPage(" in app
          and "fj-cf-attention" in app and "fj-cf-home-columns" in app
          and "fj-cf-find-user-form" in app and "fj-cf-recent-contest-list" in app,
          "The public homepage must use the compact Codeforces-style attention, feed, search and sidebar layout.")
    check("fj-cf-active-panel" in app and "fj-cf-top-contributors" in app
          and "post.upvotes" in app and "post.downvotes" in app
          and "مشارکت‌کنندگان برتر" in app,
          "The homepage live contest and top contributor panels must use real contest and blog vote data.")
    check("fj-cf-attention-body-compact" in app and "مسابقهٔ بعدی کداَکس" in app,
          "The homepage must retain a compact next-contest strip.")
    archive_effect = app.split("const isLoggedIn = Boolean(userId)", 1)[1].split("const selectedStatus", 1)[0] if "const isLoggedIn = Boolean(userId)" in app and "const selectedStatus" in app else ""
    check(bool(re.search(r"if\s*\(\s*!client\s*\|\|\s*!canManageContests\s*\)\s*return", archive_effect))
          and "archive_ended_contest_questions" in archive_effect,
          "Contest-question archival polling must run only for contest managers.")
    contest_directory = app.split("function PublicContestDirectory(", 1)[1].split("\nfunction WelcomePage(", 1)[0] if "function PublicContestDirectory(" in app else ""
    check("در حال برگزاری" in contest_directory and "مسابقه‌های آینده" in contest_directory and "مسابقه‌های برگزارشده" in contest_directory and "oj-filter-tabs" not in contest_directory,
          "Contest list must use three fixed schedule partitions instead of filter tabs.")
    check("<GlobalSearchBox" not in app and "fj-global-search-input" not in app,
          "The always-visible global search must not appear in the app header.")
    check("function ProfileSettings(" in app and "update_my_profile_extras" in app and "window.location.reload()" not in app,
          "Profile editing must use the dedicated settings component and refresh saved profile state without a full reload.")
    check("نمره" not in app,
          "Visible score terminology must use امتیاز rather than نمره.")
    check("نوشتن مطلب جدید" in app
          and "page === 'blog-admin' && isLoggedIn" in app
          and "isAdmin && post.is_published" in app,
          "Community blog publishing must be available to signed-in users, with pin controls limited to admins.")
    for problem_contract in (
        "function ProblemsetPage(",
        "function ProblemDetailPage(",
        "function ProblemEditorPage(",
        "submit_practice_problem_answer",
        "set_problem_private_data",
        "get_problem_editor_private_data",
        "get_my_problem_submissions",
        "page === 'problems'",
        "page === 'problem-detail'",
        "page === 'problem-editor'",
        "submit_problem_file",
    ):
        check(problem_contract in app, f"Problem bank interface is missing: {problem_contract}.")
    check("CODE AXE PROBLEM BANK & PRACTICE ENGINE" in full_redesign_css,
          "The responsive Code Axe problem-bank styles are missing.")
    check("function ProfileSettings(" in app
          and "function ProfilePage(" in app
          and "search_public_profiles" in app
          and "get_public_profile" in app
          and "get_public_profile_contest_history" in app
          and "update_my_profile_extras" in app
          and "profile-avatars" in app
          and "fj-handle-search" in app,
          "Expanded profiles, avatar upload, public profile history and Codeforces-style handle search are required.")
    check("fj-auth-page" in app and ".fj-auth-page" in full_redesign_css,
          "The revised authentication page layout is missing.")
    check("results_release_at,announcement,tags,registration_mode,contest_number,created_at,created_by" in app,
          "Authenticated contest loading must include the numeric public identifier.")

    check("current === 'welcome' || current === 'auth' ? 'home' : current" in app,
          "Session hydration must not overwrite a restored in-app route.")
    check("onReviewQuestions(exam)" in app and "onLeaderboard(exam)" in app,
          "Public review buttons must navigate through the root route callbacks.")
    check("function ContestTagList(" in app and "function getContestTagTone(" in app,
          "Colored contest tag rendering is missing.")
    check("oj-public-contest-row" in app and ".oj-public-contest-row" in (ROOT / "src" / "style.css").read_text(encoding="utf-8"), "Contest directory rows are missing their new layout styling.")
    full_redesign_css = (ROOT / "src" / "style.css").read_text(encoding="utf-8")
    for home_contract in (".fj-cf-attention", ".fj-cf-home-columns", ".fj-cf-find-user", ".fj-cf-recent-contest-list", ".fj-cf-home .fj-global-header", "@media (max-width:760px)"):
        check(home_contract in full_redesign_css, f"Codeforces-style homepage layout is missing: {home_contract}.")
    for layout_contract in (".oj-public-home", ".oj-public-header", ".oj-dashboard", ".oj-contest-row", ".oj-app-shell .sidebar", ".auth-shell", ".oj-app-shell .exam-heading-panel", "@media(max-width:700px)"):
        check(layout_contract in full_redesign_css, f"Full redesign responsive layout is missing: {layout_contract}.")
    for content_contract in ("مسابقه‌ها و تمرین", "فهرست مسابقه‌ها", "مسابقه‌های عمومی", "مسابقهٔ پیش‌رو"):
        check(content_contract in app, f"Full redesign content contract is missing: {content_contract}.")
    mobile_css = full_redesign_css[full_redesign_css.find("FJ MOBILE-FIRST NAVIGATION v3"):]
    check(bool(mobile_css), "Final mobile-first overrides are missing.")
    for mobile_contract in (
        ".oj-app-shell.sidebar-open .sidebar",
        ".oj-app-shell .mobile-signout-button",
        ".oj-app-shell .sidebar-scrim",
        "overflow-y:auto !important",
        "grid-template-columns:minmax(0,1fr) !important",
        "font-size:16px !important",
    ):
        check(mobile_contract in mobile_css, f"Mobile usability contract is missing: {mobile_contract}.")
    check('.oj-app-shell .topbar button:has(svg.lucide-sun)' in mobile_css,
          "The extra theme control in the mobile topbar must be hidden.")
    check('.oj-app-shell .topbar button:has(svg.lucide-moon)' in mobile_css,
          "The extra theme control in the mobile topbar must be hidden for both themes.")
    check('<section className="fj-cf-attention">' in app
          and "مسابقهٔ بعدی کداَکس" in app
          and "آخرین فعالیت‌ها" in app
          and "مسابقه‌های اخیر" in app,
          "The homepage must expose the next contest, community activity feed and recent contests.")
    check("saveStage" in app and "issue?.message" in app and "PGRST202" in app
          and "profile-avatars" in app,
          "Profile save errors must expose the failed step and Supabase diagnostics instead of [object Object].")
    check("mobile-signout-button" in app and "await supabase.auth.signOut()" in app,
          "The mobile app bar must provide a direct sign-out action.")
    check("aria-expanded={sidebarOpen}" in app and "setSidebarOpen((open) => !open)" in app,
          "The mobile drawer toggle must expose and toggle its open state.")
    check("window.addEventListener('keydown', closeOnEscape)" in app,
          "The mobile drawer must be dismissible with Escape.")
    check(full_redesign_css.rfind("FJ MOBILE-FIRST NAVIGATION v3") > full_redesign_css.find("FJ SECOND GENERATION"),
          "Mobile-first overrides must be appended after the desktop layout rules.")
    for visual_contract in (
        "CODE AXE VISUAL SYSTEM",
        ".public-hero h1",
        ".auth-visual-content h1",
        ".dashboard-hero",
        ".redesign-shell .exam-info-grid",
        "@media (prefers-reduced-motion: reduce)",
    ):
        check(visual_contract in (ROOT / "src" / "style.css").read_text(encoding="utf-8"),
              f"Visual refresh contract is missing: {visual_contract}.")
    check("فکر کن. حل کن." in app and "رتبه‌ات را بساز." in app, "The new contest hub headline is missing.")
    check('className="auth-visual"' not in app and 'className="auth-visual-content"' not in app,
          "The repeated authentication marketing panel must be removed from the JSX.")
    check('className="auth-desktop-panel"' not in app,
          "Authentication markup must not contain the rejected decorative desktop panel.")
    check("setAuthMode(authMode === 'login' ? 'register' : 'login')" in app,
          "The redesigned auth form must retain its existing sign-in / sign-up switch.")
    auth_start = full_redesign_css.find("FJ AUTH RESPONSIVE SYSTEM v3")
    auth_css = full_redesign_css[auth_start:] if auth_start >= 0 else ""
    check(auth_start >= 0 and auth_css.count("FJ AUTH RESPONSIVE SYSTEM v3") == 1,
          "Authentication layout must have exactly one consolidated responsive stylesheet.")
    for auth_contract in (
        ".auth-shell > .auth-form-wrap",
        ".auth-shell .mobile-brand",
        "@media (max-width:760px)",
        "@media (min-width:761px)",
        "@media (min-width:761px) and (max-width:1100px)",
        "@media (min-width:1101px)",
        "width:min(100%,880px)",
        "max-width:620px",
        "max-width:660px",
        "font-size:16px",
        "overflow-y:auto",
    ):
        check(auth_contract in auth_css,
              f"Responsive authentication layout contract is missing: {auth_contract}.")
    for obsolete_auth_marker in (
        "FJ AUTH EXPERIENCE v2",
        "FJ AUTH DESKTOP EXPERIENCE v2",
        "FJ AUTH WIDTH EXPERIENCE v1",
        "FJ AUTH FULL-WIDTH EXPERIENCE v1",
    ):
        check(obsolete_auth_marker not in full_redesign_css,
              f"An obsolete layered authentication stylesheet remains: {obsolete_auth_marker}.")

    check("farsijudge-saved-contests" in app and "localStorage.setItem('farsijudge-saved-contests'" in app,
          "Saved contests must persist in browser storage.")
    for saved_contract in (
        "function downloadContestCalendar(exam: Exam): boolean",
        "filter === 'saved'",
        "onToggleSaved",
        "onAddToCalendar",
        "aria-pressed={savedSet.has(exam.id)}",
        "TRIGGER:-PT15M",
        "text/calendar;charset=utf-8",
    ):
        check(saved_contract in app, f"Personal contest tools are missing: {saved_contract}.")
    personal_tools_start = full_redesign_css.find("FJ PERSONAL CONTEST TOOLS v1")
    personal_tools_css = full_redesign_css[personal_tools_start:] if personal_tools_start >= 0 else ""
    check(personal_tools_start >= 0, "Personal contest tools styling is missing.")
    for personal_contract in (
        ".oj-contest-utility-actions",
        ".oj-save-action.is-saved",
        ".oj-calendar-action",
        "grid-template-columns:repeat(5,minmax(0,1fr))",
        "@media (max-width:700px)",
    ):
        check(personal_contract in personal_tools_css,
              f"Personal contest tools styling contract is missing: {personal_contract}.")

    check("contest-tag-preset-list" in app and "انتخاب سریع موضوع" in app,
          "Contest designer is missing quick topic presets.")
    for tag in ("combinatorics", "algorithm", "programming", "graph", "algebra", "geometry"):
        check(f"return '{tag}'" in app, f"Contest tag color mapping is missing: {tag}.")
    check("tagsText={adminTags}" in app and "onTagsText={setAdminTags}" in app,
          "Contest designer form is missing topic tag input.")
    check("tags: normalizedExamTags" in app,
          "Contest topic tags are not persisted on create/edit.")
    check("unregister_from_exam" in app and "لغو ثبت‌نام" in app,
          "Contest dashboard is missing the unregistration action.")
    check("get_contest_participants" in app and "شرکت‌کنندگان" in app,
          "Contest participant directory is missing from the public/dashboard UI.")
    check("activeQuestion.statement" in app and "fj-question-statement" in app,
          "Contest problem statements are not rendered in the live question room.")
    check("status === 'active' && <>" in app and "<ExamQuestionWorkspace" in app,
          "The question list and answer workspace must only render while the contest is active.")
    check("points: '500'" in app and "امتیاز سؤال" in app,
          "New questions must default to 500 points and use the امتیاز label.")
    check("registrationMode={adminRegistrationMode}" in app and "registration_mode" in app,
          "Contest designer is missing its registration policy selector.")

team_migration_path = MIGRATIONS / "009_restore_four_person_teams.sql"
check(team_migration_path.is_file(), "Migration 009 is missing.")
if team_migration_path.is_file():
    team_sql = team_migration_path.read_text(encoding="utf-8")
    check("v_member_count + v_pending_count >= 4" in team_sql,
          "Database invite RPC does not count existing pending invitations.")
    check("v_members + v_pending >= 4" in team_sql,
          "Database invitation trigger does not enforce the four-person capacity.")

contest_numbers_migration = MIGRATIONS / "013_contest_numbers.sql"
check(contest_numbers_migration.is_file(), "Migration 013 numeric contest IDs is missing.")
if contest_numbers_migration.is_file():
    numeric_sql = re.sub(r"\s+", " ", contest_numbers_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create sequence if not exists public.exams_contest_number_seq",
        "add column if not exists contest_number bigint",
        "row_number() over (order by created_at asc nulls first, id asc)",
        "unique (contest_number)",
        "contest_number bigint",
        "e.contest_number",
    ):
        check(required in numeric_sql, f"Migration 013 is missing numeric ID contract: {required}.")


question_access_migration = MIGRATIONS / "014_question_visibility_and_scoring.sql"
check(question_access_migration.is_file(), "Migration 014 question visibility and scoring is missing.")
if question_access_migration.is_file():
    question_access_sql = re.sub(r"\s+", " ", question_access_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "alter column points set default 500",
        "function public.can_view_exam_questions",
        "create policy exam_questions_active_access",
        "as restrictive",
        "create policy exam_questions_active_access_guard",
        "public.exam_registrations",
        "public.exam_team_registrations",
        "pg_catalog.now() >= e.starts_at",
        "pg_catalog.now() < coalesce",
        "revoke select on public.exam_questions from public, anon",
    ):
        check(required in question_access_sql, f"Migration 014 is missing question access contract: {required}.")

blog_migration = MIGRATIONS / "015_blog_system.sql"
check(blog_migration.is_file(), "Migration 015 independent blog system is missing.")
if blog_migration.is_file():
    blog_sql = re.sub(r"\\s+", " ", blog_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create table if not exists public.blog_posts",
        "create table if not exists public.blog_tags",
        "create table if not exists public.blog_post_tags",
        "create or replace function public.get_public_blog_posts()",
        "security definer",
        "public.is_admin()",
        "grant execute on function public.get_public_blog_posts() to anon, authenticated",
        "created_by uuid",
    ):
        check(required in blog_sql, f"Migration 015 is missing blog security contract: {required}.")
    public_function = blog_sql.split("create or replace function public.get_public_blog_posts()", 1)[1]
    public_function = public_function.split("$;", 1)[0]
    check("created_by" not in public_function and "author" not in public_function,
          "Public blog RPC must not expose author identity.")

contest_builder_migration = MIGRATIONS / "012_contest_builder_options.sql"
check(contest_builder_migration.is_file(), "Migration 012 contest builder options is missing.")
if contest_builder_migration.is_file():
    sql = contest_builder_migration.read_text(encoding="utf-8")
    for required in (
        "add column if not exists statement text",
        "add column if not exists registration_mode text",
        "function public.set_exam_registration_mode",
        "function public.enforce_exam_registration_mode",
        "function public.get_public_exam_questions",
        "designer_create_exam_with_question_statements",
        "designer_edit_exam_with_question_statements",
        "create_exam_with_question_statements",
        "edit_exam_with_question_statements",
    ):
        check(required in sql, f"Migration 012 is missing contest-builder contract: {required}.")

question_titles_migration = MIGRATIONS / "021_question_titles.sql"
check(question_titles_migration.is_file(), "Migration 021 question titles is missing.")
if question_titles_migration.is_file():
    question_titles_sql = re.sub(r"\s+", " ", question_titles_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "add column if not exists title text not null default ''",
        "update public.exam_questions",
        "create_exam_with_question_statements",
        "edit_exam_with_question_statements",
        "designer_create_exam_with_question_statements",
        "designer_edit_exam_with_question_statements",
        "returns table(question_number integer, points numeric, title text, statement text)",
    ):
        check(required in question_titles_sql, f"Migration 021 is missing question-title contract: {required}.")

contest_formats_migration = MIGRATIONS / "022_contest_formats_and_submissions.sql"
check(contest_formats_migration.is_file(), "Migration 022 contest formats and submissions is missing.")
if contest_formats_migration.is_file():
    contest_formats_sql = re.sub(r"\\s+", " ", contest_formats_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "add column if not exists answer_mode text not null default 'short_answer'",
        "add column if not exists announcement_url text",
        "add column if not exists question_options jsonb",
        "add column if not exists submission_limit integer",
        "create table if not exists public.exam_submissions",
        "function public.submit_exam_numeric_answer",
        "function public.get_my_exam_submissions",
        "function public.get_exam_submissions_for_manager",
        "case when s.verdict = 'accepted' then k.correct_answer else null end",
        "function public.set_exam_answer_mode",
        "function public.set_exam_question_delivery_settings",
        "create function public.get_public_contests()",
        "announcement_url text",
        "from public.exam_attempts a",
        "order by s.submitted_at desc, s.submission_number desc",
    ):
        check(required in contest_formats_sql, f"Migration 022 is missing contest/submission contract: {required}.")

question_title_patch = ROOT / "scripts" / "platform_patch_question_titles.py"
check(question_title_patch.is_file(), "The question-title and participant workspace patch is missing.")
if question_title_patch.is_file():
    patch_sql = question_title_patch.read_text(encoding="utf-8")
    for required in (
        "fj-question-list-page",
        "fj-question-detail-layout",
        "fj-question-title-input",
        "ExamQuestionWorkspace",
        "title: (q.title || '').trim()",
    ):
        check(required in patch_sql, f"The question-title patch is missing required UI behavior: {required}.")

contest_workflow_patch = ROOT / "scripts" / "platform_patch_contest_workflow.py"
check(contest_workflow_patch.is_file(), "The contest workflow UI patch is missing.")
if contest_workflow_patch.is_file():
    contest_workflow_source = contest_workflow_patch.read_text(encoding="utf-8")
    for required in (
        "fj-admin-contest-overview",
        "fj-admin-live-workspace",
        "fj-contest-format-box",
        "fj-submission-page",
        "fj-submissions-table",
        "submit_exam_numeric_answer",
        "get_my_exam_submissions",
        "get_exam_submissions_for_manager",
        "set_exam_answer_mode",
        "set_exam_question_delivery_settings",
        "showSubmissionsPage",
    ):
        check(required in contest_workflow_source, f"The contest workflow patch is missing: {required}.")

built_assets = ROOT / "farsijudge" / "dist" / "assets"
if built_assets.is_dir():
    built_scripts = list(built_assets.glob("*.js"))
    bundle = "\n".join(asset.read_text(encoding="utf-8", errors="replace") for asset in built_scripts)
    for required in (
        "fj-question-list-page",
        "fj-question-detail-layout",
        "fj-question-title-input",
        "fj-admin-contest-overview",
        "fj-admin-publication-toggle",
        "fj-virtual-delete-action",
        "fj-new-post-badge",
        "fj-cf-post-list",
        "fj-admin-live-workspace",
        "fj-contest-format-box",
        "fj-contest-announcement-title",
        "fj-submission-page",
        "fj-submissions-table",
        "submit_exam_numeric_answer",
        "get_my_exam_submissions",
        "get_exam_submissions_for_manager",
    ):
        check(required in bundle, f"The built frontend is missing contest workflow UI: {required}.")

migration_path = MIGRATIONS / "010_public_review_leaderboard_designers.sql"
check(migration_path.is_file(), "Migration 010 is missing from the built source tree.")
problem_engine_path = MIGRATIONS / "011_problem_engine_foundation.sql"
check(problem_engine_path.is_file(), "Migration 011 problem engine foundation is missing.")
if problem_engine_path.is_file():
    sql = problem_engine_path.read_text(encoding="utf-8")
    for required in (
        "create table if not exists public.problems",
        "create table if not exists public.problem_tags",
        "create table if not exists public.problem_tag_links",
        "create table if not exists public.exam_problems",
        "create table if not exists public.problem_submissions",
        "create table if not exists public.problem_private_data",
        "create table if not exists public.problem_manual_grades",
        "public.update_my_profile_details",
        "contest_type text",
        "rating_mode text",
        "allow_virtual boolean",
    ):
        check(required in sql, f"Migration 011 is missing required problem/profile schema contract: {required}.")
    check("revoke all on public.problems" in sql and "public.problem_private_data" in sql,
          "Migration 011 must keep answer keys and judge configuration inaccessible to browser roles.")
    check("grant select on public.problem_assets, public.problem_submissions to authenticated" in sql,
          "Migration 011 is missing owner-scoped submission and asset read grants.")

if migration_path.is_file():
    sql = migration_path.read_text(encoding="utf-8")
    start = sql.lower().find("create or replace function public.get_public_exam_leaderboard(")
    end = sql.find("$$;", start)
    check(start >= 0 and end > start, "Could not locate the public leaderboard SQL function.")
    if start >= 0 and end > start:
        declaration = sql[start:end]
        header = declaration[:declaration.lower().find("as $$")]
        check(bool(re.search(r"\bvolatile\b", header, re.I)),
              "get_public_exam_leaderboard must be VOLATILE because it finalizes scores.")
        check(not bool(re.search(r"\bstable\b", header, re.I)),
              "get_public_exam_leaderboard is incorrectly marked STABLE.")
        check("rank bigint" in header and "position bigint" not in header,
              "Leaderboard output column must be rank, not reserved word position.")
        check("perform public.finalize_exam_internal(p_exam_id)" in declaration,
              "Leaderboard no longer finalizes scores on access.")
    check("function public.designer_update_contest_controls" in sql,
          "Migration 010 is missing owner-scoped designer contest controls.")
    check("function public.get_my_team_pending_invitation_count" in sql,
          "Migration 010 is missing the secure team pending-invitation count RPC.")

blog_votes_migration = MIGRATIONS / "018_blog_post_votes.sql"
check(blog_votes_migration.is_file(), "Migration 018 secure post voting is missing.")
if blog_votes_migration.is_file():
    vote_sql = re.sub(r"\\s+", " ", blog_votes_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create table if not exists public.blog_post_votes",
        "primary key (post_id, user_id)",
        "create or replace function public.vote_blog_post",
        "p_vote not in (-1, 0, 1)",
        "p.is_published = true",
        "on conflict (post_id, user_id)",
        "drop function if exists public.get_public_blog_posts()",
        "upvotes integer",
        "downvotes integer",
        "my_vote smallint",
        "grant execute on function public.vote_blog_post(uuid, smallint) to authenticated",
        "grant execute on function public.get_public_blog_posts() to anon, authenticated",
        "revoke all on public.blog_post_votes from public, anon, authenticated",
    ):
        check(required in vote_sql, f"Migration 018 is missing voting contract: {required}.")

profile_history_migration = MIGRATIONS / "025_community_profiles_and_team_history.sql"
check(profile_history_migration.is_file(), "Migration 025 public profiles and durable team history is missing.")
if profile_history_migration.is_file():
    profile_sql = re.sub(r"\s+", " ", profile_history_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "add column if not exists headline text",
        "add column if not exists profile_visibility boolean not null default true",
        "create policy profile_avatars_public_read",
        "create or replace function public.update_my_profile_extras",
        "create table if not exists public.team_registration_members",
        "create trigger exam_team_registration_snapshot",
        "create trigger exam_team_registration_snapshot_delete",
        "create or replace function public.search_public_profiles",
        "create or replace function public.get_public_profile",
        "create or replace function public.get_public_profile_contest_history",
        "create or replace function public.get_contest_participant_counts()",
        "create or replace function public.get_contest_participants(p_exam_id uuid)",
        "grant execute on function public.search_public_profiles(text, integer) to anon, authenticated",
        "grant execute on function public.get_public_profile(text) to anon, authenticated",
        "grant execute on function public.get_public_profile_contest_history(text) to anon, authenticated",
    ):
        check(required in profile_sql, f"Migration 025 is missing profile/history contract: {required}.")

community_blog_migration = MIGRATIONS / "024_community_blog_comments_and_pinning.sql"
check(community_blog_migration.is_file(), "Migration 024 community blog features is missing.")
if community_blog_migration.is_file():
    community_sql = re.sub(r"\\s+", " ", community_blog_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create policy blog_posts_insert_owner",
        "create policy blog_posts_update_owner_or_admin",
        "create policy blog_posts_delete_owner_or_admin",
        "create or replace function public.ensure_blog_tag",
        "add column if not exists is_pinned boolean not null default false",
        "create trigger blog_posts_guard_pin_changes",
        "create or replace function public.admin_set_blog_post_pin",
        "create table if not exists public.blog_comments",
        "create policy blog_comments_read_published",
        "create policy blog_comments_insert_authenticated",
        "create or replace function public.get_public_blog_comments",
        "create function public.get_public_blog_posts()",
        "comments_count integer",
        "author_username text",
        "grant execute on function public.get_public_blog_comments(uuid) to anon, authenticated",
        "grant execute on function public.get_public_blog_posts() to anon, authenticated",
    ):
        check(required in community_sql, f"Migration 024 is missing community-blog contract: {required}.")

team_management_migration = MIGRATIONS / "019_team_management.sql"
check(team_management_migration.is_file(), "Migration 019 captain team management is missing.")
if team_management_migration.is_file():
    team_sql = re.sub(r"\\s+", " ", team_management_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "add column if not exists disbanded_at timestamptz",
        "create or replace function public.remove_team_member(p_user_id uuid)",
        "create or replace function public.dissolve_team()",
        "tm.role = 'captain'",
        "status = 'cancelled'",
        "delete from public.team_members",
        "set disbanded_at = pg_catalog.now()",
        "grant execute on function public.remove_team_member(uuid) to authenticated",
        "grant execute on function public.dissolve_team() to authenticated",
    ):
        check(required in team_sql, f"Migration 019 is missing team-management contract: {required}.")

virtual_migration = MIGRATIONS / "020_virtual_contests.sql"
check(virtual_migration.is_file(), "Migration 020 private virtual contests is missing.")
if virtual_migration.is_file():
    virtual_sql = re.sub(r"\\s+", " ", virtual_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "add column if not exists is_virtual boolean not null default false",
        "add column if not exists virtual_owner_id uuid",
        "add column if not exists source_exam_id uuid",
        "create table if not exists public.virtual_contest_sessions",
        "create or replace function public.create_virtual_contest(",
        "create or replace function public.get_my_virtual_contests()",
        "insert into public.exam_questions",
        "insert into public.exam_answer_keys",
        "insert into public.exam_registrations",
        "rating_mode",
        "as restrictive",
        "virtual_owner_id = (select auth.uid())",
        "e.is_virtual is false",
        "grant execute on function public.create_virtual_contest(uuid, timestamptz) to authenticated",
        "grant execute on function public.get_my_virtual_contests() to authenticated",
        "create or replace function public.get_public_exam_leaderboard(p_exam_id uuid)",
    ):
        check(required in virtual_sql, f"Migration 020 is missing virtual-contest isolation contract: {required}.")

team_limit_migration = MIGRATIONS / "026_three_person_teams.sql"
check(team_limit_migration.is_file(), "Migration 026 three-person team enforcement is missing.")
if team_limit_migration.is_file():
    team_sql = re.sub(r"\s+", " ", team_limit_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "add column if not exists legacy_capacity_exception boolean not null default false",
        "where status = 'pending' and legacy_capacity_exception is false",
        "if v_count >= 3 then",
        "if v_member_count >= 3 and not coalesce(v_legacy_capacity_exception, false) then",
        "if v_member_count + v_pending_count >= 3 then",
        "if v_members + v_pending >= 3 then",
        "create trigger team_member_limit",
        "execute function public.enforce_team_member_limit()",
        "legacy_capacity_exception",
    ):
        check(required in team_sql, f"Migration 026 is missing three-person team safety contract: {required}.")

problem_practice_migration = MIGRATIONS / "027_problem_bank_practice.sql"
check(problem_practice_migration.is_file(), "Migration 027 secure problem practice is missing.")
if problem_practice_migration.is_file():
    problem_sql = re.sub(r"\s+", " ", problem_practice_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "add column if not exists options jsonb not null default '[]'::jsonb",
        "create or replace function public.set_problem_private_data(",
        "create or replace function public.get_problem_editor_private_data(",
        "create or replace function public.submit_practice_problem_answer(",
        "create or replace function public.get_my_problem_submissions(",
        "security definer",
        "set search_path = ''",
        "revoke all on function public.submit_practice_problem_answer(uuid, text, jsonb) from public, anon",
        "grant execute on function public.submit_practice_problem_answer(uuid, text, jsonb) to authenticated",
        "expected_answer is null",
        "never return expected_answer to the browser",
        "pg_advisory_xact_lock",
        "v_recent_count >= 15",
        "v_daily_count >= 80",
        "ارسال کد، خروجی یا فایل تا زمان راه‌اندازی judge امن فعال نیست.",
    ):
        check(required in problem_sql, f"Migration 027 is missing a problem-practice security contract: {required}.")

problem_workflows_migration = MIGRATIONS / "028_problem_workflows.sql"
check(problem_workflows_migration.is_file(), "Migration 028 problem taxonomy and manual review is missing.")
if problem_workflows_migration.is_file():
    workflow_sql = re.sub(r"\\s+", " ", problem_workflows_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create table if not exists public.problem_manual_grade_events",
        "create table if not exists public.problem_bookmarks",
        "create or replace function public.get_problem_review_queue(",
        "create or replace function public.grade_problem_submission(",
        "v_problem.created_by is distinct from v_uid",
        "security definer",
        "set search_path = ''",
        "grant execute on function public.grade_problem_submission(uuid, numeric, text, boolean) to authenticated",
    ):
        check(required in workflow_sql, f"Migration 028 is missing a manual-review/bookmark contract: {required}.")

social_moderation_migration = MIGRATIONS / "029_social_notifications_moderation.sql"
check(social_moderation_migration.is_file(), "Migration 029 community notifications and moderation is missing.")
if social_moderation_migration.is_file():
    social_sql = re.sub(r"\\s+", " ", social_moderation_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create table if not exists public.profile_follows (",
        "create or replace function public.get_profile_follow_stats(p_username text)",
        "create table if not exists public.user_notifications (",
        "create or replace function public.toggle_profile_follow(p_username text, p_following boolean)",
        "create table if not exists public.content_reports (",
        "create or replace function public.submit_content_report(",
        "create or replace function public.admin_get_content_reports(",
        "create or replace function public.admin_apply_moderation_action(",
        "create table if not exists public.moderation_action_events (",
        "grant execute on function public.admin_apply_moderation_action(uuid, text, text) to authenticated",
    ):
        check(required in social_sql, f"Migration 029 is missing a community safety contract: {required}.")

global_search_migration = MIGRATIONS / "030_global_search.sql"
check(global_search_migration.is_file(), "Migration 030 privacy-safe global search is missing.")
if global_search_migration.is_file():
    search_sql = re.sub(r"\\s+", " ", global_search_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create or replace function public.global_search(p_query text, p_limit integer default 12)",
        "security definer",
        "set search_path = ''",
        "revoke all on function public.global_search(text, integer) from public",
        "grant execute on function public.global_search(text, integer) to anon, authenticated",
        "p.profile_visibility is true",
        "p.status = 'published' and p.visibility = 'public'",
        "p.is_published is true",
    ):
        check(required in search_sql, f"Migration 030 is missing a public-only search contract: {required}.")

delete_virtual_migration = MIGRATIONS / "023_virtual_contest_deletion.sql"
check(delete_virtual_migration.is_file(), "Migration 023 virtual contest deletion is missing.")
if delete_virtual_migration.is_file():
    deletion_sql = re.sub(r"\\s+", " ", delete_virtual_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create or replace function public.delete_my_virtual_contest(",
        "e.is_virtual is true",
        "e.virtual_owner_id = v_uid",
        "v.user_id = v_uid",
        "grant execute on function public.delete_my_virtual_contest(uuid) to authenticated",
    ):
        check(required in deletion_sql, f"Migration 023 is missing owner-only deletion contract: {required}.")

archive_questions_migration = MIGRATIONS / "031_contest_question_bank_archive.sql"
check(archive_questions_migration.is_file(), "Migration 031 contest question archiving is missing.")
if archive_questions_migration.is_file():
    archive_sql = re.sub(r"\s+", " ", archive_questions_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create or replace function public.archive_ended_contest_questions()",
        "problems_legacy_exam_question_uidx",
        "'source_exam_id'",
        "'source_exam_title'",
        "'source_question_number'",
        "grant execute on function public.archive_ended_contest_questions() to authenticated",
        "public.is_contest_designer()",
        "pg_advisory_xact_lock",
    ):
        check(required in archive_sql, f"Migration 031 is missing a contest-question archive contract: {required}.")

archive_guard_migration = MIGRATIONS / "032_contest_archive_and_answer_mode_fix.sql"
check(archive_guard_migration.is_file(), "Migration 032 contest archive timing and format fix is missing.")
if archive_guard_migration.is_file():
    archive_guard_sql = re.sub(r"\\s+", " ", archive_guard_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create or replace function public.problem_source_contest_has_ended",
        "create policy problems_source_contest_ended_read",
        "as restrictive",
        "e.starts_at <= pg_catalog.now()",
        "answer_mode text",
        "coalesce(e.answer_mode, 'short_answer')",
    ):
        check(required in archive_guard_sql, f"Migration 032 is missing its archive visibility/contest format contract: {required}.")

profile_submissions_migration = MIGRATIONS / "033_profiles_submissions_status_notifications.sql"
check(profile_submissions_migration.is_file(), "Migration 033 profile activity and private submission features are missing.")
if profile_submissions_migration.is_file():
    profile_submission_sql = re.sub(r"\s+", " ", profile_submissions_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "values ( 'problem-submissions', 'problem-submissions', false",
        "create policy problem_submissions_read_owner_or_setter",
        "s.user_id = (select auth.uid())",
        "p.created_by = (select auth.uid())",
        "create or replace function public.get_public_profile_problem_stats",
        "create or replace function public.get_public_profile_tag_stats",
        "create or replace function public.get_public_profile_activity",
        "create or replace function public.submit_problem_file",
        "create or replace function public.get_my_problem_submission_detail",
        "create or replace function public.get_public_submission_status",
        "create or replace function public.get_problem_submission_file",
        "create or replace function public.notify_problem_submission_created",
        "create or replace function public.notify_problem_submission_graded",
    ):
        check(required in profile_submission_sql, f"Migration 033 is missing a profile/submission privacy contract: {required}.")

# Parse every SQL migration with PostgreSQL's grammar parser in CI.
contest_workspace_migration = MIGRATIONS / "034_contest_workspace_qna_live_status.sql"
check(contest_workspace_migration.is_file(), "Migration 034 contest workspace and Q&A support is missing.")
if contest_workspace_migration.is_file():
    workspace_sql = re.sub(r"\s+", " ", contest_workspace_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create table if not exists public.exam_clarifications",
        "create or replace function public.ask_exam_clarification",
        "create or replace function public.get_my_exam_clarifications",
        "create or replace function public.get_exam_clarifications_for_manager",
        "create or replace function public.answer_exam_clarification",
        "create or replace function public.get_live_exam_leaderboard",
        "create function public.get_my_problem_submissions",
        "create or replace function public.get_my_problem_submission_detail",
        "create function public.get_public_submission_status",
        "create function public.get_public_problem_submission",
        "problem_submissions",
        "exam_submissions",
        "storage_path is not null and s.status = 'needs_review'",
    ):
        check(required in workspace_sql, f"Migration 034 is missing a contest workspace privacy/history contract: {required}.")

# Migration 035 removes the ambiguous PL/pgSQL OUT variable from the grading upsert.
grading_fix_migration = MIGRATIONS / "035_fix_problem_submission_grading.sql"
check(grading_fix_migration.is_file(), "Migration 035 manual grading ambiguity fix is missing.")
if grading_fix_migration.is_file():
    grading_fix_sql = re.sub(r"\\s+", " ", grading_fix_migration.read_text(encoding="utf-8")).lower()
    for required in (
        "create or replace function public.grade_problem_submission(",
        "update public.problem_manual_grades as mg",
        "where mg.submission_id = v_submission.id",
        "grant execute on function public.grade_problem_submission(uuid, numeric, text, boolean) to authenticated",
    ):
        check(required in grading_fix_sql, f"Migration 035 is missing a grading fix contract: {required}.")
    check("on conflict (submission_id)" not in grading_fix_sql,
          "Migration 035 still contains an ambiguous submission_id conflict target.")

try:
    from pglast import parse_sql
except ImportError:
    if os.environ.get("REQUIRE_PGLAST") == "1":
        errors.append("pglast is required for SQL syntax checks but is not installed.")
else:
    for number in range(2, 35):
        matches = sorted(MIGRATIONS.glob(f"{number:03d}_*.sql"))
        check(len(matches) == 1, f"Expected exactly one migration numbered {number:03d}.")
        if matches:
            try:
                parse_sql(matches[0].read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"PostgreSQL syntax parse failed for {matches[0].name}: {exc}")

browser_smoke_path = Path("scripts/browser_smoke.py")
check(browser_smoke_path.is_file(), "Responsive Chromium browser test is missing.")
if browser_smoke_path.is_file():
    browser_smoke = browser_smoke_path.read_text(encoding="utf-8")
    for browser_contract in (
        "viewports = (360, 375, 390, 430, 768, 1024, 1280, 1440, 1920)",
        'routes = ("home", "contests", "problems", "posts", "login", "status", "submissions")',
        "horizontal page overflow",
        ".fj-global-mobile-drawer",
        "mobile navigation button",
        'service_workers="allow"',
        "offline_context.set_offline(True)",
        "offline_navigation_status",
        'for route in ("status", "submissions"):',
        "Service Worker deep-link check",
        "javascriptCached",
        "stylesheetCached",
    ):
        check(browser_contract in browser_smoke, f"Responsive browser coverage is missing: {browser_contract}.")

if errors:
    print(f"FAILED: {len(errors)} issue(s) across {checks} checks")
    for item in errors:
        print(f" - {item}")
    sys.exit(1)

print(f"PASS: {checks} release checks completed.")
