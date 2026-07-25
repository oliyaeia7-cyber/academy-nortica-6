"""
cms_auth_router.py
===================

ورود ادمین به پنل CMS. عمداً هیچ Endpoint ثبت‌نام عمومی وجود ندارد —
ادمین‌های CMS فقط از طریق اسکریپت seed_cms_admin.py (روی سرور/CLI) ساخته
می‌شوند تا هیچ‌کس از بیرون نتواند برای خودش حساب مدیر بسازد.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from cms_database import get_cms_db
import cms_models
import cms_schemas
from cms_security import verify_password, create_access_token, get_current_admin

router = APIRouter(prefix="/admin/blog/auth", tags=["cms-auth"])


@router.post("/login", response_model=cms_schemas.AdminLoginResponse)
def login(payload: cms_schemas.AdminLoginRequest, db: Session = Depends(get_cms_db)):
    admin = db.query(cms_models.AdminUser).filter(
        cms_models.AdminUser.username == payload.username
    ).first()

    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="نام کاربری یا رمز عبور اشتباه است.",
    )

    if not admin or not admin.is_active:
        raise invalid
    if not verify_password(payload.password, admin.password_hash):
        raise invalid

    admin.last_login_at = datetime.utcnow()
    db.commit()

    token = create_access_token(subject=admin.username)
    return cms_schemas.AdminLoginResponse(
        access_token=token,
        username=admin.username,
        full_name=admin.full_name,
    )


@router.get("/me", response_model=cms_schemas.AdminOut)
def read_me(current_admin: cms_models.AdminUser = Depends(get_current_admin)):
    return current_admin
