"""
test_cms_public_blog.py
==========================

تست‌های یکپارچگی اتصال عمومی وبلاگ به CMS (فاز ۵).

    pip install pytest httpx
    pytest test_cms_public_blog.py -v
"""

import os

os.environ["CMS_DATABASE_URL"] = "sqlite:///./data/test_cms_public_blog.db"
if os.path.exists("data/test_cms_public_blog.db"):
    os.remove("data/test_cms_public_blog.db")

import pytest
from fastapi.testclient import TestClient

from main import app
from cms_database import CmsBase, engine, CmsSessionLocal
import cms_models
import cms_publishing_models  # noqa: F401
import cms_seo_models  # noqa: F401
import cms_link_models  # noqa: F401
from cms_security import hash_password

CmsBase.metadata.create_all(bind=engine)

client = TestClient(app)

ADMIN_USERNAME = "test_admin_public"
ADMIN_PASSWORD = "yet-another-strong-password-3"


@pytest.fixture(scope="module", autouse=True)
def seed_admin():
    db = CmsSessionLocal()
    db.add(cms_models.AdminUser(
        username=ADMIN_USERNAME, password_hash=hash_password(ADMIN_PASSWORD), is_active=True,
    ))
    db.commit()
    db.close()


def _auth_headers():
    resp = client.post("/admin/blog/auth/login", json={
        "username": ADMIN_USERNAME, "password": ADMIN_PASSWORD,
    })
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_blog_index_falls_back_to_legacy_when_cms_empty():
    """قبل از انتشار هر مقاله‌ای در CMS، وبلاگ باید مقالات قدیمی هاردکد را نشان دهد."""
    resp = client.get("/blog")
    assert resp.status_code == 200
    assert "برنامه مطالعاتی" in resp.text or "کنکور" in resp.text  # یکی از عناوین legacy


def test_legacy_slug_still_works():
    """اسلاگ‌های قدیمی هاردکد (program-study, exam, konkur) باید همچنان کار کنند."""
    resp = client.get("/blog/program-study")
    assert resp.status_code == 200
    assert "index, follow" in resp.text


def test_published_cms_article_appears_on_public_blog():
    headers = _auth_headers()
    article = client.post("/admin/blog/articles", headers=headers, json={
        "title": "مقاله عمومی تست",
        "content": "<h2>سلام</h2><p>این محتوای تست است.</p>",
        "excerpt": "خلاصه تست",
    }).json()

    client.post(f"/admin/blog/publishing/{article['id']}/publish", headers=headers)

    index_resp = client.get("/blog")
    assert index_resp.status_code == 200
    assert "مقاله عمومی تست" in index_resp.text

    post_resp = client.get(f"/blog/{article['slug']}")
    assert post_resp.status_code == 200
    assert "مقاله عمومی تست" in post_resp.text
    assert "این محتوای تست است" in post_resp.text


def test_draft_article_not_visible_publicly():
    headers = _auth_headers()
    article = client.post("/admin/blog/articles", headers=headers, json={
        "title": "مقاله پیش‌نویس مخفی",
        "content": "<p>نباید عمومی دیده شود</p>",
    }).json()
    # عمداً منتشر نمی‌کنیم

    index_resp = client.get("/blog")
    assert "مقاله پیش‌نویس مخفی" not in index_resp.text

    post_resp = client.get(f"/blog/{article['slug']}")
    assert post_resp.status_code == 404


def test_noindex_robots_meta_applied_from_seo_assistant():
    headers = _auth_headers()
    article = client.post("/admin/blog/articles", headers=headers, json={
        "title": "مقاله نوایندکس",
        "content": "<p>این نباید ایندکس شود</p>",
    }).json()
    client.post(f"/admin/blog/publishing/{article['id']}/publish", headers=headers)
    client.put(f"/admin/blog/seo-assistant/{article['id']}", headers=headers, json={
        "robots_index": False,
    })

    resp = client.get(f"/blog/{article['slug']}")
    assert resp.status_code == 200
    assert 'content="noindex, follow"' in resp.text


def test_faq_schema_rendered_on_public_page():
    headers = _auth_headers()
    article = client.post("/admin/blog/articles", headers=headers, json={
        "title": "مقاله با FAQ",
        "content": "<p>محتوا</p>",
    }).json()
    client.post(f"/admin/blog/publishing/{article['id']}/publish", headers=headers)
    client.put(f"/admin/blog/seo-assistant/{article['id']}", headers=headers, json={
        "faq_items": [{"question": "این چیست؟", "answer": "یک تست است."}],
    })

    resp = client.get(f"/blog/{article['slug']}")
    assert "FAQPage" in resp.text


def test_sitemap_includes_published_cms_slug():
    headers = _auth_headers()
    article = client.post("/admin/blog/articles", headers=headers, json={
        "title": "مقاله سایت‌مپ",
        "content": "<p>محتوا</p>",
    }).json()
    client.post(f"/admin/blog/publishing/{article['id']}/publish", headers=headers)

    resp = client.get("/sitemap.xml")
    assert resp.status_code == 200
    assert f"/blog/{article['slug']}" in resp.text


def test_public_media_file_route_accessible_without_auth():
    """آپلود با ادمین انجام می‌شود، ولی نمایش فایل باید بدون توکن هم کار کند."""
    headers = _auth_headers()
    files = {"file": ("test.png", b"\x89PNG\r\n\x1a\n" + b"0" * 20, "image/png")}
    upload_resp = client.post("/admin/blog/media", headers=headers, files=files)
    assert upload_resp.status_code == 201, upload_resp.text
    url = upload_resp.json()["url"]

    # بدون هیچ هدر Authorization
    public_resp = client.get(url)
    assert public_resp.status_code == 200
