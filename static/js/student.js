/* Student flow: pick assignment -> explain by voice -> answer an AI follow-up -> see result. */

const TEXT = {
  "en-IN": {
    eyebrow: "Student",
    startTitle: "Answer by speaking",
    startLead: "Explain each answer in your own words, in English or Hindi. Then answer one follow-up question about what you said.",
    name: "Your name",
    roll: "Roll number (optional)",
    language: "Answer language",
    assignment: "Assignment",
    start: "Start",
    needName: "Please enter your name.",
    noAssignments: "No assignments yet. Ask your teacher to create one.",
    noVoice: "Voice input works in Google Chrome (laptop or Android). Please open this page in Chrome.",
    questionOf: "Question {i} of {n}",
    followUpTitle: "Follow-up question",
    followUpHint: "This question is about what you just said. Answer it by speaking.",
    listen: "Listen",
    tapToSpeak: "Tap the mic and explain in your own words",
    listening: "Listening… tap again when you finish",
    doneHint: "Done? Continue, or record again.",
    transcriptPlaceholder: "Your words will appear here as you speak.",
    again: "Record again",
    continue: "Continue",
    nextQuestion: "Next question",
    submit: "Submit answers",
    typeInstead: "Mic not working? Type instead",
    typePlaceholder: "Type your answer here",
    empty: "Please say your answer first.",
    thinking: "Reading your answer…",
    checking: "Checking your understanding…",
    resultTitle: "Your result",
    finalNote: "The AI score is a guide. An idea you explained only after the follow-up counts half. Your teacher gives the final marks.",
    recovered: "after follow-up · half marks",
    namePlaceholder: "e.g. Neha Gupta",
    rollPlaceholder: "e.g. 23",
    another: "Do another assignment",
    clarity: { clear: "Clear", partial: "Partly clear", unclear: "Not clear yet" },
  },
  "hi-IN": {
    eyebrow: "छात्र",
    startTitle: "बोलकर जवाब दीजिए",
    startLead: "हर जवाब अपने शब्दों में समझाइए, हिंदी या अंग्रेज़ी में। फिर आपकी कही बात पर एक फॉलो-अप सवाल का जवाब दीजिए।",
    name: "आपका नाम",
    roll: "रोल नंबर (ज़रूरी नहीं)",
    language: "जवाब की भाषा",
    assignment: "असाइनमेंट",
    start: "शुरू करें",
    needName: "कृपया अपना नाम लिखें।",
    noAssignments: "अभी कोई असाइनमेंट नहीं है। अपने टीचर से बनाने को कहें।",
    noVoice: "वॉइस इनपुट Google Chrome (लैपटॉप या Android) में चलता है। कृपया यह पेज Chrome में खोलें।",
    questionOf: "सवाल {i} / {n}",
    followUpTitle: "फॉलो-अप सवाल",
    followUpHint: "यह सवाल आपकी अभी कही बात पर है। बोलकर जवाब दीजिए।",
    listen: "सुनिए",
    tapToSpeak: "माइक दबाइए और अपने शब्दों में समझाइए",
    listening: "सुन रहा हूँ… बोलना खत्म हो तो फिर दबाइए",
    doneHint: "हो गया? आगे बढ़िए, या दोबारा बोलिए।",
    transcriptPlaceholder: "आप जो बोलेंगे, वो यहाँ लिखा दिखेगा।",
    again: "दोबारा बोलिए",
    continue: "आगे बढ़िए",
    nextQuestion: "अगला सवाल",
    submit: "जवाब जमा करें",
    typeInstead: "माइक नहीं चल रहा? टाइप करें",
    typePlaceholder: "अपना जवाब यहाँ लिखें",
    empty: "पहले अपना जवाब बोलिए।",
    thinking: "आपका जवाब पढ़ रहा हूँ…",
    checking: "आपकी समझ जाँच रहा हूँ…",
    resultTitle: "आपका रिज़ल्ट",
    finalNote: "AI स्कोर सिर्फ़ मदद के लिए है। जो बात फॉलो-अप के बाद बताई, उसके आधे मार्क्स मिलते हैं। फ़ाइनल मार्क्स आपके टीचर देंगे।",
    recovered: "फॉलो-अप के बाद · आधे मार्क्स",
    namePlaceholder: "जैसे: नेहा गुप्ता",
    rollPlaceholder: "जैसे: 23",
    another: "दूसरा असाइनमेंट करें",
    clarity: { clear: "साफ़ समझ", partial: "थोड़ी समझ", unclear: "अभी साफ़ नहीं" },
  },
};

const state = {
  lang: "en-IN",
  name: "",
  roll: "",
  assignmentId: new URLSearchParams(location.search).get("a") || "",
  assignment: null,
  index: 0, // current question (0-based)
  answers: [], // one entry per question
  recorder: null,
};

const app = document.getElementById("app");

function t(key, vars = {}) {
  let value = TEXT[state.lang][key] ?? TEXT["en-IN"][key] ?? key;
  for (const [name, replacement] of Object.entries(vars)) value = value.replace(`{${name}}`, replacement);
  return value;
}

function show(...nodes) {
  app.replaceChildren(...nodes.filter(Boolean));
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function stopRecorder() {
  if (state.recorder) state.recorder.reset();
  state.recorder = null;
  Voice.stopSpeaking();
}

/* ---------- step 0: who are you, which assignment ---------- */

async function renderStart() {
  stopRecorder();
  let assignments = [];
  try {
    assignments = (await API.get("/api/assignments")).assignments;
  } catch (err) {
    toast(err.message, "bad");
  }

  const nameInput = h("input", { id: "name", maxlength: 80, autocomplete: "name", value: state.name, placeholder: t("namePlaceholder") });
  const rollInput = h("input", { id: "roll", maxlength: 40, value: state.roll, placeholder: t("rollPlaceholder") });
  const langSelect = h("select", { id: "lang" },
    h("option", { value: "en-IN", text: "English (India)" }),
    h("option", { value: "hi-IN", text: "हिंदी (Hindi)" }));
  langSelect.value = state.lang;
  const asgSelect = h("select", { id: "assignment" },
    assignments.map((a) => h("option", { value: a.id, text: a.subject ? `${a.title} · ${a.subject}` : a.title })));
  if (assignments.some((a) => a.id === state.assignmentId)) asgSelect.value = state.assignmentId;

  // Switching the answer language also switches this page's language.
  langSelect.addEventListener("change", () => {
    Object.assign(state, { lang: langSelect.value, name: nameInput.value, roll: rollInput.value, assignmentId: asgSelect.value });
    renderStart();
  });

  const form = h("form", { class: "card", novalidate: true },
    h("div", { class: "field" }, h("label", { for: "name", text: t("name") }), nameInput),
    h("div", { class: "grid-2 field" },
      h("div", {}, h("label", { for: "roll", text: t("roll") }), rollInput),
      h("div", {}, h("label", { for: "lang", text: t("language") }), langSelect)),
    h("div", { class: "field" }, h("label", { for: "assignment", text: t("assignment") }), asgSelect),
    h("div", { class: "actions" }, h("button", { class: "btn btn-primary btn-lg", type: "submit", text: t("start") })));

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    state.name = nameInput.value.trim();
    state.roll = rollInput.value.trim();
    state.assignmentId = asgSelect.value;
    if (!state.name) return toast(t("needName"), "warn");
    if (!state.assignmentId) return toast(t("noAssignments"), "warn");
    try {
      state.assignment = await API.get(`/api/assignments/${state.assignmentId}`);
    } catch (err) {
      return toast(err.message, "bad");
    }
    state.index = 0;
    state.answers = state.assignment.questions.map((_, i) => ({
      questionIndex: i, answer: "", answerSeconds: 0, followUp: "", followUpAnswer: "", followUpSeconds: 0,
    }));
    renderSpeakStep("main");
  });

  show(
    h("section", { class: "page-head" },
      h("p", { class: "eyebrow", text: t("eyebrow") }),
      h("h1", { text: t("startTitle") }),
      h("p", { class: "lead", text: t("startLead") })),
    Voice.supported() ? null : h("div", { class: "notice notice-warn", text: t("noVoice") }),
    assignments.length ? null : h("div", { class: "notice notice-warn", text: t("noAssignments") }),
    form
  );
}

/* ---------- progress bar: 2 steps per question (explain, follow-up) ---------- */

function progressBar(kind) {
  const total = state.assignment.questions.length * 2;
  const current = state.index * 2 + (kind === "main" ? 0 : 1);
  return h("div", { class: "progress", "aria-hidden": "true" },
    Array.from({ length: total }, (_, i) => h("span", { class: i < current ? "done" : i === current ? "now" : "" })));
}

/* ---------- steps 1 & 2: speak an answer (main question or follow-up) ---------- */

function renderSpeakStep(kind) {
  stopRecorder();
  const total = state.assignment.questions.length;
  const question = state.assignment.questions[state.index];
  const entry = state.answers[state.index];
  const prompt = kind === "main" ? question.text : entry.followUp;
  const isLastStep = kind === "followup" && state.index + 1 === total;

  const finalSpan = h("span");
  const interimSpan = h("span", { class: "interim" });
  const placeholder = h("span", { class: "placeholder", text: t("transcriptPlaceholder") });
  const transcript = h("div", { class: "transcript", "aria-live": "polite" }, placeholder, finalSpan, interimSpan);
  const timer = h("span", { class: "timer", text: "0:00" });
  const micButton = h("button", { class: "mic", type: "button", "aria-label": t("tapToSpeak") }, icon("mic"));
  const micHint = h("p", { class: "mic-hint", text: t("tapToSpeak") });
  const typeBox = h("textarea", { class: "type-box hidden", rows: 5, placeholder: t("typePlaceholder"), "aria-label": t("typePlaceholder") });
  const typeLink = h("button", { class: "link-btn", type: "button", text: t("typeInstead") });
  typeLink.addEventListener("click", () => {
    typeBox.classList.toggle("hidden");
    if (!typeBox.classList.contains("hidden")) typeBox.focus();
  });

  const recorder = Voice.createRecorder({
    lang: state.lang,
    onChange: (s) => {
      finalSpan.textContent = s.finalText ? `${s.finalText} ` : "";
      interimSpan.textContent = s.interimText;
      placeholder.hidden = Boolean(s.finalText || s.interimText);
      timer.textContent = formatSeconds(s.seconds);
      micButton.classList.toggle("listening", s.listening);
      micButton.replaceChildren(icon(s.listening ? "stop" : "mic"));
      micHint.textContent = s.listening ? t("listening") : s.finalText ? t("doneHint") : t("tapToSpeak");
      if (s.error) toast(s.error, "bad");
    },
  });
  state.recorder = recorder;
  micButton.addEventListener("click", () => (recorder.isListening() ? recorder.stop() : recorder.start()));

  const againButton = h("button", { class: "btn btn-ghost", type: "button" }, icon("retry"), t("again"));
  againButton.addEventListener("click", () => {
    recorder.reset();
    typeBox.value = "";
  });
  const nextLabel = kind === "main" ? t("continue") : isLastStep ? t("submit") : t("nextQuestion");
  const nextButton = h("button", { class: "btn btn-primary", type: "button", text: nextLabel });
  nextButton.addEventListener("click", async () => {
    nextButton.disabled = true; // no double submits
    try {
      recorder.stop();
      await recorder.waitUntilStopped();
      const said = recorder.text() || typeBox.value.trim();
      if (!said) return toast(t("empty"), "warn");
      if (kind === "main") {
        entry.answer = said;
        entry.answerSeconds = recorder.seconds();
        await askFollowUp(entry);
      } else {
        entry.followUpAnswer = said;
        entry.followUpSeconds = recorder.seconds();
        if (isLastStep) await submitAll();
        else {
          state.index += 1;
          renderSpeakStep("main");
        }
      }
    } finally {
      nextButton.disabled = false;
    }
  });

  const listenButton = h("button", { class: "btn btn-ghost btn-sm", type: "button" }, icon("speaker"), t("listen"));
  listenButton.addEventListener("click", () => Voice.speak(prompt, Voice.guessLang(prompt)));

  show(
    progressBar(kind),
    h("section", { class: `card question-card${kind === "followup" ? " follow" : ""}` },
      h("div", { class: "q-meta" },
        h("span", { class: "pill", text: kind === "main" ? t("questionOf", { i: state.index + 1, n: total }) : t("followUpTitle") }),
        listenButton),
      h("h2", { class: "q-text", text: prompt }),
      kind === "followup" ? h("p", { class: "muted small", text: t("followUpHint") }) : null),
    h("section", { class: "card recorder" },
      h("div", { class: "mic-wrap" }, micButton),
      micHint,
      timer,
      transcript,
      typeLink,
      typeBox,
      h("div", { class: "actions" }, againButton, nextButton))
  );
  if (kind === "followup") Voice.speak(prompt, Voice.guessLang(prompt)); // the examiner "asks" out loud
}

async function askFollowUp(entry) {
  busy(t("thinking"));
  try {
    const reply = await API.post("/api/followup", {
      assignmentId: state.assignment.id,
      questionIndex: state.index,
      answer: entry.answer,
      lang: state.lang,
    });
    entry.followUp = reply.followUp;
    busy(null);
    renderSpeakStep("followup");
  } catch (err) {
    busy(null);
    toast(err.message, "bad");
  }
}

async function submitAll() {
  busy(t("checking"));
  try {
    const submission = await API.post("/api/submissions", {
      assignmentId: state.assignment.id,
      studentName: state.name,
      roll: state.roll,
      lang: state.lang,
      answers: state.answers,
    });
    busy(null);
    renderResult(submission);
  } catch (err) {
    busy(null);
    toast(err.message, "bad");
  }
}

/* ---------- step 3: result ---------- */

function scoreRing(score) {
  return h("div", { class: "ring", style: `--p: ${Math.round(score * 10)}` },
    h("div", { class: "ring-inner" }, h("div", {}, h("strong", { text: String(score) }), h("br"), h("small", { text: "/ 10" }))));
}

function renderResult(submission) {
  stopRecorder();
  const total = state.assignment.questions.length;
  const cards = submission.answers.map((item) => {
    const question = state.assignment.questions[item.questionIndex];
    const titles = question.keyPoints.map(ideaTitle);
    const result = item.result;
    return h("section", { class: "card" },
      h("div", { class: "result-head" },
        h("span", { class: "pill", text: t("questionOf", { i: item.questionIndex + 1, n: total }) }),
        clarityBadge(result.clarity, t("clarity")),
        h("strong", { class: "score-small", text: `${result.score}/10` })),
      h("p", { class: "muted small", text: question.text }),
      h("p", { class: "feedback", text: result.feedback }),
      h("div", { class: "ideas" },
        result.coveredIdx.map((i) => {
          const hinted = (result.recoveredIdx || []).includes(i);
          return h("div", { class: hinted ? "idea hint" : "idea ok" }, icon("check"), titles[i],
            hinted ? h("span", { class: "tag", text: t("recovered") }) : null);
        }),
        result.missingIdx.map((i) => h("div", { class: "idea miss" }, icon("cross"), titles[i]))));
  });
  const again = h("button", { class: "btn btn-primary", type: "button", text: t("another") });
  again.addEventListener("click", renderStart);
  show(
    h("section", { class: "card result-hero" },
      scoreRing(submission.aiScore),
      h("div", {}, h("h1", { text: t("resultTitle") }), h("p", { class: "lead", text: t("finalNote") }))),
    ...cards,
    h("div", { class: "actions center" }, again)
  );
}

renderStart();
