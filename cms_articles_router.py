"""
cms_articles_router.py
=======================

مدیریت مقالات وبلاگ (ماژول ۱ - CMS). طبق مشخصات پروژه، این ماژول فقط
مسئول «مدیریت مقاله» است (ایجاد/ویرایش/حذف/پیش‌نویس/دسته‌بندی/برچسب/تصویر
شاخص/تاریخ‌ها). منطق «فقط انتشار» (Publishing System) عمداً اینجا پیاده‌سازی
نشده و به فاز ۲ موکول شده تا هم‌پوشانی بین ماژول‌ها اتفاق نیفتد.

تمام Endpoint ها پشت احراز هویت ادمین (get_current_admin) قرار دارند.
"""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from cms_database import get_cms_db
import cms_models
import cms_schemas
from cms_security import get_current_admin
from cms_utils import slugify, unique_slug

router = APIRouter(
    prefix="/admin/blog/articles",
    tags=["cms-articles"],
    dependencies=[Depends(get_current_admin)],
)


def _get_article_or_404(db: Session, article_id: int) -> cms_models.Article:
    article = (
        db.query(cms_models.Article)
        .options(joinedload(cms_models.Article.tags))
        .filter(cms_models.Article.id == article_id, cms_models.Article.deleted_at.is_(None))
        .first()
    )
    if not article:
        raise HTTPException(status_code=404, detail="مقاله یافت نشد.")
    return article


def _apply_tags(db: Session, article: cms_models.Article, tag_ids: Optional[List[int]]):
    if tag_ids is None:
        return
    tags = db.query(cms_models.Tag).filter(cms_models.Tag.id.in_(tag_ids)).all()
    article.tags = tags


@router.get("", response_model=cms_schemas.ArticleListResponse)
def list_articles(
    db: Session = Depends(get_cms_db),
    status_filter: Optional[cms_models.ArticleStatus] = Query(default=None, alias="status"),
    category_id: Optional[int] = None,
    search: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(cms_models.Article).filter(cms_models.Article.deleted_at.is_(None))

    if status_filter:
        query = query.filter(cms_models.Article.status == status_filter)
    if category_id:
        query = query.filter(cms_models.Article.category_id == category_id)
    if search:
        query = query.filter(cms_models.Article.title.ilike(f"%{search}%"))

    total = query.count()
    items = (
        query.order_by(cms_models.Article.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return cms_schemas.ArticleListResponse(
        total=total, page=page, page_size=page_size, items=items
    )


@router.get("/trash", response_model=cms_schemas.ArticleListResponse)
def list_trash(
    db: Session = Depends(get_cms_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(cms_models.Article).filter(cms_models.Article.deleted_at.isnot(None))
    total = query.count()
    items = (
        query.order_by(cms_models.Article.deleted_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return cms_schemas.ArticleListResponse(
        total=total, page=page, page_size=page_size, items=items
    )


@router.get("/{article_id}", response_model=cms_schemas.ArticleOut)
def get_article(article_id: int, db: Session = Depends(get_cms_db)):
    return _get_article_or_404(db, article_id)


@router.post("", response_model=cms_schemas.ArticleOut, status_code=status.HTTP_201_CREATED)
def create_article(
    payload: cms_schemas.ArticleCreate,
    db: Session = Depends(get_cms_db),
    current_admin: cms_models.AdminUser = Depends(get_current_admin),
):
    base_slug = slugify(payload.slug or payload.title)
    slug = unique_slug(db, cms_models.Article, base_slug)

    article = cms_models.Article(
        title=payload.title,
        slug=slug,
        excerpt=payload.excerpt,
        content=payload.content,
        category_id=payload.category_id,
        featured_image_id=payload.featured_image_id,
        status=payload.status,
        scheduled_at=payload.scheduled_at,
        author_id=current_admin.id,
    )
    if payload.status == cms_models.ArticleStatus.PUBLISHED:
        article.published_at = datetime.utcnow()

    db.add(article)
    db.flush()  # برای گرفتن article.id پیش از commit
    _apply_tags(db, article, payload.tag_ids)

    db.commit()
    db.refresh(article)
    return article


@router.put("/{article_id}", response_model=cms_schemas.ArticleOut)
def update_article(
    article_id: int,
    payload: cms_schemas.ArticleUpdate,
    db: Session = Depends(get_cms_db),
):
    article = _get_article_or_404(db, article_id)
    data = payload.model_dump(exclude_unset=True, exclude={"tag_ids"})

    if "slug" in data and data["slug"]:
        data["slug"] = unique_slug(db, cms_models.Article, slugify(data["slug"]), exclude_id=article.id)
    elif "title" in data and not article.slug:
        data["slug"] = unique_slug(db, cms_models.Article, slugify(data["title"]))

    for field, value in data.items():
        setattr(article, field, value)

    if payload.status == cms_models.ArticleStatus.PUBLISHED and not article.published_at:
        article.published_at = datetime.utcnow()

    _apply_tags(db, article, payload.tag_ids)

    db.commit()
    db.refresh(article)
    return article


@router.delete("/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def soft_delete_article(article_id: int, db: Session = Depends(get_cms_db)):
    """حذف نرم — مقاله به سطل زباله می‌رود و حذف قطعی نمی‌شود."""
    article = _get_article_or_404(db, article_id)
    article.deleted_at = datetime.utcnow()
    article.status = cms_models.ArticleStatus.TRASH
    db.commit()


@router.post("/{article_id}/restore", response_model=cms_schemas.ArticleOut)
def restore_article(article_id: int, db: Session = Depends(get_cms_db)):
    article = (
        db.query(cms_models.Article)
        .filter(cms_models.Article.id == article_id, cms_models.Article.deleted_at.isnot(None))
        .first()
    )
    if not article:
        raise HTTPException(status_code=404, detail="مقاله‌ای در سطل زباله با این شناسه یافت نشد.")
    article.deleted_at = None
    article.status = cms_models.ArticleStatus.DRAFT
    db.commit()
    db.refresh(article)
    return article


@router.delete("/{article_id}/permanent", status_code=status.HTTP_204_NO_CONTENT)
def permanently_delete_article(article_id: int, db: Session = Depends(get_cms_db)):
    article = (
        db.query(cms_models.Article)
        .filter(cms_models.Article.id == article_id, cms_models.Article.deleted_at.isnot(None))
        .first()
    )
    if not article:
        raise HTTPException(
            status_code=404,
            detail="فقط مقالاتی که از قبل در سطل زباله هستند قابل حذف دائمی‌اند.",
        )
    db.delete(article)
    db.commit()
