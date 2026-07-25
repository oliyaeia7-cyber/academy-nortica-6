from datetime import datetime
from typing import List, Optional, Dict

from pydantic import BaseModel, ConfigDict, Field

from cms_seo_models import TwitterCardType, ArticleSchemaType


class FAQItem(BaseModel):
    question: str
    answer: str


class BreadcrumbItem(BaseModel):
    name: str
    url: str


class SEOMetaUpdate(BaseModel):
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    canonical_url: Optional[str] = None
    robots_index: Optional[bool] = None
    robots_follow: Optional[bool] = None
    robots_advanced: Optional[str] = None
    og_title: Optional[str] = None
    og_description: Optional[str] = None
    og_image_id: Optional[int] = None
    twitter_card_type: Optional[TwitterCardType] = None
    twitter_title: Optional[str] = None
    twitter_description: Optional[str] = None
    twitter_image_id: Optional[int] = None
    article_schema_type: Optional[ArticleSchemaType] = None
    faq_items: Optional[List[FAQItem]] = None
    breadcrumb_override: Optional[List[BreadcrumbItem]] = None
    focus_keyword: Optional[str] = None
    additional_keywords: Optional[List[str]] = None


class SEOMetaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    article_id: int
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    canonical_url: Optional[str] = None
    robots_index: bool
    robots_follow: bool
    robots_advanced: Optional[str] = None
    og_title: Optional[str] = None
    og_description: Optional[str] = None
    og_image_id: Optional[int] = None
    twitter_card_type: TwitterCardType
    twitter_title: Optional[str] = None
    twitter_description: Optional[str] = None
    twitter_image_id: Optional[int] = None
    article_schema_type: ArticleSchemaType
    faq_items: list = []
    breadcrumb_override: Optional[list] = None
    focus_keyword: Optional[str] = None
    additional_keywords: list = []
    updated_at: datetime


class SEOIssue(BaseModel):
    code: str
    severity: str  # "error" | "warning" | "info"
    message: str


class SEOAnalysisOut(BaseModel):
    article_id: int
    seo_score: int = Field(ge=0, le=100)
    word_count: int
    keyword_density: Dict[str, float]
    readability: dict
    headings: List[dict]
    missing_h2: bool
    missing_alt_images: List[str]
    missing_faq: bool
    internal_links_count: int
    external_links_count: int
    missing_internal_links: bool
    missing_external_links: bool
    duplicate_meta_title: List[int]
    duplicate_title: List[int]
    keyword_suggestions: List[str]
    related_keywords: List[str]
    lsi_keywords: List[str]
    issues: List[SEOIssue]


class SEOReportOut(BaseModel):
    article_id: int
    meta: SEOMetaOut
    analysis: SEOAnalysisOut
    article_schema: dict
    faq_schema: Optional[dict] = None
    breadcrumb_schema: dict
