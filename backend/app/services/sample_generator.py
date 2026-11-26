import os
import json
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any

def generate_synthetic_auth_logs(count: int = 1200) -> str:
    """
    Generates synthetic authentication service logs with standard formatting,
    including authentic normal operations and anomalous brute-force/privilege escalation patterns.
    """
    random.seed(42)
    lines = []
    base_time = datetime(2026, 11, 20, 8, 0, 0)
    
    users = [f"user_{i:04d}" for i in range(1, 40)]
    internal_ips = [f"10.0.1.{i}" for i in range(10, 50)]
    external_ips = [f"198.51.100.{i}" for i in range(1, 15)]
    
    # 95% normal operations
    normal_templates = [
        ("INFO", "User {user} successfully authenticated via password from {ip}"),
        ("INFO", "OAuth token refreshed for user {user} [client_id=web-app-client]"),
        ("INFO", "Session initiated for user {user} from {ip} with TTL 3600s"),
        ("INFO", "MFA challenge verified for user {user} via TOTP"),
        ("DEBUG", "Validating JWT signature for session {session_id}"),
        ("INFO", "User {user} logged out cleanly from session {session_id}"),
        ("WARN", "Password expiry notice issued for user {user} (expires in 5 days)")
    ]
    
    curr_time = base_time
    for i in range(count):
        curr_time += timedelta(milliseconds=random.randint(200, 3500))
        ts_str = curr_time.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        
        # Inject anomalous patterns deterministically around 10:15 - 10:30
        if 850 <= i <= 910:
            # Brute-force burst anomaly
            target_user = "admin_super"
            attacker_ip = "203.0.113.195"
            line = f"{ts_str} [auth-service] ERROR [security] Failed authentication for {target_user} from {attacker_ip}: invalid credentials (attempt {i - 849})"
        elif i in [112, 450, 780]:
            # Unusual privilege escalation anomaly
            line = f"{ts_str} [auth-service] CRITICAL [security] Unauthorized permission escalation attempt: user user_0019 attempted role change to system_admin from 10.0.1.99"
        elif i == 650:
            # Cryptographic token tampering anomaly
            line = f"{ts_str} [auth-service] ERROR [crypto] Malformed HMAC signature detected in bearer token from 198.51.100.9 (possible token forgery)"
        else:
            lvl, tpl = random.choice(normal_templates)
            user = random.choice(users)
            ip = random.choice(internal_ips if random.random() > 0.3 else external_ips)
            sess = f"sess_{random.randint(10000, 99999)}"
            msg = tpl.format(user=user, ip=ip, session_id=sess)
            line = f"{ts_str} [auth-service] {lvl} [core] {msg}"
            
        lines.append(line)
        
    return "\n".join(lines)

def generate_synthetic_ecommerce_json(count: int = 1000) -> str:
    """
    Generates synthetic e-commerce microservices JSON lines log data.
    """
    random.seed(42)
    records = []
    base_time = datetime(2026, 11, 21, 14, 0, 0)
    
    services = ["checkout-svc", "cart-svc", "inventory-svc", "payment-svc"]
    items = [f"SKU-{random.randint(1000, 9999)}" for _ in range(25)]
    
    curr_time = base_time
    for i in range(count):
        curr_time += timedelta(milliseconds=random.randint(100, 2000))
        ts_str = curr_time.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        
        # Injected anomalies
        if 700 <= i <= 730:
            # Database connection pool exhaustion anomaly
            rec = {
                "timestamp": ts_str,
                "level": "CRITICAL",
                "service": "checkout-svc",
                "source": "db_pool",
                "message": f"ConnectionPoolTimeout: Database pool exhausted (50/50 connections active) after 5000ms wait",
                "trace_id": f"trace-{random.randint(100000, 999999)}",
                "duration_ms": 5004
            }
        elif i in [250, 480]:
            # Payment gateway timeout
            rec = {
                "timestamp": ts_str,
                "level": "ERROR",
                "service": "payment-svc",
                "source": "gateway",
                "message": "PaymentGatewayException: Read timed out connecting to external processor api.stripe.com:443",
                "trace_id": f"trace-{random.randint(100000, 999999)}",
                "duration_ms": 12000
            }
        elif i == 890:
            # Memory allocation spike
            rec = {
                "timestamp": ts_str,
                "level": "WARN",
                "service": "inventory-svc",
                "source": "jvm",
                "message": "HighGCUsage: Garbage collector overhead limit exceeded (98.4% time spent in full GC)",
                "trace_id": f"trace-{random.randint(100000, 999999)}",
                "duration_ms": 3200
            }
        else:
            svc = random.choice(services)
            if svc == "checkout-svc":
                msg = f"Order #{random.randint(50000, 99999)} placed successfully with total ${random.randint(20, 450)}.00"
                lvl = "INFO"
            elif svc == "cart-svc":
                msg = f"Item {random.choice(items)} added to cart session #{random.randint(1000, 9999)}"
                lvl = "DEBUG" if random.random() > 0.4 else "INFO"
            elif svc == "inventory-svc":
                msg = f"Stock level verified for product {random.choice(items)} (quantity={random.randint(5, 120)})"
                lvl = "INFO"
            else:
                msg = f"Payment authorization approved for transaction txn_{random.randint(100000, 999999)}"
                lvl = "INFO"
                
            rec = {
                "timestamp": ts_str,
                "level": lvl,
                "service": svc,
                "source": "app",
                "message": msg,
                "trace_id": f"trace-{random.randint(100000, 999999)}",
                "duration_ms": random.randint(12, 180)
            }
        records.append(json.dumps(rec))
        
    return "\n".join(records)

def generate_synthetic_nginx_access(count: int = 1500) -> str:
    """
    Generates synthetic Nginx combined log format access logs.
    """
    random.seed(42)
    lines = []
    base_time = datetime(2026, 11, 22, 12, 0, 0)
    
    endpoints = [
        ("GET", "/api/v1/products", 200, 1420),
        ("GET", "/api/v1/cart", 200, 520),
        ("POST", "/api/v1/cart/items", 201, 310),
        ("GET", "/static/css/main.css", 200, 24800),
        ("GET", "/static/js/bundle.js", 200, 184500),
        ("GET", "/healthz", 200, 15),
        ("GET", "/api/v1/user/profile", 200, 780),
        ("GET", "/favicon.ico", 404, 162)
    ]
    
    curr_time = base_time
    for i in range(count):
        curr_time += timedelta(milliseconds=random.randint(50, 1500))
        ts_str = curr_time.strftime("%d/%b/%Y:%H:%M:%S +0000")
        
        if 920 <= i <= 940:
            # Path traversal and injection attacks anomaly
            ip = "192.0.2.144"
            if i % 2 == 0:
                line = f'{ip} - - [{ts_str}] "GET /../../../../etc/passwd HTTP/1.1" 403 285 "-" "sqlmap/1.6#stable"'
            else:
                line = f'{ip} - - [{ts_str}] "GET /api/v1/products?cat=\' OR 1=1-- HTTP/1.1" 400 320 "-" "python-requests/2.28.1"'
        elif 1200 <= i <= 1225:
            # 502 Bad Gateway sudden upstream failure
            ip = f"198.51.100.{random.randint(10, 80)}"
            line = f'{ip} - - [{ts_str}] "POST /api/v1/checkout HTTP/1.1" 502 584 "https://example.com/checkout" "Mozilla/5.0"'
        else:
            method, path, status, size = random.choice(endpoints)
            ip = f"198.51.100.{random.randint(1, 99)}"
            line = f'{ip} - - [{ts_str}] "{method} {path} HTTP/1.1" {status} {size} "https://example.com/" "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"'
            
        lines.append(line)
        
    return "\n".join(lines)
