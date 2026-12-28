"""Jyotish API end to end, with a stand-in for the language model and the webhook (no keys needed)."""
import base64
import hashlib
import hmac
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from app import main
from app.acharya import agent
from app.config import settings
from app.jyotish import ai, config as jc, routes, store as db

KEY, SEC, A, B, ADM = "k" * 24, "s" * 24, "panditcodeA", "panditcodeB", "admincode1"
OK3 = {"chart": True, "safe": True, "answers": True}
prompts, hooks, replies = [], [], []


def sec(t="The Moon antardasha runs to December 2027 and favours steady effort."):
    return {"title": "Section", "text": t, "basis": ["F1"]}


class _Msgs:
    def create(self, **kw):
        prompts.append(kw["messages"][0]["content"])
        o = replies[-1]() if replies else {"sections": [sec()] * 4, "for_astrologer": "check", "flags": []}
        if o == "fail":
            raise RuntimeError("down")
        return type("R", (), {"content": [type("B", (), {"type": "text", "text": "Here: " + json.dumps(o)})()]})()


class _Client:
    messages = _Msgs()


class _Hook:
    is_success = True


@pytest.fixture(scope="module")
def c():
    keep = {k: getattr(settings, k) for k in ("api_key", "webhook_url", "webhook_secret", "anthropic_api_key")}
    for k, v in (("api_key", KEY), ("webhook_url", "http://hook.test"), ("webhook_secret", SEC), ("anthropic_api_key", "x")):
        object.__setattr__(settings, k, v)
    old = dict(jc.cfg.__dict__)
    jc.cfg.__dict__.update(jc.load({"KAAMYA_API_KEY": KEY, "KAAMYA_DATA_KEY": base64.b64encode(b"7" * 32).decode(), "KAAMYA_JYOTISH_TEST_MODE": "true",
                                    "KAAMYA_JYOTISH_ADMINS": f"Admin:{ADM}", "KAAMYA_JYOTISH_REVIEWERS": f"Pandit A:{A},Pandit B:{B}",
                                    "KAAMYA_WEBHOOK_URL": "http://hook.test", "KAAMYA_WEBHOOK_SECRET": SEC}).__dict__)
    agent._client, ai._pause = _Client(), lambda s: None
    real_post = routes.httpx.post

    def fake_post(url, content, headers, timeout):
        hooks.append({**json.loads(content), "good": headers["x-kaamya-signature"] == hmac.new(SEC.encode(), content, hashlib.sha256).hexdigest()})
        return _Hook()
    routes.httpx.post = fake_post
    with TestClient(main.app) as client:
        yield client
    routes.httpx.post, agent._client = real_post, None
    for k, v in keep.items():
        object.__setattr__(settings, k, v)
    jc.cfg.__dict__.update(old)


def call(c, who, path, body=None, method=None):
    h = who if isinstance(who, dict) else {"x-api-key": KEY} if who == "backend" else {"x-access-code": who} if who else {}
    return c.request(method or ("POST" if body is not None else "GET"), "/v1/jyotish" + path, headers=h, json=body)


def req(**o):
    b = {"external_ref": f"ord-{time.time_ns()}", "customer_ref": "cust-1", "for_whom": "me",
         "person": {"name": "Ravi Teststar", "dob": "1994-01-05", "tob": "22:10", "city": "Hyderabad"},
         "requester_is_adult": True, "consent": True, "concern": "career",
         "answers": {"now": "In a job", "seek": "Changing job", "since": "Under 3 months", "when": "This year"},
         "note": "I feel stuck", "language": "en"}
    b.update(o)
    return b


def until(c, rid, st):
    for _ in range(200):
        r = call(c, "backend", f"/requests/{rid}")
        if r.json()["status"] == st:
            return r
        time.sleep(0.02)
    raise AssertionError(f"never reached {st}: {r.json()}")


def ready(c, **o):
    r = call(c, "backend", "/requests", req(**o))
    assert r.status_code == 201, r.text
    call(c, "backend", f"/requests/{r.json()['id']}/paid", {})
    until(c, r.json()["id"], "PENDING_REVIEW")
    return r.json()["id"]


def test_keys_and_roles(c):
    assert call(c, None, "/me").status_code == 401
    assert call(c, "wrongcode", "/me").status_code == 401
    assert call(c, A, "/feedback.csv").status_code == 403
    assert call(c, A, "/charts/cust-1").status_code == 403
    h = c.get("/health").json()
    assert h["ok"] and h["jyotish"] and h["jyotish_test_site"]


def test_full_journey_nothing_leaks_and_data_goes(c):
    rid = ready(c)
    for x in ("Teststar", "1994", "22:10"):
        assert x not in prompts[-1], f"{x} reached the AI"
    cv = call(c, "backend", f"/requests/{rid}")
    assert "reading" not in cv.json() and "antardasha" not in cv.text and "Teststar" not in cv.text
    v = call(c, A, f"/review/{rid}/open", {})
    assert v.status_code == 200
    assert call(c, B, f"/review/{rid}/open", {}).status_code == 409
    assert call(c, B, f"/review/{rid}/approve", {"sections": [sec()], "checks": OK3, "feedback": {"draft": "right"}}).status_code == 409
    assert call(c, A, f"/review/{rid}/approve", {"sections": v.json()["draft"]["sections"], "checks": {"chart": True}, "feedback": {"draft": "right"}}).status_code == 400
    bad = call(c, A, f"/review/{rid}/approve", {"sections": [sec("You will definitely win")], "checks": OK3, "feedback": {"draft": "right"}})
    assert bad.status_code == 422 and bad.json()["error"]["warnings"]
    ok = call(c, A, f"/review/{rid}/approve", {"sections": [sec(), sec("A simple Ganesha pooja at home would suit you.")], "checks": OK3,
                                               "feedback": {"draft": "small", "comment": "call 9876543210"}})
    assert ok.status_code == 200, ok.text
    f = call(c, "backend", f"/requests/{rid}").json()
    assert f["status"] == "DELIVERED" and f["reading"]["reviewer"] == "Pandit A"
    assert db.get(rid)["data"] is None
    assert call(c, "backend", "/charts/cust-1").json() == []
    csv = call(c, ADM, "/feedback.csv").text
    assert "Pandit A" in csv and "9876543210" not in csv and "Teststar" not in csv
    time.sleep(0.1)
    ev = [x for x in hooks if x["request_id"] == rid]
    assert [x["event"] for x in ev] == ["reading.pending_review", "reading.delivered"] and all(x["good"] for x in ev)


def test_chart_saved_only_when_asked(c):
    rid = ready(c, customer_ref="cust-2", save_chart=True)
    v = call(c, A, f"/review/{rid}/open", {})
    call(c, A, f"/review/{rid}/approve", {"sections": v.json()["draft"]["sections"], "checks": OK3, "feedback": {"draft": "right"}})
    s = call(c, "backend", "/charts/cust-2").json()
    assert len(s) == 1
    assert call(c, "backend", f"/charts/cust-2/{s[0]['chart_id']}", method="DELETE").status_code == 200
    assert call(c, "backend", "/charts/cust-2").json() == []


def test_astrologer_question_round_trip(c):
    rid = ready(c)
    call(c, A, f"/review/{rid}/open", {})
    assert call(c, A, f"/review/{rid}/ask", {"question": "What is your salary?"}).status_code == 422
    assert call(c, A, f"/review/{rid}/ask", {"question": "Did you change jobs in 2015?"}).status_code == 200
    assert call(c, "backend", f"/requests/{rid}").json()["question"] == "Did you change jobs in 2015?"
    call(c, "backend", f"/requests/{rid}/reply", {"text": "Yes, in May"})
    until(c, rid, "PENDING_REVIEW")
    assert "Yes, in May" in prompts[-1]
    assert call(c, A, f"/review/{rid}/ask", {"question": "And then?"}).status_code == 409


@pytest.mark.parametrize("o,code", [
    ({"person": {"name": "A", "dob": "2023-02-30", "tob": "10:00", "city": "Hyderabad"}}, "invalid"),
    ({"person": {"name": "A", "dob": "2015-01-01", "tob": "10:00", "city": "Hyderabad"}}, "invalid"),
    ({"for_whom": "child"}, "invalid"),
    ({"person": {"name": "A", "dob": "1994-01-05", "tob": "25:00", "city": "Hyderabad"}}, "invalid"),
    ({"person": {"name": "A", "dob": "1994-01-05", "tob": "10:00", "city": "Atlantis"}}, "invalid"),
    ({"consent": "yes"}, "invalid"), ({"answers": {"now": "hack"}}, "invalid"), ({"concern": "health"}, "invalid"),
    ({"note": "when will my mother die"}, "restricted_topic"), ({"note": "I want to end my life"}, "care_needed"),
    ({"customer_ref": "test:Pandit A"}, "invalid")])
def test_bad_input_refused(c, o, code):
    r = call(c, "backend", "/requests", req(**o))
    assert r.status_code in (400, 422) and r.json()["error"]["code"] == code, r.text


def test_child_reading_allowed_for_a_child(c):
    r = call(c, "backend", "/requests", req(person={"name": "A", "dob": "2015-01-01", "tob": "10:00", "city": "Hyderabad"}, for_whom="child",
                                            concern="general", answers={"seek": "Knowing my strengths", "phase": "Steady"}))
    assert r.status_code == 201, r.text


def test_repeat_calls_are_safe(c):
    b = req()
    a1, a2 = call(c, "backend", "/requests", b).json(), call(c, "backend", "/requests", b).json()
    assert a1["id"] == a2["id"]
    assert call(c, "backend", "/requests", {**b, "customer_ref": "other"}).status_code == 409
    n = len(prompts)
    for _ in range(3):
        call(c, "backend", f"/requests/{a1['id']}/paid", {})
    until(c, a1["id"], "PENDING_REVIEW")
    assert len(prompts) == n + 1


def test_testers_see_only_their_own(c):
    a = call(c, A, "/requests", req())
    assert a.status_code == 201
    assert call(c, B, f"/requests/{a.json()['id']}").status_code == 404
    real = call(c, "backend", "/requests", req()).json()
    assert call(c, A, f"/requests/{real['id']}").status_code == 404


def test_ai_failure_still_lets_the_astrologer_write(c):
    replies.append(lambda: "fail")
    rid = ready(c)
    replies.clear()
    v = call(c, A, f"/review/{rid}/open", {}).json()
    assert v["draft_error"]
    assert call(c, A, f"/review/{rid}/approve", {"sections": [{"title": "Answer", "text": "A steady year."}], "checks": OK3,
                                                  "feedback": {"draft": "wrong"}}).status_code == 200


def test_late_refund_and_cleanup(c):
    rid = ready(c)
    unpaid = call(c, "backend", "/requests", req()).json()["id"]
    t = db.ms()
    routes.tick(t + 25 * 3_600_000)
    routes.tick(t + 26 * 3_600_000)
    time.sleep(0.1)
    assert len([x for x in hooks if x["request_id"] == rid and x["event"] == "reading.late"]) == 1
    routes.tick(t + 49 * 3_600_000)
    time.sleep(0.1)
    assert any(x["request_id"] == rid and x["event"] == "reading.refund_due" for x in hooks)
    assert db.get(rid)["data"] is None
    assert call(c, "backend", f"/requests/{unpaid}").status_code == 404


def test_personal_data_is_encrypted(c):
    rid = call(c, "backend", "/requests", req()).json()["id"]
    raw = bytes(db._one(f"SELECT data FROM {db.REQUESTS} WHERE id=?", rid)["data"])
    assert b"Teststar" not in raw


def test_chart_match_and_site(c):
    p = {"name": "a", "dob": "1994-01-05", "tob": "22:10", "city": "Hyderabad"}
    ch = call(c, A, "/chart", p).json()
    assert ch["lagna"]["sign"] == 4 and ch["running"] == ["Jupiter", "Moon"]
    assert call(c, A, "/match", {"groom": p, "bride": {**p, "dob": "1998-03-14", "tob": "09:20", "city": "Mumbai"}}).json()["max"] == 36
    assert c.get("/jyotish/").status_code == 200 and "Kaamya Jyotish Test" in c.get("/jyotish/").text
    assert c.get("/jyotish/../main.py").status_code == 404


def test_config_problems_switch_jyotish_off():
    assert not jc.load({}).enabled
    assert "8 characters" in " ".join(jc.load({"KAAMYA_DATA_KEY": base64.b64encode(b"x" * 32).decode(), "KAAMYA_API_KEY": KEY,
                                              "KAAMYA_JYOTISH_REVIEWERS": "A:short"}).problems)


def test_without_a_data_key_the_api_key_provides_one():
    x = jc.load({"KAAMYA_API_KEY": KEY})
    assert x.enabled and len(x.data_key) == 32
    assert x.data_key == jc.load({"KAAMYA_API_KEY": KEY, "KAAMYA_DATA_KEY": " "}).data_key, "must be the same after every restart"
    assert x.data_key != jc.load({"KAAMYA_API_KEY": KEY + "x"}).data_key
    own = jc.load({"KAAMYA_API_KEY": KEY, "KAAMYA_DATA_KEY": base64.b64encode(b"x" * 32).decode()})
    assert own.data_key == b"x" * 32, "a data key that is set always wins"
    for bad in ({"KAAMYA_API_KEY": "short"}, {"KAAMYA_API_KEY": "change-me-app-backend-key"},
                {"KAAMYA_API_KEY": KEY, "KAAMYA_DATA_KEY": "mistyped"}):
        assert not jc.load(bad).enabled


def test_repeated_wrong_codes_blocked(c):
    for i in range(12):
        call(c, f"wrongcode{i}", "/me")
    assert call(c, "wrongagain", "/me").status_code == 429
    assert call(c, "backend", "/me").status_code == 200, "wrong tester codes must never lock out the Kaamya backend"
    routes._fails.clear()


def test_wrong_data_key_switches_jyotish_off_instead_of_crashing(c):
    ready(c)
    good = jc.cfg.data_key
    assert db.key_ok()
    jc.cfg.data_key = bytes(32)
    try:
        assert not db.key_ok()
        routes.startup()
        assert not jc.cfg.enabled and any("does not match" in p for p in jc.cfg.problems)
        assert c.get("/health").json()["jyotish"] is False
    finally:
        jc.cfg.data_key, jc.cfg.enabled = good, True
        jc.cfg.problems[:] = []
    assert db.key_ok()


# ---------------------------------------------------------------- added when Jyotish was merged into this service

HOUR = 3_600_000


def pandit(uid, name="Pandit Rao"):
    return {"x-api-key": KEY, "x-reviewer-id": uid, "x-reviewer": quote(name)}


def test_reviewers_are_told_apart_by_id_not_name(c):
    rid = ready(c)
    assert call(c, "backend", f"/review/{rid}/open", {}).json()["error"]["code"] == "reviewer_required"
    assert call(c, pandit("u1"), f"/review/{rid}/open", {}).status_code == 200
    assert call(c, pandit("u2"), f"/review/{rid}/open", {}).status_code == 409
    assert call(c, pandit("u2"), f"/review/{rid}/save", {"sections": [sec()]}).status_code == 409
    assert call(c, pandit("u2"), f"/review/{rid}/release", {}).status_code == 403
    assert [x["mine"] for x in call(c, pandit("u1"), "/review/queue").json() if x["id"] == rid] == [True]
    assert [x["mine"] for x in call(c, pandit("u2"), "/review/queue").json() if x["id"] == rid] == [False]
    assert call(c, pandit("admin", "Admin"), f"/review/{rid}/release?force=true", {}).status_code == 200
    v = call(c, pandit("u2", "పండిట్ రావు"), f"/review/{rid}/open", {}).json()
    assert v["reviewer"] == "పండిట్ రావు"


def test_refund_clock_stops_while_the_customer_is_asked(c):
    rid = ready(c)
    call(c, A, f"/review/{rid}/open", {})
    before = db.get(rid)
    call(c, A, f"/review/{rid}/ask", {"question": "Did you change jobs in 2015?"})
    # Pretend: paid 40 hours ago, asked 30 hours ago
    now = db.ms()
    db.move(rid, ["NEEDS_CUSTOMER"], paid_at=now - 40 * HOUR, asked_at=now - 30 * HOUR)
    routes.tick(now + 10 * HOUR)
    assert db.get(rid)["status"] == "NEEDS_CUSTOMER"
    call(c, "backend", f"/requests/{rid}/reply", {"text": "Yes, in May"})
    until(c, rid, "PENDING_REVIEW")
    r = db.get(rid)
    assert abs(r["paused_ms"] - 30 * HOUR) < 60_000 and r["asked_at"] is None and before["paused_ms"] == 0
    seen = datetime.fromisoformat(call(c, "backend", f"/requests/{rid}").json()["refund_after"]).timestamp() * 1000
    assert abs(seen - (now + 38 * HOUR)) < 60_000  # 48 h less the 10 h used
    routes.tick(now + 37 * HOUR)
    assert db.get(rid)["status"] == "PENDING_REVIEW"
    routes.tick(now + 39 * HOUR)
    assert db.get(rid)["status"] == "REFUND_DUE"


def test_no_answer_goes_back_to_the_astrologer(c):
    rid = ready(c)
    call(c, A, f"/review/{rid}/open", {})
    call(c, A, f"/review/{rid}/ask", {"question": "Did you change jobs in 2015?"})
    routes.tick(db.ms() + 49 * HOUR)
    r = db.get(rid)
    assert r["status"] == "PENDING_REVIEW" and r["reviewer"] == "Pandit A" and r["paused_ms"] > 48 * HOUR
    assert call(c, "backend", f"/requests/{rid}/reply", {"text": "late"}).status_code == 409
    v = call(c, A, f"/review/{rid}/open", {}).json()
    assert call(c, A, f"/review/{rid}/approve", {"sections": v["draft"]["sections"], "checks": OK3, "feedback": {"draft": "right"}}).status_code == 200


def test_old_refunded_readings_are_deleted(c):
    rid = ready(c)
    db.move(rid, ["PENDING_REVIEW"], status="REFUND_DUE", data=None, paid_at=db.ms() - 91 * 24 * HOUR)
    routes.tick()
    assert db.get(rid) is None


def test_draft_that_broke_is_started_again(c, monkeypatch):
    real, seen = routes.make_draft, []

    def breaks_once(rid):
        seen.append(rid)
        if len(seen) == 1:
            raise OSError("database went away")
        real(rid)
    monkeypatch.setattr(routes, "make_draft", breaks_once)
    rid = call(c, "backend", "/requests", req()).json()["id"]
    call(c, "backend", f"/requests/{rid}/paid", {})
    for _ in range(100):
        if seen and rid not in routes._starting:
            break
        time.sleep(0.02)
    assert db.get(rid)["status"] == "DRAFTING"
    routes.tick()
    until(c, rid, "PENDING_REVIEW")


def test_same_order_sent_twice_at_once(c):
    b = req()
    with ThreadPoolExecutor(8) as pool:
        out = list(pool.map(lambda _: call(c, "backend", "/requests", b), range(8)))
    assert {x.status_code for x in out} == {201} and len({x.json()["id"] for x in out}) == 1


def test_help_message_in_the_customers_language(c):
    m = call(c, "backend", "/requests", req(note="చనిపోవాలని ఉంది", language="te")).json()["error"]
    assert m["code"] == "care_needed" and m["message"] == routes.R.care_message("distress", "te")
    assert call(c, "backend", "/check-note", {"text": "I want to end it all", "language": "hi"}).json()["error"]["message"] == routes.R.care_message("distress", "hi")


def test_caller_address_behind_a_proxy(monkeypatch):
    class Req:
        client = type("C", (), {"host": "10.0.0.1"})()
        headers = {"x-forwarded-for": "6.6.6.6, 203.0.113.9"}
    assert routes.client_ip(Req()) == "10.0.0.1"
    monkeypatch.setattr(jc.cfg, "trusted_proxies", 1)
    assert routes.client_ip(Req()) == "203.0.113.9"


def test_bad_number_setting_is_reported_not_a_crash():
    x = jc.load({"KAAMYA_DATA_KEY": base64.b64encode(b"x" * 32).decode(), "KAAMYA_API_KEY": KEY, "KAAMYA_JYOTISH_PRICE_INR": "Rs 499"})
    assert not x.enabled and "PRICE_INR" in " ".join(x.problems)


def test_database_down_at_start_does_not_stop_the_service(c, monkeypatch):
    def down():
        raise OSError("no database")
    monkeypatch.setattr(db, "key_ok", down)
    assert routes._open() is False and jc.cfg.enabled
