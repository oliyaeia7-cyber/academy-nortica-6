from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict

from cms_models import ArticleStatus


# ---------------------------------------------------------------- Auth ----

class AdminLoginRequest(BaseModel):
    username: str
    password: str


class AdminLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    full_name: Optional[str] = None


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: Optional[str] = None
    is_active: bool


# ----------------------------------------------------------- Category -----

class CategoryCreate(BaseModel):
    name: str
    slug: Optional[str] = None
    description: Optional[str] = ""
    parent_id: Optional[int] = None


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None
    parent_id: Optional[int] = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    parent_id: Optional[int] = None


# ----------------------------------------------------------------- Tag ----

class TagCreate(BaseModel):
    name: str
    slug: Optional[str] = None


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str


# ------------------------------------------------------------- Article ----

class ArticleCreate(BaseModel):
    title: str
    slug: Optional[str] = None
    excerpt: Optional[str] = ""
    content: str = ""
    category_id: Optional[int] = None
    tag_ids: Optional[List[int]] = Field(default_factory=list)
    featured_image_id: Optional[int] = None
    status: ArticleStatus = ArticleStatus.DRAFT
    scheduled_at: Optional[datetime] = None


class ArticleUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    excerpt: Optional[str] = None
    content: Optional[str] = None
    category_id: Optional[int] = None
    tag_ids: Optional[List[int]] = None
    featured_image_id: Optional[int] = None
    status: Optional[ArticleStatus] = None
    scheduled_at: Optional[datetime] = None


class ArticleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    slug: str
    excerpt: Optional[str] = None
    content: str
    status: ArticleStatus
    category_id: Optional[int] = None
    featured_image_id: Optional[int] = None
    author_id: Optional[int] = None
    published_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    tags: List[TagOut] = []


class ArticleListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    slug: str
    status: ArticleStatus
    category_id: Optional[int] = None
    updated_at: datetime


class ArticleListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ArticleListItem]


# ------------------------------------------------------------- Media ------

class MediaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename: str
    url: str
    mime_type: Optional[str] = None
    size_bytes: Optional[int] = None
    alt_text: Optional[str] = None
    created_at: datetime
