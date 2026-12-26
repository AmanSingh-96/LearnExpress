"""The marking guide and the marks. Plain rules, no AI.

The AI never gives a number. It only points at evidence ("this idea is explained, here are the
student's words"). This file turns the evidence into marks with one published rule:

    every key idea is an equal share of 10 marks
    explained in the first answer, or completed when asked       full share
    explained only after the examiner asked, or only partly      half share
    explained, but not backed up when asked about it             half share, and the teacher is told
    missed or wrong                                              nothing
"""
import math

# How an idea ended up -> (share of its marks, words for the teacher)
OUTCOMES = {
    "own":       (1.0, "Explained in the first answer"),
    "backed":    (1.0, "Explained, and backed up when asked"),
    "completed": (1.0, "Partly right at first, completed when asked"),
    "helped":    (0.5, "Explained only after the examiner asked"),
    "partial":   (0.5, "Only partly explained"),
    "shaky":     (0.5, "Explained, but not backed up when asked"),
    "wrong":     (0.0, "Wrong"),
    "missed":    (0.0, "Not explained"),
}


def outcome(first, later):
    """Combine what the first answer showed with what came after the examiner's questions (None: nothing)."""
    if later is None:
        return {"explained": "own", "partial": "partial", "wrong": "wrong"}.get(first, "missed")
    if first == "explained":
        return {"explained": "backed", "partial": "own"}.get(later, "shaky")
    if later == "explained":
        return "completed" if first == "partial" else "helped"
    if later == "partial" or first == "partial":
        return "partial"
    return "wrong" if "wrong" in (first, later) else "missed"


def round_marks(value):
    """Round to one decimal, halves going up (8.75 -> 8.8), between 0 and 10."""
    return min(10.0, max(0.0, math.floor(value * 10 + 0.5) / 10))


def marks(outcomes):
    """Marks out of 10 for one question."""
    if not outcomes:
        return 0.0
    return round_marks(10 * sum(OUTCOMES[o][0] for o in outcomes) / len(outcomes))


def level(score):
    if score >= 7.5:
        return "clear"
    return "partial" if score >= 4 else "unclear"


# ---------- the guide a teacher writes ----------

def clean_ideas(raw, limit=8):
    """Accept what the teacher's form sends and return tidy ideas, or raise ValueError."""
    ideas = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        title = " ".join(str(item.get("title") or "").split())[:80]
        say = _phrases(item.get("say"))
        mistakes = _phrases(item.get("mistakes"))
        if not title and not say:
            continue
        if not title:
            raise ValueError("Give every key idea a short title. Students see the title, not the answer.")
        if not say:
            raise ValueError(f'Add at least one way to say "{title}".')
        ideas.append({"title": title, "say": say, "mistakes": mistakes})
    if not ideas:
        raise ValueError("Add at least one key idea.")
    return ideas[:limit]


def _phrases(value, limit=8):
    if isinstance(value, str):
        value = value.splitlines()
    cleaned = [" ".join(str(v).split())[:160] for v in (value or []) if str(v).strip()]
    return list(dict.fromkeys(cleaned))[:limit]
