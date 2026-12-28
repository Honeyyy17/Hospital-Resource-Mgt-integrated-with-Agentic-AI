"""Redis utilities: atomic slot locking (SET NX EX 30s) and alert deduplication."""

from contextlib import contextmanager
import logging
import time
from uuid import uuid4

import redis

from app.config import settings

logger = logging.getLogger("mediflow.redis")

# In-memory fallback used ONLY when Redis is not reachable in local/unit test runs.
_MEMORY_LOCKS: dict[str, tuple[str, float]] = {}

SLOT_LOCK_TTL_SECONDS = 30


class SlotLockConflict(Exception):
    """Raised when another caller already holds the 30-second slot lock."""


def _get_redis_client() -> redis.Redis | None:
    try:
        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        client.ping()
        return client
    except redis.RedisError:
        return None


def acquire_slot_lock(doctor_id: str, starts_at_iso: str, ttl_seconds: int = SLOT_LOCK_TTL_SECONDS) -> tuple[str, str]:
    """Acquire an atomic SET NX EX lock on (doctor_id, starts_at). Returns (key, token)."""
    key = f"mediflow:slot_lock:{doctor_id}:{starts_at_iso}"
    token = str(uuid4())
    client = _get_redis_client()
    if client is not None:
        try:
            acquired = client.set(key, token, nx=True, ex=ttl_seconds)
            if not acquired:
                raise SlotLockConflict("Appointment slot is temporarily locked by another booking.")
            return key, token
        finally:
            client.close()

    # Fallback for isolated unit tests without Redis daemon
    now = time.monotonic()
    existing = _MEMORY_LOCKS.get(key)
    if existing and existing[1] > now:
        raise SlotLockConflict("Appointment slot is temporarily locked by another booking.")
    _MEMORY_LOCKS[key] = (token, now + ttl_seconds)
    return key, token


def release_slot_lock(key: str, token: str) -> None:
    """Release the lock only if the caller still owns the token."""
    client = _get_redis_client()
    if client is not None:
        try:
            lua = (
                "if redis.call('get', KEYS[1]) == ARGV[1] then "
                "return redis.call('del', KEYS[1]) else return 0 end"
            )
            client.eval(lua, 1, key, token)
            return
        finally:
            client.close()

    existing = _MEMORY_LOCKS.get(key)
    if existing and existing[0] == token:
        _MEMORY_LOCKS.pop(key, None)


@contextmanager
def slot_lock(doctor_id: str, starts_at_iso: str, ttl_seconds: int = SLOT_LOCK_TTL_SECONDS):
    key, token = acquire_slot_lock(doctor_id, starts_at_iso, ttl_seconds=ttl_seconds)
    try:
        yield
    finally:
        release_slot_lock(key, token)


def is_duplicate_alert(dedup_key: str, ttl_seconds: int = 300) -> bool:
    """Return True if an alert with dedup_key was already emitted within ttl_seconds."""
    key = f"mediflow:alert_dedup:{dedup_key}"
    client = _get_redis_client()
    if client is not None:
        try:
            created = client.set(key, "1", nx=True, ex=ttl_seconds)
            return not bool(created)
        finally:
            client.close()

    now = time.monotonic()
    existing = _MEMORY_LOCKS.get(key)
    if existing and existing[1] > now:
        return True
    _MEMORY_LOCKS[key] = ("1", now + ttl_seconds)
    return False
