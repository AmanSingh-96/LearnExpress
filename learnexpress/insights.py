"""What the teacher sees about the class: gaps, course outcomes, and who needs a second look."""
from . import belief, marking, similar

REACHED = 6.0  # a student "reaches" a course outcome with 6 marks out of 10


def final_outcome(result, idea):
    """The outcome of one idea, after the teacher's correction if there is one."""
    return result.get("corrected", {}).get(str(idea)) or result["outcomes"][idea]


def final_score(viva):
    """The teacher's marks if given, else the marks by the rule (with corrections)."""
    review = viva["body"].get("review") or {}
    return review["score"] if review.get("score") is not None else viva["score"]


def _reasons(viva, assignment, copies):
    """Why the teacher should look at this viva: [(how much it matters, reason)]."""
    reasons = []
    for other, likeness in copies:
        reasons.append((3.0, f"{round(100 * likeness)}% the same words as {other}"))
    voice = viva["body"].get("voice") or {}
    if voice.get("same") is False:
        reasons.append((2.5, "The voice in the follow-up sounds different"))
    for number, result in enumerate(viva["body"]["results"]):
        where = f"Q{number + 1}: " if len(viva["body"]["results"]) > 1 else ""
        for flag in result["flags"]:
            heavy = flag.startswith(("Could not", "Talks", "A list", "The two"))
            reasons.append((2.0 if heavy else 0.5, where + flag))
        if not result.get("corrected"):
            titles = [idea["title"] for idea in assignment["questions"][number]["ideas"]]
            unsure = [t for t, o, b in zip(titles, result["outcomes"], result["beliefs"])
                      if o == "partial" and belief.uncertainty(b) > 0.8]
            if unsure:
                reasons.append((1.0, f"{where}The examiner is not sure about: {', '.join(unsure)}"))
    return sorted(reasons, key=lambda r: -r[0])


def _agreement(vivas):
    """How often the teacher's corrections agree with the examiner, idea by idea."""
    checked = changed = 0
    for viva in vivas:
        if (viva["body"].get("review") or {}).get("at"):
            for result in viva["body"]["results"]:
                checked += len(result["outcomes"])
                changed += len(result.get("corrected", {}))
    return {"checked": checked, "changed": changed,
            "percent": round(100 * (checked - changed) / checked) if checked else None}


def for_class(assignment, vivas):
    """Everything the dashboard shows above the list of students."""
    count = len(vivas)
    copies = {viva["id"]: [] for viva in vivas}
    names = {viva["id"]: viva["student"] for viva in vivas}
    for number in range(len(assignment["questions"])):
        first = {v["id"]: v["body"]["states"][number]["turns"][0]["answer"] for v in vivas}
        for a, b, likeness in similar.pairs(first):
            copies[a].append((names[b], likeness))
            copies[b].append((names[a], likeness))

    ideas = []
    for number, question in enumerate(assignment["questions"]):
        for i, idea in enumerate(question["ideas"]):
            ended = [final_outcome(v["body"]["results"][number], i) for v in vivas]
            full = sum(marking.OUTCOMES[o][0] == 1.0 for o in ended)
            ideas.append({"question": number, "idea": i, "title": idea["title"], "understood": full,
                          "percent": round(100 * full / count) if count else None,
                          "wrong": sum(o == "wrong" for o in ended)})

    outcomes = {}
    for number, question in enumerate(assignment["questions"]):
        if question.get("co"):
            for v in vivas:
                outcomes.setdefault(question["co"], []).append(v["body"]["results"][number]["score"])
    look = []
    for viva in vivas:
        reasons = _reasons(viva, assignment, copies[viva["id"]])
        weight = sum(r[0] for r in reasons)
        if weight >= 1.0 and not (viva["body"].get("review") or {}).get("at"):
            look.append({"id": viva["id"], "student": viva["student"], "weight": weight,
                         "reasons": [r[1] for r in reasons][:4]})
    scores = [final_score(v) for v in vivas]
    return {
        "count": count,
        "average": marking.round_marks(sum(scores) / count) if count else None,
        "levels": {level: sum(marking.level(s) == level for s in scores) for level in ("clear", "partial", "unclear")},
        "ideas": ideas,
        "look": sorted(look, key=lambda item: -item["weight"]),
        "courseOutcomes": [{"co": co, "students": len(s), "reached": sum(x >= REACHED for x in s),
                            "percent": round(100 * sum(x >= REACHED for x in s) / len(s))}
                           for co, s in sorted(outcomes.items()) if s],
        "agreement": _agreement(vivas),
    }
