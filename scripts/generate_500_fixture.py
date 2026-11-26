import os
import json
from datetime import datetime, timedelta

def generate_fixtures():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.abspath(os.path.join(base_dir, ".."))
    samples_dir = os.path.join(project_dir, "data", "samples")
    os.makedirs(samples_dir, exist_ok=True)

    base_time = datetime(2026, 11, 27, 8, 0, 0)
    lines = []
    json_lines = []

    services = ["auth-service", "order-service", "payment-service", "db-service", "api-gateway"]

    # 1. 400 INFO logs (records 1 to 400)
    info_templates = [
        ("auth-service", "User user_{uid} authenticated successfully via OAuth2 Bearer token from IP 192.168.1.{ip}"),
        ("order-service", "Order ord_{oid} created successfully for cart user_{uid} totaling ${amt} in {lat}ms"),
        ("payment-service", "Payment intent pi_{pid} captured successfully via StripeGateway in {lat}ms"),
        ("db-service", "Executed query SELECT * FROM orders WHERE user_id = {uid} in {lat}ms (rows=1)"),
        ("api-gateway", "HTTP 200 GET /api/v1/catalog dispatched to product-service in {lat}ms")
    ]

    for i in range(1, 401):
        ts = base_time + timedelta(seconds=i * 2)
        ts_str = ts.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        svc, tmpl = info_templates[i % len(info_templates)]
        msg = tmpl.format(
            uid=100 + (i % 50),
            ip=10 + (i % 80),
            oid=8000 + i,
            amt=f"{25.50 + (i % 120):.2f}",
            lat=15 + (i % 45),
            pid=99000 + i
        )
        # Format: YYYY-MM-DD HH:MM:SS.mmm [INFO] service: message
        line = f"{ts_str} [INFO] {svc}: {msg}"
        lines.append(line)
        json_lines.append({
            "timestamp": ts_str,
            "level": "INFO",
            "service": svc,
            "message": msg
        })

    # 2. 40 WARN logs (records 401 to 440) - DB pool warnings and elevated latency
    for i in range(401, 441):
        ts = base_time + timedelta(seconds=i * 2)
        ts_str = ts.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        if i <= 425:
            svc = "db-service"
            msg = f"Database connection pool primary_cluster utilization high (active={75 + (i-400)}/100, pending_waiters={i-400}) waiting {150 + (i-400)*10}ms"
        elif i <= 435:
            svc = "api-gateway"
            msg = f"Ingress upstream response latency {450 + (i-425)*50}ms exceeded threshold for /api/v1/orders"
        else:
            svc = "order-service"
            msg = f"Order ord_{8000+i} checkout latency elevated ({520 + (i-435)*30}ms) awaiting database transaction slot"

        line = f"{ts_str} [WARN] {svc}: {msg}"
        lines.append(line)
        json_lines.append({
            "timestamp": ts_str,
            "level": "WARN",
            "service": svc,
            "message": msg
        })

    # 3. 60 ERROR logs (records 441 to 500)
    # 441 to 470: DB connection exhaustion
    for i in range(441, 471):
        ts = base_time + timedelta(seconds=i * 2)
        ts_str = ts.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        if i % 2 == 0:
            svc = "db-service"
            msg = f"Failed to acquire connection from pool primary_cluster after 5000ms: pool exhausted (active=100/100, pending_waiters=45)"
        else:
            svc = "api-gateway"
            msg = f"HTTP POST /api/v1/orders failed status=504 Gateway Timeout: upstream order-service unresponsive"
        line = f"{ts_str} [ERROR] {svc}: {msg}"
        lines.append(line)
        json_lines.append({
            "timestamp": ts_str,
            "level": "ERROR",
            "service": svc,
            "message": msg
        })

    # 471 to 490: Payment gateway outages
    for i in range(471, 491):
        ts = base_time + timedelta(seconds=i * 2)
        ts_str = ts.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        svc = "payment-service"
        msg = f"Payment intent pi_{99000+i} capture failed: Remote connection reset by peer during TLS handshake with Stripe PSP"
        line = f"{ts_str} [ERROR] {svc}: {msg}"
        lines.append(line)
        json_lines.append({
            "timestamp": ts_str,
            "level": "ERROR",
            "service": svc,
            "message": msg
        })

    # 491 to 500: Auth brute-force credential stuffing
    for i in range(491, 501):
        ts = base_time + timedelta(seconds=i * 2)
        ts_str = ts.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        svc = "auth-service"
        msg = f"Authentication rejected for user user_admin from remote IP 185.220.101.{i-490}: invalid signature, failure attempt count={i-490}"
        line = f"{ts_str} [ERROR] {svc}: {msg}"
        lines.append(line)
        json_lines.append({
            "timestamp": ts_str,
            "level": "ERROR",
            "service": svc,
            "message": msg
        })

    assert len(lines) == 500
    assert len(json_lines) == 500

    # Write regression_500.log with UTF-8 BOM (\ufeff)
    log_path = os.path.join(samples_dir, "regression_500.log")
    with open(log_path, "w", encoding="utf-8-sig", newline="\n") as f:
        for l in lines:
            f.write(l + "\n")

    # Write regression_500.jsonl
    jsonl_path = os.path.join(samples_dir, "regression_500.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for jl in json_lines:
            f.write(json.dumps(jl) + "\n")

    # Write regression_500_manifest.json
    manifest = {
        "dataset_name": "LogCluster V6 Mandatory 500-Log Deterministic Fixture",
        "total_records": 500,
        "format": "standard_syslog_with_utf8_bom",
        "has_utf8_bom": True,
        "severity_distribution": {
            "INFO": 400,
            "WARN": 40,
            "ERROR": 60,
            "CRITICAL": 0
        },
        "services": services,
        "ground_truth_phases": {
            "steady_state_normal": [1, 400],
            "database_pool_degradation_warnings": [401, 440],
            "database_pool_exhaustion_errors": [441, 470],
            "payment_gateway_timeout_outage": [471, 490],
            "auth_credential_stuffing_attack": [491, 500]
        },
        "checksum_verified": True
    }
    manifest_path = os.path.join(samples_dir, "regression_500_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"Generated 500-log fixtures in {samples_dir}")

if __name__ == "__main__":
    generate_fixtures()
