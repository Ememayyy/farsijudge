from pathlib import Path
import re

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


# 1) The Home page must not advertise login to an already authenticated user.
old_sig = "function HomeIntroduction({ onLogin, onRegister }: { onLogin: () => void; onRegister: () => void }) {"
new_sig = "function HomeIntroduction({ onLogin, onRegister, isLoggedIn }: { onLogin: () => void; onRegister: () => void; isLoggedIn: boolean }) {"
once(old_sig, new_sig, "home introduction props")
once(
    '<button className="button soft" onClick={onLogin}>ورود به حساب</button>',
    '{!isLoggedIn && <button className="button soft" onClick={onLogin}>ورود به حساب</button>}',
    "hide Home login button for authenticated users",
)
once(
    "<HomeIntroduction onLogin={onLogin} onRegister={() => onNavigate(isLoggedIn ? 'contests' : 'contests')} />",
    "<HomeIntroduction onLogin={onLogin} onRegister={() => onNavigate('contests')} isLoggedIn={isLoggedIn} />",
    "pass login state to Home introduction",
)


# 2) Put the guest mobile drawer outside the sticky header. A backdrop-filter on the
# header creates a containing block for fixed descendants and was constraining the drawer.
nav_start = s.find("function BlogNavigation(")
nav_end = s.find("\nfunction BlogVoteControls(", nav_start)
if nav_start < 0 or nav_end < 0:
    raise SystemExit("BlogNavigation component boundaries not found.")
nav = s[nav_start:nav_end]
nav = nav.replace(
    '  return <header className="oj-public-header fj-global-header">',
    '  return <>\n  <header className="oj-public-header fj-global-header">',
    1,
)
drawer_anchor = '    {menuOpen && <div className="fj-global-mobile-layer">'
if nav.count(drawer_anchor) != 1:
    raise SystemExit("Guest mobile drawer anchor not found exactly once.")
nav = nav.replace(drawer_anchor, '  </header>\n  {menuOpen && <div className="fj-global-mobile-layer">', 1)
tail_anchor = "    </div>}\n  </header>\n}"
if nav.count(tail_anchor) != 1:
    raise SystemExit("Guest mobile drawer closing structure did not match.")
nav = nav.replace(tail_anchor, "  </div>}\n  </>\n}", 1)
s = s[:nav_start] + nav + s[nav_end:]

# 3) Restore contest-page access for registered users and bring back cancel registration
# directly inside the مسابقات list, not only in the dashboard.
dir_start = s.find("function PublicContestDirectory(")
dir_body_start = s.find(") {", dir_start)
if dir_start < 0 or dir_body_start < 0:
    raise SystemExit("PublicContestDirectory component not found.")
dir_sig = s[dir_start:dir_body_start + 3]
if "unregisterableIds" not in dir_sig:
    dir_sig = dir_sig.replace(
        "onReviewQuestions, onLeaderboard, page, theme",
        "onReviewQuestions, onLeaderboard, onUnregister, unregisterableIds, page, theme",
        1,
    )
    dir_sig = dir_sig.replace(
        "onParticipants: (exam: Exam) => void; onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void",
        "onParticipants: (exam: Exam) => void; onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void\n"
        "  onUnregister: (exam: Exam) => void; unregisterableIds: string[]",
        1,
    )
    s = s[:dir_start] + dir_sig + s[dir_body_start + 3:]

once(
    "  const registered = new Set(registeredIds)\n  const renderRows",
    "  const registered = new Set(registeredIds)\n  const unregisterable = new Set(unregisterableIds)\n  const renderRows",
    "contest directory unregisterable set",
)
once(
    "    const isRegistered = registered.has(exam.id)\n    return <article className=\\"oj-public-contest-row\\"",
    "    const isRegistered = registered.has(exam.id)\n    const canUnregister = unregisterable.has(exam.id)\n    return <article className=\\"oj-public-contest-row\\"",
    "contest row registration permissions",
)
once(
    "{status === 'upcoming' && <button className=\\"primary\\" onClick={() => onRegister(exam)}>{isRegistered ? 'مدیریت ثبت‌نام' : 'ثبت‌نام'} <ArrowLeft size={14} /></button>}",
    "{status === 'upcoming' && (isRegistered ? <><button className=\\"soft fj-contest-open-upcoming\\" onClick={() => onOpen(exam)}>مشاهدهٔ مسابقه <ArrowLeft size={14} /></button>{canUnregister && <button className=\\"fj-contest-unregister-action\\" onClick={() => onUnregister(exam)}>لغو ثبت‌نام</button>}</> : <button className=\\"primary\\" onClick={() => onRegister(exam)}>ثبت‌نام <ArrowLeft size={14} /></button>)}",
    "restore upcoming contest access and unregister controls",
)
once(
    "{status === 'active' && <button className=\\"primary\\" onClick={() => onOpen(exam)}>{isRegistered ? 'ورود به مسابقه' : 'مشاهدهٔ جزئیات'} <ArrowLeft size={14} /></button>}",
    "{status === 'active' && <button className=\\"primary fj-contest-enter-button\\" onClick={() => onOpen(exam)}>{isRegistered ? 'ورود به مسابقه' : 'مشاهدهٔ جزئیات'} <ArrowLeft size={14} /></button>}",
    "restore visible active contest entry button",
)

# Pass the restored handler to the authenticated embedded list.
once(
    "onLogin={() => { setAuthMode('login'); setPage('auth') }} onRegister={chooseRegistration} onOpen={openExam} isLoggedIn={isLoggedIn} registeredIds={[...myRegistrations, ...myTeamRegistrations]}",
    "onLogin={() => { setAuthMode('login'); setPage('auth') }} onRegister={chooseRegistration} onOpen={openExam} onUnregister={unregisterFromExam} unregisterableIds={[...myRegistrations, ...(team?.role === 'captain' ? myTeamRegistrations : [])]} isLoggedIn={isLoggedIn} registeredIds={[...myRegistrations, ...myTeamRegistrations]}",
    "wire unregister into embedded contest directory",
)

# The guest-only list has no registrations and must still satisfy the same component API.
guest_call = "onOpen={() => { setAuthMode('login'); setPage('auth') }}\n      isLoggedIn={false} registeredIds={[]}"
if guest_call in s:
    s = s.replace(
        guest_call,
        "onOpen={() => { setAuthMode('login'); setPage('auth') }} onUnregister={() => {}} unregisterableIds={[]}\n      isLoggedIn={false} registeredIds={[]}",
        1,
    )


# 4) Captain-only team member removal and team dissolution.
team_start = s.find("function TeamPage(")
team_end = s.find("\nfunction ProfilePage(", team_start)
if team_start < 0 or team_end < 0:
    raise SystemExit("TeamPage component boundaries not found.")
team = s[team_start:team_end]
team = team.replace(
    "onInvite, onRespond }: {",
    "onInvite, onRespond, onRemoveMember, onDissolveTeam }: {",
    1,
)
team = team.replace(
    "  onRespond: (id: string, accept: boolean) => void\n}) {",
    "  onRespond: (id: string, accept: boolean) => void\n"
    "  onRemoveMember: (userId: string) => void; onDissolveTeam: () => void\n}) {",
    1,
)
member_role = '<span className="role-pill">{member.role === \\'captain\\' ? \\'کاپیتان\\' : \\'عضو\\'}</span>'
if team.count(member_role) != 1:
    raise SystemExit("Team member role label anchor not found exactly once.")
team = team.replace(
    member_role,
    member_role + "{team.role === 'captain' && member.role === 'member' && <button type=\\"button\\" className=\\"fj-team-remove-member\\" disabled={busy} onClick={() => onRemoveMember(member.user_id)}>حذف از تیم</button>}",
    1,
)
team_note = "{team.role === 'captain' && <p className=\\"muted small\\">هر تیم حداکثر یک کاپیتان و سه عضو دیگر دارد. پس از ثبت‌نام تیم در آزمون پیش‌رو، ترکیب اعضا تا پایان آزمون ثابت می‌ماند.</p>}"
if team.count(team_note) != 1:
    raise SystemExit("Team captain guidance anchor not found exactly once.")
team = team.replace(
    team_note,
    team_note + "\n"
    "      {team.role === 'captain' && <div className=\\"fj-team-dissolve-row\\"><div><b>انحلال تیم</b><small>اعضای تیم و دعوت‌های باز حذف می‌شوند؛ سابقهٔ مسابقه‌ها و نتایج قبلی حفظ خواهد شد.</small></div><button type=\\"button\\" className=\\"fj-team-dissolve-button\\" disabled={busy} onClick={onDissolveTeam}>انحلال تیم</button></div>}",
    1,
)
s = s[:team_start] + team + s[team_end:]

handler_anchor = "  const respondToInvitation = async (id: string, accept: boolean) => {"
handlers = """  const removeTeamMember = async (userId: string) => {
    if (!supabase || teamBusy || team?.role !== 'captain') return
    const member = teamMembers.find((item) => item.user_id === userId)
    if (!member || member.role !== 'member') return
    if (!window.confirm('عضو «' + member.full_name + '» از تیم حذف شود؟')) return
    setTeamBusy(true)
    try {
      const { error } = await supabase.rpc('remove_team_member', { p_user_id: userId })
      if (error) {
        notify('حذف عضو انجام نشد: ' + error.message, 'error')
        return
      }
      notify('عضو از تیم حذف شد.', 'success')
      await loadMainData()
    } finally {
      setTeamBusy(false)
    }
  }

  const dissolveTeam = async () => {
    if (!supabase || teamBusy || team?.role !== 'captain') return
    if (!window.confirm('تیم «' + team.name + '» منحل شود؟ اعضا جدا می‌شوند و دعوت‌های باز لغو خواهند شد. سابقهٔ مسابقه‌ها و نتایج قبلی باقی می‌ماند.')) return
    setTeamBusy(true)
    try {
      const { error } = await supabase.rpc('dissolve_team')
      if (error) {
        notify('انحلال تیم انجام نشد: ' + error.message, 'error')
        return
      }
      notify('تیم منحل شد و سابقهٔ مسابقه‌های قبلی حفظ شد.', 'success')
      await loadMainData()
    } finally {
      setTeamBusy(false)
    }
  }

"""
if s.count(handler_anchor) != 1:
    raise SystemExit("Team invitation response handler anchor not found.")
s = s.replace(handler_anchor, handlers + handler_anchor, 1)

once(
    "onCreate={createTeam} onInvite={inviteToTeam} onRespond={respondToInvitation} />",
    "onCreate={createTeam} onInvite={inviteToTeam} onRespond={respondToInvitation} onRemoveMember={removeTeamMember} onDissolveTeam={dissolveTeam} />",
    "wire captain team management handlers",
)


# 5) CSS isolation for mobile navigation and clear team management controls.
css = css.replace(
    "backdrop-filter:blur(20px) saturate(135%);",
    "backdrop-filter:none; -webkit-backdrop-filter:none;",
)
css += r"""

/* Guest mobile navigation: keep the fixed drawer independent from the sticky header. */
.fj-global-header { overflow:visible !important; backdrop-filter:none !important; -webkit-backdrop-filter:none !important; }
.fj-global-mobile-layer {
  position:fixed !important; z-index:9999 !important; inset:0 !important;
  width:100vw !important; height:100vh !important; height:100dvh !important;
  overflow:hidden !important; isolation:isolate; box-sizing:border-box;
}
.fj-global-mobile-layer * { box-sizing:border-box; }
.fj-global-mobile-scrim { position:absolute !important; inset:0 !important; width:100% !important; height:100% !important; }
.fj-global-mobile-drawer {
  position:absolute !important; inset-block:0 !important; inset-inline-start:0 !important;
  width:min(360px,calc(100vw - 34px)) !important; height:100% !important; max-height:100% !important;
  overflow-y:auto !important; overscroll-behavior:contain; box-sizing:border-box !important;
}
@media(max-width:950px) {
  .fj-global-header { z-index:140 !important; }
  .fj-global-mobile-layer { z-index:9999 !important; }
}

/* Captain-only controls in the Team section. */
.fj-team-remove-member {
  flex:0 0 auto; min-height:32px; padding:6px 10px; border:1px solid rgba(216,104,115,.28);
  border-radius:9px; color:#d86c75; background:rgba(216,104,115,.075);
  font:inherit; font-size:10px; font-weight:850; cursor:pointer;
}
.fj-team-remove-member:disabled,.fj-team-dissolve-button:disabled { opacity:.5; cursor:wait; }
.fj-team-dissolve-row {
  display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:14px;
  margin-top:18px; padding:15px 16px; border:1px solid rgba(216,104,115,.25);
  border-radius:14px; background:rgba(216,104,115,.045);
}
.fj-team-dissolve-row>div { display:grid; gap:5px; }
.fj-team-dissolve-row b { color:var(--text); font-size:12px; }
.fj-team-dissolve-row small { max-width:540px; color:var(--muted); font-size:10px; line-height:1.9; }
.fj-team-dissolve-button {
  min-height:38px; padding:8px 13px; border:1px solid rgba(216,104,115,.32);
  border-radius:10px; color:#d86c75; background:rgba(216,104,115,.10);
  font:inherit; font-size:11px; font-weight:900; cursor:pointer;
}
.fj-public-registered-label {
  display:inline-flex; align-items:center; min-height:34px; padding:7px 10px; border-radius:10px;
  color:#229d77; background:rgba(34,157,119,.09); border:1px solid rgba(34,157,119,.24);
  font-size:10px; font-weight:850;
}
.fj-contest-open-upcoming { border:1px solid var(--line) !important; }
.fj-contest-enter-button { min-width:136px; }
@media(max-width:620px) {
  .team-member-row { flex-wrap:wrap; }
  .fj-team-remove-member { margin-inline-start:auto; }
  .fj-team-dissolve-row { align-items:stretch; }
  .fj-team-dissolve-button { width:100%; }
}
"""

app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Applied authenticated Home, isolated guest mobile drawer, contest entry/unregistration, and captain team controls.")
