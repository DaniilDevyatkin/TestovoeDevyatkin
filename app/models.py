import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, Enum, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class SourceType(str, enum.Enum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class RequestStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class DecisionType(str, enum.Enum):
    approve = "approve"
    reject = "reject"
    cancel = "cancel"


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(255), nullable=False, index=True)
    source_type = Column(Enum(SourceType), nullable=False)
    source_id = Column(String(255), nullable=False)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(Enum(RequestStatus), nullable=False, default=RequestStatus.pending)
    idempotency_key = Column(String(255), unique=True, nullable=True)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    reviewers = relationship("ApprovalReviewer", back_populates="request", cascade="all, delete-orphan")
    decisions = relationship("ApprovalDecision", back_populates="request", cascade="all, delete-orphan", order_by="ApprovalDecision.created_at")


class ApprovalReviewer(Base):
    __tablename__ = "approval_reviewers"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    request_id = Column(String(36), ForeignKey("approval_requests.id"), nullable=False, index=True)
    user_id = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    request = relationship("ApprovalRequest", back_populates="reviewers")


class ApprovalDecision(Base):
    __tablename__ = "approval_decisions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    request_id = Column(String(36), ForeignKey("approval_requests.id"), nullable=False, index=True)
    decision = Column(Enum(DecisionType), nullable=False)
    user_id = Column(String(255), nullable=False)
    comment = Column(Text, nullable=True)
    reason = Column(Text, nullable=True)
    idempotency_key = Column(String(255), unique=True, nullable=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    request = relationship("ApprovalRequest", back_populates="decisions")
