"""
cms_media_router.py
====================

کتابخانه‌ی رسانه (Media Library) برای تصویر شاخص و تصاویر داخل مقالات.

⚠️ نکته‌ی مهم Production: فایل‌ها روی دیسک محلی سرور ذخیره می‌شوند. روی
پلن رایگان Render دیسک پایدار نیست، پس فایل‌های آپلودشده بعد از هر
دیپلوی/ری‌استارت از بین می‌روند. برای Production واقعی توصیه می‌شود بعداً
این ماژول را به یک Object Storage (مثل S3 / Cloudflare R2 / Render Disk
پولی) وصل کنید — چون فقط از یک تابع save_file استفاده می‌کند، تغییر محل
ذخیره‌سازی به مابقی کد آسیبی نمی‌زند.
"""

import os
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from cms_database import get_cms_db
import cms_models
import cms_schemas
from cms_security import get_current_admin

router = APIRouter(
    prefix="/admin/blog/media",
    tags=["cms-media"],
    dependencies=[Depends(get_current_admin)],
)

# مسیر نمایش فایل عمداً در یک روتر جدا و بدون نیاز به احراز هویت است — چون
# این تصاویر باید در صفحات عمومی وبلاگ (/blog) هم قابل نمایش باشند. آپلود،
# لیست‌کردن و حذف مدیا همچنان فقط برای ادمین است.
public_router = APIRouter(prefix="/admin/blog/media", tags=["cms-media-public"])

MEDIA_DIR = os.path.join("data", "cms_media")
os.makedirs(MEDIA_DIR, exist_ok=True)

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif", "image/svg+xml"}
MAX_FILE_SIZE_BYTES = 8 * 1024 * 1024  # 8MB


@router.get("", response_model=list[cms_schemas.MediaOut])
def list_media(db: Session = Depends(get_cms_db)):
    return db.query(cms_models.MediaAsset).order_by(cms_models.MediaAsset.created_at.desc()).all()


@router.post("", response_model=cms_schemas.MediaOut, status_code=status.HTTP_201_CREATED)
async def upload_media(
    file: UploadFile = File(...),
    alt_text: str = "",
    db: Session = Depends(get_cms_db),
    current_admin: cms_models.AdminUser = Depends(get_current_admin),
):
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail="فرمت فایل مجاز نیست. فقط JPEG, PNG, WEBP, GIF, SVG پذیرفته می‌شود.",
        )

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="حجم فایل بیشتر از حد مجاز (۸ مگابایت) است.")

    ext = os.path.splitext(file.filename or "")[1][:10]
    safe_name = f"{uuid.uuid4().hex}{ext}"
    disk_path = os.path.join(MEDIA_DIR, safe_name)

    with open(disk_path, "wb") as f:
        f.write(contents)

    asset = cms_models.MediaAsset(
        filename=file.filename or safe_name,
        url=f"/admin/blog/media/file/{safe_name}",
        mime_type=file.content_type,
        size_bytes=len(contents),
        alt_text=alt_text,
        uploaded_by_id=current_admin.id,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@public_router.get("/file/{filename}")
def serve_media_file(filename: str):
    # جلوگیری از Path Traversal
    safe_name = os.path.basename(filename)
    disk_path = os.path.join(MEDIA_DIR, safe_name)
    if not os.path.isfile(disk_path):
        raise HTTPException(status_code=404, detail="فایل یافت نشد.")
    from fastapi.responses import FileResponse
    return FileResponse(disk_path)


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_media(media_id: int, db: Session = Depends(get_cms_db)):
    asset = db.query(cms_models.MediaAsset).filter(cms_models.MediaAsset.id == media_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="فایل یافت نشد.")

    in_use = db.query(cms_models.Article).filter(
        cms_models.Article.featured_image_id == media_id
    ).count()
    if in_use:
        raise HTTPException(
            status_code=400,
            detail=f"این تصویر به‌عنوان تصویر شاخص {in_use} مقاله استفاده شده و قابل حذف نیست.",
        )

    disk_path = os.path.join(MEDIA_DIR, os.path.basename(asset.url))
    if os.path.isfile(disk_path):
        os.remove(disk_path)

    db.delete(asset)
    db.commit()
