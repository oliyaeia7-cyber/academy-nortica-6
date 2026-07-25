"""
cms_database.py
================

اتصال دیتابیس کاملاً مستقلِ ماژول CMS (وبلاگ).

⚠️ این فایل عمداً از database.py اصلی پروژه استفاده نمی‌کند و Engine/Session
جداگانه می‌سازد؛ به این ترتیب هیچ جدول یا داده‌ای از بخش‌های دیگر پروژه
(کاربران، برنامه‌ریزی تحصیلی، آزمون و ...) لمس نمی‌شود.

نحوه‌ی کارکرد
--------------
  • اگر متغیر محیطی CMS_DATABASE_URL ست شده باشد (مثلاً یک آدرس PostgreSQL)
    از همان استفاده می‌شود.
  • اگر ست نشده باشد، به‌صورت خودکار یک فایل SQLite محلی در data/cms.db
    ساخته می‌شود تا پروژه بدون هیچ خطایی بالا بیاید و قابل تست باشد.
    (روی پلن رایگان Render این فایل بعد از هر ری‌استارت پاک می‌شود — دقیقاً
    به همین دلیل توصیه می‌شود در Production حتماً CMS_DATABASE_URL ست شود.)
  • بعداً کافیست CMS_DATABASE_URL را به آدرس PostgreSQL واقعی ست کنید؛
    هیچ خط کدی نیاز به تغییر ندارد.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

CMS_DATABASE_URL = os.getenv("CMS_DATABASE_URL", "").strip()

if CMS_DATABASE_URL:
    # PostgreSQL (یا هر دیتابیس دیگری که کاربر مشخص کند)
    engine = create_engine(CMS_DATABASE_URL, pool_pre_ping=True)
else:
    # حالت پیش‌فرض / توسعه محلی — بدون نیاز به تنظیم اولیه کار می‌کند
    os.makedirs("data", exist_ok=True)
    engine = create_engine(
        "sqlite:///./data/cms.db", connect_args={"check_same_thread": False}
    )

CmsSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
CmsBase = declarative_base()


def get_cms_db():
    db = CmsSessionLocal()
    try:
        yield db
    finally:
        db.close()


def is_using_postgres() -> bool:
    return CMS_DATABASE_URL.startswith("postgres")
