"""
cms_link_models.py
====================

مدل‌های ماژول Link Assistant (فاز ۴). خودِ لینک‌های داخلی هیچ جدول جداگانه‌ای
ندارند — چون منبع حقیقتِ لینک‌ها همان محتوای HTML مقاله است (مسئولیت ماژول
۱)؛ این ماژول فقط آن محتوا را برای تحلیل می‌خواند. تنها داده‌ای که واقعاً
نیاز به ذخیره‌سازی دارد، ساختار Topic Cluster (Pillar/Cluster Page) است.
"""

from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint

from cms_database import CmsBase


class LinkCluster(CmsBase):
    """یک Topic Cluster: یک مقاله‌ی Pillar (جامع) + چند مقاله‌ی Cluster (زیرموضوع)."""
    __tablename__ = "cms_link_clusters"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    pillar_article_id = Column(Integer, ForeignKey("cms_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class LinkClusterMember(CmsBase):
    """مقالات Cluster (زیرموضوع) عضو یک Topic Cluster."""
    __tablename__ = "cms_link_cluster_members"
    __table_args__ = (UniqueConstraint("cluster_id", "article_id", name="uq_cluster_article"),)

    id = Column(Integer, primary_key=True, index=True)
    cluster_id = Column(Integer, ForeignKey("cms_link_clusters.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id = Column(Integer, ForeignKey("cms_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
