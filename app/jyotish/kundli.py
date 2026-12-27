"""
Birth chart engine: lagna, nine grahas, houses, navamsa, Vimshottari dasha, sade sati, Kuja placement
and Ashtakoota matching. Pure calculation, no AI. Uses the same ephemeris as the muhurtham engine
(Drik, Lahiri, mean node). Times are `ut` floats (days since J2000), as in app.astro.ephemeris.
"""
from __future__ import annotations

import math
from datetime import datetime
from zoneinfo import ZoneInfo

from .. import i18n
from ..astro import ephemeris as E

NAK = 360.0 / 27.0
PADA = NAK / 4
YEAR = 365.25
GRAHAS = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
SIGN_LORD = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]
EXALT = {"Sun": 0, "Moon": 1, "Mars": 9, "Mercury": 5, "Jupiter": 3, "Venus": 11, "Saturn": 6}
COMBUST = {"Moon": (12, 12), "Mars": (17, 17), "Mercury": (14, 12), "Jupiter": (11, 11), "Venus": (10, 8), "Saturn": (15, 15)}
RASHI = i18n.RASHI["en"]
NAKSHATRA = i18n.NAKSHATRA["en"]


def birth_ut(dob: str, tob: str, tz: str) -> float:
    """Local civil birth time to ut. ZoneInfo knows India's 1942-45 war time (UTC+6:30)."""
    y, m, d = map(int, dob.split("-"))
    hh, mm = map(int, tob.split(":"))
    return E.dt_to_ut(datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(tz)))


def dignity(g: str, sign: int) -> str:
    if g not in EXALT:
        return ""
    if sign == EXALT[g]:
        return "Exalted"
    if sign == (EXALT[g] + 6) % 12:
        return "Debilitated"
    return "Own sign" if SIGN_LORD[sign] == g else ""


def place(lon: float, lagna_sign: int | None = None) -> dict:
    sign = math.floor(lon / 30)
    n = math.floor(lon / NAK)
    return {"lon": lon, "sign": sign, "deg": lon - sign * 30, "nak": n, "pada": math.floor((lon - n * NAK) / PADA) + 1,
            "house": 1 if lagna_sign is None else (sign - lagna_sign) % 12 + 1, "navamsa": math.floor(lon / (10 / 3)) % 12}


def chart(dob: str, tob: str, lat: float, lon: float, tz: str) -> dict:
    ut = birth_ut(dob, tob, tz)
    lagna = place(E.ascendant(ut, lat, lon))
    sun_lon = E.sidereal_lon("Sun", ut)
    grahas = {}
    for g in GRAHAS:
        p = place(E.sidereal_lon(g, ut), lagna["sign"])
        p["retro"] = True if g in ("Rahu", "Ketu") else False if g in ("Sun", "Moon") else E.is_retrograde(g, ut)
        p["dignity"] = dignity(g, p["sign"])
        c = COMBUST.get(g)
        p["combust"] = bool(c) and E.angular_sep(p["lon"], sun_lon) < c[1 if p["retro"] else 0]
        grahas[g] = p
    return {"ut": ut, "lagna": lagna, "grahas": grahas, "sensitivity": sensitivity(ut, lat, lon),
            "dasha": vimshottari(grahas["Moon"]["lon"], ut), "kuja": kuja(grahas, lagna["sign"])}


def sensitivity(ut: float, lat: float, lon: float, minutes: int = 5) -> list[str]:
    """Which parts of the chart would change if the stated birth time were a few minutes off."""
    def at(t):
        a, m = E.ascendant(t, lat, lon), E.sidereal_lon("Moon", t)
        return {"lagna": math.floor(a / 30), "navamsa": math.floor(a / (10 / 3)) % 12, "star": math.floor(m / NAK), "moon": math.floor(m / 30)}
    o, lo, hi = at(ut), at(ut - minutes / 1440), at(ut + minutes / 1440)
    return [k for k in ("lagna", "navamsa", "star", "moon") if lo[k] != o[k] or hi[k] != o[k]]


D_LORD = ["Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"]
D_YRS = [7, 20, 6, 10, 7, 18, 16, 19, 17]


def sub_periods(i: int, start: float, years: float) -> list[dict]:
    out, t = [], start
    for k in range(9):
        j = (i + k) % 9
        y = years * D_YRS[j] / 120
        out.append({"lord": D_LORD[j], "i": j, "start": t, "end": t + y * YEAR, "years": y})
        t += y * YEAR
    return out


def vimshottari(moon_lon: float, ut: float) -> dict:
    n = math.floor(moon_lon / NAK)
    i, done = n % 9, (moon_lon - n * NAK) / NAK
    return {"balance_years": D_YRS[i] * (1 - done), "maha": sub_periods(i, ut - done * D_YRS[i] * YEAR, 120)}


def _at(periods, ut):
    return next((x for x in periods if x["start"] <= ut < x["end"]), None)


def dasha_at(d: dict, ut: float) -> dict | None:
    m = _at(d["maha"], ut)
    if not m:
        return None
    a = _at(sub_periods(m["i"], m["start"], m["years"]), ut)
    p = a and _at(sub_periods(a["i"], a["start"], a["years"]), ut)
    return {"maha": m, "antar": a, "pratyantar": p}


KUJA = (1, 2, 4, 7, 8, 12)


def kuja(g: dict, lagna_sign: int) -> dict:
    def frm(s):
        return (g["Mars"]["sign"] - s) % 12 + 1
    r = {"lagna": frm(lagna_sign), "moon": frm(g["Moon"]["sign"]), "venus": frm(g["Venus"]["sign"])}
    soft = []
    if g["Mars"]["dignity"] in ("Own sign", "Exalted"):
        soft.append("Mars is in its " + ("exaltation" if g["Mars"]["dignity"] == "Exalted" else "own") + " sign")
    if g["Jupiter"]["sign"] == g["Mars"]["sign"]:
        soft.append("Jupiter is with Mars")
    return {"houses": r, "hits": [k for k in r if r[k] in KUJA], "soft": soft}


def sade_sati(moon_sign: int, a: float, b: float) -> list[dict]:
    """Saturn over the 12th, 1st and 2nd signs from the natal Moon, within [a, b]. phase 0, 1, 2."""
    def phase(t):
        k = (math.floor(E.sidereal_lon("Saturn", t) / 30) - moon_sign + 1) % 12
        return k if k < 3 else -1
    out, cur, s, t = [], phase(a), a, a + 5
    while t <= b + 5:
        tt = min(t, b)
        q = phase(tt)
        if q != cur or t > b:
            lo, hi = tt - 5, tt
            if q != cur:
                while hi - lo > 0.01:
                    mid = (lo + hi) / 2
                    if phase(mid) == cur:
                        lo = mid
                    else:
                        hi = mid
            else:
                hi = b
            if cur >= 0:
                out.append({"phase": cur, "start": s, "end": hi})
            s, cur = hi, q
        t += 5
    return out


# ---------------------------------------------------------------- Ashtakoota (36 gunas)
VARNA = [2, 1, 0, 3, 2, 1, 0, 3, 2, 1, 0, 3]
VARNA_N = ["Shudra", "Vaishya", "Kshatriya", "Brahmana"]
GANA = [0, 1, 2, 1, 0, 1, 0, 0, 2, 2, 1, 1, 0, 2, 0, 2, 0, 2, 2, 1, 1, 0, 2, 2, 1, 1, 0]
GANA_N = ["Deva", "Manushya", "Rakshasa"]
GANA_P = [[6, 6, 0], [5, 6, 0], [1, 0, 6]]  # [groom][bride]
NADI_N = ["Adi", "Madhya", "Antya"]
YONI_N = ["Horse", "Elephant", "Sheep", "Serpent", "Dog", "Cat", "Rat", "Cow", "Buffalo", "Tiger", "Deer", "Monkey", "Mongoose", "Lion"]
YONI = [0, 1, 2, 3, 3, 4, 5, 2, 5, 6, 6, 7, 8, 9, 8, 9, 10, 10, 4, 11, 12, 11, 13, 0, 13, 7, 1]
YONI_P = [[int(c) for c in r] for r in ["42232221013321", "24332222312320", "23421213312031", "33242111122202", "22124212210211",
          "22212402213321", "22111042222212", "12312224303221", "03312223412221", "11121120141121", "32220323214221",
          "33022322212432", "22301212222342", "10121121111224"]]
FRIEND = {"Sun": ["Moon", "Mars", "Jupiter"], "Moon": ["Sun", "Mercury"], "Mars": ["Sun", "Moon", "Jupiter"], "Mercury": ["Sun", "Venus"],
          "Jupiter": ["Sun", "Moon", "Mars"], "Venus": ["Mercury", "Saturn"], "Saturn": ["Mercury", "Venus"]}
ENEMY = {"Sun": ["Venus", "Saturn"], "Moon": [], "Mars": ["Mercury"], "Mercury": ["Moon"], "Jupiter": ["Mercury", "Venus"],
         "Venus": ["Sun", "Moon"], "Saturn": ["Sun", "Moon", "Mars"]}
VASHYA_N = ["Chatushpada", "Manava", "Jalachara", "Vanachara", "Keeta"]
VASHYA_P = [[2, 1, 1, 0.5, 1], [1, 2, 0.5, 0, 1], [1, 0.5, 2, 1, 1], [0, 0, 0, 2, 0], [1, 1, 1, 0, 2]]  # [groom][bride]


def _nadi(n):
    return [0, 1, 2, 2, 1, 0][n % 6]


def _rel(a, b):
    return 2 if a == b or b in FRIEND[a] else 0 if b in ENEMY[a] else 1


def _vashya(lon):
    s, half = math.floor(lon / 30), lon % 30 >= 15
    return [0, 0, 1, 2, 3, 1, 1, 4, 0 if half else 1, 2 if half else 0, 1, 2][s]


def _tara(a, b):
    return 0 if ((b - a) % 27) % 9 + 1 in (3, 5, 7) else 1.5


def match(groom: dict, bride: dict) -> dict:
    G, B = groom["grahas"]["Moon"], bride["grahas"]["Moon"]
    rows = []

    def add(key, meaning, g, b, got, mx):
        rows.append({"key": key, "meaning": meaning, "groom": g, "bride": b, "got": got, "max": mx})
    add("Varna", "Outlook and duties", VARNA_N[VARNA[G["sign"]]], VARNA_N[VARNA[B["sign"]]], 1 if VARNA[G["sign"]] >= VARNA[B["sign"]] else 0, 1)
    vg, vb = _vashya(G["lon"]), _vashya(B["lon"])
    add("Vashya", "Mutual pull", VASHYA_N[vg], VASHYA_N[vb], VASHYA_P[vg][vb], 2)
    add("Tara", "Health and fortune", NAKSHATRA[G["nak"]], NAKSHATRA[B["nak"]], _tara(B["nak"], G["nak"]) + _tara(G["nak"], B["nak"]), 3)
    add("Yoni", "Physical nature", YONI_N[YONI[G["nak"]]], YONI_N[YONI[B["nak"]]], YONI_P[YONI[G["nak"]]][YONI[B["nak"]]], 4)
    lg, lb = SIGN_LORD[G["sign"]], SIGN_LORD[B["sign"]]
    r = "".join(sorted(str(x) for x in (_rel(lg, lb), _rel(lb, lg))))
    add("Graha Maitri", "Friendship of minds", lg, lb, {"22": 5, "12": 4, "11": 3, "02": 1, "01": 0.5, "00": 0}[r], 5)
    add("Gana", "Temperament", GANA_N[GANA[G["nak"]]], GANA_N[GANA[B["nak"]]], GANA_P[GANA[G["nak"]]][GANA[B["nak"]]], 6)
    dist = (B["sign"] - G["sign"]) % 12 + 1
    add("Bhakoot", "Family and prosperity", RASHI[G["sign"]], RASHI[B["sign"]], 0 if dist in (2, 12, 5, 9, 6, 8) else 7, 7)
    add("Nadi", "Constitution and progeny", NADI_N[_nadi(G["nak"])], NADI_N[_nadi(B["nak"])], 0 if _nadi(G["nak"]) == _nadi(B["nak"]) else 8, 8)
    notes = []

    def zero(k):
        return next(x for x in rows if x["key"] == k)["got"] == 0
    if zero("Nadi"):
        if G["nak"] == B["nak"] and G["pada"] != B["pada"]:
            notes.append("Nadi is the same, but the couple share a star in different padas, which many texts accept as an exception.")
        elif G["sign"] == B["sign"] and G["nak"] != B["nak"]:
            notes.append("Nadi is the same, but the couple share a rashi with different stars, which many texts accept as an exception.")
        else:
            notes.append("Nadi is the same for both. The astrologer should check for exceptions before advising.")
    if zero("Bhakoot"):
        notes.append("Bhakoot scores zero, but the rashi lords are the same or friendly, which is commonly accepted as a cancellation."
                     if lg == lb or r == "22" else "Bhakoot scores zero. The astrologer should check for exceptions before advising.")
    kg, kb = bool(groom["kuja"]["hits"]), bool(bride["kuja"]["hits"])
    notes.append("Kuja placement is present in both charts, which is traditionally treated as balanced." if kg and kb
                 else f"Kuja placement is present in the {'groom' if kg else 'bride'}'s chart only. The astrologer should weigh cancellations." if kg or kb
                 else "Neither chart has a Kuja placement.")
    return {"rows": rows, "total": sum(x["got"] for x in rows), "max": 36, "notes": notes}
