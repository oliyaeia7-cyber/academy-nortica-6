"""
cms_utils.py
============

توابع کمکی مشترک ماژول CMS.
"""

import re
import unicodedata

from sqlalchemy.orm import Session


def slugify(text: str) -> str:
    """
    ساخت slug از متن ورودی. از حروف فارسی و انگلیسی پشتیبانی می‌کند
    (برای سئوی فارسی، حفظ کلمات فارسی در URL معمولاً به نفع رتبه است).
    فاصله‌ها و نویم‌فاصله به خط تیره تبدیل می‌شوند و کاراکترهای غیرمجاز حذف می‌شوند.
    """
    text = unicodedata.normalize("NFKC", text).strip()
    text = text.replace("\u200c", "-")  # نیم‌فاصله
    text = re.sub(r"\s+", "-", text)
    # فقط حروف فارسی/عربی، لاتین، اعداد و خط تیره مجاز است
    text = re.sub(r"[^\w\u0600-\u06FF-]", "", text, flags=re.UNICODE)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text.lower() or "item"


def unique_slug(db: Session, model, base_slug: str, exclude_id: int = None) -> str:
    """
    تضمین یکتا بودن slug در جدول مشخص‌شده؛ در صورت تکراری بودن، عدد افزایشی
    اضافه می‌کند (مثلاً my-article -> my-article-2).
    """
    slug = base_slug
    counter = 2
    while True:
        query = db.query(model).filter(model.slug == slug)
        if exclude_id is not None:
            query = query.filter(model.id != exclude_id)
        if not query.first():
            return slug
        slug = f"{base_slug}-{counter}"
        counter += 1
