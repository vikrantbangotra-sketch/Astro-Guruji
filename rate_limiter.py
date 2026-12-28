#!/usr/bin/env python3
"""
rate_limiter.py - Redis-backed (with bounded in-memory fallback) rate limiter & login backoff.

Protects authentication, LLM inference, palm CV scans, PDF generation, and consultations
against credential stuffing, LLM quota drain, and CPU exhaustion.
"""

import os
import threading
import time

MAX_LOCAL_KEYS = 10000

_lock = threading.Lock()
_local_buckets = {}  # key -> [count, reset_ts]
_local_login_fails = {}  # email -> [fail_count, locked_until_ts]

_redis_checked = False
_redis_client = None


def _get_redis():
    global _redis_checked, _redis_client
    if _redis_checked:
        return _redis_client
    _redis_checked = True
    url = (os.environ.get("REDIS_URL") or "").strip()
    if not url:
        return None
    try:
        import redis
        cli = redis.Redis.from_url(url, decode_responses=True, socket_timeout=2, socket_connect_timeout=2)
        cli.ping()
        _redis_client = cli
    except Exception:
        _redis_client = None
    return _redis_client


def reset():
    """Clear all local rate-limit & backoff counters (used in automated tests)."""
    with _lock:
        _local_buckets.clear()
        _local_login_fails.clear()


def get_client_ip(request):
    """Extract real client IP honoring proxy X-Forwarded-For when present."""
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    if xff:
        first = xff.split(",")[0].strip()
        if first:
            return first[:64]
    if request.client and request.client.host:
        return str(request.client.host)[:64]
    return "unknown"


def _prune_if_needed(now):
    if len(_local_buckets) <= MAX_LOCAL_KEYS:
        return
    expired = [k for k, v in _local_buckets.items() if v[1] <= now]
    for k in expired:
        _local_buckets.pop(k, None)
    if len(_local_buckets) > MAX_LOCAL_KEYS:
        # Drop oldest reset entries first
        oldest = sorted(_local_buckets.items(), key=lambda kv: kv[1][1])[: len(_local_buckets) - MAX_LOCAL_KEYS + 500]
        for k, _ in oldest:
            _local_buckets.pop(k, None)


def check_limit(bucket_name, identity, max_requests, window_seconds):
    """
    Check & increment rate limit counter.
    Returns (allowed: bool, retry_after_seconds: int).
    """
    if os.environ.get("GAJKESARI_DISABLE_RATE_LIMIT") == "1":
        return True, 0

    key = f"gk:rl:{bucket_name}:{identity}"
    now = time.time()

    rcli = _get_redis()
    if rcli is not None:
        try:
            pipe = rcli.pipeline()
            pipe.incr(key)
            pipe.ttl(key)
            count, ttl = pipe.execute()
            if ttl is None or ttl < 0:
                rcli.expire(key, int(window_seconds))
                ttl = int(window_seconds)
            if int(count) > int(max_requests):
                return False, max(1, int(ttl))
            return True, 0
        except Exception:
            # Fall through safely to bounded in-memory limiter during transient Redis blips
            pass

    with _lock:
        _prune_if_needed(now)
        rec = _local_buckets.get(key)
        if not rec or rec[1] <= now:
            _local_buckets[key] = [1, now + window_seconds]
            return True, 0
        rec[0] += 1
        if rec[0] > max_requests:
            return False, max(1, int(rec[1] - now))
        return True, 0


def check_login_backoff(email):
    """Return (allowed: bool, retry_after_seconds: int) for per-account login backoff."""
    norm = str(email or "").strip().lower()
    if not norm or os.environ.get("GAJKESARI_DISABLE_RATE_LIMIT") == "1":
        return True, 0
    now = time.time()
    rcli = _get_redis()
    if rcli is not None:
        try:
            ttl = rcli.ttl(f"gk:lbackoff:{norm}")
            if ttl and ttl > 0:
                return False, int(ttl)
            return True, 0
        except Exception:
            pass
    with _lock:
        rec = _local_login_fails.get(norm)
        if rec and rec[1] > now:
            return False, max(1, int(rec[1] - now))
        return True, 0


def record_login_failure(email):
    """Track consecutive failed passwords and trigger 60s exponential backoff after 5 failures."""
    norm = str(email or "").strip().lower()
    if not norm:
        return
    now = time.time()
    rcli = _get_redis()
    if rcli is not None:
        try:
            cnt = rcli.incr(f"gk:lfails:{norm}")
            rcli.expire(f"gk:lfails:{norm}", 900)
            if cnt >= 5:
                cooldown = min(600, 60 * (2 ** min(4, cnt - 5)))
                rcli.setex(f"gk:lbackoff:{norm}", cooldown, "1")
            return
        except Exception:
            pass
    with _lock:
        if len(_local_login_fails) > MAX_LOCAL_KEYS:
            _local_login_fails.clear()
        rec = _local_login_fails.get(norm) or [0, 0.0]
        rec[0] += 1
        if rec[0] >= 5:
            cooldown = min(600, 60 * (2 ** min(4, rec[0] - 5)))
            rec[1] = now + cooldown
        _local_login_fails[norm] = rec


def clear_login_failures(email):
    norm = str(email or "").strip().lower()
    if not norm:
        return
    rcli = _get_redis()
    if rcli is not None:
        try:
            rcli.delete(f"gk:lfails:{norm}", f"gk:lbackoff:{norm}")
        except Exception:
            pass
    with _lock:
        _local_login_fails.pop(norm, None)
