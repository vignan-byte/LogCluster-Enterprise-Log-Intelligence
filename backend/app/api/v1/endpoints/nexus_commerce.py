"""
NEXUS Commerce — REST API Endpoints
Phase 9 Compliance: Enables live classroom demonstration of a real functional e-commerce storefront,
local transactional database operations, controlled failure modes, and authentic log telemetry.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.commerce.db import get_commerce_db, init_commerce_db
from app.commerce.service import CommerceService

router = APIRouter()

# Auto-initialize commerce DB on startup
try:
    init_commerce_db()
except Exception:
    pass


class LoginRequest(BaseModel):
    email: str = Field(default="demo@nexus.local")
    password: str = Field(default="DemoPass123!")


class AddToCartRequest(BaseModel):
    user_id: str = Field(default="demo-user-id")
    product_id: str
    quantity: int = Field(default=1, ge=1)


class CheckoutRequest(BaseModel):
    user_id: str = Field(default="demo-user-id")
    shipping_address: str = Field(default="100 Enterprise Cloud Way, US-East")


class FaultInjectRequest(BaseModel):
    fault_id: str
    active: bool = True


@router.get("/products")
def get_products(
    query: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_commerce_db)
):
    """Lists enterprise cloud products with real-time stock levels."""
    products = CommerceService.list_products(db, query=query, category=category)
    return [
        {
            "id": p.id,
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "price": p.price,
            "stock_quantity": p.stock_quantity,
            "description": p.description
        }
        for p in products
    ]


@router.post("/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_commerce_db)):
    """Authenticates demo user and verifies password against salted SHA-256 hash."""
    res = CommerceService.authenticate_user(db, req.email, req.password)
    if not res.get("authenticated"):
        raise HTTPException(status_code=401, detail=res.get("error", "Invalid credentials"))
    return res


@router.get("/cart")
def get_cart(user_id: str = Query("demo-user-id"), db: Session = Depends(get_commerce_db)):
    """Retrieves current user shopping cart."""
    return CommerceService.get_cart(db, user_id)


@router.post("/cart/add")
def add_to_cart(req: AddToCartRequest, db: Session = Depends(get_commerce_db)):
    """Adds item to shopping cart and logs order-service mutation."""
    res = CommerceService.add_to_cart(db, req.user_id, req.product_id, req.quantity)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@router.post("/cart/clear")
def clear_cart(user_id: str = Query("demo-user-id"), db: Session = Depends(get_commerce_db)):
    """Empties user shopping cart."""
    CommerceService.clear_cart(db, user_id)
    return {"status": "CART_CLEARED"}


@router.post("/checkout")
def checkout(req: CheckoutRequest, db: Session = Depends(get_commerce_db)):
    """Executes order placement, stock deduction, and mock PSP payment."""
    res = CommerceService.checkout(db, req.user_id, req.shipping_address)
    if not res.get("success"):
        raise HTTPException(status_code=500, detail=res.get("error"))
    return res


@router.get("/orders")
def list_orders(user_id: Optional[str] = Query(None), db: Session = Depends(get_commerce_db)):
    """Lists persisted customer orders."""
    return CommerceService.list_orders(db, user_id=user_id)


@router.get("/faults")
def get_faults(db: Session = Depends(get_commerce_db)):
    """Returns status of all controlled fault injection configurations."""
    return CommerceService.get_fault_status(db)


@router.post("/faults/inject")
def inject_fault(req: FaultInjectRequest, db: Session = Depends(get_commerce_db)):
    """Enables or disables controlled failure mode."""
    return CommerceService.set_fault(db, req.fault_id, req.active)


@router.post("/faults/reset")
def reset_faults(db: Session = Depends(get_commerce_db)):
    """Restores all services to healthy nominal state."""
    return CommerceService.reset_all_faults(db)
