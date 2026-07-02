import pytest

AUTH_HEADERS = {
    "X-Workspace-ID": "ws_1",
    "X-User-ID": "usr_1",
    "X-Actions": "approval:read,approval:create,approval:decide,approval:cancel",
}

CREATE_PAYLOAD = {
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_1", "usr_2"],
}


class TestHealth:
    def test_health(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_ready(self, client):
        resp = client.get("/ready")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestAuth:
    def test_missing_headers(self, client):
        resp = client.get("/api/v1/workspaces/ws_1/approval-requests")
        assert resp.status_code == 403

    def test_insufficient_permissions(self, client):
        headers = {**AUTH_HEADERS, "X-Actions": "approval:read"}
        resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=headers,
        )
        assert resp.status_code == 403
        assert resp.json()["error_code"] == "forbidden"


class TestCreateRequest:
    def test_create(self, client):
        resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "pending"
        assert data["source_type"] == "publication"
        assert data["source_id"] == "pub_123"
        assert data["title"] == "Instagram reel draft"
        assert data["description"] == "Needs final approval"
        assert data["created_by"] == "usr_1"
        assert len(data["reviewers"]) == 2
        assert data["decisions"] == []
        assert data["latest_decision"] is None

    def test_create_invalid_source_type(self, client):
        payload = {**CREATE_PAYLOAD, "sourceType": "invalid"}
        resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=payload,
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 422

    def test_create_empty_title(self, client):
        payload = {**CREATE_PAYLOAD, "title": ""}
        resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=payload,
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 422

    def test_create_empty_reviewers(self, client):
        payload = {**CREATE_PAYLOAD, "reviewerUserIds": []}
        resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=payload,
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 422


class TestListRequests:
    def test_list_empty(self, client):
        resp = client.get(
            "/api/v1/workspaces/ws_1/approval-requests",
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json() == {"items": [], "total": 0, "offset": 0, "limit": 20}

    def test_list_with_items(self, client):
        client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        resp = client.get(
            "/api/v1/workspaces/ws_1/approval-requests",
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1

    def test_list_pagination(self, client):
        for i in range(3):
            payload = {**CREATE_PAYLOAD, "source_id": f"pub_{i}"}
            client.post(
                "/api/v1/workspaces/ws_1/approval-requests",
                json=payload,
                headers=AUTH_HEADERS,
            )
        resp = client.get(
            "/api/v1/workspaces/ws_1/approval-requests?offset=0&limit=2",
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 3
        assert len(data["items"]) == 2

    def test_list_filter_by_status(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]
        client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/approve",
            json={"comment": "ok"},
            headers=AUTH_HEADERS,
        )
        resp = client.get(
            "/api/v1/workspaces/ws_1/approval-requests?status=approved",
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 1

        resp = client.get(
            "/api/v1/workspaces/ws_1/approval-requests?status=pending",
            headers=AUTH_HEADERS,
        )
        assert resp.json()["total"] == 0


class TestGetRequest:
    def test_get(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]
        resp = client.get(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}",
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["id"] == req_id

    def test_get_not_found(self, client):
        resp = client.get(
            "/api/v1/workspaces/ws_1/approval-requests/nonexistent",
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 404
        assert resp.json()["error_code"] == "not_found"


class TestDecide:
    def test_approve(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]

        resp = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/approve",
            json={"comment": "Approved"},
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "approved"
        assert data["latest_decision"]["decision"] == "approve"
        assert data["latest_decision"]["comment"] == "Approved"
        assert data["latest_decision"]["user_id"] == "usr_1"

    def test_reject(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]

        resp = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/reject",
            json={"reason": "Brand tone is wrong"},
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "rejected"
        assert data["latest_decision"]["decision"] == "reject"
        assert data["latest_decision"]["reason"] == "Brand tone is wrong"

    def test_cancel(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]

        resp = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/cancel",
            json={"reason": "Draft was removed"},
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "cancelled"
        assert data["latest_decision"]["decision"] == "cancel"
        assert data["latest_decision"]["reason"] == "Draft was removed"

    def test_reject_missing_reason(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]

        resp = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/reject",
            json={},
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 422

    def test_cancel_missing_reason(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]

        resp = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/cancel",
            json={},
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 422


class TestFinalState:
    def test_cannot_approve_after_approve(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]
        client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/approve",
            json={"comment": "ok"},
            headers=AUTH_HEADERS,
        )
        resp = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/reject",
            json={"reason": "no"},
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 409
        assert resp.json()["error_code"] == "conflict"

    def test_cannot_cancel_after_reject(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]
        client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/reject",
            json={"reason": "no"},
            headers=AUTH_HEADERS,
        )
        resp = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/cancel",
            json={"reason": "whoops"},
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 409


class TestIdempotency:
    def test_create_idempotency(self, client):
        resp1 = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers={**AUTH_HEADERS, "Idempotency-Key": "key-1"},
        )
        resp2 = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers={**AUTH_HEADERS, "Idempotency-Key": "key-1"},
        )
        assert resp1.status_code == 201
        assert resp2.status_code == 200
        assert resp1.json()["id"] == resp2.json()["id"]

    def test_approve_idempotency(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]

        resp1 = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/approve",
            json={"comment": "ok"},
            headers={**AUTH_HEADERS, "Idempotency-Key": "key-approve"},
        )
        resp2 = client.post(
            f"/api/v1/workspaces/ws_1/approval-requests/{req_id}/approve",
            json={"comment": "ok"},
            headers={**AUTH_HEADERS, "Idempotency-Key": "key-approve"},
        )
        assert resp1.status_code == 200
        assert resp2.status_code == 200


class TestWorkspaceIsolation:
    def test_cannot_access_other_workspace(self, client):
        create_resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        req_id = create_resp.json()["id"]

        ws2_headers = {**AUTH_HEADERS, "X-Workspace-ID": "ws_2"}
        resp = client.get(
            f"/api/v1/workspaces/ws_2/approval-requests/{req_id}",
            headers=ws2_headers,
        )
        assert resp.status_code == 404

    def test_list_other_workspace_empty(self, client):
        client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=CREATE_PAYLOAD,
            headers=AUTH_HEADERS,
        )
        ws2_headers = {**AUTH_HEADERS, "X-Workspace-ID": "ws_2"}
        resp = client.get(
            "/api/v1/workspaces/ws_2/approval-requests",
            headers=ws2_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 0


class TestSourceTypes:
    @pytest.mark.parametrize("st", ["publication", "scenario", "edit", "external"])
    def test_all_source_types(self, client, st):
        payload = {**CREATE_PAYLOAD, "sourceType": st}
        resp = client.post(
            "/api/v1/workspaces/ws_1/approval-requests",
            json=payload,
            headers=AUTH_HEADERS,
        )
        assert resp.status_code == 201
        assert resp.json()["source_type"] == st
