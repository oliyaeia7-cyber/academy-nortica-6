"""
cms_scheduler.py
=================

اجرای زمان‌بندی‌شده‌ی «انتشار خودکار مقالات معوق» (Publishing Module).

⚠️ محدودیت مهم: روی پلن رایگان Render، سرور در بی‌کاری می‌خوابد و این
Job پس‌زمینه هم متوقف می‌شود. برای اطمینان کامل، Endpoint زیر را با یک
سرویس کرون بیرونی رایگان (مثل cron-job.org) هر ۵-۱۰ دقیقه صدا بزنید:

    POST /admin/blog/publishing/run-scheduled-check
    (نیازمند توکن ادمین در هدر Authorization)

این فایل هیچ وابستگی‌ای به ماژول‌های دیگر (CMS فاز ۱، برنامه‌ریزی، آزمون و ...)
ندارد و فقط جدول cms_articles را برای رکوردهای status=scheduled بررسی می‌کند.
"""

from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from cms_database import CmsSessionLocal
import cms_models

_scheduler = BackgroundScheduler(timezone="UTC")


def publish_due_scheduled_articles() -> int:
    """مقالاتی که scheduled_at آن‌ها فرارسیده را منتشر می‌کند. تعداد منتشرشده را برمی‌گرداند."""
    db = CmsSessionLocal()
    try:
        now = datetime.utcnow()
        due_articles = (
            db.query(cms_models.Article)
            .filter(
                cms_models.Article.status == cms_models.ArticleStatus.SCHEDULED,
                cms_models.Article.scheduled_at.isnot(None),
                cms_models.Article.scheduled_at <= now,
                cms_models.Article.deleted_at.is_(None),
            )
            .all()
        )
        for article in due_articles:
            article.status = cms_models.ArticleStatus.PUBLISHED
            article.published_at = now

        if due_articles:
            db.commit()

        return len(due_articles)
    finally:
        db.close()


def start_scheduler():
    """فقط یک‌بار در startup برنامه فراخوانی شود."""
    if not _scheduler.running:
        _scheduler.add_job(
            publish_due_scheduled_articles,
            trigger="interval",
            minutes=1,
            id="cms_publish_due_articles",
            replace_existing=True,
        )
        _scheduler.start()
