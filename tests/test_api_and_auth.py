"""API integration tests for OIDC JWT auth, Service API Key auth, RBAC, and all v1 routes."""

from tests.conftest import mint_test_oidc_token


async def test_api_requires_auth_and_enforces_rbac(api_client, rsa_keypair) -> None:
    priv_pem, _ = rsa_keypair

    # Unauthenticated request -> 401
    unauth = await api_client.get("/api/v1/campaigns")
    assert unauth.status_code == 401

    # Viewer cannot create campaigns -> 403
    viewer_jwt = mint_test_oidc_token(priv_pem, sub="viewer-1", role="viewer")
    forbidden = await api_client.post(
        "/api/v1/campaigns",
        json={"name": "Viewer Attempt", "duration_days": 30},
        headers={"Authorization": f"Bearer {viewer_jwt}"},
    )
    assert forbidden.status_code == 403

    # Admin can create API key, and API key works for operator actions
    admin_jwt = mint_test_oidc_token(priv_pem, sub="admin-1", role="admin")
    key_resp = await api_client.post(
        "/api/v1/api-keys",
        json={"name": "ci-operator-key", "role": "operator"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert key_resp.status_code == 201
    raw_key = key_resp.json()["raw_key"]

    # Create campaign using X-API-Key
    camp_resp = await api_client.post(
        "/api/v1/campaigns",
        json={"name": "30-Day Full Stack Research", "duration_days": 30},
        headers={"X-API-Key": raw_key},
    )
    assert camp_resp.status_code == 201
    camp_id = camp_resp.json()["id"]

    # Agents auto-seed & list (20 agents)
    agents_resp = await api_client.get("/api/v1/agents", headers={"X-API-Key": raw_key})
    assert agents_resp.status_code == 200
    assert len(agents_resp.json()) == 20

    # Register untrusted source -> triggers pending approval
    src_resp = await api_client.post(
        "/api/v1/sources",
        json={
            "name": "Svelte Docs",
            "base_url": "https://svelte.dev/docs",
            "connector_type": "http",
            "trust_tier": "untrusted",
            "license_hint": "MIT",
        },
        headers={"X-API-Key": raw_key},
    )
    assert src_resp.status_code == 201
    assert src_resp.json()["approval_status"] == "pending"

    # Approvals list & reviewer decision
    approvals_resp = await api_client.get("/api/v1/approvals", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert approvals_resp.status_code == 200
    approval_id = approvals_resp.json()["items"][0]["id"]

    dec_resp = await api_client.post(
        f"/api/v1/approvals/{approval_id}/decision",
        json={"decision": "approve", "reason": "Official Svelte docs verified"},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert dec_resp.status_code == 200
    assert dec_resp.json()["status"] == "approved"

    # Campaign start -> pause -> resume -> stop
    assert (await api_client.post(f"/api/v1/campaigns/{camp_id}/start", headers={"X-API-Key": raw_key})).json()["status"] == "running"
    assert (await api_client.post(f"/api/v1/campaigns/{camp_id}/pause", headers={"X-API-Key": raw_key})).json()["status"] == "paused"
    assert (await api_client.post(f"/api/v1/campaigns/{camp_id}/resume", headers={"X-API-Key": raw_key})).json()["status"] == "running"
    stop_res = await api_client.post(f"/api/v1/campaigns/{camp_id}/stop", headers={"X-API-Key": raw_key})
    assert stop_res.json()["status"] == "completed"

    # Analytics, health & Prometheus metrics
    assert (await api_client.get("/api/v1/analytics", headers={"X-API-Key": raw_key})).status_code == 200
    assert (await api_client.get("/api/v1/system/health")).status_code == 200
    assert (await api_client.get("/metrics")).status_code == 200
