#!/usr/bin/env python3
"""Load contest format fields from Supabase instead of silently defaulting to short answer."""
from pathlib import Path

app_path = Path(__file__).resolve().parents[1] / "src" / "App.tsx"
app = app_path.read_text(encoding="utf-8")

replacements = [
    (
        'id,title,description,starts_at,duration_minutes,is_published,end_at_override,allow_late_registration,registration_closes_at,results_release_at,announcement,tags,registration_mode,contest_number,created_at,created_by,is_virtual',
        'id,title,description,starts_at,duration_minutes,is_published,answer_mode,announcement_url,end_at_override,allow_late_registration,registration_closes_at,results_release_at,announcement,tags,registration_mode,contest_number,created_at,created_by,is_virtual',
    ),
    (
        'id,title,description,starts_at,duration_minutes,is_published,created_at,created_by,end_at_override',
        'id,title,description,starts_at,duration_minutes,is_published,answer_mode,announcement_url,created_at,created_by,end_at_override',
    ),
    (
        'id,title,description,starts_at,duration_minutes,is_published,end_at_override,allow_late_registration,registration_closes_at,results_release_at,announcement,tags,contest_number,created_at',
        'id,title,description,starts_at,duration_minutes,is_published,answer_mode,announcement_url,end_at_override,allow_late_registration,registration_closes_at,results_release_at,announcement,tags,contest_number,created_at',
    ),
]

for old, new in replacements:
    old_count = app.count(old)
    if old_count == 0:
        if new not in app:
            raise SystemExit(f"Could not find expected contest query: {old}")
    else:
        app = app.replace(old, new)

if "answer_mode,announcement_url" not in app:
    raise SystemExit("Contest format fields were not added to App.tsx")

app_path.write_text(app, encoding="utf-8")
print("Contest list and edit queries now load answer_mode and announcement_url.")
