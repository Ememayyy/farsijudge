#!/usr/bin/env python3
"""A restrained, content-first homepage polish for Code Axe."""
from pathlib import Path

css_path = Path(__file__).resolve().parents[1] / "src" / "style.css"
marker = "/* CODE AXE CLEAN HOME V2 */"
styles = r"""
/* CODE AXE CLEAN HOME V2 */
.fj-cf-home .fj-cf-home-main { width: min(100% - 32px, 1160px) !important; gap: 20px !important; }
.fj-cf-home .fj-cf-home-columns { align-items: start !important; grid-template-columns: minmax(0, 1.55fr) minmax(250px, .75fr) !important; gap: clamp(18px, 2.5vw, 30px) !important; }
.fj-cf-home .fj-cf-home-feed, .fj-cf-home .fj-cf-home-sidebar { gap: 24px !important; }
.fj-cf-home .fj-cf-feed-section, .fj-cf-home .fj-cf-recent-contests, .fj-cf-home .fj-cf-side-panel {
  padding: 0 !important; border: 0 !important; border-radius: 0 !important; background: transparent !important; box-shadow: none !important;
}
.fj-cf-home .fj-cf-section-head { align-items: end !important; gap: 12px !important; margin: 0 0 12px !important; padding: 0 0 10px !important; border-bottom: 1px solid var(--line) !important; }
.fj-cf-home .fj-cf-section-head h2 { margin: 0 !important; font-size: 16px !important; font-weight: 850 !important; letter-spacing: -.2px; }
.fj-cf-home .fj-cf-section-head p { margin: 0 !important; color: var(--muted) !important; font-size: 10px !important; }
.fj-cf-home .fj-cf-upcoming-list { gap: 7px !important; }
.fj-cf-home .fj-cf-upcoming-list button { min-height: 56px !important; padding: 9px 11px !important; border: 1px solid var(--line) !important; border-radius: 10px !important; background: var(--panel) !important; box-shadow: none !important; }
.fj-cf-home .fj-cf-upcoming-list button:hover { border-color: var(--accent) !important; transform: translateY(-1px); }
.fj-cf-home .fj-cf-contributor-row { min-height: 48px; padding: 8px 0 !important; border-bottom: 1px solid var(--line); background: transparent !important; }
.fj-cf-home .fj-cf-contributor-row:last-child { border-bottom: 0; }
.fj-cf-home .fj-cf-home-sidebar > * { min-width: 0; }
.fj-cf-home .fj-cf-home-sidebar .fj-cf-side-title { margin: 0 0 8px !important; padding: 0 0 9px !important; border-bottom: 1px solid var(--line); }
.fj-cf-home .fj-cf-home-sidebar .fj-cf-side-title h3 { font-size: 14px !important; font-weight: 850 !important; }
.fj-cf-home .fj-cf-attention-body-compact { border-radius: 11px !important; box-shadow: none !important; }
.fj-cf-home .ca-extreme-hero { padding: clamp(20px, 2.8vw, 30px) !important; border: 1px solid var(--line) !important; box-shadow: none !important; }
.fj-cf-home .ca-extreme-hero h1 { max-width: 680px !important; font-size: clamp(29px, 3.2vw, 40px) !important; line-height: 1.35 !important; }
.fj-cf-home .ca-extreme-hero-copy > p { max-width: 650px !important; line-height: 1.9 !important; }
.fj-cf-home .ca-extreme-metrics { max-width: 650px; }

@media (max-width: 760px) {
  .fj-cf-home .fj-cf-home-main { width: min(100% - 24px, 620px) !important; gap: 14px !important; }
  .fj-cf-home .fj-cf-home-columns { grid-template-columns: minmax(0, 1fr) !important; gap: 20px !important; }
  .fj-cf-home .fj-cf-home-feed, .fj-cf-home .fj-cf-home-sidebar { gap: 19px !important; }
  .fj-cf-home .fj-cf-section-head { align-items: center !important; margin-bottom: 9px !important; }
  .fj-cf-home .fj-cf-section-head h2 { font-size: 15px !important; }
  .fj-cf-home .fj-cf-section-head p { max-width: 45%; text-align: end; line-height: 1.6; }
  .fj-cf-home .fj-cf-attention-body-compact { padding: 10px 11px !important; }
  .fj-cf-home .ca-extreme-hero { padding: 18px 15px !important; border-radius: 14px !important; }
  .fj-cf-home .ca-extreme-hero h1 { margin: 9px 0 7px !important; font-size: clamp(27px, 7.5vw, 34px) !important; }
  .fj-cf-home .ca-extreme-hero-copy > p { font-size: 11px !important; }
  .fj-cf-home .ca-extreme-metrics { margin-top: 14px !important; padding-top: 11px !important; }
  .fj-cf-home .fj-cf-upcoming-list button { min-height: 52px !important; padding: 8px 9px !important; }
  .oj-public-contest-actions { gap: 5px !important; }
}
"""
if not css_path.is_file():
    raise SystemExit(f"Generated stylesheet is missing: {css_path}")
css = css_path.read_text(encoding="utf-8")
if marker not in css:
    css_path.write_text(css.rstrip() + "\n" + styles, encoding="utf-8")
print("Code Axe clean homepage pass applied.")

if __name__ == "__main__":
    main()
