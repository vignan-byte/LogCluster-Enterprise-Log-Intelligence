"""
LogCluster V6.0 — Enterprise Cluster Namer
Generates descriptive, meaningful cluster labels based on representative templates,
top TF-IDF feature tokens, dominant services, and operational severity.
"""
from typing import List, Optional


def generate_descriptive_cluster_name(
    cluster_id: int,
    dominant_service: str,
    top_terms: List[str],
    representative_template: str,
    dominant_level: str = "INFO"
) -> str:
    """
    Synthesizes a descriptive name for a discovered log cluster.
    Avoids generic labels like 'Cluster 0 (app)' by analyzing domain keywords.
    """
    svc = (dominant_service or "unknown").strip().lower()
    if svc in ["app", "service", "unknown", "raw"]:
        svc_clean = ""
    else:
        svc_clean = dominant_service.replace("-", " ").replace("_", " ").title()

    text_corpus = (
        (representative_template or "") + " " +
        " ".join(top_terms or []) + " " +
        svc
    ).lower()

    is_error = dominant_level.upper() in ["ERROR", "CRITICAL", "FATAL", "WARN"]

    # Pattern heuristics
    if any(k in text_corpus for k in ["auth", "login", "jwt", "token", "password", "credential", "session", "unauthorized", "forbidden"]):
        topic = "Authentication Failures" if is_error else "Authentication Operations"
    elif any(k in text_corpus for k in ["payment", "psp", "stripe", "charge", "refund", "credit", "card", "transaction", "checkout"]):
        topic = "Payment Gateway Outages" if is_error else "Payment Processing"
    elif any(k in text_corpus for k in ["db", "database", "sql", "pool", "connection", "postgres", "mysql", "sqlite", "query", "deadlock"]):
        topic = "Database Connection Failures" if is_error else "Database Query Activity"
    elif any(k in text_corpus for k in ["order", "cart", "inventory", "item", "stock", "checkout", "catalog", "product"]):
        topic = "Order & Inventory Contention" if is_error else "Order Processing & Cart"
    elif any(k in text_corpus for k in ["gateway", "ingress", "route", "http", "get", "post", "latency", "timeout", "proxy", "request"]):
        topic = "API Gateway Latency & Timeouts" if is_error else "API Gateway Ingress Traffic"
    elif any(k in text_corpus for k in ["memory", "cpu", "heap", "disk", "oom", "leak", "gc", "garbage"]):
        topic = "System Resource & Memory Exhaustion" if is_error else "System Resource Telemetry"
    elif any(k in text_corpus for k in ["security", "attack", "brute", "ddos", "rate", "limit", "block"]):
        topic = "Security Anomaly & Intrusion" if is_error else "Security & Rate Limiting"
    elif top_terms:
        # Use top 2 terms
        clean_terms = [t.title() for t in top_terms[:2] if len(t) > 2]
        term_str = " ".join(clean_terms) if clean_terms else "Activity"
        topic = f"{term_str} {'Failures' if is_error else 'Operations'}"
    else:
        topic = "Operational Failures" if is_error else "Nominal Operations"

    if svc_clean:
        return f"{svc_clean} — {topic}"
    return f"Cluster {cluster_id}: {topic}"
