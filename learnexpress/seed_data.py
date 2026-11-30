"""Demo assignments loaded on first start, so a fresh install has something to try.

Key-point format (one key idea per entry):
    "Short title :: phrase one / phrase two / phrase three"
- The title (before ::) is what students see in follow-ups, so it never gives the answer away.
- The phrases (after ::) are different ways a student might say the idea.
  Demo mode matches these phrases; AI mode reads them as the marking guide.
- Hindi phrases are written the way Chrome's Hindi voice typing spells them.
"""

# Clearly-marked sample answers (tagged "sample" in the teacher view) so the
# class dashboard isn't empty on a fresh install. Graded by demo mode at startup.
SAMPLE_SUBMISSIONS = [
    {
        "assignmentTitle": "Unit Step Function",
        "studentName": "Riya Sharma",
        "roll": "S1",
        "lang": "en-IN",
        "answer": "The unit step function u of t is zero when t is less than zero and it becomes one when t is "
                  "greater than zero. At zero it suddenly jumps from zero to one. We use it to represent a "
                  "switch turning on in a circuit.",
        "followUpAnswer": "When we switch on a light, the voltage suddenly goes from zero to its full value. "
                          "That jump is exactly like a unit step.",
    },
    {
        "assignmentTitle": "Unit Step Function",
        "studentName": "Arjun Verma",
        "roll": "S2",
        "lang": "en-IN",
        "answer": "Unit step u of t is zero when t is less than zero and becomes one when t is greater than "
                  "zero. It is used to show a switch turning on.",
        "followUpAnswer": "At zero it is like, I am not sure, maybe it is half.",
    },
    {
        "assignmentTitle": "Unit Step Function",
        "studentName": "Pooja Yadav",
        "roll": "S3",
        "lang": "hi-IN",
        "answer": "यूनिट स्टेप फंक्शन में जब t शून्य से कम होता है तब u(t) शून्य होता है और t शून्य से ज़्यादा "
                  "होने पर एक हो जाता है। t शून्य पर अचानक जंप होता है।",
        "followUpAnswer": "इसका यूज़ सर्किट ऑन करने को दिखाने में होता है, जैसे स्विच ऑन किया तो वोल्टेज आ गया।",
    },
    {
        "assignmentTitle": "Unit Step Function",
        "studentName": "Kabir Mehta",
        "roll": "S4",
        "lang": "en-IN",
        "answer": "Unit step function is a very important function in signals and systems. It is used in many "
                  "places and it is a basic signal.",
        "followUpAnswer": "I think u of t is zero when t is negative.",
    },
]

SEED_ASSIGNMENTS = [
    {
        "title": "Unit Step Function",
        "subject": "Signals & Systems",
        "questions": [
            {
                "text": "What is the unit step function u(t)? Explain its value before and after t = 0, and where we use it.",
                "keyPoints": [
                    "Value for negative time :: zero when t is less than zero / zero when t is negative "
                    "/ zero before zero / u(t) is zero for negative time / t शून्य से कम / नेगेटिव टाइम पर शून्य",
                    "Value for positive time :: one when t is greater than zero / one when t is more than zero "
                    "/ one when t is positive / one after zero / u(t) is one for positive time "
                    "/ t शून्य से ज्यादा / पॉजिटिव टाइम पर एक",
                    "What happens at t = 0 :: sudden jump at zero / jumps suddenly from zero to one "
                    "/ changes instantly at zero / discontinuity at zero / अचानक जंप / अचानक बदलता",
                    "Where it is used :: represent a switch turning on / switching on a circuit "
                    "/ step response / test the response of a system / स्विच ऑन / सर्किट ऑन",
                ],
            }
        ],
    },
    {
        "title": "PN Junction Diode",
        "subject": "Electronic Devices",
        "questions": [
            {
                "text": "How does a PN junction diode work? Explain what happens in forward bias and in reverse bias.",
                "keyPoints": [
                    "Region at the junction :: depletion region forms at the junction / depletion layer "
                    "/ डिप्लीशन रीजन / डिप्लीशन लेयर",
                    "Forward bias :: forward bias current flows / forward bias diode conducts "
                    "/ फॉरवर्ड बायस करंट",
                    "Reverse bias :: reverse bias blocks current / reverse bias very small current "
                    "/ no current in reverse bias / रिवर्स बायस करंट नहीं",
                    "Main property and use :: current flows in only one direction / one way valve "
                    "/ used as rectifier / एक दिशा करंट / रेक्टिफायर",
                ],
            }
        ],
    },
    {
        "title": "TCP vs UDP",
        "subject": "Computer Networks",
        "questions": [
            {
                "text": "What is the difference between TCP and UDP? Give one real use of each.",
                "keyPoints": [
                    "How TCP connects :: TCP is connection oriented / TCP makes a connection first "
                    "/ three way handshake / टीसीपी कनेक्शन",
                    "TCP reliability :: TCP reliable delivery / TCP guarantees delivery "
                    "/ acknowledgement and retransmission / टीसीपी रिलायबल",
                    "How UDP connects :: UDP is connectionless / UDP has no connection "
                    "/ यूडीपी कनेक्शनलेस",
                    "UDP speed vs reliability :: UDP is faster / UDP low delay / UDP no guarantee "
                    "/ यूडीपी फास्ट",
                    "Real uses :: TCP for web browsing / TCP for email / UDP for video calls "
                    "/ UDP for online games / UDP for live streaming / वीडियो कॉल / ऑनलाइन गेम",
                ],
            }
        ],
    },
]
