from pathlib import Path
import re

app_path = Path('src/App.tsx')
css_path = Path('src/style.css')
s = app_path.read_text(encoding='utf-8')
css = css_path.read_text(encoding='utf-8')


def replace_once(old: str, new: str, label: str, expected: int = 1):
    global s
    count = s.count(old)
    if count != expected:
        raise SystemExit(f'{label}: expected {expected} matches, found {count}')
    s = s.replace(old, new)

# 1) Introduce a dedicated مطالب section and richer post vote data.
s = s.replace("type Page = 'welcome' | 'home' | 'blog-post'", "type Page = 'welcome' | 'home' | 'posts' | 'blog-post'")
s = s.replace(
    "type BlogPost = { id: string; title: string; slug: string; excerpt: string | null; content_html: string; cover_image_url: string | null; published_at: string | null; created_at: string; tags: string[] }",
    "type BlogPost = { id: string; title: string; slug: string; excerpt: string | null; content_html: string; cover_image_url: string | null; published_at: string | null; created_at: string; tags: string[]; upvotes: number; downvotes: number; my_vote: number | null }"
)
s = s.replace("'welcome', 'home', 'blog-post', 'blog-admin'", "'welcome', 'home', 'posts', 'blog-post', 'blog-admin'")
s = s.replace("    if (saved.page === 'dashboard') return 'contests'\n", "")
s = s.replace("      : page === 'contests' || page === 'dashboard' ? 'داشبورد'", "      : page === 'contests' ? 'مسابقات'\n      : page === 'dashboard' ? 'داشبورد'\n      : page === 'posts' ? 'مطالب'")

# Route parsing and canonical URLs: dashboard and contest listing are separate destinations.
replace_once(
    "    if (parts[0] === 'blog' && parts[1]) return { page: 'blog-post', contestNumber: null, authMode: null, blogSlug: decodeURIComponent(parts[1]) }",
    "    if (parts[0] === 'posts') return { page: 'posts', contestNumber: null, authMode: null, blogSlug: null }\n    if (parts[0] === 'blog' && parts[1]) return { page: 'blog-post', contestNumber: null, authMode: null, blogSlug: decodeURIComponent(parts[1]) }",
    'posts route parser'
)
replace_once(
    "    if (parts[0] === 'dashboard') return { page: 'contests', contestNumber: null, authMode: null, blogSlug: null }",
    "    if (parts[0] === 'dashboard') return { page: 'dashboard', contestNumber: null, authMode: null, blogSlug: null }",
    'dashboard route parser'
)
replace_once(
    "    if (page === 'blog-post') return selectedBlog?.slug ? '/blog/' + encodeURIComponent(selectedBlog.slug) : '/home'\n    if (page === 'blog-admin') return '/admin/blogs'\n    if (page === 'dashboard' || page === 'contests') return '/contests'",
    "    if (page === 'blog-post') return selectedBlog?.slug ? '/blog/' + encodeURIComponent(selectedBlog.slug) : '/posts'\n    if (page === 'posts') return '/posts'\n    if (page === 'blog-admin') return '/admin/blogs'\n    if (page === 'dashboard') return '/dashboard'\n    if (page === 'contests') return '/contests'",
    'canonical routes'
)

# 2) Add voting RPC action and a refresh path that keeps article state synchronized.
notify_anchor = """  const notify = (text: string, type: 'success' | 'error' | 'info' = 'info') => {
    setNotice({ text, type })
    window.setTimeout(() => setNotice((current) => current?.text === text ? null : current), 4500)
  }
"""
if notify_anchor not in s:
    raise SystemExit('notify function anchor not found')
vote_actions = notify_anchor + r'''
  const refreshBlogFeed = async () => {
    if (!supabase) return
    const { data, error } = await supabase.rpc('get_public_blog_posts')
    if (error || !Array.isArray(data)) return
    const updated = data as BlogPost[]
    setBlogPosts(updated)
    setSelectedBlog((current) => current ? updated.find((post) => post.id === current.id) || current : current)
  }

  const voteBlogPost = async (postId: string, vote: 1 | -1 | 0) => {
    if (!isLoggedIn || !session?.user.id) {
      notify('برای رأی دادن ابتدا وارد حساب کاربری شوید.', 'info')
      setAuthMode('login')
      setPage('auth')
      return
    }
    if (!supabase) return notify('اتصال به سامانه برقرار نیست.', 'error')
    const { error } = await supabase.rpc('vote_blog_post', { p_post_id: postId, p_vote: vote })
    if (error) return notify('ثبت رأی ناموفق بود: ' + error.message, 'error')
    await refreshBlogFeed()
    notify(vote === 0 ? 'رأی شما برداشته شد.' : 'رأی شما ثبت شد.', 'success')
  }
'''
s = s.replace(notify_anchor, vote_actions, 1)

# Replace the current public home/blog/article components with one shared navigation system,
# a distinct Home page and a dedicated مطالب page with voting controls.
start = s.find('function BlogNavigation(')
end = s.find('\nfunction RichBlogEditor(', start)
if start < 0 or end < 0:
    raise SystemExit('Blog navigation/component block boundaries were not found')
components = r'''function BlogNavigation({ page, theme, onToggleTheme, onNavigate, onLogin, isLoggedIn, isAdmin, canManageContests }: {
  page: Page; theme: 'light' | 'dark'; onToggleTheme: () => void; onNavigate: (page: Page) => void
  onLogin: () => void; isLoggedIn: boolean; isAdmin: boolean; canManageContests: boolean
}) {
  const [menuOpen, setMenuOpen] = useState(false)
  const items: Array<{ page: Page; label: string; icon: ReactNode; protected?: boolean }> = [
    { page: 'home', label: 'خانه', icon: <BookOpen size={18} /> },
    { page: 'dashboard', label: 'داشبورد', icon: <LayoutDashboard size={18} />, protected: true },
    { page: 'contests', label: 'مسابقات', icon: <Trophy size={18} /> },
    { page: 'posts', label: 'مطالب', icon: <FileText size={18} /> },
    ...(isLoggedIn ? [
      { page: 'team' as Page, label: 'تیم و دعوت‌ها', icon: <Users size={18} />, protected: true },
      { page: 'profile' as Page, label: 'پروفایل', icon: <UserRound size={18} />, protected: true },
    ] : []),
    ...(canManageContests ? [{ page: 'admin' as Page, label: isAdmin ? 'مدیریت مسابقه‌ها' : 'طراحی مسابقه', icon: <ShieldCheck size={18} />, protected: true }] : []),
    ...(isAdmin ? [{ page: 'users' as Page, label: 'مدیریت کاربران', icon: <Users size={18} />, protected: true }] : []),
  ]
  const navigate = (target: Page) => {
    setMenuOpen(false)
    if (!isLoggedIn && items.find((item) => item.page === target)?.protected) { onLogin(); return }
    onNavigate(target)
  }
  const renderItems = (mobile = false) => items.map((item) => {
    const active = page === item.page || (item.page === 'posts' && (page === 'blog-post' || page === 'blog-admin'))
    return <button key={item.page} type="button" className={(active ? 'active ' : '') + (mobile ? 'fj-global-mobile-link' : 'fj-global-link')} onClick={() => navigate(item.page)}>
      {item.icon}<span>{item.label}</span>{active && mobile && <span className="fj-global-current-dot" />}
    </button>
  })
  return <header className="oj-public-header fj-global-header">
    <a className="oj-brand" href={import.meta.env.BASE_URL + 'home'} onClick={(event) => { event.preventDefault(); navigate('home') }}>
      <span className="oj-brand-mark"><img src={import.meta.env.BASE_URL + 'fj-logo.svg'} alt="فارسی جاج" /></span>
      <span><b>فارسی جاج</b><small>رقابت، یادگیری، پیشرفت</small></span>
    </a>
    <nav className="fj-global-links" aria-label="بخش‌های سامانه">{renderItems()}</nav>
    <div className="oj-public-actions fj-global-actions">
      <button className="icon-button" onClick={onToggleTheme} aria-label="تغییر پوسته">{theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}</button>
      {isLoggedIn ? <button className="oj-login-button" onClick={() => navigate('profile')}>حساب کاربری</button> : <button className="oj-signup-button" onClick={onLogin}>ورود / ثبت‌نام <ArrowLeft size={15} /></button>}
    </div>
    <button className="fj-global-menu-button" type="button" aria-label={menuOpen ? 'بستن فهرست' : 'باز کردن فهرست'} aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}>{menuOpen ? <XCircle size={21} /> : <Menu size={21} />}</button>
    {menuOpen && <div className="fj-global-mobile-layer">
      <button className="fj-global-mobile-scrim" type="button" aria-label="بستن فهرست" onClick={() => setMenuOpen(false)} />
      <aside className="fj-global-mobile-drawer"><div className="fj-global-mobile-title"><b>بخش‌های سامانه</b><button type="button" onClick={() => setMenuOpen(false)} aria-label="بستن"><XCircle size={19} /></button></div><nav>{renderItems(true)}</nav><div className="fj-global-mobile-foot"><span>{isLoggedIn ? 'وارد حساب کاربری شده‌اید' : 'برای شرکت در مسابقه‌ها وارد شوید'}</span>{!isLoggedIn && <button className="button primary small" onClick={() => { setMenuOpen(false); onLogin() }}>ورود / ثبت‌نام</button>}</div></aside>
    </div>}
  </header>
}

function BlogVoteControls({ post, isLoggedIn, onVote, compact = false }: {
  post: BlogPost; isLoggedIn: boolean; onVote: (postId: string, vote: 1 | -1 | 0) => Promise<void>; compact?: boolean
}) {
  const [busy, setBusy] = useState(false)
  const cast = async (direction: 1 | -1) => {
    if (busy) return
    setBusy(true)
    await onVote(post.id, post.my_vote === direction ? 0 : direction)
    setBusy(false)
  }
  return <div className={'fj-blog-votes' + (compact ? ' compact' : '')} onClick={(event) => event.stopPropagation()}>
    <button type="button" className={post.my_vote === 1 ? 'selected up' : ''} disabled={busy} aria-label="رأی مثبت" aria-pressed={post.my_vote === 1} title={isLoggedIn ? 'رأی مثبت' : 'برای رأی دادن وارد شوید'} onClick={() => void cast(1)}><ThumbsUp size={compact ? 14 : 16} /><span>{fa(post.upvotes || 0)}</span></button>
    <button type="button" className={post.my_vote === -1 ? 'selected down' : ''} disabled={busy} aria-label="رأی منفی" aria-pressed={post.my_vote === -1} title={isLoggedIn ? 'رأی منفی' : 'برای رأی دادن وارد شوید'} onClick={() => void cast(-1)}><ThumbsDown size={compact ? 14 : 16} /><span>{fa(post.downvotes || 0)}</span></button>
  </div>
}

function HomeIntroduction({ onLogin, onRegister }: { onLogin: () => void; onRegister: () => void }) {
  return <section className="fj-home-introduction">
    <div className="fj-home-intro-copy">
      <span className="eyebrow">سامانهٔ رقابت و یادگیری</span>
      <h1>فکر کن. حل کن. <span>پیشرفت کن.</span></h1>
      <p>فارسی جاج فضایی برای برگزاری مسابقه‌های علمی و برنامه‌نویسی، تمرین حل مسئله و دنبال‌کردن مسیر پیشرفت است. در رقابت‌های انفرادی یا تیمی شرکت کن و نتیجهٔ تلاش خودت را در کارنامه ببین.</p>
      <div className="fj-home-intro-actions"><button className="button primary" onClick={onRegister}>مشاهدهٔ مسابقه‌ها <ArrowLeft size={16} /></button><button className="button soft" onClick={onLogin}>ورود به حساب</button></div>
    </div>
    <div className="fj-home-intro-features">
      <article><span><Clock3 size={20} /></span><b>مسابقه‌های زمان‌بندی‌شده</b><p>زمان شروع، پایان و مهلت ثبت‌نام هر رقابت مشخص است.</p></article>
      <article><span><Users size={20} /></span><b>رقابت انفرادی و تیمی</b><p>به‌تنهایی یا همراه اعضای تیمت در مسابقه‌ها شرکت کن.</p></article>
      <article><span><Award size={20} /></span><b>کارنامه و امتیازها</b><p>پس از انتشار نتایج، جزئیات عملکرد و امتیازها را ببین.</p></article>
    </div>
  </section>
}

function HomeLandingPage({ page, theme, onToggleTheme, onNavigate, onLogin, isLoggedIn, isAdmin, canManageContests, exams, embedded = false }: {
  page: Page; theme: 'light' | 'dark'; onToggleTheme: () => void; onNavigate: (page: Page) => void; onLogin: () => void
  isLoggedIn: boolean; isAdmin: boolean; canManageContests: boolean; exams: Exam[]; embedded?: boolean
}) {
  const published = exams.filter((exam) => exam.is_published)
  const upcoming = published.filter((exam) => getStatus(exam, Date.now()) === 'upcoming').length
  const active = published.filter((exam) => getStatus(exam, Date.now()) === 'active').length
  const ended = published.filter((exam) => getStatus(exam, Date.now()) === 'ended').length
  return <div className="oj-public-home fj-landing-page">
    {!embedded && <BlogNavigation page={page} theme={theme} onToggleTheme={onToggleTheme} onNavigate={onNavigate} onLogin={onLogin} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} />}
    <main className="fj-landing-main">
      <div className="fj-landing-overline"><span className="fj-live-dot" />فضایی برای رقابت و رشد علمی</div>
      <HomeIntroduction onLogin={onLogin} onRegister={() => onNavigate(isLoggedIn ? 'contests' : 'contests')} />
      <section className="fj-landing-stats">
        <div><b>{fa(published.length)}</b><span>مسابقهٔ منتشرشده</span></div>
        <div><b>{fa(upcoming)}</b><span>مسابقهٔ آینده</span></div>
        <div><b>{fa(active)}</b><span>در حال برگزاری</span></div>
        <div><b>{fa(ended)}</b><span>مسابقهٔ برگزارشده</span></div>
      </section>
      <section className="fj-landing-shortcuts"><div className="fj-landing-section-heading"><div><span className="eyebrow">شروع سریع</span><h2>از کجا شروع کنیم؟</h2></div><p>بخش موردنظرت را انتخاب کن و مسیرت را ادامه بده.</p></div>
        <div className="fj-landing-shortcut-grid">
          <button onClick={() => onNavigate('dashboard')}><span><LayoutDashboard size={20} /></span><b>داشبورد</b><small>پیگیری مسابقه‌ها و کارنامه</small><ArrowLeft size={16} /></button>
          <button onClick={() => onNavigate('contests')}><span><Trophy size={20} /></span><b>مسابقات</b><small>مشاهدهٔ رقابت‌های آینده و گذشته</small><ArrowLeft size={16} /></button>
          <button onClick={() => onNavigate('posts')}><span><FileText size={20} /></span><b>مطالب</b><small>خواندن آموزش‌ها و اطلاعیه‌ها</small><ArrowLeft size={16} /></button>
          {isLoggedIn && <button onClick={() => onNavigate('team')}><span><Users size={20} /></span><b>تیم و دعوت‌ها</b><small>ساخت تیم و همکاری با دیگران</small><ArrowLeft size={16} /></button>}
        </div>
      </section>
    </main>
    {!embedded && <footer className="oj-public-footer"><b>فارسی جاج</b><span>پلتفرمی برای یادگیری، فکر کردن و رقابت.</span><span>© {new Date().getFullYear()} FarsiJudge</span></footer>}
  </div>
}

function BlogHomePage({ posts, loading, page, theme, onToggleTheme, onOpenPost, onNavigate, onLogin, isLoggedIn, isAdmin, canManageContests, onBlogAdmin, onVote, embedded = false }: {
  posts: BlogPost[]; loading: boolean; page: Page; theme: 'light' | 'dark'; onToggleTheme: () => void; onOpenPost: (post: BlogPost) => void
  onNavigate: (page: Page) => void; onLogin: () => void; isLoggedIn: boolean; isAdmin: boolean; canManageContests: boolean; onBlogAdmin: () => void
  onVote: (postId: string, vote: 1 | -1 | 0) => Promise<void>; embedded?: boolean
}) {
  return <div className="oj-public-home fj-blog-home fj-posts-page">
    {!embedded && <BlogNavigation page={page} theme={theme} onToggleTheme={onToggleTheme} onNavigate={onNavigate} onLogin={onLogin} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} />}
    <main className="fj-blog-main">
      <section className="fj-blog-hero"><div className="oj-overline">مطالب فارسی جاج</div><h1>مطالب و نوشته‌ها</h1><p>آموزش‌ها، یادداشت‌ها و اطلاعیه‌های منتشرشده در فارسی جاج</p></section>
      <section className="fj-blog-list-section"><div className="fj-blog-section-head"><div><div className="oj-overline">کتابخانهٔ مطالب</div><h2>آخرین مطالب</h2></div>{isAdmin && <button className="button primary small" onClick={onBlogAdmin}><Plus size={15} />مدیریت مطالب</button>}</div>
        {loading ? <div className="oj-empty-state"><div className="spinner" /><b>در حال دریافت مطالب...</b></div> : posts.length ? <div className="fj-blog-grid">{posts.map((post) => <article className="fj-blog-card" key={post.id} onClick={() => onOpenPost(post)}>
          {post.cover_image_url && <img className="fj-blog-cover" src={post.cover_image_url} alt="" loading="lazy" referrerPolicy="no-referrer" />}
          <div className="fj-blog-card-body"><div className="fj-blog-tags">{(post.tags || []).map((tag) => <span key={tag}>{tag}</span>)}</div><h3>{post.title}</h3><p>{post.excerpt || 'برای خواندن این مطلب وارد آن شوید.'}</p><div className="fj-blog-card-meta"><span>{post.published_at ? dateText(post.published_at) : dateText(post.created_at)}</span><button onClick={(event) => { event.stopPropagation(); onOpenPost(post) }}>ادامهٔ مطلب <ArrowLeft size={14} /></button></div><BlogVoteControls post={post} isLoggedIn={isLoggedIn} onVote={onVote} compact /></div>
        </article>)}</div> : <div className="oj-empty-state"><FileText size={28} /><b>هنوز مطلبی منتشر نشده است</b><p>مطالب جدید پس از انتشار در این بخش نمایش داده می‌شوند.</p>{isAdmin && <button className="button primary small" onClick={onBlogAdmin}>مدیریت مطالب</button>}</div>}
      </section>
    </main>
    {!embedded && <footer className="oj-public-footer"><b>فارسی جاج</b><span>پلتفرمی برای یادگیری، فکر کردن و رقابت.</span><span>© {new Date().getFullYear()} FarsiJudge</span></footer>}
  </div>
}

function BlogPostPage({ post, page, theme, onToggleTheme, onNavigate, onLogin, isLoggedIn, isAdmin, canManageContests, onVote }: {
  post: BlogPost; page: Page; theme: 'light' | 'dark'; onToggleTheme: () => void; onNavigate: (page: Page) => void; onLogin: () => void
  isLoggedIn: boolean; isAdmin: boolean; canManageContests: boolean; onVote: (postId: string, vote: 1 | -1 | 0) => Promise<void>
}) {
  return <div className="oj-public-home fj-blog-article-page">
    <BlogNavigation page={page} theme={theme} onToggleTheme={onToggleTheme} onNavigate={onNavigate} onLogin={onLogin} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} />
    <main className="fj-blog-article-main"><button className="back-button" onClick={() => onNavigate('posts')}><ArrowLeft size={16} />بازگشت به مطالب</button>
      <article className="fj-blog-article"><div className="fj-blog-tags">{(post.tags || []).map((tag) => <span key={tag}>{tag}</span>)}</div><h1>{post.title}</h1><div className="fj-blog-article-date">{post.published_at ? dateText(post.published_at) : dateText(post.created_at)}</div>
        {post.cover_image_url && <img className="fj-blog-article-cover" src={post.cover_image_url} alt="" referrerPolicy="no-referrer" />}
        {post.excerpt && <p className="fj-blog-article-excerpt">{post.excerpt}</p>}
        <div className="fj-blog-content" dangerouslySetInnerHTML={{ __html: sanitizeBlogHtml(post.content_html) }} />
        <div className="fj-blog-article-vote"><span>این مطلب چقدر برایت مفید بود؟</span><BlogVoteControls post={post} isLoggedIn={isLoggedIn} onVote={onVote} /></div>
      </article>
    </main>
    <footer className="oj-public-footer"><b>فارسی جاج</b><span>© {new Date().getFullYear()} FarsiJudge</span></footer>
  </div>
}
'''
s = s[:start] + components + s[end:]

# 3) Make the standalone contest-directory header use exactly the same persistent navigation.
old_sig = "function PublicContestDirectory({ exams, now, onLogin, onRegister, onOpen, isLoggedIn, registeredIds, onParticipants, onReviewQuestions, onLeaderboard }: {\n  exams: Exam[]; now: number; onLogin: () => void; onRegister: (exam: Exam) => void\n  onOpen: (exam: Exam) => void; isLoggedIn: boolean; registeredIds: string[]\n  onParticipants: (exam: Exam) => void; onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void\n}) {"
new_sig = "function PublicContestDirectory({ exams, now, onLogin, onRegister, onOpen, isLoggedIn, registeredIds, onParticipants, onReviewQuestions, onLeaderboard, page, theme, onToggleTheme, onNavigate, isAdmin, canManageContests, embedded = false }: {\n  exams: Exam[]; now: number; onLogin: () => void; onRegister: (exam: Exam) => void\n  onOpen: (exam: Exam) => void; isLoggedIn: boolean; registeredIds: string[]\n  onParticipants: (exam: Exam) => void; onReviewQuestions: (exam: Exam) => void; onLeaderboard: (exam: Exam) => void\n  page: Page; theme: 'light' | 'dark'; onToggleTheme: () => void; onNavigate: (page: Page) => void; isAdmin: boolean; canManageContests: boolean; embedded?: boolean\n}) {"
replace_once(old_sig, new_sig, 'contest directory props')
old_header = '''  return <div className="oj-public-home">
    <header className="oj-public-header">
      <a className="oj-brand" href={import.meta.env.BASE_URL + 'home'}><span className="oj-brand-mark"><img src={import.meta.env.BASE_URL + 'fj-logo.svg'} alt="فارسی جاج" /></span><span><b>فارسی جاج</b><small>مسابقه‌ها و تمرین</small></span></a>
      <nav className="oj-public-nav"><a href={import.meta.env.BASE_URL + 'home'}>خانه</a><a className="active" href={import.meta.env.BASE_URL + 'contests'}>داشبورد</a></nav>
      <div className="oj-public-actions"><button className="oj-login-button" onClick={onLogin}>{isLoggedIn ? 'حساب کاربری' : 'ورود'}</button>{!isLoggedIn && <button className="oj-signup-button" onClick={onLogin}>ورود / ثبت‌نام <ArrowLeft size={15} /></button>}</div>
    </header>'''
new_header = '''  return <div className={'oj-public-home fj-public-contests' + (embedded ? ' fj-contests-embedded' : '')}>
    {!embedded && <BlogNavigation page={page} theme={theme} onToggleTheme={onToggleTheme} onNavigate={onNavigate} onLogin={onLogin} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} />}'''
replace_once(old_header, new_header, 'contest directory header')

# 4) Distinguish home, contests, dashboard and posts in App routing and rendering.
# Blog articles always render with the full navigation.
old_article = """  if (page === 'blog-post' && selectedBlog) {
    return <BlogPostPage post={selectedBlog} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onHome={() => setPage('home')} onContests={() => setPage('contests')} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={isLoggedIn} />
  }

  if (page === 'home') {
    return <BlogHomePage posts={blogPosts} loading={blogsLoading} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onOpenPost={(post) => { setSelectedBlog(post); setPage('blog-post') }} onContests={() => setPage('contests')} onLogin={() => { setAuthMode('login'); setPage('auth') }} onDashboard={() => setPage('contests')} isLoggedIn={isLoggedIn} isAdmin={isAdmin} onBlogAdmin={() => setPage('blog-admin')} />
  }
"""
new_article = """  if (page === 'blog-post' && selectedBlog) {
    return <BlogPostPage post={selectedBlog} page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} onVote={voteBlogPost} />
  }

  if (!isLoggedIn && page === 'home') {
    return <HomeLandingPage page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={false} isAdmin={false} canManageContests={false} exams={exams} />
  }

  if (!isLoggedIn && page === 'posts') {
    return <BlogHomePage posts={blogPosts} loading={blogsLoading} page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onOpenPost={(post) => { setSelectedBlog(post); setPage('blog-post') }} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={false} isAdmin={false} canManageContests={false} onBlogAdmin={() => setPage('blog-admin')} onVote={voteBlogPost} />
  }
"""
replace_once(old_article, new_article, 'home/posts/article rendering')

# Contest list remains public for guests; authenticated users now see it inside the same app shell.
old_contests = """  if (page === 'contests') {
    return <PublicContestDirectory
      exams={exams} now={now}
      onLogin={() => { if (!isLoggedIn) { setAuthMode('login'); setPage('auth') } }}
      onRegister={(exam) => { if (isLoggedIn) chooseRegistration(exam); else { setAuthMode('register'); setPage('auth') } }}
      onOpen={(exam) => { if (isLoggedIn) openExam(exam); else { setAuthMode('login'); setPage('auth') } }}
      isLoggedIn={isLoggedIn}
      registeredIds={[...myRegistrations, ...myTeamRegistrations]}
      onParticipants={(exam) => { setSelectedParticipantsExam(exam); setPage('participants') }}
      onReviewQuestions={(exam) => { setSelectedPublicExam(exam); setPage('public-questions') }}
      onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}
    />
  }
"""
new_contests = """  if (page === 'contests' && !isLoggedIn) {
    return <PublicContestDirectory
      exams={exams} now={now} page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onNavigate={setPage} isAdmin={false} canManageContests={false}
      onLogin={() => { setAuthMode('login'); setPage('auth') }}
      onRegister={(exam) => { setAuthMode('register'); setPage('auth') }}
      onOpen={() => { setAuthMode('login'); setPage('auth') }}
      isLoggedIn={false} registeredIds={[]}
      onParticipants={(exam) => { setSelectedParticipantsExam(exam); setPage('participants') }}
      onReviewQuestions={(exam) => { setSelectedPublicExam(exam); setPage('public-questions') }}
      onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}
    />
  }
"""
replace_once(old_contests, new_contests, 'guest contest directory')

# Add page content for the unified home, contest listing and مطالب pages for logged-in users.
page_content_anchor = '      <div className="page-content">\n'
if page_content_anchor not in s:
    raise SystemExit('page-content anchor not found')
inside_pages = r'''      <div className="page-content">
        {page === 'home' && <HomeLandingPage page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} exams={exams} embedded />}
        {page === 'contests' && <PublicContestDirectory
          exams={exams} now={now} page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onNavigate={setPage} isAdmin={isAdmin} canManageContests={canManageContests} embedded
          onLogin={() => { setAuthMode('login'); setPage('auth') }} onRegister={chooseRegistration} onOpen={openExam} isLoggedIn={isLoggedIn} registeredIds={[...myRegistrations, ...myTeamRegistrations]}
          onParticipants={(exam) => { setSelectedParticipantsExam(exam); setPage('participants') }} onReviewQuestions={(exam) => { setSelectedPublicExam(exam); setPage('public-questions') }} onLeaderboard={(exam) => { setSelectedPublicExam(exam); setPage('leaderboard') }}
        />}
        {page === 'posts' && <BlogHomePage posts={blogPosts} loading={blogsLoading} page={page} theme={theme} onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')} onOpenPost={(post) => { setSelectedBlog(post); setPage('blog-post') }} onNavigate={setPage} onLogin={() => { setAuthMode('login'); setPage('auth') }} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} onBlogAdmin={() => setPage('blog-admin')} onVote={voteBlogPost} embedded />}
'''
s = s.replace(page_content_anchor, inside_pages, 1)

# Return from blog management to the new مطالب page.
s = s.replace("{page === 'blog-admin' && isAdmin && <BlogAdminPage onBack={() => setPage('home')} onNotify={notify} />}", "{page === 'blog-admin' && isAdmin && <BlogAdminPage onBack={() => setPage('posts')} onNotify={notify} />}")

# Replace desktop + mobile drawer links with one complete, stable destination set.
nav_start = s.find('      <nav className="side-nav" onClick={() => setSidebarOpen(false)}>')
nav_end = s.find('      </nav>', nav_start) + len('      </nav>') if nav_start >= 0 else -1
if nav_start < 0 or nav_end < 0:
    raise SystemExit('application sidebar navigation block not found')
new_nav = r'''      <nav className="side-nav" onClick={() => setSidebarOpen(false)}>
        <button className={page === 'home' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('home')}><BookOpen size={18} />خانه</button>
        <button className={page === 'dashboard' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('dashboard')}><LayoutDashboard size={18} />داشبورد</button>
        <button className={page === 'contests' || page === 'exam' || page === 'registration' || page === 'participants' || page === 'leaderboard' || page === 'public-questions' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('contests')}><Trophy size={18} />مسابقات</button>
        <button className={page === 'posts' || page === 'blog-post' || page === 'blog-admin' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('posts')}><FileText size={18} />مطالب</button>
        {canManageContests && <button className={page === 'admin' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('admin')}><ShieldCheck size={18} />{isAdmin ? 'مدیریت مسابقه‌ها' : 'طراحی مسابقه'}</button>}
        {isAdmin && <button className={page === 'users' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('users')}><Users size={18} />مدیریت کاربران</button>}
        <button className={page === 'team' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('team')}><Users size={18} />تیم و دعوت‌ها{teamInvitations.length > 0 && <span className='team-notification-badge'>{fa(teamInvitations.length)}</span>}</button>
        <button className={page === 'profile' ? 'nav-item selected' : 'nav-item'} onClick={() => setPage('profile')}><UserRound size={18} />پروفایل</button>
      </nav>'''
s = s[:nav_start] + new_nav + s[nav_end:]

# The duplicate two-option topbar switcher is removed; all routes are in the single sticky top navigation.
old_section_nav = '        <nav className="fj-app-section-nav" aria-label="بخش‌های اصلی"><button className=\'fj-nav-home\' onClick={() => setPage(\'home\')}>خانه</button><button className={\'[\'dashboard\',\'contests\',\'exam\',\'registration\'].includes(page) ? \'active\' : \'\'} onClick={() => setPage(\'contests\')}>داشبورد</button></nav>'
s = s.replace(old_section_nav, '')

# Topbar breadcrumb text is correct for every destination; no route should lose navigation after switching.
s = s.replace("<b>{page === 'dashboard' ? 'مسابقه‌ها' : page === 'registration' ?", "<b>{page === 'home' ? 'خانه' : page === 'dashboard' ? 'داشبورد' : page === 'contests' ? 'مسابقات' : page === 'posts' ? 'مطالب' : page === 'registration' ?")

# Update page title labels if an older branch-specific title mapping survived.
s = s.replace("      : page === 'blog-admin' ? 'مدیریت نوشته‌ها'", "      : page === 'blog-admin' ? 'مدیریت مطالب'")
s = s.replace("      : page === 'blog-post' ? 'نوشته'", "      : page === 'blog-post' ? 'مطلب'")

# If a user selects Dashboard, keep that page in the route snapshot rather than redirecting to contests.
s = s.replace("if (['exam', 'registration'].includes(saved.page) && !saved.selectedExam?.id) return 'dashboard'", "if (['exam', 'registration'].includes(saved.page) && !saved.selectedExam?.id) return 'dashboard'")
s = s.replace("if (['leaderboard', 'public-questions'].includes(saved.page) && !saved.selectedPublicExam?.id) return 'dashboard'", "if (['leaderboard', 'public-questions'].includes(saved.page) && !saved.selectedPublicExam?.id) return 'dashboard'")

# Update content language in the admin editor to reflect that the system manages مطالب.
for old, new in (
    ('حذف بلاگ ناموفق بود:', 'حذف مطلب ناموفق بود:'),
    ('ذخیره بلاگ ناموفق بود:', 'ذخیره مطلب ناموفق بود:'),
    ('عنوان و متن بلاگ را کامل کنید.', 'عنوان و متن مطلب را کامل کنید.'),
    ('ذخیره و انتشار بلاگ', 'ذخیره و انتشار مطلب'),
    ('متن بلاگ را اینجا بنویسید...', 'متن مطلب را اینجا بنویسید...'),
    ('تصویر بلاگ', 'تصویر مطلب'),
    ('مدیریت نوشته‌ها جدید', 'مدیریت مطالب جدید'),
):
    s = s.replace(old, new)

# 5) Release-ready global design refresh: persistent top nav, full-width app, right-side drawer, posts and vote styling.
css += r'''

/* FarsiJudge unified navigation and visual system refresh */
:root { --fj-surface-raised: color-mix(in srgb,var(--panel) 95%,var(--bg)); --fj-soft-line: color-mix(in srgb,var(--line) 78%,transparent); }
.oj-app-shell { background:radial-gradient(ellipse at 92% -16%,rgba(126,99,235,.10),transparent 36rem),radial-gradient(ellipse at 0% 40%,rgba(45,173,196,.045),transparent 34rem),var(--bg) !important; }
.oj-app-shell .sidebar { min-height:72px !important; gap:18px !important; padding-inline:clamp(18px,3vw,54px) !important; }
.oj-app-shell .sidebar>.brand { font-weight:950 !important; letter-spacing:-.3px; }
.oj-app-shell .sidebar .side-nav { gap:5px !important; justify-content:center !important; }
.oj-app-shell .sidebar .nav-item { min-height:43px !important; height:43px !important; padding-inline:13px !important; gap:7px !important; font-size:11px !important; font-weight:850 !important; border-radius:11px !important; white-space:nowrap; }
.oj-app-shell .sidebar .nav-item.selected { color:var(--text) !important; background:color-mix(in srgb,var(--oj-accent,#9273ee) 13%,var(--panel)) !important; border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 27%,var(--line)) !important; box-shadow:inset 0 -2px var(--oj-accent,#9273ee) !important; }
.oj-app-shell .sidebar .nav-item:hover { transform:translateY(-1px); border-color:var(--fj-soft-line); }
.oj-app-shell .sidebar-bottom .user-mini { padding-inline:7px !important; border-inline-start:1px solid var(--fj-soft-line) !important; }
.oj-app-shell .main-area { min-height:calc(100svh - 72px) !important; }
.oj-app-shell .topbar { top:72px !important; min-height:58px !important; height:auto !important; padding-inline:clamp(18px,3vw,54px) !important; background:color-mix(in srgb,var(--bg) 88%,transparent) !important; }
.oj-app-shell .topbar .breadcrumb { font-size:11px !important; }
.oj-app-shell .page-content { width:min(1440px,100%) !important; max-width:1440px !important; padding:clamp(22px,3vw,42px) clamp(18px,3vw,50px) 50px !important; }
.oj-app-shell .page-title-row { margin-bottom:22px; }
.oj-app-shell .page-title-row h1,.oj-app-shell .oj-dashboard-heading h1 { font-size:clamp(25px,2.4vw,34px) !important; letter-spacing:-.8px; }
.oj-app-shell .panel-card,.oj-app-shell .panel,.oj-app-shell .fj-admin-user-card,.oj-app-shell .oj-dashboard-hero { border-radius:17px !important; box-shadow:0 10px 32px rgba(0,0,0,.035); }
.oj-app-shell .button,.oj-app-shell button.nav-item { font-weight:820; }
.oj-app-shell .footer { opacity:.78; }

.fj-global-header { position:sticky !important; z-index:140 !important; top:0 !important; display:flex !important; align-items:center !important; gap:clamp(12px,2vw,28px) !important; min-height:74px !important; padding:10px clamp(16px,4vw,58px) !important; border-bottom:1px solid var(--fj-soft-line) !important; background:color-mix(in srgb,var(--panel) 91%,transparent) !important; backdrop-filter:blur(20px) saturate(135%); box-shadow:0 8px 26px rgba(0,0,0,.035); }
.fj-global-header .oj-brand { flex:0 0 auto; gap:11px; }
.fj-global-header .oj-brand-mark { width:42px; height:42px; border-radius:13px; }
.fj-global-header .oj-brand span:last-child { display:flex; flex-direction:column; gap:3px; }
.fj-global-header .oj-brand b { font-size:14px; font-weight:950; }
.fj-global-header .oj-brand small { font-size:9px; color:var(--muted); }
.fj-global-links { flex:1 1 auto; min-width:0; display:flex; align-items:center; justify-content:center; gap:4px; overflow-x:auto; scrollbar-width:none; }
.fj-global-links::-webkit-scrollbar { display:none; }
.fj-global-link { flex:0 0 auto; display:inline-flex; align-items:center; justify-content:center; min-height:42px; padding:0 clamp(10px,1.3vw,17px); gap:7px; border:1px solid transparent; border-radius:11px; background:transparent; color:var(--muted); font:inherit; font-size:11px; font-weight:850; white-space:nowrap; cursor:pointer; transition:background .16s ease,color .16s ease,border-color .16s ease,transform .16s ease; }
.fj-global-link:hover { color:var(--text); background:var(--panel-2); transform:translateY(-1px); }
.fj-global-link.active { color:var(--text); background:color-mix(in srgb,var(--oj-accent,#9273ee) 12%,var(--panel)); border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 25%,var(--line)); box-shadow:inset 0 -2px var(--oj-accent,#9273ee); }
.fj-global-actions { flex:0 0 auto; display:flex; align-items:center; gap:8px; }
.fj-global-menu-button { display:none; align-items:center; justify-content:center; width:42px; height:42px; border:1px solid var(--line); border-radius:12px; background:var(--panel-2); color:var(--text); cursor:pointer; }
.fj-global-mobile-layer { position:fixed; z-index:500; inset:0; direction:rtl; }
.fj-global-mobile-scrim { position:absolute; inset:0; width:100%; height:100%; border:0; background:rgba(7,10,20,.54); }
.fj-global-mobile-drawer { position:absolute; inset-block:0; inset-inline-start:0; width:min(360px,calc(100vw - 42px)); max-width:100%; display:flex; flex-direction:column; padding:20px 16px max(16px,env(safe-area-inset-bottom)); border-inline-start:1px solid var(--line); background:var(--panel); box-shadow:24px 0 70px rgba(0,0,0,.24); animation:fj-drawer-in .2s ease-out; }
@keyframes fj-drawer-in { from { transform:translateX(24px); opacity:.5; } to { transform:translateX(0); opacity:1; } }
.fj-global-mobile-title { display:flex; align-items:center; justify-content:space-between; min-height:48px; margin-bottom:13px; padding:0 4px 12px; border-bottom:1px solid var(--line); }
.fj-global-mobile-title b { font-size:15px; font-weight:950; }
.fj-global-mobile-title button { width:36px; height:36px; display:grid; place-items:center; border:1px solid var(--line); border-radius:10px; background:var(--panel-2); color:var(--muted); }
.fj-global-mobile-drawer nav { display:flex; flex-direction:column; gap:6px; overflow-y:auto; overscroll-behavior:contain; }
.fj-global-mobile-link { width:100%; min-height:50px; display:flex; align-items:center; gap:12px; padding:0 13px; border:1px solid transparent; border-radius:12px; background:transparent; color:var(--muted); text-align:right; font:inherit; font-size:13px; font-weight:850; cursor:pointer; }
.fj-global-mobile-link.active { color:var(--text); background:color-mix(in srgb,var(--oj-accent,#9273ee) 13%,var(--panel)); border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 25%,var(--line)); }
.fj-global-current-dot { width:7px; height:7px; margin-inline-start:auto; border-radius:50%; background:var(--oj-accent,#9273ee); }
.fj-global-mobile-foot { margin-top:auto; padding-top:16px; border-top:1px solid var(--line); color:var(--muted); font-size:10px; }
.fj-global-mobile-foot .button { margin-top:11px; }

.fj-landing-page { min-height:100svh; }
.fj-landing-main { width:min(1320px,100%); margin:0 auto; padding:clamp(25px,5vw,62px) clamp(16px,4vw,54px) 70px; }
.fj-landing-overline { display:flex; justify-content:center; align-items:center; gap:9px; color:var(--muted); font-size:10px; font-weight:850; letter-spacing:.2px; }
.fj-live-dot { width:7px; height:7px; border-radius:50%; background:#39c69a; box-shadow:0 0 0 5px rgba(57,198,154,.12); }
.fj-landing-page .fj-home-introduction { max-width:1100px; margin:0 auto; padding:25px 20px 14px; }
.fj-landing-page .fj-home-intro-copy { max-width:900px; }
.fj-landing-page .fj-home-intro-copy h1 { font-size:clamp(36px,6vw,66px); line-height:1.35; letter-spacing:-1.6px; }
.fj-landing-page .fj-home-intro-copy p { font-size:14px; line-height:2.25; }
.fj-landing-page .fj-home-intro-features { gap:15px; margin-top:36px; }
.fj-landing-page .fj-home-intro-features article { padding:22px; border-radius:17px; box-shadow:0 12px 35px rgba(0,0,0,.035); }
.fj-landing-page .fj-home-intro-features b { font-size:14px; }
.fj-landing-page .fj-home-intro-features p { font-size:11px; }
.fj-landing-stats { width:min(900px,100%); margin:28px auto 0; display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:11px; }
.fj-landing-stats>div { padding:16px 10px; text-align:center; border:1px solid var(--line); border-radius:13px; background:var(--fj-surface-raised); }
.fj-landing-stats b { display:block; font-size:24px; font-weight:950; }
.fj-landing-stats span { display:block; margin-top:4px; color:var(--muted); font-size:10px; }
.fj-landing-shortcuts { margin:56px auto 0; }
.fj-landing-section-heading { display:flex; align-items:flex-end; justify-content:space-between; gap:16px; margin-bottom:17px; }
.fj-landing-section-heading h2 { margin:6px 0 0; font-size:23px; font-weight:950; }
.fj-landing-section-heading p { max-width:450px; margin:0; color:var(--muted); font-size:11px; line-height:1.9; }
.fj-landing-shortcut-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:13px; }
.fj-landing-shortcut-grid button { position:relative; min-height:165px; display:flex; flex-direction:column; align-items:flex-start; gap:9px; padding:19px; border:1px solid var(--line); border-radius:16px; background:var(--panel); color:var(--text); text-align:right; cursor:pointer; box-shadow:0 9px 28px rgba(0,0,0,.025); transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease; }
.fj-landing-shortcut-grid button:hover { transform:translateY(-3px); border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 35%,var(--line)); box-shadow:0 16px 36px rgba(55,40,115,.09); }
.fj-landing-shortcut-grid button>span { width:40px; height:40px; display:grid; place-items:center; border-radius:12px; color:var(--oj-accent,#9273ee); background:color-mix(in srgb,var(--oj-accent,#9273ee) 12%,var(--panel)); }
.fj-landing-shortcut-grid button>b { font-size:14px; font-weight:950; }
.fj-landing-shortcut-grid button>small { color:var(--muted); font-size:10px; }
.fj-landing-shortcut-grid button>svg { position:absolute; inset-inline-end:auto; inset-inline-start:17px; bottom:18px; color:var(--muted); }

.fj-blog-votes { display:flex; align-items:center; gap:7px; direction:ltr; }
.fj-blog-votes button { min-width:66px; min-height:39px; display:inline-flex; align-items:center; justify-content:center; gap:8px; padding:0 12px; border:1px solid var(--line); border-radius:10px; background:var(--panel-2); color:var(--muted); font:inherit; font-size:11px; font-weight:900; cursor:pointer; transition:background .16s ease,border-color .16s ease,color .16s ease,transform .16s ease; }
.fj-blog-votes button:hover:not(:disabled) { transform:translateY(-1px); }
.fj-blog-votes button:disabled { opacity:.58; cursor:wait; }
.fj-blog-votes button.selected.up { color:#229d77; border-color:rgba(34,157,119,.32); background:rgba(34,157,119,.11); }
.fj-blog-votes button.selected.down { color:#dc6873; border-color:rgba(220,104,115,.32); background:rgba(220,104,115,.11); }
.fj-blog-votes.compact { gap:6px; }
.fj-blog-votes.compact button { min-width:56px; min-height:32px; padding:0 8px; gap:6px; font-size:10px; }
.fj-blog-card-meta { flex-wrap:wrap; }
.fj-blog-card-meta>span { flex:1 1 auto; }
.fj-blog-card-meta>.fj-blog-votes { flex:0 0 auto; }
.fj-blog-article-vote { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:14px; margin-top:34px; padding:18px 0 0; border-top:1px solid var(--line); }
.fj-blog-article-vote>span { color:var(--muted); font-size:12px; font-weight:850; }
.fj-posts-page .fj-blog-hero { margin-bottom:33px; }
.fj-posts-page .fj-blog-list-section { margin-top:0; }
.fj-posts-page .fj-blog-card { display:flex; flex-direction:column; min-height:100%; }
.fj-posts-page .fj-blog-card-body { display:flex; flex:1; flex-direction:column; }
.fj-posts-page .fj-blog-card-meta { margin-top:auto; padding-top:14px; }
.fj-embedded-contests { width:100%; }
.fj-embedded-contests .fj-contests-embedded>.oj-public-header,
.fj-embedded-contests .fj-contests-embedded>.oj-public-footer { display:none !important; }
.oj-app-shell .fj-blog-home>.fj-home-header,
.oj-app-shell .fj-blog-home>.oj-public-footer { display:none !important; }
.oj-app-shell .fj-blog-home .fj-blog-main { width:100%; max-width:none; padding:0; }
.oj-app-shell .fj-blog-home .fj-blog-hero { border-radius:17px; padding:clamp(22px,4vw,44px); }
.oj-app-shell .fj-blog-home .fj-blog-list-section { margin-top:25px; }
.oj-app-shell .fj-landing-page { width:100%; min-height:0; }
.oj-app-shell .fj-landing-main { width:100%; padding:0; }
.oj-app-shell .fj-landing-page .fj-home-introduction { padding-top:6px; }
.oj-app-shell .fj-landing-overline { justify-content:flex-start; }
.oj-app-shell .fj-landing-stats { margin-top:22px; }
.oj-app-shell .fj-landing-shortcuts { margin-top:36px; }
.oj-app-shell .fj-landing-section-heading { align-items:flex-start; flex-direction:column; }

@media(max-width:1180px) {
  .oj-app-shell .sidebar { gap:10px !important; padding-inline:14px !important; }
  .oj-app-shell .sidebar .side-nav { justify-content:flex-start !important; overflow-x:auto !important; scrollbar-width:none; }
  .oj-app-shell .sidebar .side-nav::-webkit-scrollbar { display:none; }
  .oj-app-shell .sidebar .nav-item { padding-inline:10px !important; font-size:10px !important; }
  .fj-global-header { gap:10px !important; padding-inline:17px !important; }
  .fj-global-link { padding-inline:10px; font-size:10px; }
}
@media(max-width:950px) {
  .fj-global-header { position:sticky !important; top:0 !important; min-height:62px !important; padding:8px 12px !important; gap:9px !important; }
  .fj-global-header .oj-brand-mark { width:39px; height:39px; }
  .fj-global-header .fj-global-links { display:none !important; }
  .fj-global-menu-button { display:flex !important; flex:0 0 42px; }
  .fj-global-actions { margin-inline-start:auto; }
  .fj-global-actions>.oj-login-button,.fj-global-actions>.oj-signup-button { display:none !important; }
  .fj-landing-main { padding:24px 14px 42px; }
  .fj-landing-page .fj-home-introduction { padding:19px 0 10px; }
  .fj-landing-page .fj-home-intro-copy h1 { font-size:clamp(34px,7vw,53px); }
  .fj-landing-shortcut-grid { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .oj-app-shell .sidebar { width:min(365px,calc(100vw - 36px)) !important; top:58px !important; border-radius:0 0 0 18px !important; }
  .oj-app-shell .sidebar .side-nav { align-items:stretch !important; }
  .oj-app-shell .sidebar .side-nav .nav-item { justify-content:flex-start !important; }
  .oj-app-shell .topbar { top:58px !important; }
  .oj-app-shell .sidebar>.brand { min-height:52px !important; }
  .oj-app-shell .sidebar .nav-item { min-height:49px !important; height:49px !important; font-size:12px !important; }
  .oj-app-shell .main-area { min-height:calc(100svh - 58px) !important; }
}
@media(max-width:620px) {
  .fj-landing-stats { grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; }
  .fj-landing-stats>div { padding:12px 7px; }
  .fj-landing-stats b { font-size:21px; }
  .fj-landing-section-heading p { font-size:10px; }
  .fj-landing-shortcut-grid { gap:9px; }
  .fj-landing-shortcut-grid button { min-height:145px; padding:14px; }
  .fj-blog-votes.compact button { min-width:50px; }
  .fj-blog-article-vote { align-items:flex-start; flex-direction:column; }
  .fj-global-mobile-drawer { width:min(340px,calc(100vw - 28px)); }
}
'''

# Final integration details: import icons, remove the duplicate two-tab header, and keep embedded sections frameless.
s = s.replace("Heading1, Heading2, Heading3, Quote, AlignLeft, Save,", "Heading1, Heading2, Heading3, Quote, AlignLeft, Save, ThumbsUp, ThumbsDown,")
old_section_nav = """        <nav className=\"fj-app-section-nav\" aria-label=\"بخش‌های اصلی\"><button className='fj-nav-home' onClick={() => setPage('home')}>خانه</button><button className={['dashboard','contests','exam','registration'].includes(page) ? 'active' : ''} onClick={() => setPage('contests')}>داشبورد</button></nav>"""
s = s.replace(old_section_nav, '')
for old, new in (
    ('مدیریت نوشته‌ها', 'مدیریت مطالب'),
    ('نوشته‌های قبلی', 'مطالب قبلی'),
    ('نوشته جدید', 'مطلب جدید'),
    ('این نوشته حذف شود؟', 'این مطلب حذف شود؟'),
    ('نوشته حذف شد.', 'مطلب حذف شد.'),
    ('حذف بلاگ ناموفق بود:', 'حذف مطلب ناموفق بود:'),
    ('ذخیره بلاگ ناموفق بود:', 'ذخیره مطلب ناموفق بود:'),
    ('عنوان و متن بلاگ را کامل کنید.', 'عنوان و متن مطلب را کامل کنید.'),
    ('ذخیره و انتشار بلاگ', 'ذخیره و انتشار مطلب'),
    ('متن بلاگ را اینجا بنویسید...', 'متن مطلب را اینجا بنویسید...'),
    ('تصویر بلاگ', 'تصویر مطلب'),
    ('مدیریت نوشته‌ها جدید', 'مدیریت مطالب جدید'),
):
    s = s.replace(old, new)
css += "\n.oj-app-shell .fj-public-contests.fj-contests-embedded > .oj-public-footer { display:none !important; }\n"

# Ensure the new page route is serialized correctly and app nav labels match the active page.
s = s.replace("if (page === 'home' || page === 'welcome') return '/home'", "if (page === 'home' || page === 'welcome') return '/home'")
s = s.replace("if (page === 'dashboard') return '/dashboard'", "if (page === 'dashboard') return '/dashboard'")

app_path.write_text(s, encoding='utf-8')
css_path.write_text(css, encoding='utf-8')
print('Applied unified navigation, separate Dashboard/contests/posts routes, and blog voting UI.')