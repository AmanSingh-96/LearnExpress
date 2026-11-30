/* Voice helpers built on the browser's Web Speech API.
   - Speech to text: SpeechRecognition. In Chrome no API key is needed (Chrome
     itself sends the audio to Google's speech service, so it needs internet).
   - Text to speech: speechSynthesis, used to read questions aloud. */
const Voice = (() => {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  function supported() {
    return Boolean(Recognition);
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

  /* One recorder per answer. onChange receives
     { finalText, interimText, listening, seconds, error } whenever anything changes. */
  function createRecorder({ lang = "en-IN", onChange = () => {} } = {}) {
    let recognition = null;
    let finalText = "";
    let interimText = "";
    let listening = false; // what the user sees
    let wanted = false; // user still wants to talk (Chrome stops on silence, so we restart)
    let startedAt = 0;
    let spentSeconds = 0;
    let ticker = null;
    let error = "";

    const seconds = () => Math.round(spentSeconds + (listening ? (Date.now() - startedAt) / 1000 : 0));
    const emit = () => {
      onChange({ finalText, interimText, listening, seconds: seconds(), error });
      error = "";
    };

    function build() {
      const r = new Recognition();
      r.lang = lang;
      r.continuous = true;
      r.interimResults = true;
      r.onresult = (event) => {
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
        if (event.error === "no-speech" || event.error === "aborted") return; // harmless; onend restarts
        if (event.error === "not-allowed" || event.error === "service-not-allowed") {
          error = "Microphone is blocked. Allow mic access from the browser's address bar, then try again.";
        } else if (event.error === "network") {
          error = "Voice typing needs internet. Check your connection and try again.";
        } else {
          error = `Voice error: ${event.error}`;
        }
        wanted = false;
        emit();
      };
      r.onend = () => {
        if (wanted) {
          try {
            r.start();
            return;
          } catch (_) {
            /* could not restart; stop below */
          }
        }
        if (listening) spentSeconds += (Date.now() - startedAt) / 1000;
        listening = false;
        if (interimText) {
          finalText = `${finalText} ${interimText}`.trim();
          interimText = "";
        }
        clearInterval(ticker);
        emit();
      };
      return r;
    }

    function start() {
      if (!Recognition) {
        error = "Voice input needs Google Chrome.";
        emit();
        return;
      }
      if (listening) return;
      stopSpeaking(); // don't let the mic hear the question being read aloud
      recognition = recognition || build();
      wanted = true;
      try {
        recognition.start();
      } catch (_) {
        /* already running */
      }
      listening = true;
      startedAt = Date.now();
      clearInterval(ticker);
      ticker = setInterval(emit, 500);
      emit();
    }

    function stop() {
      wanted = false;
      if (recognition && listening) recognition.stop();
    }

    function reset() {
      wanted = false;
      if (recognition) {
        try {
          recognition.abort();
        } catch (_) {
          /* nothing to abort */
        }
      }
      listening = false;
      clearInterval(ticker);
      finalText = "";
      interimText = "";
      spentSeconds = 0;
      emit();
    }

    /* Resolves once Chrome has delivered the last words (or after a short timeout). */
    function waitUntilStopped(timeoutMs = 1500) {
      return new Promise((resolve) => {
        const began = Date.now();
        (function check() {
          if (!listening || Date.now() - began > timeoutMs) return resolve();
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
      text: () => `${finalText} ${interimText}`.replace(/\s+/g, " ").trim(),
    };
  }

  return { supported, createRecorder, speak, stopSpeaking, guessLang };
})();
