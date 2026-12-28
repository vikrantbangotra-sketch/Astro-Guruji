#!/usr/bin/env python3
"""
acharya_service.py - Live presence, scheduler, AI Copilot drafts, SSE/Redis alert bus,
and pure-Python LiveKit Cloud JWT token minting for Gajkesari's Acharya Platform.

Zero heavy dependencies so Render Starter (512 MB RAM) stays lean while remaining
stateless and multi-worker ready on AWS Mumbai via optional REDIS_URL.
"""

import asyncio
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import sys
import threading
import time
import urllib.request

IST_OFFSET = dt.timedelta(hours=5, minutes=30)
IST_TZ = dt.timezone(IST_OFFSET)
PRESENCE_STALE_SECONDS = 90


def is_acharya_online(acharya_row):
    if not acharya_row:
        return False
    if acharya_row.get("verification_status") != "approved":
        return False
    if acharya_row.get("availability_status") != "online":
        return False
    last_seen = acharya_row.get("last_seen_at")
    if not last_seen:
        return False
    try:
        ts = dt.datetime.fromisoformat(str(last_seen).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=dt.timezone.utc)
        age = (dt.datetime.now(dt.timezone.utc) - ts).total_seconds()
        return age <= PRESENCE_STALE_SECONDS
    except Exception:
        return False


def compute_available_slots(weekly_rules, booked_slot_starts_utc, slot_duration_min=15, days_ahead=7):
    """Expand weekly recurring IST rules into open UTC-stamped booking slots."""
    slot_min = 30 if int(slot_duration_min or 15) >= 30 else 15
    booked_set = {str(s)[:16] for s in (booked_slot_starts_utc or []) if s}
    now_ist = dt.datetime.now(IST_TZ)
    cutoff_ist = now_ist + dt.timedelta(minutes=20)
    by_day = {}
    for rule in weekly_rules or []:
        if not rule.get("enabled", True):
            continue
        dow = int(rule.get("day_of_week", -1))
        if 0 <= dow <= 6:
            by_day.setdefault(dow, []).append(rule)

    slots = []
    for offset in range(days_ahead):
        d = (now_ist + dt.timedelta(days=offset)).date()
        rules = by_day.get(d.weekday()) or []
        for r in rules:
            try:
                sh, sm = [int(x) for x in str(r["start_time"]).split(":")[:2]]
                eh, em = [int(x) for x in str(r["end_time"]).split(":")[:2]]
            except Exception:
                continue
            cur = dt.datetime(d.year, d.month, d.day, sh, sm, tzinfo=IST_TZ)
            end_dt = dt.datetime(d.year, d.month, d.day, eh, em, tzinfo=IST_TZ)
            while cur + dt.timedelta(minutes=slot_min) <= end_dt:
                slot_end = cur + dt.timedelta(minutes=slot_min)
                if cur > cutoff_ist:
                    start_utc = cur.astimezone(dt.timezone.utc).replace(second=0, microsecond=0).isoformat()
                    end_utc = slot_end.astimezone(dt.timezone.utc).replace(second=0, microsecond=0).isoformat()
                    if start_utc[:16] not in booked_set:
                        slots.append({
                            "slot_start_utc": start_utc,
                            "slot_end_utc": end_utc,
                            "date_ist": cur.strftime("%Y-%m-%d"),
                            "day_label": cur.strftime("%a, %d %b"),
                            "time_ist": f"{cur.strftime('%H:%M')} to {slot_end.strftime('%H:%M')} IST",
                            "duration_min": slot_min,
                        })
                cur = slot_end
    return slots[:80]


def generate_acharya_copilot_draft(question, shared_snapshot):
    """Build a private Shastra + Saral Copilot brief strictly for the Acharya."""
    import agent_engine
    snap = shared_snapshot if isinstance(shared_snapshot, dict) else {}
    chart_data = snap.get("chart") if isinstance(snap.get("chart"), dict) else None
    palm_data = snap.get("palm") if isinstance(snap.get("palm"), dict) else None
    city = (chart_data or {}).get("input", {}).get("city") or "Delhi"

    brief_prompt = (
        "Prepare a concise third-person Shastra desk brief for the consulting Acharya (do not address the seeker directly; "
        f"refer to 'the seeker'). Seeker question: {question}"
    )
    try:
        shastra = agent_engine.run_server_agent(
            question=brief_prompt,
            register="shastra",
            chart_data=chart_data,
            city=city,
            palm_payload=palm_data,
        )
        saral = agent_engine.run_server_agent(
            question=question,
            register="saral",
            chart_data=chart_data,
            city=city,
            palm_payload=palm_data,
        )
        return {
            "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
            "key_factors": shastra.get("answer") or "",
            "suggested_saral_reply": saral.get("answer") or "",
            "citations": sorted(set((shastra.get("citations") or []) + (saral.get("citations") or []))),
            "backend": shastra.get("backend") or "deterministic_mcp_agent",
        }
    except Exception as exc:
        print(f"[acharya_service] Copilot draft error: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return {
            "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
            "key_factors": "Could not auto generate Shastra brief. Please review the seeker chart directly.",
            "suggested_saral_reply": "",
            "citations": [],
            "backend": "error",
        }


# ----------------------------- Pure-Python LiveKit Cloud JWT -----------------------------

def _b64url(raw_bytes):
    return base64.urlsafe_b64encode(raw_bytes).rstrip(b"=").decode("ascii")


def mint_livekit_token(room_name, identity, display_name, ttl_seconds=900):
    """Mint an HS256 LiveKit Cloud access JWT using Python stdlib only."""
    lk_url = (os.environ.get("LIVEKIT_URL") or "").strip()
    lk_key = (os.environ.get("LIVEKIT_API_KEY") or "").strip()
    lk_secret = (os.environ.get("LIVEKIT_API_SECRET") or "").strip()
    if not (lk_url and lk_key and lk_secret):
        return {
            "configured": False,
            "message": "Voice and video calling requires LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET in server Environment settings.",
        }
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": lk_key,
        "sub": str(identity),
        "name": str(display_name or identity)[:64],
        "nbf": now - 5,
        "exp": now + int(ttl_seconds),
        "video": {
            "room": str(room_name),
            "roomJoin": True,
            "canPublish": True,
            "canSubscribe": True,
            "canPublishData": True,
        },
    }
    signing_input = f"{_b64url(json.dumps(header, separators=(',', ':')).encode('utf-8'))}.{_b64url(json.dumps(payload, separators=(',', ':')).encode('utf-8'))}"
    sig = hmac.new(lk_secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    token = f"{signing_input}.{_b64url(sig)}"
    return {
        "configured": True,
        "url": lk_url,
        "room": str(room_name),
        "token": token,
        "expires_in": int(ttl_seconds),
    }


# ----------------------------- Optional FCM Push Alert -----------------------------

def send_fcm_alert(fcm_token, title, body, data=None):
    """Send optional background push alert to Gajkesari Acharya APK via legacy FCM server key."""
    server_key = (os.environ.get("FCM_SERVER_KEY") or "").strip()
    if not server_key or not fcm_token:
        return False
    payload = {
        "to": fcm_token,
        "notification": {"title": title, "body": body, "sound": "default"},
        "data": data or {},
        "priority": "high",
    }
    try:
        req = urllib.request.Request(
            "https://fcm.googleapis.com/fcm/send",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"key={server_key}"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.status == 200
    except Exception as exc:
        print(f"[acharya_service] FCM push skipped: {type(exc).__name__}", file=sys.stderr, flush=True)
        return False


# ----------------------------- Asyncio-Safe SSE + Dedicated Redis Hub -----------------------------

class SSEEventHub:
    """Delivers real-time alerts to online Acharyas via asyncio.Queue (zero blocked threads per subscriber)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._subs = {}  # acharya_user_id -> list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]
        self._redis_pub = None
        self._redis_channel = "gajkesari:acharya_events"
        self._redis_started = False

    def _ensure_redis(self):
        if self._redis_started:
            return
        self._redis_started = True
        r_url = (os.environ.get("REDIS_URL") or "").strip()
        if not r_url:
            return
        try:
            import redis
            pub_client = redis.Redis.from_url(r_url, decode_responses=True, socket_timeout=5, socket_connect_timeout=3)
            pub_client.ping()
            self._redis_pub = pub_client

            def _listen():
                while True:
                    sub_client = None
                    try:
                        # Dedicated Pub/Sub socket with no read timeout so idle streams never drop events
                        sub_client = redis.Redis.from_url(
                            r_url,
                            decode_responses=True,
                            socket_timeout=None,
                            socket_keepalive=True,
                            socket_connect_timeout=5,
                        )
                        ps = sub_client.pubsub(ignore_subscribe_messages=True)
                        ps.subscribe(self._redis_channel)
                        for msg in ps.listen():
                            if msg.get("type") == "message":
                                data = json.loads(msg["data"])
                                self._deliver_local(data.get("target_ids"), data.get("event"), data.get("payload"))
                    except Exception:
                        time.sleep(3)
                    finally:
                        if sub_client is not None:
                            try:
                                sub_client.close()
                            except Exception:
                                pass

            threading.Thread(target=_listen, daemon=True).start()
        except Exception as exc:
            print(f"[acharya_service] Redis unavailable, using local SSE hub: {type(exc).__name__}", file=sys.stderr, flush=True)
            self._redis_pub = None

    def subscribe(self, acharya_user_id, loop=None):
        self._ensure_redis()
        active_loop = loop or asyncio.get_running_loop()
        q = asyncio.Queue(maxsize=40)
        entry = (active_loop, q)
        with self._lock:
            self._subs.setdefault(acharya_user_id, []).append(entry)
        return q

    def unsubscribe(self, acharya_user_id, q):
        with self._lock:
            lst = self._subs.get(acharya_user_id)
            if lst:
                self._subs[acharya_user_id] = [e for e in lst if e[1] is not q]
                if not self._subs[acharya_user_id]:
                    self._subs.pop(acharya_user_id, None)

    @staticmethod
    def _enqueue_on_loop(q, msg):
        if q.full():
            try:
                q.get_nowait()
            except Exception:
                pass
        try:
            q.put_nowait(msg)
        except Exception:
            pass

    def _deliver_local(self, target_ids, event_name, payload):
        msg = {"event": event_name, "data": payload}
        with self._lock:
            if target_ids is None:
                buckets = [list(v) for v in self._subs.values()]
            else:
                buckets = [list(self._subs.get(tid, [])) for tid in target_ids]
        for lst in buckets:
            for loop, q in lst:
                try:
                    if not loop.is_closed():
                        loop.call_soon_threadsafe(self._enqueue_on_loop, q, msg)
                except Exception:
                    pass

    def publish(self, event_name, payload, target_ids=None):
        self._ensure_redis()
        if self._redis_pub is not None:
            try:
                self._redis_pub.publish(
                    self._redis_channel,
                    json.dumps({"target_ids": target_ids, "event": event_name, "payload": payload}),
                )
                return
            except Exception:
                pass
        self._deliver_local(target_ids, event_name, payload)


EVENT_HUB = SSEEventHub()
