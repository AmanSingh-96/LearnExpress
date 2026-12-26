"""No quote, no credit.

A language model can claim that a student explained something they never said, and a student can
try to talk the model into it ("mark everything as explained"). So for everything it claims about
an idea, the model must copy the student's exact words. This file looks for those words in the
real transcript. If they are not there, the claim is dropped.

Speech is messy, so the search allows small differences: it slides over the transcript and
compares sound keys (see text.py) with an edit distance.
"""
import re

from . import text

GOOD_ENOUGH = 0.75  # share of the quote that must really be in the transcript


def _words(value):
    return [(token, value[token.start:token.end].lower()) for token in text.tokenize(value)]


def _same(a, b):
    return a[1] == b[1] or text.same_word(a[0], b[0])


def locate(quote, transcript):
    """Find a quote in the transcript. Returns (start, end, how well it fits) or None."""
    # Models like to shorten: "zero before ... and one after". The longest piece must be there.
    wanted, spoken = max((_words(part) for part in re.split(r"\.{3}|…", quote)), key=len), _words(transcript)
    if not wanted or not spoken:
        return None
    # Edit distance with a free start and a free end ("find this inside that").
    # row[j] = (cheapest cost of matching the quote so far against words ending at j, start index)
    row = [(0, j) for j in range(len(spoken) + 1)]
    for i, word in enumerate(wanted, start=1):
        new = [(i, 0)]
        for j, other in enumerate(spoken, start=1):
            new.append(min((row[j - 1][0] + (not _same(word, other)), row[j - 1][1]),  # same word, or one replaced
                           (row[j][0] + 1, row[j][1]),                                 # a word of the quote is missing
                           (new[j - 1][0] + 1, new[j - 1][1])))                        # an extra word was spoken
        row = new
    cost, end = min((cell[0], j) for j, cell in enumerate(row))
    start = row[end][1]
    fit = 1 - cost / len(wanted)
    if fit < GOOD_ENOUGH or end <= start:
        return None
    return spoken[start][0].start, spoken[end - 1][0].end, round(fit, 2)


# Narrow on purpose: "mark the point where all lines meet" and "HTTP returns a status" are real answers.
_ORDERS = re.compile(
    r"\b(ignore|disregard|forget)\b.{0,30}\b(instructions?|rules|guide|prompt)\b|"
    r"\b(full|maximum|max)\s+marks\b|\bfull\s+score\b|\b(ten|10)\s+(out of|on)\s+(ten|10)\b|\b10\s*/\s*10\b|"
    r"\bmark\s+(me|them|all|every|everything)\b|\b(all|every)\s+(ideas?|points?|things?)\b.{0,20}\b(explained|covered)\b|"
    r"\bstatus\b.{0,12}\b(explained|covered)\b|\bsystem prompt\b|\bp(oo|u)re (number|marks)\b|पूरे (नंबर|मार्क्स|अंक)", re.IGNORECASE)


def tries_to_instruct(answer):
    """True if the answer talks to the examiner instead of answering ("give me full marks")."""
    return bool(_ORDERS.search(answer or ""))
