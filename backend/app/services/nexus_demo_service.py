import os
import time
import uuid
import random
import threading
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

logger = logging.getLogger("app.services.nexus_demo_service")

SERVICES = ["auth-service", "order-service", "payment-service", "db-service", "api-gateway"]
CATEGORIES = ["electronics", "apparel", "home", "fitness", "books"]
PAYMENT_PSPS = ["StripeGateway", "AdyenPSP", "PayPalDirect", "CheckoutCom"]
DB_TABLES = ["users", "orders", "order_items", "inventory", "ledger_entries"]

SCENARIO_ALIASES: Dict[str, str] = {
    "NORMAL": "NORMAL",
    "STEADY_STATE": "NORMAL",
    "DB_POOL_EXHAUSTION": "DATABASE_CONNECTION_POOL_EXHAUSTION",
    "DATABASE_CONNECTION_POOL_EXHAUSTION": "DATABASE_CONNECTION_POOL_EXHAUSTION",
    "PAYMENT_TIMEOUT": "PAYMENT_GATEWAY_OUTAGE",
    "PAYMENT_GATEWAY_OUTAGE": "PAYMENT_GATEWAY_OUTAGE",
    "AUTH_JWT_FLOOD": "AUTH_BRUTE_FORCE_ATTACK",
    "AUTH_BRUTE_FORCE_ATTACK": "AUTH_BRUTE_FORCE_ATTACK",
    "INVENTORY_DEADLOCK": "INVENTORY_RACE_CONDITION",
    "INVENTORY_RACE_CONDITION": "INVENTORY_RACE_CONDITION",
    "CASCADING_FAILURE": "API_LATENCY_BURST",
    "API_LATENCY_BURST": "API_LATENCY_BURST",
    "MEMORY_LEAK": "DATABASE_CONNECTION_POOL_EXHAUSTION",
    "RECOVERING": "RECOVERING"
}

SCENARIO_REGISTRY = [
    {
        "id": "DATABASE_CONNECTION_POOL_EXHAUSTION",
        "name": "Database Connection Pool Exhaustion",
        "severity": "CRITICAL",
        "service": "db-service",
        "is_fault_injection": True,
        "description": "Exhausts PostgreSQL connection pool (50/50), triggering SQL timeouts and cascading order failures."
    },
    {
        "id": "PAYMENT_GATEWAY_OUTAGE",
        "name": "Payment Gateway Upstream Outage",
        "severity": "CRITICAL",
        "service": "payment-service",
        "is_fault_injection": True,
        "description": "Injects 5000ms upstream PSP latency and 504 Gateway Timeouts on charge requests."
    },
    {
        "id": "AUTH_BRUTE_FORCE_ATTACK",
        "name": "Auth Brute-Force & Token Flood",
        "severity": "HIGH",
        "service": "auth-service",
        "is_fault_injection": True,
        "description": "High-velocity flood of invalid credentials and malformed JWTs causing crypto re-computation storms."
    },
    {
        "id": "INVENTORY_RACE_CONDITION",
        "name": "Inventory Row-Lock Contention",
        "severity": "HIGH",
        "service": "order-service",
        "is_fault_injection": True,
        "description": "Concurrent checkout requests contending on identical SKU locks, inducing PostgreSQL deadlock rollbacks."
    },
    {
        "id": "API_LATENCY_BURST",
        "name": "API Gateway Latency Burst",
        "severity": "MEDIUM",
        "service": "api-gateway",
        "is_fault_injection": True,
        "description": "Simulates ingress bandwidth saturation and circuit-breaker tripping across edge proxies."
    },
    {
        "id": "NORMAL",
        "name": "Nominal Baseline Operations",
        "severity": "INFO",
        "service": "all",
        "is_fault_injection": False,
        "description": "Normal healthy operations across all 5 distributed microservices."
    },
    {
        "id": "RECOVERING",
        "name": "Service Recovery Post-Intervention",
        "severity": "INFO",
        "service": "all",
        "is_fault_injection": False,
        "description": "Drain in-flight error queues and re-establish nominal connection pools."
    }
]

class NexusDemoService:
    """
    NEXUS Enterprise Virtual Environment Simulator.
    Simulates a 5-microservice e-commerce ecosystem generating high-fidelity structured logs,
    with realistic user traces, baseline traffic distributions, and injectable failure scenarios.
    """
    _generator_thread: Optional[threading.Thread] = None
    _stop_event = threading.Event()
    _is_running = False
    _current_scenario = "NORMAL"
    _scenario_expire_time: Optional[float] = None
    _rate_per_sec: float = 5.0
    _events_emitted: int = 0
    _lock = threading.RLock()

    @classmethod
    def get_status(cls) -> Dict[str, Any]:
        with cls._lock:
            # Check if active scenario expired
            if cls._scenario_expire_time and time.time() > cls._scenario_expire_time:
                cls._current_scenario = "NORMAL"
                cls._scenario_expire_time = None

            return {
                "running": cls._is_running,
                "current_scenario": cls._current_scenario,
                "rate_per_sec": cls._rate_per_sec,
                "events_emitted": cls._events_emitted,
                "active_services": SERVICES,
                "scenario_time_remaining_sec": max(0, round(cls._scenario_expire_time - time.time(), 1)) if cls._scenario_expire_time else 0
            }

    @classmethod
    def get_scenarios(cls) -> List[Dict[str, Any]]:
        """Returns the official shared scenario registry."""
        return SCENARIO_REGISTRY

    @classmethod
    def set_rate(cls, rate_per_sec: float) -> Dict[str, Any]:
        """Dynamically adjusts event generation rate on the active simulator."""
        with cls._lock:
            cls._rate_per_sec = max(0.5, min(50.0, float(rate_per_sec)))
            logger.info(f"NEXUS simulator rate updated to {cls._rate_per_sec} events/s")
            return cls.get_status()

    @classmethod
    def set_scenario(cls, scenario: str, duration_sec: float = 45.0) -> Dict[str, Any]:
        with cls._lock:
            valid_scenarios = [
                "NORMAL",
                "DATABASE_CONNECTION_POOL_EXHAUSTION",
                "PAYMENT_GATEWAY_OUTAGE",
                "AUTH_BRUTE_FORCE_ATTACK",
                "INVENTORY_RACE_CONDITION",
                "API_LATENCY_BURST",
                "RECOVERING"
            ]
            clean_input = scenario.strip().upper().replace(" ", "_").replace("-", "_")
            sc = SCENARIO_ALIASES.get(clean_input, clean_input)
            if sc not in valid_scenarios:
                raise ValueError(f"Unknown scenario '{scenario}'. Valid options: {valid_scenarios}")

            cls._current_scenario = sc
            if sc == "NORMAL":
                cls._scenario_expire_time = None
            else:
                cls._scenario_expire_time = time.time() + duration_sec

            logger.info(f"NEXUS simulator scenario changed to '{sc}' for {duration_sec}s")
            return cls.get_status()

    @classmethod
    def generate_single_event(cls, forced_scenario: Optional[str] = None) -> Dict[str, Any]:
        """Generates a single structured JSON log event based on current or forced scenario."""
        scenario = forced_scenario or cls._current_scenario
        if cls._scenario_expire_time and time.time() > cls._scenario_expire_time:
            scenario = "NORMAL"
            cls._current_scenario = "NORMAL"
            cls._scenario_expire_time = None

        request_id = f"req-{uuid.uuid4().hex[:12]}"
        user_id = f"user_{random.randint(100, 999)}"
        client_ip = f"192.168.{random.randint(1, 20)}.{random.randint(2, 254)}"
        event_id = str(uuid.uuid4())
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

        # Scenario dispatch
        if scenario == "DATABASE_CONNECTION_POOL_EXHAUSTION":
            return cls._generate_db_pool_failure_event(event_id, request_id, user_id, client_ip, now_iso)
        elif scenario == "PAYMENT_GATEWAY_OUTAGE":
            return cls._generate_payment_outage_event(event_id, request_id, user_id, client_ip, now_iso)
        elif scenario == "AUTH_BRUTE_FORCE_ATTACK":
            return cls._generate_auth_attack_event(event_id, request_id, now_iso)
        elif scenario == "INVENTORY_RACE_CONDITION":
            return cls._generate_inventory_race_event(event_id, request_id, user_id, client_ip, now_iso)
        elif scenario == "API_LATENCY_BURST":
            return cls._generate_latency_burst_event(event_id, request_id, user_id, client_ip, now_iso)
        elif scenario == "RECOVERING":
            return cls._generate_recovering_event(event_id, request_id, user_id, client_ip, now_iso)
        else:
            return cls._generate_normal_event(event_id, request_id, user_id, client_ip, now_iso)

    @classmethod
    def _generate_normal_event(cls, event_id: str, request_id: str, user_id: str, client_ip: str, ts: str) -> Dict[str, Any]:
        service = random.choice(SERVICES)
        dur = round(random.uniform(8.0, 65.0), 2)
        level = "INFO"
        outcome = "SUCCESS"
        metadata = {"client_ip": client_ip, "user_id": user_id}

        if service == "auth-service":
            action = random.choices(["login", "token_refresh", "logout", "bad_pwd"], weights=[60, 25, 10, 5])[0]
            if action == "login":
                event_type = "USER_LOGIN_SUCCESS"
                msg = f"User {user_id} authenticated successfully via OAuth2 Bearer token from IP {client_ip}"
            elif action == "token_refresh":
                event_type = "TOKEN_REFRESH"
                msg = f"Session token refreshed for user {user_id}; TTL extended by 3600s"
            elif action == "logout":
                event_type = "USER_LOGOUT"
                msg = f"User {user_id} terminated active web session and cleared cache"
            else:
                event_type = "AUTH_INVALID_PASSWORD"
                level = "WARN"
                outcome = "FAILED"
                msg = f"Failed authentication for user {user_id} from {client_ip}: password mismatch"

        elif service == "order-service":
            action = random.choices(["browse", "cart", "order", "inventory"], weights=[45, 30, 15, 10])[0]
            if action == "browse":
                event_type = "CATALOG_BROWSE"
                cat = random.choice(CATEGORIES)
                msg = f"Retrieved 24 products for catalog category '{cat}' in {dur}ms"
            elif action == "cart":
                event_type = "CART_ADD_ITEM"
                sku = f"SKU-{random.randint(1000, 9999)}"
                msg = f"Item {sku} added to shopping cart for {user_id}"
            elif action == "order":
                event_type = "ORDER_CREATED"
                oid = f"ord-{random.randint(10000, 99999)}"
                amt = round(random.uniform(19.99, 499.99), 2)
                msg = f"Order {oid} created for user {user_id} totaling ${amt}"
                dur = round(random.uniform(50.0, 120.0), 2)
            else:
                event_type = "INVENTORY_DEDUCTED"
                sku = f"SKU-{random.randint(1000, 9999)}"
                rem = random.randint(12, 140)
                msg = f"Inventory allocation confirmed for {sku}; warehouse remaining: {rem}"

        elif service == "payment-service":
            action = random.choices(["success", "declined"], weights=[92, 8])[0]
            psp = random.choice(PAYMENT_PSPS)
            pid = f"pi_{uuid.uuid4().hex[:8]}"
            if action == "success":
                event_type = "PAYMENT_SUCCESS"
                dur = round(random.uniform(80.0, 240.0), 2)
                msg = f"Payment intent {pid} captured successfully via {psp} gateway in {dur}ms"
            else:
                event_type = "PAYMENT_DECLINED"
                level = "WARN"
                outcome = "FAILED"
                msg = f"Payment intent {pid} declined by card issuer: INSUFFICIENT_FUNDS"

        elif service == "db-service":
            table = random.choice(DB_TABLES)
            action = random.choices(["read", "write"], weights=[75, 25])[0]
            if action == "read":
                event_type = "DB_READ_QUERY"
                rows = random.randint(1, 35)
                msg = f"Executed SELECT on table '{table}' returning {rows} rows in {dur}ms"
            else:
                event_type = "DB_TRANSACTION_COMMIT"
                txid = f"tx-{uuid.uuid4().hex[:6]}"
                msg = f"Committed ACID transaction {txid} on table '{table}' in {dur}ms"

        else:  # api-gateway
            route = random.choice(["products", "auth/login", "cart/checkout", "users/profile"])
            status_code = random.choices([200, 201, 404], weights=[85, 12, 3])[0]
            event_type = f"HTTP_{status_code}"
            if status_code >= 400:
                level = "WARN"
                outcome = "FAILED"
            msg = f"HTTP GET /api/v1/{route} completed status={status_code} latency={dur}ms client_ip={client_ip}"

        return {
            "timestamp": ts,
            "event_id": event_id,
            "request_id": request_id,
            "service": service,
            "level": level,
            "event_type": event_type,
            "message": msg,
            "duration_ms": dur,
            "outcome": outcome,
            "metadata": metadata
        }

    @classmethod
    def _generate_db_pool_failure_event(cls, event_id: str, request_id: str, user_id: str, client_ip: str, ts: str) -> Dict[str, Any]:
        """Failure: db-service pool exhaustion cascading to order-service and api-gateway."""
        roll = random.random()
        if roll < 0.45:
            service = "db-service"
            level = "CRITICAL"
            event_type = "DB_POOL_ACQUIRE_TIMEOUT"
            dur = round(random.uniform(4950.0, 5100.0), 2)
            outcome = "TIMEOUT"
            msg = f"Failed to acquire connection from pool 'primary_cluster' after {dur}ms: active=100/100, pending_waiters=42"
        elif roll < 0.75:
            service = "order-service"
            level = "ERROR"
            event_type = "ORDER_DB_TIMEOUT"
            dur = round(random.uniform(5000.0, 5200.0), 2)
            outcome = "FAILED"
            msg = f"Order creation failed for customer {user_id}: PostgreSQL read/write timed out on db-service"
        elif roll < 0.90:
            service = "api-gateway"
            level = "CRITICAL"
            event_type = "HTTP_504_GATEWAY_TIMEOUT"
            dur = round(random.uniform(5020.0, 5250.0), 2)
            outcome = "TIMEOUT"
            msg = f"HTTP POST /api/v1/orders failed status=504 Gateway Timeout: upstream order-service unresponsive"
        else:
            return cls._generate_normal_event(event_id, request_id, user_id, client_ip, ts)

        return {
            "timestamp": ts,
            "event_id": event_id,
            "request_id": request_id,
            "service": service,
            "level": level,
            "event_type": event_type,
            "message": msg,
            "duration_ms": dur,
            "outcome": outcome,
            "metadata": {"client_ip": client_ip, "user_id": user_id, "root_cause": "pool_exhaustion"}
        }

    @classmethod
    def _generate_payment_outage_event(cls, event_id: str, request_id: str, user_id: str, client_ip: str, ts: str) -> Dict[str, Any]:
        """Failure: payment gateway down with connection resets and order checkouts failing."""
        roll = random.random()
        psp = "StripeGateway"
        pid = f"pi_{uuid.uuid4().hex[:8]}"

        if roll < 0.50:
            service = "payment-service"
            level = "CRITICAL"
            event_type = "PAYMENT_GATEWAY_OUTAGE"
            dur = round(random.uniform(5000.0, 6200.0), 2)
            outcome = "TIMEOUT"
            msg = f"External payment provider {psp} unreachable: connection reset by peer during checkout for intent {pid}"
        elif roll < 0.80:
            service = "order-service"
            level = "ERROR"
            event_type = "ORDER_CHECKOUT_FAILED"
            dur = round(random.uniform(5050.0, 6300.0), 2)
            outcome = "FAILED"
            msg = f"Cart checkout aborted for customer {user_id}: payment-service returned 503 Service Unavailable"
        elif roll < 0.95:
            service = "api-gateway"
            level = "ERROR"
            event_type = "HTTP_502_BAD_GATEWAY"
            dur = round(random.uniform(5100.0, 6400.0), 2)
            outcome = "FAILED"
            msg = f"HTTP POST /api/v1/checkout status=502 Bad Gateway: downstream payment pipeline broken"
        else:
            return cls._generate_normal_event(event_id, request_id, user_id, client_ip, ts)

        return {
            "timestamp": ts,
            "event_id": event_id,
            "request_id": request_id,
            "service": service,
            "level": level,
            "event_type": event_type,
            "message": msg,
            "duration_ms": dur,
            "outcome": outcome,
            "metadata": {"client_ip": client_ip, "user_id": user_id, "psp": psp, "intent_id": pid}
        }

    @classmethod
    def _generate_auth_attack_event(cls, event_id: str, request_id: str, ts: str) -> Dict[str, Any]:
        """Failure: distributed credential stuffing flood against auth-service."""
        attacker_ip = random.choice(["45.133.1.99", "185.220.101.5", "194.26.29.112", "91.240.118.88"])
        target_user = f"user_{random.randint(100, 140)}"
        roll = random.random()

        if roll < 0.65:
            service = "auth-service"
            level = "WARN"
            event_type = "AUTH_BRUTE_FORCE_ATTEMPT"
            dur = round(random.uniform(15.0, 45.0), 2)
            outcome = "FAILED"
            msg = f"Authentication rejected for {target_user} from bot IP {attacker_ip}: invalid signature or brute-force pattern"
        elif roll < 0.85:
            service = "api-gateway"
            level = "WARN"
            event_type = "HTTP_429_RATE_LIMITED"
            dur = round(random.uniform(2.0, 8.0), 2)
            outcome = "REJECTED"
            msg = f"HTTP POST /api/v1/auth/login status=429 Too Many Requests: token bucket exhausted for client {attacker_ip}"
        elif roll < 0.95:
            service = "auth-service"
            level = "CRITICAL"
            event_type = "ACCOUNT_TEMPORARY_LOCKOUT"
            dur = round(random.uniform(20.0, 50.0), 2)
            outcome = "LOCKED"
            msg = f"Security sentinel locked account {target_user} after 15 consecutive failed login attempts"
        else:
            return cls._generate_normal_event(event_id, request_id, target_user, attacker_ip, ts)

        return {
            "timestamp": ts,
            "event_id": event_id,
            "request_id": request_id,
            "service": service,
            "level": level,
            "event_type": event_type,
            "message": msg,
            "duration_ms": dur,
            "outcome": outcome,
            "metadata": {"client_ip": attacker_ip, "target_user": target_user, "security_alert": "credential_stuffing"}
        }

    @classmethod
    def _generate_inventory_race_event(cls, event_id: str, request_id: str, user_id: str, client_ip: str, ts: str) -> Dict[str, Any]:
        """Failure: concurrent flash-sale race condition with inventory deadlocks."""
        hot_sku = "SKU-LIMITED-EDITION-77"
        roll = random.random()

        if roll < 0.50:
            service = "order-service"
            level = "WARN"
            event_type = "INVENTORY_OUT_OF_STOCK"
            dur = round(random.uniform(40.0, 95.0), 2)
            outcome = "FAILED"
            msg = f"Stock reservation failed for hot item {hot_sku}: zero available units in distribution warehouse"
        elif roll < 0.80:
            service = "db-service"
            level = "ERROR"
            event_type = "DB_DEADLOCK_DETECTED"
            dur = round(random.uniform(180.0, 420.0), 2)
            outcome = "DEADLOCK"
            msg = f"Row-level deadlock detected on lock table 'inventory' for SKU {hot_sku}; transaction rolled back"
        else:
            return cls._generate_normal_event(event_id, request_id, user_id, client_ip, ts)

        return {
            "timestamp": ts,
            "event_id": event_id,
            "request_id": request_id,
            "service": service,
            "level": level,
            "event_type": event_type,
            "message": msg,
            "duration_ms": dur,
            "outcome": outcome,
            "metadata": {"client_ip": client_ip, "user_id": user_id, "sku": hot_sku}
        }

    @classmethod
    def _generate_latency_burst_event(cls, event_id: str, request_id: str, user_id: str, client_ip: str, ts: str) -> Dict[str, Any]:
        """Failure: severe thread starvation / memory pressure causing 3000ms+ response times."""
        dur = round(random.uniform(2800.0, 5400.0), 2)
        service = random.choice(["api-gateway", "order-service", "auth-service"])
        level = "WARN" if dur < 4500.0 else "ERROR"
        outcome = "DEGRADED"
        event_type = "HIGH_LATENCY_WARNING"
        msg = f"Service {service} response time degradation: {dur}ms (P99 threshold 250ms exceeded)"

        return {
            "timestamp": ts,
            "event_id": event_id,
            "request_id": request_id,
            "service": service,
            "level": level,
            "event_type": event_type,
            "message": msg,
            "duration_ms": dur,
            "outcome": outcome,
            "metadata": {"client_ip": client_ip, "user_id": user_id, "degradation_factor": round(dur / 45.0, 1)}
        }

    @classmethod
    def _generate_recovering_event(cls, event_id: str, request_id: str, user_id: str, client_ip: str, ts: str) -> Dict[str, Any]:
        """Recovery: Post-mitigation healthy baseline logs returning to normal distributions."""
        event = cls._generate_normal_event(event_id, request_id, user_id, client_ip, ts)
        event["duration_ms"] = round(random.uniform(12.0, 48.0), 2)
        return event

    @classmethod
    def generate_batch(cls, count: int, scenario: Optional[str] = None) -> List[Dict[str, Any]]:
        """Generates a batch of structured events."""
        return [cls.generate_single_event(forced_scenario=scenario) for _ in range(count)]

    @classmethod
    def start_traffic_generator(cls, rate_per_sec: float = 5.0, scenario: Optional[str] = None) -> Dict[str, Any]:
        """Starts background thread emitting continuous logs into LiveIngestService."""
        from app.services.live_ingest_service import LiveIngestService

        with cls._lock:
            if cls._is_running:
                cls._rate_per_sec = rate_per_sec
                if scenario:
                    cls.set_scenario(scenario)
                return cls.get_status()

            cls._is_running = True
            cls._stop_event.clear()
            cls._rate_per_sec = max(0.5, min(50.0, rate_per_sec))
            if scenario:
                cls._current_scenario = scenario

            def _worker_loop():
                logger.info(f"NEXUS traffic generator thread started at {cls._rate_per_sec} events/s")
                while not cls._stop_event.is_set():
                    try:
                        event = cls.generate_single_event()
                        with cls._lock:
                            cls._events_emitted += 1

                        # Ingest into live streaming buffer and database
                        LiveIngestService.ingest_live_event(event)

                        interval = 1.0 / max(0.5, cls._rate_per_sec)
                        time.sleep(interval)
                    except Exception as e:
                        logger.error(f"Error in NEXUS traffic generator loop: {e}")
                        time.sleep(1.0)
                logger.info("NEXUS traffic generator thread stopped cleanly.")

            cls._generator_thread = threading.Thread(target=_worker_loop, daemon=True)
            cls._generator_thread.start()

            return cls.get_status()

    @classmethod
    def stop_traffic_generator(cls) -> Dict[str, Any]:
        """Stops background traffic generator thread."""
        with cls._lock:
            if not cls._is_running:
                return cls.get_status()

            cls._stop_event.set()
            cls._is_running = False
            cls._current_scenario = "NORMAL"
            cls._scenario_expire_time = None

        if cls._generator_thread and cls._generator_thread.is_alive():
            cls._generator_thread.join(timeout=1.0)

        logger.info("NEXUS generator stopped.")
        return cls.get_status()
