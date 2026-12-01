"""
NEXUS Commerce — REST API Endpoints (Secured V6.2).
Supports user registration, login, logout, product browsing/search/details,
shopping cart CRUD, quantity updates, simulated checkout/payment, orders, inventory,
and controlled fault injection with structured live telemetry.
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.commerce.db import get_commerce_db, init_commerce_db
from app.commerce.service import CommerceService
from app.core.security import decode_access_token, get_current_user
from app.db.session import get_db
from app.models.user import RevokedToken, UserAccount

router = APIRouter()

try:
    init_commerce_db()
except Exception:
    pass


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)


class LoginRequest(BaseModel):
    email: str = Field(default="demo@nexus.local")
    password: str = Field(default="DemoPass123!")


class AddToCartRequest(BaseModel):
    user_id: Optional[str] = None
    product_id: str
    quantity: int = Field(default=1, ge=1, le=500)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=0, le=500)


class InventoryUpdateRequest(BaseModel):
    stock_quantity: int = Field(..., ge=0, le=100000)


class CheckoutRequest(BaseModel):
    user_id: Optional[str] = None
    shipping_address: str = Field(default="100 Enterprise Cloud Way, US-East")
    payment_method: str = Field(default="MOCK_CARD")


class FaultInjectRequest(BaseModel):
    fault_id: Optional[str] = None
    fault_type: Optional[str] = None
    active: bool = True
    error_rate: float = Field(default=1.0, ge=0.0, le=1.0)


def _get_commerce_actor(request: Request, main_db: Session = Depends(get_db)) -> dict:
    """
    Authenticates requests using a signed JWT issued by either /api/v1/auth/*
    or /api/v1/nexus-commerce/auth/*. Rejects missing, expired, or revoked tokens with 401.
    """
    auth_header = request.headers.get("Authorization") or ""
    if not auth_header.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required for commerce operations",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = auth_header[7:].strip()
    payload = decode_access_token(token, db=main_db)
    role = payload.get("role", "ANALYST")
    if role == "VIEWER":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewer role cannot perform commerce mutations")
    return {
        "user_id": payload["sub"],
        "email": payload.get("email", ""),
        "role": role,
    }


@router.get("/products")
def get_products(
    query: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_commerce_db),
):
    products = CommerceService.list_products(db, query=query, category=category)
    return [
        {
            "id": p.id,
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "price": p.price,
            "stock_quantity": p.stock_quantity,
            "description": p.description,
        }
        for p in products
    ]


@router.get("/products/{product_id}")
def get_product_detail(product_id: str, db: Session = Depends(get_commerce_db)):
    p = CommerceService.get_product_detail(db, product_id)
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    return {
        "id": p.id,
        "sku": p.sku,
        "name": p.name,
        "category": p.category,
        "price": p.price,
        "stock_quantity": p.stock_quantity,
        "description": p.description,
    }


@router.patch("/products/{product_id}/inventory")
def update_product_inventory(
    product_id: str,
    req: InventoryUpdateRequest,
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    res = CommerceService.update_inventory(db, product_id, req.stock_quantity, actor=actor["email"])
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_commerce_db)):
    if "@" not in req.email or "." not in req.email.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Valid email address required")
    res = CommerceService.register_user(db, req.email, req.password, req.full_name)
    if not res.get("success"):
        raise HTTPException(status_code=409, detail=res.get("error"))
    return res


@router.post("/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_commerce_db)):
    res = CommerceService.authenticate_user(db, req.email, req.password)
    if not res.get("authenticated"):
        raise HTTPException(status_code=401, detail=res.get("error", "Invalid credentials"))
    return res


@router.post("/auth/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    auth_header = request.headers.get("Authorization") or ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        try:
            payload = decode_access_token(token, db=db)
            jti = payload.get("jti")
            if jti and not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
                db.add(
                    RevokedToken(
                        jti=jti,
                        user_id=payload.get("sub"),
                        expires_at=datetime.utcfromtimestamp(int(payload.get("exp", 0))),
                    )
                )
                db.commit()
        except HTTPException:
            pass
    CommerceService._emit_log(
        service="auth-service",
        level="INFO",
        operation="user_logout",
        endpoint="/api/v1/nexus-commerce/auth/logout",
        message="Commerce customer session terminated",
        duration_ms=1.5,
        outcome="SUCCESS",
        request_id=f"req-{id(request) & 0xfffffff:x}",
    )
    return {"status": "LOGGED_OUT"}


@router.get("/cart")
def get_cart(
    user_id: Optional[str] = Query(None),
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    if user_id and user_id != actor["user_id"] and actor["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Cannot view another user's shopping cart")
    target_uid = user_id if (user_id and actor["role"] == "ADMIN") else actor["user_id"]
    return CommerceService.get_cart(db, target_uid)


@router.post("/cart/add")
def add_to_cart(
    req: AddToCartRequest,
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    if req.user_id and req.user_id != actor["user_id"] and actor["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Cannot mutate another user's shopping cart")
    target_uid = req.user_id if (req.user_id and actor["role"] == "ADMIN") else actor["user_id"]
    res = CommerceService.add_to_cart(db, target_uid, req.product_id, req.quantity)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@router.post("/cart/items")
def add_to_cart_alias(
    req: AddToCartRequest,
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    return add_to_cart(req, actor=actor, db=db)


@router.patch("/cart/items/{item_id}")
def update_cart_item(
    item_id: str,
    req: UpdateCartItemRequest,
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    res = CommerceService.update_cart_item(db, actor["user_id"], item_id, req.quantity)
    if not res.get("success"):
        raise HTTPException(status_code=res.get("status_code", 400), detail=res.get("error"))
    return res


@router.delete("/cart/items/{item_id}")
def remove_cart_item(
    item_id: str,
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    res = CommerceService.remove_cart_item(db, actor["user_id"], item_id)
    if not res.get("success"):
        raise HTTPException(status_code=res.get("status_code", 400), detail=res.get("error"))
    return res


@router.post("/cart/clear")
def clear_cart(
    user_id: Optional[str] = Query(None),
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    if user_id and user_id != actor["user_id"] and actor["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Cannot clear another user's cart")
    target_uid = user_id if (user_id and actor["role"] == "ADMIN") else actor["user_id"]
    CommerceService.clear_cart(db, target_uid)
    return {"status": "CART_CLEARED"}


@router.post("/checkout")
def checkout(
    req: CheckoutRequest,
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    if req.user_id and req.user_id != actor["user_id"] and actor["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Cannot checkout another user's cart")
    target_uid = req.user_id if (req.user_id and actor["role"] == "ADMIN") else actor["user_id"]
    res = CommerceService.checkout(
        db,
        target_uid,
        shipping_address=req.shipping_address,
        payment_method=req.payment_method,
    )
    if not res.get("success"):
        raise HTTPException(status_code=res.get("status_code", 500), detail=res.get("error"))
    return res


@router.get("/orders")
def list_orders(
    user_id: Optional[str] = Query(None),
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    if user_id and user_id != actor["user_id"] and actor["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Cannot inspect another user's orders")
    target_uid = user_id if (actor["role"] == "ADMIN" and user_id) else (None if actor["role"] == "ADMIN" else actor["user_id"])
    return CommerceService.list_orders(db, user_id=target_uid)


@router.get("/faults")
def get_faults(db: Session = Depends(get_commerce_db)):
    return CommerceService.get_fault_status(db)


@router.post("/faults/inject")
def inject_fault(
    req: FaultInjectRequest,
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    target_fault = req.fault_id or req.fault_type
    if not target_fault:
        raise HTTPException(status_code=422, detail="fault_id or fault_type is required")
    return CommerceService.set_fault(db, target_fault, req.active, failure_rate=req.error_rate)


@router.post("/faults")
def inject_fault_alias(
    req: FaultInjectRequest,
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    return inject_fault(req, actor=actor, db=db)


@router.post("/faults/reset")
def reset_faults(
    actor: dict = Depends(_get_commerce_actor),
    db: Session = Depends(get_commerce_db),
):
    return CommerceService.reset_all_faults(db)
