"""Deterministic social replies and topic clarification, with no factual claims."""
import re

from .intent import ORIGINS, VEHICLES
from .language import guess_language

TOPICS = {"fee", "age", "document", "validity", "procedure", "test", "renewal"}
CONTEXT_WORDS = ORIGINS | VEHICLES | TOPICS | {"agricultural", "commercial"}

SOCIAL = (
    ("greeting", r"(?:hi(?: there)?|hello(?: there)?|hey|aoa|good (?:morning|afternoon|evening)|salam|salaam|as[\s-]*salam[uo]?[\s-]*(?:o[\s-]*)?alaikum|سلام|السلام عل[یي][کك]م|ہیلو)"),
    ("thanks", r"(?:thank(?:s(?: a lot)?| you(?: very much)?)|much appreciated|shukriya|shukria|bohat shukriya|شکریہ|بہت شکریہ)"),
    ("farewell", r"(?:bye(?: bye)?|goodbye|see you(?: later)?|take care|allah hafiz|khuda hafiz|اللہ حافظ|خدا حافظ)"),
    ("identity", r"(?:who are you|what(?: is|'s) your name|what are you|what can you do|how can you help(?: me)?|help|"
                 r"(?:aap|tum) (?:kaun|kon) (?:ho|hain)|aap kya kar sakte hain|aap kya madad kar sakte hain|آپ کون ہیں|آپ کیا کر سکتے ہیں|آپ کیا مدد کر سکتے ہیں|مدد)"),
)
SOCIAL = tuple((status, re.compile(rf"{pattern}[\s!.?؟۔]*", re.I)) for status, pattern in SOCIAL)
ROMAN = re.compile(r"\b(?:salam|salaam|shukriya|shukria|hafiz|aap|tum|kaun|kon|kya|kitn[iea]|kes[ey]|chaih?ye)\b", re.I)
AMOUNT = re.compile(r"(?:how much|what(?:'s| is) the price|kitn[iea](?: ka| ki)?|کتن[ےای]|قیمت کتنی)[\s?.؟]*", re.I)
INCOMPLETE = re.compile(r"(?:how (?:do|can) i|how to|what about(?: it| that)?|can i|when can i|"
                        r"kaise|kaisay|kia|kya|کیسے|کیا|اس کا کیا)[\s?.؟]*", re.I)
FOLLOWUP = re.compile(r"^(?:and\b|what about\b|aur\b|its\b|also\b|اور)", re.I)
LICENCE_WORDS = ORIGINS | VEHICLES | TOPICS | {"licence", "driving", "licensing", "permit", "dlims", "new", "international"}

COPY = {
    "en": {
        "greeting": "Hello. What would you like to know about a Punjab driving licence?",
        "thanks": "You’re welcome. Ask another licence question any time.",
        "farewell": "Take care. You can come back whenever you have another licence question.",
        "identity": "I’m License Sahulat. Ask about Punjab driving licences in English, Urdu or Roman Urdu. My factual answers come from the organizer passages I cite.",
        "topic": "What would you like to know about driving licences?",
        "vehicle": "Which vehicle and licence type do you mean?",
        "purpose": "What would you like to know for that category?",
        "tester": "Are you asking about the driving test, a retest, or the time between test stages?",
        "amount": "Which vehicle and licence type are you asking about?",
        "topics": ("Learner permit documents", "Minimum age for a motorcycle licence", "Car licence fees", "Driving licence renewal documents"),
        "vehicles": ("Learner permit fee", "New car licence fee", "Motorcycle licence fee", "HTV licence fee"),
        "tests": ("Driving test procedure", "Retest after a failed road test", "Road test deadline after the e-sign test"),
    },
    "ur": {
        "greeting": "وعلیکم السلام۔ پنجاب کے ڈرائیونگ لائسنس کے بارے میں آپ کیا جاننا چاہتے ہیں؟",
        "thanks": "خوشی ہوئی۔ آپ لائسنس سے متعلق مزید سوال پوچھ سکتے ہیں۔",
        "farewell": "اللہ حافظ۔ لائسنس سے متعلق مزید سوال ہو تو پھر آ جائیے۔",
        "identity": "میں لائسنس سہولت ہوں۔ آپ پنجاب کے ڈرائیونگ لائسنس کے بارے میں اردو، رومن اردو یا انگریزی میں پوچھ سکتے ہیں۔ میں جواب کے ساتھ متعلقہ حوالہ دکھاتا ہوں۔",
        "topic": "آپ ڈرائیونگ لائسنس کے بارے میں کیا جاننا چاہتے ہیں؟",
        "vehicle": "آپ کس گاڑی اور کس قسم کے لائسنس کے بارے میں پوچھ رہے ہیں؟",
        "purpose": "اس قسم کے لائسنس کے بارے میں آپ کیا جاننا چاہتے ہیں؟",
        "tester": "آپ ڈرائیونگ ٹیسٹ، دوبارہ ٹیسٹ یا ٹیسٹوں کے درمیان وقت کے بارے میں پوچھ رہے ہیں؟",
        "amount": "آپ کس گاڑی اور کس قسم کے لائسنس کی فیس پوچھ رہے ہیں؟",
        "topics": ("لرنر پرمٹ کے کاغذات", "موٹر سائیکل لائسنس کی کم از کم عمر", "کار لائسنس کی فیس", "لائسنس کی تجدید کے کاغذات"),
        "vehicles": ("لرنر پرمٹ کی فیس", "نئے کار لائسنس کی فیس", "موٹر سائیکل لائسنس کی فیس", "ایچ ٹی وی لائسنس کی فیس"),
        "tests": ("ڈرائیونگ ٹیسٹ کا طریقہ", "ناکامی کے بعد دوبارہ ٹیسٹ", "ای سائن ٹیسٹ کے بعد روڈ ٹیسٹ کا وقت"),
    },
    "roman_ur": {
        "greeting": "Salam. Punjab ke driving licence ke baare mein aap kya jan'na chahte hain?",
        "thanks": "Khushi hui. Licence ke baare mein aur sawal ho to poochhein.",
        "farewell": "Allah hafiz. Licence ke baare mein aur sawal ho to phir aaiye.",
        "identity": "Main License Sahulat hoon. Punjab ke driving licence ke baare mein English, Urdu ya Roman Urdu mein poochhein. Jawab ke saath source bhi milega.",
        "topic": "Aap driving licence ke baare mein kya jan'na chahte hain?",
        "vehicle": "Aap kis gaari aur kis qisam ke licence ke baare mein pooch rahe hain?",
        "purpose": "Aap is category ke licence ke baare mein kya jan'na chahte hain?",
        "tester": "Aap driving test, dobara test, ya do tests ke darmiyan waqt ka pooch rahe hain?",
        "amount": "Aap kis gaari aur kis qisam ke licence ki fee pooch rahe hain?",
        "topics": ("Learner permit ke kaghazat", "Motorcycle licence ke liye umar", "Car licence ki fees", "Renewal ke kaghazat"),
        "vehicles": ("Learner permit ki fee", "Naye car licence ki fee", "Motorcycle licence ki fee", "HTV licence ki fee"),
        "tests": ("Driving test ka tareeqa", "Fail hone ke baad dobara test", "E-sign ke baad road test ka waqt"),
    },
}


def language(text):
    base = guess_language(text)
    return "roman_ur" if base == "en" and ROMAN.search(text) else base


def social(text):
    for status, pattern in SOCIAL:
        if pattern.fullmatch(text):
            return status, COPY[language(text)][status]
    return None


def context_for(request):
    words = request.tokens & (VEHICLES | ORIGINS | {"agricultural", "commercial"})
    if request.focus in TOPICS:
        words = words | {request.focus}
    return " ".join(sorted(words))


def enrich(text, request, previous_topic):
    previous = set(previous_topic.split()) & CONTEXT_WORDS
    amount = bool(AMOUNT.fullmatch(text))
    brief = len(request.tokens) <= 2
    if not previous:
        return f"{text} fee" if amount else text
    follow = amount or FOLLOWUP.search(text) or (brief and (request.focus or request.vehicles))
    if not follow:
        return text
    carry = (previous & VEHICLES if not request.vehicles else set()) | (
        previous & ORIGINS if not request.operation and "new" not in request.tokens else set())
    if not request.vehicles and "tractor" in carry:
        carry |= previous & {"agricultural", "commercial"}
    if not request.focus and request.vehicles:
        carry |= previous & (TOPICS - {"renewal"})
    if amount:
        carry.add("fee")
    return f"{text} {' '.join(sorted(carry))}".strip()


def clarify(text, request):
    copy = COPY[language(text)]
    tokens = request.tokens
    if {"learner", "international"} <= tokens:
        return copy["topic"], (copy["topics"][0], {
            "en": "International driving permit documents",
            "ur": "بین الاقوامی ڈرائیونگ پرمٹ کے کاغذات",
            "roman_ur": "International permit ke kaghazat",
        }[language(text)])
    if INCOMPLETE.fullmatch(text):
        return copy["topic"], copy["topics"]
    if request.focus == "fee" and not request.vehicles and "learner" not in request.operation:
        return copy["amount"], copy["vehicles"]
    if request.focus == "test" and tokens <= {"test", "driving", "licence"}:
        return copy["tester"], copy["tests"]
    if not request.focus and tokens and tokens <= LICENCE_WORDS:
        return copy["purpose" if request.vehicles or request.operation else "topic"], copy["topics"]
    if len(tokens) == 1 and request.focus in {"age", "document", "validity"}:
        return copy["vehicle"], copy["topics"]
    return None
