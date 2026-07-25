"""
seed_cms_admin.py
==================

اسکریپت خط‌فرمان برای ساخت اولین (یا هر) ادمین پنل CMS.

⚠️ عمداً هیچ Endpoint API برای ثبت‌نام ادمین وجود ندارد — تنها راه ساخت
ادمین همین اسکریپت است که باید مستقیم روی سرور (یا محیط محلی) اجرا شود.

نحوه‌ی اجرا
------------
    python seed_cms_admin.py

سپس نام کاربری، رمز عبور و نام کامل را وارد می‌کنید.
"""

import getpass
import sys

from cms_database import CmsBase, engine, CmsSessionLocal
import cms_models  # noqa: F401  -> ثبت مدل‌ها روی CmsBase
from cms_security import hash_password


def main():
    CmsBase.metadata.create_all(bind=engine)
    db = CmsSessionLocal()
    try:
        username = input("نام کاربری ادمین: ").strip()
        if not username:
            print("نام کاربری نمی‌تواند خالی باشد.")
            sys.exit(1)

        existing = db.query(cms_models.AdminUser).filter(
            cms_models.AdminUser.username == username
        ).first()
        if existing:
            print(f"کاربری با نام '{username}' از قبل وجود دارد.")
            sys.exit(1)

        password = getpass.getpass("رمز عبور: ").strip()
        password_confirm = getpass.getpass("تکرار رمز عبور: ").strip()
        if len(password) < 8:
            print("رمز عبور باید حداقل ۸ کاراکتر باشد.")
            sys.exit(1)
        if password != password_confirm:
            print("رمز عبور و تکرار آن یکسان نیستند.")
            sys.exit(1)

        full_name = input("نام کامل (اختیاری): ").strip() or None

        admin = cms_models.AdminUser(
            username=username,
            password_hash=hash_password(password),
            full_name=full_name,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"✅ ادمین '{username}' با موفقیت ساخته شد.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
