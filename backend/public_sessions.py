"""Anonymous, signed short-lived free-access cookies; no identity registration."""
import hashlib
import hmac
import re
import secrets
import time

COOKIE_NAME = "synaptix_free"
COOKIE_PATH = "/api/chat"  # same-origin HTTPS gateway only
TTL_SECONDS = 86400


def valid_key(key):
    return isinstance(key, str) and bool(re.fullmatch(r"[0-9a-f]{64}", key))


def _sign(key, message):
    return hmac.new(bytes.fromhex(key), message.encode("ascii"), hashlib.sha256).hexdigest()


def issue_token(key, *, now=None):
    if not valid_key(key):
        raise ValueError("Invalid free-session signing key.")
    expires = int(time.time() if now is None else now) + TTL_SECONDS
    message = f"v1.{expires}.{secrets.token_hex(16)}"
    return f"{message}.{_sign(key, message)}"


def session_digest(key, token, *, now=None):
    if not valid_key(key) or not isinstance(token, str) or not 1 <= len(token) <= 256:
        return None
    if not re.fullmatch(r"v1\.[0-9]{1,12}\.[a-f0-9]{32}\.[a-f0-9]{64}", token):
        return None
    version, expires, nonce, signature = token.split(".")
    timestamp = int(time.time() if now is None else now)
    if not timestamp < int(expires) <= timestamp + TTL_SECONDS:
        return None
    if not hmac.compare_digest(signature, _sign(key, f"{version}.{expires}.{nonce}")):
        return None
    return hashlib.sha256(token.encode("ascii")).hexdigest()
