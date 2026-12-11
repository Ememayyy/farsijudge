#!/usr/bin/env python3
"""Repair SPA deep links, submission details and private source-code previews."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
app_path = root / "src" / "App.tsx"
css_path = root / "src" / "style.css"
sw_path = root / "public" / "sw.js"
migration_path = root / "supabase" / "migrations" / "028_problem_workflows.sql"

# GitHub Pages serves the app shell at 404.html for deep links. Return the
# successful root shell instead of forwarding a 404 document to the browser.
sw = sw_path.read_text(encoding="utf-8")
old_sw = """        const response = await fetch(request);
        if (response.ok && response.type === 'basic') await cache.put(SHELL_URL, response.clone());
        return response;"""
new_sw = """        // Client-side routes must always receive the app shell, not a GitHub Pages 404.
        const cached = await cache.match(SHELL_URL);
        if (cached) return cached;
        try {
          const shell = await fetch(SHELL_URL, { cache: 'no-store' });
          if (shell.ok && shell.type === 'basic') {
            await cache.put(SHELL_URL, shell.clone());
            return shell;
          }
        } catch { /* Fall through to the requested navigation as a last resort. */ }
        const response = await fetch(request);
        if (response.status === 404) {
          const fallback = await cache.match(SHELL_URL);
          if (fallback) return fallback;
        }
        if (response.ok && response.type === 'basic') await cache.put(SHELL_URL, response.clone());
        return response;"""
if old_sw in sw:
    sw = sw.replace(old_sw, new_sw, 1)
    sw_path.write_text(sw, encoding="utf-8")
elif "if (response.status === 404)" not in sw:
    raise SystemExit("Service worker navigation response anchor not found.")

# Force existing clients to install this worker revision instead of continuing
# with a previously active/cached worker script.
old_cache_name = "const CACHE_NAME = 'code-axe-shell-v2';"
new_cache_name = "const CACHE_NAME = 'code-axe-shell-v4';"
if old_cache_name in sw:
    sw = sw.replace(old_cache_name, new_cache_name, 1)
elif new_cache_name not in sw:
    raise SystemExit("Service worker cache version anchor not found.")
sw_path.write_text(sw, encoding="utf-8")

# Replace every old registration block with one versioned root-scope worker.
index_path = root / "index.html"
index_html = index_path.read_text(encoding="utf-8")
# Remove the legacy relative worker registration even if it is outside a
# conventional inline <script> block in the source HTML template.
index_html = re.sub(
    r"""navigator\.serviceWorker\.register\(\s*[\'"]\./sw\.js[\'"][\s\S]{0,300}?\)\.catch\(\(\)\s*=>\s*\{\}\);?""",
    "",
    index_html,
    flags=re.IGNORECASE,
)
script_blocks = list(re.finditer(r"<script\b[^>]*>[\s\S]*?</script\s*>", index_html, flags=re.IGNORECASE))
for match in reversed(script_blocks):
    if "navigator.serviceWorker.register" in match.group(0):
        index_html = index_html[:match.start()] + index_html[match.end():]

registration_script = """<script id="code-axe-service-worker-registration-v4">
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js?v=20261211b', { scope: '/', updateViaCache: 'none' })
      .then(registration => registration.update().catch(() => {}))
      .catch(() => {});
  }, { once: true });
}
</script>"""
closing_tag = re.search(r"</body\s*>|</html\s*>", index_html, flags=re.IGNORECASE)
if closing_tag:
    index_html = index_html[:closing_tag.start()] + registration_script + "\n" + index_html[closing_tag.start():]
else:
    index_html = index_html.rstrip() + "\n" + registration_script + "\n"
index_path.write_text(index_html, encoding="utf-8")

app = app_path.read_text(encoding="utf-8")
marker = "/* CODE AXE PRIVATE SUBMISSION CODE VIEWER V1 */"
components = r'''
/* CODE AXE PRIVATE SUBMISSION CODE VIEWER V1 */
const submissionLanguageByExtension: Record<string, { label: string; key: string }> = {
  c: { label: 'C', key: 'c' }, h: { label: 'C / C++', key: 'cpp' },
  cc: { label: 'C++', key: 'cpp' }, cpp: { label: 'C++', key: 'cpp' }, cxx: { label: 'C++', key: 'cpp' }, hpp: { label: 'C++', key: 'cpp' },
  py: { label: 'Python', key: 'python' }, java: { label: 'Java', key: 'java' },
  js: { label: 'JavaScript', key: 'javascript' }, jsx: { label: 'JavaScript', key: 'javascript' },
  ts: { label: 'TypeScript', key: 'typescript' }, tsx: { label: 'TypeScript', key: 'typescript' },
  go: { label: 'Go', key: 'go' }, rs: { label: 'Rust', key: 'rust' },
  cs: { label: 'C#', key: 'csharp' }, php: { label: 'PHP', key: 'php' },
  rb: { label: 'Ruby', key: 'ruby' }, kt: { label: 'Kotlin', key: 'kotlin' }, kts: { label: 'Kotlin', key: 'kotlin' },
  swift: { label: 'Swift', key: 'swift' }, sql: { label: 'SQL', key: 'sql' }
}
const submissionCodeKeywords: Record<string, Set<string>> = {
  c: new Set('auto break case char const continue default do double else enum extern float for goto if inline int long register restrict return short signed sizeof static struct switch typedef union unsigned void volatile while'.split(' ')),
  cpp: new Set('alignas alignof and asm auto bool break case catch char class const constexpr const_cast continue decltype default delete do double dynamic_cast else enum explicit export extern false float for friend goto if inline int long mutable namespace new noexcept not nullptr operator or private protected public register reinterpret_cast return short signed sizeof static static_assert static_cast struct switch template this thread_local throw true try typedef typeid typename union unsigned using virtual void volatile wchar_t while cout cin cerr endl string vector'.split(' ')),
  python: new Set('and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield True False None self'.split(' ')),
  java: new Set('abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for if implements import instanceof int interface long native new package private protected public return short static strictfp super switch synchronized this throw throws transient try void volatile while true false null var record'.split(' ')),
  javascript: new Set('async await break case catch class const continue debugger default delete do else export extends false finally for function if import in instanceof let new null of return static super switch this throw true try typeof var void while with yield undefined'.split(' ')),
  typescript: new Set('abstract any as asserts async await bigint boolean break case catch class const constructor continue declare default do else enum export extends false finally for function if implements import in infer instanceof interface is keyof let module namespace never new null number object package private protected public readonly require return static string super switch symbol this throw true try type typeof undefined unique unknown var void while with yield'.split(' ')),
  go: new Set('break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var bool byte complex64 complex128 error float32 float64 int int8 int16 int32 int64 rune string uint uint8 uint16 uint32 uint64 uintptr true false nil iota'.split(' ')),
  rust: new Set('as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while'.split(' ')),
  csharp: new Set('abstract as base bool break byte case catch char checked class const continue decimal default delegate do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface internal is lock long namespace new null object operator out override params private protected public readonly ref return sbyte sealed short sizeof stackalloc static string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using virtual void volatile while'.split(' ')),
  php: new Set('abstract and array as break callable case catch class clone const continue declare default do else elseif empty endfor endforeach endif endswitch endwhile eval exit extends final finally for foreach function global if implements include include_once instanceof insteadof interface isset list namespace new or print private protected public require require_once return static switch throw trait try unset use var while xor yield true false null'.split(' ')),
  ruby: new Set('alias and begin break case class def defined do else elsif end ensure false for if in module next nil not or redo rescue retry return self super then true undef unless until when while yield'.split(' ')),
  kotlin: new Set('as break class continue do else false for fun if in interface is null object package return super this throw true try typealias val var when while'.split(' ')),
  swift: new Set('associatedtype class deinit enum extension fileprivate func import init inout internal let open operator private protocol public static struct subscript typealias var break case continue default defer do else fallthrough for guard if repeat return switch where while as catch false is nil rethrows super self Self throw throws true try'.split(' ')),
  sql: new Set('all alter and as asc begin between by case cast check column commit constraint create cross current_date current_time database default delete desc distinct drop else end except exists false fetch for foreign from full grant group having in index inner insert intersect into is join key left like limit not null offset on or order outer primary procedure references right rollback row select set table then true truncate union unique update user values view when where with'.split(' '))
}
function submissionLanguage(fileName: string) {
  const extension = fileName.toLowerCase().split('.').pop() || ''
  return submissionLanguageByExtension[extension] || { label: 'متن ساده', key: 'text' }
}
function highlightSubmissionCodeLine(line: string, language: string) {
  const keywords = submissionCodeKeywords[language] || new Set<string>()
  const parts = line.split(/("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|\/\/.*|\/\*.*?\*\/|#[^\n]*|\b\d+(?:\.\d+)?\b|[A-Za-z_$][\w$]*)/g)
  return parts.map((part, index) => {
    if (!part) return null
    let tokenClass = ''
    if (/^("|'|`)/.test(part)) tokenClass = 'string'
    else if (part.startsWith('//') || part.startsWith('/*') || (language === 'python' && part.startsWith('#'))) tokenClass = 'comment'
    else if (part.startsWith('#') && language !== 'python') tokenClass = 'preprocessor'
    else if (/^\d/.test(part)) tokenClass = 'number'
    else if (keywords.has(part)) tokenClass = 'keyword'
    else if (/^[A-Za-z_$]/.test(part)) tokenClass = 'identifier'
    return tokenClass ? <span className={'fj-code-token-' + tokenClass} key={index}>{part}</span> : part
  })
}
function SubmissionCodePreview({ url, fileName, row }: { url?: string; fileName?: string; row?: { storage_path?: string | null; storage_file_name?: string | null } }) {
  const [source, setSource] = useState('')
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [truncated, setTruncated] = useState(false)
  const name = fileName || row?.storage_file_name || 'source-code'
  const language = submissionLanguage(name)
  useEffect(() => {
    let alive = true
    const load = async () => {
      setBusy(true); setError(''); setSource(''); setTruncated(false)
      try {
        let signedUrl = url || ''
        if (!signedUrl && row?.storage_path && supabase) {
          const signed = await supabase.storage.from('problem-submissions').createSignedUrl(row.storage_path, 120)
          if (signed.error || !signed.data?.signedUrl) throw new Error(signed.error?.message || 'لینک امن فایل ساخته نشد.')
          signedUrl = signed.data.signedUrl
        }
        if (!signedUrl) throw new Error('فایل کد برای پیش‌نمایش در دسترس نیست.')
        const response = await fetch(signedUrl)
        if (!response.ok) throw new Error('دریافت کد ناموفق بود. از دکمهٔ دانلود استفاده کنید.')
        const content = await response.text()
        if (content.includes('\u0000')) throw new Error('این فایل متنی نیست و امکان نمایش کد آن وجود ندارد.')
        const limit = 700_000
        if (alive) { setSource(content.slice(0, limit)); setTruncated(content.length > limit) }
      } catch (reason) {
        if (alive) setError(reason instanceof Error ? reason.message : 'نمایش کد ناموفق بود.')
      } finally {
        if (alive) setBusy(false)
      }
    }
    void load()
    return () => { alive = false }
  }, [url, row?.storage_path])
  return <section className="fj-submission-code-viewer">
    <header className="fj-submission-code-header"><div><b>کد منبع</b><span className="fj-submission-language">{language.label}</span></div><small dir="ltr">{name}</small></header>
    {busy ? <div className="fj-submission-code-message">در حال بارگذاری کد...</div> : error ? <div className="fj-submission-code-message error">{error}</div> :
      <div className="fj-submission-code-scroll" dir="ltr"><pre><code>{source.split('\n').map((line, index) =>
        <span className="fj-submission-code-line" key={index}><span className="fj-submission-code-line-number">{index + 1}</span><span className="fj-submission-code-line-content">{highlightSubmissionCodeLine(line, language.key)}</span></span>
      )}</code></pre></div>}
    {truncated && <small className="fj-submission-code-note">پیش‌نمایش برای فایل‌های بزرگ تا ۷۰۰ کیلوبایت محدود شده است؛ فایل کامل از دکمهٔ دانلود در دسترس است.</small>}
  </section>
}

'''
if marker not in app:
    anchor = "function ProblemSubmissionDetailPage("
    if anchor not in app:
        raise SystemExit("Submission detail component insertion anchor not found.")
    app = app.replace(anchor, components + "\n" + anchor, 1)

# The public RPC returns submission_id, while the detail component consistently
# uses id. Normalize the record before it reaches React rendering.
old_public = "if(!pub.error&&value)found=value as SubmissionView;else if(alive)setError(pub.error?.message||'این ارسال عمومی نیست یا پیدا نشد.')"
new_public = "if(!pub.error&&value)found={...value,id:value.id||value.submission_id} as SubmissionView;else if(alive)setError(pub.error?.message||'این ارسال عمومی نیست یا پیدا نشد.')"
if old_public in app:
    app = app.replace(old_public, new_public, 1)
elif new_public not in app:
    raise SystemExit("Public submission detail normalization anchor not found.")

# A submitter and an authorized grader can preview the source inline; public
# viewers still receive only public metadata and never receive the storage key.
old_owner = "{isOwner && row.storage_path && <div className=\"fj-submission-answer-panel\"><b>فایل خصوصی ارسالی</b><SubmissionFileDownload row={row}/><small>این فایل فقط برای صاحب ارسال و طراح/مدیر مجاز قابل دریافت است.</small></div>}"
new_owner = "{isOwner && row.storage_path && <div className=\"fj-submission-answer-panel\"><b>فایل خصوصی ارسالی</b><SubmissionFileDownload row={row}/>{row.answer_type==='code' && <SubmissionCodePreview row={row}/>}<small>این فایل فقط برای صاحب ارسال و طراح/مدیر مجاز قابل دریافت است.</small></div>}"
if old_owner in app:
    app = app.replace(old_owner, new_owner, 1)
elif new_owner not in app:
    raise SystemExit("Owner submission file preview anchor not found.")

old_review = "{fileBusy ? <small>در حال ساخت لینک امن...</small> : privateFile ? <a className=\"button soft\" href={privateFile.url} target=\"_blank\" rel=\"noreferrer\"><Download size={15}/>دانلود {privateFile.name}</a> : <small>فایلی برای این ارسال ثبت نشده یا مجوز دریافت آن وجود ندارد.</small>}"
new_review = "{fileBusy ? <small>در حال ساخت لینک امن...</small> : privateFile ? <><a className=\"button soft\" href={privateFile.url} target=\"_blank\" rel=\"noreferrer\"><Download size={15}/>دانلود {privateFile.name}</a>{selected.answer_type==='code' && <SubmissionCodePreview url={privateFile.url} fileName={privateFile.name}/>}</> : <small>فایلی برای این ارسال ثبت نشده یا مجوز دریافت آن وجود ندارد.</small>}"
if old_review in app:
    app = app.replace(old_review, new_review, 1)
elif new_review not in app:
    raise SystemExit("Manual-review file preview anchor not found.")


# get_problem_submission_file returns file_name (not storage_file_name).
old_file_meta = "createSignedUrl(row.storage_path,120,{download:row.storage_file_name || true});if(alive && !signed.error && signed.data)setPrivateFile({url:signed.data.signedUrl,name:row.storage_file_name || 'submission',size:row.byte_size ?? null})"
new_file_meta = "createSignedUrl(row.storage_path,120,{download:row.file_name || true});if(alive && !signed.error && signed.data)setPrivateFile({url:signed.data.signedUrl,name:row.file_name || 'submission',size:row.byte_size ?? null})"
if old_file_meta in app:
    app = app.replace(old_file_meta, new_file_meta, 1)
elif new_file_meta not in app:
    raise SystemExit("Private submission file-name response contract was not found.")

app_path.write_text(app, encoding="utf-8")

css = css_path.read_text(encoding="utf-8")
css_marker = "/* CODE AXE SUBMISSION CODE VIEWER V1 */"
css_rules = r"""
/* CODE AXE SUBMISSION CODE VIEWER V1 */
.fj-submission-code-viewer{display:grid;gap:8px;min-width:0;margin-top:12px}
.fj-submission-code-header{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.fj-submission-code-header>div{display:flex;align-items:center;gap:8px}
.fj-submission-code-header b{font-size:11px}
.fj-submission-code-header small{max-width:100%;overflow-wrap:anywhere;color:var(--muted);font:10px ui-monospace,SFMono-Regular,Consolas,monospace}
.fj-submission-language{padding:4px 8px;border:1px solid var(--line);border-radius:7px;background:var(--panel-2);color:var(--accent);font-size:10px;font-weight:850}
.fj-submission-code-scroll{max-width:100%;max-height:620px;overflow:auto;border:1px solid #263746;border-radius:11px;background:#0b141c;color:#d9e3eb;direction:ltr;text-align:left;overscroll-behavior:contain}
.fj-submission-code-scroll pre{margin:0;padding:12px 0;font:12px/1.7 ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace;tab-size:4}
.fj-submission-code-line{display:flex;min-width:max-content;min-height:20px;white-space:pre}
.fj-submission-code-line-number{position:sticky;left:0;display:inline-block;flex:0 0 42px;padding:0 9px;border-inline-end:1px solid #263746;background:#101d28;color:#718499;text-align:right;user-select:none}
.fj-submission-code-line-content{display:inline-block;padding:0 14px 0 11px}
.fj-code-token-keyword{color:#8bbcff;font-weight:700}
.fj-code-token-string{color:#b4d99a}
.fj-code-token-comment{color:#80919f;font-style:italic}
.fj-code-token-number{color:#e6bb86}
.fj-code-token-preprocessor{color:#a7d6cf}
.fj-code-token-identifier{color:#dce7ef}
.fj-submission-code-message{padding:10px 12px;border:1px solid var(--line);border-radius:9px;color:var(--muted);font-size:11px}
.fj-submission-code-message.error{color:var(--danger,#d65b5b)}
.fj-submission-code-note{color:var(--muted);font-size:10px;line-height:1.7}
@media(max-width:700px){.fj-submission-code-scroll pre{font-size:11px}.fj-submission-code-header{align-items:flex-start;flex-direction:column}}
"""
if css_marker not in css:
    css = css.rstrip() + "\n" + css_rules
css_path.write_text(css, encoding="utf-8")

# Confirm the additive grading correction is included in this generated release.
grading_migration = root / "supabase" / "migrations" / "035_fix_problem_submission_grading.sql"
if not grading_migration.is_file():
    raise SystemExit("Migration 035 manual grading fix is missing from the generated release.")
grading_sql = grading_migration.read_text(encoding="utf-8").lower()
for required in (
    "create or replace function public.grade_problem_submission(",
    "update public.problem_manual_grades as mg",
    "where mg.submission_id = v_submission.id",
    "grant execute on function public.grade_problem_submission(uuid, numeric, text, boolean) to authenticated",
):
    if required not in grading_sql:
        raise SystemExit(f"Migration 035 is missing required grading fix: {required}")
if "on conflict (submission_id)" in grading_sql:
    raise SystemExit("Migration 035 still contains the ambiguous submission_id conflict target.")

print("Code Axe submission detail, private code preview and SPA navigation fixes applied.")
