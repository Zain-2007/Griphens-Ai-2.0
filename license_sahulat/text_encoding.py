"""Conservative in-memory reversal of UTF-8 read as Windows-1252 or Latin-1."""
import re
import unicodedata

ARABIC_SCRIPT = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefc]")
INVALID_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff\ufffd]")
WINDOWS_BYTES = {}
for byte in range(256):
    try:
        WINDOWS_BYTES[bytes((byte,)).decode("cp1252")] = byte
    except UnicodeDecodeError:
        pass
# Some browser, terminal, or export paths leave undefined CP1252 bytes as C1 characters.
WINDOWS_BYTES.update({chr(byte): byte for byte in range(128, 160)})


def _repair_once(text):
    pieces = []
    index = 0
    arabic = 0
    candidates = 0
    while index < len(text):
        lead = WINDOWS_BYTES.get(text[index], 0)
        width = 2 if 0xC2 <= lead <= 0xDF else 3 if 0xE0 <= lead <= 0xEF else 4 if 0xF0 <= lead <= 0xF4 else 0
        continuation = [WINDOWS_BYTES.get(char, 0) for char in text[index + 1:index + width]] if width else []
        if width and len(continuation) == width - 1 and all(0x80 <= byte <= 0xBF for byte in continuation):
            try:
                decoded = bytes([lead, *continuation]).decode("utf-8", errors="strict")
            except UnicodeDecodeError:
                decoded = ""
            if decoded and (unicodedata.category(decoded)[0] in "LMNPSZ" or 0x80 <= ord(decoded) <= 0x9F):
                original = text[index:index + width]
                # A single ambiguous Latin sequence can be intentional. Arabic is a strong signal.
                is_arabic = bool(ARABIC_SCRIPT.fullmatch(decoded))
                pieces.append((original, decoded))
                arabic += is_arabic
                candidates += 1
                index += width
                continue
        pieces.append((text[index], text[index]))
        index += 1
    if arabic or candidates >= 2:
        return "".join(decoded for _, decoded in pieces)
    if candidates == 1:
        # Preserve ambiguous one-off Latin letters. Typical broken punctuation
        # has three bytes and an unambiguous punctuation or symbol result.
        for original, decoded in pieces:
            if original != decoded and len(original) >= 3 and unicodedata.category(decoded)[0] in "PS":
                return "".join(value for _, value in pieces)
    return text


def repair_mojibake(text):
    """Recover only exact UTF-8 byte sequences, preserving other characters."""
    if not any(char in text for char in "ØÙÚÛÜÝÞÃÂâïð"):
        return text
    for _ in range(3):
        repaired = _repair_once(text)
        if repaired == text:
            break
        text = repaired
    return text
