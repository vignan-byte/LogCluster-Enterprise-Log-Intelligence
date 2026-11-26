"""
LogCluster V6.0 — External Application Integration Demonstration
Phase 10 Compliance: Demonstrates an independent external application running operations,
emitting logs through standard Python logging, and having LogCluster ingest and analyze them.
"""
import time
import logging
import sys
import os

# Ensure parent directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from scripts.logcluster_logger import LogClusterHTTPHandler


def main():
    print("=" * 65)
    print("  LogCluster V6.0 — External Application Telemetry Demo")
    print("=" * 65)
    print("Configuring Python standard logger with LogClusterHTTPHandler...")

    logger = logging.getLogger("BillingAndInvoicingService")
    logger.setLevel(logging.INFO)

    # Console Handler
    c_handler = logging.StreamHandler(sys.stdout)
    c_handler.setFormatter(logging.Formatter("[%(levelname)s] %(asctime)s - %(message)s"))
    logger.addHandler(c_handler)

    # LogCluster HTTP Handler
    lc_handler = LogClusterHTTPHandler(
        endpoint_url="http://localhost:8000/api/v1/ingest/logs",
        service="billing-service"
    )
    logger.addHandler(lc_handler)

    print("\nDispatching 10 operational events across 3 lifecycles...")
    
    events = [
        (logging.INFO, "Invoice generation job #1040 initialized for client ACME-CORP"),
        (logging.INFO, "Fetching ledger line items from ERP database (duration: 32ms)"),
        (logging.INFO, "Tax rate computed for jurisdiction US-CA (7.25%)"),
        (logging.INFO, "PDF invoice generated successfully (Storage: s3://acme-invoices/1040.pdf)"),
        (logging.WARNING, "Payment gateway webhooks experiencing elevated latency (450ms)"),
        (logging.INFO, "Customer billing profile retrieved for subscription sub_99482"),
        (logging.ERROR, "Payment settlement failed: Credit card expired on profile sub_99482"),
        (logging.INFO, "Retry schedule configured for settlement #1040 at t+300s"),
        (logging.INFO, "Audit ledger entry committed for transaction #1040"),
        (logging.INFO, "Billing worker completed batch cycle in 142ms")
    ]

    for lvl, msg in events:
        logger.log(lvl, msg)
        time.sleep(0.3)

    print("\n[SUCCESS] All 10 operational events dispatched to LogCluster!")
    print("Open LogCluster -> 'Live Event Stream' or 'Mission Control' to inspect the live records.")


if __name__ == "__main__":
    main()
