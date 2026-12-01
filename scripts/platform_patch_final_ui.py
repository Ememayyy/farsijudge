from pathlib import Path
import re

app_path = Path("src/App.tsx")
css_path = Path("src/style.css")
s = app_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

# 1) The Dashboard entry is converted to another "مسابقات" item before this
# final build stage. Keep the last matching item (the real trophy icon) when
# rendering the shared top navigation, regardless of the old item's icon name.
nav_start = s.find("function BlogNavigation(")
nav_end = s.find("\nfunction BlogVoteControls(", nav_start)
if nav_start < 0 or nav_end < 0:
    raise SystemExit("BlogNavigation component boundaries were not found.")
nav = s[nav_start:nav_end]
old_render = "const renderItems = (mobile = false) => items.map((item) => {"
new_render = """const renderItems = (mobile = false) => items.filter((item, index) => item.label !== 'مسابقات' || !items.slice(index + 1).some((next) => next.label === 'مسابقات')).map((item) => {"""
if old_render in nav:
    nav = nav.replace(old_render, new_render, 1)
elif new_render not in nav:
    raise SystemExit("Could not locate the shared navigation item renderer.")
s = s[:nav_start] + nav + s[nav_end:]

# 2) Move the participant-count button into the contest title row, right beside
# the contest name. Remove its former location among bookmark/calendar actions.
dir_start = s.find("function PublicContestDirectory(")
dir_end = s.find("\nfunction ", dir_start + 10)
if dir_start < 0:
    raise SystemExit("PublicContestDirectory component was not found.")
if dir_end < 0:
    dir_end = len(s)
directory = s[dir_start:dir_end]

participant_button = re.compile(
    r"\s*<button type=\"button\" className=\"fj-contest-participant-count\"[\s\S]*?</button>"
)
directory, removed_counts = participant_button.subn("", directory, count=1)
if removed_counts != 1 and "fj-contest-participant-inline" not in directory:
    raise SystemExit(f"Expected one participant counter in the action group, found {removed_counts}.")

participant_counter = """<button type="button" className="fj-contest-participant-count fj-contest-participant-inline" onClick={() => onParticipants(exam)} aria-label={'نمایش ثبت‌نام‌کنندگان ' + exam.title} title="نمایش ثبت‌نام‌کنندگان"><span>#</span><b>{fa(participantCounts[exam.id] || 0)}</b></button>"""
if "fj-contest-participant-inline" not in directory:
    title_markup = "<b>{exam.title}</b>"
    if directory.count(title_markup) != 1:
        raise SystemExit(f"Could not uniquely locate contest title; found {directory.count(title_markup)} matches.")
    if 'className="fj-public-contest-title"' in directory:
        directory = directory.replace(title_markup, title_markup + participant_counter, 1)
    else:
        directory = directory.replace(title_markup, '<div className="fj-public-contest-title">' + title_markup + participant_counter + '</div>', 1)

# Remove text-labelled contest-entry buttons. The icon-only arrow inserted in
# the row remains the sole action that opens the contest.
for entry_class in ("fj-contest-enter-button", "fj-contest-open-upcoming"):
    pattern = re.compile(
        r'<button\b(?=[^>]*className="[^"]*' + re.escape(entry_class) + r'[^"]*")[^>]*>[\s\S]*?</button>'
    )
    directory, _ = pattern.subn("", directory)
# Limit the label-based fallback to the public contest rows, leaving the
# separate private-practice session actions untouched.
virtual_marker = 'className="fj-virtual-sessions"'
virtual_pos = directory.find(virtual_marker)
row_block = directory if virtual_pos < 0 else directory[:virtual_pos]
virtual_block = "" if virtual_pos < 0 else directory[virtual_pos:]
for entry_label in ("ورود به مسابقه", "مشاهدهٔ مسابقه", "مشاهده مسابقه"):
    pattern = re.compile(
        r'<button\b(?=[^>]*onClick=)[^>]*>(?:(?!</button>)[\s\S])*?'
        + re.escape(entry_label) + r'(?:(?!</button>)[\s\S])*?</button>'
    )
    row_block, _ = pattern.subn("", row_block)
if any(label in row_block for label in ("ورود به مسابقه", "مشاهدهٔ مسابقه", "مشاهده مسابقه")):
    raise SystemExit("A text-labelled contest-entry action remains in the public contest rows.")
directory = row_block + virtual_block

s = s[:dir_start] + directory + s[dir_end:]

# 4) The inline participant count is a compact title-side control, not an
# action button. Keep it aligned with the contest name on desktop and mobile.
css += r"""

/* Participant count sits beside the contest title, not in the action cluster. */
.oj-public-home .fj-public-contest-title {
  display:flex;
  align-items:center;
  justify-content:flex-start;
  flex-wrap:wrap;
  gap:8px;
  min-width:0;
}
.oj-public-home .fj-public-contest-title > b { min-width:0; }
.oj-public-home .fj-contest-participant-inline {
  flex:0 0 auto;
  min-width:44px !important;
  min-height:27px !important;
  display:inline-flex !important;
  align-items:center;
  justify-content:center;
  gap:5px !important;
  padding:3px 8px !important;
  border:1px solid var(--line) !important;
  border-radius:8px !important;
  background:var(--panel-2) !important;
  color:var(--muted) !important;
  font:inherit !important;
  font-size:10px !important;
  line-height:1 !important;
  cursor:pointer;
}
.oj-public-home .fj-contest-participant-inline:hover {
  border-color:color-mix(in srgb,var(--oj-accent,#9273ee) 45%,var(--line)) !important;
  color:var(--text) !important;
  background:var(--panel) !important;
}
.oj-public-home .fj-contest-participant-inline span {
  color:var(--muted);
  font-weight:950;
}
.oj-public-home .fj-contest-participant-inline b {
  color:var(--text);
  font-size:10px;
  font-variant-numeric:tabular-nums;
}
.oj-public-home .oj-public-contest-actions .fj-contest-arrow-action {
  min-width:37px !important;
  width:37px !important;
  padding:0 !important;
}
"""

app_path.write_text(s, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")
print("Deduplicated contest navigation, moved participant count beside contest titles, and removed the text entry button.")
