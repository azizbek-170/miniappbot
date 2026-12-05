"""Telegram Mini App initData tekshiruvi (HMAC-SHA256). Admin huquqi shu yerdan olingan user.id bo'yicha."""
import hashlib, hmac, json, time
from urllib.parse import parse_qsl, urlencode


class AuthError(Exception):
    pass


def validate_init_data(init_data: str, token: str, max_age: int = 86400) -> dict:
    if not init_data or not token:
        raise AuthError("initData yo'q")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    got = pairs.pop("hash", None)
    if not got:
        raise AuthError("hash yo'q")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, got):
        raise AuthError("imzo noto'g'ri")
    try:
        if time.time() - int(pairs.get("auth_date", "0")) > max_age:
            raise AuthError("initData eskirgan")
        user = json.loads(pairs["user"])
        user["id"] = int(user["id"])
    except (KeyError, ValueError, TypeError):
        raise AuthError("user ma'lumoti noto'g'ri")
    return user


def make_init_data(user: dict, token: str, auth_date: int | None = None) -> str:
    """Faqat testlar uchun: Telegram kabi imzolangan initData yasaydi."""
    pairs = {"auth_date": str(auth_date or int(time.time())), "user": json.dumps(user, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)
