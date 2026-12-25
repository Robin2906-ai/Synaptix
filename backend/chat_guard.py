"""Single-process invitation access and request limits.

Only configured token digests and ephemeral counters live in memory. This is
not account authentication, a shared multi-worker limiter, or a billing cap.
"""
from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache
import hashlib
import hmac
import os
import re
from threading import Lock
import time

MAX_INVITATIONS = 100


class GuardError(Exception):
    def __init__(self, status, message, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def _integer(name, default, low, high):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        raise ValueError(f"Invalid {name} configuration.") from None
    if not low <= value <= high:
        raise ValueError(f"Invalid {name} configuration.")
    return value


def invitation_digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def valid_token(token):
    return 32 <= len(token) <= 256 and token.isascii() and all(33 <= ord(c) <= 126 for c in token)


@dataclass(frozen=True)
class ChatPolicy:
    token: str = field(default="", repr=False)
    per_minute: int = 12
    per_day: int = 100
    concurrent: int = 2
    invitation_hashes: tuple[str, ...] = field(default=(), repr=False)
    invite_per_minute: int = 4
    invite_per_day: int = 20
    invite_concurrent: int = 1
    public_session_key: str = field(default="", repr=False)
    free_passes_per_day: int = 40

    def __post_init__(self):
        if self.public_session_key:
            from public_sessions import valid_key
            if not valid_key(self.public_session_key) or self.token or self.invitation_hashes:
                raise ValueError("Invalid public free-access configuration.")
        if self.free_passes_per_day <= 0:
            raise ValueError("Invalid free pass limit.")
        if self.token and not valid_token(self.token):
            raise ValueError("Invalid beta token configuration.")
        hashes = self.invitation_hashes
        if (len(hashes) > MAX_INVITATIONS or len(set(hashes)) != len(hashes)
                or any(not re.fullmatch(r"[a-f0-9]{64}", digest) for digest in hashes)):
            raise ValueError("Invalid invitation digest configuration.")
        if self.token and hashes:
            raise ValueError("Configure either a shared key or individual invitations, not both.")
        if any(value <= 0 for value in (self.per_minute, self.per_day, self.concurrent,
                                       self.invite_per_minute, self.invite_per_day, self.invite_concurrent)):
            raise ValueError("Request limits must be positive.")

    @classmethod
    def from_env(cls):
        mode = os.getenv("SYNAPTIX_DEPLOYMENT_MODE", "local").strip().lower()
        if mode not in {"local", "beta", "pilot", "public"}:
            raise ValueError("Invalid deployment mode.")
        token = os.getenv("SYNAPTIX_BETA_TOKEN", "").strip()
        raw = os.getenv("SYNAPTIX_INVITE_TOKEN_HASHES", "").strip()
        hashes = tuple(part.strip() for part in raw.split(",")) if raw else ()
        if mode == "beta" and not (token or hashes):
            raise ValueError("Beta access is not configured.")
        if mode == "pilot" and (token or not hashes):
            raise ValueError("Pilot mode requires individual invitation digests.")
        public_key = os.getenv("SYNAPTIX_PUBLIC_SESSION_KEY", "").strip() if mode == "public" else ""
        if mode == "public" and (not public_key or token or hashes):
            raise ValueError("Public free-access mode requires a signing key and no invitation keys.")
        return cls(
            token=token,
            invitation_hashes=hashes,
            per_minute=_integer("SYNAPTIX_CHAT_PER_MINUTE", 12, 1, 120),
            per_day=_integer("SYNAPTIX_CHAT_PER_DAY", 100, 1, 10000),
            concurrent=_integer("SYNAPTIX_CHAT_CONCURRENT", 2, 1, 16),
            invite_per_minute=_integer("SYNAPTIX_FREE_SESSION_PER_MINUTE", 1, 1, 10) if public_key else _integer("SYNAPTIX_INVITE_PER_MINUTE", 4, 1, 120),
            invite_per_day=_integer("SYNAPTIX_FREE_SESSION_PER_DAY", 3, 1, 50) if public_key else _integer("SYNAPTIX_INVITE_PER_DAY", 20, 1, 10000),
            invite_concurrent=1 if public_key else _integer("SYNAPTIX_INVITE_CONCURRENT", 1, 1, 16),
            public_session_key=public_key,
            free_passes_per_day=_integer("SYNAPTIX_FREE_PASSES_PER_DAY", 40, 1, 1000),
        )


@dataclass
class _Counter:
    times: deque = field(default_factory=deque)
    active: int = 0

    def check(self, now, per_minute, per_day, concurrent):
        while self.times and now - self.times[0] >= 86400:
            self.times.popleft()
        if len(self.times) >= per_day:
            remaining = max(1, int(86400 - (now - self.times[0])) + 1)
            raise GuardError(429, "Daily chat limit reached. Try again later.", remaining)
        recent = [t for t in self.times if now - t < 60]
        if len(recent) >= per_minute:
            remaining = max(1, int(60 - (now - recent[0])) + 1)
            raise GuardError(429, "Chat rate limit reached. Try again shortly.", remaining)
        if self.active >= concurrent:
            raise GuardError(429, "Synaptix is busy. Try again shortly.", 3)

    def charge(self, now):
        self.times.append(now)
        self.active += 1


class Lease:
    def __init__(self, gate, counters):
        self._gate = gate
        self._counters = counters
        self._released = False

    def release(self):
        with self._gate._lock:
            if not self._released:
                self._released = True
                for counter in self._counters:
                    counter.active -= 1


class ChatGate:
    def __init__(self, policy, *, clock=time.monotonic):
        self.policy = policy
        self._clock = clock
        self._lock = Lock()
        self._global = _Counter()
        self._invitations = {digest: _Counter() for digest in policy.invitation_hashes}

    def ready(self):
        return True

    def _authorize(self, authorization):
        if self.policy.public_session_key:
            from public_sessions import session_digest
            scheme, separator, supplied = (authorization or "").partition(" ")
            digest = session_digest(self.policy.public_session_key, supplied) if scheme.lower() == "bearer" and separator else None
            if digest is None:
                raise GuardError(401, "Free access session is invalid.")
            return digest
        if not (self.policy.token or self._invitations):
            return None
        scheme, separator, supplied = (authorization or "").partition(" ")
        if scheme.lower() == "bearer" and separator and valid_token(supplied):
            if self.policy.token and hmac.compare_digest(supplied, self.policy.token):
                return None
            if self._invitations:
                supplied_digest = invitation_digest(supplied)
                matched = None
                # Check every configured digest, even after a match.
                for digest in self._invitations:
                    if hmac.compare_digest(supplied_digest, digest):
                        matched = digest
                if matched is not None:
                    return matched
        raise GuardError(401, "A valid Synaptix beta access key is required.")

    def acquire(self, authorization=None):
        if self.policy.public_session_key:
            raise GuardError(503, "Free access requires durable usage limits.")
        invite = self._authorize(authorization)
        with self._lock:
            now = self._clock()
            p = self.policy
            self._global.check(now, p.per_minute, p.per_day, p.concurrent)
            counters = [self._global]
            if invite is not None:
                counter = self._invitations[invite]
                counter.check(now, p.invite_per_minute, p.invite_per_day, p.invite_concurrent)
                counters.append(counter)
            # Charge only after every limit passed, atomically.
            for counter in counters:
                counter.charge(now)
            return Lease(self, counters)


_initialization_lock = Lock()


@lru_cache(maxsize=1)
def _load_chat_gate():
    policy = ChatPolicy.from_env()
    storage = os.getenv("SYNAPTIX_CHAT_LIMIT_STORAGE", "memory").strip().lower()
    if policy.public_session_key and storage != "postgres":
        raise ValueError("Public access requires persistent PostgreSQL limits.")
    if storage == "memory":
        return ChatGate(policy)
    if storage == "postgres":
        from durable_chat_guard import PostgresChatGate
        return PostgresChatGate(policy)
    raise ValueError("Invalid chat limit storage configuration.")


def get_chat_gate():
    # lru_cache alone may run the factory more than once for simultaneous
    # first requests. Never issue concurrent leases against different gates.
    with _initialization_lock:
        return _load_chat_gate()
