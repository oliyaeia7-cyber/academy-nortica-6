"""
cms_models.py
=============

مدل‌های دیتابیس ماژول CMS (وبلاگ). این فایل کاملاً مستقل از models.py اصلی
پروژه است و روی CmsBase (نه Base اصلی) تعریف می‌شود، بنابراین هیچ رابطه یا
Foreign Key ای به جدول‌های کاربران/برنامه‌ریزی/آزمون ندارد.
"""

import enum
from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Table, Enum
)
from sqlalchemy.orm import relationship

from cms_database import CmsBase


class ArticleStatus(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    SCHEDULED = "scheduled"
    ARCHIVED = "archived"
    TRASH = "trash"


# جدول واسط برای رابطه‌ی چند-به-چند مقاله <-> برچسب
article_tags = Table(
    "cms_article_tags",
    CmsBase.metadata,
    Column("article_id", Integer, ForeignKey("cms_articles.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", Integer, ForeignKey("cms_tags.id", ondelete="CASCADE"), primary_key=True),
)


class AdminUser(CmsBase):
    """کاربر ادمین مخصوص پنل CMS — کاملاً جدا از مدل User اصلی پروژه."""
    __tablename__ = "cms_admin_users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    full_name = Column(String(150), nullable=True)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login_at = Column(DateTime, nullable=True)

    articles = relationship("Article", back_populates="author")


class Category(CmsBase):
    __tablename__ = "cms_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    slug = Column(String(180), unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)
    parent_id = Column(Integer, ForeignKey("cms_categories.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    children = relationship("Category", backref="parent", remote_side=[id])
    articles = relationship("Article", back_populates="category")


class Tag(CmsBase):
    __tablename__ = "cms_tags"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(120), unique=True, index=True, nullable=False)

    articles = relationship("Article", secondary=article_tags, back_populates="tags")


class MediaAsset(CmsBase):
    """آیتم کتابخانه‌ی رسانه (Media Library)."""
    __tablename__ = "cms_media_assets"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    url = Column(String(500), nullable=False)
    mime_type = Column(String(100), nullable=True)
    size_bytes = Column(Integer, nullable=True)
    alt_text = Column(String(255), nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("cms_admin_users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Article(CmsBase):
    __tablename__ = "cms_articles"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    slug = Column(String(280), unique=True, index=True, nullable=False)
    excerpt = Column(String(500), nullable=True)
    content = Column(Text, nullable=False, default="")

    status = Column(Enum(ArticleStatus), default=ArticleStatus.DRAFT, nullable=False, index=True)

    featured_image_id = Column(Integer, ForeignKey("cms_media_assets.id"), nullable=True)
    author_id = Column(Integer, ForeignKey("cms_admin_users.id"), nullable=True)
    category_id = Column(Integer, ForeignKey("cms_categories.id"), nullable=True)

    published_at = Column(DateTime, nullable=True)
    scheduled_at = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True)  # Soft delete / Trash

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    author = relationship("AdminUser", back_populates="articles")
    category = relationship("Category", back_populates="articles")
    tags = relationship("Tag", secondary=article_tags, back_populates="articles")
    featured_image = relationship("MediaAsset")
