/* The "How it works" page: a live scope for the speech detector, a playground for the Bayes
   examiner (the same numbers as learnexpress/belief.py), and the benchmark tables. */

/* ---------- the scope ---------- */

const scope = { stop: null, analyser: null, rows: [], sound: [], frames: 0 };
const START_ABOVE = 8; // dB, as in audio_core/vad.c
const COLUMNS = 250; // of the spectrogram: ten seconds
const picture = Object.assign(document.createElement("canvas"), { width: COLUMNS, height: 256 });

$("#listen").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  if (scope.stop) {
    scope.stop();
    scope.stop = scope.analyser = null;
    button.textContent = "Start the microphone";
    return;
  }
  if (!Mic.possible) return toast("This browser can't open the microphone here. Try Google Chrome.", "warn");
  button.disabled = true;
  for (const canvas of document.querySelectorAll(".scope canvas")) { // one canvas pixel per screen pixel
    canvas.width = canvas.clientWidth * devicePixelRatio;
    canvas.height = canvas.clientHeight * devicePixelRatio;
  }
  picture.width = COLUMNS; // also clears it
  try {
    scope.rows = [];
    scope.sound = [];
    scope.stop = await Mic.open(onFrame, { raw: true });
    const analyser = scope.stop.context.createAnalyser();
    analyser.fftSize = 512;
    analyser.smoothingTimeConstant = 0;
    analyser.minDecibels = -95;
    analyser.maxDecibels = -25;
    scope.stop.source.connect(analyser);
    scope.analyser = analyser;
    button.textContent = "Stop";
    timing();
    requestAnimationFrame(draw);
  } catch (error) {
    toast(error.name === "NotAllowedError" ? "The microphone is blocked. Allow it in the address bar." : "The microphone could not be opened.", "bad");
  }
  button.disabled = false;
});

function onFrame(frame, reading) {
  if (!scope.rows.length && reading.level <= -100) return; // pure zeros: the microphone is still starting
  scope.rows.push(reading);
  scope.sound.push(frame);
  if (scope.rows.length > 500) { // ten seconds
    scope.rows.shift();
    scope.sound.shift();
  }
  $("#save").hidden = false;
  scope.frames += 1;
  if (scope.analyser && scope.frames % 2) drawSpectrum();
}

/* The recording as a file. For the first ten seconds after "Start", the Python model
   (python audio_core/golden.py me.wav) finds exactly the same speech in it as this page did. */
$("#save").addEventListener("click", () => h("a", { href: `data:audio/wav;base64,${toWav(scope.sound)}`, download: "me.wav" }).click());

/* Time 20,000 detector runs on their own, away from the live audio. */
async function timing() {
  const bytes = await (await fetch("/wasm/vad.wasm")).arrayBuffer();
  const vad = (await WebAssembly.instantiate(bytes, {})).instance.exports;
  vad.vad_reset();
  new Int16Array(vad.memory.buffer, vad.vad_buffer(), 320).forEach((_, i, a) => { a[i] = 6000 * Math.sin(i / 4) + 900 * Math.sin(i * 1.7); });
  for (let i = 0; i < 2000; i++) vad.vad_step(); // warm up
  const began = performance.now();
  for (let i = 0; i < 20000; i++) vad.vad_step();
  const micros = ((performance.now() - began) / 20000) * 1000;
  $("#r-time").textContent = `${micros < 1 ? micros.toFixed(2) : micros.toFixed(1)} µs`;
  $("#r-size").textContent = `${bytes.byteLength.toLocaleString("en-IN")} bytes`;
}

function draw() {
  if (!scope.stop) return;
  requestAnimationFrame(draw);
  const canvas = $("#levels");
  const ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  const x = (i) => width - (scope.rows.length - i) * (width / 500);
  const y = (db) => height - 8 - ((db + 80) / 80) * (height - 16);
  ctx.clearRect(0, 0, width, height);
  ctx.font = `${12 * devicePixelRatio}px sans-serif`;
  for (const db of [-60, -40, -20]) {
    ctx.fillStyle = "rgba(169, 192, 180, 0.7)";
    ctx.fillText(`${db} dB`, 6, y(db) - 4);
    ctx.fillStyle = "rgba(169, 192, 180, 0.18)";
    ctx.fillRect(0, y(db), width, 1);
  }
  ctx.fillStyle = "rgba(120, 200, 150, 0.22)";
  scope.rows.forEach((r, i) => r.speaking && ctx.fillRect(x(i), 0, width / 500 + 0.6, height));
  const line = (value, colour, thick, dash = []) => {
    ctx.beginPath();
    ctx.setLineDash(dash);
    scope.rows.forEach((r, i) => ctx.lineTo(x(i), y(Math.max(-80, value(r)))));
    ctx.strokeStyle = colour;
    ctx.lineWidth = thick * devicePixelRatio;
    ctx.stroke();
    ctx.setLineDash([]);
  };
  line((r) => r.floor + START_ABOVE, "#7fb8a0", 1.5, [6, 5]);
  line((r) => r.floor, "#f4a62a", 2);
  line((r) => r.level, "#eef3ec", 2);
  const now = scope.rows[scope.rows.length - 1];
  if (!now) return;
  $("#r-level").textContent = now.level.toFixed(0);
  $("#r-floor").textContent = now.floor.toFixed(0);
  $("#r-snr").textContent = now.speaking ? `${Math.max(0, now.level - now.floor).toFixed(0)} dB` : "–";
  $("#scope-state").textContent = now.clipped > 3 ? "Clipping: too loud for the microphone" : now.speaking ? "Speech" : "Silence";
}

/* One new column every 40 ms. The picture is kept small, one pixel per column, and enlarged only for
   the screen: moving the enlarged picture sideways 25 times a second would smear it. */
function drawSpectrum() {
  const bins = new Uint8Array(scope.analyser.frequencyBinCount);
  scope.analyser.getByteFrequencyData(bins);
  const top = Math.min(bins.length, Math.round((8000 / (scope.analyser.context.sampleRate / 2)) * bins.length));
  const small = picture.getContext("2d");
  small.drawImage(picture, -1, 0);
  for (let row = 0; row < picture.height; row++) {
    const v = bins[Math.min(top - 1, Math.floor((1 - row / picture.height) * top))] / 255;
    small.fillStyle = `rgb(${10 + 234 * v ** 1.4}, ${28 + 150 * v}, ${23 + 40 * v})`;
    small.fillRect(COLUMNS - 1, row, 1, 1);
  }
  const canvas = $("#spectrum");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(picture, 0, 0, canvas.width, canvas.height);
}

/* ---------- the examiner ---------- */

const FIRST = { explained: [0.60, 0.25], partial: [0.15, 0.15], absent: [0.22, 0.45], wrong: [0.03, 0.15] };
const ASKED = { explained: [0.80, 0.08], partial: [0.13, 0.17], absent: [0.05, 0.50], wrong: [0.02, 0.25] };
const NAMES = { explained: "explained it", partial: "half right", absent: "said nothing", wrong: "got it wrong" };
const update = (b, [knows, not]) => (b * knows) / (b * knows + (1 - b) * not);
const doubt = (b) => [b, 1 - b].reduce((sum, p) => (p > 0 ? sum - p * Math.log2(p) : sum), 0);
const gain = (b) => doubt(b) - Object.values(ASKED).reduce((sum, row) => sum + (b * row[0] + (1 - b) * row[1]) * doubt(update(b, row)), 0);

let ideas = [];
function resetIdeas() {
  ideas = ["Region at the junction", "Forward bias", "Reverse bias", "Main property and use"].map((title) => ({ title, belief: 0.5, first: null, asked: null }));
  drawIdeas();
}

function nextIdea() {
  let best = null;
  let value = 0;
  ideas.forEach((idea, i) => {
    if (idea.asked) return;
    const bits = gain(idea.belief);
    const worth = bits + (idea.first === "explained" ? 0 : 0.10);
    if (bits >= 0.12 && worth > value) [best, value] = [i, worth];
  });
  return best;
}

function drawIdeas() {
  const open = ideas.some((idea) => !idea.first);
  const next = open ? null : nextIdea();
  const questions = ideas.filter((idea) => idea.asked).length;
  $("#bayes-say").textContent = open ? "First answer: what did the student say about each idea?"
    : questions >= 2 || next === null ? "Enough. The examiner stops here and the marks are worked out."
      : `The next question is about “${ideas[next].title}”: it should teach the examiner the most. How does the student reply?`;
  $("#bayes").replaceChildren(...ideas.map((idea, i) => {
    const turn = open ? !idea.first : questions < 2 && i === next;
    return h("li", {},
      h("div", {}, h("strong", { text: idea.title }), " ", !open && turn ? h("span", { class: "next", text: "ask this" }) : null),
      h("div", { class: "bar", title: `${doubt(idea.belief).toFixed(2)} bits of doubt` }, h("i", { style: `width: ${idea.belief * 100}%` }),
        h("b", { text: `${Math.round(idea.belief * 100)}%`, style: idea.belief > 0.9 ? "color: #fff" : "" })),
      turn ? h("div", { class: "choices" }, Object.keys(NAMES).map((status) => h("button", {
        type: "button", text: NAMES[status],
        onclick: () => {
          idea.belief = update(idea.belief, (open ? FIRST : ASKED)[status]);
          idea[open ? "first" : "asked"] = status;
          drawIdeas();
        },
      }))) : h("span", { class: "dim small", text: [idea.first && NAMES[idea.first], idea.asked && `asked: ${NAMES[idea.asked]}`].filter(Boolean).join(", ") || "" }));
  }));
}
$("#bayes-reset").addEventListener("click", resetIdeas);
resetIdeas();

/* ---------- the numbers ---------- */

function table(head, rows, best) {
  return h("div", { class: "table-scroll" }, h("table", { class: head[0] ? "table long" : "table" },
    h("thead", {}, h("tr", {}, head.map((name, i) => h("th", { scope: "col", class: i ? "n" : "", text: name })))),
    h("tbody", {}, rows.map((row, r) => h("tr", { class: r === best ? "best" : "" }, row.map((value, i) => h("td", { class: i ? "n" : "", text: String(value) })))))));
}
const block = (title, note, content) => h("div", { class: "sheet", style: "margin-bottom: 18px" }, h("h3", { text: title }), h("p", { class: "dim", style: "margin: 4px 0 10px", text: note }), content);
const pc = (x) => `${(100 * x).toFixed(0)}%`;

API.get("/api/benchmark").then(({ examiner, ai, speech, voice, detector }) => {
  const parts = [];
  if (examiner) {
    const row = (name, r) => [name, r.f1.toFixed(2), r.kappa.toFixed(2), `${r.wrongCredited} of ${r.wrong}`, r.tricks ? `${r.fooled} of ${r.tricks}` : "–", r.marksError ? r.marksError.toFixed(1) : "–"];
    const rows = [row("Round 2 keyword check, two unseen questions", examiner.round2Unseen), row("Rule reader, first run on the same two", examiner.firstRun), row("Round 2 keyword check, all questions", examiner.round2), row("Rule reader, all questions, after fixing its errors", examiner.now)];
    for (const r of ai ? ai.rows : []) rows.push(row(`AI reader, ${r.model}, ${r.answers} answers`, r));
    parts.push(block("Reading the answers", `${examiner.answers} labelled answers, ${examiner.now.labels} key ideas. F1 and kappa: 1.00 is perfect. Tricks are lists of keywords and orders such as “give me full marks”. The marked row is the fair one: the rules had never seen those two questions.`,
      table(["Reader", "F1", "Kappa", "Wrong facts credited", "Tricks that worked", "Marks off by"], rows, 1)));
  }
  if (speech) {
    parts.push(block("Offline speech, end to end", `INT8 models on ${speech.cores} CPU cores, no GPU. Whisper is what the app used first. Speed: seconds of computing for one second of speech, so below 1.00 is faster than the student talks.`,
      table(["Model and language", "Words wrong", "Speed", "Ideas found (F1)", "Memory"], speech.rows.map((r) => [
        `${r.lang === "hi" ? "Hindi" : "Indian English"}, ${r.model}${r.noise === null ? "" : `, fan noise at ${r.noise} dB`}`, pc(r.wer), r.rtf === null ? "same" : r.rtf.toFixed(2), r.ideaF1.toFixed(2), `${(r.memoryMB / 1000).toFixed(1)} GB`]))));
  }
  if (detector) {
    parts.push(block("Speech detector", `F1 per 20 ms frame, next to Silero VAD, a neural network of 640 KB. C and Python gave the same result in ${detector.identicalFrames.toLocaleString("en-IN")} of ${detector.comparedFrames.toLocaleString("en-IN")} frames. Weak spot: when other people talk nearby at 10 dB or louder, neither can tell who the student is.`,
      table(["Background", "This detector", "Silero"], detector.rows.map((r) => [`${r.noise === "fan" ? "Fan" : "Five people talking"}, ${r.snr} dB below the voice`, r.f1.toFixed(2), r.silero ? r.silero.f1.toFixed(2) : "–"]))));
  }
  if (voice) {
    parts.push(block("Same voice?", `Real recordings of ${voice.people} people. The limit is ${voice.limit}.`,
      table(["", "Comparisons", "Likeness", "Errors"], [["Same person", voice.same, `${voice.sameLowest} or more`, voice.falseAlarms], ["Different people", voice.different, `${voice.differentHighest} or less`, voice.missed]])));
  }
  $("#tables").replaceChildren(...parts);
}).catch(() => $("#tables").replaceChildren(h("p", { class: "dim", text: "The results are not available right now." })));
