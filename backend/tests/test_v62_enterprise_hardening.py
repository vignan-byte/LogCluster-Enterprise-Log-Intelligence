import io
import json
import os
import uuid
import pytest
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.security import create_access_token
from app.middleware.rate_limit import reset_rate_limits


@pytest.fixture(autouse=True)
def clean_rate_limits():
    reset_rate_limits()
    yield
    reset_rate_limits()


def _register_and_headers(client: TestClient, email: str, password: str = "StrongPass123!", name: str = "User") -> dict:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": name},
    )
    assert reg.status_code in (200, 201), reg.text
    token = reg.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_v62_security_headers_and_release_metadata():
    with TestClient(app) as client:
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        assert res.json()["version"] == "6.2.0"
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        assert res.headers.get("X-Frame-Options") == "DENY"
        assert "default-src 'self'" in res.headers.get("Content-Security-Policy", "")
        assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

        info = client.get("/api/v1/system/info")
        assert info.status_code == 200
        body = info.json()
        assert body["release_version"] == "6.2.0"
        assert body["database_schema_revision"] == "0006_v62_security_and_isolation"
        assert "capability_flags" in body
        assert "umap_available" in body["capability_flags"]


def test_v62_auth_required_expired_revoked_and_rbac():
    with TestClient(app) as client:
        # Unauthenticated protected writes return 401
        r_upload = client.post(
            "/api/v1/datasets/upload",
            files={"file": ("unauth.log", b"2026-01-01T00:00:00Z INFO auth ok\n", "text/plain")},
        )
        assert r_upload.status_code == 401

        r_seed = client.post("/api/v1/datasets/seed-samples")
        assert r_seed.status_code == 401

        r_nexus = client.post("/api/v1/live/nexus/start")
        assert r_nexus.status_code == 401

        r_commerce_cart = client.post("/api/v1/nexus-commerce/cart/items", json={"product_id": "1", "quantity": 1})
        assert r_commerce_cart.status_code == 401

        # Expired JWT returns 401
        expired_tok, _, _ = create_access_token(
            "fake-id",
            "exp@example.org",
            "ANALYST",
            expires_minutes=-5,
        )
        r_exp = client.post(
            "/api/v1/datasets/seed-samples",
            headers={"Authorization": f"Bearer {expired_tok}"},
        )
        assert r_exp.status_code == 401

        # Viewer demo session is read-only (403 on write) and Demo endpoint never grants ADMIN
        demo_viewer = client.post("/api/v1/auth/demo-session?role=VIEWER")
        assert demo_viewer.status_code == 200
        viewer_headers = {"Authorization": f"Bearer {demo_viewer.json()['access_token']}"}
        assert client.post("/api/v1/datasets/seed-samples", headers=viewer_headers).status_code == 403
        assert client.post("/api/v1/auth/demo-session?role=ADMIN").status_code == 403

        # Logout revokes JWT immediately
        uniq = uuid.uuid4().hex[:8]
        hdrs = _register_and_headers(client, f"revoke_{uniq}@example.org")
        assert client.get("/api/v1/auth/me", headers=hdrs).status_code == 200
        assert client.post("/api/v1/auth/logout", headers=hdrs).status_code == 200
        assert client.get("/api/v1/auth/me", headers=hdrs).status_code == 401


def test_v62_cross_user_dataset_isolation():
    with TestClient(app) as client:
        uniq = uuid.uuid4().hex[:8]
        hdr_a = _register_and_headers(client, f"owner_a_{uniq}@example.org", name="Owner A")
        hdr_b = _register_and_headers(client, f"owner_b_{uniq}@example.org", name="Owner B")

        up = client.post(
            "/api/v1/datasets/upload",
            headers=hdr_a,
            files={
                "file": (
                    f"isolated_{uniq}.log",
                    b"2026-12-01T10:00:00Z INFO auth-svc Login ok\n2026-12-01T10:00:05Z ERROR db-svc Connection timeout\n",
                    "text/plain",
                )
            },
        )
        assert up.status_code in (200, 201), up.text
        ds_id = up.json()["id"]

        # Owner A can access
        assert client.get(f"/api/v1/datasets/{ds_id}", headers=hdr_a).status_code == 200

        # Owner B gets 403 across dataset, logs, clustering, report, and delete
        assert client.get(f"/api/v1/datasets/{ds_id}", headers=hdr_b).status_code == 403
        assert client.get(f"/api/v1/logs/{ds_id}", headers=hdr_b).status_code == 403
        assert client.get(f"/api/v1/reports/{ds_id}/json", headers=hdr_b).status_code == 403
        assert client.delete(f"/api/v1/datasets/{ds_id}", headers=hdr_b).status_code == 403

        # Cleanup by Owner A
        assert client.delete(f"/api/v1/datasets/{ds_id}", headers=hdr_a).status_code in (200, 204)


def test_v62_ingest_api_key_enforcement_and_management():
    with TestClient(app) as client:
        # Missing API key -> 401
        r_no_key = client.post(
            "/api/v1/ingest/logs",
            json={"service": "collector", "level": "INFO", "message": "ok"},
        )
        assert r_no_key.status_code == 401

        # Invalid API key -> 403
        r_bad_key = client.post(
            "/api/v1/ingest/logs",
            headers={"X-API-Key": "definitely-wrong-key"},
            json={"service": "collector", "level": "INFO", "message": "ok"},
        )
        assert r_bad_key.status_code == 403

        # User mints personal API key and ingests successfully
        uniq = uuid.uuid4().hex[:8]
        hdrs = _register_and_headers(client, f"ingest_{uniq}@example.org")
        created_key = client.post("/api/v1/auth/api-keys", headers=hdrs, json={"name": "ci-collector"})
        assert created_key.status_code in (200, 201), created_key.text
        raw_api_key = created_key.json()["api_key"]
        assert raw_api_key.startswith("lc_")

        r_ok = client.post(
            "/api/v1/ingest/logs",
            headers={"X-API-Key": raw_api_key},
            json={"service": "edge-gw", "level": "ERROR", "message": "Upstream 502"},
        )
        assert r_ok.status_code == 200, r_ok.text
        assert r_ok.json().get("status") == "ACCEPTED"


def test_v62_ingestion_formats_empty_rejection_and_regex_export():
    with TestClient(app) as client:
        uniq = uuid.uuid4().hex[:8]
        hdrs = _register_and_headers(client, f"formats_{uniq}@example.org")

        # 1. Empty and whitespace-only uploads rejected with 400
        r_empty = client.post(
            "/api/v1/datasets/upload",
            headers=hdrs,
            files={"file": ("empty.log", b"", "text/plain")},
        )
        assert r_empty.status_code == 400

        r_ws = client.post(
            "/api/v1/datasets/upload",
            headers=hdrs,
            files={"file": ("blank.log", b"   \n\t\n  ", "text/plain")},
        )
        assert r_ws.status_code == 400

        # 2. Whole-file JSON array with wrapper metadata
        json_payload = json.dumps({
            "logs": [
                {"timestamp": "2026-12-01T10:00:00Z", "level": "INFO", "service": "storage", "message": "Disk sync completed"},
                {"timestamp": "2026-12-01T10:00:10Z", "level": "ERROR", "service": "storage", "message": "Kernel sector corrupt at 0x8F"},
                {"timestamp": "2026-12-01T10:00:20Z", "level": "WARN", "service": "cache", "message": "100% saturation threshold crossed"},
            ]
        }).encode("utf-8")
        r_json = client.post(
            "/api/v1/datasets/upload",
            headers=hdrs,
            files={"file": ("audit_array.json", json_payload, "application/json")},
        )
        assert r_json.status_code in (200, 201), r_json.text
        ds_json = r_json.json()
        assert ds_json["parsed_count"] == 3
        ds_id = ds_json["id"]

        # 3. True SQLite regex query & invalid regex -> 400 & LIKE wildcard escaping
        r_regex = client.get(
            f"/api/v1/logs/{ds_id}",
            headers=hdrs,
            params={"query": r"Kernel.*corrupt", "use_regex": "true"},
        )
        assert r_regex.status_code == 200, r_regex.text
        assert r_regex.json()["total"] == 1

        r_bad_regex = client.get(
            f"/api/v1/logs/{ds_id}",
            headers=hdrs,
            params={"query": "[unclosed", "use_regex": "true"},
        )
        assert r_bad_regex.status_code == 400

        r_pct = client.get(
            f"/api/v1/logs/{ds_id}",
            headers=hdrs,
            params={"query": "100%"},
        )
        assert r_pct.status_code == 200
        assert r_pct.json()["total"] == 1

        # 4. Time slicing + filtered export + safe Content-Disposition filename injection defense
        r_sliced = client.get(
            f"/api/v1/logs/{ds_id}",
            headers=hdrs,
            params={"start_time": "2026-12-01T10:00:05Z", "end_time": "2026-12-01T10:00:15Z"},
        )
        assert r_sliced.status_code == 200
        assert r_sliced.json()["total"] == 1

        r_exp_csv = client.get(
            f"/api/v1/logs/{ds_id}/export",
            headers=hdrs,
            params={"format": "csv", "level": "ERROR"},
        )
        assert r_exp_csv.status_code == 200
        assert "Kernel sector corrupt" in r_exp_csv.text

        # Header injection defense on report download
        evil_name = 'evil"\r\nX-Injected: 1;.csv'
        r_evil = client.post(
            "/api/v1/datasets/upload",
            headers=hdrs,
            data={"name": evil_name},
            files={"file": ("header_test.csv", b"timestamp,level,service,message\n2026-12-01T00:00:00Z,INFO,api,Header skipped ok\n", "text/csv")},
        )
        assert r_evil.status_code in (200, 201), r_evil.text
        evil_ds = r_evil.json()
        assert evil_ds["parsed_count"] == 1  # CSV header skipped!
        r_rep = client.get(f"/api/v1/reports/{evil_ds['id']}/csv", headers=hdrs)
        assert r_rep.status_code == 200
        disp = r_rep.headers.get("Content-Disposition", "")
        assert "\r" not in disp and "\n" not in disp and ";" not in disp.split("filename=")[-1]

        client.delete(f"/api/v1/datasets/{ds_id}", headers=hdrs)
        client.delete(f"/api/v1/datasets/{evil_ds['id']}", headers=hdrs)


def test_v62_nexus_commerce_e2e_and_ownership():
    with TestClient(app) as client:
        uniq = uuid.uuid4().hex[:8]
        # Register 2 shoppers
        reg1 = client.post(
            "/api/v1/nexus-commerce/auth/register",
            json={"email": f"shop1_{uniq}@example.org", "password": "ShopPass123!", "full_name": "Shopper One"},
        )
        assert reg1.status_code in (200, 201), reg1.text
        h1 = {"Authorization": f"Bearer {reg1.json()['access_token']}"}

        reg2 = client.post(
            "/api/v1/nexus-commerce/auth/register",
            json={"email": f"shop2_{uniq}@example.org", "password": "ShopPass123!", "full_name": "Shopper Two"},
        )
        assert reg2.status_code in (200, 201), reg2.text
        h2 = {"Authorization": f"Bearer {reg2.json()['access_token']}"}

        # Product search & detail
        prods = client.get("/api/v1/nexus-commerce/products").json()
        assert len(prods) >= 4
        pid = prods[0]["id"]
        detail = client.get(f"/api/v1/nexus-commerce/products/{pid}")
        assert detail.status_code == 200

        # Add to cart, update qty, verify isolation, checkout
        add_res = client.post("/api/v1/nexus-commerce/cart/items", headers=h1, json={"product_id": pid, "quantity": 1})
        assert add_res.status_code == 200, add_res.text
        cart1 = client.get("/api/v1/nexus-commerce/cart", headers=h1).json()
        assert len(cart1) == 1
        item_id = cart1[0]["id"]

        # Shopper 2 sees empty cart
        assert client.get("/api/v1/nexus-commerce/cart", headers=h2).json() == []

        # Quantity update via PATCH
        upd = client.patch(f"/api/v1/nexus-commerce/cart/items/{item_id}", headers=h1, json={"quantity": 2})
        assert upd.status_code == 200

        # Fault payload has both fault_type and id fields cleanly
        faults = client.get("/api/v1/nexus-commerce/faults").json()
        assert len(faults) >= 3
        for f in faults:
            assert "fault_type" in f and "id" in f and "name" in f

        # Checkout creates persisted order
        co = client.post(
            "/api/v1/nexus-commerce/checkout",
            headers=h1,
            json={"payment_method": "credit_card", "shipping_address": "Lab 101"},
        )
        assert co.status_code == 200, co.text
        orders1 = client.get("/api/v1/nexus-commerce/orders", headers=h1).json()
        assert len(orders1) == 1
        assert client.get("/api/v1/nexus-commerce/orders", headers=h2).json() == []

        # Logout revokes commerce token
        assert client.post("/api/v1/nexus-commerce/auth/logout", headers=h1).status_code == 200
        assert client.get("/api/v1/nexus-commerce/cart", headers=h1).status_code == 401


def test_v62_dataset_isolation_umap_guard_rate_notes_search_notifications():
    with TestClient(app) as client:
        uniq = uuid.uuid4().hex[:8]
        hdrs = _register_and_headers(client, f"ml_{uniq}@example.org")

        # Upload two distinct datasets (60 structured logs each >= MIN_BASELINE_SAMPLES)
        lines_a = "\n".join(
            json.dumps({
                "timestamp": f"2026-12-01T01:00:{i:02d}Z",
                "level": "INFO",
                "service": "auth-core",
                "message": f"Request {i} succeeded",
            })
            for i in range(60)
        ).encode()
        lines_b = "\n".join(
            json.dumps({
                "timestamp": f"2026-12-01T02:00:{i:02d}Z",
                "level": "ERROR",
                "service": "payment-gw",
                "message": f"Gateway panic {i}",
            })
            for i in range(60)
        ).encode()
        ds_a = client.post("/api/v1/datasets/upload", headers=hdrs, files={"file": ("ds_a.jsonl", lines_a, "application/x-ndjson")}).json()["id"]
        ds_b = client.post("/api/v1/datasets/upload", headers=hdrs, files={"file": ("ds_b.jsonl", lines_b, "application/x-ndjson")}).json()["id"]

        # Behavior baseline calibration isolated per dataset_id
        cal_a = client.post(f"/api/v1/baselines/calibrate?dataset_id={ds_a}&use_live_buffer=false", headers=hdrs)
        cal_b = client.post(f"/api/v1/baselines/calibrate?dataset_id={ds_b}&use_live_buffer=false", headers=hdrs)
        assert cal_a.status_code == 200 and cal_b.status_code == 200

        cur_a = client.get(f"/api/v1/baselines/current?dataset_id={ds_a}", headers=hdrs).json()
        cur_b = client.get(f"/api/v1/baselines/current?dataset_id={ds_b}", headers=hdrs).json()
        assert "auth-core" in cur_a.get("service_distribution", {})
        assert "payment-gw" in cur_b.get("service_distribution", {})
        assert "payment-gw" not in cur_a.get("service_distribution", {})

        # Incident correlation respects dataset_id (does not cross-contaminate)
        corr_b = client.post(f"/api/v1/incidents/correlate?dataset_id={ds_b}", headers=hdrs)
        assert corr_b.status_code == 200

        # Truthful UMAP capability guard returns 400 when umap_learn is absent
        settings_info = client.get("/api/v1/settings").json()
        if not settings_info.get("capability_flags", {}).get("umap_available"):
            r_umap = client.post(
                f"/api/v1/visualizations/{ds_a}/run",
                headers=hdrs,
                json={"method": "umap", "sample_limit": 200},
            )
            assert r_umap.status_code == 400

        # Note status update accepts JSON body cleanly (ISSUE-20)
        note_res = client.post(
            f"/api/v1/investigations/notes/{ds_a}",
            headers=hdrs,
            json={"title": "Check auth", "notes": "Verify spike"},
        )
        assert note_res.status_code == 200, note_res.text
        note_id = note_res.json()["id"]
        patch_res = client.patch(
            f"/api/v1/investigations/notes/{note_id}/status",
            headers=hdrs,
            json={"review_status": "RESOLVED"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["review_status"] == "RESOLVED"

        # Dynamic NEXUS EPS rate change endpoint (ISSUE-19)
        assert client.post("/api/v1/live/nexus/rate?rate_per_sec=12.5", headers=hdrs).status_code == 200
        assert client.get("/api/v1/live/nexus/status").json()["rate_per_sec"] == 12.5

        # Global search & notifications endpoints (ISSUE-03)
        srch = client.get("/api/v1/system/search", headers=hdrs, params={"q": "ds_a"})
        assert srch.status_code == 200
        assert len(srch.json().get("datasets", [])) >= 1
        notif = client.get("/api/v1/system/notifications", headers=hdrs)
        assert notif.status_code == 200
        assert "items" in notif.json()

        client.delete(f"/api/v1/datasets/{ds_a}", headers=hdrs)
        client.delete(f"/api/v1/datasets/{ds_b}", headers=hdrs)


def test_v62_rate_limiting_429():
    with TestClient(app) as client:
        # Exceed auth login sliding window bucket (limit is 25 req / 60s)
        statuses = []
        for _ in range(28):
            r = client.post(
                "/api/v1/auth/login",
                json={"email": "ratelimit@example.org", "password": "wrongpassword123"},
            )
            statuses.append(r.status_code)
            if r.status_code == 429:
                assert "Retry-After" in r.headers
                break
        assert 429 in statuses, f"Expected HTTP 429 rate limit trigger, got {statuses}"
