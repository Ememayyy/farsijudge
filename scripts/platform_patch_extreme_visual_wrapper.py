#!/usr/bin/env python3
"""Adapt the final visual patch to the generated homepage structure, then run it."""
from pathlib import Path

script_path = Path("scripts/platform_patch_extreme_visual.py")
source = script_path.read_text(encoding="utf-8")
start = source.find("if hero_marker not in app:\n")
end = source.find("\nstyle_marker =", start)
if start < 0 or end < 0:
    raise SystemExit("The visual patch insertion block could not be located.")
replacement = r'''if hero_marker not in app:
    home_start = app.find("function HomeLandingPage(")
    if home_start < 0:
        raise SystemExit("The real HomeLandingPage component could not be located.")
    main_start = app.find("<main", home_start)
    main_end = app.find(">", main_start)
    if main_start < 0 or main_end < 0:
        raise SystemExit("The main content container inside HomeLandingPage could not be located.")
    insert_at = main_end + 1
    hero = r"""
      <section className="ca-extreme-hero" aria-labelledby="ca-extreme-title">
        <div className="ca-extreme-hero-copy">
          <div className="ca-extreme-eyebrow"><span className="ca-extreme-live-dot" /> CODE AXE <i /> THINK · SOLVE · COMPETE</div>
          <h1 id="ca-extreme-title">فکر دقیق،<br /><em>رقابت واقعی.</em></h1>
          <p>مسابقه‌های علمی را کشف کن، مسئله‌های تازه را حل کن و مسیر پیشرفتت را در کنار جامعه‌ای از اهل رقابت بساز.</p>
          <div className="ca-extreme-actions">
            <button type="button" className="ca-extreme-primary" onClick={() => onNavigate('contests')}>کاوش مسابقه‌ها <ArrowLeft size={17} /></button>
            <button type="button" className="ca-extreme-secondary" onClick={() => onNavigate('problems')}>ورود به بانک مسائل <BookOpen size={17} /></button>
          </div>
          <div className="ca-extreme-metrics" aria-label="آمار پلتفرم">
            <div><b>{fa(published.length)}</b><span>مسابقهٔ منتشرشده</span></div>
            <div><b>{fa(upcoming.length)}</b><span>مسابقهٔ پیش‌رو</span></div>
            <div><b>{fa(posts.length)}</b><span>مطلب جامعه</span></div>
          </div>
        </div>
        <aside className="ca-extreme-hero-visual" aria-label="نمایی از فضای رقابتی کداکس">
          <div className="ca-extreme-visual-top"><span><i /> COMPETITIVE THINKING</span><small>01 / 03</small></div>
          <div className="ca-extreme-orbit ca-orbit-one" /><div className="ca-extreme-orbit ca-orbit-two" />
          <div className="ca-extreme-mark"><span>∑</span><i /><b>AXE</b></div>
          <div className="ca-extreme-visual-caption"><span className="ca-extreme-caption-label">{active.length ? 'LIVE CONTESTS' : 'NEXT CHALLENGE'}</span><strong>{active.length ? `${fa(active.length)} مسابقه در جریان` : upcoming[0]?.title || 'مسئلهٔ بعدی منتظر توست'}</strong><small>{active.length ? 'رقابت‌ها در حال برگزاری‌اند' : upcoming[0] ? `${dateText(upcoming[0].starts_at)} · ${fa(upcoming[0].duration_minutes)} دقیقه` : 'تمرین را از بانک مسائل شروع کن'}</small></div>
        </aside>
      </section>
    """
    app = app[:insert_at] + "\n" + hero + app[insert_at:]'''
source = source[:start] + replacement + source[end:]
script_path.write_text(source, encoding="utf-8")
namespace = {"__name__": "__main__", "__file__": str(script_path)}
exec(compile(source, str(script_path), "exec"), namespace)
