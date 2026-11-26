import re
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger("app.services.troubleshooting_service")

# 100% Offline Rule & Signature Knowledge Base for Enterprise Incident Resolution
KNOWLEDGE_BASE = [
    {
        "id": "KB-DB-001",
        "pattern": r"(pool.*exhaust|pool.*timeout|active=100/100|connection.*refused.*5432|waiters)",
        "service": "db-service",
        "title": "Database Connection Pool Starvation & Queue Saturation",
        "root_cause_summary": "Active connection limit reached on PostgreSQL/MySQL pool; client workers blocking on pool lease.",
        "steps": [
            {
                "step": 1,
                "title": "Inspect Active Database Connections",
                "command": "SELECT count(*), state, usename FROM pg_stat_activity GROUP BY state, usename;",
                "expected": "Active connections should be well below max_connections (default pool limit: 100).",
                "action": "Terminate leaked 'idle in transaction' connections: SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle in transaction' AND state_change < now() - INTERVAL '5 minutes';"
            },
            {
                "step": 2,
                "title": "Verify Connection Pooler Configuration",
                "command": "SHOW max_connections; SHOW pool_size;",
                "expected": "PgBouncer or HikariCP pool capacity must match downstream traffic requirements.",
                "action": "Increase HikariCP maximumPoolSize or configure PgBouncer transaction pooling mode."
            },
            {
                "step": 3,
                "title": "Check Long-Running Table Locks",
                "command": "SELECT pid, age(clock_timestamp(), query_start), query FROM pg_stat_activity WHERE query != '<IDLE>' ORDER BY age DESC LIMIT 5;",
                "expected": "No transaction holds exclusive lock for > 30 seconds.",
                "action": "Cancel long-running analytical queries running on OLTP replica."
            }
        ],
        "suggested_mitigation": "Scale database read replicas, activate PgBouncer connection pooling, and set statement_timeout = 3000ms."
    },
    {
        "id": "KB-PAY-002",
        "pattern": r"(payment.*outage|psp.*unreachable|connection.*reset.*peer|pi_.*declined|timeout.*5000ms)",
        "service": "payment-service",
        "title": "Payment Provider Egress Degradation or PSP Timeout",
        "root_cause_summary": "Downstream payment gateway provider (Stripe/Adyen/PayPal) unresponsiveness causing cascade timeouts.",
        "steps": [
            {
                "step": 1,
                "title": "Check Provider Health & Circuit Breaker State",
                "command": "curl -s -o /dev/null -w \"%{http_code}\" https://api.stripe.com/v1/health",
                "expected": "HTTP 200 within 200ms latency.",
                "action": "If provider health is 503, immediately engage secondary failover PSP (Adyen / Checkout.com)."
            },
            {
                "step": 2,
                "title": "Inspect Outbound Network Connectivity & NAT Egress",
                "command": "nslookup api.stripe.com && traceroute -p 443 api.stripe.com",
                "expected": "Zero packet loss and DNS resolution under 15ms.",
                "action": "Verify VPC NAT Gateway connection limits and egress firewall security groups."
            },
            {
                "step": 3,
                "title": "Verify Payment Webhook Ingestion Buffer",
                "command": "GET /api/v1/webhooks/queue/depth",
                "expected": "Pending retry queue depth < 50 items.",
                "action": "Enable exponential backoff retries with jitter for idempotent payment captures."
            }
        ],
        "suggested_mitigation": "Trip circuit breaker to fallback payment provider, enqueue checkout intents into durable replay queue."
    },
    {
        "id": "KB-AUTH-003",
        "pattern": r"(brute.*force|credential.*stuffing|429|rate.*limit|account.*lockout|invalid.*signature|failed.*login)",
        "service": "auth-service",
        "title": "Distributed Credential Stuffing & Auth Flood",
        "root_cause_summary": "High-velocity automated dictionary or credential stuffing attack against login/token endpoints.",
        "steps": [
            {
                "step": 1,
                "title": "Identify Top Malicious Client IP Subnets",
                "command": "grep 'AUTH_INVALID_PASSWORD' /var/log/auth.log | awk '{print $8}' | sort | uniq -c | sort -nr | head -10",
                "expected": "No single IP address generating > 10 failed logins per minute.",
                "action": "Inject identified CIDR blocks into Cloudflare / WAF IP ban rules: iptables -A INPUT -s <IP> -j DROP"
            },
            {
                "step": 2,
                "title": "Enforce Captcha Challenge on Login Endpoints",
                "command": "PATCH /api/v1/security/waf --data '{\"challenge_threshold\": 3}'",
                "expected": "Step-up authentication (Cloudflare Turnstile or reCAPTCHA v3) engaged for suspicious risk scores.",
                "action": "Activate mandatory MFA challenge for flagged accounts."
            },
            {
                "step": 3,
                "title": "Inspect Redis Rate Limiter Bucket Latency",
                "command": "redis-cli --latency -h redis-ratelimit.internal",
                "expected": "Redis response time under 1.5ms.",
                "action": "Verify TokenBucket or LeakyBucket eviction policy in Redis cluster."
            }
        ],
        "suggested_mitigation": "Ban offensive ASN/CIDR prefixes at WAF layer, rotate compromised session tokens, and activate Adaptive Rate Limiting."
    },
    {
        "id": "KB-INV-004",
        "pattern": r"(stock.*reservation|out.*of.*stock|deadlock.*detected.*inventory|sku-)",
        "service": "order-service",
        "title": "High-Concurrency Inventory Race Condition & Lock Contention",
        "root_cause_summary": "Multiple checkout threads attempting concurrent pessimistic update on high-demand SKU inventory.",
        "steps": [
            {
                "step": 1,
                "title": "Inspect Inventory Lock Queues",
                "command": "SELECT relation::regclass, mode, granted, pid FROM pg_locks WHERE NOT granted;",
                "expected": "Zero ungranted lock requests waiting on inventory tables.",
                "action": "Review inventory allocation transaction to ensure consistent lock acquisition ordering."
            },
            {
                "step": 2,
                "title": "Switch to Atomic Decrement Pattern",
                "command": "UPDATE inventory SET stock = stock - :qty WHERE sku = :sku AND stock >= :qty;",
                "expected": "Zero application-level SELECT ... FOR UPDATE deadlocks.",
                "action": "Replace table-level locking with atomic conditional SQL updates."
            }
        ],
        "suggested_mitigation": "Migrate flash-sale stock allocation to Redis atomic DECRBY with asynchronous database synchronization."
    },
    {
        "id": "KB-LAT-005",
        "pattern": r"(latency.*degradation|p99.*exceeded|response_time=[2-9][0-9]{3}|thread.*starvation)",
        "service": "api-gateway",
        "title": "API Gateway Latency Degradation & Thread Starvation",
        "root_cause_summary": "Upstream microservices latency compounding at API gateway layer, causing worker thread pool starvation.",
        "steps": [
            {
                "step": 1,
                "title": "Inspect Ingress P99 Response Latency",
                "command": "curl -s http://localhost:8000/api/v1/live/stats | jq '.events_per_sec, .error_count'",
                "expected": "Average latency < 100ms; P99 < 350ms.",
                "action": "Inspect downstream service response headers for X-Response-Time breakdown."
            },
            {
                "step": 2,
                "title": "Check Container CPU Throttling and Memory Pressure",
                "command": "cat /sys/fs/cgroup/cpu/cpu.stat && free -m",
                "expected": "nr_throttled == 0 and free memory > 20%.",
                "action": "Increase container CPU shares and JVM heap limits."
            }
        ],
        "suggested_mitigation": "Enable response caching for read-heavy routes, set circuit breaker fallback timeouts to 2500ms."
    }
]

DEFAULT_TROUBLESHOOTING = {
    "id": "KB-GEN-000",
    "title": "General Anomaly Investigation Workflow",
    "root_cause_summary": "Unusual error burst or behavioral deviation detected across microservice log streams.",
    "steps": [
        {
            "step": 1,
            "title": "Review Incident Candidate Evidence Logs",
            "command": "Check the 'Why This Incident?' panel for verbatim log extracts and baseline deviation.",
            "expected": "Identifies primary failing service and error pattern.",
            "action": "Isolate the root-cause service from upstream callers."
        },
        {
            "step": 2,
            "title": "Inspect Recent Deployments and Config Changes",
            "command": "git log -n 5 --oneline; kubectl rollout history deployment/<service>",
            "expected": "Verify if recent build or configuration rollouts coincide with anomaly timestamp.",
            "action": "Roll back recent deployment if error spike aligns with release time."
        },
        {
            "step": 3,
            "title": "Verify Closed-Loop Recovery",
            "command": "Monitor live event stream post-mitigation until status changes from 'INCIDENT_CANDIDATE' to 'RECOVERING' -> 'NORMAL'.",
            "expected": "Error rate drops below 1.5% and anomaly score returns to baseline.",
            "action": "Click 'Verify Recovery' to certify platform stabilization."
        }
    ],
    "suggested_mitigation": "Engage service owner, review trace logs, and follow standard SRE runbook procedures."
}

class TroubleshootingService:
    """Offline SRE knowledge base providing deterministic troubleshooting steps for incident candidates."""
    
    @classmethod
    def get_troubleshooting_guide(cls, message_text: str, service: str) -> Dict[str, Any]:
        """Matches incident log signatures against offline SRE knowledge base."""
        combined_text = f"{service} {message_text}".lower()

        for entry in KNOWLEDGE_BASE:
            if re.search(entry["pattern"], combined_text, re.IGNORECASE):
                return {
                    "kb_id": entry["id"],
                    "title": entry["title"],
                    "root_cause_summary": entry["root_cause_summary"],
                    "steps": entry["steps"],
                    "suggested_mitigation": entry["suggested_mitigation"]
                }

        # Fallback to general guidance
        return {
            "kb_id": DEFAULT_TROUBLESHOOTING["id"],
            "title": f"Investigation Guide: {service}",
            "root_cause_summary": DEFAULT_TROUBLESHOOTING["root_cause_summary"],
            "steps": DEFAULT_TROUBLESHOOTING["steps"],
            "suggested_mitigation": DEFAULT_TROUBLESHOOTING["suggested_mitigation"]
        }
