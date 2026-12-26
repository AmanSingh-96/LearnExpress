"""The offline examiner's ear: finds each key idea in an answer without any AI model.

For every idea the teacher lists a few ways to say it, and optionally common mistakes.
This file looks for those inside the student's words and returns, per idea, one of:

    explained   one of the phrasings is there, and nothing contradicts it
    partial     only a part of it is there
    wrong       a common mistake is there, or the phrasing with the opposite meaning
    absent      nothing about it

It is not a bag of words. A phrase only counts inside one clause, all its numbers must be
present, and an opposite word (forward/reverse) or a "not" that should not be there turns the
match into a mistake. A bare list of keywords earns nothing. The benchmark in eval/ measures
how often this is right.
"""
import re
import sys
from typing import NamedTuple

from . import text

EXPLAINED_AT = 0.6  # share of a phrase that must be present
PARTIAL_AT = 0.45
MISTAKE_AT = 0.8  # calling something a mistake needs stronger evidence
JOINED = 0.9  # an idea spread over two clauses counts slightly less

_SENTENCE_END = re.compile(r"[.?!।॥;\n]")
_PAUSE = re.compile(r"[,.?!।॥;\n]")
_OPENERS = {"in", "when", "if", "for", "under", "jab", "agar", "जब", "अगर"}  # "..., in reverse bias it is off"
_JOINERS = {"and", "but", "whereas", "while", "aur", "lekin", "और", "लेकिन", "जबकि", "jabki", "otherwise"}
# A "not" on one side of these words says nothing about the other side.
_REASONS = {"so", "because", "therefore", "isliye", "kyunki", "इसलिए", "क्योंकि", "which", "where", "jahan", "jisme",
            "jismein", "jisse", "जहाँ", "जहां", "जिसमें", "जिससे"}

_OPPOSITE = {}
for _a, _b in text.ANTONYMS:
    _OPPOSITE.setdefault(_a, set()).add(_b)
    _OPPOSITE.setdefault(_b, set()).add(_a)
_OPPOSITE_KEYS = {word: [text._describe(o)[0] for o in others] for word, others in _OPPOSITE.items()}


class Finding(NamedTuple):
    status: str
    score: float
    start: int = 0  # the student's words that decided it: text[start:end]
    end: int = 0


# ---------- cutting speech into clauses ----------

def _contrast(a, b):
    """Two parts that oppose each other: forward ... / reverse ..., takes in ... / gives out ..."""
    return any(t.keys & o for w in a for o in _OPPOSITE_KEYS.get(w.concept, ()) for t in b)


def clauses(answer):
    """Split at sentence ends, and at "and" / "but" / "aur" when both sides say enough.

    Recognisers often write a comma where a full stop belongs: "in forward bias it conducts, in
    reverse bias it is off". So a comma splits too, when a new case starts after it.
    """
    tokens = text.tokenize(answer)
    result, current = [], []

    def ahead(first, end):  # the tokens from here to the next mark
        found = []
        for later in tokens[first:]:
            if found and end.search(answer, found[-1].end, later.start):
                break
            found.append(later)
        return found

    def says_enough(items):
        return sum(1 for t in items if t.kind != "stop") >= 2

    def small_words(items):
        return any(t.kind in ("stop", "not") for t in items)

    for i, token in enumerate(tokens):
        if current and _SENTENCE_END.search(answer, current[-1].end, token.start):
            result.append(current)
            current = []
        word, rest = answer[token.start:token.end].lower(), []
        if word in _JOINERS:
            rest = ahead(i + 1, _SENTENCE_END)
        elif current and "," in answer[current[-1].end:token.start]:
            after = ahead(i, _PAUSE)
            if word in _OPENERS or (_contrast(current, after) and small_words(current) and small_words(after)):
                rest = after
        if says_enough(current) and says_enough(rest):
            result.append(current)
            current = []
            if word in _JOINERS:
                continue
        current.append(token)
    if current:
        result.append(current)
    return result


def is_keyword_list(tokens):
    """People who explain use small words (is, when, hota hai). A list of terms has almost none."""
    if len(tokens) < 8:
        return False
    small = sum(1 for t in tokens if t.kind in ("stop", "not"))
    return small / len(tokens) < 0.1


def _parts(answer, clause):
    """Number the pieces of a clause between commas and reasons ("so", "isliye")."""
    numbers, part = {}, 0
    for i, token in enumerate(clause):
        if i and ("," in answer[clause[i - 1].end:token.start] or answer[token.start:token.end].lower() in _REASONS):
            part += 1
        numbers[token.start] = part
    return numbers


# ---------- one phrase against one clause ----------

def _names(words):
    """What a phrase is about: the first TCP, UDP... in "UDP is faster than TCP" or in "How UDP sends"."""
    named = [t.keys for t in text.tokenize(words) if re.fullmatch(r"[A-Z]{3,5}", words[t.start:t.end])]
    return frozenset(named[:1])


class Phrase:
    """A phrasing from the marking guide, prepared once."""

    def __init__(self, words, about=frozenset()):
        tokens = [t for t in text.tokenize(words) if t.kind != "stop"]
        self.negative = sum(t.kind == "not" for t in tokens) % 2 == 1
        self.numbers = [t for t in tokens if t.kind == "number"]
        self.words = [t for t in tokens if t.kind == "word"]
        self.relation = bool(re.search(r"\b(part of|than|inside)\b", words))  # who comes first matters
        self.common = []  # words that prove little, see Guide
        # A name such as TCP says what the sentence is about: it must fit, but it proves nothing.
        self.names = _names(words) or about


def _match(phrase, clause, topic, parts):
    """Return (coverage, contradicts, matched tokens) of one phrase in one clause."""
    nothing = (0.0, False, [])
    if phrase.names and not any(topic & name for name in phrase.names):
        return nothing  # the phrase is about TCP, this clause is about UDP
    free = [t for t in clause if t.kind in ("word", "number")]
    hits, missing = [], []
    for wanted in phrase.numbers + phrase.words:
        found = next((t for t in free if text.same_word(wanted, t)), None)
        if found is not None:
            free.remove(found)
            if wanted.keys not in phrase.names:
                hits.append(found)
        elif wanted.kind == "number":
            return nothing  # a value is right or wrong, never nearly right
        elif wanted.keys not in phrase.names:
            missing.append(wanted)
    if not any(h.kind == "word" for h in hits):
        return nothing
    got, lost = _weight(phrase, hits), _weight(phrase, missing)
    coverage = got / (got + lost)
    for wanted in missing:
        opposites = _OPPOSITE_KEYS.get(wanted.concept)
        if opposites and any(t.keys & o for o in opposites for t in free):
            return nothing  # "reverse" where the phrase says "forward": it is about the other case
        if opposites:
            coverage = min(coverage, PARTIAL_AT)  # the word that carries the meaning is not there
    if len(hits) == 1 and missing:
        coverage = min(coverage, PARTIAL_AT)  # one word out of several is never an explanation
    where = {parts[h.start] for h in hits}
    nots = sum(1 for t in clause if t.kind == "not" and parts[t.start] in where)
    return coverage, (nots % 2 == 1) != phrase.negative, hits


def _weight(phrase, tokens):
    """Single letters, and words the student can copy from the question, count half."""
    return sum(0.5 if t.kind == "word" and (t.end - t.start == 1 or any(t.keys & c for c in phrase.common)) else 1.0
               for t in tokens)


# ---------- the whole answer ----------

class Guide:
    """The marking guide of one question, ready for matching."""

    def __init__(self, ideas, question=""):
        asked = [t.keys for t in text.tokenize(question) if t.kind == "word"]
        self.ideas = []
        for idea in ideas:
            about = _names(idea.get("title", ""))
            say = [Phrase(p, about) for p in idea.get("say", [])]
            mistakes = [Phrase(m, about) for m in idea.get("mistakes", [])]
            # A word that is in the question, or also in a common mistake, proves little by itself.
            shared = asked + [t.keys for m in mistakes if not m.negative for t in m.words]
            for phrase in say:
                phrase.common = shared
            mistakes = [m for m in mistakes if len(m.words) + len(m.numbers) + m.negative >= 2]  # one word is too vague
            self.ideas.append((say, mistakes))
        self.names = set().union(*(p.names for say, mistakes in self.ideas for p in say + mistakes)) or set()

    def _topics(self, parts):
        """What each clause is about: the first TCP, UDP... named in it, or else in the one before."""
        topic, topics = frozenset(), []
        for clause in parts:
            topic = next((t.keys for t in clause if any(t.keys & name for name in self.names)), topic)
            topics.append(topic)
        return topics

    def read(self, answer):
        """One Finding per key idea."""
        spoken = [c for c in clauses(answer) if not is_keyword_list(c)]
        if not spoken:
            return [Finding("absent", 0.0) for _ in self.ideas]
        topics = self._topics(spoken)
        windows = [(c, t, 1.0) for c, t in zip(spoken, topics)]
        windows += [(a + b, t, JOINED) for a, b, s, t in zip(spoken, spoken[1:], topics, topics[1:])
                    if s == t and not _contrast(a, b)]  # opposites must not be read as one statement
        windows = [(clause, topic, _parts(answer, clause), weight) for clause, topic, weight in windows]
        return [self._read_idea(say, mistakes, windows) for say, mistakes in self.ideas]

    @staticmethod
    def _read_idea(say, mistakes, windows):
        best = {status: Finding(status, 0.0) for status in ("explained", "partial", "wrong", "negated")}

        size = dict.fromkeys(best, 0)

        def offer(status, score, hits):
            if (score, len(hits)) > (best[status].score, size[status]):
                best[status] = Finding(status, score, min(h.start for h in hits), max(h.end for h in hits))
                size[status] = len(hits)

        for clause, topic, parts, weight in windows:
            for phrase in say:
                coverage, contradicts, hits = _match(phrase, clause, topic, parts)
                if contradicts:
                    if coverage >= MISTAKE_AT and weight == 1.0:
                        offer("negated", coverage, hits)
                elif coverage * weight >= EXPLAINED_AT:
                    offer("explained", coverage * weight, hits)
                elif coverage * weight >= PARTIAL_AT:
                    offer("partial", coverage * weight, hits)
            for phrase in mistakes if weight == 1.0 else ():
                coverage, contradicts, hits = _match(phrase, clause, topic, parts)
                # "a process is part of a thread" is a mistake, "a thread is part of a process" is not.
                in_order = not phrase.relation or (hits and hits[0].start == min(h.start for h in hits))
                if not contradicts and in_order and coverage >= MISTAKE_AT:
                    offer("wrong", coverage, hits)

        # On equal scores the longer match wins ("log n steps" beats the mistake "n steps" inside it),
        # and if even that is equal, the student gets the benefit of the doubt.
        if (best["wrong"].score, size["wrong"]) > (best["explained"].score, size["explained"]):
            return best["wrong"]
        if best["explained"].score:
            return best["explained"]
        if best["negated"].score:  # the right words with a "not" that should not be there, or without one that should
            return best["negated"]._replace(status="wrong")
        return best["partial"] if best["partial"].score else Finding("absent", 0.0)


def main():
    """In the terminal: python -m learnexpress.matcher "your answer about the PN junction diode" """
    from . import samples
    sys.stdout.reconfigure(encoding="utf-8")  # for Hindi in a Windows terminal
    question, said = samples.PN_DIODE["questions"][0], " ".join(sys.argv[1:])
    if not said:
        sys.exit('python -m learnexpress.matcher "Forward bias mein current flow hota hai"')
    print(question["text"])
    for idea, found in zip(question["ideas"], Guide(question["ideas"], question["text"]).read(said)):
        words = f': "{said[found.start:found.end]}"' if found.end else ""
        print(f"  {found.status:<10} {idea['title']}{words}")


if __name__ == "__main__":
    main()
