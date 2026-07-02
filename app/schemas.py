from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class RequestStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class DecisionType(str, Enum):
    approve = "approve"
    reject = "reject"
    cancel = "cancel"


class ApprovalRequestCreate(BaseModel):
    source_type: SourceType = Field(alias="sourceType")
    source_id: str = Field(..., min_length=1, max_length=255, alias="sourceId")
    title: str = Field(..., min_length=1, max_length=500)
    description: str | None = Field(None, max_length=2000)
    reviewer_user_ids: list[str] = Field(..., min_length=1, alias="reviewerUserIds")

    model_config = {"populate_by_name": True}


class ApproveRequest(BaseModel):
    comment: str | None = Field(None, max_length=2000)


class RejectRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=2000)


class CancelRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=2000)


class ReviewerResponse(BaseModel):
    id: str
    user_id: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DecisionResponse(BaseModel):
    id: str
    decision: DecisionType
    user_id: str
    comment: str | None = None
    reason: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalRequestResponse(BaseModel):
    id: str
    workspace_id: str
    source_type: SourceType
    source_id: str
    title: str
    description: str | None = None
    status: RequestStatus
    created_by: str
    created_at: datetime
    updated_at: datetime
    reviewers: list[ReviewerResponse] = []
    decisions: list[DecisionResponse] = []
    latest_decision: DecisionResponse | None = None

    model_config = {"from_attributes": True}


class ApprovalRequestListResponse(BaseModel):
    items: list[ApprovalRequestResponse]
    total: int
    offset: int = 0
    limit: int = 20


class ErrorResponse(BaseModel):
    detail: str
    error_code: str | None = None
