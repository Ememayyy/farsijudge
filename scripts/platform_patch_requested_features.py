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
               <button type="button" className="button soft small" onClick={() => onOpen(item)}>{status === 'upcoming' ? 'زمان‌بندی' : status === 'active' ? 'ورود به مسابقه' : 'بررسی نتیجه'} <ArrowLeft size={14} /></button>
               <button type="button" className="button soft small" disabled={virtualDeleteBusyId === item.id || virtualDeleteBusyId !== null} onClick={() => void deleteVirtualContest(item)}><Trash2 size={14}/>{virtualDeleteBusyId === item.id ? 'در حال حذف' : 'حذف'}</button>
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

# Keep the original articles-page layout. Only retain the 36-hour marker helper.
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

# Use the site's standard button styles for both virtual-contest actions.
css += r"""

/* Code Axe requested virtual-contest button alignment */
.fj-virtual-row-actions { display:flex; align-items:center; flex-wrap:wrap; gap:7px; }
.fj-new-post-badge { display:inline-flex; align-items:center; justify-content:center; padding:3px 8px; border:1px solid rgba(220,53,69,.28); border-radius:999px; background:rgba(220,53,69,.11); color:#dc3545; font-size:9px; font-weight:950; line-height:1.5; white-space:nowrap; }
.fj-blog-article-title { display:flex; align-items:center; flex-wrap:wrap; gap:10px; }
"""

app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Applied contest publication toggle, conditional active section, owner-only virtual deletion UI, 36-hour new badges, and Codeforces-style all-post list.")
