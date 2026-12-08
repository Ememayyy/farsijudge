#!/usr/bin/env python3
"""Align fallback archive polling with the resolved manager role."""
from pathlib import Path

app_path = Path(__file__).resolve().parents[1] / "src" / "App.tsx"
app = app_path.read_text(encoding="utf-8")

old = "return () => { alive = false; window.clearInterval(timer) }\n  }, [isLoggedIn])"
new = "return () => { alive = false; window.clearInterval(timer) }\n  }, [canManageContests])"

if app.count(old) == 1:
    app = app.replace(old, new, 1)
elif app.count(new) != 1:
    raise SystemExit("Expected exactly one contest archive polling effect")

app_path.write_text(app, encoding="utf-8")
print("Contest archive polling now follows the authenticated manager role.")
