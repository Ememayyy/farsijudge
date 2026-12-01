from pathlib import Path

app_path = Path("src/App.tsx")
css_path = Path("src/style.css")
s = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")


def once(old, new, label, expected=1):
    global s
    count = s.count(old)
    if count != expected:
        raise SystemExit(f"{label}: expected {expected} matches, found {count}")
    s = s.replace(old, new, expected)


# 1) The contests page is the single place for contest discovery and actions.
# Redirect old Dashboard links and saved routes to the contests directory.
once(
    "if (parts[0] === 'dashboard') return { page: 'dashboard', contestNumber: null, authMode: null, blogSlug: null }",
    "if (parts[0] === 'dashboard') return { page: 'contests', contestNumber: null, authMode: null, blogSlug: null }",
    "redirect legacy dashboard URL",
)
s = s.replace(
    "if (saved.page === 'welcome') return 'home'",
    "if (saved.page === 'welcome') return 'home'\n    if (saved.page === 'dashboard') return 'contests'",
)
s = s.replace(
    "if (page === 'dashboard') return '/dashboard'",
    "if (page === 'dashboard') return '/contests'",
)
s = s.replace("setPage('dashboard')", "setPage('contests')")

# Remove the redundant Dashboard entry from the persistent header navigation.
dashboard_global_item = "    { page: 'dashboard', label: 'داشبورد', icon: <LayoutDashboard size={18} />, protected: true },\n"
if s.count(dashboard_global_item) > 1:
    raise SystemExit("Found more than one global Dashboard navigation item.")
s = s.replace(dashboard_global_item, "")

# Remove Dashboard from the signed-in side navigation as well.
dashboard_side_item = """        <button className={page === 'dashboard' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('dashboard')}><LayoutDashboard size={18} />داشبورد</button>
"""
if dashboard_side_item in s:
    s = s.replace(dashboard_side_item, "", 1)

# Remove the duplicate Dashboard shortcut from the home-page shortcut grid.
dashboard_shortcut = """          <button onClick={() => onNavigate('dashboard')}><span><LayoutDashboard size={20} /></span><b>داشبورد</b><small>پیگیری مسابقه‌ها و کارنامه</small><ArrowLeft size={16} /></button>
"""
if dashboard_shortcut in s:
    s = s.replace(dashboard_shortcut, "", 1)

# All contest destinations and actions live in the same list. Keep the action
# controls visually consistent with the older dashboard rows.
css += r"""

/* One consistent contest action row, now used only in the مسابقات directory. */
.oj-public-home .oj-public-contest-actions,
.oj-app-shell .oj-contest-row-actions {
  display:flex !important;
  align-items:center !important;
  justify-content:flex-end !important;
  flex-wrap:wrap !important;
  gap:7px !important;
}
.oj-public-home .oj-public-contest-actions button,
.oj-app-shell .oj-contest-row-actions button {
  min-height:36px !important;
  padding:7px 11px !important;
  border-radius:10px !important;
  font:inherit !important;
  font-size:10px !important;
  font-weight:850 !important;
  line-height:1.35 !important;
  white-space:nowrap;
}
.oj-public-home .oj-public-contest-actions button.primary,
.oj-app-shell .oj-contest-row-actions button.primary {
  border:1px solid color-mix(in srgb,var(--accent) 45%,transparent);
  background:var(--accent);
  color:#fff;
}
.oj-public-home .oj-public-contest-actions button:not(.primary),
.oj-app-shell .oj-contest-row-actions button:not(.primary) {
  border:1px solid var(--line);
  background:var(--panel-2);
  color:var(--text);
}
.oj-public-home .oj-public-contest-actions .fj-contest-unregister-action,
.oj-app-shell .oj-contest-row-actions .fj-contest-unregister-action {
  border:1px solid rgba(216,104,115,.28) !important;
  background:rgba(216,104,115,.075) !important;
  color:#d86c75 !important;
}
.oj-public-home .oj-public-contest-row {
  grid-template-columns:auto minmax(0,1fr) minmax(190px,auto);
  align-items:center;
}
.oj-public-home .oj-public-contest-copy { min-width:0; }
@media(max-width:760px) {
  .oj-public-home .oj-public-contest-row { grid-template-columns:minmax(0,1fr); gap:11px; }
  .oj-public-home .oj-public-contest-indicator { justify-self:start; }
  .oj-public-home .oj-public-contest-actions { justify-content:flex-start !important; }
}
@media(min-width:761px) and (max-width:1050px) {
  .oj-public-home .oj-public-contest-row { grid-template-columns:auto minmax(0,1fr); }
  .oj-public-home .oj-public-contest-actions { grid-column:1 / -1; justify-content:flex-start !important; }
}

/* The home shortcuts adapt to the smaller set after removing the duplicate Dashboard tile. */
.fj-landing-shortcut-grid { grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); }
.oj-app-shell .fj-landing-shortcut-grid { grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); }
"""


# 2) Google OAuth button on the sign-in form.
auth_start = s.find('<div className="auth-form-wrap">')
if auth_start < 0:
    raise SystemExit("Authentication form wrapper not found.")


if "fj-google-auth" not in s:
    google_section = r'''
        {authMode === 'login' && <div className="fj-google-auth">
          <div className="fj-google-divider"><span>یا ورود با</span></div>
          <button
            type="button"
            className="fj-google-button"
            onClick={async () => {
              if (!supabase) {
                notify('اتصال به سامانه در دسترس نیست.', 'error')
                return
              }
              const { error } = await supabase.auth.signInWithOAuth({
                provider: 'google',
                options: {
                  redirectTo: new URL(import.meta.env.BASE_URL, window.location.origin).toString(),
                },
              })
              if (error) notify('ورود با گوگل انجام نشد: ' + error.message, 'error')
            }}
          >
            <svg viewBox="0 0 48 48" aria-hidden="true">
              <path fill="#EA4335" d="M24 9.5c3.3 0 6.2 1.1 8.5 3.3l6.3-6.3C35 2.7 29.9.5 24 .5 14.8.5 6.9 5.8 3 13.5l7.4 5.7C12.2 13.5 17.6 9.5 24 9.5z" transform="translate(0 5)" />
              <path fill="#4285F4" d="M46.1 24.5c0-1.6-.1-3.1-.4-4.5H24v8.5h12.4c-.5 2.7-2 5-4.3 6.5l7 5.4c4.1-3.8 7-9.4 7-15.9z" />
              <path fill="#34A853" d="M10.4 28.7c-1-2.7-1-5.7 0-8.4L3 14.6c-3.9 7.7-3.9 16.9 0 24.6l7.4-5.7z" transform="translate(0 -3)" />
              <path fill="#FBBC05" d="M24 47.5c5.9 0 10.9-1.9 14.6-5.2l-7-5.4c-2 1.3-4.6 2.1-7.6 2.1-6.4 0-11.8-4.3-13.7-10.1L3 34.6C6.9 42.3 14.8 47.5 24 47.5z" transform="translate(0 -4)" />
            </svg>
            ادامه با حساب گوگل
          </button>
        </div>
'''
    # Place the alternate sign-in action inside the existing form branch so it
    # remains a single JSX child when the auth form is rendered conditionally.
    app_shell_start = s.find('return <div className', auth_start)
    while app_shell_start >= 0 and 'app-shell' not in s[app_shell_start:app_shell_start + 220]:
        app_shell_start = s.find('return <div className', app_shell_start + 1)
    if app_shell_start < 0:
        raise SystemExit("Could not locate the main application after the auth page.")
    print("AUTH_REGION_DEBUG_BEGIN")
    print(s[auth_start:app_shell_start][-5000:])
    print("AUTH_REGION_DEBUG_END")
    auth_root_close = s.rfind("</div>", auth_start, app_shell_start)
    auth_wrapper_close = s.rfind("</div>", auth_start, auth_root_close)
    if auth_root_close < 0 or auth_wrapper_close < 0:
        raise SystemExit("Could not locate the closing auth wrapper.")
    s = s[:auth_wrapper_close] + google_section + s[auth_wrapper_close:]

css += r"""

/* Google sign-in */
.fj-google-auth {
  width:100%;
  max-width:660px;
  margin:17px auto 0;
  display:grid;
  gap:12px;
}
.fj-google-divider {
  display:flex;
  align-items:center;
  gap:12px;
  color:var(--muted);
  font-size:10px;
  font-weight:750;
}
.fj-google-divider::before,
.fj-google-divider::after {
  content:"";
  height:1px;
  flex:1;
  background:var(--line);
}
.fj-google-divider span { white-space:nowrap; }
.auth-shell .fj-google-button {
  width:100%;
  min-height:50px;
  display:flex;
  align-items:center;
  justify-content:center;
  gap:11px;
  padding:10px 16px;
  border:1px solid var(--line);
  border-radius:11px;
  background:var(--panel);
  color:var(--text);
  font:inherit;
  font-size:12px;
  font-weight:850;
  cursor:pointer;
  transition:background .16s ease,border-color .16s ease,transform .16s ease,box-shadow .16s ease;
}
.auth-shell .fj-google-button:hover {
  background:var(--panel-2);
  border-color:color-mix(in srgb,var(--accent) 35%,var(--line));
  box-shadow:0 7px 20px rgba(0,0,0,.06);
  transform:translateY(-1px);
}
.fj-google-button svg { width:20px; height:20px; flex:0 0 20px; }
@media(max-width:760px) {
  .fj-google-auth { margin-top:14px; }
  .auth-shell .fj-google-button { min-height:48px; }
}
"""

app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Unified contest actions, removed duplicate dashboard navigation, and added Google OAuth sign-in.")
