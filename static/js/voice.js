/* Voice helpers.
   - Live captions: the browser's SpeechRecognition (Chrome, no key needed).
   - Full recording: MediaRecorder keeps the whole answer as audio, so the server's AI can
     transcribe it word for word (Hinglish, technical terms) when an AI key is set.
   - Level meter: an AnalyserNode drives the on-screen waveform.
   - Text to speech: speechSynthesis reads questions aloud. */
const Voice = (() => {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const canRecord = Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
  const MAX_SECONDS = 180; // one answer is at most 3 minutes

  function supported() {
    return Boolean(Recognition) || canRecord;
  }

  function guessLang(text) {
    return /[ऀ-ॿ]/.test(text || "") ? "hi-IN" : "en-IN";
  }

  function stopSpeaking() {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  }

  function speak(text, lang) {
    if (!("speechSynthesis" in window) || !text) return;
    const synth = window.speechSynthesis;
    synth.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang || guessLang(text);
    utterance.rate = 0.95;
    const voices = synth.getVoices();
    const exact = voices.find((v) => v.lang === utterance.lang);
    const close = voices.find((v) => v.lang && v.lang.slice(0, 2) === utterance.lang.slice(0, 2));
    if (exact || close) utterance.voice = exact || close;
    synth.speak(utterance);
  }

  /* One recorder per answer. onChange gets { finalText, interimText, listening, seconds, error };
     onLevel gets a Uint8Array of loudness values about 16 times a second.
     Every start() records a new piece: text() and the audio cover the latest piece only,
     seconds() adds up all pieces until reset(). onStop(done) runs whenever a piece ends by
     stop(), whether the user tapped stop, the 3-minute limit was reached or the mic was blocked;
     done resolves once the audio is complete. reset() discards everything and does not call it. */
  function createRecorder({ lang = "en-IN", onChange = () => {}, onLevel = () => {}, onStop = () => {}, record = true } = {}) {
    let recognition = null;
    let recognizing = false; // a live-caption session is running
    let finalText = "";
    let interimText = "";
    let listening = false; // what the user sees: from tap to tap
    let wanted = false;
    let startedAt = 0;
    let spentSeconds = 0;
    let ticker = null;
    let error = "";
    let restarts = [];
    let mediaRecorder = null;
    let audioBlob = null;
    let session = 0; // reset() starts a new session, so old audio arriving late is ignored
    let stopping = Promise.resolve();
    let audioCtx = null;
    let levelTimer = null;
    let recorderDone = null;
    let discarded = false; // set by reset(): late results are ignored

    const seconds = () => Math.round(spentSeconds + (listening ? (Date.now() - startedAt) / 1000 : 0));
    const emit = () => {
      onChange({ finalText, interimText, listening, seconds: seconds(), error });
      error = "";
    };
    const keepInterim = () => {
      // Chrome can end a session mid-sentence; keep the words it had heard so far.
      if (interimText) finalText = `${finalText} ${interimText}`.replace(/\s+/g, " ").trim();
      interimText = "";
    };

    function build() {
      const r = new Recognition();
      r.lang = lang;
      r.continuous = true;
      r.interimResults = true;
      r.maxAlternatives = 1;
      r.onstart = () => {
        recognizing = true;
      };
      r.onresult = (event) => {
        if (discarded) return;
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const piece = event.results[i][0].transcript;
          if (event.results[i].isFinal) finalText = `${finalText} ${piece}`.replace(/\s+/g, " ").trim();
          else interim += piece;
        }
        interimText = interim.trim();
        emit();
      };
      r.onerror = (event) => {
        if (event.error === "no-speech" || event.error === "aborted") return; // onend restarts
        if (event.error === "not-allowed" || event.error === "service-not-allowed") {
          error = "Microphone is blocked. Allow mic access from the browser's address bar, then try again.";
          if (!mediaRecorder) {
            stop(); // nothing can be heard, so end this piece (stop() shows the error)
            return;
          }
        } else if (event.error === "network") {
          error = mediaRecorder
            ? "Live captions need internet. Your voice is still being recorded."
            : "Voice typing needs internet. Check your connection and try again.";
        } else if (event.error !== "audio-capture" || !mediaRecorder) {
          error = `Voice error: ${event.error}`;
        }
        emit();
      };
      r.onend = () => {
        recognizing = false;
        if (!discarded) keepInterim();
        emit();
        if (!wanted) return;
        // Chrome ends a session after a pause. Start a new one so long answers keep going.
        const now = Date.now();
        restarts = restarts.filter((t) => now - t < 10000);
        restarts.push(now);
        if (restarts.length > 8) return; // something is wrong; the recording still has everything
        setTimeout(() => {
          if (!wanted) return;
          try {
            r.start();
          } catch (_) {
            try {
              recognition = build();
              recognition.start();
            } catch (__) {
              /* live captions stop; the recording continues */
            }
          }
        }, 120);
      };
      return r;
    }

    function stopLevels() {
      clearInterval(levelTimer);
      levelTimer = null;
      if (audioCtx) audioCtx.close().catch(() => {});
      audioCtx = null;
    }

    async function startRecording() {
      const mine = session;
      const mic = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      if (!wanted || mine !== session) {
        mic.getTracks().forEach((track) => track.stop());
        return;
      }
      const pieces = []; // this recording's own chunks
      const rec = new MediaRecorder(mic);
      mediaRecorder = rec;
      recorderDone = new Promise((resolve) => {
        rec.ondataavailable = (event) => {
          if (event.data && event.data.size) pieces.push(event.data);
        };
        rec.onstop = () => {
          mic.getTracks().forEach((track) => track.stop());
          if (mine === session) audioBlob = pieces.length ? new Blob(pieces, { type: rec.mimeType || "audio/webm" }) : null;
          resolve();
        };
      });
      rec.start(1000);
      const stream = mic;
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (Ctx) {
        audioCtx = new Ctx();
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 128;
        audioCtx.createMediaStreamSource(stream).connect(analyser);
        const data = new Uint8Array(analyser.frequencyBinCount);
        levelTimer = setInterval(() => {
          analyser.getByteFrequencyData(data);
          onLevel(data);
        }, 60);
      }
    }

    async function start() {
      if (listening) return;
      if (!Recognition && !canRecord) {
        error = "Voice input needs Google Chrome.";
        emit();
        return;
      }
      stopSpeaking(); // don't let the mic hear the question being read aloud
      discarded = false;
      wanted = true;
      listening = true;
      audioBlob = null;
      finalText = ""; // each tap records a new piece; the page keeps the earlier pieces
      interimText = "";
      restarts = [];
      startedAt = Date.now();
      clearInterval(ticker);
      ticker = setInterval(() => {
        if (seconds() >= MAX_SECONDS) stop();
        else emit();
      }, 500);
      emit();
      if (Recognition) {
        recognition = recognition || build();
        try {
          recognition.start();
        } catch (_) {
          /* already running */
        }
      }
      if (record && canRecord) {
        try {
          await startRecording();
        } catch (_) {
          mediaRecorder = null;
          if (!Recognition) {
            error = "Microphone is blocked. Allow mic access from the browser's address bar, then try again.";
            stop();
          }
        }
      }
    }

    function stop() {
      if (!listening) return stopping;
      wanted = false;
      spentSeconds += (Date.now() - startedAt) / 1000;
      listening = false;
      clearInterval(ticker);
      if (recognition) {
        try {
          recognition.stop();
        } catch (_) {
          /* not running */
        }
      }
      stopLevels();
      let done = Promise.resolve();
      if (mediaRecorder && mediaRecorder.state !== "inactive") {
        done = recorderDone;
        mediaRecorder.stop();
      }
      stopping = done;
      emit();
      onStop(done);
      return done;
    }

    function reset() {
      wanted = false;
      discarded = true;
      session += 1;
      if (recognition) {
        try {
          recognition.abort();
        } catch (_) {
          /* nothing to abort */
        }
      }
      if (mediaRecorder && mediaRecorder.state !== "inactive") mediaRecorder.stop();
      stopLevels();
      listening = false;
      clearInterval(ticker);
      finalText = "";
      interimText = "";
      spentSeconds = 0;
      audioBlob = null;
      stopping = Promise.resolve();
      emit();
    }

    /* Resolves once Chrome has delivered the last words (or after a short timeout). */
    function waitUntilStopped(timeoutMs = 1500) {
      return new Promise((resolve) => {
        const began = Date.now();
        (function check() {
          if (!recognizing || Date.now() - began > timeoutMs) return resolve();
          setTimeout(check, 50);
        })();
      });
    }

    return {
      start,
      stop,
      reset,
      waitUntilStopped,
      seconds,
      isListening: () => listening,
      hasAudio: () => Boolean(audioBlob && audioBlob.size > 2000),
      audioBase64: () => (audioBlob ? toWavBase64(audioBlob) : Promise.resolve("")),
      text: () => `${finalText} ${interimText}`.replace(/\s+/g, " ").trim(),
    };
  }

  /* Recorded audio (webm/opus) -> 16 kHz mono 16-bit WAV, base64. Small enough to send. */
  async function toWavBase64(blob, rate = 16000) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = new Ctx();
    let decoded;
    try {
      decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
    } finally {
      ctx.close().catch(() => {});
    }
    const frames = Math.max(1, Math.ceil(decoded.duration * rate));
    const offline = new OfflineAudioContext(1, frames, rate);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start();
    const samples = (await offline.startRendering()).getChannelData(0);

    const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
    const text = (offset, value) => [...value].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)));
    text(0, "RIFF");
    view.setUint32(4, 36 + samples.length * 2, true);
    text(8, "WAVE");
    text(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // mono
    view.setUint32(24, rate, true);
    view.setUint32(28, rate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    text(36, "data");
    view.setUint32(40, samples.length * 2, true);
    for (let i = 0; i < samples.length; i++) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    }
    const bytes = new Uint8Array(view.buffer);
    let binary = "";
    for (let i = 0; i < bytes.length; i += 0x8000) {
      binary += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    }
    return btoa(binary);
  }

  return { supported, createRecorder, speak, stopSpeaking, guessLang, toWavBase64 };
})();
