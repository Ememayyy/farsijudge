#!/usr/bin/env python3
"""Fix SPA navigation fallback and inspect submission/grading source contracts."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
sw_path = root / "public" / "sw.js"
app_path = root / "src" / "App.tsx"
migration_path = root / "supabase" / "migrations" / "028_problem_workflows.sql"

if not sw_path.is_file():
    raise SystemExit(f"Service worker is missing: {sw_path}")

sw = sw_path.read_text(encoding="utf-8")
old = """        const response = await fetch(request);
        if (response.ok && response.type === 'basic') await cache.put(SHELL_URL, response.clone());
        return response;"""
new = """        const response = await fetch(request);
        if (response.ok && response.type === 'basic') {
          await cache.put(SHELL_URL, response.clone());
          return response;
        }
        // GitHub Pages serves the SPA shell through 404.html for deep links.
        // Convert that route response into the cached/root app shell instead of
        // returning a 404 document that can leave the React app unavailable.
        if (response.status === 404) {
          try {
            const shell = await fetch(SHELL_URL, { cache: 'no-store' });
            if (shell.ok && shell.type === 'basic') {
              await cache.put(SHELL_URL, shell.clone());
              return shell;
            }
          } catch { /* Use the cached shell when the root cannot be reached. */ }
          const cached = await cache.match(SHELL_URL);
          if (cached) return cached;
        }
        return response;"""
if old in sw:
    sw = sw.replace(old, new, 1)
    sw_path.write_text(sw, encoding="utf-8")
    print("PATCH 038: fixed SPA 404 navigation fallback in public/sw.js")
elif "Convert that route response into the cached/root app shell" not in sw:
    raise SystemExit("Service worker navigation response anchor not found.")
else:
    print("PATCH 038: service worker fallback already present.")

# The next source excerpts are intentionally emitted into the CI log so the
# ambiguous grading SQL can be corrected against the exact generated schema.
if app_path.is_file():
    app = app_path.read_text(encoding="utf-8")
    for needle in ("get_my_problem_submission_detail", "get_public_problem_submission", "grade_problem_submission"):
        pos = app.find(needle)
        print(f"\n--- PATCH 038 SOURCE PROBE: {needle} at {pos} ---")
        if pos >= 0:
            print(app[max(0, pos - 1800):pos + 5600])
else:
    raise SystemExit(f"Generated App.tsx is missing: {app_path}")

if migration_path.is_file():
    sql = migration_path.read_text(encoding="utf-8")
    match = re.search(
        r"create\\s+or\\s+replace\\s+function\\s+public\\.grade_problem_submission\\s*\\(.*?\\$\\$\\s*;",
        sql, re.IGNORECASE | re.DOTALL
    )
    print("\n--- PATCH 038 GRADING SQL PROBE ---")
    print(match.group(0) if match else "grade_problem_submission function not found in migration 028.")
else:
    print(f"Migration source not found at {migration_path}")
