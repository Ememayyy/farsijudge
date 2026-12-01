from pathlib import Path

app_path = Path('src/App.tsx')
css_path = Path('src/style.css')
s = app_path.read_text(encoding='utf-8')
css = css_path.read_text(encoding='utf-8')

old = """  if (page === 'participants' && selectedParticipantsExam) {
    return <ContestParticipantsPanel exam={selectedParticipantsExam} onBack={() => { setSelectedParticipantsExam(null); setPage(isLoggedIn ? 'dashboard' : 'contests') }} />
  }

  if (!isLoggedIn && selectedPublicExam && page === 'leaderboard') {
    return <PublicLeaderboardPage exam={selectedPublicExam} onBack={() => { setSelectedPublicExam(null); setPage('home') }} />
  }
  if (!isLoggedIn && selectedPublicExam && page === 'public-questions') {
    return <PublicQuestionPage exam={selectedPublicExam}
      onBack={() => { setSelectedPublicExam(null); setPage('home') }}
      onLeaderboard={() => setPage('leaderboard')} />
  }
"""
new = """  if (!isLoggedIn && page === 'participants' && selectedParticipantsExam) {
    return <div className=\"fj-review-standalone\"><BlogNavigation page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={false} isAdmin={false} canManageContests={false} /><ContestParticipantsPanel exam={selectedParticipantsExam} onBack={() => { setSelectedParticipantsExam(null); setPage('contests') }} /></div>
  }

  if (!isLoggedIn && selectedPublicExam && page === 'leaderboard') {
    return <div className=\"fj-review-standalone\"><BlogNavigation page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={false} isAdmin={false} canManageContests={false} /><PublicLeaderboardPage exam={selectedPublicExam} onBack={() => { setSelectedPublicExam(null); setPage('contests') }} /></div>
  }
  if (!isLoggedIn && selectedPublicExam && page === 'public-questions') {
    return <div className=\"fj-review-standalone\"><BlogNavigation page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={false} isAdmin={false} canManageContests={false} /><PublicQuestionPage exam={selectedPublicExam}
      onBack={() => { setSelectedPublicExam(null); setPage('contests') }}
      onLeaderboard={() => setPage('leaderboard')} /></div>
  }
"""
if old not in s:
    raise SystemExit('standalone participants/review route block not found')
s = s.replace(old, new, 1)

posts_prefix = "        {page === 'posts' && <BlogHomePage posts={blogPosts} loading={blogsLoading} page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onOpenPost={(post) => { setSelectedBlog(post); setPage('blog-post') }} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} onBlogAdmin={() => setPage('blog-admin')} onVote={voteBlogPost} embedded />}\n"
if posts_prefix not in s:
    raise SystemExit('authenticated posts page render not found')
s = s.replace(posts_prefix, posts_prefix + "        {page === 'participants' && selectedParticipantsExam && <ContestParticipantsPanel exam={selectedParticipantsExam} onBack={() => { setSelectedParticipantsExam(null); setPage('contests') }} />}\n", 1)

# Keep the entire destination list visible on desktop and in the right-side mobile drawer.
css += r'''

/* Persistent global navigation on every route, including contest review screens. */
.oj-app-shell .sidebar .side-nav > .nav-item,
.oj-app-shell .sidebar .side-nav > .nav-item:nth-child(n+3) {
  display:flex !important;
  visibility:visible !important;
  opacity:1 !important;
  flex:0 0 auto !important;
}
.oj-app-shell .sidebar .side-nav { overflow:visible !important; }
.oj-app-shell .topbar { min-width:0; }
.fj-review-standalone { min-height:100svh; background:var(--bg); }
.fj-review-standalone > .fj-global-header { width:100%; }
.fj-review-standalone > main { width:min(1320px,100%); margin:0 auto; padding:24px clamp(14px,3vw,42px) 48px; }
.fj-review-standalone .back-button { margin-bottom:18px; }
.fj-posts-page .fj-blog-hero h1 { font-size:clamp(27px,4vw,40px); }
.fj-posts-page .fj-blog-hero p { max-width:760px; line-height:2; }
.oj-app-shell .page-content > * { min-width:0; }
@media (min-width:951px) and (max-width:1280px) {
  .oj-app-shell .sidebar { flex-wrap:wrap !important; height:auto !important; min-height:84px !important; gap:5px 12px !important; padding:8px 12px !important; }
  .oj-app-shell .sidebar .side-nav { flex:1 1 100% !important; width:100% !important; flex-wrap:wrap !important; justify-content:center !important; gap:3px !important; overflow:visible !important; }
  .oj-app-shell .sidebar .nav-item { min-width:max-content !important; padding-inline:8px !important; gap:5px !important; font-size:9px !important; }
  .oj-app-shell .sidebar .nav-item svg { width:15px; height:15px; }
}
@media (max-width:950px) {
  .oj-app-shell .sidebar .side-nav > .nav-item,
  .oj-app-shell .sidebar .side-nav > .nav-item:nth-child(n+3) { display:flex !important; }
  .fj-review-standalone > .fj-global-header { position:sticky !important; top:0 !important; }
  .fj-review-standalone > main { padding-top:16px; }
}
'''
s = s.replace('<h1>مطالب و نوشته‌ها</h1>', '<h1>مطالب فارسی جاج</h1>')
app_path.write_text(s, encoding='utf-8')
css_path.write_text(css, encoding='utf-8')
print('Applied persistent navigation to participant, leaderboard and statement routes.')