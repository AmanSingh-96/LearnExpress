"""Demo-mode examiner: a simple, explainable keyword check that needs no API key.

It looks for each key idea of the teacher's marking guide inside the student's
spoken answer. It handles Hindi (Devanagari) and English phrases, number words
("zero", "शून्य" -> 0) and small spelling differences. It does not truly
understand meaning - that is AI mode's job - but it lets the whole flow work
offline and with no setup.
"""
import math
import re

EN_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "am", "of", "for",
    "to", "in", "on", "at", "by", "with", "and", "or", "as", "it", "its", "this", "that",
    "these", "those", "there", "their", "then", "than", "so", "if", "into", "from", "we",
    "you", "i", "he", "she", "they", "them", "our", "your", "my", "me", "us", "will", "can",
    "could", "would", "should", "shall", "may", "might", "must", "do", "does", "did", "has",
    "have", "had", "very", "just", "basically", "like", "also", "only", "um", "uh", "okay",
    "ok", "yes", "actually", "means", "mean", "called", "what", "which", "who", "when",
    "where", "how", "why", "here", "about", "some", "any", "all", "get", "gets", "got",
}

HI_STOPWORDS = {
    # Devanagari
    "है", "हैं", "था", "थे", "थी", "की", "का", "के", "को", "में", "मे", "से", "पर", "और", "या",
    "तो", "भी", "ये", "यह", "वो", "वह", "जो", "कि", "हो", "होता", "होती", "होते", "होने", "होगा",
    "होगी", "जाता", "जाती", "जाते", "करता", "करती", "करते", "कर", "रहा", "रही", "रहे", "लिए",
    "जब", "तब", "अगर", "इस", "उस", "इसे", "उसे", "इसका", "उसका", "इसकी", "उसकी", "इसके",
    "उसके", "हम", "आप", "मैं", "तुम", "वाला", "वाली", "वाले", "सकते", "सकता", "सकती", "बहुत",
    "अपने", "अपना", "अपनी", "यानी", "मतलब", "जैसे", "कुछ", "एवं", "तक", "ही",
    # Hinglish typed in Latin letters
    "hai", "hain", "tha", "thi", "ka", "ki", "ke", "ko", "mein", "se", "par", "aur", "ya",
    "toh", "bhi", "ye", "yeh", "wo", "woh", "jo", "hota", "hoti", "hote", "hone", "jata",
    "jati", "jate", "karta", "karti", "karte", "kar", "raha", "rahi", "rahe", "liye", "jab",
    "tab", "agar", "matlab", "yani", "jaise", "kuch", "isme", "usme", "iska", "uska",
}

NUMBER_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "ek": "1",
    "शून्य": "0", "जीरो": "0", "एक": "1", "वन": "1", "दो": "2", "तीन": "3", "चार": "4",
    "पांच": "5", "छह": "6", "सात": "7", "आठ": "8", "नौ": "9", "दस": "10",
}

# Irregular English forms the tiny stemmer below would miss.
LEMMAS = {"used": "use", "uses": "use", "using": "use", "flows": "flow", "flowing": "flow"}

_NON_WORD = re.compile(r"[^0-9a-zऀ-ॿ]+")


def _normalize(text):
    text = (text or "").lower()
    text = text.replace("़", "")         # nukta: ज़ -> ज, so both spellings match
    text = text.replace("ँ", "ं")   # chandrabindu -> anusvara: पाँच -> पांच
    text = text.replace("।", " ").replace("॥", " ")  # Hindi full stops
    return _NON_WORD.sub(" ", text)


def _stem(word):
    """Tiny English stemmer so 'switching', 'switches' and 'switch' all match."""
    if word in LEMMAS:
        return LEMMAS[word]
    if not word.isascii() or not word.isalpha() or len(word) <= 3:
        return word
    for suffix in ("ing", "ed", "es", "ly", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    if word.endswith("e") and len(word) > 3:
        word = word[:-1]
    return word


def tokenize(text):
    """Turn speech into comparable words: lowercase, numbers as digits, no filler words."""
    tokens = []
    for raw in _normalize(text).split():
        word = NUMBER_WORDS.get(raw, raw)
        if word in EN_STOPWORDS or word in HI_STOPWORDS:
            continue
        tokens.append(_stem(word))
    return tokens


def parse_key_point(key_point):
    """'Title :: phrase / phrase' -> ('Title', ['phrase', 'phrase'])."""
    if "::" in key_point:
        title, rest = key_point.split("::", 1)
    else:
        title, rest = "", key_point
    phrases = [p.strip() for p in rest.split("/") if p.strip()]
    title = title.strip() or (phrases[0] if phrases else key_point.strip())
    return title, phrases or [title]


def _is_strong(word):
    """Content words carry meaning; single letters like 't' and digits alone don't."""
    if word.isdigit():
        return False
    return len(word) >= 3 if word.isascii() else len(word) >= 2


def idea_covered(phrases, answer_tokens):
    """An idea counts as covered if any one phrasing of it mostly appears in the answer,
    including at least one real content word (so 't' and '0' alone never count)."""
    for phrase in phrases:
        wanted = set(tokenize(phrase))
        if not wanted:
            continue
        strong = {w for w in wanted if _is_strong(w)}
        found = wanted & answer_tokens
        needed = len(wanted) if len(wanted) <= 2 else math.ceil(len(wanted) * 0.6)
        if len(found) >= needed and (not strong or found & strong):
            return True
    return False


def check(key_points, text):
    """Return (covered indexes, missing indexes) for one answer."""
    tokens = set(tokenize(text))
    covered, missing = [], []
    for index, key_point in enumerate(key_points):
        _, phrases = parse_key_point(key_point)
        (covered if idea_covered(phrases, tokens) else missing).append(index)
    return covered, missing


RECOVERED_WEIGHT = 0.5  # an idea explained only after the follow-up hint earns half marks


def round_marks(value):
    """Round to one decimal, halves going up (8.75 -> 8.8), clamped to 0..10."""
    return min(10.0, max(0.0, math.floor(value * 10 + 0.5) / 10))


def score(own_count, total, recovered_count=0):
    """Marks out of 10: every key idea is an equal share; a recovered idea counts half."""
    if not total:
        return 0.0
    return round_marks(10 * (own_count + RECOVERED_WEIGHT * recovered_count) / total)
