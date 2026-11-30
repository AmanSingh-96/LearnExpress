/* Student flow: pick assignment -> explain by voice -> answer an AI follow-up -> see result
   and learn from the ideas you missed (practice mode: try again as often as you like). */

const TEXT = {
  "en-IN": {
    eyebrow: "Student",
    startTitle: "Answer by speaking",
    startLead: "Explain each answer in your own words, in English, Hindi or Hinglish. Then answer one follow-up question about what you said.",
    how1: "Speak for a minute or two. No 15-page writing.",
    how2: "The AI examiner asks one question about your own words.",
    how3: "See which ideas you explained, and learn the ones you missed.",
    name: "Your name",
    roll: "Roll number (optional)",
    language: "Answer language",
    languageHint: "Speaking Hinglish? Choose English.",
    assignment: "Assignment",
    start: "Start",
    needName: "Please enter your name.",
    noAssignments: "No assignments yet. Ask your teacher to create one.",
    noVoice: "Voice input works in Google Chrome (laptop or Android). Please open this page in Chrome.",
    steps: ["Explain", "Follow-up", "Result"],
    questionOf: "Question {i} of {n}",
    followUpTitle: "Follow-up question",
    followUpHint: "This question is about what you just said. Answer it by speaking.",
    listen: "Listen",
    tapToSpeak: "Tap the mic and explain in your own words",
    listening: "Listening… tap again when you finish",
    doneHint: "Done? Check the text, then continue.",
    answerLabel: "Your answer",
    answerPlaceholder: "Tap the mic and speak. Your words appear here, and you can fix any word before you continue.",
    listeningPlaceholder: "Keep speaking… if the words don't appear live, they appear when you stop.",
    transcribing: "Writing down exactly what you said…",
    aiTranscript: "Written by AI from your voice. You can edit it.",
    aiFailed: "The exact transcript didn't come back, so the live text is kept. Please check it.",
    again: "Record again",
    continue: "Continue",
    nextQuestion: "Next question",
    submit: "Submit answers",
    empty: "Please say your answer first.",
    thinking: "The AI examiner is reading your answer…",
    checking: "Checking your understanding…",
    resultTitle: "Your result",
    finalNote: "The AI score is a guide. An idea you explained only after the follow-up counts half. Your teacher gives the final marks.",
    recovered: "after the follow-up, half marks",
    learnTitle: "Learn from this",
    learnLead: "A complete answer also explains these ideas:",
    learnNone: "You explained every key idea. Try saying the whole answer again in under a minute.",
    practice: "Practise this again",
    namePlaceholder: "e.g. Neha Gupta",
    rollPlaceholder: "e.g. 23",
    another: "Do another assignment",
    clarity: { clear: "Clear", partial: "Partly clear", unclear: "Not clear yet" },
  },
  "hi-IN": {
    eyebrow: "छात्र",
    startTitle: "बोलकर जवाब दीजिए",
    startLead: "हर जवाब अपने शब्दों में समझाइए, हिंदी, अंग्रेज़ी या हिंग्लिश में। फिर आपकी कही बात पर एक फॉलो-अप सवाल का जवाब दीजिए।",
    how1: "एक-दो मिनट बोलिए। 15 पेज लिखने की ज़रूरत नहीं।",
    how2: "AI परीक्षक आपकी ही बात पर एक सवाल पूछता है।",
    how3: "देखिए कौन-सी बातें समझाईं, और जो छूटीं उन्हें सीखिए।",
    name: "आपका नाम",
    roll: "रोल नंबर (ज़रूरी नहीं)",
    language: "जवाब की भाषा",
    languageHint: "हिंग्लिश बोल रहे हैं? English चुनें।",
    assignment: "असाइनमेंट",
    start: "शुरू करें",
    needName: "कृपया अपना नाम लिखें।",
    noAssignments: "अभी कोई असाइनमेंट नहीं है। अपने टीचर से बनाने को कहें।",
    noVoice: "वॉइस इनपुट Google Chrome (लैपटॉप या Android) में चलता है। कृपया यह पेज Chrome में खोलें।",
    steps: ["समझाइए", "फॉलो-अप", "रिज़ल्ट"],
    questionOf: "सवाल {i} / {n}",
    followUpTitle: "फॉलो-अप सवाल",
    followUpHint: "यह सवाल आपकी अभी कही बात पर है। बोलकर जवाब दीजिए।",
    listen: "सुनिए",
    tapToSpeak: "माइक दबाइए और अपने शब्दों में समझाइए",
    listening: "सुन रहा हूँ… बोलना खत्म हो तो फिर दबाइए",
    doneHint: "हो गया? लिखा हुआ देख लीजिए, फिर आगे बढ़िए।",
    answerLabel: "आपका जवाब",
    answerPlaceholder: "माइक दबाकर बोलिए। आपके शब्द यहाँ दिखेंगे, और आगे बढ़ने से पहले आप कोई भी शब्द ठीक कर सकते हैं।",
    listeningPlaceholder: "बोलते रहिए… अगर शब्द तुरंत न दिखें, तो रुकने पर दिखेंगे।",
    transcribing: "आपने जो कहा, वो लिख रहा हूँ…",
    aiTranscript: "आपकी आवाज़ से AI ने लिखा है, आप बदल सकते हैं।",
    aiFailed: "AI से सही ट्रांसक्रिप्ट नहीं आया, इसलिए लाइव टेक्स्ट रखा है। कृपया एक बार जाँच लें।",
    again: "दोबारा बोलिए",
    continue: "आगे बढ़िए",
    nextQuestion: "अगला सवाल",
    submit: "जवाब जमा करें",
    empty: "पहले अपना जवाब बोलिए।",
    thinking: "AI परीक्षक आपका जवाब पढ़ रहा है…",
    checking: "आपकी समझ जाँच रहा हूँ…",
    resultTitle: "आपका रिज़ल्ट",
    finalNote: "AI स्कोर सिर्फ़ मदद के लिए है। जो बात फॉलो-अप के बाद बताई, उसके आधे मार्क्स मिलते हैं। फ़ाइनल मार्क्स आपके टीचर देंगे।",
    recovered: "फॉलो-अप के बाद, आधे मार्क्स",
    learnTitle: "इससे सीखिए",
    learnLead: "पूरे जवाब में ये बातें भी होनी चाहिए:",
    learnNone: "आपने सारी मुख्य बातें समझाईं। अब पूरा जवाब एक मिनट में दोबारा बोलकर देखिए।",
    practice: "इसे फिर से अभ्यास करें",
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
  aiTranscription: false, // the server can turn recordings into exact text
};

const app = document.getElementById("app");

function t(key, vars = {}) {
  let value = TEXT[state.lang][key] ?? TEXT["en-IN"][key] ?? key;
  if (typeof value !== "string") return value;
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

function freshAnswers() {
  return state.assignment.questions.map((_, i) => ({
    questionIndex: i, answer: "", answerSeconds: 0, answerInput: "voice",
    followUp: "", followUpAnswer: "", followUpSeconds: 0, followUpInput: "voice",
  }));
}

/* Live captions need Chrome's speech engine; with AI transcription any browser that records works. */
function canSpeak() {
  const liveCaptions = Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
  return liveCaptions || (Voice.supported() && state.aiTranscription);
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
    assignments.map((a) => h("option", { value: a.id, text: a.subject ? `${a.title} (${a.subject})` : a.title })));
  if (assignments.some((a) => a.id === state.assignmentId)) asgSelect.value = state.assignmentId;

  // Switching the answer language also switches this page's language.
  langSelect.addEventListener("change", () => {
    Object.assign(state, { lang: langSelect.value, name: nameInput.value, roll: rollInput.value, assignmentId: asgSelect.value });
    renderStart();
  });

  const form = h("form", { class: "card form-card", novalidate: true },
    h("div", { class: "field" }, h("label", { for: "name", text: t("name") }), nameInput),
    h("div", { class: "grid-2 field" },
      h("div", {}, h("label", { for: "roll", text: t("roll") }), rollInput),
      h("div", {}, h("label", { for: "lang", text: t("language") }), langSelect,
        h("p", { class: "hint", text: t("languageHint") }))),
    h("div", { class: "field" }, h("label", { for: "assignment", text: t("assignment") }), asgSelect),
    h("button", { class: "btn btn-primary btn-lg btn-block", type: "submit" }, icon("mic"), t("start")));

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
    state.answers = freshAnswers();
    renderSpeakStep("main");
  });

  const how = (n, text) => h("li", {}, h("span", { class: "how-num", text: String(n) }), h("span", { text }));
  show(
    h("section", { class: "start-grid" },
      h("div", { class: "start-copy" },
        h("p", { class: "eyebrow", text: t("eyebrow") }),
        h("h1", { class: "display", text: t("startTitle") }),
        h("p", { class: "lead", text: t("startLead") }),
        h("ol", { class: "how-list" }, how(1, t("how1")), how(2, t("how2")), how(3, t("how3")))),
      h("div", {},
        canSpeak() ? null : h("div", { class: "notice notice-warn", text: t("noVoice") }),
        assignments.length ? null : h("div", { class: "notice notice-warn", text: t("noAssignments") }),
        form))
  );
}

/* ---------- stepper: explain -> follow-up -> result ---------- */

function stepper(active) {
  const total = state.assignment.questions.length;
  const names = t("steps");
  return h("div", { class: "stepper-wrap" },
    total > 1 ? h("span", { class: "pill", text: t("questionOf", { i: state.index + 1, n: total }) }) : null,
    h("ol", { class: "stepper", "aria-label": "Progress" },
      names.map((name, i) => h("li", { class: i < active ? "done" : i === active ? "now" : "" },
        h("span", { class: "dot", text: i < active ? "✓" : String(i + 1) }), h("span", { text: name })))));
}

/* ---------- waveform: live loudness bars while the mic is on ---------- */

function waveform() {
  const canvas = h("canvas", { class: "wave", width: 640, height: 88, "aria-hidden": "true" });
  const ctx = canvas.getContext("2d");
  const bars = 48;
  let levels = new Array(bars).fill(0.06);
  function draw() {
    const { width, height } = canvas;
    ctx.clearRect(0, 0, width, height);
    const gradient = ctx.createLinearGradient(0, 0, width, 0);
    gradient.addColorStop(0, "#2b4acb"); // ink blue, like the student's pen
    gradient.addColorStop(1, "#5b78e6");
    ctx.fillStyle = gradient;
    const gap = width / bars;
    levels.forEach((level, i) => {
      const barHeight = Math.max(6, level * height);
      const x = i * gap + gap * 0.2;
      const y = (height - barHeight) / 2;
      const w = gap * 0.6;
      ctx.beginPath();
      if (ctx.roundRect) ctx.roundRect(x, y, w, barHeight, w / 2);
      else ctx.rect(x, y, w, barHeight);
      ctx.fill();
    });
  }
  draw();
  return {
    canvas,
    push(data) {
      // Mirror the voice band (low bins) across the bars so speech fills the whole wave.
      const usable = Math.max(8, Math.floor(data.length * 0.6));
      levels = levels.map((_, i) => {
        const fromCentre = Math.abs(i - bars / 2) / (bars / 2);
        const bin = Math.min(usable - 1, Math.floor(fromCentre * usable));
        return Math.min(1, (data[bin] / 255) * 1.25 + 0.04);
      });
      draw();
    },
    idle() {
      levels = levels.map(() => 0.06);
      draw();
    },
  };
}

/* ---------- steps 1 & 2: speak an answer (main question or follow-up) ---------- */

function renderSpeakStep(kind) {
  stopRecorder();
  const total = state.assignment.questions.length;
  const question = state.assignment.questions[state.index];
  const entry = state.answers[state.index];
  const prompt = kind === "main" ? question.text : entry.followUp;
  const isLastStep = kind === "followup" && state.index + 1 === total;

  let usedVoice = false; // the student recorded at least once
  let handEdited = false; // the student typed into the box
  let before = ""; // text already in the box when the current recording started
  let finishing = null; // the work after a recording ends (exact transcript)
  let working = false;
  let submitting = false;

  const join = (...parts) => parts.map((p) => (p || "").trim()).filter(Boolean).join(" ");
  const wave = waveform();
  const timer = h("span", { class: "timer", text: "0:00" });
  const micButton = h("button", { class: "mic", type: "button", "aria-label": t("tapToSpeak") }, icon("mic"));
  const micHint = h("p", { class: "mic-hint", text: t("tapToSpeak") });
  const box = h("textarea", { class: "answer-box", rows: 6, placeholder: t("answerPlaceholder"), "aria-label": t("answerLabel") });
  box.addEventListener("input", () => {
    handEdited = true;
  });
  const aiBadge = h("span", { class: "badge badge-brand hidden", text: t("aiTranscript") });
  const status = h("p", { class: "status-line hidden", role: "status" }, h("span", { class: "spinner small" }), h("span", { class: "status-text" }));
  const setStatus = (text) => {
    status.classList.toggle("hidden", !text);
    status.querySelector(".status-text").textContent = text || "";
  };
  const againButton = h("button", { class: "btn btn-ghost", type: "button" }, icon("retry"), t("again"));
  const nextLabel = kind === "main" ? t("continue") : isLastStep ? t("submit") : t("nextQuestion");
  const nextButton = h("button", { class: "btn btn-primary btn-lg", type: "button", text: nextLabel });

  const setWorking = (value) => {
    working = value;
    micButton.disabled = value;
    againButton.disabled = value;
    nextButton.disabled = value || submitting;
  };
  const restHint = () => (box.value.trim() ? t("doneHint") : t("tapToSpeak"));

  /* After every recording: keep the live words, then swap in the AI's exact transcript. */
  async function finishPiece(audioReady) {
    setWorking(true);
    try {
      await audioReady;
      await recorder.waitUntilStopped();
      box.value = join(before, recorder.text());
      if (state.aiTranscription && recorder.hasAudio()) {
        setStatus(t("transcribing"));
        try {
          const audio = await recorder.audioBase64();
          const reply = await API.post("/api/transcribe", { audio, lang: state.lang });
          if (reply && reply.text && reply.text.trim()) {
            box.value = join(before, reply.text);
            aiBadge.classList.remove("hidden");
          }
        } catch (err) {
          console.warn("AI transcription unavailable, keeping the live text:", err.message);
          toast(`${t("aiFailed")} (${err.message.slice(0, 220)})`, "warn");
        }
      }
    } finally {
      setStatus("");
      box.readOnly = false;
      box.placeholder = t("answerPlaceholder");
      micHint.textContent = restHint();
      setWorking(false);
    }
  }

  const recorder = Voice.createRecorder({
    lang: state.lang,
    record: state.aiTranscription, // audio is only needed when the AI can transcribe it
    onChange: (s) => {
      if (s.listening) {
        box.value = join(before, s.finalText, s.interimText);
        box.scrollTop = box.scrollHeight;
      }
      timer.textContent = formatSeconds(s.seconds);
      micButton.classList.toggle("listening", s.listening);
      micButton.replaceChildren(icon(s.listening ? "stop" : "mic"));
      micButton.setAttribute("aria-label", s.listening ? t("listening") : t("tapToSpeak"));
      if (s.listening) micHint.textContent = t("listening");
      else wave.idle();
      if (s.error) toast(s.error, "bad");
    },
    onLevel: (data) => wave.push(data),
    onStop: (audioReady) => {
      finishing = finishPiece(audioReady);
    },
  });
  state.recorder = recorder;

  micButton.addEventListener("click", async () => {
    if (working || submitting) return;
    if (recorder.isListening()) {
      recorder.stop(); // onStop starts finishPiece
      if (finishing) await finishing;
      return;
    }
    usedVoice = true;
    before = box.value.trim(); // tapping again adds to the answer
    box.readOnly = true;
    box.placeholder = t("listeningPlaceholder");
    await recorder.start();
  });

  againButton.addEventListener("click", () => {
    recorder.reset();
    Object.assign(box, { value: "", readOnly: false, placeholder: t("answerPlaceholder") });
    usedVoice = false;
    handEdited = false;
    before = "";
    aiBadge.classList.add("hidden");
    micHint.textContent = t("tapToSpeak");
    box.focus();
  });

  nextButton.addEventListener("click", async () => {
    if (submitting) return;
    submitting = true; // no double submits
    nextButton.disabled = true;
    try {
      if (recorder.isListening()) recorder.stop();
      if (finishing) await finishing;
      const said = box.value.trim();
      if (!said) {
        toast(t("empty"), "warn");
        return;
      }
      const input = !usedVoice ? "typed" : handEdited ? "edited" : "voice";
      if (kind === "main") {
        Object.assign(entry, { answer: said, answerSeconds: recorder.seconds(), answerInput: input });
        await askFollowUp(entry);
      } else {
        Object.assign(entry, { followUpAnswer: said, followUpSeconds: recorder.seconds(), followUpInput: input });
        if (isLastStep) await submitAll();
        else {
          state.index += 1;
          renderSpeakStep("main");
        }
      }
    } finally {
      submitting = false;
      nextButton.disabled = working;
    }
  });

  const listenButton = h("button", { class: "btn btn-ghost btn-sm", type: "button" }, icon("speaker"), t("listen"));
  listenButton.addEventListener("click", () => Voice.speak(prompt, Voice.guessLang(prompt)));

  show(
    stepper(kind === "main" ? 0 : 1),
    h("section", { class: `card question-card${kind === "followup" ? " follow" : ""}` },
      h("div", { class: "q-meta" },
        h("span", { class: "pill", text: kind === "main" ? (state.assignment.subject || state.assignment.title) : t("followUpTitle") }),
        listenButton),
      h("h2", { class: "q-text", text: prompt }),
      kind === "followup" ? h("p", { class: "muted small", text: t("followUpHint") }) : null),
    h("section", { class: "card recorder" },
      h("div", { class: "mic-row" },
        h("div", { class: "mic-wrap" }, micButton),
        h("div", { class: "mic-copy" }, micHint, timer)),
      wave.canvas,
      h("div", { class: "label-row" }, h("label", { text: t("answerLabel") }), aiBadge),
      box,
      status,
      h("div", { class: "actions" }, againButton, nextButton))
  );
  if (kind === "followup") Voice.speak(prompt, Voice.guessLang(prompt)); // the examiner asks out loud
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

/* ---------- step 3: result, then learn ---------- */

function scoreRing(score) {
  return h("div", { class: "ring", style: `--p: ${Math.round(score * 10)}` },
    h("div", { class: "ring-inner" }, h("div", {}, h("strong", { text: String(score) }), h("br"), h("small", { text: "/ 10" }))));
}

/* A teacher's example wording for one idea, in the student's script when there is one. */
function examplePhrase(keyPoint) {
  const body = keyPoint.includes("::") ? keyPoint.split("::")[1] : keyPoint;
  const phrases = body.split("/").map((p) => p.trim()).filter(Boolean);
  const devanagari = (p) => /[ऀ-ॿ]/.test(p);
  const wantHindi = state.lang === "hi-IN";
  return phrases.find((p) => devanagari(p) === wantHindi) || phrases[0] || "";
}

function renderResult(submission) {
  stopRecorder();
  const total = state.assignment.questions.length;
  const learnItems = [];
  const cards = submission.answers.map((item) => {
    const question = state.assignment.questions[item.questionIndex];
    const titles = question.keyPoints.map(ideaTitle);
    const result = item.result;
    const hinted = result.recoveredIdx || [];
    [...result.missingIdx, ...hinted].forEach((i) => learnItems.push({
      title: titles[i], example: examplePhrase(question.keyPoints[i]), question: item.questionIndex + 1,
    }));
    return h("section", { class: "card result-card" },
      h("div", { class: "result-head" },
        total > 1 ? h("span", { class: "pill", text: t("questionOf", { i: item.questionIndex + 1, n: total }) }) : null,
        clarityBadge(result.clarity, t("clarity")),
        h("strong", { class: "score-small", text: `${result.score}/10` })),
      h("p", { class: "muted small", text: question.text }),
      h("p", { class: "feedback", text: result.feedback }),
      h("div", { class: "ideas" },
        result.coveredIdx.map((i) => h("div", { class: hinted.includes(i) ? "idea hint" : "idea ok" }, icon("check"), titles[i],
          hinted.includes(i) ? h("span", { class: "tag", text: t("recovered") }) : null)),
        result.missingIdx.map((i) => h("div", { class: "idea miss" }, icon("cross"), titles[i]))));
  });

  const learn = h("section", { class: "card learn-card" },
    h("div", { class: "learn-head" }, h("span", { class: "learn-icon", "aria-hidden": "true", text: "💡" }), h("h2", { text: t("learnTitle") })),
    learnItems.length
      ? [h("p", { class: "muted", text: t("learnLead") }),
        h("ul", { class: "learn-list" }, learnItems.map((item) => h("li", {},
          h("strong", { text: item.title }),
          item.example ? h("span", { class: "example", text: `“${item.example}”` }) : null)))]
      : h("p", { class: "muted", text: t("learnNone") }));

  const practice = h("button", { class: "btn btn-primary", type: "button" }, icon("retry"), t("practice"));
  practice.addEventListener("click", () => {
    state.index = 0;
    state.answers = freshAnswers();
    renderSpeakStep("main");
  });
  const again = h("button", { class: "btn btn-ghost", type: "button", text: t("another") });
  again.addEventListener("click", renderStart);

  show(
    stepper(2),
    h("section", { class: "card result-hero" },
      scoreRing(submission.aiScore),
      h("div", {},
        h("p", { class: "eyebrow", text: state.assignment.title }),
        h("h1", { text: t("resultTitle") }),
        clarityBadge(clarityForScore(submission.aiScore), t("clarity")),
        h("p", { class: "lead small-lead", text: t("finalNote") }))),
    ...cards,
    learn,
    h("div", { class: "actions center" }, again, practice)
  );
}

/* ---------- start ---------- */

(async () => {
  const health = await getHealth();
  state.aiTranscription = Boolean(health && health.transcription === "ai");
  renderStart();
})();
