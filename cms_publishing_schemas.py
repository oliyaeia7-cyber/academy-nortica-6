from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from cms_publishing_models import VersionSnapshotType


class ScheduleRequest(BaseModel):
    scheduled_at: datetime


class AutosaveRequest(BaseModel):
    title: Optional[str] = None
    excerpt: Optional[str] = None
    content: Optional[str] = None


class AutosaveResponse(BaseModel):
    article_id: int
    saved_at: datetime


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    article_id: int
    title: str
    excerpt: Optional[str] = None
    snapshot_type: VersionSnapshotType
    created_at: datetime


class VersionDetailOut(VersionOut):
    content: str


class PublishStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    published_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None


class PreviewOut(BaseModel):
    id: int
    title: str
    excerpt: Optional[str] = None
    content: str
    status: str
    preview_note: str = "این یک پیش‌نمایش است و برای موتورهای جست‌وجو ایندکس نمی‌شود."


class ScheduledCheckResult(BaseModel):
    published_count: int
    checked_at: datetime
