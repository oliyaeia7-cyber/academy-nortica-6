"""
cms_link_router.py
====================

ماژول ۴ - Link Assistant.

وظیفه‌ی این ماژول *فقط* مدیریت/تحلیل لینک داخلی است. هیچ Endpoint ای در
این فایل به وضعیت انتشار مقاله (status/scheduled_at/...) دست نمی‌زند —
آن مسئولیت ماژول ۲ (Publishing System) است. این ماژول فقط محتوای مقالات
را برای استخراج لینک می‌خواند و جدول‌های مستقل خودش (Topic Cluster) را
می‌نویسد.
"""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from cms_database import get_cms_db
import cms_models
from cms_security import get_current_admin
from pages import SITE_URL
from redirect_manager import redirect_manager

import cms_link_schemas as schemas
from cms_link_models import LinkCluster, LinkClusterMember
from cms_link_utils import extract_keywords_set, jaccard_similarity, extract_internal_hrefs, slug_from_blog_path

router = APIRouter(
    prefix="/admin/blog/link-assistant",
    tags=["cms-link-assistant"],
    dependencies=[Depends(get_current_admin)],
)


def _live_articles(db: Session) -> List[cms_models.Article]:
    return db.query(cms_models.Article).filter(cms_models.Article.deleted_at.is_(None)).all()


def _get_live_article(db: Session, article_id: int) -> cms_models.Article:
    article = (
        db.query(cms_models.Article)
        .filter(cms_models.Article.id == article_id, cms_models.Article.deleted_at.is_(None))
        .first()
    )
    if not article:
        raise HTTPException(status_code=404, detail="مقاله یافت نشد.")
    return article


def _build_link_graph(db: Session):
    """
    برای همه‌ی مقالات زنده، لینک‌های داخلی خروجی را استخراج و به مقاله‌ی
    مقصد Resolve می‌کند (با احتساب Redirect ها). خروجی:
      outgoing[article_id] -> List[InternalLinkStatus]
      incoming_count[article_id] -> تعداد مقالات دیگری که به آن لینک داده‌اند
    """
    articles = _live_articles(db)
    slug_map: Dict[str, cms_models.Article] = {a.slug: a for a in articles}

    outgoing: Dict[int, List[schemas.InternalLinkStatus]] = {a.id: [] for a in articles}
    incoming_sources: Dict[int, set] = {a.id: set() for a in articles}

    for article in articles:
        hrefs = extract_internal_hrefs(article.content or "", SITE_URL)
        for href in hrefs:
            target_slug = slug_from_blog_path(href)
            target_article = slug_map.get(target_slug) if target_slug else None

            if target_article:
                link_status = schemas.InternalLinkStatus(
                    href=href, target_article_id=target_article.id, target_slug=target_slug, status="ok",
                )
                incoming_sources[target_article.id].add(article.id)
            else:
                rule = redirect_manager.resolve(href)
                if rule:
                    redirected_slug = slug_from_blog_path(rule.target)
                    redirected_article = slug_map.get(redirected_slug) if redirected_slug else None
                    link_status = schemas.InternalLinkStatus(
                        href=href, status="redirected",
                        redirect_target=rule.target, redirect_status_code=rule.status_code,
                        target_article_id=redirected_article.id if redirected_article else None,
                        target_slug=redirected_slug or None,
                    )
                    if redirected_article:
                        incoming_sources[redirected_article.id].add(article.id)
                else:
                    link_status = schemas.InternalLinkStatus(href=href, status="broken")

            outgoing[article.id].append(link_status)

    incoming_count = {aid: len(sources) for aid, sources in incoming_sources.items()}
    return articles, slug_map, outgoing, incoming_count


# ------------------------------------------------------------- Related ----

@router.get("/articles/{article_id}/related", response_model=List[schemas.RelatedArticleOut])
def related_articles(article_id: int, limit: int = 5, db: Session = Depends(get_cms_db)):
    """تشخیص مقالات مرتبط بر اساس دسته‌بندی/برچسب مشترک و شباهت کلمات کلیدی (heuristic آماری)."""
    article = _get_live_article(db, article_id)
    others = [a for a in _live_articles(db) if a.id != article_id]

    article_keywords = extract_keywords_set(article.content or "")
    article_tag_ids = {t.id for t in article.tags}
    existing_hrefs = extract_internal_hrefs(article.content or "", SITE_URL)
    linked_slugs = {slug_from_blog_path(h) for h in existing_hrefs}

    results = []
    for other in others:
        other_keywords = extract_keywords_set(other.content or "")
        sim = jaccard_similarity(article_keywords, other_keywords)
        shared_category = bool(article.category_id) and article.category_id == other.category_id
        shared_tags_count = len(article_tag_ids & {t.id for t in other.tags})

        score = round(0.5 * sim + (0.3 if shared_category else 0) + 0.2 * min(shared_tags_count, 3) / 3, 3)
        if score <= 0:
            continue

        results.append(schemas.RelatedArticleOut(
            article_id=other.id, title=other.title, slug=other.slug, similarity=score,
            shared_category=shared_category, shared_tags_count=shared_tags_count,
            already_linked=other.slug in linked_slugs,
        ))

    results.sort(key=lambda r: r.similarity, reverse=True)
    return results[:limit]


@router.get("/articles/{article_id}/suggestions", response_model=schemas.LinkSuggestionOut)
def link_suggestions(article_id: int, limit: int = 5, db: Session = Depends(get_cms_db)):
    """پیشنهاد خودکار لینک داخلی — همان related_articles ولی فقط مواردی که هنوز لینک داده نشده‌اند."""
    all_related = related_articles(article_id, limit=limit * 3, db=db)
    not_linked = [r for r in all_related if not r.already_linked][:limit]
    return schemas.LinkSuggestionOut(article_id=article_id, suggestions=not_linked)


# --------------------------------------------------------------- Audit ----

@router.get("/articles/{article_id}/link-audit", response_model=schemas.LinkAuditOut)
def link_audit(article_id: int, db: Session = Depends(get_cms_db)):
    """بررسی سلامت لینک‌های داخلی خروجیِ یک مقاله: سالم / شکسته / ریدایرکت‌شده."""
    _get_live_article(db, article_id)
    _, _, outgoing, _ = _build_link_graph(db)
    links = outgoing.get(article_id, [])

    broken = sum(1 for l in links if l.status == "broken")
    redirected = sum(1 for l in links if l.status == "redirected")
    ok = sum(1 for l in links if l.status == "ok")

    return schemas.LinkAuditOut(
        article_id=article_id, outgoing_internal_links=links,
        broken_links_count=broken, redirected_links_count=redirected, ok_links_count=ok,
    )


# --------------------------------------------------------- Opportunities --

@router.get("/link-opportunities", response_model=schemas.LinkOpportunitiesOut)
def link_opportunities(db: Session = Depends(get_cms_db)):
    """
    Orphan Page: مقاله‌ای که هیچ مقاله‌ی دیگری به آن لینک نداده (باید لینک دریافت کند).
    مقالاتی که باید لینک بدهند: مقاله‌ای که خودش هیچ لینک داخلی خروجی ندارد.
    """
    articles, _, outgoing, incoming_count = _build_link_graph(db)

    orphans, needs_outgoing = [], []
    for article in articles:
        out_count = len(outgoing.get(article.id, []))
        in_count = incoming_count.get(article.id, 0)

        item = schemas.LinkOpportunityItem(
            article_id=article.id, title=article.title, slug=article.slug,
            status=article.status.value,
            outgoing_internal_links_count=out_count,
            incoming_internal_links_count=in_count,
            needs_outgoing_links=(out_count == 0),
            needs_incoming_links=(in_count == 0),
        )
        if in_count == 0 and article.status == cms_models.ArticleStatus.PUBLISHED:
            orphans.append(item)
        if out_count == 0:
            needs_outgoing.append(item)

    return schemas.LinkOpportunitiesOut(
        total_articles=len(articles), orphan_pages=orphans, articles_needing_to_give_links=needs_outgoing,
    )


@router.get("/articles/{article_id}/link-score", response_model=schemas.LinkScoreOut)
def link_score(article_id: int, db: Session = Depends(get_cms_db)):
    article = _get_live_article(db, article_id)
    _, _, outgoing, incoming_count = _build_link_graph(db)
    links = outgoing.get(article_id, [])

    out_count = len(links)
    in_count = incoming_count.get(article_id, 0)
    broken = sum(1 for l in links if l.status == "broken")
    is_orphan = in_count == 0 and article.status == cms_models.ArticleStatus.PUBLISHED

    score = 0
    notes = []
    score += min(in_count, 5) * 10   # حداکثر ۵۰ امتیاز برای لینک‌های ورودی
    score += min(out_count, 5) * 6   # حداکثر ۳۰ امتیاز برای لینک‌های خروجی
    score += 20 if broken == 0 else 0
    score = max(0, min(100, score))

    if is_orphan:
        notes.append("این مقاله Orphan است — هیچ مقاله‌ی دیگری به آن لینک نداده.")
    if out_count == 0:
        notes.append("این مقاله هیچ لینک داخلی خروجی ندارد.")
    if broken:
        notes.append(f"{broken} لینک داخلی شکسته در این مقاله وجود دارد.")

    return schemas.LinkScoreOut(
        article_id=article_id, link_score=score, incoming_links=in_count,
        outgoing_links=out_count, broken_links=broken, is_orphan=is_orphan, notes=notes,
    )


# -------------------------------------------------------- Topic Clusters --

def _cluster_out(db: Session, cluster: LinkCluster) -> schemas.ClusterOut:
    pillar = db.query(cms_models.Article).filter(cms_models.Article.id == cluster.pillar_article_id).first()
    member_rows = db.query(LinkClusterMember).filter(LinkClusterMember.cluster_id == cluster.id).all()
    members = []
    for m in member_rows:
        a = db.query(cms_models.Article).filter(cms_models.Article.id == m.article_id).first()
        if a:
            members.append(schemas.ClusterMemberOut(article_id=a.id, title=a.title, slug=a.slug))

    return schemas.ClusterOut(
        id=cluster.id, name=cluster.name, pillar_article_id=cluster.pillar_article_id,
        pillar_title=pillar.title if pillar else "(حذف‌شده)",
        pillar_slug=pillar.slug if pillar else "",
        members=members, created_at=cluster.created_at,
    )


@router.get("/clusters", response_model=List[schemas.ClusterOut])
def list_clusters(db: Session = Depends(get_cms_db)):
    clusters = db.query(LinkCluster).order_by(LinkCluster.created_at.desc()).all()
    return [_cluster_out(db, c) for c in clusters]


@router.post("/clusters", response_model=schemas.ClusterOut, status_code=status.HTTP_201_CREATED)
def create_cluster(payload: schemas.ClusterCreate, db: Session = Depends(get_cms_db)):
    _get_live_article(db, payload.pillar_article_id)  # مطمئن می‌شویم مقاله‌ی Pillar وجود دارد
    cluster = LinkCluster(name=payload.name, pillar_article_id=payload.pillar_article_id)
    db.add(cluster)
    db.commit()
    db.refresh(cluster)
    return _cluster_out(db, cluster)


@router.get("/clusters/{cluster_id}", response_model=schemas.ClusterOut)
def get_cluster(cluster_id: int, db: Session = Depends(get_cms_db)):
    cluster = db.query(LinkCluster).filter(LinkCluster.id == cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster یافت نشد.")
    return _cluster_out(db, cluster)


@router.delete("/clusters/{cluster_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cluster(cluster_id: int, db: Session = Depends(get_cms_db)):
    cluster = db.query(LinkCluster).filter(LinkCluster.id == cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster یافت نشد.")
    db.delete(cluster)
    db.commit()


@router.post("/clusters/{cluster_id}/members", response_model=schemas.ClusterOut, status_code=status.HTTP_201_CREATED)
def add_cluster_member(cluster_id: int, payload: schemas.ClusterMemberAdd, db: Session = Depends(get_cms_db)):
    cluster = db.query(LinkCluster).filter(LinkCluster.id == cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster یافت نشد.")
    _get_live_article(db, payload.article_id)

    if payload.article_id == cluster.pillar_article_id:
        raise HTTPException(status_code=400, detail="مقاله‌ی Pillar نمی‌تواند هم‌زمان عضو Cluster خودش باشد.")

    existing = db.query(LinkClusterMember).filter(
        LinkClusterMember.cluster_id == cluster_id, LinkClusterMember.article_id == payload.article_id,
    ).first()
    if not existing:
        db.add(LinkClusterMember(cluster_id=cluster_id, article_id=payload.article_id))
        db.commit()

    return _cluster_out(db, cluster)


@router.delete("/clusters/{cluster_id}/members/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_cluster_member(cluster_id: int, article_id: int, db: Session = Depends(get_cms_db)):
    member = db.query(LinkClusterMember).filter(
        LinkClusterMember.cluster_id == cluster_id, LinkClusterMember.article_id == article_id,
    ).first()
    if not member:
        raise HTTPException(status_code=404, detail="این مقاله عضو این Cluster نیست.")
    db.delete(member)
    db.commit()
