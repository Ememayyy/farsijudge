from pathlib import Path
import re

app_path = Path("src/App.tsx")
s = app_path.read_text(encoding="utf-8")

# The former Dashboard navigation item was relabelled as «مسابقات» when the
# Dashboard page was removed. Remove that stale destination from the shared
# top navigation; the real Contests destination remains.
patterns = [
    r"\s*\{\s*page:\s*'dashboard'\s*,\s*label:\s*'[^']*'\s*,\s*icon:\s*<LayoutDashboard\s+size=\{18\}\s*/>\s*,\s*protected:\s*true\s*\},?",
    r"\s*<button className=\{page === 'dashboard' \? 'nav-item selected' : 'nav-item'\} onClick=\{\(\) => setPage\('dashboard'\)\}><LayoutDashboard size=\{18\} \/>[^<]*<\/button>",
]
for pattern in patterns:
    s = re.sub(pattern, "", s)

# Remove any leftover dashboard-only navigation link with a different label/layout.
s = re.sub(
    r"\s*<button[^>]*onClick=\{\(\)\s*=>\s*setPage\('dashboard'\)\}[^>]*>[\s\S]*?<\/button>",
    "",
    s,
)

if re.search(r"\{\s*page:\s*'dashboard'\s*,\s*label:", s):
    raise SystemExit("A stale Dashboard entry remains in the navigation item list.")
if re.search(r"onClick=\{\(\)\s*=>\s*setPage\('dashboard'\)\}", s):
    raise SystemExit("A stale Dashboard side-navigation button remains.")

app_path.write_text(s, encoding="utf-8")
print("Removed the stale right-side مسابقات navigation item (legacy Dashboard destination).")
