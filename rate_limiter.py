#!/usr/bin/env python3
"""
rate_limiter.py - Redis-backed (with bounded in-memory fallback) rate limiter & login backoff.

Protects authentication, LLM inference, palm CV scans, PDF generation, compute routes,
and consultations against credential stuffing, LLM quota drain, and CPU exhaustion.
"""

import ipaddress
import os
import sys
import threading
import time
from typing import Any

MAX_LOCAL_KEYS = 10000

_lock = threading.Lock()
_local_buckets: dict[str, list[Any]] = {}  # key -> [count, reset_ts]
_local_login_fails: dict[str, list[Any]] = {}  # key -> [fail_count, locked_until_ts]

_redis_checked = False
_redis_client: Any = None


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


def validate_runtime_config():
    """
    Verify rate limiter readiness at startup:
      - In production with WEB_CONCURRENCY > 1, fail closed unless Redis is reachable.
      - In production with 1 worker (e.g. Render Starter) without Redis, warn clearly.
    """
    is_prod = (os.environ.get("APP_ENV") or "").strip().lower() == "production"
    if not is_prod:
        return
    try:
        workers = int(os.environ.get("WEB_CONCURRENCY", "1"))
    except ValueError:
        workers = 1
    if _get_redis() is None:
        if workers > 1:
            raise RuntimeError(
                "REDIS_URL must point to a reachable Redis instance when APP_ENV=production and WEB_CONCURRENCY > 1."
            )
        print(
            "[rate_limiter] WARNING: Running single-worker production without REDIS_URL; using in-process memory buckets.",
            file=sys.stderr,
            flush=True,
        )


def reset():
    """Clear all local rate-limit & backoff counters (used in automated tests)."""
    with _lock:
        _local_buckets.clear()
        _local_login_fails.clear()


def _normalize_ip(raw_val: str) -> str:
    cand = str(raw_val or "").strip()
    if not cand:
        return ""
    try:
        return str(ipaddress.ip_address(cand))
    except ValueError:
        return ""


def get_client_ip(request) -> str:
    """
    Extract real client IP by parsing X-Forwarded-For from the RIGHT using TRUSTED_PROXY_HOPS
    (default 1 for Render's single edge proxy) and validating with ipaddress.ip_address().
    Prevents spoofed leftmost X-Forwarded-For entries from bypassing rate limits.
    """
    try:
        hops = max(1, int(os.environ.get("TRUSTED_PROXY_HOPS", "1")))
    except ValueError:
        hops = 1
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    if xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            idx = max(0, len(parts) - hops)
            valid = _normalize_ip(parts[idx])
            if valid:
                return valid[:64]
    if request.client and request.client.host:
        valid_direct = _normalize_ip(str(request.client.host))
        return (valid_direct or str(request.client.host))[:64]
    return "unknown"


def _prune_if_needed(now: float):
    if len(_local_buckets) <= MAX_LOCAL_KEYS:
        return
    expired = [k for k, v in _local_buckets.items() if v[1] <= now]
    for k in expired:
        _local_buckets.pop(k, None)
    if len(_local_buckets) > MAX_LOCAL_KEYS:
        oldest = sorted(_local_buckets.items(), key=lambda kv: kv[1][1])[: len(_local_buckets) - MAX_LOCAL_KEYS + 500]
        for k, _ in oldest:
            _local_buckets.pop(k, None)


def check_limit(bucket_name: str, identity: str, max_requests: int, window_seconds: int):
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


def _login_keys(email: str, client_ip: str = ""):
    norm = str(email or "").strip().lower()
    ip_norm = str(client_ip or "").strip().lower() or "any"
    return f"pair:{norm}:{ip_norm}", f"acct:{norm}"


def check_login_backoff(email, client_ip: str = ""):
    """
    Return (allowed: bool, retry_after_seconds: int) for composite (email, IP) login backoff
    plus a higher per-account distributed-attack ceiling.
    """
    norm = str(email or "").strip().lower()
    if not norm or os.environ.get("GAJKESARI_DISABLE_RATE_LIMIT") == "1":
        return True, 0
    pair_key, acct_key = _login_keys(norm, client_ip)
    now = time.time()
    rcli = _get_redis()
    if rcli is not None:
        try:
            for rk in (f"gk:lbackoff:{pair_key}", f"gk:lbackoff:{acct_key}"):
                ttl = rcli.ttl(rk)
                if ttl and ttl > 0:
                    return False, int(ttl)
            return True, 0
        except Exception:
            pass
    with _lock:
        for lk in (pair_key, acct_key):
            rec = _local_login_fails.get(lk)
            if rec and rec[1] > now:
                return False, max(1, int(rec[1] - now))
        return True, 0


def record_login_failure(email, client_ip: str = ""):
    """
    Track failed passwords:
      - Composite (email, IP): triggers 60s exponential backoff after 5 failures (blocks credential stuffing without DoS locking the real owner on another IP).
      - Global account ceiling: triggers 120s backoff after 20 failures across distributed IPs.
    """
    norm = str(email or "").strip().lower()
    if not norm:
        return
    pair_key, acct_key = _login_keys(norm, client_ip)
    now = time.time()
    rcli = _get_redis()
    if rcli is not None:
        try:
            cnt = rcli.incr(f"gk:lfails:{pair_key}")
            rcli.expire(f"gk:lfails:{pair_key}", 900)
            if cnt >= 5:
                cooldown = min(600, 60 * (2 ** min(4, cnt - 5)))
                rcli.setex(f"gk:lbackoff:{pair_key}", cooldown, "1")

            acnt = rcli.incr(f"gk:lfails:{acct_key}")
            rcli.expire(f"gk:lfails:{acct_key}", 900)
            if acnt >= 20:
                rcli.setex(f"gk:lbackoff:{acct_key}", 120, "1")
            return
        except Exception:
            pass
    with _lock:
        if len(_local_login_fails) > MAX_LOCAL_KEYS:
            _local_login_fails.clear()
        rec = _local_login_fails.get(pair_key) or [0, 0.0]
        rec[0] += 1
        if rec[0] >= 5:
            cooldown = min(600, 60 * (2 ** min(4, rec[0] - 5)))
            rec[1] = now + cooldown
        _local_login_fails[pair_key] = rec

        arec = _local_login_fails.get(acct_key) or [0, 0.0]
        arec[0] += 1
        if arec[0] >= 20:
            arec[1] = now + 120
        _local_login_fails[acct_key] = arec


def clear_login_failures(email, client_ip: str = ""):
    norm = str(email or "").strip().lower()
    if not norm:
        return
    pair_key, acct_key = _login_keys(norm, client_ip)
    rcli = _get_redis()
    if rcli is not None:
        try:
            rcli.delete(f"gk:lfails:{pair_key}", f"gk:lbackoff:{pair_key}")
        except Exception:
            pass
    with _lock:
        _local_login_fails.pop(pair_key, None)
        _local_login_fails.pop(acct_key, None)
