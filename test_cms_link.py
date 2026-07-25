"""
test_cms_link.py
==================

تست‌های یکپارچگی ماژول Link Assistant (فاز ۴).

    pip install pytest httpx
    pytest test_cms_link.py -v
"""

import os

os.environ["CMS_DATABASE_URL"] = "sqlite:///./data/test_cms_link.db"
if os.path.exists("data/test_cms_link.db"):
    os.remove("data/test_cms_link.db")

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

ADMIN_USERNAME = "test_admin_link"
ADMIN_PASSWORD = "yet-another-strong-password-2"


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


def _create_article(headers, title, content=""):
    resp = client.post("/admin/blog/articles", headers=headers, json={"title": title, "content": content})
    assert resp.status_code == 201, resp.text
    return resp.json()


def _publish(headers, article_id):
    resp = client.post(f"/admin/blog/publishing/{article_id}/publish", headers=headers)
    assert resp.status_code == 200, resp.text


def test_related_articles_by_shared_category():
    headers = _auth_headers()
    cat = client.post("/admin/blog/categories", json={"name": "دسته لینک تست"}, headers=headers).json()

    a1 = _create_article(headers, "مقاله یک درباره کنکور ریاضی", "کنکور ریاضی و برنامه‌ریزی اصولی " * 20)
    client.put(f"/admin/blog/articles/{a1['id']}", headers=headers, json={"category_id": cat["id"]})

    a2 = _create_article(headers, "مقاله دو درباره کنکور ریاضی", "کنکور ریاضی و برنامه‌ریزی اصولی " * 20)
    client.put(f"/admin/blog/articles/{a2['id']}", headers=headers, json={"category_id": cat["id"]})

    resp = client.get(f"/admin/blog/link-assistant/articles/{a1['id']}/related", headers=headers)
    assert resp.status_code == 200, resp.text
    related = resp.json()
    assert any(r["article_id"] == a2["id"] for r in related)


def test_link_audit_detects_broken_link():
    headers = _auth_headers()
    article = _create_article(headers, "مقاله با لینک شکسته",
                               '<p>متن</p><a href="/blog/does-not-exist">لینک شکسته</a>')
    resp = client.get(f"/admin/blog/link-assistant/articles/{article['id']}/link-audit", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["broken_links_count"] == 1


def test_link_audit_detects_ok_link():
    headers = _auth_headers()
    target = _create_article(headers, "مقاله مقصد", "محتوای مقاله مقصد")
    source = _create_article(headers, "مقاله مبدا", f'<a href="/blog/{target["slug"]}">لینک به مقصد</a>')

    resp = client.get(f"/admin/blog/link-assistant/articles/{source['id']}/link-audit", headers=headers)
    data = resp.json()
    assert data["ok_links_count"] == 1
    assert data["broken_links_count"] == 0


def test_orphan_page_detection():
    headers = _auth_headers()
    orphan = _create_article(headers, "مقاله بدون لینک ورودی یتیم", "محتوای مستقل بدون هیچ اشاره‌ای")
    _publish(headers, orphan["id"])

    resp = client.get("/admin/blog/link-assistant/link-opportunities", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert any(o["article_id"] == orphan["id"] for o in data["orphan_pages"])


def test_link_score_penalizes_broken_links():
    headers = _auth_headers()
    article = _create_article(headers, "مقاله امتیاز لینک",
                               '<a href="/blog/broken-one">۱</a><a href="/blog/broken-two">۲</a>')
    resp = client.get(f"/admin/blog/link-assistant/articles/{article['id']}/link-score", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["broken_links"] == 2
    assert any("شکسته" in note for note in data["notes"])


def test_topic_cluster_crud():
    headers = _auth_headers()
    pillar = _create_article(headers, "مقاله جامع Pillar", "محتوای جامع درباره کنکور")
    cluster_page = _create_article(headers, "مقاله زیرموضوع Cluster", "محتوای تخصصی‌تر")

    create_resp = client.post("/admin/blog/link-assistant/clusters", headers=headers, json={
        "name": "خوشه کنکور", "pillar_article_id": pillar["id"],
    })
    assert create_resp.status_code == 201, create_resp.text
    cluster_id = create_resp.json()["id"]

    add_resp = client.post(f"/admin/blog/link-assistant/clusters/{cluster_id}/members", headers=headers, json={
        "article_id": cluster_page["id"],
    })
    assert add_resp.status_code == 201
    assert len(add_resp.json()["members"]) == 1

    # pillar نمی‌تواند عضو Cluster خودش باشد
    invalid = client.post(f"/admin/blog/link-assistant/clusters/{cluster_id}/members", headers=headers, json={
        "article_id": pillar["id"],
    })
    assert invalid.status_code == 400

    remove_resp = client.delete(
        f"/admin/blog/link-assistant/clusters/{cluster_id}/members/{cluster_page['id']}", headers=headers
    )
    assert remove_resp.status_code == 204

    delete_resp = client.delete(f"/admin/blog/link-assistant/clusters/{cluster_id}", headers=headers)
    assert delete_resp.status_code == 204


def test_link_suggestions_excludes_already_linked():
    headers = _auth_headers()
    target = _create_article(headers, "مقاله هدف پیشنهاد", "متن مشترک درباره کنکور و برنامه ریزی " * 15)
    source = _create_article(headers, "مقاله منبع پیشنهاد", "متن مشترک درباره کنکور و برنامه ریزی " * 15)

    resp_before = client.get(f"/admin/blog/link-assistant/articles/{source['id']}/suggestions", headers=headers)
    suggestions_before = resp_before.json()["suggestions"]

    # اگر پیشنهاد شد، حالا لینکش می‌کنیم و باید از پیشنهادهای بعدی حذف شود
    if any(s["article_id"] == target["id"] for s in suggestions_before):
        client.put(f"/admin/blog/articles/{source['id']}", headers=headers, json={
            "content": source["content"] + f'<a href="/blog/{target["slug"]}">لینک</a>',
        })
        resp_after = client.get(f"/admin/blog/link-assistant/articles/{source['id']}/suggestions", headers=headers)
        suggestions_after = resp_after.json()["suggestions"]
        assert not any(s["article_id"] == target["id"] for s in suggestions_after)
