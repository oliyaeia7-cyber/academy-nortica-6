"""
test_cms_publishing.py
========================

تست‌های ماژول Publishing System (فاز ۲).

    pip install pytest httpx
    pytest test_cms_publishing.py -v
"""

import os
from datetime import datetime, timedelta

os.environ["CMS_DATABASE_URL"] = "sqlite:///./data/test_cms_publishing.db"
if os.path.exists("data/test_cms_publishing.db"):
    os.remove("data/test_cms_publishing.db")

import pytest
from fastapi.testclient import TestClient

from main import app
from cms_database import CmsBase, engine, CmsSessionLocal
import cms_models
import cms_publishing_models  # noqa: F401
from cms_security import hash_password
from cms_scheduler import publish_due_scheduled_articles

CmsBase.metadata.create_all(bind=engine)

client = TestClient(app)

ADMIN_USERNAME = "test_admin_pub"
ADMIN_PASSWORD = "another-strong-password"


@pytest.fixture(scope="module", autouse=True)
def seed_admin():
    db = CmsSessionLocal()
    db.add(cms_models.AdminUser(
        username=ADMIN_USERNAME,
        password_hash=hash_password(ADMIN_PASSWORD),
        is_active=True,
    ))
    db.commit()
    db.close()


def _auth_headers():
    resp = client.post("/admin/blog/auth/login", json={
        "username": ADMIN_USERNAME, "password": ADMIN_PASSWORD,
    })
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _create_article(headers, content="محتوای اولیه‌ی مقاله"):
    resp = client.post("/admin/blog/articles", headers=headers, json={
        "title": "مقاله تست انتشار", "content": content,
    })
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_cannot_publish_empty_article():
    headers = _auth_headers()
    article_id = _create_article(headers, content="")
    resp = client.post(f"/admin/blog/publishing/{article_id}/publish", headers=headers)
    assert resp.status_code == 400


def test_publish_now_flow():
    headers = _auth_headers()
    article_id = _create_article(headers)

    resp = client.post(f"/admin/blog/publishing/{article_id}/publish", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "published"
    assert body["published_at"] is not None

    # یک اسنپ‌شات pre_publish باید ساخته شده باشد
    versions = client.get(f"/admin/blog/publishing/{article_id}/versions", headers=headers).json()
    assert any(v["snapshot_type"] == "pre_publish" for v in versions)


def test_unpublish_then_archive_then_restore():
    headers = _auth_headers()
    article_id = _create_article(headers)
    client.post(f"/admin/blog/publishing/{article_id}/publish", headers=headers)

    unpub = client.post(f"/admin/blog/publishing/{article_id}/unpublish", headers=headers)
    assert unpub.status_code == 200
    assert unpub.json()["status"] == "draft"

    arch = client.post(f"/admin/blog/publishing/{article_id}/archive", headers=headers)
    assert arch.status_code == 200
    assert arch.json()["status"] == "archived"

    restore = client.post(f"/admin/blog/publishing/{article_id}/restore", headers=headers)
    assert restore.status_code == 200
    assert restore.json()["status"] == "draft"


def test_schedule_requires_future_time():
    headers = _auth_headers()
    article_id = _create_article(headers)
    past_time = (datetime.utcnow() - timedelta(hours=1)).isoformat()
    resp = client.post(f"/admin/blog/publishing/{article_id}/schedule", headers=headers,
                        json={"scheduled_at": past_time})
    assert resp.status_code == 400


def test_scheduled_article_auto_publishes_when_due():
    headers = _auth_headers()
    article_id = _create_article(headers)
    near_future = (datetime.utcnow() + timedelta(seconds=1)).isoformat()
    sched = client.post(f"/admin/blog/publishing/{article_id}/schedule", headers=headers,
                         json={"scheduled_at": near_future})
    assert sched.status_code == 200
    assert sched.json()["status"] == "scheduled"

    import time
    time.sleep(2)
    published_count = publish_due_scheduled_articles()
    assert published_count >= 1

    check = client.get(f"/admin/blog/articles/{article_id}", headers=headers)
    assert check.json()["status"] == "published"


def test_autosave_then_version_restore():
    headers = _auth_headers()
    article_id = _create_article(headers, content="نسخه‌ی اول")

    auto = client.post(f"/admin/blog/publishing/{article_id}/autosave", headers=headers, json={
        "content": "نسخه‌ی دوم (ذخیره خودکار)",
    })
    assert auto.status_code == 200

    versions = client.get(f"/admin/blog/publishing/{article_id}/versions", headers=headers).json()
    autosave_versions = [v for v in versions if v["snapshot_type"] == "autosave"]
    assert len(autosave_versions) == 1  # فقط یک autosave نگه داشته می‌شود
    version_id = autosave_versions[0]["id"]

    detail = client.get(f"/admin/blog/publishing/{article_id}/versions/{version_id}", headers=headers)
    assert detail.json()["content"] == "نسخه‌ی دوم (ذخیره خودکار)"

    restore = client.post(
        f"/admin/blog/publishing/{article_id}/versions/{version_id}/restore", headers=headers
    )
    assert restore.status_code == 200

    article = client.get(f"/admin/blog/articles/{article_id}", headers=headers).json()
    assert article["content"] == "نسخه‌ی دوم (ذخیره خودکار)"


def test_preview_does_not_change_status():
    headers = _auth_headers()
    article_id = _create_article(headers)
    resp = client.get(f"/admin/blog/publishing/{article_id}/preview", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "draft"

    article = client.get(f"/admin/blog/articles/{article_id}", headers=headers).json()
    assert article["status"] == "draft"  # پیش‌نمایش نباید وضعیت را تغییر دهد
