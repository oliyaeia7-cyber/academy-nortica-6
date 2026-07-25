"""
cms_public_blog.py
====================

ماژول ۵ - اتصال نمایش عمومی وبلاگ به CMS.

این فایل فقط می‌خواند (Read-Only): مقالات منتشرشده را از دیتابیس CMS
می‌گیرد و با همان قالب/CSS/ناوبری فعلی سایت (pages.base_page) رندر
می‌کند. هیچ Route جدیدی هم اضافه نمی‌کند — فقط جایگزین منبع داده‌ی
Route های موجود /blog و /blog/{slug} در main.py می‌شود.

Fallback مهم: اگر هیچ مقاله‌ی منتشرشده‌ای در CMS نباشد (مثلاً بلافاصله
بعد از یک دیپلوی تازه که هنوز ادمین چیزی منتشر نکرده)، به‌طور خودکار روی
مقالات هاردکد قدیمی (pages.BLOG_POSTS) Fallback می‌شود تا وبلاگ سایت
هرگز خالی یا ۴۰۴ نمایش داده نشود.
"""

import json
from typing import Optional

from sqlalchemy.orm import joinedload

from cms_database import CmsSessionLocal
import cms_models
from cms_seo_models import SEOMeta

import pages  # فقط برای استفاده از قالب مشترک base_page و Fallback به BLOG_POSTS قدیمی


def _ld_json(data: dict) -> str:
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


def _fetch_published_list():
    db = CmsSessionLocal()
    try:
        articles = (
            db.query(cms_models.Article)
            .options(joinedload(cms_models.Article.category))
            .filter(
                cms_models.Article.status == cms_models.ArticleStatus.PUBLISHED,
                cms_models.Article.deleted_at.is_(None),
            )
            .order_by(cms_models.Article.published_at.desc())
            .all()
        )
        return [
            {
                "title": a.title,
                "slug": a.slug,
                "excerpt": a.excerpt or "",
                "category": a.category.name if a.category else "وبلاگ",
                "published_at": a.published_at,
            }
            for a in articles
        ]
    finally:
        db.close()


def _fetch_published_article(slug: str) -> Optional[dict]:
    db = CmsSessionLocal()
    try:
        article = (
            db.query(cms_models.Article)
            .options(
                joinedload(cms_models.Article.category),
                joinedload(cms_models.Article.featured_image),
            )
            .filter(
                cms_models.Article.slug == slug,
                cms_models.Article.status == cms_models.ArticleStatus.PUBLISHED,
                cms_models.Article.deleted_at.is_(None),
            )
            .first()
        )
        if not article:
            return None

        meta = db.query(SEOMeta).filter(SEOMeta.article_id == article.id).first()

        return {
            "title": article.title,
            "slug": article.slug,
            "content": article.content,
            "excerpt": article.excerpt or "",
            "category": article.category.name if article.category else "وبلاگ",
            "published_at": article.published_at,
            "updated_at": article.updated_at,
            "meta_title": meta.meta_title if meta else None,
            "meta_description": meta.meta_description if meta else None,
            "faq_items": (meta.faq_items or []) if meta else [],
            "robots_index": meta.robots_index if meta else True,
            "robots_follow": meta.robots_follow if meta else True,
            "article_schema_type": meta.article_schema_type.value if (meta and meta.article_schema_type) else "BlogPosting",
        }
    finally:
        db.close()


def _robots_content(data: dict) -> str:
    idx = "index" if data.get("robots_index", True) else "noindex"
    follow = "follow" if data.get("robots_follow", True) else "nofollow"
    return f"{idx}, {follow}"


def _build_article_schema(data: dict) -> str:
    site = pages.SITE_URL or ""
    url = f"{site}/blog/{data['slug']}"
    payload = {
        "@context": "https://schema.org",
        "@type": data.get("article_schema_type") or "BlogPosting",
        "headline": data["meta_title"] or data["title"],
        "description": data["meta_description"] or data["excerpt"] or "",
        "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "image": f"{site}/logo.jpg",
        "datePublished": data["published_at"].isoformat() if data["published_at"] else None,
        "dateModified": data["updated_at"].isoformat() if data["updated_at"] else None,
        "author": {"@type": "Organization", "name": "نورتیکا", "url": site or "/"},
        "publisher": {
            "@type": "Organization", "name": "نورتیکا",
            "logo": {"@type": "ImageObject", "url": f"{site}/logo.jpg"},
        },
    }
    return _ld_json(payload)


def _build_faq_schema(faq_items: list) -> str:
    if not faq_items:
        return ""
    return _ld_json({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item.get("question", ""),
                "acceptedAnswer": {"@type": "Answer", "text": item.get("answer", "")},
            }
            for item in faq_items
        ],
    })


def blog_index_page_dynamic() -> str:
    articles = _fetch_published_list()

    if not articles:
        # هیچ مقاله‌ای در CMS منتشر نشده — به مقالات قدیمی Fallback می‌شود
        return pages.blog_index_page()

    cards = []
    for a in articles:
        cards.append(f"""
<a href="/blog/{a['slug']}" class="card" style="display:block;text-decoration:none;color:inherit;">
  <span class="badge-note">{a['category']}</span>
  <h2 style="margin-top:10px;">{a['title']}</h2>
  <p style="color:var(--text-muted);">{a['excerpt']}</p>
</a>""")

    body = f"""
<div class="hero">
  <h1>وبلاگ نورتیکا</h1>
  <p>مقالات آموزشی درباره برنامه‌ریزی درسی، آزمون آنلاین و آمادگی کنکور برای دانش‌آموزان متوسطه اول و دوم.</p>
</div>
{"".join(cards)}
"""
    site = pages.SITE_URL or ""
    blog_schema = _ld_json({
        "@context": "https://schema.org",
        "@type": "Blog",
        "name": "وبلاگ نورتیکا",
        "url": f"{site}/blog",
        "blogPost": [
            {
                "@type": "BlogPosting",
                "headline": a["title"],
                "url": f"{site}/blog/{a['slug']}",
                "datePublished": a["published_at"].isoformat() if a["published_at"] else None,
            }
            for a in articles
        ],
    })

    return pages.base_page(
        "وبلاگ نورتیکا | مقالات برنامه‌ریزی درسی، آزمون و کنکور",
        "/blog", body,
        meta_description="مقالات آموزشی نورتیکا درباره برنامه‌ریزی درسی، آزمون آنلاین و آمادگی کنکور برای دانش‌آموزان متوسطه اول و دوم.",
        extra_schema=blog_schema,
        breadcrumb_items=[("خانه", "/"), ("وبلاگ", "/blog")],
    )


def blog_post_page_dynamic(slug: str) -> Optional[str]:
    article = _fetch_published_article(slug)

    if not article:
        # این slug در CMS پیدا نشد — شاید یکی از مقالات قدیمی هاردکد باشد
        return pages.blog_post_page(slug)

    title = article["meta_title"] or article["title"]
    description = article["meta_description"] or article["excerpt"] or "مقاله وبلاگ نورتیکا"

    schema = _build_article_schema(article) + _build_faq_schema(article["faq_items"])

    body = f"""
<article class="card">
  <span class="badge-note">{article['category']}</span>
  <h1 style="margin-top:10px;">{article['title']}</h1>
  {article['content']}
</article>
"""
    return pages.base_page(
        f"{title} | وبلاگ نورتیکا",
        f"/blog/{slug}", body,
        meta_description=description,
        extra_schema=schema,
        breadcrumb_items=[("خانه", "/"), ("وبلاگ", "/blog"), (article["title"], f"/blog/{slug}")],
        robots_content=_robots_content(article),
    )


def all_published_slugs() -> list:
    """برای sitemap.xml — همه‌ی slug های منتشرشده در CMS."""
    return [a["slug"] for a in _fetch_published_list()]
