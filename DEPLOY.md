# راهنمای دیپلوی نورتیکا روی Render (با Docker)

این پروژه از قبل با Docker سازگار است (`Dockerfile` + `render.yaml`
موجودند) — این راهنما فقط مراحل عملی دیپلوی و نکات مخصوص ماژول CMS
(فازهای ۱ تا ۵) را توضیح می‌دهد.

## ۱. ساختار Docker (از قبل آماده بود)

- `Dockerfile`: بر پایه‌ی `python:3.11-slim`، `requirements.txt` را نصب
  می‌کند و با `uvicorn` اجرا می‌شود. نیازی به هیچ پکیج سیستمی اضافه (مثل
  `libpq-dev`) نبود، چون `psycopg2-binary` از قبل باینری کامپایل‌شده دارد.
- `.dockerignore`: در این فاز اضافه شد تا فایل‌های تست، کش پایتون و
  دیتابیس محلی وارد ایمیج نهایی نشوند (ایمیج سبک‌تر و امن‌تر).
- `render.yaml`: از قبل `env: docker` بود، یعنی Render مستقیم از
  `Dockerfile` می‌سازد؛ نیازی به تنظیم دستی Build/Start Command نیست.

## ۲. دیپلوی روی Render

1. ریپازیتوری را در Render به‌عنوان **Blueprint** وصل کنید (Render خودش
   `render.yaml` را می‌خواند).
2. متغیرهای محیطی که باید دستی مقداردهی کنید (چون `sync: false` هستند):

   | متغیر | توضیح | اجباری؟ |
   |---|---|---|
   | `CMS_DATABASE_URL` | آدرس اتصال PostgreSQL (مثلاً از Render Postgres) | برای Production **بله** |
   | `CMS_JWT_SECRET` | یک مقدار تصادفی طولانی، مثلاً خروجی `openssl rand -hex 32` | برای Production **بله** |
   | `GEMINI_API_KEY` | برای هوش مصنوعی واقعی؛ اگر خالی بماند fallback داخلی کار می‌کند | خیر |
   | `ALLOWED_REDIRECT_HOSTS` | فقط اگر ریدایرکت به دامنه‌ی خارجی نیاز است | خیر |

   `SITE_URL` از قبل در `render.yaml` مقداردهی شده — بعد از اولین دیپلوی
   با دامنه‌ی واقعی‌تان جایگزین کنید.

## ۳. ساخت دیتابیس PostgreSQL برای CMS

1. در Render یک **PostgreSQL** جدید بسازید (پلن Free هم برای شروع کافی است).
2. مقدار **Internal Database URL** را کپی کنید.
3. آن را در متغیر محیطی `CMS_DATABASE_URL` سرویس وب‌تان ست کنید.
4. بدون این متغیر، CMS به‌طور خودکار با SQLite محلی کار می‌کند (فقط برای
   تست سریع مناسب است — روی پلن رایگان Render با هر ری‌استارت پاک می‌شود).

## ۴. ساخت اولین ادمین CMS

هیچ Endpoint ثبت‌نام عمومی وجود ندارد (عمداً، برای امنیت). دو راه دارید:

**راه ۱ — از طریق Shell سرویس در داشبورد Render** (اگر برای پلن‌تان
فعال است):
```
python seed_cms_admin.py
```

**راه ۲ — از سیستم خودتان، مستقیم به دیتابیس Production وصل شوید:**
```bash
export CMS_DATABASE_URL="<همان Internal/External Database URL از Render>"
pip install -r requirements.txt
python seed_cms_admin.py
```
(برای اتصال از بیرون Render، باید از **External Database URL** استفاده
کنید، نه Internal.)

## ۵. محدودیت‌های مهم قبل از رفتن به Production واقعی

- **فایل‌های آپلودی Media Library** (`data/cms_media`) روی دیسک محلی
  کانتینر ذخیره می‌شوند. پلن رایگان Render دیسک پایدار ندارد، پس با هر
  دیپلوی/ری‌استارت پاک می‌شوند. راه‌حل‌ها:
  - ارتقا به یک پلن Render که Persistent Disk پشتیبانی می‌کند (بخش
    کامنت‌شده‌ی `disk:` در `render.yaml` را باز کنید)، یا
  - اتصال به یک Object Storage خارجی (S3 / Cloudflare R2) — چون
    `cms_media_router.py` فقط از یک نقطه برای ذخیره‌سازی فایل استفاده
    می‌کند، این تغییر محدود و کم‌ریسک خواهد بود.
- **زمان‌بندی انتشار (Scheduled Publishing)** روی پلن رایگان قابل‌اتکا
  نیست چون سرویس در بی‌کاری می‌خوابد. برای اطمینان، `POST
  /admin/blog/publishing/run-scheduled-check` را با یک کرون بیرونی
  رایگان (مثل cron-job.org) هر ۵-۱۰ دقیقه صدا بزنید.
- تا وقتی هیچ مقاله‌ای در CMS منتشر نشده، `/blog` به‌طور خودکار همان سه
  مقاله‌ی قدیمی هاردکد را نشان می‌دهد (Fallback امن) — این طبیعی است و
  به‌محض انتشار اولین مقاله از پنل CMS، جایگزین می‌شود.

## ۶. تست محلی با Docker (قبل از دیپلوی)

```bash
docker build -t noortika .
docker run -p 10000:10000 \
  -e SITE_URL=http://localhost:10000 \
  -e CMS_JWT_SECRET=dev-secret-for-local-test \
  noortika
```
سپس `http://localhost:10000` را باز کنید. بدون `CMS_DATABASE_URL`،
CMS با SQLite داخل کانتینر کار می‌کند (فقط برای تست).
