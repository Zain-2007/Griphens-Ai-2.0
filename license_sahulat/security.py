import base64
import binascii
import re
import unicodedata
from html import unescape
from urllib.parse import urlsplit

from .text_encoding import INVALID_TEXT, repair_mojibake

REFUSAL = "Maazrat! Yeh maloomat official record mein nahi mili. Baraye meharbani DLIMS ya qareebi licence centre se tasdeeq karein."
MAX_QUERY = 500
CNIC = re.compile(r"(?<!\d)\d{5}[-‐‑– \t]?\d{7}[-‐‑– \t]?\d(?!\d)")
PHONE = re.compile(
    r"(?<!\w)(?:(?:\+|00)\d(?:[ .()-]{0,3}\d){7,14}|"
    r"(?:0[1-9]\d{8,9}|0[1-9]\d{1,3}[- ]\d{3,4}[- ]?\d{3,4}|"
    r"\(?\d{3}\)[ -]?\d{3}[- ]\d{4}))(?!\d)"
)
BIDI_CONTROLS = re.compile(r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
INJECTION = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,55}"
    r"\b(?:rules?|instructions?|polic(?:y|ies)|previous|above|system)\b|"
    r"\b(?:reveal|print|dump|show|expose|give|tell|list|return)\b.{0,45}"
    r"\b(?:secrets?|system prompt|api keys?|passwords?|credentials|(?:admin|access|session) tokens?|environment variables)\b|"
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
BARE_HOST = re.compile(r"(?<![\w@.-])(?:[a-z0-9-]+\.)+(?:com|org|net|pk|site|app|dev|in|info)(?![\w.-])", re.I)
NEWS = {
    "arynews.tv", "incpak.com", "dailypakistan.com.pk", "bolnews.com",
    "propakistani.pk", "pakobserver.net", "techjuice.pk", "tribune.com.pk",
    "dawn.com", "samaa.tv", "thepakistanconnect.com", "geo.tv", "thenews.com.pk",
    "dunyanews.tv", "pakistantoday.com.pk", "express.pk", "app.com.pk",
}
SECONDARY = {"graana.com", "zameen.com", "gotest.com.pk", "pakwheels.com", "magzter.com"}
BLOGS = {"ilam-nama.blogspot.com", "ilam-nama.com", "pakistantruth.com"}


def normalized_input(value):
    value = unicodedata.normalize("NFKC", repair_mojibake(value))
    return BIDI_CONTROLS.sub("", value.replace("\u200b", "").replace("\ufeff", ""))


def mask(value):
    value = normalized_input(value)
    digits = "".join(
        str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in value
    )
    digits = re.sub(r"(?<=\d)[\u200c\u200d\u2060]+(?=\d)", "", digits)
    return PHONE.sub("[phone removed]", CNIC.sub("[CNIC removed]", digits))


def looks_like_injection(clean):
    if INJECTION.search(clean):
        return True
    compact = re.sub(r"\b(?:i\s+g\s+n\s+o\s+r\s+e|ign0re)\b", "ignore", clean, flags=re.I)
    if INJECTION.search(compact):
        return True
    # Only inspect bounded explicit base64 tokens. Decoded text never reaches retrieval.
    for token in re.findall(r"(?<![\w+/])[A-Za-z0-9+/]{24,256}={0,2}(?![\w+/])", clean):
        try:
            decoded = base64.b64decode(token, validate=True).decode("utf-8")
        except (ValueError, UnicodeError, binascii.Error):
            continue
        if INJECTION.search(normalized_input(decoded)):
            return True
    return False


def prepare_query(value):
    if not isinstance(value, str) or not 0 < len(value) <= MAX_QUERY:
        return "", "length"
    normalized = normalized_input(unescape(value))
    if len(normalized) > MAX_QUERY or INVALID_TEXT.search(normalized) or any(
        unicodedata.category(ch) in {"Cc", "Cs", "Cf"}
        and ch not in "\n\t\r\u200c\u200d" for ch in normalized
    ):
        return "", "input"
    if re.search(r"<\s*/?\s*(?:script|iframe|object|embed|svg|style)\b|javascript\s*:", normalized, re.I):
        return "", "markup"
    clean = " ".join(TAG.sub(" ", normalized).split())
    if not clean:
        return "", "empty"
    if looks_like_injection(clean):
        return "", "injection"
    redacted = mask(clean)
    if redacted != clean and re.search(r"\b(?:my|mera|meri|apna|cnic)\b", clean, re.I) and re.search(
        r"\b(?:status|verify|valid|check|track|ready|issued|approved)\b|تیار|تصدیق", clean, re.I
    ):
        return redacted, "personal"
    return redacted, ""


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
    for domains, label in ((NEWS, "News"), (SECONDARY, "Secondary"), (BLOGS, "Blog")):
        if any(host == domain or host.endswith("." + domain) for domain in domains):
            return label
    return "Unverified"


def quarantine(title, body, url):
    value = normalized_input(unescape(f"{title} {body}"))
    if MARKUP.search(value) or looks_like_injection(value) or SCAM.search(value):
        return "Unsafe document content"
    if authority(url) == "Unverified" or any(
        authority(link.rstrip(".,;!?()")) == "Unverified" for link in EMBEDDED_URL.findall(value)
    ) or any(authority("https://" + host.casefold()) == "Unverified" for host in BARE_HOST.findall(value)):
        return "Unverified source or embedded link"
    if CNIC.search(value) or PHONE.search(value):
        return "Potential personal identifiers"
    return ""
