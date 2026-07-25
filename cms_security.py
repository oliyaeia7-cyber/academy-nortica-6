"""
cms_security.py
================

لایه‌ی امنیتی مستقل ماژول CMS: هش رمز عبور + صدور/اعتبارسنجی JWT.

نکته‌ی مهم درباره‌ی SECRET_KEY
--------------------------------
مقدار پیش‌فرض فقط برای این‌که پروژه بدون تنظیم اولیه از کار نیفتد وجود دارد.
پیش از هر دیپلوی واقعی روی Production، حتماً متغیر محیطی CMS_JWT_SECRET را
با یک مقدار تصادفی و طولانی (مثلاً خروجی `openssl rand -hex 32`) ست کنید،
وگرنه توکن‌های صادرشده امن نخواهند بود.
"""

import os
import warnings
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from cms_database import get_cms_db
import cms_models

_DEFAULT_DEV_SECRET = "noortika-cms-dev-secret-DO-NOT-USE-IN-PRODUCTION"
SECRET_KEY = os.getenv("CMS_JWT_SECRET", "").strip() or _DEFAULT_DEV_SECRET
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("CMS_JWT_EXPIRE_MINUTES", "480"))  # ۸ ساعت

if SECRET_KEY == _DEFAULT_DEV_SECRET:
    warnings.warn(
        "CMS_JWT_SECRET تنظیم نشده — از یک کلید پیش‌فرض توسعه استفاده می‌شود. "
        "پیش از دیپلوی روی Production حتماً این متغیر محیطی را ست کنید.",
        stacklevel=2,
    )

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/admin/blog/auth/login", auto_error=False)


# --------------------------------------------------------------- Hashing ---

def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ------------------------------------------------------------------- JWT ---

def create_access_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": subject, "exp": expire, "iat": datetime.now(timezone.utc)}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except jwt.PyJWTError:
        return None


# ------------------------------------------------------------ Dependency ---

def get_current_admin(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_cms_db),
) -> cms_models.AdminUser:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="احراز هویت نامعتبر است. لطفاً دوباره وارد شوید.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise unauthorized

    username = decode_access_token(token)
    if not username:
        raise unauthorized

    admin = db.query(cms_models.AdminUser).filter(
        cms_models.AdminUser.username == username
    ).first()
    if not admin or not admin.is_active:
        raise unauthorized

    return admin
