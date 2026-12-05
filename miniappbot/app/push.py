import json
import logging
import os
from typing import Any

from pywebpush import WebPushException, webpush

log = logging.getLogger("sotuvk.push")

# user_id -> {endpoint: subscription_dict}
_SUBSCRIPTIONS: dict[int, dict[str, dict[str, Any]]] = {}


def get_vapid_public_key() -> str:
    return (os.getenv("VAPID_PUBLIC_KEY") or "").strip()


def get_vapid_private_key() -> str:
    return (os.getenv("VAPID_PRIVATE_KEY") or "").strip()


def get_vapid_claims_sub() -> str:
    return (os.getenv("VAPID_CLAIMS_SUB") or "mailto:admin@sotuvk.uz").strip()


def save_subscription(user_id: int, subscription: dict[str, Any]) -> None:
    endpoint = str(subscription.get("endpoint") or "").strip()
    if not endpoint:
        raise ValueError("Subscription endpoint bo'sh bo'lishi mumkin emas")
    user_subs = _SUBSCRIPTIONS.setdefault(int(user_id), {})
    user_subs[endpoint] = subscription


def remove_subscription(user_id: int, endpoint: str) -> None:
    user_subs = _SUBSCRIPTIONS.get(int(user_id))
    if user_subs and endpoint in user_subs:
        del user_subs[endpoint]


def get_user_subscriptions(user_id: int) -> list[dict[str, Any]]:
    return list(_SUBSCRIPTIONS.get(int(user_id), {}).values())


def send_push_to_user(
    user_id: int,
    title: str,
    body: str,
    url: str = "/?tab=orders",
) -> dict[str, int]:
    private_key = get_vapid_private_key()
    if not private_key:
        log.warning("VAPID_PRIVATE_KEY sozlanmagan; push yuborilmadi")
        return {"sent": 0, "failed": 0}

    subs = get_user_subscriptions(user_id)
    if not subs:
        return {"sent": 0, "failed": 0}

    payload = json.dumps({"title": title, "body": body, "url": url}, ensure_ascii=False)
    claims = {"sub": get_vapid_claims_sub()}

    sent = 0
    failed = 0
    stale_endpoints: list[str] = []

    for sub in subs:
        endpoint = str(sub.get("endpoint") or "")
        try:
            webpush(
                subscription_info=sub,
                data=payload,
                vapid_private_key=private_key,
                vapid_claims=claims,
            )
            sent += 1
        except WebPushException as exc:
            failed += 1
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code in (404, 410) and endpoint:
                stale_endpoints.append(endpoint)
            log.warning("WebPush xatosi (user_id=%s): %s", user_id, exc)
        except Exception as exc:
            failed += 1
            log.warning("WebPush kutilmagan xato (user_id=%s): %s", user_id, exc)

    for ep in stale_endpoints:
        remove_subscription(user_id, ep)

    return {"sent": sent, "failed": failed}


def send_test_push(user_id: int) -> dict[str, int]:
    return send_push_to_user(
        user_id=user_id,
        title="Sotuvk — Sinov xabari",
        body="Web Push bildirishnomalari muvaffaqiyatli ishlayapti!",
        url="/?tab=orders",
    )


def notify_admins_new_order(admin_ids: list[int], order_id: str, total: Any) -> None:
    for admin_id in admin_ids:
        send_push_to_user(
            user_id=int(admin_id),
            title="Yangi buyurtma!",
            body=f"Buyurtma #{order_id} · Jami: {total}",
            url=f"/?tab=admin&order_id={order_id}",
        )


def notify_customer_order_status(user_id: int, order_id: str, status: str) -> None:
    send_push_to_user(
        user_id=int(user_id),
        title="Buyurtma holati yangilandi",
        body=f"Buyurtma #{order_id} holati: {status}",
        url=f"/?tab=orders&order_id={order_id}",
    )