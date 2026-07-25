"""
cms_publishing_models.py
==========================

مدل‌های مخصوص ماژول Publishing System (فاز ۲). عمداً در فایل جدا از
cms_models.py (فاز ۱) نگه داشته شده تا هیچ‌کدام از ماژول‌ها به فایل ماژول
دیگر دست نزنند. هر دو روی همان CmsBase تعریف می‌شوند و در همان دیتابیس
مستقل CMS ذخیره می‌گردند (نه دیتابیس اصلی پروژه).
"""

import enum
from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum

from cms_database import CmsBase


class VersionSnapshotType(str, enum.Enum):
    MANUAL = "manual"          # ذخیره‌ی دستی توسط ادمین
    AUTOSAVE = "autosave"      # ذخیره‌ی خودکار (فقط آخرین نسخه نگه داشته می‌شود)
    PRE_PUBLISH = "pre_publish"  # اسنپ‌شات خودکار درست قبل از هر انتشار


class ArticleVersion(CmsBase):
    """
    اسنپ‌شات محتوای یک مقاله در یک لحظه‌ی مشخص.
    عمداً هیچ Foreign Key معکوسی (relationship) روی مدل Article (فاز ۱)
    اضافه نشده تا فایل cms_models.py دست‌نخورده بماند؛ ارتباط فقط از طریق
    article_id و کوئری مستقیم برقرار می‌شود.
    """
    __tablename__ = "cms_article_versions"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("cms_articles.id", ondelete="CASCADE"), nullable=False, index=True)

    title = Column(String(255), nullable=False)
    excerpt = Column(String(500), nullable=True)
    content = Column(Text, nullable=False, default="")

    snapshot_type = Column(Enum(VersionSnapshotType), default=VersionSnapshotType.MANUAL, nullable=False)
    created_by_id = Column(Integer, ForeignKey("cms_admin_users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
