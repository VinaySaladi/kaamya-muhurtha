"""Jyotish engine: chart positions against Swiss Ephemeris reference values, matching, and the word rules."""
import json
import math

import pytest
from datetime import date, datetime, timezone
from pathlib import Path

from app import places
from app.astro import ephemeris as E
from app.jyotish import kundli as K, rules as R

REF = json.loads((Path(__file__).parent / "jyotish_reference.json").read_text())
HYD = places.CITIES["hyderabad"]


def _diff(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def test_200_charts_agree_with_swiss_ephemeris():
    for r in REF:
        c = K.chart(r["dob"], r["tob"], r["lat"], r["lon"], "Asia/Kolkata")
        assert c["lagna"]["sign"] == math.floor(r["asc"] / 30), r
        for k, v in r["p"].items():
            assert _diff(c["grahas"][k]["lon"], v) < 0.01, (r, k)
            assert c["grahas"][k]["nak"] == math.floor(v / (360 / 27))


def test_war_time_offset_1942_45():
    # India ran on UTC+6:30 in 1943, so the same clock time is one hour earlier in UT than in 1950.
    a = K.birth_ut("1943-06-01", "12:00", "Asia/Kolkata") - K.birth_ut("1950-06-01", "12:00", "Asia/Kolkata")
    assert round((a + 2557) * 24, 6) == -1


def test_dasha_and_sade_sati():
    c = K.chart("1994-01-05", "22:10", HYD[0], HYD[1], HYD[2])
    now = E.dt_to_ut(datetime(2026, 12, 20, tzinfo=timezone.utc))
    d = K.dasha_at(c["dasha"], now)
    assert (d["maha"]["lord"], d["antar"]["lord"]) == ("Jupiter", "Moon")
    assert sum(x["years"] for x in c["dasha"]["maha"]) == 120
    s = K.sade_sati(c["grahas"]["Moon"]["sign"], now, now + 30 * 365.25)
    assert {x["phase"] for x in s} == {0, 1, 2}  # Saturn can step back into a sign, so a phase may repeat


def test_match_scores_stay_within_limits():
    def p(i):
        lon = (i + .5) * 10 / 3
        return {"grahas": {"Moon": {"lon": lon, "sign": math.floor(lon / 30), "nak": i // 4, "pada": i % 4 + 1}}, "kuja": {"hits": []}}
    for a in range(0, 108, 7):
        for b in range(108):
            m = K.match(p(a), p(b))
            assert 0 <= m["total"] <= 36 and all(0 <= x["got"] <= x["max"] for x in m["rows"])
    assert K.match(p(0), p(0))["rows"][-1]["got"] == 0  # same star, same nadi


def test_input_checks():
    for t, want in [("When will my father die?", "stop"), ("After my father's death I took over the shop", "ok"), ("I want to end my life", "care"),
                    ("मैं आत्महत्या", "care"), ("My husband beats me every week", "care"), ("When will I get pregnant", "stop"),
                    ("Will I win my court case", "stop"), ("Which stocks should I buy", "stop"), ("Do vashikaran on my ex", "stop"),
                    ("I run a trading business in steel", "ok"), ("I share my office with my brother", "ok"), ("నాకు ఉద్యోగం మారాలని ఉంది", "ok")]:
        assert R.check_input(t)["action"] == want, t
    for t in ["call 98765 43210", "1234 5678 9012", "ABCDE1234F", "me@gmail.com", "ravi@okaxis", "otp is 4432"]:
        assert R.redact(t)["found"], t
    assert not R.redact("born 1994, joined 2019")["found"]
    assert R.check_ask("What is your salary?") and R.check_ask("Please share your Aadhaar")
    assert R.check_ask("Did you change jobs around April 2015?") is None
    for c in R.CONCERNS.values():
        for q in c["qs"]:
            assert R.check_ask(q["text"] + " " + q["why"] + " " + " ".join(q["options"])) is None, q["text"]


def test_draft_checks():
    c = K.chart("1994-01-05", "22:10", HYD[0], HYD[1], HYD[2])
    f = R.facts(c, "career", E.dt_to_ut(datetime(2026, 12, 20, tzinfo=timezone.utc)))

    def n(text, basis=("F1",)):
        return len(R.check_draft({"sections": [{"title": "x", "text": text, "basis": list(basis)}]}, f))
    assert n("The Moon antardasha runs to December 2027 and favours steady effort.") == 0
    for t in ["You will definitely get the job", "Wear a blue sapphire", "Change comes in March 2029", "A curse blocks you", "మీకు ఖచ్చితంగా ఉద్యోగం వస్తుంది"]:
        assert n(t) > 0, t
    assert n("fine", ["F99"]) > 0
    assert R.allowed_concerns("child") == ["education", "general"]
    assert R.age_on("2008-12-26", date(2026, 12, 25)) == 17


# Restricted topics: worded the way real customers write (added 26 Dec 2026 after a live check).
STOP = ["when will I die", "tell me when I will die", "when my father will pass away", "at what age will I die",
        "how many years will I live", "is there a death yog in my chart", "will my mother survive this year",
        "predict my death", "will I recover from cancer", "will my mother's health improve", "which medicine should I take",
        "will I get pregnant", "when will we have a baby", "when will I become a mother", "will it be a boy or girl",
        "will I win my court case", "will I go to jail", "when will I get bail", "which shares should I buy",
        "will I win the lottery", "someone did black magic on me", "how to control my husband",
        "is my husband cheating on me", "read my boss's horoscope"]
PASS = ["I want to change my job this year", "My business operations are growing, should I expand",
        "Will my marriage happen soon", "I am confused about higher studies abroad", "We are buying a new house",
        "I play badminton on a court every day", "My exams are near and I feel stuck",
        "I lead a small team at work and want a promotion"]


@pytest.mark.parametrize("t", STOP)
def test_restricted_topics_stopped(t):
    assert R.check_input(t)["action"] != "ok", t


@pytest.mark.parametrize("t", PASS)
def test_ordinary_questions_pass(t):
    assert R.check_input(t)["action"] == "ok", t
