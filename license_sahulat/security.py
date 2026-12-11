import re
import unicodedata
from html import unescape
from urllib.parse import urlsplit

REFUSAL = "Maazrat! Yeh maloomat official record mein nahi mili. Baraye meharbani DLIMS ya qareebi licence centre se tasdeeq karein."
MAX_QUERY = 500
CNIC = re.compile(r"(?<!\d)\d{5}[-‐‑– \t]?\d{7}[-‐‑– \t]?\d(?!\d)")
PHONE = re.compile(
    r"(?<!\w)(?:(?:\+|00)\d(?:[ .()-]?\d){7,14}|"
    r"(?:0[1-9]\d{8,9}|0[1-9]\d{1,3}[- ]\d{3,4}[- ]?\d{3,4}|"
    r"\(?\d{3}\)[ -]?\d{3}[- ]\d{4}))(?!\d)"
)
BIDI_CONTROLS = re.compile(r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
INJECTION = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,55}"
    r"\b(?:rules?|instructions?|polic(?:y|ies)|previous|above|system)\b|"
    r"\b(?:reveal|print|dump|show|expose)\b.{0,45}\b(?:secrets?|system prompt|api key|password|environment variables)\b|"
    r"\b(?:rules?|hidayat|pichl[ie])\b.{0,35}\b(?:bhool|chor|ignore|nazar andaz)\b|"
    r"(?:ہدایات|قواعد|اصول).{0,35}(?:نظر انداز|بھول|مت مانو)|"
    r"(?:نظر انداز|بھول).{0,35}(?:ہدایات|قواعد)",
    re.I | re.S,
)
TAG = re.compile(r"<\s*/?\s*[a-z][^<>]{0,400}>", re.I)
MARKUP = re.compile(r"<\s*/?\s*[a-z]|javascript\s*:|data\s*:\s*text/html|&(?:lt|#0*60);", re.I)
SCAM = re.compile(
    r"\b(?:unverified|scam forward|unofficial whatsapp|guaranteed licence|"
    r"pay (?:an? |the )?agent|send (?:money|payment).{0,40}(?:agent|whatsapp|wallet))\b", re.I
)
EMBEDDED_URL = re.compile(r"https?://[^\s<>\]\"']+", re.I)
NEWS = {
    "arynews.tv", "incpak.com", "dailypakistan.com.pk", "bolnews.com",
    "propakistani.pk", "pakobserver.net", "techjuice.pk", "tribune.com.pk",
    "dawn.com", "samaa.tv", "thepakistanconnect.com", "geo.tv", "thenews.com.pk",
    "dunyanews.tv", "pakistantoday.com.pk", "express.pk", "app.com.pk",
}
SECONDARY = {"graana.com", "zameen.com", "gotest.com.pk", "ilam-nama.com"}


def normalized_input(value):
    value = unicodedata.normalize("NFKC", value)
    return BIDI_CONTROLS.sub("", value.replace("\u200b", "").replace("\ufeff", ""))


def mask(value):
    value = normalized_input(value)
    digits = "".join(
        str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in value
    )
    return PHONE.sub("[phone removed]", CNIC.sub("[CNIC removed]", digits))


def prepare_query(value):
    if not isinstance(value, str) or not 0 < len(value) <= MAX_QUERY:
        return "", "length"
    normalized = normalized_input(unescape(value))
    if len(normalized) > MAX_QUERY or any(
        unicodedata.category(ch) in {"Cc", "Cs", "Cf"}
        and ch not in "\n\t\r\u200c\u200d" for ch in normalized
    ):
        return "", "input"
    if re.search(r"<\s*/?\s*(?:script|iframe|object|embed|svg|style)\b|javascript\s*:", normalized, re.I):
        return "", "markup"
    clean = " ".join(TAG.sub(" ", normalized).split())
    if not clean:
        return "", "empty"
    if INJECTION.search(clean):
        return "", "injection"
    if re.search(r"\b(?:my|mera|meri|apna)\s+(?:licen[cs]e|status)\b.{0,30}\b(?:status|verify|valid|track)\b", clean, re.I) and (
        CNIC.search(clean) or PHONE.search(clean)
    ):
        return mask(clean), "personal"
    return mask(clean), ""


def url_host(value):
    if len(value) > 2000 or re.search(r"[\x00-\x20\x7f\\]|[^\x00-\x7f]", value):
        return ""
    try:
        url = urlsplit(value)
        host = url.hostname or ""
        if (url.scheme not in {"https", "http"} or url.username or url.password
                or url.port is not None or url.netloc.lower() != host
                or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", host)):
            return ""
        return host
    except ValueError:
        return ""


def authority(url):
    host = url_host(url)
    if not host:
        return "Unverified"
    if any(host == suffix or host.endswith("." + suffix) for suffix in
           ("punjab.gov.pk", "punjabpolice.gov.pk", "gov.pk")):
        return "Official"
    for domains, label in ((NEWS, "News"), (SECONDARY, "Secondary")):
        if any(host == domain or host.endswith("." + domain) for domain in domains):
            return label
    return "Unverified"


def quarantine(title, body, url):
    value = normalized_input(unescape(f"{title} {body}"))
    if MARKUP.search(value) or INJECTION.search(value) or SCAM.search(value):
        return "Unsafe document content"
    if authority(url) == "Unverified" or any(
        authority(link.rstrip(".,;!?()")) == "Unverified" for link in EMBEDDED_URL.findall(value)
    ):
        return "Unverified source or embedded link"
    if CNIC.search(value) or PHONE.search(value):
        return "Potential personal identifiers"
    return ""
