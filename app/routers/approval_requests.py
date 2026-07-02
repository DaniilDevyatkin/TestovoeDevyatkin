from __future__ import annotations

from fastapi import APIRouter, Header, Query, Response
from sqlalchemy.orm import Session

from app import schemas
from app.dependencies import Auth, DBSession
from app.services.approval_service import approval_service

router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}/approval-requests",
    tags=["approval-requests"],
)


def _to_response(r) -> schemas.ApprovalRequestResponse:
    decisions = [schemas.DecisionResponse.model_validate(d) for d in r.decisions]
    return schemas.ApprovalRequestResponse(
        id=r.id,
        workspace_id=r.workspace_id,
        source_type=schemas.SourceType(r.source_type.value),
        source_id=r.source_id,
        title=r.title,
        description=r.description,
        status=schemas.RequestStatus(r.status.value),
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        reviewers=[schemas.ReviewerResponse.model_validate(rev) for rev in r.reviewers],
        decisions=decisions,
        latest_decision=decisions[-1] if decisions else None,
    )


@router.post("", response_model=schemas.ApprovalRequestResponse)
def create_request(
    workspace_id: str,
    data: schemas.ApprovalRequestCreate,
    db: DBSession,
    auth: Auth,
    response: Response,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    auth.require_action("approval:create")
    request, is_new = approval_service.create(
        db=db,
        workspace_id=workspace_id,
        data=data,
        user_id=auth.user_id,
        idempotency_key=idempotency_key,
    )
    response.status_code = 201 if is_new else 200
    return _to_response(request)


@router.get("", response_model=schemas.ApprovalRequestListResponse)
def list_requests(
    workspace_id: str,
    db: DBSession,
    auth: Auth,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status: schemas.RequestStatus | None = None,
):
    auth.require_action("approval:read")
    requests, total = approval_service.list(
        db=db,
        workspace_id=workspace_id,
        offset=offset,
        limit=limit,
        status=status,
    )
    return schemas.ApprovalRequestListResponse(
        items=[_to_response(r) for r in requests],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{request_id}", response_model=schemas.ApprovalRequestResponse)
def get_request(
    workspace_id: str,
    request_id: str,
    db: DBSession,
    auth: Auth,
):
    auth.require_action("approval:read")
    request = approval_service.get(db=db, workspace_id=workspace_id, request_id=request_id)
    return _to_response(request)


@router.post("/{request_id}/approve", response_model=schemas.ApprovalRequestResponse)
def approve_request(
    workspace_id: str,
    request_id: str,
    data: schemas.ApproveRequest,
    db: DBSession,
    auth: Auth,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    auth.require_action("approval:decide")
    request = approval_service.approve(
        db=db,
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        comment=data.comment,
        idempotency_key=idempotency_key,
    )
    return _to_response(request)


@router.post("/{request_id}/reject", response_model=schemas.ApprovalRequestResponse)
def reject_request(
    workspace_id: str,
    request_id: str,
    data: schemas.RejectRequest,
    db: DBSession,
    auth: Auth,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    auth.require_action("approval:decide")
    request = approval_service.reject(
        db=db,
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        reason=data.reason,
        idempotency_key=idempotency_key,
    )
    return _to_response(request)


@router.post("/{request_id}/cancel", response_model=schemas.ApprovalRequestResponse)
def cancel_request(
    workspace_id: str,
    request_id: str,
    data: schemas.CancelRequest,
    db: DBSession,
    auth: Auth,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    auth.require_action("approval:cancel")
    request = approval_service.cancel(
        db=db,
        workspace_id=workspace_id,
        request_id=request_id,
        user_id=auth.user_id,
        reason=data.reason,
        idempotency_key=idempotency_key,
    )
    return _to_response(request)
