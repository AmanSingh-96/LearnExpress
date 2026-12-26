"""Turns spoken answers into comparable words, whichever script they arrive in.

The problem: one student says "depletion region", the recogniser writes "डिप्लीशन रीजन" for
another, and a third one is misheard as "deplition". All three must match the same idea.

The trick is a sound key. Each word is reduced to its consonants, written with one small set
of letters for both scripts:

    depletion   -> d p l S n          junction -> j n k S n        (S = "sh")
    डिप्लीशन     -> d p l S n          जंक्शन    -> j n k S n

Vowels are dropped because spelling and recognisers disagree about them most. On top of that,
a short two-language word list links words that sound different but mean the same thing
(बहता = flow, zyada = greater).
"""
import re
import unicodedata
from functools import lru_cache
from typing import NamedTuple

WORD = re.compile(r"[0-9]+|[a-z]+(?:'[a-z]+)?|[ऀ-ॣ०-९ॲ-ॿ]+", re.IGNORECASE)

EN_STOP = set("""a an the is are was were be been being am of for to in on at by with and or as it its this
that these those there their then than so if into from we you i he she they them our your my me us will can
could would should shall may might must do does did has have had very just basically like also only um uh okay
ok yes actually means mean called what which who when where how why here about some any all get gets got go
goes because but while during each every such other most much many well now out over both between so
through starting start starts let lets make makes making made give gives given happen happens
happening become becomes becoming comes come say says said thing things something way ways kind type
simply practically almost near nearly people one's equal equals equally""".split())
HI_STOP = set("""है हैं था थे थी की का के को में मे से पर और या तो भी ये यह वो वह जो कि हो होता होती होते होने होगा
होगी हुआ हुई जाता जाती जाते जाए जाने कर करता करती करते करने करना करके रहा रही रहे रहता रहती रहते लिए जब तब अगर इस उस
इसे उसे इसका उसका इसकी उसकी इसके उसके इससे उससे इसमें उसमें इसी उसी हम आप मैं तुम वाला वाली वाले सकते सकता सकती बहुत
अपने अपना अपनी यानी मतलब जैसे कुछ एवं तक ही दे देता देती देते ले कोई वैल्यू चाहिए बनता बनती बन बनाता
लगभग लगाते लगा पास आता आती आते मिलती मिलता एक्चुअली वरना काम इज द फॉर विद इट इफ व्हेन वेन दिस दैट देन सो
hai hain tha thi the ka ki ke ko mein me main se par pe aur ya toh to bhi ye yeh wo woh jo hota hoti hote hone
hoga hogi hua hui ho jata jati jate jaye jayegi kar karta karti karte karne karna karke raha rahi rahe rehta
rehti rehte rakhi liye jab tab agar matlab yani jaise kuch isme isme usme iska uska iski uski isse usse isko
usko isi usi hum aap mera mujhe koi value chahiye hi kisi ban banta banti bana banata banate deta deti dete
lagate lagte lagta honi hum sirf phir milti milta wala wale wali baaki gap""".split())
NEGATIONS = set("""not no never without cannot can't don't doesn't didn't isn't aren't won't nothing none neither nor nahi
nahin nahii bina na mat नहीं नही बिना ना मत न""".split())
ALWAYS_KEEP = {"no", "without"}

NUMBERS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
    "eight": "8", "nine": "9", "ten": "10", "hundred": "100", "thousand": "1000",
    "शून्य": "0", "जीरो": "0", "एक": "1", "वन": "1", "दो": "2", "तीन": "3", "चार": "4", "पांच": "5", "छह": "6",
    "सात": "7", "आठ": "8", "नौ": "9", "दस": "10", "हजार": "1000",
    "ek": "1", "do": "2", "teen": "3", "char": "4", "paanch": "5", "das": "10", "hazaar": "1000",
}

# One meaning per line: English words | Hindi and Roman-Hindi words with the same meaning.
_GLOSSARY = """
less lesser below smaller small lower down decrease decreases decreasing reduce reduces reduced falls drops | कम छोटा छोटी छोटे नीचे घट घटता घटती घटना kam chhota chhoti neeche ghat ghatta ghatti
greater above larger bigger big higher high more up increase increases increasing increased rises rise grows | ज्यादा अधिक बड़ा बड़ी बड़े ऊपर ऊँची ऊंची बढ़ बढ़ता बढ़ती बढ़ना zyada jyada bada badi upar badh badhta badhti
before first | पहले pehle pahle
after afterwards later | बाद baad
sudden suddenly instant instantly immediately abrupt | अचानक तुरंत achanak turant
jump jumps discontinuity | कूद उछल उछाल
change changes changing | बदलता बदलती बदलना बदल badalta badal
slow slowly gradual gradually | धीरे धीमा dheere dheema
fast faster quick quicker quickly | तेज तेजी tez jaldi जल्दी
narrow narrower thin thinner | पतला पतली संकरा patla
wide wider thick | चौड़ा चौड़ी chauda
flow flows flowing flowed pass passes conducts conduct | बहता बहती बहने बहे चलता चलती गुजरता behta behti chalta chalti
current | धारा dhara
block blocks blocked blocking stop stops stopped | रोक रोकता रोकती रुक रुकता rok rokta ruk
direction way | दिशा तरफ disha taraf
opposite other | उल्टा उलटा विपरीत ulta
same | समान बराबर barabar samaan
half | आधा आधी आधे aadha aadhi aadhe
double twice | दोगुना दोगुनी दुगुना दुगुनी गुना doguna dugna guna
middle centre center | बीच मध्य beech
left | बाएँ बाएं बायाँ baaye baayein
right | दाएँ दाएं दायाँ daaye daayein
light sunlight | रोशनी प्रकाश roshni prakash
sun | सूरज सूर्य धूप suraj surya
energy | ऊर्जा urja
water | पानी जल paani pani jal
air | हवा वायु hawa
food | भोजन खाना khana bhojan
glucose sugar | शर्करा चीनी
highest maximum max most | अधिकतम
plant plants | पौधा पौधे पौधों paudha paudhe
leaf leaves | पत्ती पत्तियों पत्तियाँ पत्ते patti pattiyon patte
root roots | जड़ जड़ों जड़ें jad jadon
soil ground | मिट्टी जमीन mitti zameen
absorb absorbs catches capture captures | सोखता सोखती पकड़ता पकड़ती pakadta sokhta
take takes taken took | लेते लेता लेती लेना lete leta leti lena
release releases released | छोड़ता छोड़ते छोड़ती निकलती निकलता निकालते बाहर chhodte nikalti nikalta bahar
join joined connect connects connected | जोड़ते जोड़ना जोड़ jodte jodna
form forms formed | बनती बनता
send sends sending sent | भेजता भेजती भेजते भेज bhejta bhejti bhej
lost lose loss | खो खोता kho khota
time | समय samay
fixed regular constant | निश्चित नियमित
separate discrete | अलग alag
need needs required must | जरूरी जरूरत zaroori zarurat
compare compares comparing match | तुलना मिलाते tulna
part portion side | हिस्सा हिस्से भाग hissa hisse
check checks checking checked look | देखते देखना जाँच dekhte
remove removes ignore ignores throw discard | हटा हटाते हटता छोड़ छोड़ hata hatate chhod
again repeat repeatedly | दोबारा फिर dobara dubara
guarantee guarantees sure | पक्का गारंटी pakka
data packet packets | डेटा पैकेट
use uses used using | इस्तेमाल उपयोग प्रयोग istemal upyog use
value values | मान
"""
ANTONYMS = [("less", "greater"), ("before", "after"), ("fast", "slow"), ("narrow", "wide"), ("left", "right"),
            ("forward", "reverse"), ("positive", "negative"), ("half", "double"),
            ("sudden", "slow"), ("block", "flow"), ("take", "release"),
            ("oxygen", "carbon"), ("continuous", "discrete"), ("low", "high")]

GLOSSARY, NATIVE = {}, set()  # NATIVE: Hindi words that are not English words in disguise
for _line in _GLOSSARY.strip().splitlines():
    _english, _, _hindi = _line.partition("|")
    for _word in _english.split() + _hindi.split():
        GLOSSARY.setdefault(_word.replace("़", ""), _english.split()[0])
    NATIVE.update(w.replace("़", "") for w in _hindi.split() if w not in ("डेटा", "पैकेट", "गारंटी"))
GLOSSARY.update({"low": "low", "high": "high", "separate": "discrete", "discrete": "discrete"})


# ---------- the sound key ----------

_DEVANAGARI = {}
for _group, _key in (("कख", "k"), ("गघ", "g"), ("चछ", "C"), ("जझ", "j"), ("टठतथ", "t"), ("डढदध", "d"),
                     ("नणञङंँ", "n"), ("प", "p"), ("फ", "f"), ("बभ", "b"), ("म", "m"), ("रृ", "r"), ("लळ", "l"),
                     ("व", "v"), ("शष", "S"), ("स", "s")):
    for _letter in _group:
        _DEVANAGARI[_letter] = _key
_DEV_VOWELS = set("अआइईउऊऋएऐओऔऑऍॲ")

_LATIN_RULES = [(re.compile(pattern), key) for pattern, key in (
    (r"(?:t|s|ss|c)ion", "Sn"), (r"ture", "C"), (r"tch", "C"), (r"sch", "sk"), (r"ck", "k"), (r"ph", "f"),
    (r"^kn", "n"), (r"^wr", "r"), (r"^ps", "s"), (r"gh(?=t|$)", ""), (r"dge", "j"), (r"qu", "kv"), (r"x", "ks"),
    (r"sh", "S"), (r"ch(?=[lr])", "k"), (r"ch", "C"), (r"c(?=[eiy])", "s"), (r"c", "k"), (r"q", "k"), (r"gg", "g"), (r"g(?=[eiy])", "j"),
    (r"z", "j"), (r"ow(?![aeiou])", "o"), (r"w", "v"), (r"(?<!^)[hy]", ""),
)]
_LETTER_NAMES = dict(zip("abcdefghijklmnopqrstuvwxyz",
                         ["a", "b", "s", "d", "a", "af", "j", "aC", "a", "j", "k", "al", "am", "an", "a", "p", "ky",
                          "ar", "as", "t", "y", "v", "dbl", "aks", "v", "j"]))


def _squeeze(key):
    """Same letter twice in a row counts once; m before p/b/f sounds like the Hindi anusvara."""
    key = re.sub(r"m(?=[pbf])", "n", key)
    return re.sub(r"(.)\1+", r"\1", key)


@lru_cache(maxsize=20000)
def sound_key(word):
    """The consonant skeleton of one word, the same for both scripts."""
    word = unicodedata.normalize("NFD", word.lower()).replace("़", "")
    if not word:
        return ""
    if word[0].isascii():
        key = word.replace("'", "")
        for pattern, replacement in _LATIN_RULES:
            key = pattern.sub(replacement, key)
        first_vowel = key[:1] in "aeiou"
        key = re.sub(r"[aeiou]", "", key)
        return _squeeze(("a" if first_vowel else "") + key)
    key = ""
    for position, letter in enumerate(word):
        if letter in _DEVANAGARI:
            key += _DEVANAGARI[letter]
        elif position == 0 and letter in _DEV_VOWELS:
            key += "a"
        elif position == 0 and letter in "यह":
            key += {"य": "y", "ह": "h"}[letter]
    return _squeeze(key)


def _acronym_key(word):
    """TCP is spoken as letter names: tee-see-pee, which Hindi writes as टीसीपी. The mark ^ keeps these
    keys apart from normal words, or AC ("ay-see") would sound like the start of "easily"."""
    key = "".join(_LETTER_NAMES.get(c, "") for c in word)  # "it's" has a character without a name
    return "^" + _squeeze(key[:1] + key[1:].replace("a", ""))


_IRREGULAR = {"flown": "flow", "sent": "send", "lost": "lost", "used": "use", "using": "use", "uses": "use"}


def _stem(word):
    if word in _IRREGULAR:
        return _IRREGULAR[word]
    if len(word) <= 3 or not word.isalpha():
        return word
    for suffix in ("ing", "edly", "ed", "es", "ly", "s"):
        if word.endswith(suffix) and not re.search(r"[aius]s$", word) and len(word) - len(suffix) >= 3:
            return word[:-len(suffix)]
    return word


def _stem_hindi(word):
    """English endings survive in Hindi spelling: सैंपलिंग (-ing), सॉर्टेड (-ed), पैकेट्स (-s)."""
    for suffix in ("िंग", "ेड", "्स"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 2:
            return word[:-len(suffix)]
    return word


# Words that decide the meaning (forward, reverse, low...) are recognised in Hindi spelling too: रिवर्स.
_MEANING_WORDS = {sound_key(w): w for pair in ANTONYMS for w in pair if len(sound_key(w)) >= 3}


class Token(NamedTuple):
    keys: frozenset  # every way this word may match
    kind: str        # "word", "number", "not" or "stop"
    concept: str     # its meaning in the word list, or its stem
    start: int       # where it sits in the original text
    end: int


@lru_cache(maxsize=20000)
def _describe(raw):
    word = unicodedata.normalize("NFC", unicodedata.normalize("NFD", raw.lower()).replace("़", ""))
    word = word.replace("ँ", "ं")
    if not word:
        return frozenset(), "stop", ""
    if word in NEGATIONS:
        return frozenset(["not"]), "not", "not"
    if word in NUMBERS or word.isdigit():
        number = NUMBERS.get(word, word)
        return frozenset(["#" + number]), "number", number
    if word in EN_STOP or word in HI_STOP:
        return frozenset(), "stop", word
    ascii_word = word[0].isascii()
    stem = _stem(word) if ascii_word else _stem_hindi(word)
    concept = GLOSSARY.get(word) or GLOSSARY.get(stem) or _MEANING_WORDS.get(sound_key(word))
    if word in NATIVE:
        return frozenset(["=" + concept]), "word", concept  # लेते must not sound like "light"
    keys = {"=" + concept, sound_key(concept)} if concept else set()
    keys |= {sound_key(stem), sound_key(word)}
    if not ascii_word and len(sound_key(word)) <= 5:
        keys.add("^" + sound_key(word))  # may be a spoken acronym
    if ascii_word and re.search(r"[aeiou]se?$|[aeiou]s[aeiou]", stem):
        keys.add(sound_key(re.sub(r"(?<=[aeiou])s(?=[aeiou]|$)", "z", stem)))  # glucose is said "glucoze"
    if re.match(r"u[^aeiou][aeiou]", stem):
        keys.add(sound_key("y" + stem))  # unit is said "yunit"
    if ascii_word and (len(word) <= 5 and (raw.isupper() or not re.search(r"[aeiou]", word)) or len(word) == 1):
        keys.add(_acronym_key(word))
    keys.discard("")
    return frozenset(keys), "word", concept or stem


_LESS = re.compile(r"(?<=[a-z]{4})less$|(?<=.{4})लेस$|^un(?=(?:sorted|equal|stable|reliable|known|limited|ordered)$)", re.IGNORECASE)
_ARTICLE_BEFORE = {"aisa", "aisi", "aise", "tarah", "ऐसा", "ऐसी", "ऐसे", "तरह"}


def tokenize(text):
    """Every word of the text as a Token, with its position kept for highlighting."""
    found = list(WORD.finditer(text or ""))
    tokens = []
    for m in found:
        base = _LESS.sub("", m.group())
        if base != m.group():  # connectionless = "no connection", unsorted = "not sorted"
            tokens.append(Token(frozenset(["not"]), "not", "not", m.start(), m.end()))
        tokens.append(Token(*_describe(base), m.start(), m.end()))
    if len(tokens) != len(found):
        return tokens
    for i, m in enumerate(found[:-1]):
        # Hindi "ek" is both the number one and the word "a": "ek aisa signal" is "a signal that".
        if m.group().lower() in ("ek", "एक") and found[i + 1].group().lower() in _ARTICLE_BEFORE:
            tokens[i] = tokens[i]._replace(keys=frozenset(), kind="stop")
    return tokens


def main_key(token, text):
    """One key per word, the same for both scripts, to compare whole texts word by word."""
    if not token.keys:
        return text[token.start:token.end].lower()
    best = min(token.keys, key=lambda k: (k[0] != "=", k[0] != "^", k))  # a known word, an acronym, the sound
    return best.removeprefix("^")


def whole_words(text, start, end):
    """Widen a span to the spaces around it, so that a quote starts with "u(t)" and not with "t)"."""
    while start > 0 and not text[start - 1].isspace():
        start -= 1
    while end < len(text) and not text[end].isspace():
        end += 1
    while start < end and text[start] in "([{\"'“‘-,.":
        start += 1
    while end > start and (text[end - 1] in ".,;:!?।\"'”’…-" or text[end - 1] == ")" and "(" not in text[start:end]):
        end -= 1
    return start, end


def same_word(a, b):
    """Do two tokens mean the same word? Same key, or one small spelling slip in a longer key."""
    if a.keys & b.keys:
        return True
    if a.kind != "word" or b.kind != "word":
        return False
    return any(_one_slip(x, y) for x in a.keys for y in b.keys
               if len(x) >= 5 and len(y) >= 4 and not {"=", "^"} & {x[0], y[0]} and x[0] == y[0])


@lru_cache(maxsize=50000)
def _one_slip(x, y):
    """True if x and y differ by at most one inserted, dropped or changed letter."""
    if abs(len(x) - len(y)) > 1:
        return False
    if len(x) > len(y):
        x, y = y, x
    i = 0
    while i < len(x) and x[i] == y[i]:
        i += 1
    return x[i:] == y[i + 1:] or x[i + 1:] == y[i + 1:]
