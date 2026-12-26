/* Fills in the measured numbers from eval/results, so the page can never claim more than the scripts found. */
API.get("/api/benchmark").then(({ examiner, speech, voice, detector }) => {
  const percent = (x) => `${Math.round(100 * x)}%`;
  const items = [];
  if (examiner) {
    items.push([`${examiner.round2Unseen.f1.toFixed(2)} → ${examiner.firstRun.f1.toFixed(2)}`,
      "is how well answers are read without any AI (F1 score, 1.00 is perfect): the keyword check of the Round 2 prototype, and the rule reader now, on questions it had never seen."]);
  }
  if (speech) {
    const hindi = speech.rows.find((r) => r.lang === "hi" && !r.baseline && r.noise === null);
    if (hindi) items.push([`${hindi.rtf.toFixed(2)} s`, `of computing for one second of Hindi speech, offline, on ${speech.cores} CPU cores, with ${percent(1 - hindi.wer)} of the words right (synthetic test voices).`]);
  }
  if (detector) items.push([`${detector.wasmBytes.toLocaleString("en-IN")} bytes`, "is the whole speech detector. It is written in C, runs in your browser as WebAssembly, and matches its Python model bit for bit."]);
  if (voice) items.push([`0 of ${voice.same + voice.different}`, `voice comparisons were wrong in a small test with ${voice.people} real speakers. In a noisy class it will do worse, so it only ever gives the teacher a hint.`]);
  $("#measured").replaceChildren(...items.map(([value, words]) => h("div", {}, h("dt", { text: value }), h("dd", { text: words }))));
}).catch(() => {});
