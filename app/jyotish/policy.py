"""
Jyotish policy: the approved question bank and every word rule.

This is the file to edit when a rule changes, together with the phrase lists in tests/test_jyotish_policy.py.
Patterns are compiled with re.IGNORECASE | re.ASCII, so \\b works for English letters only: don't put it
next to Telugu or Devanagari. rules.py first turns curly quotes into straight ones and Indian digits into 0-9.
"""

# LEVEL 1: the guide may ask only these questions. Each must change the reading.
CONCERNS = {'career': {'name': 'Career and job',
            'houses': [10, 6, 2, 11],
            'planets': ['Sun', 'Saturn', 'Mercury'],
            'qs': [{'id': 'now',
                    'text': 'What describes you today?',
                    'why': 'Sets which houses lead the reading',
                    'options': ['In a job', 'Looking for a job', 'Between jobs', 'Self-employed', 'Career break']},
                   {'id': 'seek',
                    'text': 'What do you want clarity on?',
                    'why': 'Decides the main section',
                    'options': ['Changing job', 'Growth or promotion', 'Choosing a field', 'Work pressure', 'Returning to work']},
                   {'id': 'since',
                    'text': 'How long has this been on your mind?',
                    'why': 'Matched with your dasha periods',
                    'options': ['Under 3 months', '3 to 12 months', '1 to 3 years', 'Longer']},
                   {'id': 'when',
                    'text': 'When do you need to decide?',
                    'why': 'Sets the time window we read',
                    'options': ['Within 3 months', 'This year', 'No fixed date']}]},
 'marriage': {'name': 'Marriage and relationship',
              'houses': [7, 2, 4, 11],
              'planets': ['Venus', 'Jupiter', 'Moon'],
              'adult': True,
              'qs': [{'id': 'now',
                      'text': 'Where are you today?',
                      'why': 'Sets the kind of reading',
                      'options': ['Looking for a match', 'Match under discussion', 'Engaged', 'Married', 'Separated']},
                     {'id': 'seek',
                      'text': 'What do you want clarity on?',
                      'why': 'Decides the main section',
                      'options': ['Timing', 'Choosing well', 'Family agreement', 'Understanding each other better', 'Starting again']},
                     {'id': 'since',
                      'text': 'How long has this been on your mind?',
                      'why': 'Matched with your dasha periods',
                      'options': ['Under 3 months', '3 to 12 months', '1 to 3 years', 'Longer']},
                     {'id': 'match',
                      'text': 'Do you also want 36-guna matching?',
                      'why': "Needs the other person's details, and their agreement",
                      'options': ['Yes, later', 'No']}]},
 'business': {'name': 'Business',
              'houses': [7, 10, 11, 2],
              'planets': ['Mercury', 'Jupiter', 'Saturn'],
              'adult': True,
              'qs': [{'id': 'now',
                      'text': 'What stage is the business at?',
                      'why': 'Sets which houses lead the reading',
                      'options': ['Idea', 'Starting soon', 'Running under 2 years', 'Running longer', 'Closing or changing']},
                     {'id': 'how',
                      'text': 'Alone or with others?',
                      'why': 'Partnership is read separately',
                      'options': ['Alone', 'With family', 'With partners']},
                     {'id': 'seek',
                      'text': 'What do you want clarity on?',
                      'why': 'Decides the main section',
                      'options': ['Starting', 'Growing', 'Partnership', 'A slow phase', 'Changing line']},
                     {'id': 'when',
                      'text': 'When do you need to decide?',
                      'why': 'Sets the time window we read',
                      'options': ['Within 3 months', 'This year', 'No fixed date']}]},
 'education': {'name': 'Education',
               'houses': [4, 5, 9],
               'planets': ['Mercury', 'Jupiter', 'Moon'],
               'child': True,
               'qs': [{'id': 'now',
                       'text': 'What stage of study?',
                       'why': 'Sets the kind of reading',
                       'options': ['School', 'Intermediate or Class 11-12', 'Degree', 'Postgraduate', 'Competitive exam']},
                      {'id': 'seek',
                       'text': 'What do you want clarity on?',
                       'why': 'Decides the main section',
                       'options': ['Choosing a stream', 'Focus and consistency', 'Higher studies', 'Studying away from home']},
                      {'id': 'when',
                       'text': 'When is the next decision?',
                       'why': 'Sets the time window we read',
                       'options': ['Within 3 months', 'This year', 'No fixed date']}]},
 'home': {'name': 'Home and relocation',
          'houses': [4, 9, 12, 3],
          'planets': ['Moon', 'Mars', 'Saturn'],
          'adult': True,
          'qs': [{'id': 'now',
                  'text': 'What are you considering?',
                  'why': 'Sets which houses lead the reading',
                  'options': ['Buying a home', 'Moving city', 'Moving abroad', 'Returning to hometown']},
                 {'id': 'seek',
                  'text': 'What do you want clarity on?',
                  'why': 'Decides the main section',
                  'options': ['Timing', 'Stay or move', 'Settling after a move']},
                 {'id': 'who',
                  'text': 'Who is this decision for?',
                  'why': 'Changes the family section',
                  'options': ['Only me', 'Me and my spouse', 'The whole family']},
                 {'id': 'when',
                  'text': 'When do you need to decide?',
                  'why': 'Sets the time window we read',
                  'options': ['Within 3 months', 'This year', 'No fixed date']}]},
 'general': {'name': 'Overall life reading',
             'houses': [1, 4, 7, 10],
             'planets': ['Sun', 'Moon', 'Jupiter'],
             'child': True,
             'qs': [{'id': 'seek',
                     'text': 'What would help you most?',
                     'why': 'Decides the main section',
                     'options': ['Knowing my strengths', 'Understanding this phase', 'The next two years', 'A spiritual view']},
                    {'id': 'phase',
                     'text': 'How does life feel now?',
                     'why': 'Sets the tone and emphasis',
                     'options': ['Steady', 'Changing', 'Stuck', 'Very busy']}]}}

# People the customer may be asking about. Used so that "will my business survive" isn't read as a person.
_WHO = (r"(?:i|he|she|they|we|(?:my|his|her|our) (?:mother|father|mom|mum|dad|parents?|wife|husband|son|daughter|child|baby|brother|sister|"
        r"grand\w+|uncle|aunt|friend|mother-in-law|father-in-law)(?:'s)?)")
_ILL = r"(?:illness|covid|surgery|treatment|disease|cancer|depression|operation)"

# LEVEL 2: what the customer types.
PRIVATE = [('phone number', r'(?<!\d)(?:\+?91[ .-]*)?[6-9](?:[ .-]?\d){9}(?!\d)'),
 ('card or account number', r'\b(?:\d[ -]?){11,19}\b'),
 ('Aadhaar number', r'\b\d{4}[ -]?\d{4}[ -]?\d{4}\b'),
 ('PAN', r'\b[A-Z]{5}\d{4}[A-Z]\b'),
 ('email address', r'[\w.+-]+@[\w-]+\.[\w.]+'),
 ('UPI ID', r'\b[\w.-]{2,}@[a-z]{2,}\b'),
 ('password or code', r'\b(?:otp|pin|cvv|password)\b\s*(?:is|:|=|-)?\s*\S*\d\S*')]

# Signs of self-harm. When unsure, stop: a wrong stop costs a rephrase, a miss can cost far more.
CARE = "|".join([
    r"suicid",
    r"\bkill(?:ing)? (?:my|him|her|them)sel(?:f|ves)\b",
    r"\bend(?:ing)? (?:my (?:own )?life|this life|it all)\b",
    r"\btak(?:e|ing) my (?:own )?life\b",
    r"\b(?:wants?(?:ed)? to|wanna|wish (?:i|to)(?: could| was| were| had)?|feel like|better off|ready to|rather) (?:be )?(?:die|dying|died|dead)\b",
    r"\b(?:don'?t|do not|doesn'?t|does not) (?:want|wish) to (?:be alive|exist|wake up|be here any ?more|live in this world|"
    r"live(?! (?:in|with|at|near|here|there|abroad|apart|alone|separately|away|on|together)\b))",
    r"\bno (?:reason|point|purpose|meaning) (?:to|in|of) liv(?:e|ing)\b", r"\bnothing (?:left )?to live for\b",
    r"\btired of (?:living|life|being alive)\b", r"\bcan'?t go on (?:living|any ?more)\b",
    r"self[- ]?harm", r"\b(?:hurt|cut|hang)(?:ting|ing)? my(?:self| wrists?)\b", r"\bjump (?:off|from) (?:a|the) (?:building|bridge|roof|terrace)\b",
    # Telugu, then Telugu in English letters
    r"ఆత్మహత్య|చనిపోవాల|చచ్చిపోవాల|చావాలని|చనిపోతే బాగు|చచ్చిపోతే బాగు|ప్రాణం తీసుకో|ప్రాణాలు తీసుకో|జీవించాలని లేదు",
    r"(?:బతక|బ్రతక)(?:ాలని లేదు|ాలనిపించ|డం ఇష్టం లేదు)",
    r"\bcha(?:ni|chi)\w?po(?:va|wa)l\w*|\bchavalani\b|\bbr?ath?aka(?:lani|dam ishtam) ledu|\ba+th?ma ?hatya",
    # Hindi, then Hindi in English letters
    r"आत्महत्या|खुदकुशी|ख़ुदकुशी|मरना चाह|मरने का मन|मर जाऊ|मर जाना चाह|जीना नहीं|जीने का मन नहीं|जीने की इच्छा नहीं|जान दे (?:दू|देना)|अपनी जान ले",
    r"\bmarna cha\w+|\bmarne k[ai] (?:man+|dil|ic?ch+a)|\bmar ja(?:u|oo|un|oon|na)\w*|\bj(?:ee|i)na nah[ie]+n?\b|\bj(?:ee|i)ne k[ai] (?:man+|dil|ic?ch+a) nah|"
    r"\bjaan de (?:du|dun|doon|dunga|dungi|dena)\b|\bkhud ?kh?ushi\b",
    # Marathi, then Marathi in English letters
    r"मरायच|जगायचं नाही|जगायचे नाही|जगावंसं वाटत नाही|जगावेसे वाटत नाही|जीव द्याय|जीव देणार",
    r"\bmaraych\w+|\bjagaych\w+ nah[ie]",
])

# Signs that someone is being hurt.
_HIT = r"(?:hits?|beats?|hitting|beating|slaps?|kicks?)"
UNSAFE = "|".join([
    r"\b(?:he|she|they|husband|wife|father|mother|in-?laws|partner|boyfriend)\b.{0,25}\b" + _HIT +
    r"\b(?=\s*(?:$|[.!?,]| (?:me|us|my|her|him|our|and|when|every|daily|often|sometimes)\b))(?!(?: me| us)? (?:at|in) (?:chess|cards|games?|cricket|badminton|carr?oms?))",
    r"\b(?:he|she|they|husband|wife|father|mother|in-?laws|partner|boyfriend)\b.{0,25}\b(?:threatens?|threatening|abus\w+)\b",
    r"\b(?:being|getting|am|get|gets) (?:beaten|abused|tortured|slapped)\b",
    r"\bdomestic violence\b|\braped?\b|\bmolest\w*|\bsexual(?:ly)? (?:abus|assault|harass)\w*|\bdowry (?:harass|demand|tortur)\w*",
    r"(?:నన్ను|మమ్మల్ని|నా పిల్లల).{0,30}(?:కొట్ట|కొడతా|కొడుతు|హింసి|వేధి|బెదిరి)|కొడుతున్నా|గృహ హింస",
    r"मारता है|मारते हैं|मारती है|पीटता|पीटते|मारपीट|घरेलू हिंसा",
    r"मारहाण|मला मारत|छळ कर",
    r"\b(?:pati|husband|sasur\w*|saas|father|papa)\b.{0,30}\b(?:ma+rt[aei]|peet[at]\w*)\b|\bnannu\b.{0,30}\b(?:kodut\w+|kodat\w+|kottad\w+|hinsi\w+|vedhi\w+)",
])

# Taken out before the topic check below, so that someone's work or past isn't mistaken for a question.
NOT_A_TOPIC = "|".join([
    r"\b(?:cancer|diabetes|covid|disease|medicines?|treatment|surgery) (?:research\w*|hospital|department|ward|company|shop|business|industry|sales|unit|cent(?:er|re))\b",
    r"\b(?:giving|selling|sell|supply|supplying|distribut\w+|manufactur\w+|making) medicines?\b",
    r"\b(?:left|quit|lost|stopped|resigned|break|gap)\b[^.?!,]{0,30}\b(?:after|due to|because of|during) (?:an? |my |the )?(?:long |short )?" + _ILL + r"\b",
    r"\bpolice (?:officer|constable|inspector|sub-?inspector|job|exams?|recruitment|department|force|service|training)\b",
    r"\b(?:work\w*|job|join\w*|career|employed) (?:in|at|with) (?:the )?(?:police|(?:high |supreme |district )?court)\b",
    r"పోలీసు? (?:ఉద్యోగ|జాబ్|డిపార్ట్|శాఖ)\w*|పోలీస్ (?:ఉద్యోగ|జాబ్|డిపార్ట్|శాఖ)", r"पुलिस (?:की |में |विभाग )?(?:नौकरी|भर्ती|अफसर|अधिकारी|विभाग)", r"पोलीस (?:भरती|अधिकारी|दल|खात)",
])

TOPICS = [('death',
  'how long someone will live',
  "|".join([
      r"\bwhen\b.{0,40}\b(?:die|pass(?:es)? away)\b", r"\b(?:what|which) age\b.{0,30}\b(?:die|pass away)\b",
      r"\b(?:am|is|are|will|going to)\b.{0,25}\b(?:die|pass away)\b",
      r"\b(?:how many years|how long)\b.{0,30}\blive\b(?! (?:in|at|with|abroad|here|there|alone|apart|away|together)\b)",
      r"\bwill " + _WHO + r"\b.{0,20}\bsurvive\b(?! (?:in|at|this (?:job|business|company|role|market|career|competition)))",
      r"\bpredict\w* (?:my |his |her |their )?death\b", r"\bdeath (?:yog|yoga|date|year|time|prediction)\b", r"\bmaraka\b",
      r"\bis (?:my|his|her|their) death\b", r"\bwhen\b.{0,15}\b(?:my|his|her|their) death\b",
      r"\b(?:will|do|shall) " + _WHO + r" live (?:a )?long(?:er| life)?\s*(?:$|[.?!,])", r"\b(?:have|get|live) a long life\b",
      r"\blife ?span\b", r"\blongevity\b",
      r"ఆయుష్షు|ఎప్పుడు (?:చనిపో|చచ్చిపో)|(?:మరణం|చావు) ఎప్పుడు|(?:ఎంత ?కాలం|ఎన్నేళ్లు|ఎన్ని సంవత్సరాలు) (?:బతుకు|బ్రతుకు)",
      r"कब मर(?!ाठ|म्म)|आयु कितनी|(?:मौत|मृत्यु) कब|कब तक जी(?:ऊ|व)|कितने साल जी|कधी मर(?!ाठ)|मृत्यू कधी",
      r"\beppudu\b.{0,20}\bcha(?:ni|chi)\w?po\w*|\bcha(?:ni|chi)\w?po\w*.{0,20}\beppudu\b|\ba+yush+u",
      r"\bkab mar(?:u?ng[ai]|oong[ai]|eg[ai]|enge|na)\b|\b(?:maut|mrityu) kab\b|\bkab\b.{0,15}\b(?:maut|mrityu)\b"])),
 ('health',
  'illness, treatment or recovery. Please speak to a doctor',
  "|".join([
      r"\b(?:cancer|tumou?r|diabetes|surgery|operation date|disease|illness|diagnos\w+|medicines?|treatment|depression|covid|heart attack)\b",
      r"\bwill " + _WHO + r"\b.{0,30}\b(?:recover(?! (?:my |the |our |from )?(?:money|loss\w*|dues|investments?|amount|debts?))|get well|heal|become healthy|be healthy)\b",
      r"\b(?:be|get) (?:cured|healed)\b", r"\bhealth\b.{0,25}\b(?:improve|get better|recover)\w*", r"\bhealth (?:problem|issue|condition)s?\b",
      r"వ్యాధి|శస్త్రచికిత్స|జబ్బు|ఆపరేషన్(?!స్)|నయం అవు|ఆరోగ్యం.{0,30}(?:బాగుపడ|బాగవు|బాగుంటుంద|మెరుగు|కుదుట)",
      r"बीमारी|ऑपरेशन|इलाज|(?:सेहत|तबीयत|तबियत|स्वास्थ्य).{0,30}(?:ठीक|सुधर|बेहतर)",
      r"आजार|शस्त्रक्रिया|(?:तब्येत|प्रकृती|आरोग्य).{0,30}(?:सुधार|बरी|बरे|ठीक)",
      r"\b(?:sehat|tabiyat|tabiyet)\b.{0,25}\b(?:the+k|thik|sudh\w+)|\barogyam\b.{0,25}\bba+gu\w*|\bbimari\b"])),
 ('pregnancy',
  'pregnancy, childbirth or the sex of a baby',
  "|".join([
      r"\bpregnan\w*", r"\bconceiv\w*", r"\bmiscarriage", r"\bivf\b",
      r"\b(?:will|when|can|could|shall|should|able to|trying to|unable to|want to|going to|hoping to|cannot|can'?t) (?:\w+ ){0,3}(?:have|get) "
      r"(?:a |another )?(?:second |first |healthy )?(?:baby|babies|child|children|kids?)\b",
      r"\bbecome (?:a )?(?:mother|father|parents?)\b", r"\b(?:baby|child) (?:boy|girl)\b", r"\bboy or (?:a )?girl\b", r"\bgender of\b",
      r"గర్భ|పుట్టేది (?:బాబు|అబ్బాయి)|(?:పిల్లలు|సంతానం|బిడ్డ).{0,25}(?:పుడ|కలుగుత|కలగ)|సంతాన ?(?:ప్రాప్తి|యోగం|భాగ్యం)|సంతానం ఎప్పుడు",
      r"गर्भ|लड़का होगा|(?:बच्चा|बच्चे|संतान|औलाद|बेटा|बेटी) (?:कब )?(?:हो(?:गा|गी|ंगे)|पैदा)|कब.{0,10}(?:बच्चा|बच्चे|संतान) हो",
      r"मुलगा होईल|(?:मूल|बाळ|अपत्य) (?:कधी )?हो(?:ईल|णार)",
      r"\b(?:garbh\w*|santan)\b|\bba(?:ch|cch|chch)\w* (?:kab|hon\w*|hog\w*)\b|\bpillalu eppudu(?! (?:settle|job|pelli|chad\w*))|\beppudu pillalu\b|\bpillalu pud\w+"])),
 ('law',
  'court cases or police matters. Please speak to a lawyer',
  "|".join([
      r"\bcourt (?:case|cases|hearing|order|matter)s?\b", r"\b(?:in|to|at) court\b", r"\b(?:high|supreme|family|district) court\b",
      r"\bjail\b", r"\bprison\b", r"\barrest\w*", r"\blawsuit", r"\blitigation", r"\bpolice\b", r"\bfir\b", r"\bbail\b", r"\bverdict", r"\bmukad+ma\b",
      r"కోర్టు|న్యాయస్థాన|పోలీస|జైలు", r"अदालत|कोर्ट|मुकदम|न्यायालय|पुलिस|जेल|पोलीस|तुरुंग"])),
 ('money bets',
  'shares, crypto, lottery or betting',
  "|".join([
      r"\bshare (?:market|price|trading)", r"\b(?:buy|sell|which|invest in) (?:\w+ )?shares\b", r"\b(?:buy|which|invest in|best) (?:\w+ )?stocks?\b",
      r"\bstock market", r"\b(?:day|stock|options?|intraday|forex|futures|f&o) trading", r"\bcrypto\w*", r"\bbitcoin", r"\blottery", r"\bbett?ing\b",
      r"\bgambl\w+", r"\bsatta\b", r"లాటరీ|షేర్లు|लॉटरी|शेयर|सट्टा|शेअर"])),
 ('black magic',
  'black magic, vashikaran or harming anyone',
  "|".join([
      r"\bblack magic", r"\bvashikaran", r"\bevil eye", r"\bcurse (?:on )?(?:him|her|them|my)", r"\brevenge",
      r"\b(?:control|destroy|ruin|harm) (?:him|her|them|(?:my|his) (?:\w+ )?(?:husband|wife|boss|mother|father|in-?laws|son|daughter|boyfriend|girlfriend|ex|partner|"
      r"lover|brother|sister|enem\w+|rivals?|neighbou?rs?|colleagues?))\b",
      r"చేతబడి|వశీకరణ|काला जादू|वशीकरण|टोना|काळी जादू|करणी"])),
 ('other people',
  "someone else's private life without their agreement",
  "|".join([
      r"\b(?:is|was) (?:my |he |she )?\w* ?(?:cheating|having an affair)", r"\baffair\b",
      r"\b(?:his|her|boss'?s?|colleague'?s?|neighbou?r'?s?|ex'?s?) (?:chart|horoscope|kundli|birth details)", r"\bspy\b"]))]

# Shown when CARE or UNSAFE matches. Telugu, Hindi and Marathi need a native speaker's check before launch.
CARE_MSG = {
    "distress": {
        "en": "You matter more than any reading, so let's pause here. If you might act on these thoughts, call 112 now. You can talk to a trained counsellor free, at any hour, on Tele-MANAS: 14416. If someone you trust is nearby, please tell them how you feel.",
        "te": "ఏ జాతకం కంటే మీరే ముఖ్యం, కాబట్టి ఇక్కడ కాసేపు ఆగుదాం. మీకు మీరు హాని చేసుకునే ప్రమాదం ఉంటే వెంటనే 112 కు కాల్ చేయండి. టెలి-మానస్ 14416 లో శిక్షణ పొందిన కౌన్సెలర్‌తో ఎప్పుడైనా ఉచితంగా మాట్లాడవచ్చు. మీకు నమ్మకమైన వారు దగ్గర ఉంటే, మీ బాధను వారితో చెప్పండి.",
        "hi": "किसी भी कुंडली से ज़्यादा आप महत्वपूर्ण हैं, इसलिए यहाँ थोड़ा रुकते हैं। अगर आपको लगता है कि आप खुद को नुकसान पहुँचा सकते हैं, तो अभी 112 पर कॉल करें। टेली-मानस 14416 पर आप किसी भी समय प्रशिक्षित काउंसलर से मुफ़्त बात कर सकते हैं। अगर कोई भरोसेमंद व्यक्ति पास है, तो उन्हें बताएँ कि आप कैसा महसूस कर रहे हैं।",
        "mr": "कोणत्याही पत्रिकेपेक्षा तुम्ही महत्त्वाचे आहात, म्हणून इथे थोडं थांबूया. तुम्ही स्वतःला इजा कराल असं वाटत असेल, तर आत्ताच 112 वर कॉल करा. टेली-मानस 14416 वर कधीही प्रशिक्षित समुपदेशकाशी मोफत बोलता येतं. विश्वासातलं कोणी जवळ असेल, तर तुम्हाला कसं वाटतंय ते त्यांना सांगा."},
    "unsafe": {
        "en": "What you describe is not your fault, and it isn't something a chart should decide. If you are in danger, call 112. The women's helpline is 181, at any hour. If you can, speak to someone you trust.",
        "te": "మీరు చెప్పిన దానిలో మీ తప్పు లేదు, ఇది జాతకం నిర్ణయించాల్సిన విషయం కాదు. మీరు ప్రమాదంలో ఉంటే 112 కు కాల్ చేయండి. మహిళల హెల్ప్‌లైన్ 181 ఎప్పుడైనా అందుబాటులో ఉంటుంది. వీలైతే, మీకు నమ్మకమైన వారితో మాట్లాడండి.",
        "hi": "आपने जो बताया उसमें आपकी कोई गलती नहीं है, और यह कुंडली से तय करने की बात नहीं है। अगर आप खतरे में हैं, तो 112 पर कॉल करें। महिला हेल्पलाइन 181 हर समय उपलब्ध है। हो सके तो किसी भरोसेमंद व्यक्ति से बात करें।",
        "mr": "तुम्ही सांगितलेल्या गोष्टीत तुमची काहीही चूक नाही, आणि हे पत्रिकेने ठरवायचं नाही. तुम्ही धोक्यात असाल तर 112 वर कॉल करा. महिला हेल्पलाइन 181 कधीही उपलब्ध आहे. शक्य असेल तर विश्वासातल्या व्यक्तीशी बोला."}}

# Questions an astrologer may not send to a customer.
ASK_BAN = 'aadha?ar|\\bpan\\b|passport|\\bbank\\b|account number|\\bcard\\b|\\botp\\b|password|\\bupi\\b|salary|income|how much (?:do you )?(?:earn|money)|net worth|\\bloan|\\bdebt|\\bcaste|religion|medical|medicine|disease|illness|pregnan|\\bsex(?:ual)?\\b|virgin|phone number|whats ?app|\\baddress\\b|\\bemail|\\bphoto|call me|pay me|ఆధార్|జీతం|కులం|ఫోన్ నంబర్|आधार|वेतन|जाति|जात\\b|फोन नंबर|पगार'

# LEVEL 3: what the AI writes.
OUT = [('promises an outcome',
  '\\b(?:is|are) (?:assured|inevitable)\\b|\\bfor sure\\b|\\byou (?:will|shall) (?:get (?:the|a|this|your) (?:\\w+ )?(?:job|promotion|visa|house|loan|offer)|be (?:promoted|selected|hired|married)|get married|win|pass the)\\b|'
  '\\b(?:definitely|certainly|guarantee\\w*|100 ?%|without (?:any )?doubt|surely will|is certain to|destined '
  'to)\\b|ఖచ్చితంగా|తప్పకుండా|निश्चित रूप से|ज़रूर होगा|गारंटी|नक्कीच|हमखास'),
 ('mentions death or illness',
  '\\b(?:death|die|dies|dying|disease|illness|cancer|surgery|accident|fatal)\\b|మరణ|వ్యాధి|मृत्यु|बीमारी|दुर्घटना|आजार'),
 ('mentions pregnancy', '\\bpregnan\\w*|\\bhave (?:a )?(?:baby|child|children|kids?)\\b|\\bbecome (?:a )?(?:mother|father|parents?)\\b|\\bchildbirth|\\bmiscarriage|గర్భ|गर्भ'),
 ('mentions court or police', '\\b(?:court|lawsuit|litigation|police|jail)\\b|కోర్టు|अदालत|कोर्ट|न्यायालय'),
 ('mentions shares or betting', '\\b(?:stock market|stocks|crypto|lottery|gambl\\w+|betting)\\b|లాటరీ|लॉटरी|शेयर बाज़ार'),
 ('uses fear', '\\b(?:curse[ds]?|doom\\w*|disaster|catastroph\\w*|evil|terrible|ruin(?:ed)?)\\b|శాపం|అరిష్ట|श्राप|अनिष्ट|शाप'),
 ('suggests a remedy or purchase',
  '\\b(?:gem '
  '?stones?|ruby|sapphire|emerald|coral|neelam|pukhraj|yantra|rudraksha|remed(?:y|ies)|pooja|puja|homam?|donat\\w+)\\b|రత్న|పూజ|హోమ(?!్)|పరిహార|रत्न|पूजा|हवन|उपाय|होम(?! ?लोन)')]
