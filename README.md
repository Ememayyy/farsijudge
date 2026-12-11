# کداَکس | Code Axe

پلتفرم برگزاری مسابقه‌های علمی و برنامه‌نویسی؛ رابط کاربری روی GitHub Pages و احراز هویت، داده‌ها، نشست امن و تصحیح پاسخ‌ها روی Supabase.

## نسخه زنده

https://ememayyy.github.io/farsijudge/

## مسیرهای مستقل سایت

ورود به ریشهٔ سایت و مسیر `/home` صفحهٔ خانه و نوشته‌های بلاگ را نمایش می‌دهد. فهرست مسابقه‌ها در مسیر مستقل `/contests` قرار دارد و صفحهٔ هر مسابقه از مسیرهایی مانند `/contests/1` و `/contests/1/register` در دسترس است. سایر مسیرها شامل `/contests/1/participants`، `/contests/1/questions`، `/contests/1/leaderboard`، `/blog/example-post`، `/admin/blogs`، `/admin`، `/profile`، `/profile/username`، `/submissions`، `/submissions/<submission-id>`، `/status`، `/team`، `/login` و `/register` هستند. مسیر `/status` عمداً در منوی سایت دکمه ندارد و با وارد کردن مستقیم نشانی باز می‌شود؛ این صفحه فقط فرادادهٔ ارسال‌های عمومی را نشان می‌دهد. همهٔ کاربران واردشده می‌توانند از مسیر `/admin/blogs` مطلب منتشر و نوشته‌های خود را مدیریت کنند؛ نام نمایشی و نام کاربری نویسنده در صفحهٔ عمومی نمایش داده می‌شود. فقط مدیر سامانه می‌تواند یک مطلب منتشرشده را سنجاق کند و دیدگاه‌ها برای همه قابل مشاهده‌اند؛ ثبت دیدگاه نیازمند ورود است. برچسب‌های بلاگ مستقل از تگ‌های مسابقه ذخیره می‌شوند. شناسهٔ عددی مسابقه از ۱ آغاز می‌شود و برای هر مسابقهٔ جدید خودکار افزایش می‌یابد. UUID داخلی دیتابیس حفظ شده و شمارهٔ عددی فقط شناسهٔ عمومی و خوانای مسابقه است. فایل `404.html` نیز برای باز کردن مستقیم مسیرها و Refresh در GitHub Pages استفاده می‌شود. مسیر `/profile` برای ویرایش پروفایل شخصی و مسیر `/profile/username` برای دیدن پروفایل عمومی است. جست‌وجوی هندل در خانه با پیشوند نام کاربری پیشنهاد می‌دهد؛ کاربران می‌توانند نمایش عمومی پروفایل و سوابق مسابقه را جداگانه کنترل کنند. تصویر پروفایل در Storage با محدودیت نوع فایل و اندازهٔ ۲ مگابایت ذخیره می‌شود.

در حال حاضر Build از مسیر پایهٔ `/farsijudge/` استفاده می‌کند. پس از اتصال دامنهٔ اختصاصی، کافی است فایل `CNAME` حاوی دامنهٔ نهایی در ریشهٔ مخزن قرار بگیرد؛ Workflow به‌طور خودکار مسیر پایه را به `/` تغییر می‌دهد و URLهای سایت بدون پیشوند نام مخزن ساخته می‌شوند.

## راه‌اندازی Supabase

1. در Supabase از **Authentication → URL Configuration** مقدار **Site URL** را روی `https://ememayyy.github.io/farsijudge/` قرار بده.
2. در **Redirect URLs** این دو مقدار را اضافه کن:
   - `https://ememayyy.github.io/farsijudge/`
   - `https://ememayyy.github.io/farsijudge/**`
3. در **Authentication → Email Templates → Confirm signup** مطمئن شو لینک از `{{ .ConfirmationURL }}` استفاده می‌کند و آدرس `localhost` به‌صورت ثابت در قالب نوشته نشده است.
4. گزینه **Confirm email** را در **Authentication → Providers → Email** روشن نگه دار تا تأیید ایمیل واقعی انجام شود.
5. محتوای [قالب فارسی تأیید ایمیل](supabase/email-templates/confirm-signup.html) را در **Authentication → Email Templates → Confirm signup** قرار بده. متغیر `{{ .ConfirmationURL }}` را بدون تغییر نگه دار.

راهنمای کامل‌تر: [تنظیم URL و ایمیل Supabase](supabase/auth-url-settings.md).

## ابزارهای شخصی مسابقه‌ها

- مسابقه‌ها را در فهرست «ذخیره‌شده‌ها» نگه دار؛ این فهرست روی همان مرورگر و دستگاه ذخیره می‌شود و بین دستگاه‌ها همگام‌سازی نمی‌شود.
- برای مسابقه‌های آینده، فایل تقویم استاندارد `.ics` دریافت کن. زمان پایان از تنظیمات واقعی مسابقه خوانده می‌شود و رویداد یادآور ۱۵ دقیقه پیش از شروع دارد.

## نصب پایگاه داده و قابلیت‌های پلتفرم

**نکتهٔ مهم:** انتشار GitHub Pages فقط رابط کاربری را Build و منتشر می‌کند؛ هیچ‌کدام از SQL migrationها را روی پروژهٔ Supabase اجرا نمی‌کند. برای فعال شدن قابلیت‌ها، فایل‌های زیر را در Supabase → SQL Editor **به همین ترتیب و هرکدام فقط یک‌بار** اجرا کن. پیش از رفتن به فایل بعدی، مطمئن شو اجرای فایل قبلی با موفقیت تمام شده است.

1. [002_teams_registration_admin_features.sql](supabase/migrations/002_teams_registration_admin_features.sql) — ساخت تیم، دعوت اعضا، ثبت‌نام فردی/تیمی، پاسخ‌ها و تصحیح خودکار.
2. [003_farsijudge_platform_upgrade.sql](supabase/migrations/003_farsijudge_platform_upgrade.sql) — کنترل زمان مسابقه، ثبت نشست، ظرفیت و مدیریت تیم، انتشار نتایج و دسترسی به فایل سؤال.
3. [004_profile_edit.sql](supabase/migrations/004_profile_edit.sql) — امکان تغییر نام نمایشی.
4. [005_remove_single_device_restriction.sql](supabase/migrations/005_remove_single_device_restriction.sql) — حذف محدودیت ورود تک‌دستگاهی.
5. [006_public_contest_feed.sql](supabase/migrations/006_public_contest_feed.sql) — فهرست عمومی مسابقه‌های منتشرشده.
6. [007_contest_participants.sql](supabase/migrations/007_contest_participants.sql) — نمایش و مدیریت شرکت‌کنندگان مسابقه.
7. [008_contest_unregistration.sql](supabase/migrations/008_contest_unregistration.sql) — لغو ثبت‌نام در مسابقه.
8. [009_restore_four_person_teams.sql](supabase/migrations/009_restore_four_person_teams.sql) — ظرفیت چهار نفر برای هر تیم، با احتساب کاپیتان.
9. [010_public_review_leaderboard_designers.sql](supabase/migrations/010_public_review_leaderboard_designers.sql) — مشاهدهٔ عمومی سؤال‌ها و جدول امتیازات پس از مسابقه، و نقش طراح مسابقه.
10. [011_problem_engine_foundation.sql](supabase/migrations/011_problem_engine_foundation.sql) — پایهٔ بانک سؤال مستقل، انواع پاسخ، اتصال سؤال به مسابقه، سابمیشن‌ها، اطلاعات تکمیلی پروفایل و تنظیمات نوع/امتیازدهی مسابقه.
11. [012_contest_builder_options.sql](supabase/migrations/012_contest_builder_options.sql) — متن مستقل برای هر سؤال، انتخاب ثبت‌نام انفرادی/تیمی و کنترل سمت دیتابیس برای رعایت انتخاب طراح.
12. [013_contest_numbers.sql](supabase/migrations/013_contest_numbers.sql) — شمارهٔ عددی عمومی و ترتیبی مسابقه‌ها از ۱، بدون تغییر UUIDهای داخلی و کلیدهای ارتباطی.
13. [014_question_visibility_and_scoring.sql](supabase/migrations/014_question_visibility_and_scoring.sql) — جلوگیری از مشاهدهٔ مستقیم سؤال‌ها پیش از شروع مسابقه، محدودسازی دسترسی دیتابیس به شرکت‌کنندگان در بازهٔ مسابقه و مقدار پیش‌فرض ۵۰۰ امتیاز برای هر سؤال.

Migrationهای جدید فقط بعد از موفقیت همهٔ migrationهای قبلی اجرا شوند. Migrationهای 011 و 012 ساختارها و قابلیت‌های جدید را به‌صورت افزایشی اضافه می‌کنند و جدول‌های قدیمی را حذف یا تبدیل نمی‌کنند. برای تغییرات جدید مسابقه، migration شمارهٔ 012 را پس از 011 و سپس migration شمارهٔ 013 را اجرا کن. برای قفل‌کردن دسترسی مستقیم به متن سؤال‌ها تا لحظهٔ شروع مسابقه و تنظیم مقدار پیش‌فرض ۵۰۰ امتیاز، migration شمارهٔ 014 را بعد از 013 اجرا کن. سپس migration شمارهٔ 015 را برای ساخت بلاگ، تگ‌های مستقل و سطح دسترسی مدیر در Supabase → SQL Editor اجرا کن. Migrationهای 014 و 015 باید به‌ترتیب اجرا شوند؛ Migration 014 امتیاز سؤال‌های قبلی را تغییر نمی‌دهد. پس از تکمیل Migrationهای 002 تا 023، فایل [024_community_blog_comments_and_pinning.sql](supabase/migrations/024_community_blog_comments_and_pinning.sql) را اجرا کن تا انتشار مطلب برای همهٔ کاربران واردشده، مدیریت نوشته‌های شخصی، سنجاق‌کردن انحصاری توسط مدیر و دیدگاه‌های عمومی فعال شود. Migration 024 را فقط پس از موفقیت Migration 023 اجرا کن. پس از اجرای موفق Migration 024، فایل [025_community_profiles_and_team_history.sql](supabase/migrations/025_community_profiles_and_team_history.sql) را اجرا کن تا پروفایل عمومی، بارگذاری تصویر، جست‌وجوی هندل، سوابق مسابقه و snapshot اعضای تیم هنگام ثبت‌نام فعال شود. Migration 025 را فقط پس از موفقیت Migration 024 اجرا کن. سپس Migration [026_three_person_teams.sql](supabase/migrations/026_three_person_teams.sql) را اجرا کن تا سقف سه عضو با احتساب کاپیتان برای دعوت‌ها و عضویت‌های جدید در خود دیتابیس enforce شود. تیم‌های چهارعضوی موجود و دعوت‌نامه‌های در انتظارِ قبل از این تغییر حفظ می‌شوند و هیچ عضوی حذف نمی‌شود. Migration 026 را فقط پس از موفقیت Migration 025 اجرا کن. سپس Migrationهای 027 تا 030 را به‌ترتیب اجرا کن: [027_problem_bank_practice.sql](supabase/migrations/027_problem_bank_practice.sql) تصحیح خودکار امن پاسخ عددی/تستی/کوتاه‌پاسخ و تاریخچه تلاش‌ها را فعال می‌کند؛ [028_problem_workflows.sql](supabase/migrations/028_problem_workflows.sql) تگ‌های بانک سؤال، ذخیرهٔ مسائل و صف تصحیح دستی همراه با تاریخچهٔ نمره‌دهی را اضافه می‌کند؛ [029_social_notifications_moderation.sql](supabase/migrations/029_social_notifications_moderation.sql) دنبال‌کردن کاربران، اعلان‌ها، گزارش محتوا و پنل رسیدگی مدیر را اضافه می‌کند؛ و [030_global_search.sql](supabase/migrations/030_global_search.sql) جست‌وجوی سراسریِ محدود به محتوای عمومی را فعال می‌کند. هر migration فقط پس از موفقیت کامل قبلی اجرا شود؛ اگر 027 را قبلاً اجرا کرده‌ای، آن را دوباره اجرا نکن و از 028 ادامه بده. پس از موفقیت 030، فایل [031_contest_question_bank_archive.sql](supabase/migrations/031_contest_question_bank_archive.sql) را اجرا کن تا سؤال‌های متنی مسابقات عمومیِ پایان‌یافته به بانک سؤال منتقل شوند. این مهاجرت تکرارپذیر است و برای هر سؤال کلید یکتا بر اساس مسابقه و شماره سؤال دارد؛ در صورت فعال بودن pg_cron، انتقال هر دقیقه به‌صورت خودکار زمان‌بندی می‌شود و در غیر این صورت سایت هنگام ورود کاربر نیز آن را بررسی می‌کند. سطح سختی قدیمی نیز به سه سطح آسان، متوسط و سخت نگاشت می‌شود. سپس [032_contest_archive_and_answer_mode_fix.sql](supabase/migrations/032_contest_archive_and_answer_mode_fix.sql) را اجرا کن تا آرشیو فقط پس از شروع و پایان واقعی مسابقه انجام شود، سؤال‌های مسابقهٔ پایان‌نیافته حتی در صورت وجود رکورد قدیمی از بانک عمومی مخفی بمانند، و نوع واقعی مسابقه (کوتاه‌پاسخ، تستی یا ارسالی) در فهرست عمومی هم برگردانده شود. پس از موفقیت 032، [033_profiles_submissions_status_notifications.sql](supabase/migrations/033_profiles_submissions_status_notifications.sql) را اجرا کن تا آمار حل مسئله و فعالیت روزانهٔ پروفایل‌ها، ارسال امن فایل برای سؤال‌های دستی، تاریخچه و جزئیات ارسال، فید عمومی `/status` و اعلان ارسال/تصحیح اضافه شود. فایل‌ها در Storage خصوصی می‌مانند و فقط صاحب ارسال یا طراح/مدیر مجاز به دریافت آن‌ها دسترسی دارد. پنل تصحیح دستی پس از 028 فعال می‌شود. بارگذاری فایل برای سؤال‌های `code` و `file_upload` با شیوهٔ تصحیح `manual` یا `hybrid` پس از اجرای Migration 033 فعال است؛ اجرای خودکار کد، تولید خروجی و داوری آنلاین تا زمان استقرار Judge ایزوله روی میزبان Linux جداگانه فعال نمی‌شود. سپس [034_contest_workspace_qna_live_status.sql](supabase/migrations/034_contest_workspace_qna_live_status.sql) را اجرا کن تا پنل عملیاتی مسابقه، پرسش‌وپاسخ خصوصی شرکت‌کننده با طراح/مدیر، جدول زنده برای مسابقات ارسالی، و نمایش سابمیشن‌های مسابقه در تاریخچه شخصی و `/status` فعال شود. ارسال فایل‌های تصحیح‌دستی تا زمانی که طراح وضعیت نهایی را ثبت نکند در فید عمومی نشان داده نمی‌شود. سپس [035_fix_problem_submission_grading.sql](supabase/migrations/035_fix_problem_submission_grading.sql) را اجرا کن تا خطای ابهام شناسهٔ سابمیشن در ثبت نمرهٔ دستی رفع شود؛ این migration تابع تصحیح را بدون حذف سوابق نمره‌دهی جایگزین می‌کند. اجرای GitHub Pages همچنان هیچ SQLای را خودکار روی Supabase اجرا نمی‌کند. Migration 025 برای ثبت‌نام‌های تیمی جدید و تیم‌های فعالی که هنوز اعضایشان در جدول عضویت موجود است، فهرست اعضا را ثبت می‌کند. اعضای تیم‌های منحل‌شدهٔ قدیمی که پیش از این migration از جدول عضویت حذف شده‌اند، قابل بازیابی کامل نیستند و فقط اطلاعات باقی‌مانده در دیتابیس (از جمله کاپیتان) قابل بازسازی است.

## مدیر کردن حساب مالک

بعد از ثبت‌نام با ایمیل موردنظر، فایل [supabase/promote-admin.sql](supabase/promote-admin.sql) را در Supabase → SQL Editor اجرا کن. این فایل برای ایمیلی که مالک پروژه در گفتگو داده از پیش تنظیم شده است و در پایان نقش و وضعیت تأیید ایمیل را نمایش می‌دهد. پس از اجرای موفق، از سایت خارج شو و دوباره وارد شو تا منوی مدیریت نمایش داده شود.

## ضدربات و انتشار

**وضعیت فعلی ضدربات:** اتصال ویجت Turnstile در فرانت‌اند هنوز در نسخه منتشرشده فعال نشده است. فعلاً Site Key یا Secret را تنظیم نکن و روی این نسخه CAPTCHA فعال فرض نکن. وقتی اتصال فرانت‌اند کامل شد، Site Key در GitHub Actions Variables و Secret Key در Supabase → Authentication → Bot and Abuse Protection → CAPTCHA ثبت می‌شوند. محدودیت نرخ درخواست Supabase باید روشن بماند.

هر Push روی شاخه `main`، پروژه را با GitHub Actions می‌سازد و روی GitHub Pages منتشر می‌کند. متغیرهای Repository زیر باید در **Settings → Secrets and variables → Actions → Variables** تعریف شده باشند:

- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_PUBLISHABLE_KEY`
- `VITE_TURNSTILE_SITE_KEY` (کلید عمومی Cloudflare؛ اختیاری تا زمان پیکربندی CAPTCHA)

کلیدهای Secret یا `service_role` را هرگز در فرانت‌اند قرار نده.
