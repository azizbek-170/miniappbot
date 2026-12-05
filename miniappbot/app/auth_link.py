import secrets
import time
from typing import Any

OTP_TTL_SECONDS = 300  # 5 daqiqa
SESSION_TTL_SECONDS = 60 * 60 * 24 * 30  # 30 kun

# code -> {"user_id": int, "ism": str, "is_admin": bool, "expires_at": float, "used": bool}
_OTP_CODES: dict[str, dict[str, Any]] = {}

# token -> {"user_id": int, "ism": str, "is_admin": bool, "expires_at": float}
_PWA_SESSIONS: dict[str, dict[str, Any]] = {}


def create_otp_code(user_id: int, ism: str = "", is_admin: bool = False) -> tuple[str, int]:
    now = time.time()
    # Muddati o'tgan kodlarni tozalash
    expired = [k for k, v in _OTP_CODES.items() if v["expires_at"] <= now or v["used"]]
    for k in expired:
        del _OTP_CODES[k]

    code = f"{secrets.randbelow(900000) + 100000}"
    _OTP_CODES[code] = {
        "user_id": int(user_id),
        "ism": str(ism or f"Foydalanuvchi {user_id}"),
        "is_admin": bool(is_admin),
        "expires_at": now + OTP_TTL_SECONDS,
        "used": False,
    }
    return code, OTP_TTL_SECONDS


def verify_otp_and_create_session(code: str) -> dict[str, Any]:
    clean_code = str(code or "").strip()
    if not clean_code:
        raise ValueError("Bir martalik kod kiritilmadi")

    entry = _OTP_CODES.get(clean_code)
    if not entry:
        raise ValueError("Noto'g'ri yoki topilmagan bir martalik kod")

    if entry["used"]:
        raise ValueError("Bu bir martalik kod allaqachon ishlatilgan")

    now = time.time()
    if entry["expires_at"] <= now:
        del _OTP_CODES[clean_code]
        raise ValueError("Bir martalik kodning amal qilish muddati tugagan")

    # Kod faqat bir marta ishlatiladi
    entry["used"] = True
    del _OTP_CODES[clean_code]

    token = secrets.token_urlsafe(32)
    session_data = {
        "user_id": entry["user_id"],
        "ism": entry["ism"],
        "is_admin": entry["is_admin"],
        "expires_at": now + SESSION_TTL_SECONDS,
    }
    _PWA_SESSIONS[token] = session_data

    return {
        "token": token,
        "user_id": session_data["user_id"],
        "ism": session_data["ism"],
        "is_admin": session_data["is_admin"],
    }


def get_pwa_session(token: str) -> dict[str, Any] | None:
    clean = str(token or "").strip()
    if not clean:
        return None
    sess = _PWA_SESSIONS.get(clean)
    if not sess:
        return None
    if sess["expires_at"] <= time.time():
        del _PWA_SESSIONS[clean]
        return None
    return sess


def revoke_pwa_session(token: str) -> None:
    clean = str(token or "").strip()
    if clean in _PWA_SESSIONS:
        del _PWA_SESSIONS[clean]