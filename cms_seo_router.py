"""
cms_seo_router.py
===================

ماژول ۳ - SEO Assistant.

وظیفه‌ی این ماژول فقط «تحلیل و مدیریت متادیتای سئوی مقاله» است. هیچ
Endpoint ای در این فایل وضعیت انتشار مقاله (status/published_at/...) یا
محتوای اصلی مقاله را تغییر نمی‌دهد — فقط آن‌ها را برای تحلیل می‌خواند.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from cms_database import get_cms_db
import cms_models
from cms_security import get_current_admin
from pages import SITE_URL

import cms_seo_schemas as schemas
from cms_seo_models import SEOMeta
from cms_seo_analyzer import (
    strip_tags, count_words, extract_headings, extract_images, extract_links,
    keyword_density, top_keywords, readability_score,
)

router = APIRouter(
    prefix="/admin/blog/seo-assistant",
    tags=["cms-seo"],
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


def _get_or_create_meta(db: Session, article_id: int) -> SEOMeta:
    meta = db.query(SEOMeta).filter(SEOMeta.article_id == article_id).first()
    if not meta:
        meta = SEOMeta(article_id=article_id)
        db.add(meta)
        db.commit()
        db.refresh(meta)
    return meta


# ------------------------------------------------------------------ Meta --

@router.get("/{article_id}", response_model=schemas.SEOMetaOut)
def get_seo_meta(article_id: int, db: Session = Depends(get_cms_db)):
    _get_live_article(db, article_id)
    return _get_or_create_meta(db, article_id)


@router.put("/{article_id}", response_model=schemas.SEOMetaOut)
def update_seo_meta(article_id: int, payload: schemas.SEOMetaUpdate, db: Session = Depends(get_cms_db)):
    _get_live_article(db, article_id)
    meta = _get_or_create_meta(db, article_id)

    data = payload.model_dump(exclude_unset=True)
    if "faq_items" in data and data["faq_items"] is not None:
        data["faq_items"] = [item if isinstance(item, dict) else item.model_dump() for item in payload.faq_items]
    if "breadcrumb_override" in data and data["breadcrumb_override"] is not None:
        data["breadcrumb_override"] = [
            item if isinstance(item, dict) else item.model_dump() for item in payload.breadcrumb_override
        ]

    for field, value in data.items():
        setattr(meta, field, value)

    db.commit()
    db.refresh(meta)
    return meta


# -------------------------------------------------------------- Analysis --

@router.get("/{article_id}/analyze", response_model=schemas.SEOAnalysisOut)
def analyze_article(article_id: int, db: Session = Depends(get_cms_db)):
    article = _get_live_article(db, article_id)
    meta = _get_or_create_meta(db, article_id)

    html = article.content or ""
    word_count = count_words(html)
    headings = extract_headings(html)
    images = extract_images(html)
    links = extract_links(html, SITE_URL)
    readability = readability_score(html)

    missing_alt_images = [img["tag"][:80] for img in images if not img["alt"].strip()]
    missing_h2 = not any(level == 2 for level, _ in headings)
    missing_faq = not bool(meta.faq_items)
    missing_internal_links = len(links["internal"]) == 0
    missing_external_links = len(links["external"]) == 0

    density = {}
    if meta.focus_keyword:
        density[meta.focus_keyword] = keyword_density(html, meta.focus_keyword)
    for kw in (meta.additional_keywords or [])[:5]:
        density[kw] = keyword_density(html, kw)

    # --- تشخیص عنوان/متا تکراری در بین سایر مقالات ---
    duplicate_title_ids = [
        a.id for a in db.query(cms_models.Article.id, cms_models.Article.title)
        .filter(cms_models.Article.id != article_id, cms_models.Article.deleted_at.is_(None))
        .filter(cms_models.Article.title.ilike(article.title.strip()))
        .all()
    ]
    duplicate_meta_title_ids = []
    if meta.meta_title:
        duplicate_meta_title_ids = [
            m.article_id for m in db.query(SEOMeta.article_id)
            .filter(SEOMeta.article_id != article_id, SEOMeta.meta_title.ilike(meta.meta_title.strip()))
            .all()
        ]

    keywords = top_keywords(html, top_n=10)
    keyword_suggestions = [w for w, _ in keywords[:5]]
    related_keywords = [w for w, _ in keywords[5:10]]
    lsi_keywords = [w for w, _ in keywords]  # نسخه‌ی آماری؛ توضیح محدودیت در پیام بالای فاز

    # --------------------------------------------------------- SEO Score --
    issues: List[schemas.SEOIssue] = []
    score = 0

    def check(condition: bool, points: int, code: str, message: str, severity: str = "warning"):
        nonlocal score
        if condition:
            score += points
        else:
            issues.append(schemas.SEOIssue(code=code, severity=severity, message=message))

    check(bool(meta.meta_title) and 30 <= len(meta.meta_title) <= 60, 10,
          "meta_title", "Meta Title باید بین ۳۰ تا ۶۰ کاراکتر باشد.")
    check(bool(meta.meta_description) and 70 <= len(meta.meta_description) <= 160, 10,
          "meta_description", "Meta Description باید بین ۷۰ تا ۱۶۰ کاراکتر باشد.")
    check(bool(meta.focus_keyword), 5, "focus_keyword", "کلمه کلیدی اصلی (Focus Keyword) تعیین نشده است.")
    check(bool(meta.focus_keyword) and meta.focus_keyword.strip() in article.title, 10,
          "keyword_in_title", "کلمه کلیدی اصلی در عنوان مقاله وجود ندارد.")
    check(bool(meta.focus_keyword) and meta.meta_description and meta.focus_keyword.strip() in meta.meta_description,
          5, "keyword_in_meta_description", "کلمه کلیدی اصلی در Meta Description وجود ندارد.")
    if meta.focus_keyword:
        d = density.get(meta.focus_keyword, 0)
        check(0.5 <= d <= 2.5, 10, "keyword_density",
              f"چگالی کلمه کلیدی ({d}%) خارج از بازه‌ی ایده‌آل ۰.۵ تا ۲.۵ درصد است.")
    check(word_count >= 300, 10, "word_count", "تعداد کلمات مقاله کمتر از ۳۰۰ کلمه است.")
    check(not missing_h2, 10, "missing_h2", "مقاله فاقد تیتر H2 است.")
    check(len(missing_alt_images) == 0, 10, "missing_alt", "برخی تصاویر فاقد متن جایگزین (Alt) هستند.")
    check(not missing_internal_links, 5, "internal_links", "مقاله هیچ لینک داخلی ندارد.")
    check(not missing_external_links, 5, "external_links", "مقاله هیچ لینک خارجی معتبری ندارد.")
    check(bool(meta.canonical_url), 5, "canonical", "Canonical URL تنظیم نشده است.")
    check(not duplicate_title_ids, 5, "duplicate_title", "عنوان این مقاله با مقاله‌ی دیگری یکسان است.",
          severity="error")
    check(not duplicate_meta_title_ids, 5, "duplicate_meta_title", "Meta Title با مقاله‌ی دیگری تکراری است.",
          severity="error")

    seo_score = max(0, min(100, score))

    return schemas.SEOAnalysisOut(
        article_id=article_id,
        seo_score=seo_score,
        word_count=word_count,
        keyword_density=density,
        readability=readability,
        headings=[{"level": lvl, "text": txt} for lvl, txt in headings],
        missing_h2=missing_h2,
        missing_alt_images=missing_alt_images,
        missing_faq=missing_faq,
        internal_links_count=len(links["internal"]),
        external_links_count=len(links["external"]),
        missing_internal_links=missing_internal_links,
        missing_external_links=missing_external_links,
        duplicate_meta_title=duplicate_meta_title_ids,
        duplicate_title=duplicate_title_ids,
        keyword_suggestions=keyword_suggestions,
        related_keywords=related_keywords,
        lsi_keywords=lsi_keywords,
        issues=issues,
    )


# ------------------------------------------------------------ JSON-LD -----

def _build_article_schema(article: cms_models.Article, meta: SEOMeta) -> dict:
    url = f"{SITE_URL}/blog/{article.slug}" if SITE_URL else f"/blog/{article.slug}"
    return {
        "@context": "https://schema.org",
        "@type": meta.article_schema_type.value if meta.article_schema_type else "BlogPosting",
        "headline": meta.meta_title or article.title,
        "description": meta.meta_description or (article.excerpt or ""),
        "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "datePublished": article.published_at.isoformat() if article.published_at else None,
        "dateModified": article.updated_at.isoformat() if article.updated_at else None,
    }


def _build_faq_schema(meta: SEOMeta) -> Optional[dict]:
    if not meta.faq_items:
        return None
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item.get("question", ""),
                "acceptedAnswer": {"@type": "Answer", "text": item.get("answer", "")},
            }
            for item in meta.faq_items
        ],
    }


def _build_breadcrumb_schema(article: cms_models.Article, meta: SEOMeta) -> dict:
    if meta.breadcrumb_override:
        items = meta.breadcrumb_override
    else:
        items = [{"name": "خانه", "url": SITE_URL or "/"}, {"name": "وبلاگ", "url": f"{SITE_URL}/blog"}]
        if article.category:
            items.append({"name": article.category.name, "url": f"{SITE_URL}/blog?category={article.category.slug}"})
        items.append({"name": article.title, "url": f"{SITE_URL}/blog/{article.slug}"})

    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": item["name"], "item": item["url"]}
            for i, item in enumerate(items)
        ],
    }


@router.get("/{article_id}/schema/article")
def get_article_schema(article_id: int, db: Session = Depends(get_cms_db)):
    article = _get_live_article(db, article_id)
    meta = _get_or_create_meta(db, article_id)
    return _build_article_schema(article, meta)


@router.get("/{article_id}/schema/faq")
def get_faq_schema(article_id: int, db: Session = Depends(get_cms_db)):
    article = _get_live_article(db, article_id)
    meta = _get_or_create_meta(db, article_id)
    schema = _build_faq_schema(meta)
    if not schema:
        raise HTTPException(status_code=404, detail="برای این مقاله هیچ FAQ ای تعریف نشده است.")
    return schema


@router.get("/{article_id}/schema/breadcrumb")
def get_breadcrumb_schema(article_id: int, db: Session = Depends(get_cms_db)):
    article = _get_live_article(db, article_id)
    meta = _get_or_create_meta(db, article_id)
    return _build_breadcrumb_schema(article, meta)


# ------------------------------------------------------------- Report -----

@router.get("/{article_id}/report", response_model=schemas.SEOReportOut)
def seo_report(article_id: int, db: Session = Depends(get_cms_db)):
    article = _get_live_article(db, article_id)
    meta = _get_or_create_meta(db, article_id)
    analysis = analyze_article(article_id, db)

    return schemas.SEOReportOut(
        article_id=article_id,
        meta=meta,
        analysis=analysis,
        article_schema=_build_article_schema(article, meta),
        faq_schema=_build_faq_schema(meta),
        breadcrumb_schema=_build_breadcrumb_schema(article, meta),
    )
