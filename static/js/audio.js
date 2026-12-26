/* Everything about sound on the student's device.

   Detector   the speech detector from audio_core/vad.c, compiled to WebAssembly (1 KB)
   Mic        microphone -> 20 ms frames -> Detector, about 50 times a second
   Recorder   one spoken answer: live captions, automatic stop, silence removed, WAV out
   Speaker    reads the questions aloud (the browser's own voices) */

const Detector = {
  wasm: null,
  async load() {
    if (this.wasm) return this.wasm;
    const bytes = await (await fetch("/wasm/vad.wasm")).arrayBuffer();
    this.wasm = (await WebAssembly.instantiate(bytes, {})).instance.exports;
    return this.wasm;
  },
  /* A fresh detector state. step(frame) returns decibels and "is someone speaking". */
  start() {
    const w = this.wasm;
    w.vad_reset();
    const input = new Int16Array(w.memory.buffer, w.vad_buffer(), 320);
    return (frame) => {
      input.set(frame);
      const speaking = w.vad_step() === 1;
      return { speaking, level: w.vad_level_q8() / 256, floor: w.vad_floor_q8() / 256, clipped: w.vad_clipped() };
    };
  },
};

const Mic = {
  possible: Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.AudioWorkletNode && window.WebAssembly),

  /* Opens the microphone and calls onFrame(samples, reading) for every 20 ms. Returns a stop function. */
  async open(onFrame, { raw = false } = {}) {
    await Detector.load();
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: !raw, noiseSuppression: !raw, autoGainControl: !raw },
    });
    let context;
    let source;
    try {
      context = new AudioContext({ sampleRate: 16000 });
      source = context.createMediaStreamSource(stream);
    } catch (_) {
      context = new AudioContext(); // this browser keeps the device's own rate; the worklet resamples
      source = context.createMediaStreamSource(stream);
    }
    await context.audioWorklet.addModule("/js/mic-worklet.js");
    const node = new AudioWorkletNode(context, "mic-frames", { numberOfOutputs: 0 });
    const step = Detector.start();
    node.port.onmessage = (event) => onFrame(event.data, step(event.data));
    source.connect(node);
    if (context.state === "suspended") await context.resume();
    const stop = () => {
      node.port.onmessage = null;
      stream.getTracks().forEach((track) => track.stop());
      context.close().catch(() => {});
    };
    stop.context = context;
    stop.source = source;
    return stop;
  },
};

const FRAME_SECONDS = 0.02;

/* Cut the silence out of a recording: keep everything louder than the room, and 0.3 s around it,
   so words keep their edges. */
function withoutSilence(frames, readings, margin = 15) {
  const keep = new Uint8Array(frames.length);
  readings.forEach((r, i) => {
    if (r.speaking || r.level - r.floor > 5) keep.fill(1, Math.max(0, i - margin), Math.min(frames.length, i + margin + 1));
  });
  const kept = frames.filter((_, i) => keep[i]);
  return kept.length ? kept : frames;
}

/* 16 kHz mono 16-bit WAV as base64. */
function toWav(frames) {
  const samples = frames.length * 320;
  const view = new DataView(new ArrayBuffer(44 + samples * 2));
  const ascii = (at, text) => [...text].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  ascii(0, "RIFF");
  view.setUint32(4, 36 + samples * 2, true);
  ascii(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true);
  view.setUint32(28, 32000, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  ascii(36, "data");
  view.setUint32(40, samples * 2, true);
  const out = new Int16Array(view.buffer, 44);
  frames.forEach((frame, i) => out.set(frame, i * 320));
  const bytes = new Uint8Array(view.buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

/* What the numbers say about how the answer was spoken. Shown to the teacher, never marked. */
function speechNumbers(speaking, readings) {
  const first = speaking.indexOf(1);
  const last = speaking.lastIndexOf(1);
  const levels = readings.filter((_, i) => speaking[i]).map((r) => r.level).sort((a, b) => a - b);
  let pauses = 0;
  let longest = 0;
  let run = 0;
  for (let i = first; i >= 0 && i <= last; i++) {
    if (speaking[i]) {
      if (run >= 35) pauses += 1; // a pause is 0.7 s or more
      longest = Math.max(longest, run);
      run = 0;
    } else run += 1;
  }
  const floor = readings.length ? readings[readings.length - 1].floor : 0;
  return {
    seconds: speaking.length * FRAME_SECONDS,
    talk: levels.length * FRAME_SECONDS,
    pauses,
    longest: longest * FRAME_SECONDS,
    snr: levels.length ? levels[Math.floor(levels.length / 2)] - floor : 0,
    clipped: readings.length ? (100 * readings.filter((r) => r.clipped > 3).length) / readings.length : 0,
  };
}

/* One spoken answer.
   on.caption(text)      live captions (Chrome only, not on phones when the server writes the text)
   on.level(reading)     50 times a second, for the picture
   on.quiet(share)       0..1 while the student is silent; at 1 the recording stops by itself
   on.stop()             the recording has ended, for whatever reason
   on.problem(message)   something the student should know */
class Recorder {
  constructor(lang, on, { needAudio }) {
    Object.assign(this, { lang, on, needAudio });
    this.frames = [];
    this.speaking = [];
    this.readings = [];
    this.words = "";
    this.guess = "";
    this.talked = 0;
    this.silent = 0;
    this.active = false;
  }

  static get captions() {
    return window.SpeechRecognition || window.webkitSpeechRecognition;
  }

  get text() {
    return `${this.words} ${this.guess}`.replace(/\s+/g, " ").trim();
  }

  async start() {
    this.active = true;
    this.began = performance.now();
    if (!window.isSecureContext) {
      this.on.problem("https");
      return this.stop();
    }
    // On a phone only one listener gets the microphone. If the server writes the words down, the
    // recording gets it. If only the browser can, its captions get it and the detector stays off.
    const phone = /Android|iPhone|iPad/i.test(navigator.userAgent);
    if (!phone || !this.needAudio) this.startCaptions();
    if (Mic.possible && (this.needAudio || !phone)) {
      try {
        const close = await Mic.open((frame, reading) => this.hear(frame, reading));
        if (this.active) this.close = close;
        else close();
      } catch (error) {
        const blocked = error.name === "NotAllowedError" || error.name === "NotFoundError";
        if (blocked || this.needAudio || !this.recognition) this.on.problem(blocked ? "blocked" : "mic");
        if (blocked || !this.recognition) this.stop(); // else the captions go on alone
      }
    } else if (!this.recognition) {
      this.on.problem("chrome");
      this.stop();
    } else this.watch = setInterval(() => this.waitForWords(), 250);
    this.limit = setTimeout(() => this.stop(), 180000);
  }

  /* Without the detector: stop when no new words have come for a while. */
  waitForWords() {
    if (!this.text) return;
    const silent = (performance.now() - this.lastWords) / 1000;
    this.on.quiet(Math.max(0, (silent - 1.5) / (Recorder.QUIET - 1.5)));
    if (silent >= Recorder.QUIET) this.stop();
  }

  hear(frame, reading) {
    if (!this.active) return;
    this.frames.push(frame);
    this.speaking.push(reading.speaking ? 1 : 0);
    this.readings.push(reading);
    this.on.level(reading);
    // Stop by itself: at least 1.5 s of speech, then QUIET seconds without any.
    if (reading.speaking) this.talked += FRAME_SECONDS;
    this.silent = reading.speaking ? 0 : this.silent + FRAME_SECONDS;
    if (this.talked > 1.5) {
      this.on.quiet(Math.max(0, (this.silent - 1.5) / (Recorder.QUIET - 1.5)));
      if (this.silent >= Recorder.QUIET) this.stop();
    }
  }

  startCaptions() {
    const Recognition = Recorder.captions;
    if (!Recognition) return;
    const r = new Recognition();
    this.recognition = r;
    Object.assign(r, { lang: this.lang, continuous: true, interimResults: true, maxAlternatives: 1 });
    let restarts = 0;
    r.onresult = (event) => {
      let guess = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) this.words = `${this.words} ${piece}`.replace(/\s+/g, " ").trim();
        else guess += piece;
      }
      this.guess = guess.trim();
      this.lastWords = performance.now();
      this.on.caption(this.text);
    };
    r.onerror = (event) => {
      if (!this.needAudio && (event.error === "not-allowed" || event.error === "service-not-allowed")) {
        this.on.problem("blocked");
        this.stop();
      } else if (!this.needAudio && event.error === "network") this.on.problem("network");
    };
    r.onend = () => {
      this.words = this.text; // Chrome may end a session mid-sentence; keep what it had
      this.guess = "";
      if (!this.active) {
        if (this.captionsDone) this.captionsDone();
      } else if (restarts++ < 60) {
        setTimeout(() => {
          try {
            if (this.active) r.start();
          } catch (_) { /* already running */ }
        }, 150);
      }
    };
    try {
      r.start();
    } catch (_) {
      this.recognition = null;
    }
  }

  stop() {
    if (!this.active) return;
    this.active = false;
    clearTimeout(this.limit);
    clearInterval(this.watch);
    if (this.close) this.close();
    this.finished = new Promise((resolve) => {
      if (!this.recognition) return resolve();
      this.captionsDone = resolve;
      setTimeout(resolve, 1200);
      try {
        this.recognition.stop();
      } catch (_) {
        resolve();
      }
    });
    this.on.stop();
  }

  /* Drop everything, for example when the page moves on. */
  cancel() {
    this.on = { caption() {}, level() {}, quiet() {}, stop() {}, problem() {} };
    this.stop();
  }

  get heardSpeech() {
    return this.speaking.includes(1);
  }

  wav() {
    return this.heardSpeech ? toWav(withoutSilence(this.frames, this.readings)) : "";
  }

  numbers() {
    if (this.frames.length) return speechNumbers(this.speaking, this.readings);
    return { seconds: (performance.now() - this.began) / 1000 };
  }
}
Recorder.QUIET = 4; // seconds of silence that end an answer

const Speaker = {
  possible: "speechSynthesis" in window,
  stop() {
    if (this.possible) speechSynthesis.cancel();
  },
  /* Resolves when the voice has finished, or at once if there is no voice. */
  say(text, lang) {
    return new Promise((resolve) => {
      if (!this.possible || !text) return resolve();
      speechSynthesis.cancel();
      const hindi = /[ऀ-ॿ]/.test(text);
      const words = new SpeechSynthesisUtterance(text);
      words.lang = hindi ? "hi-IN" : lang === "hi-IN" ? "hi-IN" : "en-IN";
      words.rate = 0.96;
      const voices = speechSynthesis.getVoices();
      words.voice = voices.find((v) => v.lang === words.lang) || voices.find((v) => v.lang && v.lang.startsWith(words.lang.slice(0, 2))) || null;
      words.onend = words.onerror = resolve;
      setTimeout(resolve, 1500 + text.length * 110); // some phones never report the end
      speechSynthesis.speak(words);
    });
  },
};
