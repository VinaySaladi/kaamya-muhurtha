"""
Jyotish storage, in the same database as the muhurtham tables: SQLite by default, Postgres when
KAAMYA_DATABASE_URL is set (tables in the `muhurtha` schema). Everything personal (birth details,
answers, drafts, readings, saved charts) is encrypted with KAAMYA_DATA_KEY (AES-256-GCM).
Status changes use compare-and-set, so two people can never act on the same step.
"""
from __future__ import annotations

import json
import os
import time
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .. import store as base
from .config import cfg

_P = "muhurtha." if base.PG else ""
REQUESTS, CHARTS, META, FEEDBACK = (_P + t for t in ("jy_requests", "jy_charts", "jy_meta", "jy_feedback"))
_BLOB = "BYTEA" if base.PG else "BLOB"
_SERIAL = "BIGSERIAL PRIMARY KEY" if base.PG else "INTEGER PRIMARY KEY AUTOINCREMENT"

# Times are milliseconds. asked_at / paused_ms: time spent waiting for the customer's answer, which
# doesn't count towards the 24-hour promise or the 48-hour refund.
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {REQUESTS} (id TEXT PRIMARY KEY, external_ref TEXT UNIQUE, customer_ref TEXT NOT NULL, status TEXT NOT NULL,
  concern TEXT NOT NULL, lang TEXT NOT NULL, reviewer TEXT, reviewer_id TEXT, claimed_at BIGINT, created_at BIGINT NOT NULL, paid_at BIGINT,
  delivered_at BIGINT, late_sent INTEGER DEFAULT 0, asked_at BIGINT, paused_ms BIGINT NOT NULL DEFAULT 0, data {_BLOB}, final {_BLOB});
CREATE TABLE IF NOT EXISTS {CHARTS} (customer_ref TEXT, chart_id TEXT, data {_BLOB} NOT NULL, saved_at BIGINT NOT NULL, PRIMARY KEY(customer_ref, chart_id));
CREATE TABLE IF NOT EXISTS {META} (k TEXT PRIMARY KEY, v {_BLOB} NOT NULL);
CREATE TABLE IF NOT EXISTS {FEEDBACK} (id {_SERIAL}, kind TEXT NOT NULL, reviewer TEXT NOT NULL, at BIGINT NOT NULL, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_jy_requests_status ON {REQUESTS} (status, paid_at);
CREATE INDEX IF NOT EXISTS idx_jy_requests_customer ON {REQUESTS} (customer_ref, created_at)
"""
_ready = False


def ms() -> int:
    return int(time.time() * 1000)


def _prepare() -> None:
    global _ready
    with base._lock:
        if _ready:
            return
        if not base.PG:
            base._exec("PRAGMA secure_delete=ON", (), "all")
        for stmt in filter(str.strip, SCHEMA.split(";")):
            base._exec(stmt)
        _ready = True


def _run(sql, *a) -> int:
    """Runs a change and returns how many rows it touched."""
    _prepare()
    return base._exec(sql, a)


def _all(sql, *a) -> list[dict]:
    _prepare()
    return base._exec(sql, a, "all")


def _one(sql, *a) -> dict | None:
    _prepare()
    return base._exec(sql, a, "one")


def _enc(o) -> bytes | None:
    if o is None:
        return None
    n = os.urandom(12)
    return n + AESGCM(cfg.data_key).encrypt(n, json.dumps(o, ensure_ascii=False).encode(), None)


def _dec(b):
    if not b:
        return None
    b = bytes(b)
    return json.loads(AESGCM(cfg.data_key).decrypt(b[:12], b[12:], None))


def _row(r):
    if r is None:
        return None
    d = dict(r)
    d["data"], d["final"] = _dec(d["data"]), _dec(d["final"])
    return d


def key_ok() -> bool:
    """True if KAAMYA_DATA_KEY is the key this database was created with. A changed or mistyped key would
    otherwise make every stored request fail to open, so startup switches Jyotish off instead."""
    try:
        row = _one(f"SELECT v FROM {META} WHERE k='keycheck'")
        if row:
            return _dec(row["v"]) == "kaamya"
        old = _one(f"SELECT data FROM {REQUESTS} WHERE data IS NOT NULL LIMIT 1") or _one(f"SELECT data FROM {CHARTS} LIMIT 1")
        if old:
            _dec(old["data"])
        _run(f"INSERT INTO {META}(k, v) VALUES('keycheck', ?) ON CONFLICT DO NOTHING", _enc("kaamya"))
        return True
    except InvalidTag:
        return False


def get(rid):
    return _row(_one(f"SELECT * FROM {REQUESTS} WHERE id=?", rid))


def by_ref(ref):
    return _row(_one(f"SELECT * FROM {REQUESTS} WHERE external_ref=?", ref))


def create(external_ref, customer_ref, concern, lang, data) -> dict | None:
    """None if another call created the same external_ref a moment earlier."""
    rid = "jr_" + uuid.uuid4().hex
    n = _run(f"INSERT INTO {REQUESTS}(id,external_ref,customer_ref,status,concern,lang,created_at,data) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
             rid, external_ref, customer_ref, "AWAITING_PAYMENT", concern, lang, ms(), _enc(data))
    return get(rid) if n == 1 else None


def move(rid, frm: list[str], **set_):
    """Change fields only if the status is still one of `frm`. Returns the new row, or None."""
    keys = list(set_)
    vals = [_enc(set_[k]) if k in ("data", "final") else set_[k] for k in keys]
    sql = f"UPDATE {REQUESTS} SET {','.join(k + '=?' for k in keys)} WHERE id=? AND status IN ({','.join('?' * len(frm))})"
    return get(rid) if _run(sql, *vals, rid, *frm) == 1 else None


def claim(rid, me) -> bool:
    return _run(f"UPDATE {REQUESTS} SET reviewer=?, reviewer_id=?, claimed_at=? WHERE id=? AND reviewer_id IS NULL AND status IN ('PENDING_REVIEW','DRAFTING')",
                me["name"], me["id"], ms(), rid) == 1


def release(rid):
    _run(f"UPDATE {REQUESTS} SET reviewer=NULL, reviewer_id=NULL, claimed_at=NULL WHERE id=?", rid)


def paused(r, now_ms: int) -> int:
    """Milliseconds this reading has waited for the customer so far."""
    return (r["paused_ms"] or 0) + (max(0, now_ms - r["asked_at"]) if r["asked_at"] else 0)


_LIST = "id,customer_ref,status,concern,lang,reviewer,reviewer_id,created_at,paid_at,late_sent,asked_at,paused_ms"


def queue():
    return _all(f"SELECT {_LIST} FROM {REQUESTS} WHERE status IN ('DRAFTING','PENDING_REVIEW','NEEDS_CUSTOMER','REFUND_DUE') ORDER BY paid_at")


def mine(ref):
    return _all(f"SELECT id,status,concern,created_at FROM {REQUESTS} WHERE customer_ref=? ORDER BY created_at DESC LIMIT 20", ref)


def drafting():
    return [r["id"] for r in _all(f"SELECT id FROM {REQUESTS} WHERE status='DRAFTING'")]


def open_requests():
    return _all(f"SELECT {_LIST} FROM {REQUESTS} WHERE status IN ('DRAFTING','PENDING_REVIEW','NEEDS_CUSTOMER')")


def erase(rid) -> bool:
    return _run(f"DELETE FROM {REQUESTS} WHERE id=?", rid) == 1


def sweep(now_ms):
    keep = now_ms - cfg.keep_days * 86_400_000
    _run(f"DELETE FROM {REQUESTS} WHERE status='AWAITING_PAYMENT' AND created_at<?", now_ms - cfg.unpaid_hours * 3_600_000)
    _run(f"DELETE FROM {REQUESTS} WHERE status='DELIVERED' AND delivered_at<?", keep)
    _run(f"DELETE FROM {REQUESTS} WHERE status='REFUND_DUE' AND paid_at<?", keep)


def save_chart(ref, data) -> str:
    cid = "ch_" + uuid.uuid4().hex
    _run(f"INSERT INTO {CHARTS}(customer_ref,chart_id,data,saved_at) VALUES(?,?,?,?)", ref, cid, _enc(data), ms())
    return cid


def charts(ref):
    return [{"chart_id": r["chart_id"], "saved_at": r["saved_at"], **_dec(r["data"])} for r in _all(f"SELECT * FROM {CHARTS} WHERE customer_ref=?", ref)]


def drop_chart(ref, cid) -> bool:
    return _run(f"DELETE FROM {CHARTS} WHERE customer_ref=? AND chart_id=?", ref, cid) == 1


def add_feedback(kind, reviewer, data):
    _run(f"INSERT INTO {FEEDBACK}(kind,reviewer,at,data) VALUES(?,?,?,?)", kind, reviewer, ms(), json.dumps(data, ensure_ascii=False))


def feedback():
    return [{**r, "data": json.loads(r["data"])} for r in _all(f"SELECT * FROM {FEEDBACK} ORDER BY at")]


def wipe_tests() -> int:
    return sum(_run(f"DELETE FROM {t} WHERE customer_ref LIKE ?", "test:%") for t in (REQUESTS, CHARTS))
