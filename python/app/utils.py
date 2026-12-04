from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime

SALT = "$0q#Ag%#0xN9+KuB"  # must match Java MD5Util


EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9_+&*-]+(?:\.[a-zA-Z0-9_+&*-]+)*@(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,7}$")


def password_error(password: str) -> str:
    if len(password) < 8:
        return "密码至少需要 8 个字符"
    if len(password) > 128:
        return "密码最多允许 128 个字符"
    if not re.search(r"[A-Z]", password):
        return "密码需要包含大写英文字母"
    if not re.search(r"[a-z]", password):
        return "密码需要包含小写英文字母"
    return ""


def encrypt_md5(input_str: str) -> str:
    # Re-implement backend-system MD5Util.encryptMD5 exactly.
    mixed = "".join(ch + SALT[i % 16] for i, ch in enumerate(input_str))
    return hashlib.md5(mixed.encode("utf-8")).hexdigest()


def new_token() -> str:
    return str(uuid.uuid4())


def parse_maybe_datetime(value: str | None) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not value:
        return None
    s = value.strip()
    if not s:
        return None

    # Layui date-picker may provide ISO strings; admin UI also converts to "YYYY-MM-DD HH:MM:SS".
    # Support both.
    try:
        # Handle trailing Z
        if s.endswith("Z"):
            return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
        return datetime.fromisoformat(s)
    except Exception:
        pass

    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
    ):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            continue

    return None


def mask_equip_id(equip_id_md5: str) -> str:
    if equip_id_md5 is None:
        return ""
    s = str(equip_id_md5)
    if len(s) <= 6:
        return s
    return s[:3] + "******" + s[-3:]


def hash_password(password: str) -> str:
    from hashlib import scrypt
    from secrets import token_hex

    salt = token_hex(16)
    digest = scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=3,
                    maxmem=64 * 1024 * 1024, dklen=24)
    return "$".join(("scrypt", salt, digest.hex()))


def password_matches(password: str, encoded: str) -> bool:
    from hashlib import scrypt
    from hmac import compare_digest

    if not encoded or len(password) > 256:
        return False
    if not encoded.startswith("scrypt$"):
        return compare_digest(encrypt_md5(password), encoded)
    _, salt, digest = encoded.split("$")
    candidate = scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=3,
                       maxmem=64 * 1024 * 1024, dklen=24)
    return compare_digest(candidate.hex(), digest)
