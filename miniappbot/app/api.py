import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from . import auth_link, config, events, push, store
from .security import AuthError, validate_init_data

log = logging.getLogger("sotuvk.api")
router = APIRouter(prefix="/api")


def current_user(authorization: str | None = Header(None)) -> dict:
    if not authorization:
        raise HTTPException(401, "Avtorizatsiya talab qilinadi")

    if authorization.startswith("tma "):
        try:
            user = validate_init_data(authorization[4:], config.BOT_TOKEN)
        except AuthError:
            raise HTTPException(401, "Avtorizatsiya xatosi")
        user["is_admin"] = user["id"] in config.ADMIN_IDS  # faqat serverda aniqlanadi
        store.upsert_user(user)
        return user

    if authorization.startswith("Bearer "):
        token = authorization[7:].strip()
        sess = auth_link.get_pwa_session(token)
        if not sess:
            raise HTTPException(401, "PWA sessiyasi yaroqsiz yoki muddati tugagan")
        user_id = int(sess["user_id"])
        is_admin = user_id in config.ADMIN_IDS  # faqat serverda aniqlanadi
        ism = str(sess.get("ism") or f"Foydalanuvchi {user_id}")
        user = {
            "id": user_id,
            "first_name": ism,
            "last_name": "",
            "username": "",
            "is_admin": is_admin,
        }
        store.upsert_user(user)
        return user

    raise HTTPException(401, "Telegram orqali yoki PWA kodi bilan kiring")


def admin_user(user: dict = Depends(current_user)) -> dict:
    if not user["is_admin"]:
        raise HTTPException(403, "Faqat admin uchun")
    return user


class CartIn(BaseModel):
    product_id: int
    razmer: str = Field(max_length=20)
    miqdor: int = Field(ge=0, le=50)


class CheckoutIn(BaseModel):
    idem_key: str = Field(min_length=8, max_length=64)
    ism: str = Field(max_length=60)
    telefon: str = Field(max_length=30)
    manzil: str = Field(max_length=200)
    izoh: str = Field(default="", max_length=300)


class StatusIn(BaseModel):
    holat: str


class KindIn(BaseModel):
    tur: str


class OtpVerifyIn(BaseModel):
    code: str = Field(min_length=4, max_length=16)


class PushSubscribeIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2000)
    expirationTime: Any | None = None
    keys: dict[str, str]


@router.post("/pwa/auth/verify")
def pwa_auth_verify(b: OtpVerifyIn):
    try:
        sess = auth_link.verify_otp_and_create_session(b.code)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    is_admin = int(sess["user_id"]) in config.ADMIN_IDS
    return {
        "token": sess["token"],
        "user": {
            "id": sess["user_id"],
            "ism": sess["ism"],
            "is_admin": is_admin,
        },
    }


@router.get("/push/vapid-public-key")
def push_vapid_public_key():
    key = push.get_vapid_public_key()
    if not key:
        raise HTTPException(503, "VAPID_PUBLIC_KEY sozlanmagan")
    return {"public_key": key}


@router.post("/push/subscribe")
def push_subscribe(b: PushSubscribeIn, u: dict = Depends(current_user)):
    push.save_subscription(int(u["id"]), b.model_dump())
    return {"ok": True}


@router.post("/push/test")
def push_test(u: dict = Depends(current_user)):
    result = push.send_test_push(int(u["id"]))
    if result["sent"] == 0 and result["failed"] == 0:
        raise HTTPException(400, "Avval bildirishnomalarga obuna bo'ling")
    return {"ok": True, **result}


@router.get("/me")
def me(u: dict = Depends(current_user)):
    return {"id": u["id"], "ism": u.get("first_name", ""), "is_admin": u["is_admin"]}


@router.get("/catalog")
def catalog(u: dict = Depends(current_user)):
    return store.catalog()


@router.get("/cart")
def cart(u: dict = Depends(current_user)):
    return store.cart_get(u["id"])


@router.put("/cart")
def cart_put(b: CartIn, u: dict = Depends(current_user)):
    return store.cart_set(u["id"], b.product_id, b.razmer, b.miqdor)


@router.post("/checkout")
async def checkout(b: CheckoutIn, u: dict = Depends(current_user)):
    order, created = store.place_order(u["id"], b.ism, b.telefon, b.manzil, b.izoh, b.idem_key, "miniapp")
    if created:
        await events.fire("order_created", order)
    return {"order": order, "created": created}


@router.get("/orders")
def my_orders(u: dict = Depends(current_user)):
    return store.orders_list(uid=u["id"])


@router.get("/orders/{oid}")
def order_one(oid: str, u: dict = Depends(current_user)):
    return store.order_get(oid, u["id"], u["is_admin"])


@router.get("/admin/analytics")
def admin_analytics(u: dict = Depends(admin_user)):
    return store.analytics()


@router.get("/admin/orders")
def admin_orders(holat: str = "", tur: str = "", u: dict = Depends(admin_user)):
    return store.orders_list(holat=holat, tur=tur)


@router.post("/admin/orders/{oid}/status")
async def admin_status(oid: str, b: StatusIn, u: dict = Depends(admin_user)):
    order, changed = store.set_status(oid, b.holat)
    if changed:
        await events.fire("status_changed", order)
    return order


@router.post("/admin/orders/{oid}/kind")
def admin_kind(oid: str, b: KindIn, u: dict = Depends(admin_user)):
    return store.set_kind(oid, b.tur)