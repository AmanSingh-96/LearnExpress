"""Finds answers that were probably copied from each other.

Two students who understood the same idea still say it in different words. Two copies share long
runs of words. So each answer is cut into overlapping groups of three words ("shingles"), and two
answers are compared by how many groups they share (Jaccard similarity: shared / all).
Sound keys are used instead of spelling, so a recogniser's small slips don't hide a copy.
"""
from . import text

GROUP = 3
ALIKE = 0.30  # honest answers to the same question reach 0.23 at most (485 pairs, see eval/RESULTS.md)
MIN_WORDS = 12  # very short answers are alike by accident


def shingles(answer):
    words = [text.main_key(token, answer) for token in text.tokenize(answer)]
    if len(words) < MIN_WORDS:
        return frozenset()
    return frozenset(tuple(words[i:i + GROUP]) for i in range(len(words) - GROUP + 1))


def likeness(a, b):
    """0 = nothing in common, 1 = the same words in the same order. a and b are shingles."""
    return len(a & b) / len(a | b) if a and b else 0.0


def pairs(answers):
    """answers: {id: text}. Returns [(id, id, likeness)] for suspicious pairs, most alike first."""
    cut = [(key, shingles(value)) for key, value in answers.items()]
    found = [(a, b, round(likeness(x, y), 2)) for i, (a, x) in enumerate(cut) for b, y in cut[i + 1:]]
    return sorted((p for p in found if p[2] >= ALIKE), key=lambda p: -p[2])
