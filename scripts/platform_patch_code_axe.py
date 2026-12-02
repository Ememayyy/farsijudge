#!/usr/bin/env python3
"""Final Code Axe brand and visual system, applied after all legacy UI patches."""
from pathlib import Path
import json
import re
import colorsys

BRAND_REPLACEMENTS = (
    ("فارسی‌ جاج", "کداَکس"),
    ("فارسی‌جاج", "کداَکس"),
    ("فارسی جاج", "کداَکس"),
    ("Farsi-Judge", "Code Axe"),
    ("Farsi Judge", "Code Axe"),
    ("FarsiJudge", "Code Axe"),
    ("FARSI-JUDGE", "CODE AXE"),
    ("FARSI JUDGE", "CODE AXE"),
    ("FARSIJUDGE", "CODE AXE"),
)
 
def _accent_for_legacy_color(rgb: tuple[int, int, int]) -> tuple[int, int, int] | None:
    red, green, blue = (component / 255 for component in rgb)
    hue, saturation, value = colorsys.rgb_to_hsv(red, green, blue)
    degrees = hue * 360
    if not (235 <= degrees <= 335 and saturation >= 0.22):
        return None
    if value < 0.30:
        return (17, 111, 112)
    if value > 0.88:
        return (72, 200, 188)
    if degrees < 255:
        return (52, 120, 200)
    return (22, 138, 135)


def recolor_legacy_purples(source: str) -> str:
    hex_pattern = re.compile(r"(?<![A-Za-z0-9_-])#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})(?![0-9a-fA-F])")

    def replace_hex(match: re.Match[str]) -> str:
        value = match.group(1)
        if len(value) in (3, 4):
            value = "".join(char * 2 for char in value)
        alpha = value[6:] if len(value) == 8 else ""
        rgb = tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))
        accent = _accent_for_legacy_color(rgb)
        if accent is None:
            return match.group(0)
        return "#{:02x}{:02x}{:02x}{}".format(*accent, alpha)

    source = hex_pattern.sub(replace_hex, source)

    rgb_pattern = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(\s*,\s*[\d.]+%?)?\s*\)", re.I)

    def replace_rgb(match: re.Match[str]) -> str:
        rgb = tuple(int(match.group(index)) for index in (1, 2, 3))
        accent = _accent_for_legacy_color(rgb)
        if accent is None:
            return match.group(0)
        return "{}({}, {}, {}{})".format(match.group(0).split("(", 1)[0], *accent, match.group(4) or "")

    source = rgb_pattern.sub(replace_rgb, source)

    hsl_pattern = re.compile(r"hsla?\(\s*([+-]?[\d.]+)(?:deg)?\s*,\s*([\d.]+)%\s*,\s*([\d.]+)%( \s*,\s*[\d.]+%?)?\s*\)", re.I)

    def replace_hsl(match: re.Match[str]) -> str:
        hue = float(match.group(1)) % 360
        saturation = float(match.group(2))
        if not (235 <= hue <= 335 and saturation >= 22):
            return match.group(0)
        new_hue = 208 if hue < 255 else 177
        return "{}({}, {}%, {}%{})".format(match.group(0).split("(", 1)[0], new_hue, match.group(2), match.group(3), match.group(4) or "")

    return hsl_pattern.sub(replace_hsl, source)


def update_text(path: Path) -> None:
    try:
        if not path.is_file() or path.stat().st_size > 2_000_000:
            return
        source = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return
    updated = recolor_legacy_purples(source)
    for old, new in BRAND_REPLACEMENTS:
        updated = updated.replace(old, new)
    updated = updated.replace('alt="FJ"', 'alt="Code Axe"')
    updated = updated.replace('aria-label="FJ"', 'aria-label="Code Axe"')
    if path.name == "index.html":
        updated, _ = re.subn(
            r"<title>[\s\S]*?</title>",
            "<title>Code Axe | رقابت، تمرین، پیشرفت</title>",
            updated,
            count=1,
            flags=re.IGNORECASE,
        )
    if updated != source:
        path.write_text(updated, encoding="utf-8")

roots = [Path("src"), Path("public"), Path("supabase/email-templates")]
for root in roots:
    if root.exists():
        for path in root.rglob("*"):
            update_text(path)
for path in (Path("index.html"), Path("README.md")):
    update_text(path)

# One-time legacy-worker migration and root-to-Home routing.
# Run cleanup first: a stale app-scoped worker may be serving the pre-domain page.
# Vite replaces %BASE_URL% with the real base path during the build.
index_path = Path("index.html")
if index_path.is_file():
    html = index_path.read_text(encoding="utf-8")
    if "code-axe-legacy-worker-cleanup" not in html:
        entry_script = r'''<script id="code-axe-legacy-worker-cleanup">
/* code-axe-root-home-redirect */
(() => {
  const marker = "code-axe-worker-cleanup-v1";
  const baseUrl = new URL("%BASE_URL%", window.location.origin);
  const basePath = baseUrl.pathname.replace(/\/+$/, "") || "/";
  const currentPath = window.location.pathname.replace(/\/+$/, "") || "/";
  const goHome = () => {
    if (currentPath === basePath) {
      window.location.replace(baseUrl.pathname + "home" + window.location.search + window.location.hash);
      return true;
    }
    return false;
  };
  try {
    if (localStorage.getItem(marker) === "done") {
      goHome();
      return;
    }
    localStorage.setItem(marker, "running");
  } catch (_) {
    goHome();
    return;
  }
  const belongsToApp = (scopeUrl) => {
    try {
      const scope = new URL(scopeUrl);
      return scope.origin === window.location.origin &&
        (basePath === "/" || scope.pathname.startsWith(basePath + "/") || scope.pathname === basePath);
    } catch (_) {
      return false;
    }
  };
  (async () => {
    let removed = false;
    if ("serviceWorker" in navigator) {
      const registrations = await navigator.serviceWorker.getRegistrations();
      for (const registration of registrations) {
        if (belongsToApp(registration.scope)) {
          removed = (await registration.unregister()) || removed;
        }
      }
    }
    if ("caches" in window) {
      const names = await caches.keys();
      for (const name of names) {
        const lower = name.toLowerCase();
        const appCache = lower.includes("farsijudge") || lower.includes("code-axe") ||
          lower.includes("codeaxe") ||
          (basePath !== "/" && lower.includes(basePath.toLowerCase())) ||
          (basePath === "/" && lower.includes("workbox-precache"));
        if (appCache) removed = (await caches.delete(name)) || removed;
      }
    }
    localStorage.setItem(marker, "done");
    if (removed) {
      window.location.reload();
      return;
    }
    goHome();
  })().catch(() => {
    try { localStorage.setItem(marker, "done"); } catch (_) {}
    goHome();
  });
})();
</script>'''
        if "</head>" not in html:
            raise SystemExit("Could not install the Code Axe worker migration and root route: index.html has no </head>.")
        html = html.replace("</head>", entry_script + "\n</head>", 1)
        index_path.write_text(html, encoding="utf-8")

# Keep the installable app name synchronized with the visible product identity.
for manifest in (Path("public/manifest.json"), Path("public/manifest.webmanifest")):
    if manifest.exists():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            if "name" in data:
                data["name"] = "Code Axe"
            if "short_name" in data:
                data["short_name"] = "کداَکس"
            if "description" in data:
                data["description"] = "فضای رقابت، تمرین و پیشرفت علمی"
            manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except (ValueError, OSError):
            pass

css_path = Path("src/style.css")
css = css_path.read_text(encoding="utf-8")
css += r"""

/* =========================================================
   CODE AXE — unified visual identity
   Applied last so every route shares one coherent system.
   ========================================================= */
:root {
  --ca-accent: #168a87;
  --ca-accent-2: #3478c8;
  --ca-warm: #e6a84c;
  --oj-accent: #168a87;
  --fj-violet: #168a87;
  --fj-violet-strong: #116f70;
  --fj-cyan: #48c8bc;
  --fj-mint: #48c8a9;
}
html[data-theme="light"] {
  --bg: #f3f7f7;
  --panel: #ffffff;
  --panel-2: #f7fbfa;
  --line: #dce8e7;
  --text: #172f36;
  --muted: #6b8287;
  --accent: #168a87;
  --oj-accent: #168a87;
  color-scheme: light;
}
html[data-theme="dark"] {
  --bg: #0b151a;
  --panel: #111f25;
  --panel-2: #172a31;
  --line: rgba(149, 187, 184, .17);
  --text: #e8f3f1;
  --muted: #91a9a7;
  --accent: #48c8bc;
  --oj-accent: #48c8bc;
  color-scheme: dark;
}
html { scroll-behavior: smooth; }
body {
  background: var(--bg);
  color: var(--text);
  text-rendering: optimizeLegibility;
  -webkit-font-smoothing: antialiased;
}
button, input, textarea, select { font: inherit; }
button, a, input, textarea, select { -webkit-tap-highlight-color: transparent; }
button:focus-visible, a:focus-visible, input:focus-visible, textarea:focus-visible, select:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--ca-accent) 78%, white);
  outline-offset: 3px;
}
::selection { color: #fff; background: rgba(22, 138, 135, .72); }
::-webkit-scrollbar { width: 9px; height: 9px; }
::-webkit-scrollbar-thumb { border: 2px solid var(--bg); border-radius: 20px; background: color-mix(in srgb, var(--muted) 45%, transparent); }
::-webkit-scrollbar-track { background: transparent; }

/* Shared Code Axe mark and wordmark */
.oj-brand, .public-brand, .brand, .topbar-brand, .mobile-appbar-brand {
  letter-spacing: -.3px;
}
.oj-brand-mark, .public-brand-mark, .brand-mark,
.redesign-shell .brand-mark, .welcome-shell .brand-mark,
.mobile-appbar-brand .brand-mark, .topbar-brand .brand-mark {
  overflow: hidden;
  border: 1px solid rgba(111, 226, 211, .24);
  border-radius: 13px;
  background: linear-gradient(145deg, #1ba7a0, #176b83);
  box-shadow: 0 7px 20px rgba(13, 119, 119, .22);
}
.oj-brand-mark img, .public-brand-mark img, .brand-mark img,
.topbar-brand .brand-mark img {
  display: block;
  width: 100%;
  height: 100%;
  padding: 3px;
  box-sizing: border-box;
  object-fit: contain;
}
.oj-brand b, .public-brand b, .brand b { font-weight: 900; }
.oj-brand small, .public-brand small { letter-spacing: 1.5px; }

/* Public landing and contest directory */
.oj-public-home, .public-site {
  min-height: 100vh;
  background:
    radial-gradient(ellipse at 88% 0%, rgba(35, 164, 151, .10), transparent 34rem),
    radial-gradient(ellipse at 6% 52%, rgba(54, 126, 190, .07), transparent 31rem),
    var(--bg);
}
.oj-public-header, .public-header {
  min-height: 72px;
  padding-inline: max(18px, calc((100vw - 1380px) / 2));
  border-bottom: 1px solid var(--line);
  background: color-mix(in srgb, var(--panel) 90%, transparent);
  box-shadow: 0 7px 28px rgba(11, 42, 44, .045);
  backdrop-filter: blur(18px);
}
.oj-public-nav, .public-nav { gap: 5px; }
.oj-public-nav a, .public-nav a {
  position: relative;
  padding-inline: 14px;
  color: var(--muted);
  transition: color .18s ease, background .18s ease;
}
.oj-public-nav a:hover, .public-nav a:hover {
  border-radius: 9px;
  color: var(--text);
  background: color-mix(in srgb, var(--panel-2) 85%, transparent);
}
.oj-public-nav a.active, .public-nav a.current {
  border-bottom-color: var(--ca-accent);
  color: var(--text);
  font-weight: 850;
}
.oj-signup-button, .public-actions .button.primary {
  border: 1px solid rgba(100, 214, 196, .25);
  border-radius: 11px;
  color: #fff;
  background: linear-gradient(112deg, #169b91, #176e85);
  box-shadow: 0 8px 20px rgba(15, 125, 123, .2), inset 0 1px rgba(255,255,255,.18);
}
.oj-signup-button:hover, .public-actions .button.primary:hover { filter: brightness(1.08); }
.oj-theme-toggle, .oj-login-button, .public-actions .icon-button {
  border-color: var(--line);
  border-radius: 11px;
  background: var(--panel);
}
.oj-public-main, .public-main {
  width: min(1380px, 100%);
  padding-top: clamp(20px, 3vw, 38px);
}
.oj-public-hero, .public-hero {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  min-height: 355px;
  gap: clamp(24px, 4vw, 56px);
  padding: clamp(26px, 4.5vw, 58px);
  border: 1px solid color-mix(in srgb, var(--line) 75%, var(--ca-accent) 25%);
  border-radius: 24px;
  background:
    radial-gradient(ellipse at 82% 18%, rgba(30, 163, 153, .15), transparent 27rem),
    radial-gradient(ellipse at 4% 100%, rgba(49, 118, 190, .08), transparent 24rem),
    var(--panel);
  box-shadow: 0 20px 55px rgba(17, 66, 66, .075);
}
.oj-public-hero::before, .public-hero::before {
  background-image:
    linear-gradient(rgba(67, 151, 145, .09) 1px, transparent 1px),
    linear-gradient(90deg, rgba(67, 151, 145, .09) 1px, transparent 1px);
  background-size: 38px 38px;
  opacity: .48;
  mask-image: linear-gradient(115deg, transparent 4%, #000 88%);
}
.oj-public-hero h1, .public-hero h1 {
  font-size: clamp(36px, 5vw, 62px);
  line-height: 1.3;
  letter-spacing: -1.2px;
  font-weight: 950;
}
.oj-public-hero h1 em, .public-hero h1 span,
.auth-visual-content h1 span {
  color: transparent;
  background: linear-gradient(100deg, #1c9f96 0%, #267eb0 58%, #d39a43 100%);
  -webkit-background-clip: text;
  background-clip: text;
}
.oj-public-hero-copy > p, .public-hero-copy > p {
  max-width: 590px;
  font-size: 13px;
  line-height: 2.2;
}
.oj-cta-primary, .public-hero-actions .button.primary {
  border: 1px solid rgba(93, 204, 189, .28);
  border-radius: 11px;
  color: #fff;
  background: linear-gradient(112deg, #15978e, #176f86);
  box-shadow: 0 9px 22px rgba(15, 125, 123, .2);
}
.oj-cta-secondary, .public-hero-actions .button.soft {
  border: 1px solid var(--line);
  border-radius: 11px;
  background: var(--panel-2);
}
.oj-public-hero-aside, .public-hero-stat-card {
  border-color: color-mix(in srgb, var(--line) 65%, var(--ca-accent) 35%);
  border-radius: 17px;
  background: color-mix(in srgb, var(--panel-2) 88%, transparent);
  box-shadow: 0 18px 48px rgba(6, 48, 48, .09);
}
.oj-hero-live-count, .public-stat-number { color: var(--text); }
.oj-public-stats, .public-bottom-info > div, .oj-public-bottom > div {
  border-color: var(--line);
  border-radius: 14px;
  background: var(--panel);
}
.oj-public-directory, .public-panel, .oj-directory {
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 17px;
  background: var(--panel);
  box-shadow: 0 10px 32px rgba(10, 52, 53, .035);
}
.oj-public-directory-heading, .oj-directory-head, .public-panel {
  padding: 21px;
}
.oj-directory-toolbar, .public-table-wrap {
  border-color: var(--line);
  background: var(--panel-2);
}
.oj-filter-tabs button.active { border-bottom-color: var(--ca-accent); color: var(--text); }
.oj-public-contest-row, .oj-contest-row { border-bottom-color: var(--line); }
.oj-public-contest-copy > b, .oj-contest-title { color: var(--text); font-weight: 850; }
.oj-public-contest-copy > b:hover, .oj-contest-title:hover { color: var(--ca-accent); }
.oj-public-contest-actions button, .oj-icon-action, .public-row-action {
  border-color: var(--line);
  border-radius: 9px;
  background: var(--panel-2);
  transition: background .16s, border-color .16s, transform .16s;
}
.oj-public-contest-actions button:hover, .oj-icon-action:hover, .public-row-action:hover {
  border-color: color-mix(in srgb, var(--ca-accent) 45%, var(--line));
  background: color-mix(in srgb, var(--panel-2) 80%, var(--ca-accent) 10%);
  transform: translateY(-1px);
}
.oj-public-contest-actions button.primary { color: var(--ca-accent); background: color-mix(in srgb, var(--ca-accent) 12%, var(--panel)); }
.oj-public-footer, .public-footer { border-top-color: var(--line); }

/* Sign in and registration */
.auth-shell {
  width: min(1240px, calc(100% - 48px));
  min-height: min(790px, calc(100svh - 48px));
  margin: 24px auto;
  border: 1px solid var(--line);
  border-radius: 24px;
  background: var(--panel);
  box-shadow: 0 24px 70px rgba(9, 47, 48, .12);
}
.auth-visual {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  background:
    radial-gradient(ellipse at 20% 15%, rgba(31, 166, 152, .32), transparent 29rem),
    radial-gradient(ellipse at 90% 90%, rgba(49, 119, 177, .26), transparent 28rem),
    linear-gradient(145deg, #10282b, #10202b 58%, #172a31);
}
.auth-visual::before {
  content: "";
  position: absolute;
  z-index: -1;
  inset: 0;
  background-image: linear-gradient(rgba(146, 207, 198, .09) 1px, transparent 1px), linear-gradient(90deg, rgba(146, 207, 198, .09) 1px, transparent 1px);
  background-size: 40px 40px;
  mask-image: linear-gradient(130deg, #000, transparent 90%);
}
.auth-visual-content .brand { color: #f3ffff; }
.auth-kicker { color: #7de0ce; }
.auth-visual-content h1 { color: #f2fbfa; }
.auth-visual-content > p { color: rgba(230, 247, 244, .72); }
.auth-form-wrap { background: var(--panel); }
.auth-form-wrap > .eyebrow { color: var(--ca-accent); }
.auth-form-wrap input, .auth-form-wrap textarea, .auth-form-wrap select {
  border: 1px solid var(--line);
  border-radius: 11px;
  background: var(--panel-2);
}
.auth-form-wrap input:focus, .auth-form-wrap textarea:focus, .auth-form-wrap select:focus {
  border-color: var(--ca-accent);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--ca-accent) 14%, transparent);
}
.auth-form-wrap .button.primary {
  border: 1px solid rgba(94, 206, 191, .27);
  border-radius: 11px;
  color: #fff;
  background: linear-gradient(112deg, #15978e, #176f86);
  box-shadow: 0 8px 20px rgba(15, 125, 123, .2);
}
.auth-form-wrap .welcome-back-link { color: var(--ca-accent); }

/* Signed-in app navigation and page frame */
.oj-app-shell, .redesign-shell {
  min-height: 100svh;
  background:
    radial-gradient(ellipse at 90% -15%, rgba(24, 146, 137, .085), transparent 35rem),
    var(--bg);
}
.oj-app-shell .sidebar, .redesign-shell .sidebar {
  border-bottom-color: var(--line) !important;
  background: color-mix(in srgb, var(--panel) 94%, transparent) !important;
  box-shadow: 0 7px 28px rgba(7, 48, 49, .055);
  backdrop-filter: blur(18px);
}
.oj-app-shell .sidebar > .brand .brand-mark,
.redesign-shell .brand-mark { border-radius: 11px; }
.oj-app-shell .sidebar .nav-item, .redesign-shell .nav-item {
  min-height: 40px;
  border: 1px solid transparent;
  border-radius: 10px;
  transition: background .16s, border-color .16s, color .16s;
}
.oj-app-shell .sidebar .nav-item:hover, .redesign-shell .nav-item:hover {
  color: var(--text);
  background: color-mix(in srgb, var(--panel-2) 85%, var(--ca-accent) 5%);
}
.oj-app-shell .sidebar .nav-item.selected, .redesign-shell .nav-item.selected {
  border-color: color-mix(in srgb, var(--ca-accent) 28%, var(--line));
  color: var(--text);
  background: color-mix(in srgb, var(--ca-accent) 11%, var(--panel));
  box-shadow: inset 0 -2px var(--ca-accent);
}
.oj-app-shell .topbar, .redesign-shell .topbar {
  border-bottom-color: var(--line);
  background: color-mix(in srgb, var(--bg) 88%, transparent);
  backdrop-filter: blur(16px);
}
.oj-app-shell .main-area, .redesign-shell .main-area { background: transparent; }
.oj-app-shell .page-content, .redesign-shell .page-content {
  width: min(1420px, 100%);
  max-width: 1420px;
  padding-top: clamp(21px, 3vw, 39px);
}
.oj-app-shell .page-title-row h1, .redesign-shell .page-title-row h1 {
  font-weight: 930;
  letter-spacing: -.65px;
}
.oj-app-shell .panel-card, .redesign-shell .panel-card,
.oj-app-shell .team-panel, .oj-app-shell .profile-settings,
.oj-app-shell .profile-menu-actions, .oj-app-shell .create-panel,
.oj-app-shell .admin-users, .oj-app-shell .leaderboard-panel,
.oj-app-shell .leaderboard-hero {
  border: 1px solid var(--line);
  border-radius: 15px;
  background: var(--panel);
  box-shadow: 0 9px 28px rgba(9, 50, 50, .035);
}
.oj-app-shell .panel-card, .redesign-shell .panel-card { padding: 19px; }
.oj-app-shell .panel-title h2, .redesign-shell .panel-title h2 { font-weight: 880; }
.oj-app-shell .button, .redesign-shell .button {
  min-height: 38px;
  border-radius: 10px;
  font-weight: 800;
  transition: background .16s, box-shadow .16s, transform .16s;
}
.oj-app-shell .button.primary, .redesign-shell .button.primary {
  border: 1px solid rgba(95, 205, 190, .25);
  color: #fff;
  background: linear-gradient(112deg, #15978e, #176f86);
  box-shadow: 0 7px 18px rgba(15, 125, 123, .16);
}
.oj-app-shell .button.primary:hover, .redesign-shell .button.primary:hover { transform: translateY(-1px); filter: brightness(1.06); }
.oj-app-shell .button.soft, .redesign-shell .button.soft {
  border: 1px solid var(--line);
  background: var(--panel-2);
}
.oj-app-shell input:not([type="checkbox"]):not([type="radio"]),
.oj-app-shell textarea, .oj-app-shell select,
.redesign-shell input:not([type="checkbox"]):not([type="radio"]),
.redesign-shell textarea, .redesign-shell select {
  border-color: var(--line);
  border-radius: 10px;
  background: var(--panel-2);
  color: var(--text);
}
.oj-app-shell input:focus, .oj-app-shell textarea:focus, .oj-app-shell select:focus,
.redesign-shell input:focus, .redesign-shell textarea:focus, .redesign-shell select:focus {
  border-color: var(--ca-accent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--ca-accent) 13%, transparent);
  outline: none;
}
.oj-app-shell table, .redesign-shell table { border-color: var(--line); }
.oj-app-shell th, .redesign-shell th {
  background: var(--panel-2);
  color: var(--muted);
  font-weight: 850;
}
.oj-app-shell td, .oj-app-shell th, .redesign-shell td, .redesign-shell th { border-color: var(--line); }
.oj-app-shell tr:hover td, .redesign-shell tr:hover td {
  background: color-mix(in srgb, var(--panel-2) 78%, var(--ca-accent) 4%);
}

/* Dashboard, scoreboards, team, admin, profile and contest room */
.oj-dashboard-heading h1, .oj-directory-head h2 { letter-spacing: -.45px; }
.oj-dashboard-hero {
  border-color: color-mix(in srgb, var(--line) 75%, var(--ca-accent) 25%);
  border-radius: 17px;
  background:
    radial-gradient(ellipse at 92% 10%, rgba(28, 155, 143, .12), transparent 25rem),
    var(--panel);
}
.oj-dashboard-hero h2 { line-height: 1.5; }
.oj-next-contest { border-radius: 13px; background: var(--panel-2); }
.oj-text-action { color: var(--ca-accent); }
.oj-stat-card {
  min-height: 78px;
  border-color: var(--line);
  border-radius: 13px;
  background: var(--panel);
}
.oj-stat-card:hover, .oj-stat-card.is-selected {
  border-color: color-mix(in srgb, var(--ca-accent) 52%, var(--line));
  background: color-mix(in srgb, var(--panel) 88%, var(--ca-accent) 9%);
}
.oj-stat-icon.violet { background: color-mix(in srgb, var(--ca-accent) 14%, var(--panel)); color: var(--ca-accent); }
.oj-stat-icon.blue { background: rgba(55, 131, 197, .12); color: #4a9bd0; }
.oj-stat-icon.amber { background: rgba(224, 164, 71, .14); color: #c58b35; }
.oj-directory { border-radius: 17px; }
.oj-directory-toolbar { background: var(--panel-2); }
.oj-contest-row { padding-block: 18px; }
.oj-contest-title:hover { color: var(--ca-accent); }
.oj-icon-action { border-radius: 9px; }
.oj-app-shell .exam-heading-panel {
  border-color: var(--line);
  border-radius: 15px;
  background: linear-gradient(110deg, color-mix(in srgb, var(--ca-accent) 9%, transparent), transparent 65%), var(--panel);
}
.oj-app-shell .exam-info-grid > *,
.oj-app-shell .question-card, .oj-app-shell .question-panel,
.oj-app-shell .answer-panel, .oj-app-shell .exam-question,
.oj-app-shell .key-table, .oj-app-shell .question-admin-heading {
  border-color: var(--line);
  border-radius: 12px;
}
.oj-app-shell .question-paper-link { color: var(--ca-accent); }
.oj-app-shell .contest-meta-panel > p { border-color: var(--line); border-radius: 10px; }
.oj-app-shell .registration-options button { border: 1px solid var(--line); }
.oj-app-shell .registration-options button.selected { border-color: var(--ca-accent); background: color-mix(in srgb, var(--ca-accent) 9%, var(--panel)); }
.oj-app-shell .leaderboard-table th { background: var(--panel-2); }
.oj-app-shell .profile-data h2 { letter-spacing: -.45px; }

/* Shared footer and micro-interactions */
.oj-public-footer, .public-footer, .oj-app-shell .footer {
  color: var(--muted);
  border-top-color: var(--line);
}
.oj-empty-state svg { color: var(--ca-accent); }
.oj-dashboard-footnote svg { color: #249f83; }
.status-badge { border-radius: 7px; }
.contest-tag, .contest-tag-list > span { border-radius: 7px; }
a { transition: color .16s ease; }
@media (prefers-reduced-motion: no-preference) {
  .oj-public-hero, .public-hero, .oj-dashboard-hero, .oj-directory {
    animation: ca-enter .42s ease both;
  }
  @keyframes ca-enter {
    from { opacity: .65; transform: translateY(7px); }
    to { opacity: 1; transform: translateY(0); }
  }
}

/* Responsive: compact but never cramped */
@media (max-width: 1050px) {
  .oj-public-hero, .public-hero { gap: 22px; }
  .oj-app-shell .sidebar { gap: 9px; }
  .oj-app-shell .sidebar .nav-item { padding-inline: 9px; }
}
@media (max-width: 760px) {
  .oj-public-header, .public-header { min-height: 62px; padding: 8px 13px; }
  .oj-public-main, .public-main { padding: 15px 12px 25px; }
  .oj-public-hero, .public-hero {
    min-height: 0;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
    padding: 22px 18px;
    border-radius: 16px;
  }
  .oj-public-hero h1, .public-hero h1 { font-size: clamp(33px, 8.6vw, 44px); }
  .oj-public-hero-copy > p, .public-hero-copy > p { font-size: 11px; }
  .oj-public-hero-aside, .public-hero-stat-card { padding: 16px; }
  .oj-public-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); margin: 10px 0 16px; }
  .oj-public-stats > div { min-height: 62px; padding: 10px 12px; }
  .oj-public-directory-heading, .oj-directory-head { align-items: stretch; flex-direction: column; padding: 15px; }
  .oj-public-directory-heading .oj-search, .oj-directory-head .oj-search { width: 100%; max-width: none; }
  .oj-public-contest-list, .oj-contest-list { padding-inline: 13px; }
  .oj-public-contest-row, .oj-contest-row { grid-template-columns: minmax(0, 1fr); gap: 9px; padding: 14px 0; }
  .oj-public-contest-indicator, .oj-contest-row-status { flex-direction: row; align-items: center; }
  .oj-public-contest-actions, .oj-contest-row-actions { justify-content: flex-start; }
  .oj-directory-toolbar { padding-inline: 12px; }
  .oj-public-bottom { grid-template-columns: minmax(0, 1fr); }
  .oj-public-footer, .public-footer { justify-content: center; text-align: center; }
  .auth-shell {
    width: calc(100% - 22px);
    min-height: 0;
    height: auto;
    margin: 11px auto;
    display: flex;
    flex-direction: column;
    border-radius: 17px;
  }
  .auth-visual { min-height: 0; padding: 22px 18px; }
  .auth-visual-content .brand { margin-bottom: 18px; }
  .auth-visual-content h1 { margin: 12px 0 7px; font-size: 30px; }
  .auth-visual-content > p { margin: 0; font-size: 10px; line-height: 1.9; }
  .auth-form-wrap { min-height: 0; padding: 23px 18px 26px; }
  .auth-form-wrap > .eyebrow { margin-top: 0; }
  .oj-app-shell .sidebar {
    min-height: 0 !important;
    padding: 9px 12px 0 !important;
    flex-wrap: wrap;
    gap: 5px 10px;
  }
  .oj-app-shell .sidebar .side-nav {
    flex: 0 0 100%;
    width: 100%;
    padding: 3px 0 8px;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .oj-app-shell .sidebar .side-nav::-webkit-scrollbar { display: none; }
  .oj-app-shell .sidebar .nav-item { min-height: 35px; height: 35px; padding-inline: 9px; font-size: 9px; }
  .oj-app-shell .topbar { top: 91px; min-height: 43px; height: 43px; padding-inline: 12px; }
  .oj-app-shell .page-content { padding: 16px 12px 25px; }
  .oj-app-shell .page-title-row { align-items: flex-start; flex-direction: column; }
  .oj-app-shell .exam-info-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .oj-app-shell .admin-layout { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 420px) {
  .oj-public-actions .oj-login-button { display: none; }
  .oj-public-hero-actions { display: grid; grid-template-columns: minmax(0, 1fr); }
  .oj-public-stats b { font-size: 17px; }
  .oj-app-shell .exam-info-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { scroll-behavior: auto !important; animation-duration: .01ms !important; transition-duration: .01ms !important; }
}
"""
css += r"""
/* =========================================================
   CODE AXE — final palette pass
   Remove legacy violet/purple accents from every UI surface.
   ========================================================= */
:root {
  --violet: var(--ca-accent);
  --purple: var(--ca-accent);
  --indigo: var(--ca-accent-2);
  --fj-violet: #168a87;
  --fj-violet-strong: #116f70;
  --oj-accent: #168a87;
  --fj-border: color-mix(in srgb, var(--line) 78%, #168a87 22%);
  --fj-glow: 0 22px 70px rgba(22, 138, 135, .12);
}
::selection { background: rgba(22, 138, 135, .72); }
.redesign-shell .nav-item.selected,
.oj-app-shell .sidebar .nav-item.selected,
.fj-global-link.active,
.fj-global-mobile-link.active {
  border-color: color-mix(in srgb, #168a87 38%, var(--line)) !important;
  background: linear-gradient(100deg, rgba(22,138,135,.17), rgba(22,138,135,.055)) !important;
  box-shadow: inset -3px 0 #168a87;
}
.fj-global-current-dot { background: #48c8bc !important; }
.public-brand-mark, .oj-brand-mark, .mobile-appbar-brand .mobile-brand-mark,
.oj-brand-mark, .brand-mark, .topbar-brand .brand-mark {
  background: linear-gradient(145deg, #1ba7a0, #176b83) !important;
  box-shadow: 0 8px 22px rgba(13,119,119,.2) !important;
}
.public-nav a:hover, .public-nav a.current {
  border-bottom-color: #168a87 !important;
  background: rgba(22,138,135,.06) !important;
}
.public-nav a.current::after { background: linear-gradient(90deg, #168a87, #48c8bc) !important; }
.public-hero h1 span,
.oj-public-hero h1 em,
.auth-visual-content h1 span,
.welcome-copy h1 span,
.fj-home-intro-copy h1 span {
  color: transparent !important;
  background: linear-gradient(100deg, #48c8bc 0%, #3478c8 62%, #e6a84c 100%) !important;
  -webkit-background-clip: text !important;
  background-clip: text !important;
}
.public-kicker span, .public-panel-kicker, .public-side-heading,
.announcement-side, .public-demo-link, .public-row-action,
.public-table-footer button, .public-empty svg, .public-info-icon,
.oj-demo-link, .oj-text-action, .oj-contest-title:hover,
.oj-app-shell .question-paper-link, .paper-preview a,
.dashboard-eyebrow, .dashboard-next-link, .dashboard-no-next svg,
.dashboard-list-heading .eyebrow, .empty-graphic, .tip-symbol,
.fj-home-intro-features article > span,
.welcome-demo-link, .welcome-mini-stats div,
.registration-radio, .designer-role {
  color: #168a87 !important;
}
.metric-icon.violet, .oj-stat-icon.violet, .public-auth-icon,
.public-guide-step > span, .public-info-icon, .welcome-score-icon,
.welcome-features article > span, .registration-option-icon,
.oj-stat-icon.violet {
  color: #168a87 !important;
  background: rgba(22,138,135,.12) !important;
  border-color: rgba(22,138,135,.24) !important;
}
.tip-symbol, .public-auth-icon, .public-guide-step > span,
.welcome-score-icon, .welcome-features article > span,
.registration-option-icon {
  background: rgba(22,138,135,.12) !important;
}
.dashboard-list-heading h2::before {
  background: linear-gradient(180deg, #48c8bc, #168a87) !important;
}
.public-hero, .public-site {
  background-image:
    radial-gradient(ellipse at 88% 6%, rgba(22,138,135,.11), transparent 34rem),
    radial-gradient(ellipse at 8% 48%, rgba(52,120,200,.07), transparent 32rem) !important;
}
.public-hero::before {
  background-image:
    linear-gradient(rgba(72,200,188,.09) 1px, transparent 1px),
    linear-gradient(90deg, rgba(72,200,188,.09) 1px, transparent 1px) !important;
}
.welcome-orbit { border-color: rgba(22,138,135,.22) !important; }
.registration-options button.selected {
  border-color: #168a87 !important;
  background: rgba(22,138,135,.09) !important;
  box-shadow: 0 0 0 1px rgba(22,138,135,.22) !important;
}
.live-toggle input { accent-color: #168a87 !important; }
.fj-contest-id {
  border-color: rgba(22,138,135,.28) !important;
  color: #168a87 !important;
  background: rgba(22,138,135,.08) !important;
}
.fj-landing-shortcut-grid button:hover {
  border-color: color-mix(in srgb, #168a87 38%, var(--line)) !important;
  box-shadow: 0 16px 36px rgba(13,119,119,.09) !important;
}
.fj-landing-shortcut-grid button > span {
  color: #168a87 !important;
  background: rgba(22,138,135,.12) !important;
}
.public-review-screen .leaderboard-panel,
.public-review-screen .public-question-panel { border-color: var(--line); }

/* Reassign the former purple topic badges/cards to the Code Axe blue/teal palette. */
.exam-card--geometry {
  --contest-accent: #3478c8 !important;
  --contest-accent-soft: rgba(52,120,200,.14) !important;
  --contest-shadow: rgba(52,120,200,.14) !important;
}
.exam-card--mathematics {
  --contest-accent: #168a87 !important;
  --contest-accent-soft: rgba(22,138,135,.14) !important;
  --contest-shadow: rgba(22,138,135,.14) !important;
}
.contest-tag--geometry {
  color: #3478c8 !important;
  background: rgba(52,120,200,.12) !important;
  border-color: rgba(52,120,200,.25) !important;
}
.contest-tag--mathematics {
  color: #168a87 !important;
  background: rgba(22,138,135,.12) !important;
  border-color: rgba(22,138,135,.25) !important;
}
.designer-role {
  color: #3478c8 !important;
  background: rgba(52,120,200,.12) !important;
  border-color: rgba(52,120,200,.24) !important;
}

/* Purple logo/avatar gradients in older UI fragments. */
.participant-avatar, .fj-participant-avatar {
  background: linear-gradient(145deg, #48c8bc, #176f86) !important;
}
.oj-public-contest-actions button.primary {
  border-color: rgba(22,138,135,.27) !important;
  background: rgba(22,138,135,.13) !important;
  color: #168a87 !important;
}
.oj-app-shell button:focus-visible, .oj-public-home button:focus-visible,
.oj-public-home a:focus-visible, .auth-shell button:focus-visible,
.auth-shell a:focus-visible {
  outline-color: rgba(22,138,135,.72) !important;
}
"""

css += r"""/* Residual accent cleanup: auth, hero details and probability topic. */
.public-hero::after {
  border-color: rgba(22,138,135,.19) !important;
  box-shadow: 0 0 0 35px rgba(22,138,135,.035), 0 0 0 72px rgba(22,138,135,.025) !important;
}
.public-hero-actions .button.primary:hover,
.redesign-shell .button.primary:hover,
.auth-form-wrap .button.primary:hover {
  box-shadow: 0 12px 30px rgba(22,138,135,.25) !important;
}
.fj-auth-visual {
  background:
    radial-gradient(ellipse at 18% 15%,rgba(22,138,135,.36),transparent 28rem),
    radial-gradient(ellipse at 90% 92%,rgba(52,120,200,.20),transparent 25rem),
    linear-gradient(145deg,#10282b,#111f28 76%) !important;
}
.fj-auth-visual::after {
  border-color: rgba(72,200,188,.18) !important;
  box-shadow: 0 0 0 35px rgba(72,200,188,.035),0 0 0 75px rgba(72,200,188,.025) !important;
}
.fj-auth-eyebrow, .auth-kicker { color: #48c8bc !important; }
.exam-card--probability {
  --contest-accent: #168a87 !important;
  --contest-accent-soft: rgba(22,138,135,.14) !important;
  --contest-shadow: rgba(22,138,135,.14) !important;
}
.contest-tag--probability {
  color: #168a87 !important;
  background: rgba(22,138,135,.12) !important;
  border-color: rgba(22,138,135,.25) !important;
}
"""

css_path.write_text(css, encoding="utf-8")

print("Applied Code Axe naming and final visual system.")
