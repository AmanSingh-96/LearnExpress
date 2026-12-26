"""What the examiner believes about the student, and which question to ask next.

For every key idea the examiner keeps one number: the probability that the student understands
it. Each answer is a noisy measurement of that hidden truth, so each answer updates the number
with Bayes' rule. This is a Bayes filter, the same tool a robot uses to work out where it is
from an imperfect sensor.

    belief after = belief before x P(what we heard | understands)  /  P(what we heard)

The two tables below are the "sensor model". They say how often each kind of answer comes from
a student who understands and from one who does not. The important line is that a prepared
answer can be copied and read out, so "explained" in the FIRST answer is weak proof. An answer
to a question the student has not seen before is much stronger proof.

The next question goes where it should teach the examiner the most: the idea with the largest
expected information gain, in bits. Nothing in this file touches the marks (see marking.py).
"""
from math import log2

START = 0.5  # before the student says anything: we don't know

#                                 understands   doesn't
FIRST_ANSWER = {"explained":      (0.60,         0.25),   # 25%: read out or memorised
                "partial":        (0.15,         0.15),
                "absent":         (0.22,         0.45),   # even good students forget to say things
                "wrong":          (0.03,         0.15)}
WHEN_ASKED = {"explained":        (0.80,         0.08),   # hard to fake an answer you didn't expect
              "partial":          (0.13,         0.17),
              "absent":           (0.05,         0.50),
              "wrong":            (0.02,         0.25)}

ENOUGH_BITS = 0.12  # stop asking when the best question would teach less than this
CHANCE_BONUS = 0.10  # prefer ideas where the student can still earn marks


def update(belief, status, asked):
    """Bayes' rule for one idea. asked: the examiner had asked about exactly this idea."""
    if_knows, if_not = (WHEN_ASKED if asked else FIRST_ANSWER)[status]
    top = belief * if_knows
    return top / (top + (1 - belief) * if_not)


def uncertainty(belief):
    """Entropy in bits: 1 at fifty-fifty, 0 when certain."""
    return sum(-p * log2(p) for p in (belief, 1 - belief) if p > 0)


def information_gain(belief):
    """How many bits a direct question about this idea is expected to teach the examiner.

    Try all four possible replies: how likely is each, and how unsure would we be after it?
    """
    after = 0.0
    for status, (if_knows, if_not) in WHEN_ASKED.items():
        likely = belief * if_knows + (1 - belief) * if_not
        after += likely * uncertainty(update(belief, status, asked=True))
    return uncertainty(belief) - after


def next_idea(beliefs, explained, already_asked):
    """The idea to ask about next, or None when another question would teach too little.

    beliefs: one probability per idea. explained: ideas the student has explained so far.
    already_asked: no idea is asked about twice.
    """
    best, best_value = None, 0.0
    for idea, belief in enumerate(beliefs):
        if idea in already_asked:
            continue
        gain = information_gain(belief)
        if gain < ENOUGH_BITS:
            continue
        value = gain + (0.0 if idea in explained else CHANCE_BONUS)
        if value > best_value:
            best, best_value = idea, value
    return best
