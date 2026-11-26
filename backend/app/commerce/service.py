"""
NEXUS Commerce — Core Service & Telemetry Emitter
Phase 9 Compliance: Executes genuine local e-commerce transactions, handles controlled local
fault injection, and emits operational logs to LogCluster's Live Ingest stream.
"""
import time
import uuid
import json
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.commerce.db import (
    CommerceUser, CommerceProduct, CommerceCartItem, CommerceOrder,
    CommercePayment, CommerceFaultConfig, hash_password
)
from app.services.live_ingest_service import LiveIngestService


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
        extra: Optional[Dict[str, Any]] = None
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
            "message": f"[{service}] {operation}: {message}"
        }
        if extra:
            log_event.update(extra)
        # Push to LogCluster live buffer for real-time anomaly detection and incident correlation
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
            q = q.filter(CommerceProduct.category == category)
        if query:
            q = q.filter(CommerceProduct.name.ilike(f"%{query}%"))
        products = q.all()
        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation="catalog_query",
            endpoint="/api/v1/nexus-commerce/products",
            message=f"Queried product catalog (found {len(products)} items)",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id
        )
        return products

    @classmethod
    def authenticate_user(cls, db: Session, email: str, password: str) -> Dict[str, Any]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        
        # Check active fault: AUTH_BRUTE_FORCE_ATTACK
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
                request_id=req_id
            )
            return {"authenticated": False, "error": "Authentication service rejected credential — Brute force storm active"}

        user = db.query(CommerceUser).filter_by(email=email).first()
        if not user or user.password_hash != hash_password(password, user.salt):
            dur = (time.perf_counter() - start) * 1000.0
            cls._emit_log(
                service="auth-service",
                level="WARN",
                operation="user_login",
                endpoint="/api/v1/nexus-commerce/auth/login",
                message=f"Failed login attempt for user email '{email}'",
                duration_ms=dur,
                outcome="INVALID_CREDENTIALS",
                request_id=req_id
            )
            return {"authenticated": False, "error": "Invalid email or password"}

        dur = (time.perf_counter() - start) * 1000.0
        token = f"demo-jwt-{uuid.uuid4().hex}"
        cls._emit_log(
            service="auth-service",
            level="INFO",
            operation="user_login",
            endpoint="/api/v1/nexus-commerce/auth/login",
            message=f"User '{user.email}' authenticated successfully (Role: {user.role})",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id
        )
        return {
            "authenticated": True,
            "token": token,
            "user": {
                "id": user.id,
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role
            }
        }

    @classmethod
    def get_cart(cls, db: Session, user_id: str) -> List[Dict[str, Any]]:
        items = db.query(CommerceCartItem).filter_by(user_id=user_id).all()
        res = []
        for it in items:
            p = it.product
            res.append({
                "cart_item_id": it.id,
                "product_id": p.id,
                "name": p.name,
                "sku": p.sku,
                "price": p.price,
                "quantity": it.quantity,
                "subtotal": round(p.price * it.quantity, 2)
            })
        return res

    @classmethod
    def add_to_cart(cls, db: Session, user_id: str, product_id: str, quantity: int = 1) -> Dict[str, Any]:
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        product = db.query(CommerceProduct).filter_by(id=product_id).first()
        if not product:
            return {"success": False, "error": "Product not found"}

        existing = db.query(CommerceCartItem).filter_by(user_id=user_id, product_id=product_id).first()
        if existing:
            existing.quantity += quantity
        else:
            item = CommerceCartItem(user_id=user_id, product_id=product_id, quantity=quantity)
            db.add(item)
        db.commit()

        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation="cart_mutation",
            endpoint="/api/v1/nexus-commerce/cart",
            message=f"Added {quantity}x '{product.name}' (SKU: {product.sku}) to cart for user {user_id}",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id
        )
        return {"success": True, "cart": cls.get_cart(db, user_id)}

    @classmethod
    def clear_cart(cls, db: Session, user_id: str):
        db.query(CommerceCartItem).filter_by(user_id=user_id).delete()
        db.commit()

    @classmethod
    def checkout(cls, db: Session, user_id: str, shipping_address: str = "Demo Cloud VPC, US-East") -> Dict[str, Any]:
        """
        Executes real checkout transaction across Inventory, Orders, and Mock Payment.
        Controlled local faults are tested here.
        """
        start = time.perf_counter()
        req_id = f"req-{uuid.uuid4().hex[:10]}"
        cart_items = db.query(CommerceCartItem).filter_by(user_id=user_id).all()
        if not cart_items:
            return {"success": False, "error": "Cart is empty"}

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
                request_id=req_id
            )
            cls._emit_log(
                service="order-service",
                level="ERROR",
                operation="order_checkout",
                endpoint="/api/v1/nexus-commerce/checkout",
                message="HTTP 504 Gateway Timeout: Downstream PostgreSQL cluster connection acquisition failed.",
                duration_ms=dur,
                outcome="TRANSACTION_ABORTED",
                request_id=req_id
            )
            return {"success": False, "error": "Database Connection Pool Exhausted — SQL transaction timed out"}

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
                request_id=req_id
            )
            return {"success": False, "error": "Inventory contention deadlock — Row lock acquisition timed out"}

        # Calculate totals
        total_amount = sum(it.product.price * it.quantity for it in cart_items)
        items_summary = [
            {"product_id": it.product.id, "name": it.product.name, "sku": it.product.sku, "price": it.product.price, "qty": it.quantity}
            for it in cart_items
        ]

        # Create Order
        order_num = f"ORD-{int(time.time())}-{uuid.uuid4().hex[:6].upper()}"
        order = CommerceOrder(
            order_number=order_num,
            user_id=user_id,
            total_amount=round(total_amount, 2),
            status="PENDING",
            items_json=json.dumps(items_summary),
            shipping_address=shipping_address
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        # 3. Fault Check: PAYMENT_GATEWAY_OUTAGE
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
                error_details="Third-party payment gateway connection reset by peer after 5000ms"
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
                request_id=req_id
            )
            return {"success": False, "error": "Payment Gateway Timeout — Upstream PSP failed to respond", "order_id": order.id}

        # Successful path
        order.status = "CONFIRMED"
        # Deduct stock
        for it in cart_items:
            it.product.stock_quantity = max(0, it.product.stock_quantity - it.quantity)

        payment = CommercePayment(
            order_id=order.id,
            amount=order.total_amount,
            status="SUCCESS",
            gateway_txn_id=f"txn_{uuid.uuid4().hex[:16]}"
        )
        db.add(payment)
        # Clear cart
        db.query(CommerceCartItem).filter_by(user_id=user_id).delete()
        db.commit()

        dur = (time.perf_counter() - start) * 1000.0
        cls._emit_log(
            service="payment-service",
            level="INFO",
            operation="charge_card",
            endpoint="/api/v1/nexus-commerce/checkout",
            message=f"Payment verified for order {order_num} (${order.total_amount:.2f}) via Txn {payment.gateway_txn_id}",
            duration_ms=dur * 0.4,
            outcome="SUCCESS",
            request_id=req_id
        )
        cls._emit_log(
            service="order-service",
            level="INFO",
            operation="order_checkout",
            endpoint="/api/v1/nexus-commerce/checkout",
            message=f"Order {order_num} successfully placed and confirmed for user {user_id}",
            duration_ms=dur,
            outcome="SUCCESS",
            request_id=req_id
        )
        return {
            "success": True,
            "order_number": order_num,
            "order_id": order.id,
            "total_amount": order.total_amount,
            "status": "CONFIRMED",
            "items_count": len(items_summary)
        }

    @classmethod
    def list_orders(cls, db: Session, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        q = db.query(CommerceOrder).order_by(CommerceOrder.created_at.desc())
        if user_id:
            q = q.filter_by(user_id=user_id)
        orders = q.limit(20).all()
        res = []
        for o in orders:
            res.append({
                "id": o.id,
                "order_number": o.order_number,
                "total_amount": o.total_amount,
                "status": o.status,
                "items": json.loads(o.items_json),
                "created_at": o.created_at.isoformat() if o.created_at else None,
                "error_reason": o.error_reason
            })
        return res

    @classmethod
    def set_fault(cls, db: Session, fault_id: str, active: bool) -> Dict[str, Any]:
        fault = db.query(CommerceFaultConfig).filter_by(id=fault_id).first()
        if not fault:
            fault = CommerceFaultConfig(id=fault_id, name=fault_id, active=active)
            db.add(fault)
        else:
            fault.active = active
        db.commit()
        return {"fault_id": fault_id, "active": fault.active, "triggered_count": fault.triggered_count}

    @classmethod
    def reset_all_faults(cls, db: Session) -> Dict[str, Any]:
        db.query(CommerceFaultConfig).update({"active": False})
        db.commit()
        return {"status": "ALL_FAULTS_RESET"}

    @classmethod
    def get_fault_status(cls, db: Session) -> List[Dict[str, Any]]:
        faults = db.query(CommerceFaultConfig).all()
        return [
            {
                "id": f.id,
                "name": f.name,
                "active": f.active,
                "triggered_count": f.triggered_count,
                "last_triggered_at": f.last_triggered_at.isoformat() if f.last_triggered_at else None
            }
            for f in faults
        ]
