# اجرای محلی Phoenix Verify

نسخهٔ آنلاین شامل وب FastAPI، پردازش پس‌زمینه، PostgreSQL 18 و Alembic است. قالب‌ها و منابع نمایشی از Redline گرفته شده‌اند. پوشهٔ reference برای بازسازی مرجع و آزمون مقایسه استفاده می‌شود. حساب اولیه و دادهٔ فروش را هنگام راه‌اندازی خودتان می‌سازید.

## شروع از سیستم تمیز

Docker با Compose v2 و Python 3.12 لازم است. در پوشهٔ حاوی compose.yaml فرمان‌های زیر را اجرا کنید. فایل .env یک بار با رمزها و کلیدهای تصادفی ایجاد می‌شود. نسخهٔ پشتیبان این فایل را در محل خصوصیِ جدا از پایگاه و آرشیو نگه دارید.

**Windows PowerShell**

```powershell
py -3.12 tools/local_env.py
docker compose up --build --wait
docker compose exec web python access.py
```

**Linux**

```bash
python3 tools/local_env.py
docker compose up --build --wait
docker compose exec web python access.py
```

فرمان سوم نام کاربری و رمز مالک را در ترمینال می‌گیرد. سپس [سامانهٔ محلی](http://127.0.0.1:8000) را باز کنید. مالک در کاتالوگ پلن و در مالی مقصد پرداخت را ثبت می‌کند. عضو از یک مرورگر جدا درخواست عضویت می‌فرستد و پس از تأیید مالک دوباره وارد می‌شود. برای توقف موقت از `docker compose stop` و برای ادامه از `docker compose start` استفاده کنید.

پروژه‌هایی که پیش از جداسازی نقش پایگاه راه افتاده‌اند به مقدار تازهٔ PV_RUNTIME_PASSWORD در محیط خود نیاز دارند. کلیدهای قبلی PV_KEY و PV_BACKUP_KEY را حفظ کنید. سرویس migrate نقش phoenix_runtime را ایجاد می‌کند. وب و worker از این نقش با مجوز محدود استفاده می‌کنند.

## حساب و تلگرام

- بازیابی رمز محلی با `docker compose exec web python recovery.py` انجام می‌شود. رمز تازه نشست‌ها و اتصال تلگرام حساب را باطل می‌کند.
- برای مالک، PV_TOTP یک seed معتبر Base32 مشترک با برنامهٔ احراز هویت است. پس از تنظیم آن سرویس web را بازسازی کنید. کد شش‌رقمی همان بازهٔ زمانی یک‌بار پذیرفته می‌شود. برای بازیابی عامل، مدیر سیستم seed را در محیط محلی تعویض و نشست‌ها را از طریق recovery.py باطل می‌کند.
- اتصال تلگرام از حساب عضو آغاز می‌شود. عضو پس از Start در ربات باید شناسهٔ عددی را در همان نشست سایت تأیید کند. دستورهای /services و /orders و /plans به داده‌های حساب فعلی محدودند. /buy PLAN و /renew SERVICE PLAN انتخاب را به مدت 10 دقیقه به فرم خرید همان عضو منتقل می‌کنند. قیمت و تأیید خرید در سرور سایت بررسی می‌شود.
- پنل مالک تب‌های جدا برای هویت دو ربات و مقصد بکاپ دارد. کلید رمز توکن‌ها PV_BOT_KEY است. در Compose محلی استعلام و ارسال واقعی خاموش‌اند. آزمون کلاینت با انتقال ساختگی اجرا می‌شود. قراردادهای تأمین‌کننده و ناظر رمزارز در backend/providers.py قرار دارند. صدور از موجودی یا تحویل دستی و بررسی دستی پرداخت با API داخلی قابل استفاده است.

## نسخهٔ پشتیبان

ساخت، دانلود، حذف، زمان‌بندی و بازگردانی همه در صفحهٔ «پشتیبان‌گیری» پنل مالک است. worker فایل .pv را در حجم backups می‌نویسد و web همان حجم را می‌خواند. بازگردانی از صفحه، دادهٔ فعال را پس از ساخت یک نسخهٔ احتیاطی جایگزین می‌کند؛ بستهٔ انتقال (tgz) روی سروری با کلیدهای دیگر هم باز می‌شود. دستورهای زیر برای کار از ترمینال‌اند. در فرمان زیر نام فایل ثبت‌شده در تاریخچه را به جای NAME.pv بگذارید.

```sh
docker compose exec worker python archive.py /srv/backups/NAME.pv
docker compose cp worker:/srv/backups/NAME.pv ./NAME.pv
```

فرمان اول نسخه را در SQLite موقت بازسازی و دفتر مالی را کنترل می‌کند. فرمان دوم فایل رمزدار را برای نگهداری مستقل کپی می‌کند. آزمون بازیابی PostgreSQL با `python backend/archive.py --verify-postgres NAME.pv` اجرا می‌شود. DATABASE_URL، PV_BACKUP_KEY و PV_RESTORE_TEST_URL باید در محیط موجود باشند. نشانی آخر به سرور آزمایشی با مجوز ساخت پایگاه اشاره می‌کند. آزمون یک پایگاه تصادفی تازه می‌سازد و پس از بررسی همان پایگاه را برمی‌دارد. جدول‌های نشست و صف ارسال و توکن‌های ربات وارد نسخه نمی‌شوند. رمزگشایی مشخصات سرویس پس از بازیابی به PV_KEY اصلی احتیاج دارد. آزمون‌های ترمینال، دادهٔ فعال را تعویض نمی‌کنند.

## آزمون‌های قابل تکرار

برای تست مرورگر، Chrome، Node.js 24 و Playwright ثبت‌شده در package-lock.json لازم است. پورت 8000 برای سرور موقت آزمون مرورگر آزاد باشد. آزمون‌ها حساب‌ها، کلیدها و پایگاه‌های آزمایشی جدا می‌سازند.

**PowerShell**

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock
npm ci
.venv/Scripts/python tools/check_all.py --browser
.venv/Scripts/python tools/check_compose.py
```

**Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
npm ci
.venv/bin/python tools/check_all.py --browser
.venv/bin/python tools/check_compose.py
```

برای اجرای آزمون رقابت و بازیابی روی PostgreSQL، PV_TEST_URL را در محیط به یک سرور اختصاصی آزمایشی با مجوز ساخت schema و database تنظیم کنید. اگر این متغیر تنظیم نشده باشد، آزمون فروش SQLite را به کار می‌گیرد. `python tools/benchmark.py` با PV_TEST_URL کارایی فهرست اعضا را روی 510 عضو مصنوعی اندازه می‌گیرد. `python tools/openapi.py` قرارداد API را بازتولید می‌کند. [قرارداد API](online-api.json)، [پوشش پذیرش](online-status.md) و [تعریف سناریوها](Acceptance.md) در همین پوشه هستند.

## انتقال اختیاری

در محیط توسعه با DATABASE_URL مقصد و آخرین migration، `python backend/legacy.py PATH` دادهٔ SQLite قدیمی را فقط بررسی می‌کند. با افزودن `--apply` انتقال به مقصد خالی در یک تراکنش انجام می‌شود. نسخهٔ آفلاین HTML منبع حساب‌ها نیست. `python backend/drafts.py` در checkout محلی پیش‌نویس‌های غیرفعال پلن و آموزش را از reference وارد می‌کند. ورود دوباره اقلام موجود را تغییر نمی‌دهد.
