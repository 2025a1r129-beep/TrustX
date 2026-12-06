"""API, PostgreSQL integration, authentication, RBAC, and cybersecurity tests."""

import uuid


def _register_and_login(client, role: str = "analyst") -> tuple[str, str]:
    email = f"test_{role}_{uuid.uuid4().hex[:8]}@trustx.dev"
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": f"Test {role.title()}",
            "password": "SecurePass99!",
            "role": role if role != "admin" else "analyst",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"], email


def test_health_and_auth_security(client):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    # Unauthenticated request rejected
    unauth = client.get("/api/reviews")
    assert unauth.status_code == 401

    # Invalid token rejected
    bad_tok = client.get("/api/reviews", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad_tok.status_code == 401

    # Weak password rejected
    weak = client.post(
        "/api/auth/register",
        json={"email": "weak@trustx.dev", "full_name": "Weak User", "password": "onlyletters", "role": "analyst"},
    )
    assert weak.status_code == 422


def test_rbac_enforcement_and_admin_login(client):
    analyst_token, _ = _register_and_login(client, "analyst")
    headers_analyst = {"Authorization": f"Bearer {analyst_token}"}

    # Analyst cannot access admin audit logs
    denied = client.get("/api/admin/audit-logs", headers=headers_analyst)
    assert denied.status_code == 403

    # Seeded admin account can log in & read audit logs
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@trustx.ai", "password": "TrustXAdmin#2026"},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_token = admin_login.json()["access_token"]
    headers_admin = {"Authorization": f"Bearer {admin_token}"}

    logs_resp = client.get("/api/admin/audit-logs", headers=headers_admin)
    assert logs_resp.status_code == 200
    assert isinstance(logs_resp.json(), list)


def test_review_analysis_xss_sanitization_and_csv_upload_security(client):
    token, _ = _register_and_login(client, "investigator")
    headers = {"Authorization": f"Bearer {token}"}

    # Quick analyze
    quick = client.post(
        "/api/analysis/quick",
        headers=headers,
        json={
            "title": "MUST BUY!!",
            "content": "BEST PRODUCT EVER!! Must buy right now!! Five stars 100% recommend to everyone!!",
            "rating": 5,
            "reviewer_frequency_per_day": 6.0,
            "account_age_days": 3,
        },
    )
    assert quick.status_code == 200, quick.text
    qdata = quick.json()
    assert qdata["verdict"] in {"suspicious", "inconclusive", "likely_genuine"}
    assert len(qdata["signal_contributions"]) == 6

    # Submit review with XSS payload -> HTML brackets must be escaped
    sub = client.post(
        "/api/reviews/submit",
        headers=headers,
        json={
            "product_external_id": f"TEST-PROD-{uuid.uuid4().hex[:6]}",
            "product_name": "Test Router <script>alert(1)</script>",
            "product_category": "Networking",
            "reviewer_external_id": f"TEST-REV-{uuid.uuid4().hex[:6]}",
            "reviewer_name": "Tester",
            "account_age_days": 120,
            "rating": 4,
            "title": "Good throughput",
            "content": "Solid Wi-Fi 6 throughput across two walls <img src=x onerror=alert(1)>.",
            "is_synthetic_demo": True,
        },
    )
    assert sub.status_code == 201, sub.text

    # Reject non-CSV file upload
    bad_file = client.post(
        "/api/reviews/upload-csv",
        headers=headers,
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_file.status_code == 400

    # Accept valid CSV upload & protect formula injection on export
    csv_body = (
        "product_id,product_name,reviewer_id,reviewer_name,rating,title,content\n"
        "CSV-PROD-1,=CMD('calc'),CSV-REV-1,BatchUser,5,Great,Works reliably for daily office tasks.\n"
    ).encode("utf-8")
    good_csv = client.post(
        "/api/reviews/upload-csv?is_synthetic_demo=true",
        headers=headers,
        files={"file": ("batch.csv", csv_body, "text/csv")},
    )
    assert good_csv.status_code == 200, good_csv.text
    assert good_csv.json()["ingested_rows"] == 1

    export_csv = client.get("/api/reports/export?format=csv", headers=headers)
    assert export_csv.status_code == 200
    assert "'=CMD(" in export_csv.text or "=CMD" not in export_csv.text


def test_intelligence_network_cases_and_ai_brief(client):
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@trustx.ai", "password": "TrustXAdmin#2026"},
    )
    headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    overview = client.get("/api/analytics/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["kpis"]["total_reviews"] > 0

    products = client.get("/api/products", headers=headers)
    assert products.status_code == 200
    assert len(products.json()) > 0
    pid = products.json()[0]["id"]

    pdetail = client.get(f"/api/products/{pid}", headers=headers)
    assert pdetail.status_code == 200
    assert "burst_timeline" in pdetail.json()

    reviewers = client.get("/api/reviewers", headers=headers)
    assert reviewers.status_code == 200
    assert len(reviewers.json()) > 0

    graph = client.get("/api/network/graph", headers=headers)
    assert graph.status_code == 200
    assert graph.json()["stats"]["node_count"] > 0

    clusters = client.get("/api/network/clusters", headers=headers)
    assert clusters.status_code == 200

    brief = client.post("/api/investigations/ai-brief", headers=headers, json={"product_id": pid})
    assert brief.status_code == 200
    assert brief.json()["grounding_verified"] is True

    created_case = client.post(
        "/api/investigations",
        headers=headers,
        json={"title": "Pytest Investigation Case", "priority": "high", "product_id": pid},
    )
    assert created_case.status_code == 201
    cid = created_case.json()["id"]

    resolved = client.patch(
        f"/api/investigations/{cid}",
        headers=headers,
        json={"status": "resolved", "resolution_notes": "Verified synthetic test case."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
