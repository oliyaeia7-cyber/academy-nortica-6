"""
cms_taxonomy_router.py
=======================

مدیریت دسته‌بندی‌ها و برچسب‌های وبلاگ.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from cms_database import get_cms_db
import cms_models
import cms_schemas
from cms_security import get_current_admin
from cms_utils import slugify, unique_slug

router = APIRouter(
    prefix="/admin/blog/categories",
    tags=["cms-categories"],
    dependencies=[Depends(get_current_admin)],
)

tags_router = APIRouter(
    prefix="/admin/blog/tags",
    tags=["cms-tags"],
    dependencies=[Depends(get_current_admin)],
)


# ------------------------------------------------------------- Categories --

@router.get("", response_model=list[cms_schemas.CategoryOut])
def list_categories(db: Session = Depends(get_cms_db)):
    return db.query(cms_models.Category).order_by(cms_models.Category.name).all()


@router.post("", response_model=cms_schemas.CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(payload: cms_schemas.CategoryCreate, db: Session = Depends(get_cms_db)):
    base_slug = slugify(payload.slug or payload.name)
    slug = unique_slug(db, cms_models.Category, base_slug)
    category = cms_models.Category(
        name=payload.name, slug=slug, description=payload.description,
        parent_id=payload.parent_id,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.put("/{category_id}", response_model=cms_schemas.CategoryOut)
def update_category(category_id: int, payload: cms_schemas.CategoryUpdate, db: Session = Depends(get_cms_db)):
    category = db.query(cms_models.Category).filter(cms_models.Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="دسته‌بندی یافت نشد.")

    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"]:
        data["slug"] = unique_slug(db, cms_models.Category, slugify(data["slug"]), exclude_id=category.id)
    for field, value in data.items():
        setattr(category, field, value)

    db.commit()
    db.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, db: Session = Depends(get_cms_db)):
    category = db.query(cms_models.Category).filter(cms_models.Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="دسته‌بندی یافت نشد.")
    in_use = db.query(cms_models.Article).filter(
        cms_models.Article.category_id == category_id,
        cms_models.Article.deleted_at.is_(None),
    ).count()
    if in_use:
        raise HTTPException(
            status_code=400,
            detail=f"این دسته‌بندی برای {in_use} مقاله استفاده شده و قابل حذف نیست.",
        )
    db.delete(category)
    db.commit()


# ------------------------------------------------------------------- Tags --

@tags_router.get("", response_model=list[cms_schemas.TagOut])
def list_tags(db: Session = Depends(get_cms_db)):
    return db.query(cms_models.Tag).order_by(cms_models.Tag.name).all()


@tags_router.post("", response_model=cms_schemas.TagOut, status_code=status.HTTP_201_CREATED)
def create_tag(payload: cms_schemas.TagCreate, db: Session = Depends(get_cms_db)):
    base_slug = slugify(payload.slug or payload.name)
    slug = unique_slug(db, cms_models.Tag, base_slug)
    tag = cms_models.Tag(name=payload.name, slug=slug)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


@tags_router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(tag_id: int, db: Session = Depends(get_cms_db)):
    tag = db.query(cms_models.Tag).filter(cms_models.Tag.id == tag_id).first()
    if not tag:
        raise HTTPException(status_code=404, detail="برچسب یافت نشد.")
    db.delete(tag)
    db.commit()
