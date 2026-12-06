#!/usr/bin/env python3
"""Apply a final, additive Code Axe UX and accessibility hardening pass."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP, CSS, INDEX, VITE = ROOT / "src/App.tsx", ROOT / "src/style.css", ROOT / "index.html", ROOT / "vite.config.ts"


def patch(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one matching source block, found {count}; refusing partial patch")
    return source.replace(old, new, 1)


def main() -> None:
    for path in (APP, CSS, INDEX, VITE):
        if not path.is_file():
            raise SystemExit(f"Required generated source file is missing: {path}")

    app = APP.read_text(encoding="utf-8")
    app = patch(app, """  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    const saved = localStorage.getItem('farsijudge-theme')
    return saved === 'light' ? 'light' : 'dark'
  })""", """  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    try {
      const saved = localStorage.getItem('farsijudge-theme')
      if (saved === 'light' || saved === 'dark') return saved
    } catch { /* Storage can be unavailable in private or restricted contexts. */ }
    return typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
  })""", "system theme initialization")
    app = patch(app, """  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('farsijudge-theme', theme)
  }, [theme])""", """  useEffect(() => {
    document.documentElement.dataset.theme = theme
    const themeColor = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
    if (themeColor) themeColor.content = theme === 'light' ? '#f5f8fa' : '#0B1B24'
    try { localStorage.setItem('farsijudge-theme', theme) }
    catch { /* Keep theme switching functional when browser storage is blocked. */ }
  }, [theme])""", "safe theme persistence")
    app = patch(app, """  return <div className={"app-shell redesign-shell oj-app-shell " + (sidebarOpen ? "sidebar-open" : "")}>
    <div className="mobile-appbar">
      <button className="mobile-menu-toggle" onClick={() => setSidebarOpen((open) => !open)} aria-label={sidebarOpen ? "بستن منو" : "باز کردن منو"} aria-expanded={sidebarOpen}><Menu size={21} /></button>""", """  return <div className={"app-shell redesign-shell oj-app-shell " + (sidebarOpen ? "sidebar-open" : "")}>
    <a className="fj-skip-link" href="#main-content">رفتن به محتوای اصلی</a>
    <div className="mobile-appbar">
      <button className="mobile-menu-toggle" type="button" onClick={() => setSidebarOpen((open) => !open)} aria-label={sidebarOpen ? "بستن منو" : "باز کردن منو"} aria-controls="app-navigation-drawer" aria-expanded={sidebarOpen}>{sidebarOpen ? <XCircle size={21} /> : <Menu size={21} />}</button>""", "mobile navigation control")
    app = patch(app, """    <aside className="sidebar">
      <div className="brand">""", """    <aside className="sidebar" id="app-navigation-drawer" aria-label="فهرست اصلی سامانه">
      <div className="brand">""", "named app navigation drawer")
    app = patch(app, """      <nav className="side-nav" onClick={() => setSidebarOpen(false)}>""", """      <nav className="side-nav" aria-label="بخش‌های سامانه" onClick={() => setSidebarOpen(false)}>""", "app navigation landmark")
    app = patch(app, "یک تیم چهار نفره بسازید یا دعوت‌نامه عضویت را بپذیرید.", "یک تیم سه‌نفره بسازید یا دعوت‌نامه عضویت را بپذیرید.", "three-person team introduction")
    app = patch(app, "از ۴ عضو", "از ۳ عضو", "three-person team capacity label")
    app = patch(app, "members.length + pendingInvitationCount < 4", "members.length + pendingInvitationCount < 3", "three-person team invitation limit")
    app = patch(app, "هر تیم حداکثر یک کاپیتان و سه عضو دیگر دارد. پس از ثبت‌نام تیم در مسابقه پیش‌رو، ترکیب اعضا تا پایان مسابقه ثابت می‌ماند.", "هر تیم جدید حداکثر سه عضو با احتساب کاپیتان دارد. تیم‌های چهارعضویِ قدیمی و سابقه آن‌ها حفظ می‌شوند؛ پس از ثبت‌نام تیم در مسابقه، ترکیب اعضا تا پایان مسابقه ثابت می‌ماند.", "three-person team policy")
    app = patch(app, '<span className="private-chip">{fa(members.length)} از ۳ عضو</span>', '<span className="private-chip">{members.length > 3 ? fa(members.length) + " عضو در ترکیب قبلی" : fa(members.length) + " از ۳ عضو"}</span>', "grandfathered team count display")
    app = patch(app, """    <main className="main-area">""", """    <main className="main-area" id="main-content" tabIndex={-1}>""", "main content landmark")
    APP.write_text(app, encoding="utf-8")

    css = CSS.read_text(encoding="utf-8")
    marker = "CODE AXE MOBILE ACCESSIBILITY & SAFE AREA PASS"
    if marker not in css:
        css += r"""

/* CODE AXE MOBILE ACCESSIBILITY & SAFE AREA PASS */
.fj-skip-link {
  position: fixed;
  z-index: 10050;
  top: max(8px, env(safe-area-inset-top, 0px));
  inset-inline-start: 10px;
  transform: translateY(calc(-100% - 14px));
  padding: 11px 15px;
  border: 1px solid var(--line);
  border-radius: 10px;
  color: var(--text);
  background: var(--panel);
  box-shadow: 0 8px 26px rgba(0,0,0,.18);
  font-size: 12px;
  font-weight: 850;
  text-decoration: none;
  transition: transform .16s ease;
}
.fj-skip-link:focus { transform: translateY(0); outline: 3px solid var(--oj-accent, #48c8bc); outline-offset: 3px; }
#main-content:focus { outline: none; }
:where(button, a, input, textarea, select, summary):focus-visible {
  outline: 2px solid var(--oj-accent, #48c8bc);
  outline-offset: 3px;
}
html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }

@media (max-width: 950px) {
  .oj-app-shell .mobile-appbar {
    height: calc(58px + env(safe-area-inset-top, 0px)) !important;
    min-height: calc(58px + env(safe-area-inset-top, 0px)) !important;
    padding-top: env(safe-area-inset-top, 0px) !important;
  }
  .oj-app-shell .sidebar { top: calc(58px + env(safe-area-inset-top, 0px)) !important; }
  .oj-app-shell .sidebar-scrim { inset: calc(58px + env(safe-area-inset-top, 0px)) 0 0 !important; }
  .oj-app-shell .topbar { top: calc(58px + env(safe-area-inset-top, 0px)) !important; }
  .oj-app-shell .main-area { min-height: calc(100svh - 58px - env(safe-area-inset-top, 0px)) !important; }
  .fj-global-header {
    min-height: calc(62px + env(safe-area-inset-top, 0px)) !important;
    padding-top: max(8px, env(safe-area-inset-top, 0px)) !important;
  }
  .fj-global-mobile-drawer {
    padding-top: max(20px, env(safe-area-inset-top, 0px)) !important;
    padding-bottom: max(16px, env(safe-area-inset-bottom, 0px)) !important;
  }
}

@media (max-width: 760px) {
  /* Avoid iOS auto-zoom on small form controls and preserve readable tap targets. */
  .oj-app-shell input:not([type="checkbox"]):not([type="radio"]),
  .oj-app-shell textarea,
  .oj-app-shell select,
  .auth-shell input:not([type="checkbox"]):not([type="radio"]),
  .auth-shell textarea,
  .auth-shell select,
  .fj-global-mobile-drawer input,
  .fj-global-mobile-drawer textarea,
  .fj-global-mobile-drawer select {
    font-size: 16px !important;
  }
  .fj-global-mobile-link { min-height: 52px; }
  .fj-global-mobile-title button { min-width: 44px; min-height: 44px; }
  .oj-app-shell .mobile-menu-toggle,
  .oj-app-shell .mobile-appbar .icon-button,
  .oj-app-shell .mobile-signout-button { min-width: 44px !important; min-height: 44px !important; }
  .fj-auth-page { padding-bottom: max(18px, env(safe-area-inset-bottom, 0px)); }
}

@media (prefers-reduced-motion: reduce) {
  .fj-skip-link,
  .fj-global-mobile-drawer,
  .oj-app-shell .sidebar { animation: none !important; transition-duration: .01ms !important; }
  html { scroll-behavior: auto !important; }
}
"""
        CSS.write_text(css, encoding="utf-8")

    index = INDEX.read_text(encoding="utf-8")
    index = patch(index, '<meta name="viewport" content="width=device-width, initial-scale=1.0" />',
                  '<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />',
                  "safe-area viewport metadata")
    bootstrap = """<script id="code-axe-theme-bootstrap">
(() => {
  let theme = 'dark';
  try {
    const saved = localStorage.getItem('farsijudge-theme');
    theme = saved === 'light' || saved === 'dark'
      ? saved
      : (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
  } catch (_) {
    try { theme = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'; } catch (_) {}
  }
  document.documentElement.dataset.theme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = theme === 'light' ? '#f5f8fa' : '#0B1B24';
})();
</script>
"""
    if 'id="code-axe-theme-bootstrap"' not in index:
        index = patch(index, '    <meta name="application-name"', bootstrap + '    <meta name="application-name"',
                      "early theme bootstrap insertion")
    INDEX.write_text(index, encoding="utf-8")
    vite = VITE.read_text(encoding="utf-8")
    vite = patch(vite, """  base: process.env.VITE_BASE_PATH || '/',
})""", """  base: process.env.VITE_BASE_PATH || '/',
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('/node_modules/react/') || id.includes('/node_modules/react-dom/') || id.includes('/node_modules/scheduler/')) return 'vendor-react'
          if (id.includes('/node_modules/@supabase/')) return 'vendor-supabase'
          if (id.includes('/node_modules/lucide-react/')) return 'vendor-icons'
        },
      },
    },
  },
})""", "cacheable dependency chunks")
    VITE.write_text(vite, encoding="utf-8")
    print("PASS: system theme, resilient preferences, mobile safe-area layout, skip navigation, accessibility and cacheable vendor chunks applied.")


if __name__ == "__main__":
    main()
