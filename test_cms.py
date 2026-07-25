"""
test_cms.py
===========

تست‌های اسموک/یکپارچگی ماژول CMS. اجرا:

    pip install pytest httpx
    pytest test_cms.py -v

این تست‌ها یک دیتابیس SQLite جداگانه و موقت برای CMS می‌سازند (فایل
data/test_cms.db) تا به هیچ داده‌ی واقعی دست نزنند و کاملاً از سایر
ماژول‌های پروژه مستقل بمانند.
"""

import os

os.environ["CMS_DATABASE_URL"] = "sqlite:///./data/test_cms.db"
if os.path.exists("data/test_cms.db"):
    os.remove("data/test_cms.db")

import pytest
from fastapi.testclient import TestClient

from main import app
from cms_database import CmsBase, engine, CmsSessionLocal
import cms_models
from cms_security import hash_password

CmsBase.metadata.create_all(bind=engine)

client = TestClient(app)

ADMIN_USERNAME = "test_admin"
ADMIN_PASSWORD = "a-strong-test-password"


@pytest.fixture(scope="module", autouse=True)
def seed_admin():
    db = CmsSessionLocal()
    db.add(cms_models.AdminUser(
        username=ADMIN_USERNAME,
        password_hash=hash_password(ADMIN_PASSWORD),
        full_name="Test Admin",
        is_active=True,
    ))
    db.commit()
    db.close()
    yield


def _auth_headers():
    resp = client.post("/admin/blog/auth/login", json={
        "username": ADMIN_USERNAME, "password": ADMIN_PASSWORD,
    })
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_check_still_works():
    """اطمینان از این‌که هیچ Route قبلی خراب نشده."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_login_wrong_password_rejected():
    resp = client.post("/admin/blog/auth/login", json={
        "username": ADMIN_USERNAME, "password": "wrong-password",
    })
    assert resp.status_code == 401


def test_articles_require_auth():
    resp = client.get("/admin/blog/articles")
    assert resp.status_code == 401


def test_article_full_crud_flow():
    headers = _auth_headers()

    # ایجاد دسته‌بندی
    cat_resp = client.post("/admin/blog/categories", json={"name": "آموزش کنکور"}, headers=headers)
    assert cat_resp.status_code == 201, cat_resp.text
    category_id = cat_resp.json()["id"]

    # ایجاد برچسب
    tag_resp = client.post("/admin/blog/tags", json={"name": "ریاضی"}, headers=headers)
    assert tag_resp.status_code == 201, tag_resp.text
    tag_id = tag_resp.json()["id"]

    # ایجاد مقاله (پیش‌نویس)
    create_resp = client.post("/admin/blog/articles", headers=headers, json={
        "title": "بهترین روش برنامه‌ریزی برای کنکور",
        "content": "متن کامل مقاله ...",
        "category_id": category_id,
        "tag_ids": [tag_id],
    })
    assert create_resp.status_code == 201, create_resp.text
    article = create_resp.json()
    assert article["status"] == "draft"
    assert article["slug"]  # اسلاگ خودکار ساخته شده
    assert len(article["tags"]) == 1
    article_id = article["id"]

    # دریافت مقاله
    get_resp = client.get(f"/admin/blog/articles/{article_id}", headers=headers)
    assert get_resp.status_code == 200

    # ویرایش و انتشار
    update_resp = client.put(f"/admin/blog/articles/{article_id}", headers=headers, json={
        "status": "published",
    })
    assert update_resp.status_code == 200
    assert update_resp.json()["status"] == "published"
    assert update_resp.json()["published_at"] is not None

    # لیست مقالات
    list_resp = client.get("/admin/blog/articles", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 1

    # حذف نرم (سطل زباله)
    del_resp = client.delete(f"/admin/blog/articles/{article_id}", headers=headers)
    assert del_resp.status_code == 204

    # دیگر در لیست عادی نباشد
    get_after_delete = client.get(f"/admin/blog/articles/{article_id}", headers=headers)
    assert get_after_delete.status_code == 404

    # ولی در سطل زباله باشد
    trash_resp = client.get("/admin/blog/articles/trash", headers=headers)
    assert trash_resp.status_code == 200
    assert any(a["id"] == article_id for a in trash_resp.json()["items"])

    # بازگردانی
    restore_resp = client.post(f"/admin/blog/articles/{article_id}/restore", headers=headers)
    assert restore_resp.status_code == 200
    assert restore_resp.json()["status"] == "draft"


def test_duplicate_slug_gets_suffixed():
    headers = _auth_headers()
    payload = {"title": "مقاله تکراری", "slug": "duplicate-slug", "content": "..."}
    r1 = client.post("/admin/blog/articles", headers=headers, json=payload)
    r2 = client.post("/admin/blog/articles", headers=headers, json=payload)
    assert r1.json()["slug"] == "duplicate-slug"
    assert r2.json()["slug"] == "duplicate-slug-2"


def test_category_in_use_cannot_be_deleted():
    headers = _auth_headers()
    cat_resp = client.post("/admin/blog/categories", json={"name": "دسته در حال استفاده"}, headers=headers)
    category_id = cat_resp.json()["id"]

    client.post("/admin/blog/articles", headers=headers, json={
        "title": "مقاله‌ی وابسته", "content": "...", "category_id": category_id,
    })

    del_resp = client.delete(f"/admin/blog/categories/{category_id}", headers=headers)
    assert del_resp.status_code == 400
