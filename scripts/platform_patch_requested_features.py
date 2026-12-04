#!/usr/bin/env python3
"""Final requested Code Axe contest and posts UX fixes."""
from pathlib import Path
import re

app_path = Path("src/App.tsx")
css_path = Path("src/style.css")
s = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    return source.replace(old, new, 1)

# 1) Restore the publication toggle in the redesigned contest-manager overview.
admin_start = s.find("function AdminPage(")
admin_end = s.find("\nfunction ", admin_start + 10)
if admin_start < 0 or admin_end < 0:
    raise SystemExit("AdminPage component was not found.")
admin = s[admin_start:admin_end]
head_end = admin.find("}: {")
if head_end < 0:
    raise SystemExit("AdminPage props boundary was not found.")
head = admin[:head_end]
props = admin[head_end:]
if "onTogglePublish" not in head:
    if "onDeleteExam," not in head:
        raise SystemExit("AdminPage publication callback insertion point was not found.")
    head = head.replace("onDeleteExam,", "onDeleteExam, onTogglePublish,", 1)
if "onTogglePublish:" not in props:
    type_anchor = "onDeleteExam: (exam: Exam) => void;"
    if type_anchor not in props:
        raise SystemExit("AdminPage publication callback type insertion point was not found.")
    props = props.replace(type_anchor, type_anchor + " onTogglePublish: (exam: Exam) => void;", 1)
admin = head + props

edit_button = '<button className="button soft small" onClick={() => { onEditExam(exam); setAdminView(\'builder\') }}>ویرایش</button>'
publish_button = """<button type="button" className="button soft small fj-admin-publication-toggle" title={exam.is_published ? 'لغو انتشار مسابقه' : 'انتشار مسابقه'} onClick={() => onTogglePublish(exam)}><ShieldCheck size={15}/>{exam.is_published ? 'لغو انتشار' : 'انتشار'}</button>"""
if "fj-admin-publication-toggle" not in admin:
    admin = replace_once(admin, edit_button, edit_button + "\n          " + publish_button, "contest publication button")
s = s[:admin_start] + admin + s[admin_end:]

# Ensure the existing, database-backed publication callback reaches AdminPage.
if "onTogglePublish={toggleExamPublish}" not in s:
    call = re.search(r"<AdminPage\b[\s\S]*?/>", s)
    if not call:
        raise SystemExit("AdminPage call site was not found.")
    block = call.group(0)
    if "onDeleteExam={deleteExam}" not in block:
        raise SystemExit("AdminPage delete callback insertion point was not found.")
    block = block.replace("onDeleteExam={deleteExam}", "onDeleteExam={deleteExam} onTogglePublish={toggleExamPublish}", 1)
    s = s[:call.start()] + block + s[call.end():]

# 2) Do not render the live-contests partition when it contains no active contests.
dir_start = s.find("function PublicContestDirectory(")
dir_end = s.find("\nfunction ", dir_start + 10)
if dir_start < 0 or dir_end < 0:
    raise SystemExit("PublicContestDirectory component was not found.")
directory = s[dir_start:dir_end]
active_partition = "{partition('در حال برگزاری', 'مسابقه‌هایی که همین حالا در جریان هستند', active, 'active')}"
if "active.length > 0 && partition('در حال برگزاری'" not in directory:
    directory = replace_once(
        directory,
        active_partition,
        "{active.length > 0 && " + active_partition[1:-1] + "}",
        "hide empty active-contests section",
    )
s = s[:dir_start] + directory + s[dir_end:]

# 3) Let users delete only virtual contests owned by their account.
if "const [virtualDeleteBusyId" not in s:
    s = replace_once(
        s,
        "const [virtualBusy, setVirtualBusy] = useState(false)",
        "const [virtualBusy, setVirtualBusy] = useState(false)\n  const [virtualDeleteBusyId, setVirtualDeleteBusyId] = useState<string | null>(null)",
        "virtual-delete busy state",
    )

delete_handler = r'''  const deleteVirtualContest = async (item: Exam) => {
    const client = supabase
    if (!client || virtualDeleteBusyId) return
    const accepted = window.confirm('شبیه‌سازی «' + item.title + '» و اطلاعات ثبت‌شدهٔ آن حذف شود؟ این کار برگشت‌پذیر نیست.')
    if (!accepted) return
    setVirtualDeleteBusyId(item.id)
    setVirtualError('')
    try {
      const { error } = await client.rpc('delete_my_virtual_contest', {
        p_virtual_exam_id: item.id,
      })
      if (error) {
        setVirtualError('حذف شبیه‌سازی ناموفق بود: ' + error.message)
        return
      }
      setVirtualSessions((current) => current.filter((session) => session.id !== item.id))
      setVirtualError('')
    } catch (error) {
      setVirtualError('حذف شبیه‌سازی ناموفق بود: ' + (error instanceof Error ? error.message : String(error)))
    } finally {
      setVirtualDeleteBusyId(null)
    }
  }

'''
if "const deleteVirtualContest = async" not in s:
    s = replace_once(
        s,
        "  const createVirtualContest = async () => {",
        delete_handler + "  const createVirtualContest = async () => {",
        "virtual-contest deletion handler",
    )

old_open_virtual = """<button type="button" onClick={() => onOpen(item)}>{status === 'upcoming' ? 'زمان‌بندی' : status === 'active' ? 'ورود به مسابقه' : 'مرور نتیجه'} <ArrowLeft size={14} /></button>"""
new_virtual_actions = """<div className="fj-virtual-row-actions">
               <button type="button" onClick={() => onOpen(item)}>{status === 'upcoming' ? 'زمان‌بندی' : status === 'active' ? 'ورود به مسابقه' : 'مرور نتیجه'} <ArrowLeft size={14} /></button>
               <button type="button" className="fj-virtual-delete-action" disabled={virtualDeleteBusyId === item.id || virtualDeleteBusyId !== null} onClick={() => void deleteVirtualContest(item)}><Trash2 size={14}/>{virtualDeleteBusyId === item.id ? 'در حال حذف' : 'حذف'}</button>
             </div>"""
if "fj-virtual-delete-action" not in s:
    s = replace_once(s, old_open_virtual, new_virtual_actions, "virtual delete action")
if 'className="fj-virtual-session-list">{virtualError' not in s:
    s = replace_once(
        s,
        '<div className="fj-virtual-session-list">{virtualSessions.map((item) => {',
        '<div className="fj-virtual-session-list">{virtualError && <p className="fj-virtual-error" role="alert">{virtualError}</p>}{virtualSessions.map((item) => {',
        "virtual session deletion error display",
    )

# 4) Render every published post in a compact Codeforces-like list; mark posts published in
# the last 36 hours, including on the individual article page.
recent_helper = r'''function isRecentBlogPost(post: BlogPost): boolean {
  const publishedAt = new Date(post.published_at || post.created_at).getTime()
  const age = Date.now() - publishedAt
  return Number.isFinite(publishedAt) && age >= 0 && age <= 36 * 60 * 60 * 1000
}

'''
if "function isRecentBlogPost(" not in s:
    blog_start = s.find("function BlogHomePage(")
    if blog_start < 0:
        raise SystemExit("BlogHomePage component was not found.")
    s = s[:blog_start] + recent_helper + s[blog_start:]

blog_start = s.find("function BlogHomePage(")
blog_end = s.find("\nfunction BlogPostPage(", blog_start + 10)
if blog_start < 0 or blog_end < 0:
    raise SystemExit("BlogHomePage component boundaries were not found.")

blog_component = r'''function BlogHomePage({ posts, loading, page, theme, onToggleTheme, onOpenPost, onNavigate, onLogin, isLoggedIn, isAdmin, canManageContests, onBlogAdmin, onVote, embedded = false }: {
  posts: BlogPost[]; loading: boolean; page: Page; theme: 'light' | 'dark'; onToggleTheme: () => void; onOpenPost: (post: BlogPost) => void
  onNavigate: (page: Page) => void; onLogin: () => void; isLoggedIn: boolean; isAdmin: boolean; canManageContests: boolean; onBlogAdmin: () => void
  onVote: (postId: string, vote: 1 | -1 | 0) => Promise<void>; embedded?: boolean
}) {
  return <div className="oj-public-home fj-blog-home fj-posts-page">
    {!embedded && <BlogNavigation page={page} theme={theme} onToggleTheme={onToggleTheme} onNavigate={onNavigate} onLogin={onLogin} isLoggedIn={isLoggedIn} isAdmin={isAdmin} canManageContests={canManageContests} />}
    <main className="fj-blog-main">
      <section className="fj-blog-list-section fj-cf-posts-section">
        <div className="fj-blog-section-head">
          <div><div className="oj-overline">Code Axe · مطالب</div><h1>همهٔ مطالب</h1></div>
          {isAdmin && <button className="button primary small" onClick={onBlogAdmin}><Plus size={15} />مدیریت مطالب</button>}
        </div>
        {loading ? <div className="oj-empty-state"><div className="spinner" /><b>در حال دریافت مطالب...</b></div> : posts.length ? <div className="fj-cf-post-list">
          {posts.map((post) => <article className="fj-cf-post-row" key={post.id}>
            {post.cover_image_url && <img className="fj-cf-post-cover" src={post.cover_image_url} alt="" loading="lazy" referrerPolicy="no-referrer" />}
            <div className="fj-cf-post-main">
              <div className="fj-cf-post-title-line">
                <button type="button" className="fj-cf-post-title" onClick={() => onOpenPost(post)}>{post.title}</button>
                {isRecentBlogPost(post) && <span className="fj-new-post-badge">جدید</span>}
              </div>
              {post.excerpt && <p className="fj-cf-post-excerpt">{post.excerpt}</p>}
              <div className="fj-cf-post-meta">
                <time>{post.published_at ? dateText(post.published_at) : dateText(post.created_at)}</time>
                {(post.tags || []).map((tag) => <span className="fj-cf-post-tag" key={tag}>{tag}</span>)}
              </div>
            </div>
            <div className="fj-cf-post-actions">
              <BlogVoteControls post={post} isLoggedIn={isLoggedIn} onVote={onVote} compact />
              <button type="button" className="fj-cf-post-open" onClick={() => onOpenPost(post)}>ادامهٔ مطلب <ArrowLeft size={14} /></button>
            </div>
          </article>)}
        </div> : <div className="oj-empty-state"><FileText size={28} /><b>هنوز مطلبی منتشر نشده است</b><p>مطالب جدید پس از انتشار در این بخش نمایش داده می‌شوند.</p>{isAdmin && <button className="button primary small" onClick={onBlogAdmin}>مدیریت مطالب</button>}</div>}
      </section>
    </main>
    {!embedded && <footer className="oj-public-footer"><b>Code Axe</b><span>مطالب، آموزش‌ها و اطلاعیه‌ها</span><span>© {new Date().getFullYear()} Code Axe</span></footer>}
  </div>
}
'''
s = s[:blog_start] + blog_component + s[blog_end:]

# Add the same 36-hour marker next to the article title.
article_start = s.find("function BlogPostPage(")
article_end = s.find("\nfunction ", article_start + 10)
if article_start < 0 or article_end < 0:
    raise SystemExit("BlogPostPage component was not found.")
article = s[article_start:article_end]
if "isRecentBlogPost(post)" not in article:
    article = replace_once(
        article,
        "<h1>{post.title}</h1>",
        "<h1 className=\"fj-blog-article-title\">{post.title}{isRecentBlogPost(post) && <span className=\"fj-new-post-badge\">جدید</span>}</h1>",
        "recent badge on article page",
    )
s = s[:article_start] + article + s[article_end:]

# Compact list, red new badge, and responsive row actions.
css += r"""

/* Code Axe requested contest and posts refinements */
.fj-admin-publication-toggle { display:inline-flex; align-items:center; gap:7px; }
.fj-virtual-row-actions { display:flex; align-items:center; flex-wrap:wrap; gap:7px; }
.fj-virtual-session-row .fj-virtual-delete-action { color:#d94855; border-color:rgba(217,72,85,.28); background:rgba(217,72,85,.07); }
.fj-virtual-session-row .fj-virtual-delete-action:disabled { opacity:.55; cursor:wait; }
.fj-posts-page .fj-blog-hero { display:none !important; }
.fj-posts-page .fj-blog-main { width:min(1180px,100%); max-width:1180px; margin:0 auto; padding:clamp(16px,3vw,30px) clamp(14px,3vw,30px) 48px; }
.fj-posts-page .fj-blog-list-section { margin-top:0 !important; }
.fj-posts-page .fj-blog-section-head { margin:0 0 14px; padding:0 2px 12px; border-bottom:1px solid var(--line); }
.fj-posts-page .fj-blog-section-head h1 { margin:5px 0 0; font-size:clamp(20px,2.4vw,27px); font-weight:950; }
.fj-cf-post-list { display:grid; overflow:hidden; border:1px solid var(--line); border-radius:14px; background:var(--panel); }
.fj-cf-post-row { display:grid; grid-template-columns:minmax(0,1fr) auto; align-items:center; gap:18px; padding:17px 20px; border-bottom:1px solid var(--line); }
.fj-cf-post-row:last-child { border-bottom:0; }
.fj-cf-post-main { min-width:0; }
.fj-cf-post-title-line { display:flex; align-items:center; flex-wrap:wrap; gap:8px; }
.fj-cf-post-title { max-width:100%; padding:0; border:0; background:none; color:var(--text); text-align:right; font:inherit; font-size:14px; font-weight:900; line-height:1.8; cursor:pointer; }
.fj-cf-post-title:hover { color:var(--oj-accent, currentColor); }
.fj-cf-post-excerpt { margin:5px 0 9px; color:var(--muted); font-size:11px; line-height:1.9; }
.fj-cf-post-meta { display:flex; align-items:center; flex-wrap:wrap; gap:7px 12px; color:var(--muted); font-size:10px; }
.fj-cf-post-tag { padding:3px 8px; border:1px solid var(--line); border-radius:6px; background:var(--panel-2); }
.fj-cf-post-cover { width:68px; height:58px; object-fit:cover; border-radius:9px; }
.fj-cf-post-actions { display:flex; align-items:center; justify-content:flex-end; gap:9px; }
.fj-cf-post-open { display:inline-flex; align-items:center; gap:5px; padding:8px 10px; border:1px solid var(--line); border-radius:9px; background:var(--panel-2); color:var(--text); font:inherit; font-size:10px; font-weight:850; white-space:nowrap; cursor:pointer; }
.fj-cf-post-open:hover { border-color:color-mix(in srgb,var(--oj-accent, currentColor) 42%,var(--line)); }
.fj-new-post-badge { display:inline-flex; align-items:center; justify-content:center; padding:3px 8px; border:1px solid rgba(220,53,69,.28); border-radius:999px; background:rgba(220,53,69,.11); color:#dc3545; font-size:9px; font-weight:950; line-height:1.5; white-space:nowrap; }
.fj-blog-article-title { display:flex; align-items:center; flex-wrap:wrap; gap:10px; }
@media(max-width:760px) {
  .fj-cf-post-row { grid-template-columns:minmax(0,1fr); gap:11px; padding:14px; }
  .fj-cf-post-cover { width:100%; height:130px; }
  .fj-cf-post-actions { justify-content:space-between; }
}
@media(max-width:430px) {
  .fj-cf-post-title { font-size:13px; }
  .fj-cf-post-actions { flex-wrap:wrap; }
}
"""

app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Applied contest publication toggle, conditional active section, owner-only virtual deletion UI, 36-hour new badges, and Codeforces-style all-post list.")
