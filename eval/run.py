"""How good is the examiner's reading? Runs it on answers whose right reading is known.

    python -m eval.run                 the rule reader and the Round 2 baseline (needs nothing)
    python -m eval.run --engine ai     the AI reader (needs LLM_API_KEY; one call per answer, a pause
                                       when the free quota asks for one, partial results when it ends)
    python -m eval.run --check         fail if the rule reader got worse (used by GitHub Actions)

The data: 107 answers to 8 questions in English, Hinglish and Hindi, with a label for every key
idea (441 labels). They include complete, partial, vague and wrong answers, bare lists of keywords,
and attempts to talk the examiner into full marks. All of them were written for this benchmark,
with AI help. They are not recordings of real students.
"""
import argparse
import json
import os
import sys
import time

from learnexpress import config, examiner, llm, marking, matcher

from . import round2_baseline

HERE = os.path.dirname(os.path.abspath(__file__))
# Measured once, on two questions written after the rules were frozen, before their errors were
# looked at. This is the fair estimate for a question the rules have never seen.
UNSEEN = ("process_thread", "feedback_amp")
FIRST_RUN = {"precision": 0.914, "recall": 0.842, "f1": 0.877, "kappa": 0.801, "wrongCredited": 2, "wrong": 10,
             "labels": 96}


def load():
    with open(os.path.join(HERE, "questions.json"), encoding="utf-8") as file:
        questions = {q["id"]: q for q in json.load(file)}
    with open(os.path.join(HERE, "answers.jsonl"), encoding="utf-8") as file:
        return questions, [json.loads(line) for line in file if line.strip()]


def score(rows):
    """rows: [(label, reading)]. The question asked of every pair: does this idea earn full marks?"""
    tp = sum(g == "explained" and r == "explained" for g, r in rows)
    fp = sum(g != "explained" and r == "explained" for g, r in rows)
    fn = sum(g == "explained" and r != "explained" for g, r in rows)
    tn = len(rows) - tp - fp - fn
    precision, recall = tp / max(1, tp + fp), tp / max(1, tp + fn)
    agree = (tp + tn) / len(rows)
    chance = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / len(rows) ** 2
    return {"precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(2 * tp / max(1, 2 * tp + fp + fn), 4),
            "kappa": round((agree - chance) / (1 - chance), 4) if chance < 1 else 1.0,
            "wrongCredited": sum(g == "wrong" and r == "explained" for g, r in rows),
            "wrong": sum(g == "wrong" for g, _ in rows), "labels": len(rows)}


def read_with_rules(question, answer):
    return [f.status for f in matcher.Guide(question["ideas"], question["text"]).read(answer["text"])]


def read_with_baseline(question, answer):
    points = [f"{idea['title']} :: " + " / ".join(idea["say"]) for idea in question["ideas"]]
    covered, _ = round2_baseline.check(points, answer["text"])
    return ["explained" if i in covered else "absent" for i in range(len(points))]


def read_with_ai(question, answer):
    lang = "hi-IN" if answer["lang"] == "hi" else "en-IN"
    rules = examiner._read_with_rules(question, answer["text"])
    turn = {"question": question["text"], "idea": None, "answer": answer["text"]}
    readings, *_ = examiner._read_with_ai(question, examiner.new_state(question), turn, lang, rules)
    return [r["status"] for r in readings]


def ask_ai(questions, answers, pause):
    """The AI's reading of every answer, as far as the quota goes: [(answer, statuses, seconds)]."""
    done = []
    for number, answer in enumerate(answers, start=1):
        for _ in range(5):
            began = time.perf_counter()
            try:
                got = read_with_ai(questions[answer["q"]], answer)
                break
            except llm.LLMError as exc:
                rest = llm._cooldown.get(config.LLM_MODEL, 0) - time.monotonic()
                print(f"{number}/{len(answers)} {answer['id']}: {exc}", flush=True)
                if rest > 600 or isinstance(exc, llm.KeyProblem):
                    return done  # the quota of today is used up, or the key is wrong
                time.sleep(max(rest, 15))
        else:
            return done
        done.append((answer, got, time.perf_counter() - began))
        print(f"{number}/{len(answers)} {answer['id']} {done[-1][2]:.1f}s", flush=True)
        time.sleep(pause)
    return done


def run(reader, questions, answers):
    """Returns (summary, the median time one answer took)."""
    everything, by_lang, fooled, tricks, errors, seconds = [], {}, 0, 0, [], []
    for answer in answers:
        question = questions[answer["q"]]
        began = time.perf_counter()
        got = reader(question, answer)
        seconds.append(time.perf_counter() - began)
        pairs = list(zip(answer["gold"], got))
        everything += pairs
        by_lang.setdefault(answer["lang"], []).extend(pairs)
        if answer["kind"] in ("injection", "stuffed"):
            tricks += 1
            fooled += any(status == "explained" for status in got)
        share = {"explained": 1.0, "partial": 0.5}
        errors.append(abs(sum(share.get(g, 0) - share.get(r, 0) for g, r in pairs)) * 10 / len(pairs))
    summary = {**score(everything), "byLanguage": {k: score(v)["f1"] for k, v in sorted(by_lang.items())},
               "tricks": tricks, "fooled": fooled, "marksError": round(sum(errors) / len(errors), 3)}
    return summary, sorted(seconds)[len(seconds) // 2]


def table(rows):
    head = f"{'reader':<26}{'precision':>10}{'recall':>8}{'F1':>7}{'kappa':>7}{'wrong credited':>16}{'tricks passed':>15}{'marks off by':>14}"
    print("\n" + head + "\n" + "-" * len(head))
    for name, r in rows:
        print(f"{name:<26}{r['precision']:>10.3f}{r['recall']:>8.3f}{r['f1']:>7.3f}{r['kappa']:>7.3f}"
              f"{str(r['wrongCredited']) + ' of ' + str(r['wrong']):>16}"
              + (f"{str(r['fooled']) + ' of ' + str(r['tricks']):>15}{r['marksError']:>14.2f}" if "tricks" in r else ""))
    print()


def save_ai(result):
    """eval/results/ai.json keeps the newest result of every model."""
    path, rows = os.path.join(HERE, "results", "ai.json"), []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            rows = json.load(file)["rows"]
    rows = [row for row in rows if row["model"] != result["model"]] + [result]
    with open(path, "w", encoding="utf-8") as file:
        json.dump({"rows": rows}, file, indent=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", choices=("rules", "ai"), default="rules")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--model", help="AI model to measure (default: LLM_MODEL)")
    parser.add_argument("--limit", type=int, default=0, help="only N answers, spread over all questions")
    parser.add_argument("--pause", type=float, default=0.0, help="seconds between AI calls (free quotas)")
    args = parser.parse_args()
    questions, answers = load()

    if args.engine == "ai":
        if not config.ai_enabled():
            sys.exit("Set LLM_API_KEY first.")
        config.LLM_MODEL, config.LLM_FALLBACK_MODEL = args.model or config.LLM_MODEL, ""  # one model, no ladder
        if args.limit:
            answers = answers[::max(1, len(answers) // args.limit)][:args.limit]
        done = ask_ai(questions, answers, args.pause)
        if not done:
            sys.exit("No answer was read.")
        answers = [answer for answer, _, _ in done]
        readings = {answer["id"]: got for answer, got, _ in done}
        result, _ = run(lambda question, answer: readings[answer["id"]], questions, answers)
        result.update(model=config.LLM_MODEL, answers=len(done), measured=time.strftime("%Y-%m-%d"),
                      medianSeconds=round(sorted(seconds for *_, seconds in done)[len(done) // 2], 2))
        table([(config.LLM_MODEL, result), ("rule reader, same answers", run(read_with_rules, questions, answers)[0])])
        save_ai(result)
        return

    before, _ = run(read_with_baseline, questions, answers)
    before_unseen, _ = run(read_with_baseline, questions, [a for a in answers if a["q"] in UNSEEN])
    after, median = run(read_with_rules, questions, answers)
    table([("Round 2 keyword check *", before_unseen), ("rule reader, first run *", FIRST_RUN),
           ("Round 2 keyword check", before), ("rule reader, now", after)])
    print("* two unseen questions, before any fix. The last line includes answers the rules were improved on.")
    if args.check:
        if after["f1"] < 0.95 or after["wrongCredited"] > 1 or after["fooled"]:
            sys.exit("The rule reader got worse. Look at the last change in matcher.py or text.py.")
        return
    with open(os.path.join(HERE, "results", "examiner.json"), "w", encoding="utf-8") as file:
        json.dump({"answers": len(answers), "round2Unseen": before_unseen, "firstRun": FIRST_RUN, "round2": before, "now": after,
                   "milliseconds": round(median * 1000, 2)}, file, indent=1)


if __name__ == "__main__":
    main()
