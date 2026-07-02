from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session, joinedload

from app import models, schemas, events
from app.exceptions import NotFoundException, ConflictException

FINAL_STATUSES = frozenset({
    models.RequestStatus.approved,
    models.RequestStatus.rejected,
    models.RequestStatus.cancelled,
})


class ApprovalService:
    def _get_or_404(self, db: Session, workspace_id: str, request_id: str) -> models.ApprovalRequest:
        request = db.query(models.ApprovalRequest).options(
            joinedload(models.ApprovalRequest.reviewers),
            joinedload(models.ApprovalRequest.decisions),
        ).filter(
            models.ApprovalRequest.id == request_id,
            models.ApprovalRequest.workspace_id == workspace_id,
        ).first()
        if not request:
            raise NotFoundException("Approval request not found")
        return request

    def _validate_not_final(self, request: models.ApprovalRequest):
        if request.status in FINAL_STATUSES:
            raise ConflictException(f"Cannot modify request in '{request.status.value}' status")

    def create(
        self,
        db: Session,
        workspace_id: str,
        data: schemas.ApprovalRequestCreate,
        user_id: str,
        idempotency_key: str | None = None,
    ) -> tuple[models.ApprovalRequest, bool]:
        if idempotency_key:
            existing = db.query(models.ApprovalRequest).filter(
                models.ApprovalRequest.idempotency_key == idempotency_key,
                models.ApprovalRequest.workspace_id == workspace_id,
            ).first()
            if existing:
                return existing, False

        request = models.ApprovalRequest(
            workspace_id=workspace_id,
            source_type=models.SourceType(data.source_type.value),
            source_id=data.source_id,
            title=data.title,
            description=data.description,
            status=models.RequestStatus.pending,
            idempotency_key=idempotency_key,
            created_by=user_id,
        )
        db.add(request)
        db.flush()

        for reviewer_id in data.reviewer_user_ids:
            reviewer = models.ApprovalReviewer(request_id=request.id, user_id=reviewer_id)
            db.add(reviewer)

        db.commit()
        db.refresh(request)

        events.publisher.publish("approval_request.created", {
            "request_id": request.id,
            "workspace_id": request.workspace_id,
            "source_type": request.source_type.value,
            "source_id": request.source_id,
            "title": request.title,
            "status": request.status.value,
            "created_by": request.created_by,
        })

        return request, True

    def list(
        self,
        db: Session,
        workspace_id: str,
        offset: int = 0,
        limit: int = 20,
        status: schemas.RequestStatus | None = None,
    ) -> tuple[list[models.ApprovalRequest], int]:
        query = db.query(models.ApprovalRequest).filter(
            models.ApprovalRequest.workspace_id == workspace_id,
        )
        if status:
            query = query.filter(models.ApprovalRequest.status == models.RequestStatus(status.value))

        total = query.count()
        requests = query.options(
            joinedload(models.ApprovalRequest.reviewers),
            joinedload(models.ApprovalRequest.decisions),
        ).order_by(
            models.ApprovalRequest.created_at.desc()
        ).offset(offset).limit(limit).all()

        return requests, total

    def get(self, db: Session, workspace_id: str, request_id: str) -> models.ApprovalRequest:
        return self._get_or_404(db, workspace_id, request_id)

    def _make_decision(
        self,
        db: Session,
        workspace_id: str,
        request_id: str,
        user_id: str,
        decision_type: models.DecisionType,
        new_status: models.RequestStatus,
        idempotency_key: str | None = None,
        **extra_kw,
    ) -> models.ApprovalRequest:
        if idempotency_key:
            existing = db.query(models.ApprovalDecision).filter(
                models.ApprovalDecision.idempotency_key == idempotency_key,
            ).first()
            if existing:
                self._get_or_404(db, workspace_id, request_id)
                return db.query(models.ApprovalRequest).options(
                    joinedload(models.ApprovalRequest.reviewers),
                    joinedload(models.ApprovalRequest.decisions),
                ).filter(models.ApprovalRequest.id == request_id).first()

        request = self._get_or_404(db, workspace_id, request_id)
        self._validate_not_final(request)

        request.status = new_status
        request.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)

        decision = models.ApprovalDecision(
            request_id=request.id,
            decision=decision_type,
            user_id=user_id,
            idempotency_key=idempotency_key,
            **extra_kw,
        )
        db.add(decision)
        db.commit()
        db.refresh(request)

        event_type = f"approval_request.{decision_type.value}"
        event_payload = {
            "request_id": request.id,
            "workspace_id": request.workspace_id,
            "user_id": user_id,
            **extra_kw,
        }
        events.publisher.publish(event_type, event_payload)

        return request

    def approve(
        self, db: Session, workspace_id: str, request_id: str,
        user_id: str, comment: str | None = None, idempotency_key: str | None = None,
    ) -> models.ApprovalRequest:
        return self._make_decision(
            db, workspace_id, request_id, user_id,
            models.DecisionType.approve, models.RequestStatus.approved,
            idempotency_key=idempotency_key, comment=comment,
        )

    def reject(
        self, db: Session, workspace_id: str, request_id: str,
        user_id: str, reason: str, idempotency_key: str | None = None,
    ) -> models.ApprovalRequest:
        return self._make_decision(
            db, workspace_id, request_id, user_id,
            models.DecisionType.reject, models.RequestStatus.rejected,
            idempotency_key=idempotency_key, reason=reason,
        )

    def cancel(
        self, db: Session, workspace_id: str, request_id: str,
        user_id: str, reason: str, idempotency_key: str | None = None,
    ) -> models.ApprovalRequest:
        return self._make_decision(
            db, workspace_id, request_id, user_id,
            models.DecisionType.cancel, models.RequestStatus.cancelled,
            idempotency_key=idempotency_key, reason=reason,
        )


approval_service = ApprovalService()
