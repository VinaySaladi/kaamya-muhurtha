"""Jyotish settings from environment variables. Jyotish stays switched off, and the rest of the service
keeps working, until KAAMYA_DATA_KEY is set."""
from __future__ import annotations

import base64
import os
from dataclasses import dataclass, field


def _people(s: str, role: str) -> list[dict]:
    out = []
    for x in (s or "").split(","):
        x = x.strip()
        if x:
            name, _, code = x.rpartition(":")
            out.append({"name": name.strip(), "code": code.strip(), "role": role})
    return out


@dataclass
class JyotishConfig:
    enabled: bool = False
    problems: list[str] = field(default_factory=list)
    data_key: bytes = b""
    test_mode: bool = False
    people: list[dict] = field(default_factory=list)
    price: int = 499
    promise_hours: int = 24
    refund_hours: int = 48
    unpaid_hours: int = 48
    keep_days: int = 90
    reply_hours: int = 48      # wait this long for the customer's answer, then carry on without it
    trusted_proxies: int = 0   # proxies in front of the service that add to X-Forwarded-For


def load(env=os.environ) -> JyotishConfig:
    c = JyotishConfig()
    raw = env.get("KAAMYA_DATA_KEY", "")
    if not raw:
        c.problems.append("KAAMYA_DATA_KEY is not set, so Jyotish is switched off")
        return c
    try:
        c.data_key = base64.b64decode(raw, validate=True)
    except Exception:
        c.data_key = b""
    if len(c.data_key) != 32:
        c.problems.append("KAAMYA_DATA_KEY must be 32 random bytes in base64 (run: python -m app.jyotish.keys)")
    c.test_mode = env.get("KAAMYA_JYOTISH_TEST_MODE", "false").strip().lower() in ("1", "true", "yes", "on")
    c.people = _people(env.get("KAAMYA_JYOTISH_ADMINS", ""), "admin") + _people(env.get("KAAMYA_JYOTISH_REVIEWERS", ""), "reviewer")
    if any(not p["name"] or len(p["code"]) < 8 for p in c.people):
        c.problems.append("Every tester needs the form Name:code, with a code of at least 8 characters")
    if len({p["code"] for p in c.people}) != len(c.people) or len({p["name"] for p in c.people}) != len(c.people):
        c.problems.append("Tester names and access codes must all be different")
    if len(env.get("KAAMYA_API_KEY", "")) < 20:
        c.problems.append("KAAMYA_API_KEY must be at least 20 characters for Jyotish")
    if env.get("KAAMYA_WEBHOOK_URL") and len(env.get("KAAMYA_WEBHOOK_SECRET", "")) < 20:
        c.problems.append("KAAMYA_WEBHOOK_SECRET must be at least 20 characters when a webhook is set")
    for k, a in (("PRICE_INR", "price"), ("PROMISE_HOURS", "promise_hours"), ("REFUND_HOURS", "refund_hours"),
                 ("UNPAID_DELETE_HOURS", "unpaid_hours"), ("READING_KEEP_DAYS", "keep_days"), ("REPLY_HOURS", "reply_hours"),
                 ("TRUSTED_PROXIES", "trusted_proxies")):
        v = (env.get("KAAMYA_JYOTISH_" + k) or "").strip()
        if v.isdecimal():
            setattr(c, a, int(v))
        elif v:
            c.problems.append(f"KAAMYA_JYOTISH_{k} must be a whole number")
    c.enabled = not c.problems
    return c


cfg = load()
