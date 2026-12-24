"""Small single-process beta access and spend guard.

No user IDs, addresses, questions or tokens are written to disk. The rolling
counters are global to this process, not a financial budget or multi-user auth.
"""
from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache
import hmac
import os
from threading import Lock
import time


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


@dataclass(frozen=True)
class ChatPolicy:
    token: str = field(default="", repr=False)
    per_minute: int = 12
    per_day: int = 100
    concurrent: int = 2

    @classmethod
    def from_env(cls):
        mode = os.getenv("SYNAPTIX_DEPLOYMENT_MODE", "local").strip().lower()
        if mode not in {"local", "beta"}:
            raise ValueError("Invalid deployment mode.")
        token = os.getenv("SYNAPTIX_BETA_TOKEN", "").strip()
        if mode == "beta" and len(token) < 32:
            raise ValueError("Beta access is not configured.")
        if token and (len(token) < 32 or not token.isascii() or any(c.isspace() for c in token)):
            raise ValueError("Invalid beta token configuration.")
        return cls(
            token=token,
            per_minute=_integer("SYNAPTIX_CHAT_PER_MINUTE", 12, 1, 120),
            per_day=_integer("SYNAPTIX_CHAT_PER_DAY", 100, 1, 10000),
            concurrent=_integer("SYNAPTIX_CHAT_CONCURRENT", 2, 1, 16),
        )


class Lease:
    def __init__(self, gate):
        self._gate = gate
        self._released = False

    def release(self):
        # Idempotent even if both the stream generator and background task close.
        with self._gate._lock:
            if not self._released:
                self._released = True
                self._gate._active -= 1


class ChatGate:
    def __init__(self, policy, *, clock=time.monotonic):
        self.policy = policy
        self._clock = clock
        self._lock = Lock()
        self._times = deque()
        self._active = 0

    def _authorize(self, authorization):
        if not self.policy.token:
            return
        scheme, separator, supplied = (authorization or "").partition(" ")
        if (scheme.lower() != "bearer" or not separator or
                not hmac.compare_digest(supplied.encode("utf-8"), self.policy.token.encode("utf-8"))):
            raise GuardError(401, "A valid Synaptix beta access key is required.")

    def acquire(self, authorization=None):
        self._authorize(authorization)
        with self._lock:
            now = self._clock()
            while self._times and now - self._times[0] >= 86400:
                self._times.popleft()
            if len(self._times) >= self.policy.per_day:
                remaining = max(1, int(86400 - (now - self._times[0])) + 1)
                raise GuardError(429, "Daily chat limit reached. Try again later.", remaining)
            recent = [t for t in self._times if now - t < 60]
            if len(recent) >= self.policy.per_minute:
                remaining = max(1, int(60 - (now - recent[0])) + 1)
                raise GuardError(429, "Chat rate limit reached. Try again shortly.", remaining)
            if self._active >= self.policy.concurrent:
                raise GuardError(429, "Synaptix is busy. Try again shortly.", 3)
            self._times.append(now)
            self._active += 1
            return Lease(self)


@lru_cache(maxsize=1)
def get_chat_gate():
    return ChatGate(ChatPolicy.from_env())
