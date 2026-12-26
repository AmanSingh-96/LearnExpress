/* The student's viva: say who you are, explain, answer the examiner's questions, see the result.
   The server decides every next step, so a reload continues where the student stopped. */

const TEXT = {
  "en-IN": {
    title: "Answer by speaking",
    lead: "Explain in your own words, in English, Hindi or Hinglish. The examiner listens and then asks about what you said.",
    name: "Your name", namePlaceholder: "e.g. Neha Gupta", roll: "Roll number", optional: "optional",
    language: "Speak in", english: "English / Hinglish", hindi: "हिंदी", choose: "Topic",
    start: "Start the viva", needName: "Please enter your name.",
    promise1: "Grammar and accent are never marked. Only the ideas count.",
    promise2: "You can check and fix the text before it is sent.",
    promise3: "Your recording is not saved. Only the text is.",
    promise3voice: "Your recording is not saved. Only the text is, and whether the voice stayed the same.",
    question: "Question", of: "of", followup: "Follow-up", listen: "Listen again",
    handsfree: "Hands-free", handsfreeHint: "Like a phone call: the examiner speaks, you answer, nothing to tap.",
    tap: "Tap and explain in your own words", tapMore: "Tap to add more", listening: "Listening", stopsItself: "It stops by itself when you finish.",
    finished: "Finished? Stopping…", writing: "Writing down what you said…", check: "Check the text, then send it.",
    sendingSoon: "Sending. Tap the text to change it.",
    yourAnswer: "Your answer", placeholder: "Your words appear here. You can also type.", send: "Send answer", again: "Start over",
    thinking: "The examiner is thinking…", heard: "{n} of {t} ideas heard so far", empty: "Say your answer first.",
    loud: "Too loud: hold the phone a little further away.", noisy: "It is noisy here. Move closer to the mic.", quiet: "Speak a little louder.",
    blocked: "The microphone is blocked. Allow it in the browser's address bar, or type your answer.",
    mic: "The microphone could not be opened. You can type your answer.", network: "Live captions need internet.",
    https: "The microphone needs a secure address (https). You can type your answer.",
    once: "Your words could not be written down. Please say it once more, or type it.",
    chrome: "Speaking needs Google Chrome. You can type your answer here.", kept: "The exact transcript didn't arrive, so the live text is kept. Please check it.",
    nothing: "I didn't hear anything. Try again, closer to the mic.",
    result: "Your result", you: "You said", full: "A full answer also says", rule: "Marks follow a fixed rule: every idea is an equal share, and an idea explained only after a question earns half. Your teacher gives the final marks.",
    clear: "Clear understanding", partial: "Partly clear", unclear: "Not clear yet",
    practise: "Practise again", another: "Another topic", teacher: "See what the teacher sees", later: "Save this page's address to see your final marks later.",
    final: "Final marks from your teacher", all: "You explained every idea. Now try saying the whole answer in under a minute.",
    gone: "This viva is no longer here.", none: "There are no topics yet.",
  },
  "hi-IN": {
    title: "बोलकर जवाब दीजिए",
    lead: "अपने शब्दों में समझाइए, हिंदी, अंग्रेज़ी या हिंग्लिश में। परीक्षक सुनता है और फिर आपकी ही बात पर सवाल पूछता है।",
    name: "आपका नाम", namePlaceholder: "जैसे: नेहा गुप्ता", roll: "रोल नंबर", optional: "ज़रूरी नहीं",
    language: "भाषा", english: "English / Hinglish", hindi: "हिंदी", choose: "विषय",
    start: "वाइवा शुरू करें", needName: "कृपया अपना नाम लिखें।",
    promise1: "व्याकरण और लहजे के नंबर नहीं कटते। सिर्फ़ समझ देखी जाती है।",
    promise2: "भेजने से पहले आप लिखा हुआ देख और ठीक कर सकते हैं।",
    promise3: "आपकी रिकॉर्डिंग सेव नहीं होती, सिर्फ़ लिखा हुआ सेव होता है।",
    promise3voice: "आपकी रिकॉर्डिंग सेव नहीं होती। सिर्फ़ लिखा हुआ, और आवाज़ एक जैसी रही या नहीं, सेव होता है।",
    question: "सवाल", of: "/", followup: "अगला सवाल", listen: "फिर से सुनिए",
    handsfree: "बिना छुए", handsfreeHint: "फ़ोन कॉल जैसा: परीक्षक बोलता है, आप जवाब देते हैं, कुछ दबाना नहीं है।",
    tap: "दबाइए और अपने शब्दों में समझाइए", tapMore: "और जोड़ने के लिए दबाइए", listening: "सुन रहा हूँ", stopsItself: "आपके रुकने पर अपने आप बंद हो जाएगा।",
    finished: "हो गया? रोक रहा हूँ…", writing: "आपने जो कहा, वो लिख रहा हूँ…", check: "लिखा हुआ देख लीजिए, फिर भेजिए।",
    sendingSoon: "भेज रहा हूँ। बदलना हो तो लिखे हुए पर दबाइए।",
    yourAnswer: "आपका जवाब", placeholder: "आपके शब्द यहाँ दिखेंगे। आप लिख भी सकते हैं।", send: "जवाब भेजिए", again: "फिर से बोलिए",
    thinking: "परीक्षक सोच रहा है…", heard: "अब तक {t} में से {n} बातें सुनीं", empty: "पहले अपना जवाब बोलिए।",
    loud: "आवाज़ बहुत तेज़ है, फ़ोन थोड़ा दूर रखिए।", noisy: "यहाँ शोर है। माइक के पास आकर बोलिए।", quiet: "थोड़ा तेज़ बोलिए।",
    blocked: "माइक बंद है। ब्राउज़र में माइक की अनुमति दीजिए, या जवाब लिख दीजिए।",
    mic: "माइक नहीं खुला। आप जवाब लिख सकते हैं।", network: "लाइव टेक्स्ट के लिए इंटरनेट चाहिए।",
    https: "माइक के लिए सुरक्षित पता (https) चाहिए। आप जवाब लिख सकते हैं।",
    once: "आपकी बात लिखी नहीं जा सकी। एक बार फिर बोलिए, या लिख दीजिए।",
    chrome: "बोलने के लिए Google Chrome चाहिए। आप यहाँ लिख भी सकते हैं।", kept: "सही टेक्स्ट नहीं आया, इसलिए लाइव टेक्स्ट रखा है। एक बार देख लीजिए।",
    nothing: "कुछ सुनाई नहीं दिया। माइक के पास आकर फिर बोलिए।",
    result: "आपका रिज़ल्ट", you: "आपने कहा", full: "पूरे जवाब में ये भी होता है", rule: "नंबर एक तय नियम से मिलते हैं: हर बात का बराबर हिस्सा, और जो बात सवाल पूछने के बाद बताई उसका आधा। फ़ाइनल नंबर आपके टीचर देंगे।",
    clear: "साफ़ समझ", partial: "थोड़ी समझ", unclear: "अभी साफ़ नहीं",
    practise: "फिर से अभ्यास", another: "दूसरा विषय", teacher: "देखिए टीचर को क्या दिखता है", later: "फ़ाइनल नंबर बाद में देखने के लिए इस पेज का पता रख लीजिए।",
    final: "टीचर के दिए फ़ाइनल नंबर", all: "आपने हर बात समझाई। अब पूरा जवाब एक मिनट में बोलकर देखिए।",
    gone: "यह वाइवा अब यहाँ नहीं है।", none: "अभी कोई विषय नहीं है।",
  },
};

const params = new URLSearchParams(location.search);
let serverListens = true; // send the sound to the server, if it can write down speech
const viva = { id: "", lang: remembered("lang") || "en-IN", title: "", subject: "", step: null, heard: null, recorder: null };
let handsfree = remembered("handsfree") === "on";
let health = null;
const app = $("#app");

function remembered(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(`le-${key}`);
    localStorage.setItem(`le-${key}`, value);
  } catch (_) { /* private window: nothing is remembered */ }
  return null;
}

function t(key, values = {}) {
  let text = TEXT[viva.lang][key] || TEXT["en-IN"][key];
  for (const [name, value] of Object.entries(values)) text = text.replace(`{${name}}`, value);
  return text;
}

function show(...nodes) {
  app.replaceChildren(...nodes.filter(Boolean));
  window.scrollTo(0, 0);
}

function quietDown() {
  if (viva.recorder) viva.recorder.cancel();
  viva.recorder = null;
  Speaker.stop();
}

/* ---------- 1. who are you ---------- */

async function renderStart() {
  quietDown();
  document.body.classList.remove("in-viva");
  document.documentElement.lang = viva.lang.slice(0, 2);
  const linked = params.get("a");
  let topics = [];
  try {
    if (linked) {
      const item = await API.get(`/api/open/${encodeURIComponent(linked)}`);
      topics = [{ id: item.id, title: item.title, subject: item.subject }];
    } else topics = (await API.get("/api/class")).assignments;
  } catch (error) {
    toast(error.message, "bad");
  }
  const name = h("input", { id: "name", maxlength: 80, autocomplete: "name", value: remembered("name") || "", placeholder: t("namePlaceholder") });
  const roll = h("input", { id: "roll", maxlength: 40, value: remembered("roll") || "" });
  const topic = h("select", { id: "topic" }, topics.map((a) => h("option", { value: a.id, text: a.subject ? `${a.title} (${a.subject})` : a.title })));
  const wanted = topics.find((a) => a.id === viva.assignmentId) || topics.find((a) => a.title === "Unit Step Function");
  if (wanted) topic.value = wanted.id;
  const language = h("div", { class: "segmented", role: "radiogroup", "aria-label": t("language") },
    // Offline, the Hindi model also understands Hinglish; the English one does not.
    (health && health.speech === "edge" ? [["en-IN", "English"], ["hi-IN", "हिंदी / Hinglish"]] : [["en-IN", t("english")], ["hi-IN", t("hindi")]]).map(([value, label]) => h("button", {
      type: "button", role: "radio", "aria-checked": String(viva.lang === value), text: label,
      onclick: () => {
        remembered("name", name.value);
        remembered("roll", roll.value);
        remembered("lang", value);
        Object.assign(viva, { lang: value, assignmentId: topic.value });
        renderStart();
      },
    })));
  const button = h("button", { class: "btn primary big wide", type: "submit" }, icon("mic"), t("start"));
  const form = h("form", { class: "sheet start-form", novalidate: true },
    h("label", { for: "name", text: t("name") }), name,
    h("label", { for: "roll" }, t("roll"), h("span", { class: "dim", text: ` ${t("optional")}` })), roll,
    h("span", { class: "label", text: t("language") }), language,
    linked && topics[0] ? null : [h("label", { for: "topic", text: t("choose") }), topics.length ? topic : h("p", { class: "dim", text: t("none") })],
    button);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!name.value.trim()) {
      name.focus();
      return toast(t("needName"), "warn");
    }
    remembered("name", name.value.trim());
    remembered("roll", roll.value.trim());
    viva.assignmentId = linked ? topics[0] && topics[0].id : topic.value;
    button.disabled = true;
    Speaker.say(" ", viva.lang); // phones allow speech only after a tap
    try {
      begin(await API.post("/api/vivas", { assignmentId: viva.assignmentId, student: name.value, roll: roll.value, lang: viva.lang }));
    } catch (error) {
      button.disabled = false;
      toast(error.message, "bad");
    }
  });
  show(h("div", { class: "start" },
    h("div", { class: "start-copy" },
      linked && topics[0] ? h("p", { class: "topic-tag", text: topics[0].subject || topics[0].title }) : null,
      h("h1", { text: linked && topics[0] ? topics[0].title : t("title") }),
      h("p", { class: "lead", text: t("lead") }),
      h("ul", { class: "promises" }, ["promise1", "promise2", health && health.voiceCheck ? "promise3voice" : "promise3"].map((key) => h("li", {}, icon("check"), h("span", { text: t(key) }))))),
    form));
}

function begin(reply) {
  Object.assign(viva, { id: reply.id, title: reply.title, subject: reply.subject, step: reply.step, heard: null, asked: [] });
  history.replaceState(null, "", `/student?v=${reply.id}`);
  renderViva();
}

/* ---------- 2. the viva: blackboard above, notebook below ---------- */

function renderViva() {
  quietDown();
  document.body.classList.add("in-viva");
  const step = viva.step;
  const isFollowup = step.kind === "followup";

  /* the board */
  const question = h("h1", { class: "chalk writing-on", text: step.text });
  const where = [step.questions > 1 ? `${t("question")} ${step.index + 1} ${t("of")} ${step.questions}` : "",
    isFollowup ? `${t("followup")} ${step.followup} ${t("of")} ${step.followups}` : (viva.subject || viva.title)].filter(Boolean).join(", ");
  const heard = h("div", { class: "heard", role: "status" });
  if (viva.heard) {
    heard.append(h("span", { class: "dots", "aria-hidden": "true" }, Array.from({ length: viva.heard.ideas }, (_, i) => h("i", { class: i < viva.heard.heard ? "on" : "" }))),
      h("span", { text: t("heard", { n: viva.heard.heard, t: viva.heard.ideas }) }));
  }
  const listen = h("button", { class: "btn chalky small", type: "button", onclick: () => Speaker.say(step.text, viva.lang) }, icon("speaker"), t("listen"));
  const toggle = h("button", { class: "switch", type: "button", role: "switch", "aria-checked": String(handsfree), title: t("handsfreeHint") }, h("i"), h("span", { text: t("handsfree") }));
  toggle.addEventListener("click", () => {
    handsfree = !handsfree;
    remembered("handsfree", handsfree ? "on" : "off");
    toggle.setAttribute("aria-checked", String(handsfree));
    if (handsfree) {
      toast(t("handsfreeHint"));
      listenNext();
    }
  });

  /* the notebook */
  let phase = "idle"; // idle, listening, writing, thinking
  let usedVoice = false;
  let edited = false;
  let before = "";
  let sendTimer = null;
  const numbers = [];
  const mic = h("button", { class: "mic", type: "button" });
  const ring = h("span", { class: "ring", "aria-hidden": "true" });
  const hint = h("p", { class: "hint", "aria-live": "polite" });
  const sub = h("p", { class: "dim small" });
  const wave = drawWave();
  const box = h("textarea", { class: "paper", rows: 5, placeholder: t("placeholder"), "aria-label": t("yourAnswer") });
  const send = h("button", { class: "btn primary", type: "button" }, t("send"), icon("send"));
  const over = h("button", { class: "btn quiet", type: "button" }, icon("retry"), t("again"));
  const join = (...parts) => parts.map((p) => (p || "").trim()).filter(Boolean).join(" ");

  function set(next, message, detail) {
    phase = next;
    mic.className = `mic ${next}`;
    mic.replaceChildren(ring, icon(next === "listening" ? "stop" : "mic"));
    mic.disabled = next === "writing" || next === "thinking";
    mic.setAttribute("aria-label", next === "listening" ? t("listening") : t("tap"));
    hint.textContent = message;
    sub.textContent = detail || "";
    box.readOnly = next !== "idle";
    send.disabled = next !== "idle" || !box.value.trim();
    over.hidden = !box.value.trim() || next !== "idle";
    if (next !== "listening") ring.style.setProperty("--quiet", 0);
  }

  function stay() {
    clearTimeout(sendTimer);
    sendTimer = null;
  }

  function idle() {
    set("idle", box.value.trim() ? t("check") : t("tap"), box.value.trim() ? t("tapMore") : "");
  }

  async function record() {
    if (phase !== "idle") return;
    stay();
    Speaker.stop();
    before = box.value.trim();
    usedVoice = true;
    const needAudio = Boolean(health && health.speech !== "browser" && serverListens);
    let warned = 0;
    const recorder = new Recorder(viva.lang, {
      caption: (text) => {
        box.value = join(before, text);
        box.scrollTop = box.scrollHeight;
      },
      level: (reading) => {
        wave.push(reading);
        const now = performance.now();
        if (now - warned < 1500 || !reading.speaking) return;
        const snr = reading.level - reading.floor;
        const advice = reading.clipped > 12 ? t("loud") : reading.level < -48 ? t("quiet") : reading.floor > -38 && snr < 9 ? t("noisy") : t("stopsItself");
        sub.textContent = advice;
        warned = now;
      },
      quiet: (share) => {
        ring.style.setProperty("--quiet", share.toFixed(2));
        hint.textContent = share > 0.15 ? t("finished") : t("listening");
        if (share > 0.15) sub.textContent = "";
      },
      problem: (kind) => {
        recorder.told = true; // one message is enough
        toast(t(kind), "bad");
      },
      stop: () => afterRecording(recorder, needAudio),
    }, { needAudio });
    viva.recorder = recorder;
    set("listening", t("listening"), t("stopsItself"));
    await recorder.start();
  }

  async function afterRecording(recorder, needAudio) {
    set("writing", t("writing"));
    wave.rest();
    await recorder.finished;
    let words = recorder.text;
    if (needAudio && recorder.heardSpeech) {
      try {
        const reply = await API.post(`/api/vivas/${viva.id}/audio`, { audio: recorder.wav() });
        if (reply.text.trim()) words = reply.text;
      } catch (error) {
        toast(words ? t("kept") : t("once"), "warn");
        recorder.told = true;
        if (!words) serverListens = !Recorder.captions; // a phone: next time its own captions listen
      }
    }
    if (viva.recorder !== recorder) return; // the page has moved on
    viva.recorder = null;
    numbers.push(recorder.numbers());
    box.value = join(before, words);
    idle();
    if (!words && !recorder.told) toast(t("nothing"), "warn");
    if (words && handsfree) {
      hint.textContent = t("sendingSoon");
      sendTimer = setTimeout(submit, 2500);
    }
  }

  async function submit() {
    stay();
    const text = box.value.trim();
    if (phase !== "idle") return;
    if (!text) return toast(t("empty"), "warn");
    set("thinking", t("thinking"));
    const total = (key) => numbers.reduce((sum, n) => sum + (n[key] || 0), 0);
    const speech = numbers.length ? {
      seconds: total("seconds"), talk: total("talk"), pauses: total("pauses"), longest: Math.max(...numbers.map((n) => n.longest || 0)),
      snr: numbers[numbers.length - 1].snr, clipped: Math.max(...numbers.map((n) => n.clipped || 0)),
    } : {};
    if (!numbers.some((n) => n.talk !== undefined)) delete speech.talk;
    try {
      const reply = await API.post(`/api/vivas/${viva.id}/answers`, { text, input: !usedVoice ? "typed" : edited ? "edited" : "voice", speech });
      viva.step = reply.step;
      viva.heard = { heard: reply.heard, ideas: reply.ideas };
      if (reply.step.kind === "question") viva.heard = null;
      if (reply.result) renderResult(reply.result);
      else renderViva();
    } catch (error) {
      toast(error.message, "bad");
      if (error.status === 409) return resume(viva.id);
      idle();
    }
  }

  mic.addEventListener("click", () => (phase === "listening" ? viva.recorder && viva.recorder.stop() : record()));
  send.addEventListener("click", submit);
  over.addEventListener("click", () => {
    stay();
    box.value = "";
    edited = usedVoice = false;
    numbers.length = 0;
    idle();
  });
  box.addEventListener("focus", stay);
  box.addEventListener("input", () => {
    edited = true;
    stay();
    idle();
  });

  show(h("div", { class: "viva" },
    h("section", { class: "board", "aria-label": t("question") },
      h("div", { class: "board-top" }, h("p", { class: "where", text: where }), toggle),
      question,
      h("div", { class: "board-foot" }, listen, heard)),
    h("section", { class: "notebook", "aria-label": t("yourAnswer") },
      h("div", { class: "mic-row" }, mic, h("div", { class: "mic-text" }, hint, sub)),
      wave.canvas,
      box,
      h("div", { class: "row end" }, over, send))));
  idle();
  const spoken = Speaker.say(step.text, viva.lang);
  /* Hands-free: as soon as the examiner has finished speaking, the student can. After a reload the
     browser keeps the microphone closed until the first tap. */
  function listenNext() {
    spoken.then(() => {
      const tapped = !navigator.userActivation || navigator.userActivation.hasBeenActive;
      if (handsfree && tapped && viva.step === step && phase === "idle" && !box.value.trim()) record();
    });
  }
  listenNext();
}

/* The student's voice as ink: height is loudness above the room's noise. */
function drawWave() {
  const canvas = h("canvas", { class: "wave", width: 720, height: 72, "aria-hidden": "true" });
  const ctx = canvas.getContext("2d");
  const bars = 72;
  let heights = new Array(bars).fill(0);
  let peak = 0;
  let frame = 0;
  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const gap = canvas.width / bars;
    heights.forEach((value, i) => {
      const tall = 4 + value * (canvas.height - 8);
      ctx.fillStyle = value > 0.02 ? "#2b4acb" : "#c5cfe6";
      ctx.beginPath();
      ctx.roundRect(i * gap + gap * 0.22, (canvas.height - tall) / 2, gap * 0.56, tall, gap * 0.28);
      ctx.fill();
    });
  }
  draw();
  return {
    canvas,
    push(reading) {
      peak = Math.max(peak, Math.min(1, Math.max(0, (reading.level + 52) / 44)) ** 1.6); // -52 dB is flat, -8 dB is full
      if (++frame % 3) return; // about 17 bars a second
      heights = [...heights.slice(1), peak];
      peak = 0;
      draw();
    },
    rest() {
      heights = heights.map(() => 0);
      draw();
    },
  };
}

/* ---------- 3. the result ---------- */

function renderResult(result) {
  quietDown();
  document.body.classList.remove("in-viva");
  viva.lang = result.lang;
  const missing = result.questions.some((q) => q.ideas.some((i) => i.share < 1));
  const final = result.final !== null && result.final !== undefined;
  const questions = result.questions.map((q, n) => h("section", { class: "sheet result-question" },
    result.questions.length > 1 ? h("h2", { text: `${t("question")} ${n + 1}: ${q.score}/10` }) : null,
    h("p", { class: "asked", text: q.text }),
    h("ul", { class: "ideas" }, q.ideas.map((idea) => h("li", { class: shareKind(idea.share) },
      h("span", { class: "sign", "aria-hidden": "true", text: SIGN[shareKind(idea.share)] }),
      h("div", {},
        h("strong", { text: idea.title }),
        idea.quote ? h("p", { class: "said" }, h("span", { class: "dim", text: `${t("you")}: ` }), h("q", { text: idea.quote })) : null,
        idea.share < 1 ? h("p", { class: "learn" }, h("span", { class: "dim", text: `${t("full")}: ` }), idea.example) : null)))),
    h("p", { class: "feedback", text: q.feedback })));
  const again = h("button", { class: "btn primary", type: "button" }, icon("retry"), t("practise"));
  again.addEventListener("click", async () => {
    again.disabled = true;
    try {
      begin(await API.post("/api/vivas", { assignmentId: result.assignmentId, student: result.student, roll: remembered("roll") || "", lang: result.lang }));
    } catch (error) {
      again.disabled = false;
      toast(error.message, "bad");
    }
  });
  show(h("div", { class: "result" },
    h("section", { class: "board score-board" },
      h("div", { class: "marks" }, h("strong", { text: String(final ? result.final : result.score) }), h("span", { text: "/10" })),
      h("div", {},
        h("p", { class: "where", text: result.title }),
        h("h1", { class: "chalk", text: final ? t("final") : t(result.level) }),
        h("p", { class: "board-note", text: final && result.note ? result.note : missing ? t("rule") : t("all") }))),
    ...questions,
    h("div", { class: "row wrap" }, again,
      h("a", { class: "btn quiet", id: "to-teacher", href: `/teacher?a=${result.assignmentId}`, hidden: true, text: t("teacher") }),
      h("a", { class: "btn quiet", href: "/student", text: t("another") })),
    h("p", { class: "dim small", text: t("later") })));
  // Only someone who owns this class (for example a visitor trying the app) may open the teacher's page.
  API.get("/api/class?peek=1").then((room) => {
    if (room && room.assignments.some((a) => a.id === result.assignmentId)) $("#to-teacher").hidden = false;
  }).catch(() => {});
}

/* ---------- start, or continue after a reload ---------- */

async function resume(id) {
  try {
    const reply = await API.get(`/api/vivas/${encodeURIComponent(id)}`);
    if (reply.step.kind === "done") return renderResult(reply.result);
    Object.assign(viva, { id: reply.id, title: reply.title, subject: reply.subject, lang: reply.lang, step: reply.step, heard: null });
    renderViva();
  } catch (_) {
    toast(t("gone"), "warn");
    history.replaceState(null, "", "/student");
    renderStart();
  }
}

(async () => {
  health = await getHealth();
  if (params.get("v")) resume(params.get("v"));
  else renderStart();
})();
