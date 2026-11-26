# LogCluster V6.0 — External Application Integration Guide

LogCluster V6.0 provides an open, standard HTTP log ingestion interface under `/api/v1/ingest/logs`. Any third-party application, microservice, serverless function, or shell script can push operational telemetry directly into LogCluster without external cloud dependencies.

---

## 1. REST Ingestion Endpoints

### Single Log Event Ingestion
- **Method:** `POST`
- **URL:** `http://localhost:8000/api/v1/ingest/logs`
- **Headers:** `Content-Type: application/json`
- **Payload Schema:**
```json
{
  "timestamp": "2026-11-27T02:30:15.123Z",
  "service": "billing-service",
  "level": "INFO",
  "message": "Invoice #1042 generated successfully for customer 482",
  "source": "billing-worker-01",
  "request_id": "req-98234-ab",
  "metadata": {
    "customer_id": "cust_482",
    "amount": 149.00
  }
}
```

### Batch Ingestion (Up to 500 events)
- **Method:** `POST`
- **URL:** `http://localhost:8000/api/v1/ingest/logs/batch`
- **Headers:** `Content-Type: application/json`
- **Payload Schema:**
```json
{
  "events": [
    {
      "service": "auth-service",
      "level": "INFO",
      "message": "Token verified for user_99"
    },
    {
      "service": "order-service",
      "level": "ERROR",
      "message": "Cart checkout failed: inventory lock contention"
    }
  ]
}
```

---

## 2. Integration Examples

### Python Standard Library (`logging`)
```python
import logging
from scripts.logcluster_logger import LogClusterHTTPHandler

logger = logging.getLogger("MyMicroservice")
logger.setLevel(logging.INFO)

# Attach handler
handler = LogClusterHTTPHandler(
    endpoint_url="http://localhost:8000/api/v1/ingest/logs",
    service="payment-service"
)
logger.addHandler(handler)

logger.info("Payment PSP gateway session initialized")
logger.error("PSP payment charge timeout (504 Gateway Timeout)")
```

### cURL (Shell / Bash / CI-CD)
```bash
curl -X POST http://localhost:8000/api/v1/ingest/logs \
  -H "Content-Type: application/json" \
  -d '{
    "service": "ci-deploy-pipeline",
    "level": "WARN",
    "message": "Container deployment retry 2/3 for image sha256:7bf8...",
    "source": "github-actions"
  }'
```

### Node.js (Fetch / Axios)
```javascript
await fetch("http://localhost:8000/api/v1/ingest/logs", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    service: "frontend-ssr",
    level: "INFO",
    message: "Server-side rendering completed in 42ms for route /catalog"
  })
});
```

---

## 3. Real-Time Pipeline Processing

When an event arrives at `/api/v1/ingest/logs`:
1. **Timestamp Normalization:** Handles ISO8601, RFC3339, or epoch timestamps. Defaults to current UTC time if omitted.
2. **Severity Normalization:** Automatically maps common severity representations (`ERR` -> `ERROR`, `WARNING` -> `WARN`, `CRIT` -> `CRITICAL`).
3. **Service Extraction:** Preserves structured service attributes, or extracts them from message prefixes (`[billing-service]` or `billing-service:`).
4. **Live Ingest Ring Buffer:** Pushes the normalized record into the in-memory ring buffer (up to 1,000 recent events).
5. **Real-Time Detection:** Evaluates the new record against active behavioral baselines and triggers incident candidate correlation if an error cluster emerges.
