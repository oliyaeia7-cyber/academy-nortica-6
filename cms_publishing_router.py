"""
cms_publishing_router.py
==========================

ماژول ۲ - Publishing System.

وظیفه‌ی این ماژول *فقط* انتشار مقاله است: انتشار فوری، زمان‌بندی، لغو
انتشار، آرشیو، بازگردانی از آرشیو، Preview، Auto Save و Version History.

عمداً هیچ منطق سئو (متا تگ، اسکیما، کلمه کلیدی و ...) اینجا وجود ندارد —
آن بخش کاملاً به ماژول ۳ (SEO Assistant) در فاز بعد سپرده می‌شود.

این ماژول فقط فیلدهای «وضعیت انتشار» مقاله (status, published_at,
scheduled_at, deleted_at) را می‌خواند/می‌نویسد و برای محتوا فقط از طریق
جدول مستقل cms_article_versions اسنپ‌شات می‌گیرد؛ به بقیه‌ی فیلدهای
مقاله (دسته‌بندی، برچسب، تصویر شاخص و ...) که مسئولیت ماژول ۱ است دست
نمی‌زند.
"""

from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from cms_database import get_cms_db
import cms_models
from cms_security import get_current_admin

import cms_publishing_schemas as schemas
from cms_publishing_models import ArticleVersion, VersionSnapshotType
from cms_scheduler import publish_due_scheduled_articles

router = APIRouter(
    prefix="/admin/blog/publishing",
    tags=["cms-publishing"],
    dependencies=[Depends(get_current_admin)],
)


def _get_live_article(db: Session, article_id: int) -> cms_models.Article:
    article = (
        db.query(cms_models.Article)
        .filter(cms_models.Article.id == article_id, cms_models.Article.deleted_at.is_(None))
        .first()
    )
    if not article:
        raise HTTPException(status_code=404, detail="مقاله یافت نشد.")
    return article


def _snapshot(db: Session, article: cms_models.Article, snapshot_type: VersionSnapshotType, admin_id: int):
    db.add(ArticleVersion(
        article_id=article.id,
        title=article.title,
        excerpt=article.excerpt,
        content=article.content,
        snapshot_type=snapshot_type,
        created_by_id=admin_id,
    ))


# ------------------------------------------------------------- Publish ----

@router.post("/{article_id}/publish", response_model=schemas.PublishStatusOut)
def publish_now(
    article_id: int,
    db: Session = Depends(get_cms_db),
    current_admin: cms_models.AdminUser = Depends(get_current_admin),
):
    article = _get_live_article(db, article_id)
    if not article.content or not article.content.strip():
        raise HTTPException(status_code=400, detail="محتوای مقاله خالی است؛ امکان انتشار وجود ندارد.")

    _snapshot(db, article, VersionSnapshotType.PRE_PUBLISH, current_admin.id)

    article.status = cms_models.ArticleStatus.PUBLISHED
    article.published_at = datetime.utcnow()
    article.scheduled_at = None

    db.commit()
    db.refresh(article)
    return article


@router.post("/{article_id}/schedule", response_model=schemas.PublishStatusOut)
def schedule_publish(
    article_id: int,
    payload: schemas.ScheduleRequest,
    db: Session = Depends(get_cms_db),
):
    if payload.scheduled_at <= datetime.utcnow():
        raise HTTPException(status_code=400, detail="زمان زمان‌بندی باید در آینده باشد.")

    article = _get_live_article(db, article_id)
    if not article.content or not article.content.strip():
        raise HTTPException(status_code=400, detail="محتوای مقاله خالی است؛ امکان زمان‌بندی وجود ندارد.")

    article.status = cms_models.ArticleStatus.SCHEDULED
    article.scheduled_at = payload.scheduled_at
    article.published_at = None

    db.commit()
    db.refresh(article)
    return article


@router.post("/{article_id}/unpublish", response_model=schemas.PublishStatusOut)
def unpublish(article_id: int, db: Session = Depends(get_cms_db)):
    """لغو انتشار — مقاله به حالت پیش‌نویس برمی‌گردد ولی حذف نمی‌شود."""
    article = _get_live_article(db, article_id)
    if article.status not in (cms_models.ArticleStatus.PUBLISHED, cms_models.ArticleStatus.SCHEDULED):
        raise HTTPException(status_code=400, detail="این مقاله منتشرشده یا زمان‌بندی‌شده نیست.")

    article.status = cms_models.ArticleStatus.DRAFT
    article.scheduled_at = None
    # published_at عمداً پاک نمی‌شود تا سابقه‌ی «آخرین انتشار» حفظ شود.

    db.commit()
    db.refresh(article)
    return article


@router.post("/{article_id}/archive", response_model=schemas.PublishStatusOut)
def archive(article_id: int, db: Session = Depends(get_cms_db)):
    article = _get_live_article(db, article_id)
    article.status = cms_models.ArticleStatus.ARCHIVED
    article.scheduled_at = None
    db.commit()
    db.refresh(article)
    return article


@router.post("/{article_id}/restore", response_model=schemas.PublishStatusOut)
def restore_from_archive(article_id: int, db: Session = Depends(get_cms_db)):
    """بازگردانی مقاله‌ی آرشیوشده به حالت پیش‌نویس."""
    article = _get_live_article(db, article_id)
    if article.status != cms_models.ArticleStatus.ARCHIVED:
        raise HTTPException(status_code=400, detail="فقط مقالات آرشیوشده قابل بازگردانی از این مسیرند.")
    article.status = cms_models.ArticleStatus.DRAFT
    db.commit()
    db.refresh(article)
    return article


# ------------------------------------------------------------- Preview ----

@router.get("/{article_id}/preview", response_model=schemas.PreviewOut)
def preview_json(article_id: int, db: Session = Depends(get_cms_db)):
    article = _get_live_article(db, article_id)
    return schemas.PreviewOut(
        id=article.id, title=article.title, excerpt=article.excerpt,
        content=article.content, status=article.status.value,
    )


@router.get("/{article_id}/preview/html", response_class=HTMLResponse)
def preview_html(article_id: int, db: Session = Depends(get_cms_db)):
    """پیش‌نمایش HTML ساده (فقط برای ادمین، noindex) — بدون هیچ قالب سئو."""
    article = _get_live_article(db, article_id)
    safe_title = article.title.replace("<", "&lt;").replace(">", "&gt;")
    html = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="robots" content="noindex, nofollow">
  <title>پیش‌نمایش: {safe_title}</title>
</head>
<body style="font-family:sans-serif; max-width:760px; margin:40px auto; padding:0 16px;">
  <p style="background:#fff3cd; padding:8px 12px; border-radius:6px;">
    این یک پیش‌نمایش داخلی است و توسط موتورهای جست‌وجو ایندکس نمی‌شود.
  </p>
  <h1>{safe_title}</h1>
  <div>{article.content}</div>
</body>
</html>"""
    return HTMLResponse(content=html)


# ------------------------------------------------------------ Autosave ----

@router.post("/{article_id}/autosave", response_model=schemas.AutosaveResponse)
def autosave(
    article_id: int,
    payload: schemas.AutosaveRequest,
    db: Session = Depends(get_cms_db),
    current_admin: cms_models.AdminUser = Depends(get_current_admin),
):
    """
    فقط یک اسنپ‌شات autosave به‌ازای هر مقاله نگه داشته می‌شود (نسخه‌ی قبلی
    autosave جایگزین می‌شود) تا Version History با اسپم پر نشود. این
    Endpoint به رکورد اصلی مقاله دست نمی‌زند — فقط یک نسخه‌ی پیش‌نویس
    جداگانه ذخیره می‌کند.
    """
    article = _get_live_article(db, article_id)

    db.query(ArticleVersion).filter(
        ArticleVersion.article_id == article_id,
        ArticleVersion.snapshot_type == VersionSnapshotType.AUTOSAVE,
    ).delete()

    snapshot = ArticleVersion(
        article_id=article_id,
        title=payload.title if payload.title is not None else article.title,
        excerpt=payload.excerpt if payload.excerpt is not None else article.excerpt,
        content=payload.content if payload.content is not None else article.content,
        snapshot_type=VersionSnapshotType.AUTOSAVE,
        created_by_id=current_admin.id,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)

    return schemas.AutosaveResponse(article_id=article_id, saved_at=snapshot.created_at)


# --------------------------------------------------------- Version History

@router.get("/{article_id}/versions", response_model=List[schemas.VersionOut])
def list_versions(article_id: int, db: Session = Depends(get_cms_db)):
    _get_live_article(db, article_id)
    return (
        db.query(ArticleVersion)
        .filter(ArticleVersion.article_id == article_id)
        .order_by(ArticleVersion.created_at.desc())
        .all()
    )


@router.get("/{article_id}/versions/{version_id}", response_model=schemas.VersionDetailOut)
def get_version(article_id: int, version_id: int, db: Session = Depends(get_cms_db)):
    version = db.query(ArticleVersion).filter(
        ArticleVersion.id == version_id, ArticleVersion.article_id == article_id,
    ).first()
    if not version:
        raise HTTPException(status_code=404, detail="نسخه یافت نشد.")
    return version


@router.post("/{article_id}/versions/{version_id}/restore")
def restore_version(
    article_id: int,
    version_id: int,
    db: Session = Depends(get_cms_db),
    current_admin: cms_models.AdminUser = Depends(get_current_admin),
):
    """محتوای مقاله را از یک نسخه‌ی قدیمی بازمی‌گرداند (خودِ نسخه‌ها حذف نمی‌شوند)."""
    article = _get_live_article(db, article_id)
    version = db.query(ArticleVersion).filter(
        ArticleVersion.id == version_id, ArticleVersion.article_id == article_id,
    ).first()
    if not version:
        raise HTTPException(status_code=404, detail="نسخه یافت نشد.")

    # قبل از بازنویسی، وضعیت فعلی هم به‌عنوان یک نسخه ذخیره می‌شود تا قابل بازگشت بماند
    _snapshot(db, article, VersionSnapshotType.MANUAL, current_admin.id)

    article.title = version.title
    article.excerpt = version.excerpt
    article.content = version.content

    db.commit()
    db.refresh(article)
    return {"message": "محتوای مقاله از نسخه‌ی انتخاب‌شده بازگردانی شد.", "article_id": article.id}


# --------------------------------------------------- External cron hook ---

@router.post("/run-scheduled-check", response_model=schemas.ScheduledCheckResult)
def run_scheduled_check():
    """
    برای فراخوانی توسط یک سرویس کرون بیرونی (مثل cron-job.org) هر چند
    دقیقه، تا حتی وقتی سرور به‌خاطر بی‌کاری خوابیده، با پینگ بیدار شده و
    مقالات معوق منتشر شوند. نیازمند توکن ادمین معتبر است.
    """
    count = publish_due_scheduled_articles()
    return schemas.ScheduledCheckResult(published_count=count, checked_at=datetime.utcnow())
