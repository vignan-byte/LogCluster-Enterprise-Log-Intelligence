import time
import logging
from typing import List, Dict, Any, Optional

from app.db.session import SessionLocal
from app.services.nexus_demo_service import NexusDemoService
from app.services.live_ingest_service import LiveIngestService
from app.services.behavior_service import BehaviorService
from app.services.incident_service import IncidentService

logger = logging.getLogger("app.services.incident_lab_service")

SCENARIOS = [
    {
        "id": "scenario-1-normal",
        "name": "Normal Steady-State Baseline",
        "category": "Baseline",
        "severity": "LOW",
        "target_services": ["auth-service", "order-service", "payment-service", "db-service", "api-gateway"],
        "description": "Demonstrates healthy, balanced enterprise operations across all 5 microservices (<1% error rate).",
        "learning_objective": "Understand how LogCluster learns statistical parametric baselines and service distribution profiles.",
        "internal_code": "NORMAL"
    },
    {
        "id": "scenario-2-auth-burst",
        "name": "Auth Brute-Force & Credential Stuffing",
        "category": "Security",
        "severity": "HIGH",
        "target_services": ["auth-service", "api-gateway"],
        "description": "Simulates automated credential stuffing flood from distributed botnet IP addresses triggering 429 rate limits.",
        "learning_objective": "Observe detection of security anomaly bursts without impacting downstream database performance.",
        "internal_code": "AUTH_BRUTE_FORCE_ATTACK"
    },
    {
        "id": "scenario-3-db-starvation",
        "name": "Database Connection Pool Starvation",
        "category": "Infrastructure",
        "severity": "CRITICAL",
        "target_services": ["db-service", "order-service", "api-gateway"],
        "description": "Primary connection pool reaches active limit (100/100), cascading to order timeout and 504 Gateway Timeout.",
        "learning_objective": "See how LogCluster traces causal dependency graphs from downstream DB to ingress edge.",
        "internal_code": "DATABASE_CONNECTION_POOL_EXHAUSTION"
    },
    {
        "id": "scenario-4-payment-outage",
        "name": "Payment Gateway Timeout & PSP Outage",
        "category": "Third-Party Integration",
        "severity": "CRITICAL",
        "target_services": ["payment-service", "order-service", "api-gateway"],
        "description": "External payment provider drops TCP connections, causing checkout aborts and 502 Bad Gateway responses.",
        "learning_objective": "Experience 'Why This Incident?' pinpointing the exact payment provider failure and SRE circuit breaker runbook.",
        "internal_code": "PAYMENT_GATEWAY_OUTAGE"
    },
    {
        "id": "scenario-5-500-cascade",
        "name": "Order Service NullPointer Internal Error",
        "category": "Application Defect",
        "severity": "HIGH",
        "target_services": ["order-service", "api-gateway"],
        "description": "Software regression in checkout order creation throws unhandled exceptions returning HTTP 500 errors.",
        "learning_objective": "Understand clustering of similar stack trace messages into a unified anomaly cluster.",
        "internal_code": "HTTP_500_CASCADE"
    },
    {
        "id": "scenario-6-latency-burst",
        "name": "API Gateway Thread Starvation & Latency Spike",
        "category": "Performance",
        "severity": "HIGH",
        "target_services": ["api-gateway"],
        "description": "Severe response time degradation (3000ms+) exceeding SLA thresholds due to container CPU throttling.",
        "learning_objective": "Observe continuous numerical anomaly detection based on latency distribution shifts.",
        "internal_code": "API_LATENCY_BURST"
    },
    {
        "id": "scenario-7-inventory-race",
        "name": "Flash-Sale Inventory Race Condition",
        "category": "Concurrency",
        "severity": "MEDIUM",
        "target_services": ["order-service", "db-service"],
        "description": "High-volume concurrent checkout for limited-edition inventory SKU causes database deadlocks and out-of-stock aborts.",
        "learning_objective": "Learn how database lock contentions are categorized into database vs application concurrency defects.",
        "internal_code": "INVENTORY_RACE_CONDITION"
    },
    {
        "id": "scenario-8-novel-template",
        "name": "Emerging Unknown Log Template Discovery",
        "category": "Novelty Discovery",
        "severity": "MEDIUM",
        "target_services": ["auth-service", "db-service"],
        "description": "Introduction of novel system templates never seen in baseline (e.g. kernel security override or debug flags).",
        "learning_objective": "Observe the 'EMERGING_UNUSUAL_PATTERN' behavior state and template frequency ranking.",
        "internal_code": "NOVEL_TEMPLATE_EMERGENCE"
    },
    {
        "id": "scenario-9-mixed-service",
        "name": "Multi-Vector Compound Incident",
        "category": "Compound Incident",
        "severity": "CRITICAL",
        "target_services": ["auth-service", "payment-service"],
        "description": "Concurrent independent failures in authentication and third-party payment gateways occurring simultaneously.",
        "learning_objective": "Verify how multi-service incident correlation isolates distinct root-cause candidates.",
        "internal_code": "MIXED_SERVICE_INCIDENT"
    },
    {
        "id": "scenario-10-multi-failure",
        "name": "Catastrophic Cascading Ecosystem Failure",
        "category": "Disaster Recovery",
        "severity": "CRITICAL",
        "target_services": ["auth-service", "order-service", "payment-service", "db-service", "api-gateway"],
        "description": "System-wide cascading failure triggered by simultaneous network partition and database exhaustion.",
        "learning_objective": "Observe complete closed-loop recovery verification certifying multi-tier restoration.",
        "internal_code": "SIMULTANEOUS_MULTI_FAILURE"
    }
]

class IncidentLabService:
    """
    Incident Lab orchestration service.
    Drives 5-phase interactive walkthroughs: Baseline -> Fault Injection -> ML Detection -> Troubleshooting -> Closed-Loop Recovery.
    """
    _active_run: Optional[Dict[str, Any]] = None

    @classmethod
    def list_scenarios(cls) -> List[Dict[str, Any]]:
        return SCENARIOS

    @classmethod
    def get_scenario(cls, scenario_id: str) -> Optional[Dict[str, Any]]:
        for sc in SCENARIOS:
            if sc["id"] == scenario_id or sc["internal_code"].lower() == scenario_id.lower():
                return sc
        return None

    @classmethod
    def run_full_scenario(cls, scenario_id: str, sample_size: int = 40) -> Dict[str, Any]:
        """
        Executes an end-to-end simulated incident run:
        1. Ingests baseline
        2. Injects scenario fault
        3. Runs ML correlation
        4. Generates SRE troubleshooting
        5. Ingests recovery traffic & verifies recovery
        """
        sc = cls.get_scenario(scenario_id)
        if not sc:
            raise ValueError(f"Scenario '{scenario_id}' not found")

        db = SessionLocal()
        try:
            # Phase 1: Normal Baseline
            normal_events = NexusDemoService.generate_batch(count=sample_size, scenario="NORMAL")
            LiveIngestService.ingest_batch(normal_events)
            BehaviorService.calibrate_baseline(normal_events)

            # Phase 2: Fault Injection
            code = sc["internal_code"]
            if code in ("HTTP_500_CASCADE", "NOVEL_TEMPLATE_EMERGENCE", "MIXED_SERVICE_INCIDENT", "SIMULTANEOUS_MULTI_FAILURE"):
                fault_events = cls._generate_special_scenario_events(code, count=sample_size)
            else:
                fault_events = NexusDemoService.generate_batch(count=sample_size, scenario=code)

            LiveIngestService.ingest_batch(fault_events)

            # Phase 3: ML Detection & Correlation
            candidates = IncidentService.correlate_incident_candidates(db, fault_events)
            primary_candidate = candidates[0] if candidates else None
            incident_detail = IncidentService.get_incident_detail(db, primary_candidate.id) if primary_candidate else None

            # Phase 4: SRE Troubleshooting
            troubleshooting = incident_detail.get("troubleshooting", {}) if incident_detail else {}

            # Phase 5: Mitigation & Closed-Loop Recovery Verification
            recovery_events = NexusDemoService.generate_batch(count=sample_size, scenario="RECOVERING")
            LiveIngestService.ingest_batch(recovery_events)

            recovery_result = {}
            if primary_candidate:
                recovery_result = IncidentService.verify_recovery(db, primary_candidate.id, recovery_events)

            run_result = {
                "scenario": sc,
                "execution_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "phase_results": {
                    "phase_1_baseline": {"samples_ingested": len(normal_events), "status": "ESTABLISHED"},
                    "phase_2_fault_injection": {"samples_ingested": len(fault_events), "fault_type": code},
                    "phase_3_ml_detection": {
                        "incident_detected": primary_candidate is not None,
                        "incident_title": primary_candidate.title if primary_candidate else "No Incident",
                        "severity": primary_candidate.severity if primary_candidate else "NONE",
                        "confidence": primary_candidate.confidence_score if primary_candidate else 0.0,
                        "evidence": incident_detail.get("evidence", {}) if incident_detail else {}
                    },
                    "phase_4_troubleshooting": troubleshooting,
                    "phase_5_recovery_verification": recovery_result
                }
            }

            cls._active_run = run_result
            return run_result
        finally:
            db.close()

    @classmethod
    def _generate_special_scenario_events(cls, scenario_code: str, count: int = 30) -> List[Dict[str, Any]]:
        events = []
        for _ in range(count):
            if scenario_code == "HTTP_500_CASCADE":
                events.append({
                    "service": "order-service",
                    "level": "ERROR",
                    "event_type": "HTTP_500_INTERNAL_ERROR",
                    "message": "Unhandled NullPointerException in OrderProcessingPipeline: customer cart object null",
                    "duration_ms": 1250.0,
                    "outcome": "FAILED"
                })
            elif scenario_code == "NOVEL_TEMPLATE_EMERGENCE":
                events.append({
                    "service": "security-sentinel",
                    "level": "WARN",
                    "event_type": "ANOMALOUS_SECURITY_OVERRIDE",
                    "message": "CustomSecurityAgent: Signature verification bypassed by admin override key",
                    "duration_ms": 25.0,
                    "outcome": "SUCCESS"
                })
            elif scenario_code == "MIXED_SERVICE_INCIDENT":
                if len(events) % 2 == 0:
                    events.append(NexusDemoService.generate_single_event(forced_scenario="AUTH_BRUTE_FORCE_ATTACK"))
                else:
                    events.append(NexusDemoService.generate_single_event(forced_scenario="PAYMENT_GATEWAY_OUTAGE"))
            else:  # SIMULTANEOUS_MULTI_FAILURE
                roll = len(events) % 3
                if roll == 0:
                    events.append(NexusDemoService.generate_single_event(forced_scenario="DATABASE_CONNECTION_POOL_EXHAUSTION"))
                elif roll == 1:
                    events.append(NexusDemoService.generate_single_event(forced_scenario="PAYMENT_GATEWAY_OUTAGE"))
                else:
                    events.append(NexusDemoService.generate_single_event(forced_scenario="API_LATENCY_BURST"))
        return events

    @classmethod
    def reset_environment(cls) -> Dict[str, Any]:
        """Cleans in-memory buffer and restores normal simulator mode."""
        LiveIngestService.clear_buffer()
        NexusDemoService.set_scenario("NORMAL")
        cls._active_run = None
        return {"status": "RESET_SUCCESS", "message": "Incident Lab environment restored to clean normal baseline."}
