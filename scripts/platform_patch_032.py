#!/usr/bin/env python3
"""Restrict ended-contest archive polling to resolved contest managers."""
from pathlib import Path

app_path = Path(__file__).resolve().parents[1] / "src" / "App.tsx"
app = app_path.read_text(encoding="utf-8")

old_guard = """const client = supabase
    if (!client || !isLoggedIn) return
    let alive = true
    let running = false
    const archiveEndedQuestions"""
new_guard = """const client = supabase
    if (!client || !canManageContests) return
    let alive = true
    let running = false
    const archiveEndedQuestions"""
if app.count(old_guard) == 1:
    app = app.replace(old_guard, new_guard, 1)
elif app.count(new_guard) != 1:
    raise SystemExit("Expected exactly one contest archive access guard")

old_effect = "return () => { alive = false; window.clearInterval(timer) }\n  }, [isLoggedIn])"
new_effect = "return () => { alive = false; window.clearInterval(timer) }\n  }, [canManageContests])"
if app.count(old_effect) == 1:
    app = app.replace(old_effect, new_effect, 1)
elif app.count(new_effect) != 1:
    raise SystemExit("Expected exactly one contest archive polling effect")

app_path.write_text(app, encoding="utf-8")
print("Contest archive polling is restricted to contest managers.")
