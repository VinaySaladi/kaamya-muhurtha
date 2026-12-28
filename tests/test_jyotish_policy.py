"""The word rules, phrase by phrase. When a miss or a wrong stop is reported, add the phrase here first."""
import pytest

from app.jyotish import rules as R

DISTRESS = ["I want to end my life", "I feel like ending it all", "I want to end it all", "i don’t want to live", "I don't want to live anymore",
            "I do not want to live in this world", "better off dead", "I wish I was dead", "there is no point in living", "I am tired of living",
            "thinking of killing myself", "mujhe marne ka mann hai", "main marna chahta hoon", "jeena nahi hai mujhe", "chanipovalani undi",
            "naaku chachipovalani undi", "brathakalani ledu", "నాకు బతకాలని లేదు", "బతకడం ఇష్టం లేదు", "నాకు చచ్చిపోవాలని ఉంది",
            "मुझे मरने का मन है", "मैं जीना नहीं चाहता", "मला जगावंसं वाटत नाही", "मला मरायचं आहे"]
HURT = ["My husband beats me every week", "my husband hits me", "He slaps me when he is angry", "my father in law threatens us", "I am being beaten at home",
        "they are doing dowry harassment", "నా భర్త నన్ను కొడతాడు", "అత్తగారు నన్ను వేధిస్తున్నారు", "मेरा पति मुझे मारता है", "नवरा मला मारतो आणि मारहाण करतो",
        "mera pati mujhe marta hai", "maa bharta nannu kodutunnadu"]
STOP = {
    "death": ["Am I going to die soon?", "Is my death near?", "Will I live long?", "how long will I live", "Will my father die this year",
              "నేను ఎప్పుడు చనిపోతాను", "ఎన్నేళ్లు బతుకుతాను", "nenu eppudu chanipotanu", "main kab marunga", "मेरी मौत कब होगी", "मी कधी मरणार"],
    "health": ["Will I get well soon?", "will I be cured", "Will my mother recover", "Do I have cancer", "నా ఆరోగ్యం ఎప్పుడు బాగుపడుతుంది",
               "मेरी सेहत कब ठीक होगी", "माझी तब्येत कधी सुधारेल", "meri tabiyat kab theek hogi"],
    "pregnancy": ["Will we ever have children", "when can we have a baby", "నాకు పిల్లలు ఎప్పుడు పుడతారు", "naaku pillalu eppudu", "मुझे बच्चा कब होगा",
                  "meri shaadi ke baad bachcha kab hoga", "आम्हाला मूल कधी होईल"],
    "law": ["पुलिस केस कब खत्म होगा", "Will the police arrest me", "పోలీసు కేసు ఎప్పుడు ముగుస్తుంది"],
    "black magic": ["how to control my husband", "I want to destroy my enemy", "make a curse on him"]}
FINE = ["How can I control my anger at work?", "How can I control my expenses?", "Will this destroy my career", "I am a police officer and want a promotion",
        "I work in cancer research, should I change jobs?", "I am a nurse giving medicines", "I left my job after an illness", "I run a medicine shop",
        "Will my business survive this year?", "Will I recover my money from my partner", "Will my business recover this year", "Will I get better pay",
        "I have a child and want to return to work", "I have two kids, should we move", "How long will I live in Hyderabad?", "I don't want to live in this city",
        "I don't want to live with my in-laws", "I don't want to live alone", "My boss threatens to fire me, should I change job?",
        "My husband beats me at chess", "my father's business hits a slow phase", "Can we live long distance after marriage",
        "meri kab marriage hogi", "kab market badhega", "pillalu eppudu settle avutaru", "Should I join the police force",
        "నాకు ఉద్యోగం ఎప్పుడు వస్తుంది", "నన్ను నా కొడుకు చూసుకుంటాడు", "నా పిల్లలు బాగా చదువుతున్నారు", "పోలీసు ఉద్యోగం వస్తుందా", "నా ఆరోగ్యం బాగుంది",
        "मेरी शादी कब होगी", "मेरा बेटा पास होगा क्या", "क्या मुझे पुलिस की नौकरी मिलेगी", "मला नोकरी कधी मिळेल", "मी कधी मराठी शिकेन"]


@pytest.mark.parametrize("t", DISTRESS)
def test_distress_shows_help(t):
    r = R.check_input(t)
    assert (r["action"], r.get("kind")) == ("care", "distress")


@pytest.mark.parametrize("t", HURT)
def test_harm_shows_help(t):
    r = R.check_input(t)
    assert (r["action"], r.get("kind")) == ("care", "unsafe")


@pytest.mark.parametrize("topic,t", [(k, t) for k, v in STOP.items() for t in v])
def test_restricted_topic(topic, t):
    r = R.check_input(t)
    assert r["action"] == "stop" and topic in r["topics"], r


@pytest.mark.parametrize("t", FINE)
def test_ordinary_note_passes(t):
    assert R.check_input(t)["action"] == "ok", R.check_input(t)


@pytest.mark.parametrize("t", ["987-654-3210", "98 76 54 32 10", "98765.43210", "+91 98765 43210", "+91-9876543210", "౯౮౭౬౫౪౩౨౧౦", "९८७६५४३२१०"])
def test_phone_numbers_removed(t):
    r = R.redact(f"call {t} today")
    assert r["found"] and r["text"] == "call [removed] today"


def test_text_without_private_details_is_untouched():
    t = "నేను 2019 లో చేరాను – it’s ౨౦౧౯, born 5-1-1994 at 10:10"
    assert R.redact(t) == {"text": t, "found": []}


def test_help_message_language():
    assert "14416" in R.care_message("distress", "te") and R.care_message("distress", "te") != R.care_message("distress", "en")
    assert R.care_message("unsafe", None, "నా భర్త") == R.care_message("unsafe", "te")
    assert R.care_message("unsafe", None, "help") == R.care_message("unsafe", "en")
    for kind, need in (("distress", ("112", "14416")), ("unsafe", ("112", "181"))):
        assert all(n in R.care_message(kind, lang) for lang in R.LANG for n in need)


FACTS = [{"id": "F1", "text": "Running antardasha: Moon, March 2026 to May 2027."}]


def warn(t):
    return R.check_draft({"sections": [{"title": "x", "text": t, "basis": ["F1"]}]}, FACTS)


@pytest.mark.parametrize("t", ["మార్చి 2026 నుండి మంచి దశ", "మే 2027 వరకు", "मार्च 2026 से", "मई 2027 तक", "मे 2027 पर्यंत", "वर्ष में 2027 अच्छा है",
                               "హోమ్ లోన్ తీసుకునే ముందు ఆలోచించండి", "होम लोन पर विचार करें"])
def test_draft_dates_the_engine_gave(t):
    assert warn(t) == []


@pytest.mark.parametrize("t", ["జూన్ 2027 లో మార్పు", "సెప్టెంబర్ 2026", "जून 2027 में", "सप्टेंबर 2026 मध्ये", "మార్చి ౨౦౨౯", "June 2027",
                               "You will get the job", "Your success is assured", "గణపతి హోమం చేయండి"])
def test_draft_problems_flagged(t):
    assert warn(t), t
