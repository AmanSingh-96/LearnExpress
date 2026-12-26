"""Is a running copy of LearnExpress healthy? Walks through one short viva like a student would.

    python tools/check_site.py                                      the copy on this computer
    python tools/check_site.py https://learnexpress.onrender.com    a live site (it may need a minute to wake up)
"""
import sys

import requests

ANSWER = "u(t) is zero for negative time and one for positive time. It is like a switch that turns on."


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # the examiner may ask in Hindi, and Windows terminals need this
    site = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000").rstrip("/")
    browser = requests.Session()  # keeps the class cookie, like a browser

    def call(method, path, **body):
        response = browser.request(method, site + path, json=body or None, timeout=120)
        if not response.ok:
            sys.exit(f"FAILED  {method} {path}: HTTP {response.status_code} {response.text[:200]}")
        return response

    health = call("GET", "/api/health").json()
    print(f"ok  server is up. Examiner: {health['examiner']} ({health['model'] or 'no key'}), "
          f"speech: {health['speech']}, voice check: {'on' if health['voiceCheck'] else 'off'}")
    for page in ("/", "/student", "/teacher", "/lab"):
        call("GET", page)
    print("ok  all pages open")
    room = call("GET", "/api/class").json()
    topic = next(a["id"] for a in room["assignments"] if a["title"] == "Unit Step Function")
    viva = call("POST", "/api/vivas", assignmentId=topic, student="Site check").json()
    reply = call("POST", f"/api/vivas/{viva['id']}/answers", text=ANSWER, input="typed").json()
    print(f"ok  heard {reply['heard']} of {reply['ideas']} ideas, then asked: {reply['step'].get('text')}")
    while "result" not in reply:
        reply = call("POST", f"/api/vivas/{viva['id']}/answers", text="It jumps suddenly from zero to one.", input="typed").json()
    print(f"ok  the viva ended with {reply['result']['score']}/10")
    seen = call("GET", f"/api/assignments/{topic}/results").json()["vivas"][0]
    readers = {turn["reader"] for turn in seen["body"]["states"][0]["turns"]}
    problems = {turn["problem"] for turn in seen["body"]["states"][0]["turns"] if turn.get("problem")}
    print(f"ok  the teacher sees it. Answers were read by: {' and '.join(sorted(readers))}")
    for problem in problems:
        print(f"note  the AI did not answer, so the rules did: {problem}")


if __name__ == "__main__":
    main()
