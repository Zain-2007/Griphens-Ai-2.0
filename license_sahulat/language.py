import re
import unicodedata
from difflib import get_close_matches

from .security import normalized_input
from .text_encoding import ARABIC_SCRIPT, repair_mojibake

# Vocabulary describes search topics, never answers or record IDs.
TERMS = {
    "licence": r"licen[cs]es?|licen[cs]ing|licens|lis[ae]nse?|liscen[cs]e|l[ai]sense?|لا[ئی]?س[نں]س",
    "fee": r"fees?|fi[sz]|charges?|costs?|prices?|pais[ae]y?|rup(?:ay|ey|ees?)|rupees?|فیس|روپے|قیمت",
    "motorcycle": r"motorcycles?|motorbikes?|bikes?|motr(?:sai|cy)kal|mo[dt][oa]r\s*(?:cyc|sai)[kl][ae]l|موٹر\s*سائیکل|بائک",
    "car": r"cars?|motor\s+car|کار|موٹر کار",
    "learner": r"learner(?:\s+permit)?|learning\s+permit|l[ae]rn[ae]r|لرنر(?:\s+پرمٹ)?",
    "renewal": r"renew(?:al|ing|ed)?|tajdeed|تجدید",
    "duplicate": r"duplicates?|dupli[ck](?:et|at|it)|replacement|lost|gum\s+ho\s+ga[yi][ai]|گم\s+شدہ|ڈپلیکیٹ",
    "document": r"documents?|docs|paperwork|papers?|kagh?az(?:aat|at)?|کاغذات|دستاویزات",
    "age": r"ages?|how old|um(?:a|e)r|عمر",
    "fine": r"fines?|ch[ae]ll[ae]n|jurmana|جرمان[ہے]|چالان|penalt(?:y|ies)",
    "test": r"tests?|exams?|imtehan|ٹیسٹ|امتحان",
    "retest": r"re[\s-]?tests?|dobara\s+(?:test|imt[ei]han)|دوبارہ\s+(?:ٹیسٹ|امتحان)",
    "international": r"international|idp|bain\s+ul\s+aqwami|بین\s+الاقوامی",
    "verification": r"verif(?:y|ication|ied)|validate|tasdeeq|authentic(?:ity)?|تصدیق",
    "validity": r"valid(?:ity)?|expires?|expiry|expire[ds]|مدت|میعاد|درست",
    "online": r"online|ان\s*لائن|آن\s*لائن",
    "elicence": r"e[\s-]*(?:driving\s+)?licen[cs]e|digital licence|ای\s+لائسنس",
    "procedure": r"procedures?|process|steps?|tareeqa|tarika|طریقہ",
    "new": r"new|first|naya|nai|نیا|نئے|پہلا",
    "regular": r"regular|permanent|مستقل",
    "year": r"years?|yrs?|saal|sal|سال",
    "month": r"months?|mah(?:in[ea])?|maheen[ea]|ماہ|مہین[ےہ]",
    "day": r"days?|din|دن",
    "hour": r"hours?|hrs?|ghant[aeiy]|گھنٹ[ےہ]",
    "week": r"weeks?|haft[aeiy]|ہفت[ےہ]",
    "wait": r"wait(?:ing)?|intez[aa]+r|انتظار",
    "driving": r"driv(?:e|ing)|ڈرائیونگ|چلان[ےا]",
    "apply": r"apply|applying|applications?|درخواست",
    "htv": r"h[\s.]?t[\s.]?v|heavy transport vehicle|ایچ ٹی وی",
    "ltv": r"l[\s.]?t[\s.]?v|light transport vehicle|ایل ٹی وی",
    "psv": r"p[\s.]?s[\s.]?v|public service vehicle|پی ایس وی",
    "tractor": r"tractors?|ٹریکٹر",
    "agricultural": r"agriculture|agricultural|farm|farming|زرعی",
    "commercial": r"commercial|business|کمرشل",
    "rickshaw": r"rickshaws?|rickshas?|rikshas?|riksas?|رکش[ہے]",
    "combined": r"combin(?:e|ed|ation)|both|together|ek saath|dono|donon|دونوں",
    "tracking": r"track(?:ing)?|application status|درخواست کی حیثیت",
    "points": r"points?|demerits?|پوائنٹس",
    "carriage": r"invalid carriage",
    "punjab": r"punjab|پنجاب",
    "without": r"without|baghair|bina|بغیر",
    "van": r"vans?|mobile (?:police )?station|موبائل وین",
    "mcq": r"m[\s.]?c[\s.]?q(?:s)?|multiple choice questions?",
    "endorsement": r"endorsements?|endorse|نئی کیٹیگری",
    "esign": r"e[\s-]?sign|ای\s*سائن",
    "road": r"road|روڈ",
    "deadline": r"deadlines?|time limit|cutoff|آخری وقت",
}
VARIANTS = re.compile(
    "|".join(rf"(?P<{term}>(?<!\w)(?:{pattern})(?!\w))"
             for term, pattern in TERMS.items()), re.I
)
# Unicode presentation forms and common Arabic keyboard variants are normalized only for search.
URDU = str.maketrans({"ي": "ی", "ك": "ک", "ى": "ی", "ة": "ہ", "ه": "ہ", "ـ": "",
                    "\u200c": "", "\u200d": "", "ٸ": "ئ"})
SPELLING = ("licence", "motorcycle", "learner", "renewal", "duplicate", "rickshaw",
            "tractor", "verification", "endorsement")
STOP = set(
    "a an the of to for in from and or if is are do does how what when where can i my it this that as "
    "at on be by with could please many much need chahiye kya ki ka ke ko se mein me hai hain "
    "kitni kitna kitne liye banwane mujhe par say ho hoga get want does کے کی کا کو پر اور ہے ہیں "
    "کیا کتنی کتنا میں سے لیے لیے چاہئے".split()
)


def normalize(value):
    value = normalized_input(value).casefold().translate(URDU)
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    value = re.sub(r"\be[\s-]*(?:driving\s+)?licen[cs]e\b", " elicence ", value)
    value = VARIANTS.sub(lambda match: f" {match.lastgroup} ", value)
    words = []
    for word in re.findall(r"[^\W_]+", value):
        if word in STOP:
            continue
        if len(word) >= 6 and word.isascii() and word.isalpha() and word not in TERMS:
            matches = get_close_matches(word, [term for term in SPELLING if term[0] == word[0]], n=1, cutoff=0.87)
            if matches:
                word = matches[0]
        words.append(word)
    return " ".join(words)


def guess_language(query):
    if ARABIC_SCRIPT.search(repair_mojibake(query)):
        return "ur"
    if re.search(r"\b(?:kya|kitn[aei]|chahiye|kaise|kaisay|saal|umar|batao|banwane|paisa|kaghaz|mera|meri|hain|hai)\b", query, re.I):
        return "roman_ur"
    return "en"
