"""
LogCluster V6.0 — Automated Tests for System Info, NEXUS Commerce & External Ingestion
Phase 9, Phase 10, Phase 34 Compliance.
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.live_ingest_service import LiveIngestService

client = TestClient(app)


def test_system_info_version_synchronization():
    """Phase 34.4: Verifies the runtime release manifest and system handshake."""
    res = client.get("/api/v1/system/info")
    assert res.status_code == 200
    data = res.json()
    assert data["application_name"] == "LogCluster"
    assert data["release_version"] == "6.2.0"
    assert data["backend_version"] == "6.2.0"
    assert data["frontend_version"] == "6.2.0"
    assert data["database_schema_revision"] == "0006_v62_security_and_isolation"
    assert data["build_id"].startswith("LC-V6")
    assert "unsupervised_clustering" in data["supported_capabilities"]
    assert "nexus_commerce_storefront" in data["supported_capabilities"]
    assert data["runtime"]["database_connected"] is True


def test_system_diagnostics_probe():
    """Phase 34.9: Verifies the on-demand system diagnostic probe."""
    res = client.post("/api/v1/system/diagnostics/run")
    assert res.status_code == 200
    data = res.json()
    assert data["overall_status"] in ["HEALTHY", "DEGRADED"]
    assert data["release_version"] == "6.2.0"
    assert data["checks_total"] >= 4
    subsystems = [c["subsystem"] for c in data["diagnostics"]]
    assert "Database Storage" in subsystems
    assert "Machine Learning" in subsystems


def test_nexus_commerce_lifecycle_and_faults():
    """Phase 9: Tests products catalog, authentication, cart, checkout, and controlled faults."""
    # 1. Product Catalog
    prod_res = client.get("/api/v1/nexus-commerce/products")
    assert prod_res.status_code == 200
    products = prod_res.json()
    assert len(products) >= 6
    p_id = products[0]["id"]

    # 2. Login
    login_res = client.post("/api/v1/nexus-commerce/auth/login", json={
        "email": "demo@nexus.local",
        "password": "DemoPass123!"
    })
    assert login_res.status_code == 200
    assert login_res.json()["authenticated"] is True
    token = login_res.json()["token"]
    user_id = login_res.json()["user"]["id"]
    auth_hdrs = {"Authorization": f"Bearer {token}"}

    # 3. Add to Cart
    add_res = client.post("/api/v1/nexus-commerce/cart/add", json={
        "user_id": user_id,
        "product_id": p_id,
        "quantity": 2
    }, headers=auth_hdrs)
    assert add_res.status_code == 200

    # 4. Read Cart
    cart_res = client.get(f"/api/v1/nexus-commerce/cart?user_id={user_id}", headers=auth_hdrs)
    assert cart_res.status_code == 200
    cart_items = cart_res.json()
    assert len(cart_items) >= 1

    # 5. Reset faults to ensure clean state
    client.post("/api/v1/nexus-commerce/faults/reset", headers=auth_hdrs)

    # 6. Nominal Checkout
    co_res = client.post("/api/v1/nexus-commerce/checkout", json={
        "user_id": user_id,
        "shipping_address": "Test DC, US-East"
    }, headers=auth_hdrs)
    assert co_res.status_code == 200
    assert co_res.json()["status"] == "CONFIRMED"

    # 7. Add item again and inject DATABASE_CONNECTION_POOL_EXHAUSTION
    client.post("/api/v1/nexus-commerce/cart/add", json={"user_id": user_id, "product_id": p_id, "quantity": 1}, headers=auth_hdrs)
    client.post("/api/v1/nexus-commerce/faults/inject", json={
        "fault_id": "DATABASE_CONNECTION_POOL_EXHAUSTION",
        "active": True
    }, headers=auth_hdrs)

    # 8. Checkout must fail with DB pool exhaustion
    fault_co_res = client.post("/api/v1/nexus-commerce/checkout", json={"user_id": user_id}, headers=auth_hdrs)
    assert fault_co_res.status_code == 500
    assert "Database Connection Pool Exhausted" in fault_co_res.json()["detail"]

    # 9. Reset faults
    client.post("/api/v1/nexus-commerce/faults/reset", headers=auth_hdrs)


def test_external_log_ingestion():
    """Phase 10: Tests single and batch external HTTP log ingestion."""
    key_hdrs = {"X-API-Key": "test-ingest-key-v62"}
    # Single Event Ingestion
    res1 = client.post("/api/v1/ingest/logs", json={
        "service": "billing-service",
        "level": "INFO",
        "message": "Invoice #9921 generated for enterprise tenant",
        "metadata": {"tenant_id": "ten_88"}
    }, headers=key_hdrs)
    assert res1.status_code == 200
    assert res1.json()["status"] == "ACCEPTED"
    assert res1.json()["service"] == "billing-service"

    # Batch Event Ingestion
    res2 = client.post("/api/v1/ingest/logs/batch", json={
        "events": [
            {"service": "auth-service", "level": "INFO", "message": "SSO ticket issued"},
            {"service": "payment-service", "level": "WARN", "message": "PSP retry 1/3"},
            {"service": "db-service", "level": "ERROR", "message": "Lock wait timeout"}
        ]
    }, headers=key_hdrs)
    assert res2.status_code == 200
    assert res2.json()["count"] == 3
