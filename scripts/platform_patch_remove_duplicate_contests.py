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

# The old Dashboard item is relabelled and redirected to contests by an earlier
# patch. Remove that duplicate by its distinctive grid icon; keep the trophy item.
s, _ = re.subn(
    r"\s*\{\s*page:\s*'contests'\s*,\s*label:\s*'مسابقات'\s*,\s*icon:\s*<LayoutDashboard\s+size=\{18\}\s*/>\s*,\s*protected:\s*true\s*\},?",
    "",
    s,
)
s, _ = re.subn(
    r"\s*\{\s*page:\s*'contests'\s*,\s*label:\s*'مسابقات'\s*,\s*icon:\s*<LayoutDashboard\s+size=\{18\}\s*/>\s*\},?",
    "",
    s,
)
if "label: 'مسابقات', icon: <LayoutDashboard size={18} />" in s:
    raise SystemExit("The duplicate grid-icon مسابقات navigation item remains.")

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
