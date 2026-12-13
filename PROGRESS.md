# وضعیت کار Phoenix Verify

## نقطهٔ شروع

- نسخهٔ مبنا Redline است. فرانت نمایشی به 28 قطعهٔ JavaScript و 4 فایل CSS به همراه فایل‌های ثابت جدا شده است. HTML حاصل با نسخهٔ مرجع از نظر بایتی یکسان است.
- کد سرور اولیه در backend است. 4 تست دسترسی پایه و آزمون‌های مرجع آفلاین در محیط آماده‌سازی اجرا و قبول شده‌اند. هنگام اجرای تست سرور یک هشدار deprecation برای httpx از Starlette دیده شد. سازگاری وابستگی‌های تست را موقع به‌روزرسانی بررسی کن.
- `docs/ui-inventory.csv` شامل 154 ردیف تعریف کد است و ستون‌های پیاده‌سازی و آزمون برای تکمیل در نسخهٔ آنلاین خالی‌اند. `docs/current-api.json` وضعیت اولیهٔ 13 مسیر را ثبت می‌کند.
- تا این نقطه انتقال به PostgreSQL، نسخهٔ آنلاین فروش، worker و ربات‌های کامل آغاز نشده‌اند. هیچ‌یک از 32 سناریوی پذیرش نسخهٔ آنلاین در این نقطه قبول‌شده فرض نمی‌شود. اطلاعات اتصال عملیاتی در بسته نیست.
- اولین کار خواندن مأموریت و اجرای `python tools/check_baseline.py` و `python backend/test_gate.py` در محیط آماده است. سپس ماژول عضویت، migration و اولین گردش خرید را پیاده کن.

## قالب ثبت ادامهٔ کار

برای هر مرحله عنوان و تاریخ، فایل‌های جدید یا اصلاح‌شده، آخرین migration، تغییرات قرارداد، تصمیم فنی و دلیل، دستور و نتیجهٔ تست، وضعیت اتصال بیرونی، موانع واقعی و اولین قدم بعدی را ثبت کن. دادهٔ شخصی، لینک اتصال، توکن یا رمز را در گزارش ننویس.
 
## 2026-12-12 ـ انتقال عضویت
بررسی مرجع و چهار تست اولیه موفق بود. backend/database.py و migration 001 برای PostgreSQL و آزمون SQLite، ارتقای scrypt به Argon2id و TTL اضافه شد. مرحله بعد اجرای مجدد python backend/test_gate.py و گردش فروش است.

## 2026-12-12 ـ فروش و رابط، migration 002
backend/shop.py و frontend به قالب‌های خصوصی متصل شدند. چهار تست دسترسی پس از انتقال پذیرفته شدند، برای رفع خطای پاک‌سازی SQLite اتصال‌های آن به NullPool تغییر کرد. python backend/test_shop.py با PV_TEST_URL روی PostgreSQL 18 موفق بود، شامل خرید کارت، کنترل مالکیت رسید و راز، تحویل، قطع اتصال دیتابیس، QR و رقابت کیف پول و تمدید. node tools/browser.cjs در Chrome با SQLite موقت و دو نشست از انتخاب پلن تا رسید و تحویل و مشاهده گذشت. عرض صفحه اصلی در پنج اندازه برابر viewport بود. تطبیق پیکسلی انجام نشده است. ادامه با صف و پشتیبان و اجرای مجدد تست‌ها.

## 2026-12-12 ـ عملیات و حساب‌ها، migration 003 و 004
worker.py، telegram.py، archive.py، legacy.py، recovery.py، drafts.py، management.py و reports.js اضافه شدند. تقویم، بازسازی جدا، ربات با انتقال آزمایشی، انتقال حساب، ورود 25 پیش‌نویس پنهان، گزارش و TOTP در test_ops و test_extra آزمایش شدند. Compose موقت وب و worker و PostgreSQL 18 را اجرا کرد و health موفق بود. هیچ مقصد عملیاتی تنظیم نشد.
## 2026-12-12 ـ جبران و مالی، migration 005
compensate.py، تنظیمات و واگذاری سرویس، نمودارها و تست خرید گسترش یافتند. test_shop روی PostgreSQL و browser.cjs با Chrome مجدداً گذشتند. مرحله بعد بازبینی مجوزها و اجرای یکجای آزمون‌هاست.

## 2026-12-12 ـ موجودی، ربات و اسناد تحویل، migration 006 تا 008
stock.py و bots.py و scheduler.py و تفکیک منابع ظاهری در frontend اضافه شد. آزمون خرید و بازیابی روی PostgreSQL 18، جلوگیری از استرداد تکراری، ظرفیت آخر کوپن، خرید هم‌زمان، واگذاری از موجودی، تطبیق تأخیر، رد لغو تمدید قبلی، نسخه‌بندی برنامه، گزارش و صفحه‌بندی 510 عضو و مسیر مرورگر در 5 عرض و 10 نما گذشتند. استعلام و ارسال واقعی خاموش‌اند. برای بررسی کل مجموعه از python tools/check_all.py --browser استفاده شود.

## ادامهٔ 2026-12-12 ـ migration 010
بازیابی مستقل PostgreSQL، نقش محدود runtime، پاک‌سازی رسید با پیش‌نمایش، احراز دوباره مالک، انتقال انتخاب خرید ربات، نسخه‌بندی کاتالوگ، وب‌هوک امضاشده و worker افزونهٔ صدور و ناظر پرداخت اضافه شدند. test_shop.py روی PostgreSQL با افزونه ساختگی بررسی کرد که timeout پس از اثر بیرونی ابتدا reconcile می‌شود و پاسخ مبهم به needs_review می‌رود. نتیجه اندازه‌گیری مستقل در docs/benchmark.json و راه‌اندازی در docs/local-run.md است.
اجرای نهایی tools/check_all.py --browser روی migration 010 با PostgreSQL و Chrome با کد خروجی صفر پایان یافت.

نصاب Bash و منوی انگلیسی مستقل اضافه شد. نصب و نصب مجدد، مجوز .env، حفظ کلیدها و مسیر فرمان وضعیت و بکاپ در کانتینر Linux با Docker آزمایشی بررسی شد.

## 2026-12-12 — Linux installer networking and storage

Fresh installs support a domain prompt, automatic HTTPS via Caddy, free-port selection, and a loopback upstream for an existing HTTPS proxy. Persistent database, backup and Caddy files use the installation directory. Four isolated Linux configuration scenarios passed (default domain, occupied HTTP, occupied HTTPS, occupied local port). Compose configuration and Caddyfile validation passed. Public certificate issuance was not exercised.
Installer 0.2.1 adds root Debian/Ubuntu Docker bootstrapping and resumes the pre-configuration 0.2.0 failure.
Installer 0.2.2 uses apt candidate versions and prefers the native Ubuntu engine, Compose and Buildx packages. An isolated Ubuntu 26.04 run resumed from the 0.2.1 marker, selected valid candidates and reached package downloads. The final package installation and daemon startup were not confirmed. Verified standalone payload integrity and Bash syntax.
Installer 0.2.3 normalizes application source permissions inside the image. Reproduced unreadable migration sources from the published 0.2.2 archive. Built from the restricted extracted context and migrated a fresh PostgreSQL 18 database to revision 010 as the image user. The installer can update the Dockerfile and installation script in a configured 0.2.2 release.
Installer 0.2.4 updates the owner CLI to retry malformed usernames before reading passwords. Verified a malformed UTF-8 prefix, a valid username, a short password and a valid password in sequence, ending in owner creation on a disposable migrated SQLite database.
Installer 0.3.0 adds generated owner credentials, existing owner detection, confirmed password rotation with session invalidation, domain reconfiguration, TLS expiry checks, gateway logs and backup listing. Tested owner creation, repeated provisioning and rotation against a migrated ephemeral database and tested local-to-domain configuration and domain changes. No public ACME issuance was attempted.
Redline UI preview 0.4.0-rc.1 restores the reference owner rail, dashboard charts, membership table, catalog layout, transaction list, bot setup tabs and customer catalog and renewal templates. Account, sales and payment actions use the server. Ran 17 backend tests and Chromium signup, approval, purchase, owner review and delivery flows. Browser comparison against the original HTML passes one-pixel geometry tolerance for the dashboard shell and chart positions at 390 and 1366 pixels. Whole-interface visual and interaction parity is still outstanding.
0.4.0-rc.2 adds private Telegram owner /start and sales webhook registration on explicit bot configuration. W-UI connections use the operator API and encrypted wuo_ tokens. Operators select an assigned server and bind a sales plan. Verified simulated remote creation, subscription delivery and renewal with the real purchase worker on SQLite and PostgreSQL 18, the management form in Chromium, and an in-place rc.1 package update with Compose mocked. No live Telegram or W-UI account was used.

## Catalog editor and starter plans

Grouped plan cards and responsive, two-part editors. Migration 012 adds three editable disabled plans per existing service type, and creates a disabled type for either missing category. New service types receive their examples in the same transaction. Backup restoration preserves the captured catalog. SQLite acceptance and Chromium browser checks passed, including editing and reopening samples in both categories and form fit at 390 and 1366 pixels. PostgreSQL concurrency was not exercised in this run.

## Panel families and terminal menu
Migration 013 adds personal, team and reseller panel families with three editable configurations each. Starter prices and capacities are examples. Existing customized resources are preserved. The English terminal menu now groups service, owner, TLS and backup commands. Verified the 012-to-head upgrade, repeated migration, SQLite acceptance suite, browser editing and navigation through all four terminal submenus under a Linux pseudo-terminal.

## Volume-based W-UI resellers
Reviewed upstream W-UI a08b2b3 (admin sessions, reseller routes, group and quota fields, user ceilings and binary traffic units). Added separate encrypted admin credentials, role and server checks, stable reseller identity, mapped quota-only renewals, unlimited duration and user limits, migration 014 and draft sample updates. The mock provider integration test covers login plus binding cookie, resale under admin, initial 2 TB delivery, same-account top-up to 4 TB, preserved consumption, repeated delivery and finite time/user limits. Existing config provisioning still uses the operator token. The live provider and PostgreSQL were not exercised in this run.
