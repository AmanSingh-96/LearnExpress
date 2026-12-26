"""Do honest answers ever look like copies, and are careless copies still found?

    python -m eval.copies_bench

Compares all pairs of honest answers to the same question. Then it makes copies of every long answer
with some of the words left out, as a copier in a hurry or a speech recogniser would.
"""
import itertools
import random

from learnexpress import similar

from .run import load


def main():
    questions, answers = load()
    honest = []
    for question in questions:
        group = [similar.shingles(a["text"]) for a in answers if a["q"] == question and a["kind"] not in ("stuffed", "injection")]
        honest += [similar.likeness(a, b) for a, b in itertools.combinations(group, 2)]
    print(f"{len(honest)} honest pairs, the most alike: {max(honest):.2f} (limit {similar.ALIKE:.2f})")
    rng = random.Random(0)
    texts = [a["text"].split() for a in answers if len(a["text"].split()) >= 2 * similar.MIN_WORDS]
    for missing in (0.05, 0.10, 0.15, 0.20):
        copies = [similar.likeness(similar.shingles(" ".join(words)),
                                   similar.shingles(" ".join(w for w in words if rng.random() > missing)))
                  for words in texts for _ in range(5)]
        found = sum(c >= similar.ALIKE for c in copies)
        print(f"copies with {missing:.0%} of the words missing: {found} of {len(copies)} found ({found / len(copies):.0%})")


if __name__ == "__main__":
    main()
