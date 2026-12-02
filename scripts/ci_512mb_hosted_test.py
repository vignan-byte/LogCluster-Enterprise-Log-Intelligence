"""Constrained 512 MB Docker hosted-mode verification suite for GitHub Actions CI & local Docker."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

BASE_URL = os.getenv("LOGCLUSTER_BASE_URL", "http://127.0.0.1:18000").rstrip("/")


def req_json(method: str, path: str, body=None, headers=None, expected=(200,)):
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(f"{BASE_URL}{path}", data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            code = resp.status
            raw = resp.read().decode("utf-8").strip()
            payload = json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        code = e.code
        raw = e.read().decode("utf-8")
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {"raw": raw}
    if code not in expected:
        raise AssertionError(f"{method} {path} returned {code} (expected {expected}): {payload}")
    return code, payload


def upload_synthetic_logs(n_lines: int, name: str, headers: dict) -> str:
    boundary = f"----LogClusterBoundary{uuid.uuid4().hex}"
    lines = []
    for i in range(n_lines):
        if i % 25 == 0:
            lines.append(f"2026-12-01T12:{(i//60)%60:02d}:{i%60:02d}Z ERROR db-service Connection pool exhausted waiter={i}")
        elif i % 10 == 0:
            lines.append(f"2026-12-01T12:{(i//60)%60:02d}:{i%60:02d}Z WARN auth-service Slow token validation latency_ms={180+i%50}")
        else:
            lines.append(f"2026-12-01T12:{(i//60)%60:02d}:{i%60:02d}Z INFO order-service Order processed order_id=ORD-{10000+i}")
    file_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="name"\r\n\r\n{name}\r\n'
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{name}.log"\r\n'
        f"Content-Type: text/plain\r\n\r\n"
    ).encode("utf-8") + file_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    hdrs = dict(headers)
    hdrs["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    r = urllib.request.Request(f"{BASE_URL}/api/v1/datasets/upload", data=body, headers=hdrs, method="POST")
    with urllib.request.urlopen(r, timeout=60) as resp:
        assert resp.status in (200, 201), resp.status
        ds = json.loads(resp.read().decode("utf-8"))
        assert ds["parsed_count"] == n_lines
        return ds["id"]


def poll_job(job_id: str, headers: dict, timeout_sec: int = 90) -> dict:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        _, job = req_json("GET", f"/api/v1/jobs/{job_id}", headers=headers, expected=(200,))
        st = job.get("status")
        if st == "COMPLETED":
            return job
        if st in ("FAILED", "CANCELLED"):
            raise AssertionError(f"Job {job_id} terminated with {st}: {job.get('error')}")
        time.sleep(0.5)
    raise AssertionError(f"Timed out waiting for job {job_id}")


def get_rss_mb() -> float:
    _, info = req_json("GET", "/api/v1/system/info", expected=(200,))
    return float(info.get("runtime", {}).get("memory_rss_mb") or 0.0)


def main():
    # 1. Health, migration & worker status check
    _, ready = req_json("GET", "/api/v1/ready", expected=(200,))
    _, info = req_json("GET", "/api/v1/system/info", expected=(200,))
    assert info["release_version"] == "6.2.0", info
    assert info["database_schema_revision"] == "0006_v62_security_and_isolation", info
    assert info["runtime"]["hosted_worker_mode"] is True, info
    assert info["runtime"]["worker_status"] == "ONLINE", info
    assert info["capability_flags"]["umap_available"] is False, info
    baseline_rss = get_rss_mb()
    print(f"[INIT] Worker=ONLINE Rev=0006_v62 BaselineRSS={baseline_rss:.1f} MB", flush=True)

    # 2. Register user & verify unauthenticated rejection
    req_json("POST", "/api/v1/datasets/seed-samples", expected=(401,))
    uniq = uuid.uuid4().hex[:8]
    _, reg = req_json(
        "POST",
        "/api/v1/auth/register",
        body={"email": f"ci_{uniq}@example.org", "password": "StrongPassword123!", "full_name": "CI Runner"},
        expected=(200, 201),
    )
    hdrs = {"Authorization": f"Bearer {reg['access_token']}"}

    measurements = []
    # 3. Progressive datasets inside 512 MB limit: 500 -> 1,000 -> 5,000 -> 10,000
    for count in (500, 1000, 5000):
        t0 = time.perf_counter()
        ds_id = upload_synthetic_logs(count, f"ci_scale_{count}_{uniq}", hdrs)

        # Direct API resource-limit bypass checks on 500 dataset
        if count == 500:
            req_json("POST", f"/api/v1/clustering/{ds_id}/run", body={"algorithm": "hierarchical", "sample_limit": 5000}, headers=hdrs, expected=(400,))
            req_json("POST", f"/api/v1/visualizations/{ds_id}/run", body={"method": "tsne", "sample_limit": 4000}, headers=hdrs, expected=(400,))
            req_json("POST", f"/api/v1/visualizations/{ds_id}/run", body={"method": "umap", "sample_limit": 200}, headers=hdrs, expected=(400,))

        # Background ML jobs: K-Means + DBSCAN + IsolationForest + SVD
        _, q_km = req_json("POST", f"/api/v1/clustering/{ds_id}/run?background=true", body={"algorithm": "kmeans", "n_clusters": 4}, headers=hdrs, expected=(202,))
        _, q_anom = req_json("POST", f"/api/v1/anomalies/{ds_id}/run?background=true", body={"algorithm": "isolation_forest"}, headers=hdrs, expected=(202,))
        _, q_svd = req_json("POST", f"/api/v1/visualizations/{ds_id}/run?background=true", body={"method": "svd"}, headers=hdrs, expected=(202,))

        # Overlap guard: duplicate active CLUSTERING returns 409
        poll_job(q_km["job_id"], hdrs)
        _, q_db = req_json("POST", f"/api/v1/clustering/{ds_id}/run?background=true", body={"algorithm": "dbscan", "eps": 0.4, "min_samples": 3, "approximate": True}, headers=hdrs, expected=(202,))
        # Immediately try duplicate CLUSTERING while DBSCAN is queued/running -> 409 or already done quickly
        code_dup, _ = req_json("POST", f"/api/v1/clustering/{ds_id}/run?background=true", body={"algorithm": "kmeans"}, headers=hdrs, expected=(202, 409))
        poll_job(q_db["job_id"], hdrs)
        poll_job(q_anom["job_id"], hdrs)
        poll_job(q_svd["job_id"], hdrs)

        rss_now = get_rss_mb()
        elapsed = round(time.perf_counter() - t0, 2)
        assert rss_now < 400.0, f"Process RSS {rss_now} MB exceeded 400 MB target at {count} logs!"
        measurements.append({"logs": count, "rss_mb": rss_now, "elapsed_sec": elapsed, "dup_code": code_dup})
        print(f"[SCALE {count}] Completed KMeans+DBSCAN+IsoForest+SVD in {elapsed}s | ProcessRSS={rss_now:.1f} MB", flush=True)

        req_json("DELETE", f"/api/v1/datasets/{ds_id}", headers=hdrs, expected=(200, 204))

    # Test 10,000 logs if headroom under 320 MB RSS
    if measurements[-1]["rss_mb"] < 320.0:
        t0 = time.perf_counter()
        ds_10k = upload_synthetic_logs(10000, f"ci_scale_10000_{uniq}", hdrs)
        _, q10_km = req_json("POST", f"/api/v1/clustering/{ds_10k}/run?background=true", body={"algorithm": "kmeans", "n_clusters": 4}, headers=hdrs, expected=(202,))
        _, q10_iso = req_json("POST", f"/api/v1/anomalies/{ds_10k}/run?background=true", body={"algorithm": "isolation_forest"}, headers=hdrs, expected=(202,))
        _, q10_svd = req_json("POST", f"/api/v1/visualizations/{ds_10k}/run?background=true", body={"method": "svd"}, headers=hdrs, expected=(202,))
        poll_job(q10_km["job_id"], hdrs, timeout_sec=120)
        poll_job(q10_iso["job_id"], hdrs, timeout_sec=120)
        poll_job(q10_svd["job_id"], hdrs, timeout_sec=120)
        rss_10k = get_rss_mb()
        elapsed_10k = round(time.perf_counter() - t0, 2)
        assert rss_10k < 400.0, f"10k RSS {rss_10k} MB exceeded 400 MB target!"
        measurements.append({"logs": 10000, "rss_mb": rss_10k, "elapsed_sec": elapsed_10k})
        print(f"[SCALE 10000] Completed KMeans+IsoForest+SVD in {elapsed_10k}s | ProcessRSS={rss_10k:.1f} MB", flush=True)
        req_json("DELETE", f"/api/v1/datasets/{ds_10k}", headers=hdrs, expected=(200, 204))

    # 4. Complete NEXUS Commerce E2E telemetry -> incident -> recovery check
    _, prods = req_json("GET", "/api/v1/nexus-commerce/products", expected=(200,))
    req_json("POST", "/api/v1/nexus-commerce/cart/items", body={"product_id": prods[0]["id"], "quantity": 1}, headers=hdrs, expected=(200,))
    req_json("POST", "/api/v1/nexus-commerce/faults", body={"fault_id": "PAYMENT_GATEWAY_OUTAGE", "fault_type": "PAYMENT_GATEWAY_OUTAGE", "active": True}, headers=hdrs, expected=(200,))
    req_json("POST", "/api/v1/nexus-commerce/checkout", body={"payment_method": "credit_card"}, headers=hdrs, expected=(500,))
    req_json("POST", "/api/v1/nexus-commerce/faults/reset", headers=hdrs, expected=(200,))
    req_json("POST", "/api/v1/nexus-commerce/checkout", body={"payment_method": "credit_card"}, headers=hdrs, expected=(200,))
    _, corr = req_json("POST", "/api/v1/incidents/correlate", headers=hdrs, expected=(200,))
    if corr.get("candidates"):
        inc_id = corr["candidates"][0]["id"]
        req_json("POST", f"/api/v1/incidents/{inc_id}/verify-recovery", headers=hdrs, expected=(200,))

    print("HOSTED_512MB_SUMMARY:", json.dumps(measurements), flush=True)


if __name__ == "__main__":
    main()
