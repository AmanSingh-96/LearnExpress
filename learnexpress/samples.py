"""The practice class every new visitor gets: four assignments and a made-up class of students.

The students and their answers are invented and marked "sample" in the app. The follow-up
questions and the readings of the first assignment were written by hand to show what the AI
examiner does; beliefs, marks and flags are computed by the real code when the app starts.
"""
from . import evidence, examiner, marking, speech

E, P, W, A = "explained", "partial", "wrong", "absent"

PN_DIODE = {
    "title": "PN Junction Diode", "subject": "Electronic Devices", "followups": 2,
    "questions": [{
        "text": "How does a PN junction diode work? Explain what happens in forward bias and in reverse bias.",
        "co": "CO2",
        "ideas": [
            {"title": "Region at the junction",
             "say": ["depletion region forms at the junction", "depletion layer with no free charge carriers",
                     "डिप्लीशन रीजन बनता है"],
             "mistakes": ["depletion region is full of free electrons"]},
            {"title": "Forward bias",
             "say": ["in forward bias current flows", "forward bias diode conducts",
                     "forward bias makes the depletion region narrow", "फॉरवर्ड बायस में करंट बहता है"],
             "mistakes": ["forward bias blocks current", "no current in forward bias"]},
            {"title": "Reverse bias",
             "say": ["in reverse bias almost no current flows", "reverse bias blocks current",
                     "reverse bias makes the depletion region wider", "रिवर्स बायस में करंट नहीं बहता"],
             "mistakes": ["reverse bias current flows easily", "diode conducts in reverse bias"]},
            {"title": "Main property and use",
             "say": ["current flows in only one direction", "one way valve for current", "used as a rectifier",
                     "changes AC to DC", "एक ही दिशा में करंट"],
             "mistakes": ["current flows in both directions"]},
        ]}]}

UNIT_STEP = {
    "title": "Unit Step Function", "subject": "Signals & Systems", "followups": 2,
    "questions": [{
        "text": "What is the unit step function u(t)? Explain its value before and after t = 0, and where we use it.",
        "co": "CO1",
        "ideas": [
            {"title": "Value for negative time",
             "say": ["u(t) is zero when t is less than zero", "zero for negative time", "zero before t equals zero",
                     "t शून्य से कम होने पर शून्य"],
             "mistakes": ["one when t is less than zero", "one for negative time"]},
            {"title": "Value for positive time",
             "say": ["one when t is greater than zero", "one for positive time", "one after t equals zero",
                     "t शून्य से ज़्यादा होने पर एक"],
             "mistakes": ["zero when t is greater than zero", "zero for positive time",
                          "keeps increasing with time"]},
            {"title": "What happens at t = 0",
             "say": ["sudden jump from zero to one at t equals zero", "changes instantly at zero",
                     "discontinuity at zero", "शून्य पर अचानक जंप"],
             "mistakes": ["changes slowly from zero to one", "rises gradually"]},
            {"title": "Where it is used",
             "say": ["represents a switch turning on", "switching a circuit on", "to test the response of a system",
                     "step response", "स्विच ऑन"],
             "mistakes": []},
        ]}]}

TCP_UDP = {
    "title": "TCP vs UDP", "subject": "Computer Networks", "followups": 2,
    "questions": [{
        "text": "What is the difference between TCP and UDP? Give one real use of each.",
        "co": "CO3",
        "ideas": [
            {"title": "How TCP connects",
             "say": ["TCP is connection oriented", "TCP makes a connection first", "three way handshake"],
             "mistakes": ["TCP is connectionless"]},
            {"title": "TCP reliability",
             "say": ["TCP guarantees delivery", "TCP is reliable", "lost packets are sent again",
                     "acknowledgement and retransmission"],
             "mistakes": ["TCP does not guarantee delivery"]},
            {"title": "How UDP sends",
             "say": ["UDP is connectionless", "UDP sends without making a connection", "no handshake in UDP"],
             "mistakes": ["UDP is connection oriented", "UDP does a three way handshake"]},
            {"title": "Real uses",
             "say": ["TCP for web browsing", "TCP for email", "UDP for video calls", "UDP for online games",
                     "UDP for live streaming"],
             "mistakes": ["UDP for email", "TCP for live video calls"]},
        ]}]}

BINARY_SEARCH = {
    "title": "Binary Search", "subject": "Data Structures", "followups": 2,
    "questions": [{
        "text": "How does binary search work, and why is it faster than checking every element?",
        "co": "CO4",
        "ideas": [
            {"title": "What the data must be",
             "say": ["works only on a sorted list", "the array must be sorted first", "सॉर्टेड ऐरे चाहिए"],
             "mistakes": ["works on unsorted data"]},
            {"title": "Which element is checked",
             "say": ["compare the target with the middle element", "check the middle element first",
                     "बीच वाले एलिमेंट से कंपेयर"],
             "mistakes": ["start from the first element and check one by one"]},
            {"title": "What is thrown away",
             "say": ["ignore half of the list each time", "search space becomes half every step",
                     "go left if the target is smaller and right if it is larger", "हर बार आधा हिस्सा छोड़ देते हैं"],
             "mistakes": ["remove one element each time"]},
            {"title": "How fast it is",
             "say": ["time complexity is log n", "takes log n steps", "about ten steps for a thousand elements"],
             "mistakes": ["time complexity is n", "time complexity is n squared"]},
        ]}]}

# One student: name, roll, language, minutes ago, voice likeness, answers. An answer is
# (question asked, idea asked about, what the student said, seconds, [(idea, status, exact words), ...]).
_CLASS = [
    ("Riya Sharma", "21", "en-IN", 320, 0.81, [
        (None, None, "When we join P type and N type, a depletion region forms at the junction with no free carriers. "
         "In forward bias this region becomes thin and current starts flowing. In reverse bias it becomes wider, so "
         "almost no current flows. That is why a diode is like a one way valve and we use it in rectifiers.", 41,
         [(0, E, "a depletion region forms at the junction with no free carriers"),
          (1, E, "In forward bias this region becomes thin and current starts flowing"),
          (2, E, "In reverse bias it becomes wider, so almost no current flows"),
          (3, E, "a diode is like a one way valve and we use it in rectifiers")]),
        ("You said it becomes wider in reverse bias. Why does that stop the current?", 2,
         "Because the battery pulls the electrons and holes away from the junction, so there are fewer carriers near it "
         "and they cannot cross.", 14, [(2, E, "the battery pulls the electrons and holes away from the junction")])]),
    ("Arjun Verma", "4", "en-IN", 305, 0.77, [
        (None, None, "P aur N ko jodte hain to junction pe depletion region ban jata hai. Forward bias mein ye patla ho "
         "jata hai aur current flow karta hai. Diode current ko ek hi direction mein jane deta hai, isliye rectifier "
         "mein use hota hai.", 33,
         [(0, E, "junction pe depletion region ban jata hai"), (1, E, "Forward bias mein ye patla ho jata hai aur current flow karta hai"),
          (3, E, "current ko ek hi direction mein jane deta hai, isliye rectifier mein use hota hai")]),
        ("Aapne forward bias bataya. Battery ulti laga dein to depletion region ka kya hoga?", 2,
         "Tab wo chauda ho jayega, isliye current almost zero ho jayega.", 9,
         [(2, E, "wo chauda ho jayega, isliye current almost zero ho jayega")])]),
    ("Pooja Yadav", "17", "hi-IN", 290, 0.74, [
        (None, None, "पी और एन के जंक्शन पर डिप्लीशन रीजन बनता है। फॉरवर्ड बायस में करंट बहता है और रिवर्स बायस में करंट "
         "नहीं बहता। इसका इस्तेमाल पावर सप्लाई में होता है।", 27,
         [(0, E, "जंक्शन पर डिप्लीशन रीजन बनता है"), (1, E, "फॉरवर्ड बायस में करंट बहता है"),
          (2, E, "रिवर्स बायस में करंट नहीं बहता"), (3, P, "इसका इस्तेमाल पावर सप्लाई में होता है")]),
        ("आपने पावर सप्लाई कहा। वहाँ डायोड का कौन सा गुण काम आता है?", 3,
         "वो करंट को सिर्फ एक दिशा में जाने देता है, इसलिए AC को DC बनाने में काम आता है।", 12,
         [(3, E, "करंट को सिर्फ एक दिशा में जाने देता है, इसलिए AC को DC बनाने में काम आता है")])]),
    ("Kabir Mehta", "11", "en-IN", 271, 0.79, [
        (None, None, "A PN junction diode is a two terminal semiconductor device in which a depletion region devoid of "
         "mobile charge carriers is formed at the metallurgical junction. Under forward bias the barrier potential is "
         "reduced and the diode conducts, whereas under reverse bias the barrier potential increases and only a "
         "negligible saturation current flows. Hence it permits current in one direction and finds application in "
         "rectifiers.", 29,
         [(0, E, "a depletion region devoid of mobile charge carriers is formed at the metallurgical junction"),
          (1, E, "Under forward bias the barrier potential is reduced and the diode conducts"),
          (2, E, "under reverse bias the barrier potential increases and only a negligible saturation current flows"),
          (3, E, "it permits current in one direction and finds application in rectifiers")]),
        ("You said the barrier potential is reduced in forward bias. What does that change for the electrons?", 1,
         "It is reduced so... the potential is reduced. I don't remember after that.", 16, []),
        ("You said a small saturation current still flows in reverse bias. Where does it come from?", 2,
         "It is the saturation current... it is just there. I am not sure.", 11, [])]),
    ("Sneha Gupta", "26", "en-IN", 262, 0.18, [
        (None, None, "PN junction diode is a two terminal semiconductor device in which a depletion region devoid of "
         "mobile charge carriers is formed at the junction. Under forward bias the barrier potential is reduced and "
         "the diode conducts, whereas under reverse bias the barrier potential increases and only a negligible "
         "saturation current flows. Hence it permits current in one direction and finds application in rectifiers.", 27,
         [(0, E, "a depletion region devoid of mobile charge carriers is formed at the junction"),
          (1, E, "Under forward bias the barrier potential is reduced and the diode conducts"),
          (2, E, "under reverse bias the barrier potential increases and only a negligible saturation current flows"),
          (3, E, "it permits current in one direction and finds application in rectifiers")]),
        ("You said only a negligible current flows in reverse bias. What would you see if you put a bulb in series?", 2,
         "The bulb will not glow, because the diode is blocking the current in that direction.", 9,
         [(2, E, "The bulb will not glow, because the diode is blocking the current in that direction")])]),
    ("Imran Khan", "9", "en-IN", 240, 0.83, [
        (None, None, "Diode mein do side hoti hain, P aur N. Reverse bias mein diode conduct karta hai aur current flow "
         "hota hai, forward bias mein wo current ko rok deta hai. Isko rectifier mein lagate hain.", 24,
         [(1, W, "forward bias mein wo current ko rok deta hai"), (2, W, "Reverse bias mein diode conduct karta hai aur current flow hota hai"),
          (3, P, "Isko rectifier mein lagate hain")]),
        ("Battery ka positive P side pe lagao to kaun sa bias hua, aur tab kya hoga?", 1,
         "Wo reverse bias hoga, aur current chalega.", 8, [(1, W, "Wo reverse bias hoga, aur current chalega")])]),
    ("Divya Nair", "7", "en-IN", 198, 0.72, [
        (None, None, "In the middle there is a depletion layer, where the charges have already combined. If you connect it "
         "in forward bias it conducts, and in reverse bias it does not let the current pass.", 17,
         [(0, E, "there is a depletion layer, where the charges have already combined"),
          (1, E, "in forward bias it conducts"), (2, E, "in reverse bias it does not let the current pass")]),
        ("So in which circuit would you need a part that does this, and for what?", 3,
         "In a charger, because the supply is AC and the diode lets only one side through, so we get DC.", 11,
         [(3, E, "the diode lets only one side through, so we get DC")])]),
    ("Rahul Singh", "19", "hi-IN", 175, 0.70, [
        (None, None, "डायोड एक इलेक्ट्रॉनिक कंपोनेंट है जो सेमीकंडक्टर से बनता है। यह बहुत सारे सर्किट में लगता है।", 14, []),
        ("बैटरी का पॉजिटिव P साइड पर लगाएँ तो डायोड में क्या होगा?", 1, "तब करंट चलेगा, क्योंकि वो फॉरवर्ड बायस है।", 7,
         [(1, E, "करंट चलेगा, क्योंकि वो फॉरवर्ड बायस है")]),
        ("और बैटरी उल्टी कर दें तो?", 2, "पता नहीं, शायद और ज़्यादा करंट चलेगा।", 8, [(2, W, "और ज़्यादा करंट चलेगा")])]),
    ("Meera Joshi", "14", "en-IN", 150, None, [
        (None, None, "PN junction, depletion region, forward bias, reverse bias, barrier potential, current, one direction, "
         "rectifier, half wave, full wave.", 12, []),
        ("You named forward bias. What happens to the current then?", 1, "The current flows through the diode.", 5,
         [(1, E, "The current flows through the diode")]),
        ("And what does reverse bias do to the region at the junction?", 2, "It becomes bigger, so current stops.", 6,
         [(2, E, "It becomes bigger, so current stops")])]),
]


def _viva(assignment, student):
    name, roll, lang, minutes_ago, likeness, answers = student
    question = assignment["questions"][0]
    state = examiner.new_state(question)
    for asked, idea, said, seconds, found in answers:
        readings = [examiner._reading(A) for _ in question["ideas"]]
        for i, status, words in found:
            place = evidence.locate(words, said)
            readings[i] = examiner._reading(status, said, *place[:2])
        if idea is not None:
            state["asked"].append(idea)
        examiner.add_turn(state, {"question": asked or question["text"], "idea": idea, "answer": said, "reader": "ai",
                                  "input": "voice", "speech": {"seconds": seconds}}, readings)
    result = {**examiner.finish(question, state, lang), "reader": "ai"}
    voice = None if likeness is None else {"likeness": likeness, "same": likeness >= speech.SAME_VOICE}
    return {"student": name, "roll": roll, "lang": lang, "done": 1, "sample": 1, "minutesAgo": minutes_ago,
            "score": marking.round_marks(result["score"]),
            "body": {"index": 0, "states": [state], "results": [result], "voice": voice}}


_content = None


def content():
    """[(assignment, vivas)] for a new practice class. Computed once."""
    global _content
    if _content is None:
        _content = [(PN_DIODE, [_viva(PN_DIODE, s) for s in _CLASS]), (UNIT_STEP, []), (TCP_UDP, []), (BINARY_SEARCH, [])]
    return _content
