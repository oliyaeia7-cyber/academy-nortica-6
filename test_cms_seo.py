"""
test_cms_seo.py
=================

تست‌های یکپارچگی ماژول SEO Assistant (فاز ۳).

    pip install pytest httpx
    pytest test_cms_seo.py -v
"""

import os

os.environ["CMS_DATABASE_URL"] = "sqlite:///./data/test_cms_seo.db"
if os.path.exists("data/test_cms_seo.db"):
    os.remove("data/test_cms_seo.db")

import pytest
from fastapi.testclient import TestClient

from main import app
from cms_database import CmsBase, engine, CmsSessionLocal
import cms_models
import cms_publishing_models  # noqa: F401
import cms_seo_models  # noqa: F401
from cms_security import hash_password

CmsBase.metadata.create_all(bind=engine)

client = TestClient(app)

ADMIN_USERNAME = "test_admin_seo"
ADMIN_PASSWORD = "yet-another-strong-password"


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


def _create_article(headers, title="راهنمای برنامه‌ریزی کنکور", content=None):
    if content is None:
        content = (
            "<h2>مقدمه</h2><p>" + ("برنامه‌ریزی کنکور نیازمند نظم و پشتکار است. " * 40) + "</p>"
            '<img src="a.jpg" alt="برنامه ریزی">'
            '<a href="/blog/other">مقاله مرتبط</a>'
            '<a href="https://example.com">منبع</a>'
        )
    resp = client.post("/admin/blog/articles", headers=headers, json={"title": title, "content": content})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_seo_meta_auto_created_and_updatable():
    headers = _auth_headers()
    article_id = _create_article(headers)

    get_resp = client.get(f"/admin/blog/seo-assistant/{article_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["meta_title"] is None

    update_resp = client.put(f"/admin/blog/seo-assistant/{article_id}", headers=headers, json={
        "meta_title": "راهنمای کامل برنامه‌ریزی کنکور ۱۴۰۴",
        "meta_description": "در این مقاله روش‌های اصولی برنامه‌ریزی برای کنکور را با جزئیات کامل و قابل اجرا بررسی می‌کنیم.",
        "focus_keyword": "برنامه‌ریزی کنکور",
        "canonical_url": "https://noortika.onrender.com/blog/test",
    })
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["focus_keyword"] == "برنامه‌ریزی کنکور"


def test_analyze_returns_seo_score_and_checks():
    headers = _auth_headers()
    article_id = _create_article(headers)
    client.put(f"/admin/blog/seo-assistant/{article_id}", headers=headers, json={
        "meta_title": "راهنمای کامل برنامه‌ریزی کنکور ۱۴۰۴ برای داوطلبان",
        "meta_description": "در این مقاله روش‌های اصولی برنامه‌ریزی کنکور را با جزئیات کامل و قابل اجرا بررسی می‌کنیم و نکات عملی ارائه می‌دهیم.",
        "focus_keyword": "برنامه‌ریزی کنکور",
    })

    resp = client.get(f"/admin/blog/seo-assistant/{article_id}/analyze", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert 0 <= data["seo_score"] <= 100
    assert data["word_count"] > 0
    assert "برنامه‌ریزی کنکور" in data["keyword_density"]
    assert isinstance(data["issues"], list)


def test_missing_alt_and_missing_h2_detected():
    headers = _auth_headers()
    article_id = _create_article(headers, content='<p>بدون تیتر و بدون آلت</p><img src="x.jpg">')
    resp = client.get(f"/admin/blog/seo-assistant/{article_id}/analyze", headers=headers)
    data = resp.json()
    assert data["missing_h2"] is True
    assert len(data["missing_alt_images"]) == 1


def test_duplicate_title_detected():
    headers = _auth_headers()
    title = "عنوان تکراری برای تست"
    _create_article(headers, title=title)
    article_id_2 = _create_article(headers, title=title)

    resp = client.get(f"/admin/blog/seo-assistant/{article_id_2}/analyze", headers=headers)
    data = resp.json()
    assert len(data["duplicate_title"]) >= 1


def test_article_schema_generation():
    headers = _auth_headers()
    article_id = _create_article(headers)
    client.put(f"/admin/blog/seo-assistant/{article_id}", headers=headers, json={
        "meta_title": "عنوان سئو",
    })
    resp = client.get(f"/admin/blog/seo-assistant/{article_id}/schema/article", headers=headers)
    assert resp.status_code == 200
    schema = resp.json()
    assert schema["@type"] in ("Article", "BlogPosting", "NewsArticle")
    assert schema["headline"] == "عنوان سئو"


def test_faq_schema_requires_faq_items():
    headers = _auth_headers()
    article_id = _create_article(headers)

    empty_resp = client.get(f"/admin/blog/seo-assistant/{article_id}/schema/faq", headers=headers)
    assert empty_resp.status_code == 404

    client.put(f"/admin/blog/seo-assistant/{article_id}", headers=headers, json={
        "faq_items": [{"question": "کنکور چیست؟", "answer": "یک آزمون سراسری است."}],
    })
    resp = client.get(f"/admin/blog/seo-assistant/{article_id}/schema/faq", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["mainEntity"][0]["name"] == "کنکور چیست؟"


def test_breadcrumb_schema_default():
    headers = _auth_headers()
    article_id = _create_article(headers)
    resp = client.get(f"/admin/blog/seo-assistant/{article_id}/schema/breadcrumb", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["@type"] == "BreadcrumbList"


def test_full_seo_report():
    headers = _auth_headers()
    article_id = _create_article(headers)
    resp = client.get(f"/admin/blog/seo-assistant/{article_id}/report", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "meta" in data and "analysis" in data and "article_schema" in data
