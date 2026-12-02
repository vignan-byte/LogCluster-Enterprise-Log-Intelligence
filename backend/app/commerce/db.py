"""
NEXUS Commerce — Isolated Local Database Engine
Phase 9 Compliance: Lightweight, real local e-commerce database with genuine SQLite persistence.
Operates independently from LogCluster's log storage.
"""
import os
import hashlib
import uuid
from datetime import datetime
from pathlib import Path
from sqlalchemy import (
    create_engine, Column, String, Integer, Float, Boolean, DateTime, ForeignKey, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session

COMMERCE_DB_PATH = Path(__file__).resolve().parent / "nexus_commerce.db"
COMMERCE_DB_URL = os.getenv("NEXUS_COMMERCE_DB_URL") or f"sqlite:///{COMMERCE_DB_PATH}"

from app.db.session import create_configured_engine  # noqa: E402
commerce_engine = create_configured_engine(COMMERCE_DB_URL)
CommerceSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=commerce_engine)
CommerceBase = declarative_base()


class CommerceUser(CommerceBase):
    __tablename__ = "commerce_users"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)
    salt = Column(String(32), nullable=False)
    full_name = Column(String(100), nullable=False)
    role = Column(String(20), default="customer")
    created_at = Column(DateTime, default=datetime.utcnow)


class CommerceProduct(CommerceBase):
    __tablename__ = "commerce_products"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    sku = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False)
    category = Column(String(50), nullable=False, index=True)
    price = Column(Float, nullable=False)
    stock_quantity = Column(Integer, default=100)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class CommerceCartItem(CommerceBase):
    __tablename__ = "commerce_cart_items"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), nullable=False, index=True)
    product_id = Column(String(36), ForeignKey("commerce_products.id"), nullable=False)
    quantity = Column(Integer, default=1)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product = relationship("CommerceProduct")


class CommerceOrder(CommerceBase):
    __tablename__ = "commerce_orders"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    order_number = Column(String(32), unique=True, nullable=False, index=True)
    user_id = Column(String(36), nullable=False, index=True)
    total_amount = Column(Float, nullable=False)
    status = Column(String(30), default="PENDING")  # PENDING, CONFIRMED, FAILED, CANCELLED
    items_json = Column(Text, nullable=False)
    shipping_address = Column(String(255), nullable=True)
    error_reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class CommercePayment(CommerceBase):
    __tablename__ = "commerce_payments"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id = Column(String(36), ForeignKey("commerce_orders.id"), nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String(30), default="PENDING")  # SUCCESS, FAILED, TIMEOUT
    payment_method = Column(String(50), default="MOCK_GATEWAY")
    gateway_txn_id = Column(String(64), nullable=True)
    error_details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class CommerceFaultConfig(CommerceBase):
    __tablename__ = "commerce_faults"
    id = Column(String(64), primary_key=True)  # DATABASE_CONNECTION_POOL_EXHAUSTION, PAYMENT_GATEWAY_OUTAGE, etc.
    name = Column(String(100), nullable=False)
    active = Column(Boolean, default=False)
    failure_rate = Column(Float, default=1.0)
    last_triggered_at = Column(DateTime, nullable=True)
    triggered_count = Column(Integer, default=0)


def hash_password(password: str, salt: str) -> str:
    from app.core.security import hash_password_pbkdf2
    digest, _ = hash_password_pbkdf2(password, salt)
    return digest


def verify_commerce_password(password: str, salt: str, stored_hash: str) -> bool:
    from app.core.security import verify_password
    return verify_password(password, salt, stored_hash)


def init_commerce_db():
    """Initializes tables and seeds initial products and admin/demo users."""
    CommerceBase.metadata.create_all(bind=commerce_engine)
    session: Session = CommerceSessionLocal()
    try:
        # 1. Seed Products if empty
        if session.query(CommerceProduct).count() == 0:
            products = [
                CommerceProduct(
                    sku="CLOUD-S3-01",
                    name="Cloud Object Storage Standard",
                    category="Storage",
                    price=24.00,
                    stock_quantity=500,
                    description="Scalable S3-compatible multi-region object storage bucket."
                ),
                CommerceProduct(
                    sku="DB-PG-HA-02",
                    name="Managed PostgreSQL High-Availability",
                    category="Database",
                    price=149.00,
                    stock_quantity=80,
                    description="Multi-AZ replicated relational database with connection pooling."
                ),
                CommerceProduct(
                    sku="NET-K8S-LB-03",
                    name="Kubernetes Ingress & TLS Load Balancer",
                    category="Networking",
                    price=45.00,
                    stock_quantity=200,
                    description="High-throughput ingress controller with automated TLS termination."
                ),
                CommerceProduct(
                    sku="SEC-IAM-SSO-04",
                    name="Enterprise SSO & Identity Provider",
                    category="Security",
                    price=89.00,
                    stock_quantity=150,
                    description="OIDC/SAML single sign-on with role-based access control."
                ),
                CommerceProduct(
                    sku="CACHE-REDIS-05",
                    name="Redis Distributed Cache Cluster",
                    category="Cache",
                    price=39.00,
                    stock_quantity=300,
                    description="In-memory key-value caching tier for sub-millisecond query responses."
                ),
                CommerceProduct(
                    sku="EVENT-KAFKA-06",
                    name="Real-Time Telemetry Kafka Broker",
                    category="Messaging",
                    price=120.00,
                    stock_quantity=120,
                    description="Distributed event streaming pipeline for operational log ingestion."
                )
            ]
            session.add_all(products)

        # 2. Seed Demo User if empty
        if session.query(CommerceUser).filter_by(email="demo@nexus.local").first() is None:
            demo_salt = uuid.uuid4().hex[:16]
            demo_user = CommerceUser(
                email="demo@nexus.local",
                password_hash=hash_password("DemoPass123!", demo_salt),
                salt=demo_salt,
                full_name="NEXUS Enterprise Demo User",
                role="customer"
            )
            session.add(demo_user)

        # 3. Seed Fault Configurations if empty
        faults_init = [
            ("DATABASE_CONNECTION_POOL_EXHAUSTION", "Database Connection Pool Exhaustion"),
            ("PAYMENT_GATEWAY_OUTAGE", "Payment Gateway Timeout & Outage"),
            ("AUTH_BRUTE_FORCE_ATTACK", "Auth Brute-Force & Token Validation Storm"),
            ("INVENTORY_RACE_CONDITION", "Inventory Lock Contention & Transaction Rollback"),
            ("API_LATENCY_BURST", "API Gateway Upstream Latency Burst"),
        ]
        for f_id, f_name in faults_init:
            if session.query(CommerceFaultConfig).filter_by(id=f_id).first() is None:
                session.add(CommerceFaultConfig(id=f_id, name=f_name, active=False))

        session.commit()
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_commerce_db():
    db = CommerceSessionLocal()
    try:
        yield db
    finally:
        db.close()
