from __future__ import annotations

from typing import Annotated

from fastapi import Header, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import ForbiddenException

DBSession = Annotated[Session, Depends(get_db)]


class AuthContext:
    def __init__(self, workspace_id: str, user_id: str, actions: set[str]):
        self.workspace_id = workspace_id
        self.user_id = user_id
        self.actions = actions

    def require_action(self, action: str):
        if action not in self.actions:
            raise ForbiddenException(f"Missing required action: {action}")


def get_auth_context(
    x_workspace_id: str | None = Header(None),
    x_user_id: str | None = Header(None),
    x_actions: str | None = Header(None),
) -> AuthContext:
    if not x_workspace_id or not x_user_id or not x_actions:
        raise ForbiddenException("Missing required auth headers")
    actions = {a.strip() for a in x_actions.split(",") if a.strip()}
    return AuthContext(workspace_id=x_workspace_id, user_id=x_user_id, actions=actions)


Auth = Annotated[AuthContext, Depends(get_auth_context)]
