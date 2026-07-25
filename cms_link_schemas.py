from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class RelatedArticleOut(BaseModel):
    article_id: int
    title: str
    slug: str
    similarity: float
    shared_category: bool
    shared_tags_count: int
    already_linked: bool


class InternalLinkStatus(BaseModel):
    href: str
    target_article_id: Optional[int] = None
    target_slug: Optional[str] = None
    status: str  # "ok" | "broken" | "redirected"
    redirect_target: Optional[str] = None
    redirect_status_code: Optional[int] = None


class LinkAuditOut(BaseModel):
    article_id: int
    outgoing_internal_links: List[InternalLinkStatus]
    broken_links_count: int
    redirected_links_count: int
    ok_links_count: int


class LinkOpportunityItem(BaseModel):
    article_id: int
    title: str
    slug: str
    status: str  # "published" | "draft" | ...
    outgoing_internal_links_count: int
    incoming_internal_links_count: int
    needs_outgoing_links: bool   # باید لینک بدهد
    needs_incoming_links: bool   # باید لینک دریافت کند (Orphan)


class LinkOpportunitiesOut(BaseModel):
    total_articles: int
    orphan_pages: List[LinkOpportunityItem]
    articles_needing_to_give_links: List[LinkOpportunityItem]


class LinkSuggestionOut(BaseModel):
    article_id: int
    suggestions: List[RelatedArticleOut]


class LinkScoreOut(BaseModel):
    article_id: int
    link_score: int
    incoming_links: int
    outgoing_links: int
    broken_links: int
    is_orphan: bool
    notes: List[str]


class ClusterCreate(BaseModel):
    name: str
    pillar_article_id: int


class ClusterMemberAdd(BaseModel):
    article_id: int


class ClusterMemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    article_id: int
    title: str
    slug: str


class ClusterOut(BaseModel):
    id: int
    name: str
    pillar_article_id: int
    pillar_title: str
    pillar_slug: str
    members: List[ClusterMemberOut]
    created_at: datetime
