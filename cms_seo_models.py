"""
cms_seo_models.py
==================

مدل ذخیره‌سازی متادیتای سئوی هر مقاله. کاملاً جدا از cms_models.py (فاز ۱)
و cms_publishing_models.py (فاز ۲) — فقط از طریق article_id به مقاله اشاره
می‌کند و هیچ رابطه‌ی معکوسی روی مدل Article اضافه نمی‌شود.
"""

import enum
from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, JSON, Enum

from cms_database import CmsBase


class TwitterCardType(str, enum.Enum):
    SUMMARY = "summary"
    SUMMARY_LARGE_IMAGE = "summary_large_image"


class ArticleSchemaType(str, enum.Enum):
    ARTICLE = "Article"
    BLOG_POSTING = "BlogPosting"
    NEWS_ARTICLE = "NewsArticle"


class SEOMeta(CmsBase):
    __tablename__ = "cms_seo_meta"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("cms_articles.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)

    # Meta پایه
    meta_title = Column(String(70), nullable=True)
    meta_description = Column(String(200), nullable=True)
    canonical_url = Column(String(500), nullable=True)

    # Robots
    robots_index = Column(Boolean, default=True)
    robots_follow = Column(Boolean, default=True)
    robots_advanced = Column(String(200), nullable=True)  # مثل max-snippet:-1, max-image-preview:large

    # Open Graph
    og_title = Column(String(100), nullable=True)
    og_description = Column(String(300), nullable=True)
    og_image_id = Column(Integer, ForeignKey("cms_media_assets.id"), nullable=True)

    # Twitter Card
    twitter_card_type = Column(Enum(TwitterCardType), default=TwitterCardType.SUMMARY_LARGE_IMAGE)
    twitter_title = Column(String(100), nullable=True)
    twitter_description = Column(String(300), nullable=True)
    twitter_image_id = Column(Integer, ForeignKey("cms_media_assets.id"), nullable=True)

    # Schema.org
    article_schema_type = Column(Enum(ArticleSchemaType), default=ArticleSchemaType.BLOG_POSTING)
    faq_items = Column(JSON, default=list)          # [{question, answer}, ...]
    breadcrumb_override = Column(JSON, nullable=True)  # [{name, url}, ...] در صورت نیاز به بازنویسی دستی

    # کلمات کلیدی
    focus_keyword = Column(String(150), nullable=True)
    additional_keywords = Column(JSON, default=list)  # ["کلمه۱", "کلمه۲", ...]

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
