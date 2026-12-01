"""
NEXUS Commerce — Core Service & Telemetry Emitter
Executes genuine local e-commerce transactions, user registration/auth, inventory management,
controlled fault injection, and emits structured operational telemetry to LogCluster Live Ingest.
"""
import time
import uuid
import json
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.commerce.db import (
    CommerceUser,
    CommerceProduct,
    CommerceCartItem,
    CommerceOrder,
    CommercePayment,
    CommerceFaultConfig,
    hash_password,
    verify_commerce_password,
)
from app.core.security import create_access_token
from app.services.live_ingest_service import LiveIngestService

FAULT_DESCRIPTIONS = {
    "DATABASE_CONNECTION_POOL_EXHAUSTION": "Exhausts SQL connection pool and aborts checkout SQL transactions with HTTP 504 telemetry.",
    "PAYMENT_GATEWAY_OUTAGE": "Simulates upstream PSP 504 timeout during mock payment authorization and rolls back order status to FAILED.",
    "AUTH_BRUTE_FORCE_ATTACK": "Rejects login attempts under simulated credential stuffing storm and emits auth-service ERROR logs.",
    "INVENTORY_RACE_CONDITION": "Injects row-lock deadlock contention during inventory deduction and rolls back checkout.",
    "API_LATENCY_BURST": "Simulates severe downstream latency burst (>1500ms) across checkout and catalog edge APIs.",
}


class CommerceService:

    @staticmethod
    def _emit_log(
        service: str,
        level: str,
        operation: str,
        endpoint: str,
        message: str,
        duration_ms: float,
        outcome: str,
        request_id: str,
        extra: Optional[Dict[str, Any]] = None,
    ):
        """Emits structured operational telemetry directly into LogCluster's Live Ingest buffer."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        log_event = {
            "event_id": str(uuid.uuid4()),
            "timestamp": now_iso,
            "service": service,
            "level": level,
            "source": "nexus-commerce",
            "operation": operation,
            "endpoint": endpoint,
            "duration_ms": round(duration_ms, 2),
            "outcome": outcome,
            "request_id": request_id,
            "message": f"[{service}] {operation}: {message}",
        }
        if extra:
            log_event.update(extra)
        try:
            LiveIngestService.push_raw_event(log_event)
        except Exception:
            pass
        return log_event

    @classmethod
    def list_products(cls, db: Session, query: Optional[str] = None, category: Optional[str] = None) -> List[CommerceProduct]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        q = db.query(CommerceProduct)
        if category:
            q = q.filter(CommerceProduct.category.ilike(category.strip()))
        if query:
            term = query.strip()
            q = q.filter(
                CommerceProduct.name.ilike(f"%{term}%")
                | CommerceProduct.sku.ilike(f"%{term}%")
                | CommerceProduct.category.ilike(f"%{term}%")
            )
        products = q.order_by(CommerceProduct.name.asc()).all()
        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation="catalog_query",
            endpoint="/api/v1/nexus-commerce/products",
            message=f"Queried product catalog (query={query or '*'}, category={category or 'all'}, found={len(products)})",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id,
        )
        return products

    @classmethod
    def get_product_detail(cls, db: Session, product_id: str) -> Optional[CommerceProduct]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        p = db.query(CommerceProduct).filter_by(id=product_id).first()
        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="order-service",
            level="INFO" if p else "WARN",
            operation="product_detail",
            endpoint=f"/api/v1/nexus-commerce/products/{product_id}",
            message=f"Viewed product details SKU={p.sku}" if p else f"Product {product_id} not found",
            duration_ms=dur,
            outcome="SUCCESS" if p else "NOT_FOUND",
            request_id=req_id,
        )
        return p

    @classmethod
    def update_inventory(cls, db: Session, product_id: str, stock_quantity: int, actor: str = "analyst") -> Dict[str, Any]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        p = db.query(CommerceProduct).filter_by(id=product_id).first()
        if not p:
            return {"success": False, "error": "Product not found"}
        prev = p.stock_quantity
        p.stock_quantity = max(0, int(stock_quantity))
        db.commit()
        db.refresh(p)
        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation="inventory_update",
            endpoint=f"/api/v1/nexus-commerce/products/{product_id}/inventory",
            message=f"Updated inventory for SKU={p.sku} from {prev} to {p.stock_quantity} by {actor}",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id,
        )
        return {"success": True, "product_id": p.id, "sku": p.sku, "stock_quantity": p.stock_quantity}

    @classmethod
    def register_user(cls, db: Session, email: str, password: str, full_name: str) -> Dict[str, Any]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        clean_email = email.strip().lower()
        if db.query(CommerceUser).filter_by(email=clean_email).first():
            return {"success": False, "error": "Email already registered in NEXUS Commerce"}
        salt = uuid.uuid4().hex[:32]
        user = CommerceUser(
            email=clean_email,
            password_hash=hash_password(password, salt),
            salt=salt,
            full_name=full_name.strip(),
            role="customer",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token, _, exp = create_access_token(user.id, user.email, "ANALYST")
        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="auth-service",
            level="INFO",
            operation="user_register",
            endpoint="/api/v1/nexus-commerce/auth/register",
            message=f"Registered customer account '{clean_email}'",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id,
        )
        return {
            "success": True,
            "authenticated": True,
            "token": token,
            "access_token": token,
            "expires_at": exp,
            "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
        }

    @classmethod
    def authenticate_user(cls, db: Session, email: str, password: str) -> Dict[str, Any]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"

        fault = db.query(CommerceFaultConfig).filter_by(id="AUTH_BRUTE_FORCE_ATTACK", active=True).first()
        if fault:
            fault.triggered_count += 1
            fault.last_triggered_at = datetime.utcnow()
            db.commit()
            dur = (time.perf_counter() - start) * 1000.0 + 350.0
            cls._emit_log(
                service="auth-service",
                level="ERROR",
                operation="token_validation",
                endpoint="/api/v1/nexus-commerce/auth/login",
                message=f"Auth security storm: Rejecting login for '{email}' — simulated invalid JWT / brute-force signature mismatch",
                duration_ms=dur,
                outcome="AUTH_FAILURE",
                request_id=req_id,
            )
            return {"authenticated": False, "error": "Authentication service rejected credential — Brute force storm active"}

        clean_email = email.strip().lower()
        user = db.query(CommerceUser).filter_by(email=clean_email).first()
        if not user or not verify_commerce_password(password, user.salt, user.password_hash):
            dur = (time.perf_counter() - start) * 1000.0
            cls._emit_log(
                service="auth-service",
                level="WARN",
                operation="user_login",
                endpoint="/api/v1/nexus-commerce/auth/login",
                message=f"Failed login attempt for user email '{clean_email}'",
                duration_ms=dur,
                outcome="INVALID_CREDENTIALS",
                request_id=req_id,
            )
            return {"authenticated": False, "error": "Invalid email or password"}

        dur = (time.perf_counter() - start) * 1000.0
        token, _, exp = create_access_token(user.id, user.email, "ANALYST")
        cls._emit_log(
            service="auth-service",
            level="INFO",
            operation="user_login",
            endpoint="/api/v1/nexus-commerce/auth/login",
            message=f"User '{user.email}' authenticated successfully (Role: {user.role})",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id,
        )
        return {
            "authenticated": True,
            "token": token,
            "access_token": token,
            "expires_at": exp,
            "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
        }

    @classmethod
    def get_cart(cls, db: Session, user_id: str) -> List[Dict[str, Any]]:
        items = db.query(CommerceCartItem).filter_by(user_id=user_id).all()
        res = []
        for it in items:
            p = it.product
            if not p:
                continue
            res.append({
                "cart_item_id": it.id,
                "id": it.id,
                "product_id": p.id,
                "name": p.name,
                "sku": p.sku,
                "price": p.price,
                "quantity": it.quantity,
                "stock_quantity": p.stock_quantity,
                "subtotal": round(p.price * it.quantity, 2),
            })
        return res

    @classmethod
    def add_to_cart(cls, db: Session, user_id: str, product_id: str, quantity: int = 1) -> Dict[str, Any]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        product = db.query(CommerceProduct).filter_by(id=product_id).first()
        if not product:
            return {"success": False, "error": "Product not found"}
        if product.stock_quantity < quantity:
            return {"success": False, "error": f"Insufficient inventory for {product.sku} (available: {product.stock_quantity})"}

        existing = db.query(CommerceCartItem).filter_by(user_id=user_id, product_id=product_id).first()
        if existing:
            new_qty = existing.quantity + quantity
            if product.stock_quantity < new_qty:
                return {"success": False, "error": f"Requested quantity exceeds available stock ({product.stock_quantity})"}
            existing.quantity = new_qty
        else:
            item = CommerceCartItem(user_id=user_id, product_id=product_id, quantity=quantity)
            db.add(item)
        db.commit()

        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation="cart_mutation",
            endpoint="/api/v1/nexus-commerce/cart/add",
            message=f"Added {quantity}x '{product.name}' (SKU: {product.sku}) to cart for user {user_id}",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id,
        )
        return {"success": True, "message": f"Added {product.name} to cart", "cart": cls.get_cart(db, user_id)}

    @classmethod
    def update_cart_item(cls, db: Session, user_id: str, item_id: str, quantity: int) -> Dict[str, Any]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        item = db.query(CommerceCartItem).filter_by(id=item_id).first()
        if not item:
            return {"success": False, "status_code": 404, "error": "Cart item not found"}
        if item.user_id != user_id:
            return {"success": False, "status_code": 403, "error": "Cannot modify another user's cart item"}
        if quantity <= 0:
            db.delete(item)
            db.commit()
            op = "cart_remove"
            msg = f"Removed cart item {item_id} for user {user_id}"
        else:
            if item.product and item.product.stock_quantity < quantity:
                return {"success": False, "status_code": 400, "error": f"Exceeds stock ({item.product.stock_quantity})"}
            item.quantity = quantity
            db.commit()
            op = "cart_update"
            msg = f"Updated cart item {item_id} quantity to {quantity} for user {user_id}"
        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation=op,
            endpoint=f"/api/v1/nexus-commerce/cart/items/{item_id}",
            message=msg,
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id,
        )
        return {"success": True, "cart": cls.get_cart(db, user_id)}

    @classmethod
    def remove_cart_item(cls, db: Session, user_id: str, item_id: str) -> Dict[str, Any]:
        return cls.update_cart_item(db, user_id, item_id, 0)

    @classmethod
    def clear_cart(cls, db: Session, user_id: str):
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        deleted = db.query(CommerceCartItem).filter_by(user_id=user_id).delete()
        db.commit()
        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation="cart_clear",
            endpoint="/api/v1/nexus-commerce/cart/clear",
            message=f"Cleared {deleted} item(s) from cart for user {user_id}",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id,
        )

    @classmethod
    def checkout(
        cls,
        db: Session,
        user_id: str,
        shipping_address: str = "Demo Cloud VPC, US-East",
        payment_method: str = "MOCK_CARD",
    ) -> Dict[str, Any]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        cart_items = db.query(CommerceCartItem).filter_by(user_id=user_id).all()
        if not cart_items:
            return {"success": False, "status_code": 400, "error": "Cart is empty"}

        # 1. Fault Check: DATABASE_CONNECTION_POOL_EXHAUSTION
        db_fault = db.query(CommerceFaultConfig).filter_by(id="DATABASE_CONNECTION_POOL_EXHAUSTION", active=True).first()
        if db_fault:
            db_fault.triggered_count += 1
            db_fault.last_triggered_at = datetime.utcnow()
            db.commit()
            dur = (time.perf_counter() - start) * 1000.0 + 4500.0
            cls._emit_log(
                service="db-service",
                level="CRITICAL",
                operation="connection_acquisition",
                endpoint="/api/v1/nexus-commerce/checkout",
                message="FATAL: Connection pool exhausted (max_connections=50). Queue wait timeout > 5000ms. Aborting transaction.",
                duration_ms=dur,
                outcome="DB_POOL_EXHAUSTION",
                request_id=req_id,
            )
            cls._emit_log(
                service="order-service",
                level="ERROR",
                operation="order_checkout",
                endpoint="/api/v1/nexus-commerce/checkout",
                message="HTTP 504 Gateway Timeout: Downstream PostgreSQL cluster connection acquisition failed.",
                duration_ms=dur,
                outcome="TRANSACTION_ABORTED",
                request_id=req_id,
            )
            return {"success": False, "status_code": 500, "error": "Database Connection Pool Exhausted — SQL transaction timed out"}

        # 2. Fault Check: INVENTORY_RACE_CONDITION
        inv_fault = db.query(CommerceFaultConfig).filter_by(id="INVENTORY_RACE_CONDITION", active=True).first()
        if inv_fault:
            inv_fault.triggered_count += 1
            inv_fault.last_triggered_at = datetime.utcnow()
            db.commit()
            dur = (time.perf_counter() - start) * 1000.0 + 850.0
            cls._emit_log(
                service="order-service",
                level="ERROR",
                operation="inventory_lock",
                endpoint="/api/v1/nexus-commerce/checkout",
                message=f"Deadlock detected on product row lock: Transaction rollback initiated for user {user_id}",
                duration_ms=dur,
                outcome="DEADLOCK_ROLLBACK",
                request_id=req_id,
            )
            return {"success": False, "status_code": 500, "error": "Inventory contention deadlock — Row lock acquisition timed out"}

        # 3. Verify live stock availability
        for it in cart_items:
            if it.product.stock_quantity < it.quantity:
                return {"success": False, "status_code": 400, "error": f"Insufficient stock for {it.product.name}"}

        total_amount = sum(it.product.price * it.quantity for it in cart_items)
        items_summary = [
            {"product_id": it.product.id, "name": it.product.name, "sku": it.product.sku, "price": it.product.price, "qty": it.quantity}
            for it in cart_items
        ]

        order_num = f"ORD-{int(time.time())}-{uuid.uuid4().hex[:6].upper()}"
        order = CommerceOrder(
            order_number=order_num,
            user_id=user_id,
            total_amount=round(total_amount, 2),
            status="PENDING",
            items_json=json.dumps(items_summary),
            shipping_address=shipping_address,
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        # 4. Fault Check: PAYMENT_GATEWAY_OUTAGE
        psp_fault = db.query(CommerceFaultConfig).filter_by(id="PAYMENT_GATEWAY_OUTAGE", active=True).first()
        if psp_fault:
            psp_fault.triggered_count += 1
            psp_fault.last_triggered_at = datetime.utcnow()
            order.status = "FAILED"
            order.error_reason = "PSP Gateway Timeout (504)"
            payment = CommercePayment(
                order_id=order.id,
                amount=order.total_amount,
                status="TIMEOUT",
                payment_method=payment_method,
                error_details="Third-party payment gateway connection reset by peer after 5000ms",
            )
            db.add(payment)
            db.commit()
            dur = (time.perf_counter() - start) * 1000.0 + 5100.0
            cls._emit_log(
                service="payment-service",
                level="CRITICAL",
                operation="charge_card",
                endpoint="/api/v1/nexus-commerce/checkout",
                message=f"Payment gateway timeout on transaction for order {order_num} (${order.total_amount})",
                duration_ms=dur,
                outcome="PSP_TIMEOUT",
                request_id=req_id,
            )
            return {"success": False, "status_code": 500, "error": "Payment Gateway Timeout — Upstream PSP failed to respond", "order_id": order.id}

        # 5. API_LATENCY_BURST notice (degraded slow success)
        lat_fault = db.query(CommerceFaultConfig).filter_by(id="API_LATENCY_BURST", active=True).first()
        extra_lat = 0.0
        if lat_fault:
            lat_fault.triggered_count += 1
            lat_fault.last_triggered_at = datetime.utcnow()
            extra_lat = 1850.0
            cls._emit_log(
                service="api-gateway",
                level="WARN",
                operation="ingress_latency_spike",
                endpoint="/api/v1/nexus-commerce/checkout",
                message=f"High upstream gateway latency (+{extra_lat}ms) detected during checkout {order_num}",
                duration_ms=extra_lat,
                outcome="DEGRADED_LATENCY",
                request_id=req_id,
            )

        # Successful path
        order.status = "CONFIRMED"
        for it in cart_items:
            it.product.stock_quantity = max(0, it.product.stock_quantity - it.quantity)

        payment = CommercePayment(
            order_id=order.id,
            amount=order.total_amount,
            status="SUCCESS",
            payment_method=payment_method,
            gateway_txn_id=f"mock_txn_{uuid.uuid4().hex[:16]}",
        )
        db.add(payment)
        db.query(CommerceCartItem).filter_by(user_id=user_id).delete()
        db.commit()

        dur = (time.perf_counter() - start) * 1000.0 + extra_lat
        cls._emit_log(
            service="payment-service",
            level="INFO",
            operation="charge_card",
            endpoint="/api/v1/nexus-commerce/checkout",
            message=f"Simulated {payment_method} verified for order {order_num} (${order.total_amount:.2f}) via Txn {payment.gateway_txn_id}",
            duration_ms=dur * 0.4,
            outcome="SUCCESS",
            request_id=req_id,
        )
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation="order_checkout",
            endpoint="/api/v1/nexus-commerce/checkout",
            message=f"Order {order_num} successfully placed and confirmed for user {user_id}",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id,
        )
        return {
            "success": True,
            "order_number": order_num,
            "order_id": order.id,
            "total_amount": order.total_amount,
            "payment_method": payment_method,
            "gateway_txn_id": payment.gateway_txn_id,
            "status": "CONFIRMED",
            "items_count": len(items_summary),
        }

    @classmethod
    def list_orders(cls, db: Session, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        q = db.query(CommerceOrder).order_by(CommerceOrder.created_at.desc())
        if user_id:
            q = q.filter_by(user_id=user_id)
        orders = q.limit(20).all()
        return [
            {
                "id": o.id,
                "order_number": o.order_number,
                "user_id": o.user_id,
                "total_amount": o.total_amount,
                "status": o.status,
                "items": json.loads(o.items_json),
                "shipping_address": o.shipping_address,
                "created_at": o.created_at.isoformat() if o.created_at else None,
                "error_reason": o.error_reason,
            }
            for o in orders
        ]

    @classmethod
    def set_fault(cls, db: Session, fault_id: str, active: bool, failure_rate: float = 1.0) -> Dict[str, Any]:
        fault = db.query(CommerceFaultConfig).filter_by(id=fault_id).first()
        if not fault:
            fault = CommerceFaultConfig(id=fault_id, name=fault_id.replace("_", " ").title(), active=active, failure_rate=failure_rate)
            db.add(fault)
        else:
            fault.active = active
            fault.failure_rate = failure_rate
        db.commit()
        cls._emit_log(
            service="api-gateway",
            level="WARN" if active else "INFO",
            operation="fault_injection",
            endpoint="/api/v1/nexus-commerce/faults/inject",
            message=f"Fault '{fault_id}' toggled to {'ACTIVE' if active else 'INACTIVE'} (rate={failure_rate})",
            duration_ms=2.0,
            outcome="FAULT_ACTIVE" if active else "FAULT_CLEARED",
            request_id=f"req-{uuid.uuid4().hex[:10]}",
        )
        return {
            "fault_id": fault_id,
            "fault_type": fault_id,
            "active": fault.active,
            "error_rate": fault.failure_rate,
            "triggered_count": fault.triggered_count,
        }

    @classmethod
    def reset_all_faults(cls, db: Session) -> Dict[str, Any]:
        db.query(CommerceFaultConfig).update({"active": False})
        db.commit()
        cls._emit_log(
            service="api-gateway",
            level="INFO",
            operation="fault_recovery",
            endpoint="/api/v1/nexus-commerce/faults/reset",
            message="All controlled fault injections cleared; services restored to nominal operation",
            duration_ms=2.0,
            outcome="RECOVERED",
            request_id=f"req-{uuid.uuid4().hex[:10]}",
        )
        return {"status": "ALL_FAULTS_RESET"}

    @classmethod
    def get_fault_status(cls, db: Session) -> List[Dict[str, Any]]:
        faults = db.query(CommerceFaultConfig).all()
        return [
            {
                "id": f.id,
                "fault_type": f.id,
                "name": f.name,
                "description": FAULT_DESCRIPTIONS.get(f.id, f.name),
                "active": f.active,
                "error_rate": f.failure_rate,
                "triggered_count": f.triggered_count,
                "last_triggered_at": f.last_triggered_at.isoformat() if f.last_triggered_at else None,
            }
            for f in faults
        ]
