#!/usr/bin/env python3
"""Small final homepage and archive-scheduler guard for Code Axe."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
app_path = root / "src" / "App.tsx"
css_path = root / "src" / "style.css"

app = app_path.read_text(encoding="utf-8")
poll_guard = "if (!client || !isLoggedIn) return"
if app.count(poll_guard) != 1:
    raise SystemExit("Expected one contest-archive polling guard")
app = app.replace(poll_guard, "if (!client || !canManageContests) return", 1)

poll_end = "return () => { alive = false; window.clearInterval(timer) }\n  }, [isLoggedIn])"
if app.count(poll_end) != 1:
    raise SystemExit("Expected one contest-archive polling effect dependency")
app = app.replace(
    poll_end,
    "return () => { alive = false; window.clearInterval(timer) }\n  }, [canManageContests])",
    1,
)

feed_anchor = '          <section className="fj-cf-feed-section">'
if app.count(feed_anchor) != 1:
    raise SystemExit("Expected one homepage recent-activity feed")
compact = """          <section className="fj-cf-attention">
            <div className="fj-cf-attention-body fj-cf-attention-body-compact">
              <div><small>مسابقهٔ بعدی کداَکس</small><b>{upcoming[0]?.title || 'مسابقهٔ آینده‌ای اعلام نشده است.'}</b>{upcoming[0] && <span>{dateText(upcoming[0].starts_at)} · {fa(upcoming[0].duration_minutes)} دقیقه</span>}</div>
              <button type="button" onClick={() => onNavigate('contests')}>مشاهدهٔ مسابقه‌ها <ArrowLeft size={14}/></button>
            </div>
          </section>

"""
if "fj-cf-attention-body-compact" not in app:
    app = app.replace(feed_anchor, compact + feed_anchor, 1)
app_path.write_text(app, encoding="utf-8")

css = css_path.read_text(encoding="utf-8")
marker = "/* CODE AXE COMPACT NEXT CONTEST STRIP */"
if marker not in css:
    css += """
/* CODE AXE COMPACT NEXT CONTEST STRIP */
.fj-cf-home .fj-cf-attention { margin: 0 0 14px !important; padding: 0 !important; border: 0 !important; border-radius: 0 !important; background: transparent !important; box-shadow: none !important; }
.fj-cf-home .fj-cf-attention-body-compact { display: flex !important; align-items: center !important; justify-content: space-between !important; gap: 12px !important; padding: 12px 15px !important; border: 1px solid var(--line) !important; border-radius: 13px !important; background: var(--panel) !important; }
.fj-cf-home .fj-cf-attention-body-compact > div { display: grid !important; gap: 3px !important; min-width: 0; }
.fj-cf-home .fj-cf-attention-body-compact small { color: var(--muted); font-size: 9px; font-weight: 800; }
.fj-cf-home .fj-cf-attention-body-compact b { overflow: hidden; color: var(--text); font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.fj-cf-home .fj-cf-attention-body-compact span { color: var(--muted); font-size: 10px; }
.fj-cf-home .fj-cf-attention-body-compact button { display: inline-flex; align-items: center; gap: 6px; flex: 0 0 auto; padding: 8px 10px; border: 1px solid var(--line); border-radius: 9px; color: var(--text); background: var(--panel-2); font-size: 10px; font-weight: 800; }
@media (max-width: 760px) {
  .fj-cf-home .fj-cf-attention-body-compact { align-items: flex-start !important; }
  .fj-cf-home .fj-cf-attention-body-compact button { width: 36px; height: 36px; justify-content: center; padding: 0; overflow: hidden; font-size: 0; }
}
"""
    css_path.write_text(css, encoding="utf-8")

print("Code Axe compact next-contest strip and manager-only archive polling applied.")
