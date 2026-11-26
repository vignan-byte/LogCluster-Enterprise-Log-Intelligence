# LogCluster — Dataset Guide & Synthetic Generators

## 1. Integrated Demonstration Datasets
The platform includes built-in synthetic datasets modeling realistic enterprise behaviors and anomalous events.

### A. Synthetic Authentication Service Logs (`synthetic_auth_service.log`)
- **Format**: Standard Timestamped Log (`YYYY-MM-DD HH:MM:SS.mmm [service] LEVEL [source] Message`).
- **Baseline Behavior**: Normal user logins, token refreshes, session terminations, password expiry notifications.
- **Injected Anomalies**:
  - High-frequency brute-force login attack against `admin_super` from IP `203.0.113.195`.
  - Privilege escalation attempts to `system_admin`.
  - Malformed HMAC signature cryptographic tampering in bearer tokens.

### B. Synthetic E-Commerce Microservices (`synthetic_ecommerce_api.jsonl`)
- **Format**: JSON Lines / NDJSON structured logs with fields `timestamp`, `level`, `service`, `source`, `message`, `trace_id`, `duration_ms`.
- **Baseline Behavior**: Orders placed, cart modifications, inventory stock checks, payment authorizations.
- **Injected Anomalies**:
  - `ConnectionPoolTimeout`: Database connection pool exhaustion (50/50 connections saturated).
  - External payment gateway read timeouts (`api.stripe.com:443`).
  - JVM garbage collection overhead limit exceeded (98.4% time in full GC).

### C. Synthetic Nginx Access Logs (`synthetic_nginx_access.log`)
- **Format**: Apache/Nginx Combined Log Format.
- **Baseline Behavior**: Static asset fetches (CSS, JS), API requests (products, cart, healthz).
- **Injected Anomalies**:
  - Directory path traversal attacks (`/../../../../etc/passwd` using sqlmap user-agent).
  - SQL injection probes (`/api/v1/products?cat=' OR 1=1--`).
  - Upstream 502 Bad Gateway sudden failures.

---

## 2. Ingesting Custom Datasets
Users can upload their own log files via the Dataset Management interface:
- **Maximum File Size**: 50 MB (configurable via `.env`).
- **Supported File Extensions**: `.log`, `.txt`, `.json`, `.jsonl`, `.csv`.
- **Auto-Detection**: The backend inspects sample records and automatically selects the optimal parser with confidence scoring.
- **Storage Safety**: Files are saved with unique UUID names in `data/raw/` to protect against path traversal and file inclusion vulnerabilities.
