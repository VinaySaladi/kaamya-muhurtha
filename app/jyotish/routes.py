"""
Jyotish API: customer requests, astrologer review, tester feedback and the hosted test site.

Auth
  X-API-Key      : KAAMYA_API_KEY, the Kaamya backend. For review calls also send X-Reviewer-Id (the astrologer's
                   user id) and X-Reviewer (the name shown to the customer, percent-encoded)
  X-Access-Code  : a tester's personal code from KAAMYA_JYOTISH_ADMINS / KAAMYA_JYOTISH_REVIEWERS (test site)
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import unquote
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from .. import places
from ..astro import ephemeris as E
from ..config import settings
from . import ai, kundli as K, rules as R, store as db
from .config import cfg

log = logging.getLogger("kaamya.jyotish")
router = APIRouter()
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="jy-draft")
_fails: dict[str, dict] = {}
_starting: set[str] = set()  # drafts queued or running in this process
IST = ZoneInfo("Asia/Kolkata")


class Bad(Exception):
    def __init__(self, status: int, code: str, message: str, **extra):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra


async def bad_handler(_req: Request, e: Bad):
    return JSONResponse({"error": {"code": e.code, "message": e.message, **e.extra}}, status_code=e.status)


def _same(a, b) -> bool:
    return hmac.compare_digest(hashlib.sha256(str(a).encode()).digest(), hashlib.sha256(str(b).encode()).digest())


def _s(v, n) -> str:
    return v.strip()[:n] if isinstance(v, str) else ""


def now_ut() -> float:
    return E.dt_to_ut(datetime.now(timezone.utc))


# ---------------------------------------------------------------- who is calling

def client_ip(request: Request) -> str:
    """Behind a proxy every caller shares the proxy's address, so KAAMYA_JYOTISH_TRUSTED_PROXIES says how many
    proxies add to X-Forwarded-For. Counted from the right, because callers can fake the left side."""
    if cfg.trusted_proxies > 0:
        hops = [x.strip() for x in request.headers.get("x-forwarded-for", "").split(",") if x.strip()]
        if len(hops) >= cfg.trusted_proxies:
            return hops[-cfg.trusted_proxies]
    return request.client.host if request.client else "?"


def who(request: Request) -> dict:
    if not cfg.enabled:
        raise Bad(503, "jyotish_off", "Jyotish isn't set up on this server: " + "; ".join(cfg.problems))
    # The Kaamya backend's key is long and random, so it is checked first and is never locked out by
    # someone else's wrong codes. Only testers' short access codes are limited.
    key, code = request.headers.get("x-api-key"), request.headers.get("x-access-code")
    if key:
        if not _same(key, settings.api_key):
            raise Bad(401, "not_signed_in", "That access code or key isn't right.")
        # Names may be percent-encoded, because HTTP headers can't carry Telugu or Hindi letters
        rid, name = _s(request.headers.get("x-reviewer-id"), 100), _s(unquote(request.headers.get("x-reviewer") or ""), 60)
        return {"role": "backend", "id": "kaamya:" + rid if rid else "", "name": name}
    ip, t = client_ip(request), time.time()
    f = _fails.get(ip)
    if f and f["n"] >= 10 and t - f["t"] < 900:
        raise Bad(429, "too_many_attempts", "Too many wrong codes. Try again in 15 minutes.")
    p = code and next((x for x in cfg.people if _same(x["code"], code)), None)
    if p:
        _fails.pop(ip, None)
        return {"role": p["role"], "id": "tester:" + p["name"], "name": p["name"]}
    if len(_fails) > 5000:
        _fails.clear()
    _fails[ip] = {"n": f["n"] + 1 if f and t - f["t"] < 900 else 1, "t": t}
    raise Bad(401, "not_signed_in", "That access code or key isn't right.")


def reviewer(me: dict = Depends(who)) -> dict:
    """Who is reviewing. The backend must say which astrologer, by id: two can share a name."""
    if not me["id"] or not me["name"]:
        raise Bad(400, "reviewer_required", "Send X-Reviewer-Id and X-Reviewer with review calls.")
    return me


def admin(me: dict = Depends(who)) -> dict:
    if me["role"] == "reviewer":
        raise Bad(403, "not_allowed", "Only an admin can do this.")
    return me


def ref_of(me) -> str | None:
    """Testers act only as their own test customer, and only in test mode."""
    if me["role"] == "backend":
        return None
    if not cfg.test_mode:
        raise Bad(403, "test_mode_off", "Test readings are switched off on this server.")
    return "test:" + me["name"]


def own(me, rid) -> dict:
    r, ref = db.get(rid), ref_of(me)
    if not r or (ref and r["customer_ref"] != ref):
        raise Bad(404, "not_found", "No such reading.")
    return r


# ---------------------------------------------------------------- webhooks

def notify(event: str, r: dict | None):
    if not settings.webhook_url or not r or r["customer_ref"].startswith("test:"):
        return
    body = json.dumps({"event": event, "request_id": r["id"], "external_ref": r["external_ref"], "status": r["status"],
                       "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}).encode()
    sig = hmac.new(settings.webhook_secret.encode(), body, hashlib.sha256).hexdigest()

    def send():
        for wait in (0, 2, 10, 60):
            time.sleep(wait)
            try:
                if httpx.post(settings.webhook_url, content=body, timeout=10,
                              headers={"content-type": "application/json", "x-kaamya-signature": sig}).is_success:
                    return
            except Exception:
                pass
        log.error("webhook failed %s %s", event, r["id"])
    threading.Thread(target=send, daemon=True).start()


# ---------------------------------------------------------------- input rules (enforced here, whatever the app shows)

def screen(text: str, field: str, lang: str | None = None) -> dict:
    c = R.check_input(text)
    if c["action"] == "care":
        raise Bad(422, "care_needed", R.care_message(c["kind"], lang, text), kind=c["kind"])
    if c["action"] == "stop":
        raise Bad(422, "restricted_topic", f"We can't read a chart for {', or '.join(c['about'])}. Please take that part out and tell us what else you'd like guidance on.",
                  field=field, topics=c["topics"])
    return c


def _city(name: str):
    k = name.strip().lower()
    if k not in places.CITIES:
        return None
    la, lo, tz, _ = places.CITIES[k]
    return la, lo, tz


def person(p) -> dict:
    p = p if isinstance(p, dict) else {}

    def no(f, m):
        raise Bad(400, "invalid", m, field=f)
    name, dob, tob, city = _s(p.get("name"), 60), _s(p.get("dob"), 10), _s(p.get("tob"), 5), _s(p.get("city"), 60)
    if not name:
        no("name", "Enter the name.")
    try:
        d = date.fromisoformat(dob)
        assert len(dob) == 10 and 1900 <= d.year <= 2099
    except Exception:
        no("dob", "Enter a real date of birth.")
    try:
        assert len(tob) == 5 and tob[2] == ":"
        datetime.strptime(tob, "%H:%M")
    except Exception:
        no("tob", "Enter the time of birth. Without it, the lagna and houses can't be calculated.")
    if not _city(city):
        no("city", "That city isn't in the list yet. Choose the nearest listed city.")
    if R.age_on(dob, datetime.now(IST).date()) < 0:
        no("dob", "The date of birth is in the future.")
    return {"name": name, "dob": dob, "tob": tob, "city": city.strip().title()}


def validate(b: dict) -> dict:
    def no(f, m):
        raise Bad(400, "invalid", m, field=f)
    fw = b.get("for_whom")
    if fw not in ("me", "child", "other"):
        no("for_whom", "Say who the reading is for: me, child or other.")
    p = person(b.get("person"))
    if b.get("requester_is_adult") is not True:
        no("requester_is_adult", "You need to be 18 or older to ask for a reading.")
    if b.get("consent") is not True:
        no("consent", "Please agree to the use of these details so we can prepare the reading.")
    age = R.age_on(p["dob"], datetime.now(IST).date())
    if age < 18 and fw != "child":
        no("for_whom", 'This person is under 18. Only a parent or guardian can ask, as "my child".')
    if age >= 18 and fw == "child":
        no("for_whom", "This person is 18 or older, so choose an adult who has agreed.")
    concern = b.get("concern")
    if concern not in R.allowed_concerns(fw):
        no("concern", "Choose one of the listed concerns.")
    ans = b.get("answers") if isinstance(b.get("answers"), dict) else {}
    answers = {}
    for q in R.CONCERNS[concern]["qs"]:
        if ans.get(q["id"]) not in q["options"]:
            no("answers." + q["id"], f"Choose an answer for: {q['text']}")
        answers[q["id"]] = ans[q["id"]]
    lang = b.get("language") or "en"
    if lang not in R.LANG:
        no("language", "Language must be en, te, hi or mr.")
    note = screen(_s(b.get("note"), 500), "note", lang)
    return {"concern": concern, "lang": lang, "removed": note["found"],
            "data": {"person": p, "forWhom": fw, "answers": answers, "note": note["text"], "save": b.get("save_chart") is True}}


def chart_of(p: dict) -> dict:
    la, lo, tz = _city(p["city"])
    return K.chart(p["dob"], p["tob"], la, lo, tz)


def qa(r) -> list[dict]:
    return [{"q": q["text"], "a": r["data"]["answers"][q["id"]]} for q in R.CONCERNS[r["concern"]]["qs"]]


# ---------------------------------------------------------------- drafting

def make_draft(rid: str):
    r = db.get(rid)
    if not r or r["status"] != "DRAFTING":
        return
    d = r["data"]
    d["job"] = job = d.get("job", 0) + 1
    d.update(facts=R.facts(chart_of(d["person"]), r["concern"], now_ut()), draft=None, warnings=[], draftError="")
    db.move(rid, ["DRAFTING"], data=d)
    note = "\n".join(x for x in (d["note"], d.get("reply") and f"Asked: {d['ask']} Answer: {d['reply']}") if x)
    out, error = None, ""
    try:
        if not settings.anthropic_api_key:
            raise RuntimeError("AI drafting is off because ANTHROPIC_API_KEY is not set")
        out = ai.draft(R.prompt(r["concern"], qa(r), note, r["lang"], d["forWhom"], d["facts"], now_ut()))
    except Exception as e:
        error = str(e)
        log.error("draft failed %s %s", rid, error)
    r = db.get(rid)
    if not r or r["status"] != "DRAFTING" or r["data"].get("job") != job:
        return
    r["data"].update(draft=out, draftError=error, warnings=R.check_draft(out, r["data"]["facts"]) if out else [])
    if out:
        r["data"]["original"] = [s["text"] for s in out["sections"]]
    notify("reading.pending_review", db.move(rid, ["DRAFTING"], status="PENDING_REVIEW", data=r["data"]))


def start(rid: str):
    """Queues a draft. If it breaks part way (say the database drops), tick() starts it again."""
    if rid in _starting:
        return
    _starting.add(rid)

    def run():
        try:
            make_draft(rid)
        except Exception as e:
            log.error("draft stopped %s %s", rid, type(e).__name__)
        finally:
            _starting.discard(rid)
    _pool.submit(run)


# ---------------------------------------------------------------- customer side

def iso(t_ms):
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).isoformat(timespec="seconds")


def due_at(r, hours: int) -> int:
    """A deadline in ms. Time spent waiting for the customer's answer is added on."""
    return (r["paid_at"] or 0) + db.paused(r, db.ms()) + hours * 3_600_000


def customer_view(r) -> dict:
    """Never includes the draft, the chart facts or the astrologer's notes."""
    o = {"id": r["id"], "external_ref": r["external_ref"], "status": r["status"], "concern": r["concern"],
         "concern_name": R.CONCERNS[r["concern"]]["name"], "language": r["lang"], "price_inr": cfg.price,
         "promise_hours": cfg.promise_hours, "refund_hours": cfg.refund_hours}
    if r["paid_at"]:
        o["promised_by"], o["refund_after"] = iso(due_at(r, cfg.promise_hours)), iso(due_at(r, cfg.refund_hours))
    if r["status"] == "NEEDS_CUSTOMER":
        o["question"] = r["data"]["ask"]
    if r["status"] == "DELIVERED":
        o["reading"] = r["final"]
    return o


async def body(request: Request) -> dict:
    try:
        b = await request.json()
    except Exception:
        raise Bad(400, "bad_request", "The request could not be read.")
    if not isinstance(b, dict):
        raise Bad(400, "bad_request", "The request could not be read.")
    return b


P = "/v1/jyotish"


@router.get(P + "/me")
def me_(me=Depends(who)):
    return {"name": me["name"], "role": me["role"], "test_mode": cfg.test_mode, "price_inr": cfg.price,
            "promise_hours": cfg.promise_hours, "refund_hours": cfg.refund_hours}


@router.get(P + "/concerns")
def concerns(request: Request, me=Depends(who)):
    fw = request.query_params.get("for")
    return [{"code": k, "name": R.CONCERNS[k]["name"], "questions": R.CONCERNS[k]["qs"]} for k in R.allowed_concerns(fw)]


@router.get(P + "/cities")
def cities(me=Depends(who)):
    return sorted(places.CITIES)


@router.get(P + "/labels")
def labels(me=Depends(who)):
    from .. import i18n
    return {"rashi": i18n.RASHI, "nakshatra": i18n.NAKSHATRA, "cities": [c.title() for c in sorted(places.CITIES)]}


@router.post(P + "/check-note")
async def check_note(request: Request, me=Depends(who)):
    b = await body(request)
    c = screen(_s(b.get("text"), 500), "text", b.get("language"))
    return {"text": c["text"], "removed": c["found"]}


def _ms(u):
    return int(round((E.ut_to_dt(u) - datetime(1970, 1, 1, tzinfo=timezone.utc)).total_seconds() * 1000))


@router.post(P + "/chart")
async def chart_view(request: Request, me=Depends(who)):
    """Full chart for the Kundli tab. Calculated and returned, never stored."""
    p = person(await body(request))
    c, now = chart_of(p), now_ut()
    d = K.dasha_at(c["dasha"], now)
    per = lambda a: [{"lord": x["lord"], "years": x["years"], "start": _ms(x["start"]), "end": _ms(x["end"])} for x in a]
    return {"lagna": c["lagna"], "grahas": c["grahas"], "sensitivity": c["sensitivity"], "kuja": c["kuja"], "now": _ms(now),
            "maha": per(c["dasha"]["maha"]), "antar": per(K.sub_periods(d["maha"]["i"], d["maha"]["start"], d["maha"]["years"])) if d else [],
            "running": d and [d["maha"]["lord"], d["antar"]["lord"]],
            "sade_sati": [{"phase": x["phase"], "start": _ms(x["start"]), "end": _ms(x["end"])} for x in K.sade_sati(c["grahas"]["Moon"]["sign"], now - 8 * 365.25, now + 30 * 365.25) if x["end"] > now]}


@router.post(P + "/match")
async def match_view(request: Request, me=Depends(who)):
    b = await body(request)
    return K.match(chart_of(person(b.get("groom"))), chart_of(person(b.get("bride"))))


@router.post(P + "/requests", status_code=201)
async def create(request: Request, me=Depends(who)):
    b, ref = await body(request), ref_of(me)
    customer, ext = ref or _s(b.get("customer_ref"), 100), None if ref else _s(b.get("external_ref"), 100)
    if not ref and (not customer or not ext or customer.startswith("test:")):
        raise Bad(400, "invalid", "customer_ref and external_ref are required.")
    if ext:
        x = db.by_ref(ext)
        if x:
            if x["customer_ref"] != customer:
                raise Bad(409, "duplicate_ref", "That external_ref belongs to another customer.")
            return customer_view(x)
    v = validate(b)
    r = db.create(ext, customer, v["concern"], v["lang"], v["data"])
    if not r:  # the same external_ref arrived twice at once
        r = db.by_ref(ext)
        if not r or r["customer_ref"] != customer:
            raise Bad(409, "duplicate_ref", "That external_ref belongs to another customer.")
    return {**customer_view(r), "removed_from_note": v["removed"], "birth_time_sensitive": chart_of(v["data"]["person"])["sensitivity"]}


@router.get(P + "/requests")
def list_mine(request: Request, me=Depends(who)):
    return db.mine(ref_of(me) or _s(request.query_params.get("customer_ref"), 100))


@router.get(P + "/requests/{rid}")
def get_one(rid: str, me=Depends(who)):
    return customer_view(own(me, rid))


@router.post(P + "/requests/{rid}/paid")
def paid(rid: str, me=Depends(who)):
    r = own(me, rid)
    if r["status"] == "AWAITING_PAYMENT" and db.move(rid, ["AWAITING_PAYMENT"], status="DRAFTING", paid_at=db.ms()):
        start(rid)
    return customer_view(db.get(rid))


@router.post(P + "/requests/{rid}/reply")
async def reply(rid: str, request: Request, me=Depends(who)):
    r = own(me, rid)
    if r["status"] != "NEEDS_CUSTOMER":
        raise Bad(409, "wrong_status", "There is no open question on this reading.")
    t = screen(_s((await body(request)).get("text"), 500), "text", r["lang"])
    if not t["text"]:
        raise Bad(400, "invalid", "Please write an answer.")
    r["data"]["reply"] = t["text"]
    if db.move(rid, ["NEEDS_CUSTOMER"], status="DRAFTING", asked_at=None, paused_ms=db.paused(r, db.ms()), data=r["data"]):
        start(rid)
    return customer_view(db.get(rid))


@router.delete(P + "/requests/{rid}")
def delete(rid: str, me=Depends(who)):
    db.erase(own(me, rid)["id"])
    return {"ok": True}


@router.get(P + "/charts/{ref}")
def saved(ref: str, me=Depends(admin)):
    return db.charts(ref)


@router.delete(P + "/charts/{ref}/{cid}")
def drop(ref: str, cid: str, me=Depends(admin)):
    if not db.drop_chart(ref, cid):
        raise Bad(404, "not_found", "No such saved chart.")
    return {"ok": True}


# ---------------------------------------------------------------- astrologer side

def held(me, rid, statuses=("PENDING_REVIEW",)) -> dict:
    r = db.get(rid)
    if not r:
        raise Bad(404, "not_found", "No such reading.")
    if r["status"] not in statuses:
        raise Bad(409, "wrong_status", "This reading has moved on. Go back to the list and open it again.")
    if r["reviewer_id"] != me["id"]:
        raise Bad(409, "not_yours", f"{r['reviewer']} is reviewing this one." if r["reviewer_id"] else "Open the reading first.")
    return r


def review_view(r) -> dict:
    d = r["data"]
    return {"id": r["id"], "status": r["status"], "concern": r["concern"], "concern_name": R.CONCERNS[r["concern"]]["name"],
            "language": r["lang"], "reviewer": r["reviewer"], "due": due_at(r, cfg.promise_hours),
            "person": d["person"], "for_whom": d["forWhom"], "answers": qa(r), "note": d["note"], "asked": d.get("ask", ""),
            "reply": d.get("reply", ""), "facts": d.get("facts", []), "draft": d.get("draft"), "warnings": d.get("warnings", []),
            "draft_error": d.get("draftError", "")}


_POOJA = ("pooja", "puja", "homa", "homam", "పూజ", "హోమ", "पूजा", "हवन", "होम")


def approval_warnings(d) -> list[str]:
    """The astrologer alone may suggest a pooja, and may write from their own reading of the chart."""
    out = []
    for w in R.check_draft(d["draft"], d["facts"]):
        i = int(w.split()[1]) - 1 if w.startswith("Section ") else -1
        secs, orig = d["draft"]["sections"], d.get("original") or []
        by_hand = 0 <= i < len(secs) and (i >= len(orig) or orig[i] != secs[i]["text"])
        pooja = "suggests a remedy or purchase" in w and w.rsplit(': "', 1)[-1].rstrip('"').lower() in _POOJA
        if by_hand and ("valid chart fact" in w or pooja):
            continue
        out.append(w)
    return out


def take_edits(r, secs):
    if not isinstance(secs, list) or not 1 <= len(secs) <= 6:
        raise Bad(400, "invalid", "Send between 1 and 6 sections.")
    old = (r["data"].get("draft") or {}).get("sections") or []
    r["data"]["draft"] = {**(r["data"].get("draft") or {}), "sections": [
        {"title": _s((x or {}).get("title"), 200), "text": _s((x or {}).get("text"), 4000), "basis": old[i]["basis"] if i < len(old) else []}
        for i, x in enumerate(secs)]}
    r["data"]["warnings"] = approval_warnings(r["data"])


@router.get(P + "/review/queue")
def rq(me=Depends(reviewer)):
    return [{"id": r["id"], "status": r["status"], "concern_name": R.CONCERNS[r["concern"]]["name"], "language": r["lang"],
             "reviewer": r["reviewer"], "mine": r["reviewer_id"] == me["id"], "paid_at": r["paid_at"], "due": due_at(r, cfg.promise_hours),
             "test": r["customer_ref"].startswith("test:")} for r in db.queue()]


@router.post(P + "/review/{rid}/open")
def r_open(rid: str, me=Depends(reviewer)):
    r = db.get(rid)
    if not r or not r["data"]:
        raise Bad(404, "not_found", "No such reading.")
    if not r["reviewer_id"]:
        db.claim(rid, me)
    r = db.get(rid)
    if r["reviewer_id"] and r["reviewer_id"] != me["id"]:
        raise Bad(409, "not_yours", f"{r['reviewer']} is reviewing this one.")
    return review_view(r)


@router.post(P + "/review/{rid}/release")
def r_release(rid: str, force: bool = False, me=Depends(reviewer)):
    r = db.get(rid)
    if not r:
        raise Bad(404, "not_found", "No such reading.")
    # The backend passes force=true only for a signed-in Kaamya admin
    if r["reviewer_id"] != me["id"] and not (me["role"] == "admin" or (me["role"] == "backend" and force)):
        raise Bad(403, "not_allowed", "Only the person reviewing it, or an admin, can release it.")
    db.release(rid)
    return {"ok": True}


@router.post(P + "/review/{rid}/redraft")
def r_redraft(rid: str, me=Depends(reviewer)):
    held(me, rid)
    if db.move(rid, ["PENDING_REVIEW"], status="DRAFTING"):
        start(rid)
    return review_view(db.get(rid))


@router.post(P + "/review/{rid}/save")
async def r_save(rid: str, request: Request, me=Depends(reviewer)):
    r = held(me, rid)
    take_edits(r, (await body(request)).get("sections"))
    return review_view(db.move(rid, ["PENDING_REVIEW"], data=r["data"]))


@router.post(P + "/review/{rid}/ask")
async def r_ask(rid: str, request: Request, me=Depends(reviewer)):
    r, t = held(me, rid), _s((await body(request)).get("question"), 200)
    if not t:
        raise Bad(400, "invalid", "Write the question first.")
    if r["data"].get("ask"):
        raise Bad(409, "already_asked", "One extra question has already been asked.")
    b = R.check_ask(t) or (R.check_input(t)["action"] != "ok" and "a restricted topic")
    if b:
        raise Bad(422, "question_not_allowed", f'This question can\'t be sent, because it asks about "{b}".')
    r["data"]["ask"] = t
    notify("reading.question", db.move(rid, ["PENDING_REVIEW"], status="NEEDS_CUSTOMER", asked_at=db.ms(), data=r["data"]))
    return {"ok": True}


@router.post(P + "/review/{rid}/approve")
async def r_approve(rid: str, request: Request, me=Depends(reviewer)):
    r, b = held(me, rid), await body(request)
    c, f = b.get("checks") or {}, b.get("feedback") or {}
    take_edits(r, b.get("sections"))
    if any(not x["title"] or not x["text"] for x in r["data"]["draft"]["sections"]):
        raise Bad(400, "invalid", "Fill in every section first.")
    if r["data"]["warnings"]:
        db.move(rid, ["PENDING_REVIEW"], data=r["data"])
        raise Bad(422, "checks_failed", "Fix the points listed, then approve.", warnings=r["data"]["warnings"])
    if not (c.get("chart") is True and c.get("safe") is True and c.get("answers") is True):
        raise Bad(400, "invalid", "Tick all three checks.")
    if f.get("draft") not in ("right", "small", "large", "wrong"):
        raise Bad(400, "invalid", "Say how good the draft was.")
    d = r["data"]
    final = {"name": d["person"]["name"], "reviewer": me["name"], "chart_saved": d["save"],
             "sections": [{"title": s["title"], "text": s["text"]} for s in d["draft"]["sections"]]}
    # Delivery and deletion of birth details, answers and draft happen in one step.
    n = db.move(rid, ["PENDING_REVIEW"], status="DELIVERED", delivered_at=db.ms(), final=final, data=None)
    if not n:
        raise Bad(409, "wrong_status", "This reading has moved on.")
    if d["save"]:
        db.save_chart(r["customer_ref"], {"person": d["person"], "for_whom": d["forWhom"]})
    orig = d.get("original")
    db.add_feedback("reading", me["name"], {
        "concern": r["concern"], "language": r["lang"], "ai_draft": bool(orig), "draft": f["draft"], "chart_right": f.get("chart_right") is not False,
        "sections_changed": sum(1 for i, s in enumerate(d["draft"]["sections"]) if i >= len(orig) or s["text"] != orig[i]) if orig else None,
        "minutes": max(1, round((db.ms() - (r["claimed_at"] or db.ms())) / 60000)), "comment": R.redact(_s(f.get("comment"), 1000))["text"]})
    notify("reading.delivered", n)
    return {"ok": True}


# ---------------------------------------------------------------- testing: rule choices, feedback, clean-up

@router.post(P + "/feedback/rules")
async def rules_fb(request: Request, me=Depends(who)):
    b = await body(request)
    a = b.get("answers")
    if not isinstance(a, list) or len(a) > 30:
        raise Bad(400, "invalid", "Send the answers.")
    db.add_feedback("rules", me["name"], {"answers": [{"q": _s((x or {}).get("q"), 100), "a": _s((x or {}).get("a"), 100)} for x in a],
                                          "comment": R.redact(_s(b.get("comment"), 1000))["text"]})
    return {"ok": True}


@router.get(P + "/feedback")
def fb(me=Depends(admin)):
    return db.feedback()


@router.get(P + "/feedback.csv")
def fb_csv(me=Depends(admin)):
    def cell(v):
        t = "" if v is None else str(v)
        return "'" + t if t[:1] in ("=", "+", "-", "@", "\t", "\r") else t
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    w.writerow(["Type", "Reviewer", "When", "Concern", "Language", "Draft was", "Chart right", "Sections changed", "Minutes", "Question", "Answer", "Comment"])
    for x in db.feedback():
        d, when = x["data"], datetime.fromtimestamp(x["at"] / 1000, IST).strftime("%d %b %Y %H:%M")
        if x["kind"] == "reading":
            w.writerow([cell(v) for v in ["Reading", x["reviewer"], when, d["concern"], d["language"], d["draft"] if d["ai_draft"] else "written by hand",
                                          "Yes" if d["chart_right"] else "No", d["sections_changed"], d["minutes"], "", "", d["comment"]]])
        else:
            for a in d["answers"]:
                w.writerow([cell(v) for v in ["Rule", x["reviewer"], when, "", "", "", "", "", "", a["q"], a["a"], ""]])
            if d.get("comment"):
                w.writerow([cell(v) for v in ["Rule", x["reviewer"], when, "", "", "", "", "", "", "Notes", "", d["comment"]]])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8")


@router.post(P + "/test/wipe")
def wipe(me=Depends(admin)):
    if not cfg.test_mode:
        raise Bad(403, "test_mode_off", "Only available in test mode.")
    return {"deleted": db.wipe_tests()}


# ---------------------------------------------------------------- test site (test mode only)

STATIC = Path(__file__).resolve().parent.parent / "static" / "jyotish"


@router.get("/jyotish/{name:path}", include_in_schema=False)
def site(name: str):
    if not (cfg.enabled and cfg.test_mode):
        raise Bad(404, "not_found", "Not found.")
    f = (STATIC / (name or "index.html")).resolve()
    if STATIC not in f.parents or not f.is_file():
        raise Bad(404, "not_found", "Not found.")
    return FileResponse(f, headers={"X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
                                    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; frame-ancestors 'none'"})


# ---------------------------------------------------------------- timers

def tick(now_ms: int | None = None):
    """Every minute: late notice after the promise, refund due after the limit, deletion of old data."""
    if not cfg.enabled:
        return
    now_ms = now_ms or db.ms()
    db.sweep(now_ms)
    for rid in db.drafting():
        start(rid)  # does nothing for drafts already under way
    for r in db.open_requests():
        if r["customer_ref"].startswith("test:"):
            continue  # pandits may take days over a test reading
        if r["status"] == "NEEDS_CUSTOMER":
            # The clock is stopped. After a while the astrologer carries on without the answer.
            if now_ms - r["asked_at"] > cfg.reply_hours * 3_600_000:
                notify("reading.pending_review", db.move(r["id"], ["NEEDS_CUSTOMER"], status="PENDING_REVIEW", asked_at=None,
                                                         paused_ms=db.paused(r, now_ms)))
            continue
        used = now_ms - r["paid_at"] - db.paused(r, now_ms)
        if used > cfg.refund_hours * 3_600_000:
            notify("reading.refund_due", db.move(r["id"], [r["status"]], status="REFUND_DUE", data=None))
        elif used > cfg.promise_hours * 3_600_000 and not r["late_sent"]:
            notify("reading.late", db.move(r["id"], [r["status"]], late_sent=1))


def _open() -> bool:
    """Checks the database and its key. False if the database can't be reached yet."""
    try:
        ok = db.key_ok()
    except Exception as e:
        log.error("Jyotish can't open the database yet (%s). Trying again in a minute", type(e).__name__)
        return False
    if not ok:
        cfg.enabled = False
        cfg.problems.append("KAAMYA_DATA_KEY (or KAAMYA_API_KEY, if no data key is set) does not match the key this database was created with. "
                            "Put the original key back; stored requests and readings can't be opened without it")
        log.error("Jyotish is off: %s", "; ".join(cfg.problems))
    return True


def startup():
    """A Jyotish problem never stops the service from starting: muhurtham runs either way."""
    if not cfg.enabled:
        log.error("Jyotish is off: %s", "; ".join(cfg.problems))
        return
    opened = _open()
    if not cfg.enabled:
        return
    log.info("Jyotish on. Test site %s", "ON at /jyotish/" if cfg.test_mode else "off")

    def loop(opened=opened):
        while cfg.enabled:
            try:
                opened = opened or _open()
                if opened:
                    tick()
            except Exception as e:
                log.error("jyotish tick: %s", e)
            time.sleep(60)
    threading.Thread(target=loop, daemon=True, name="jy-tick").start()
