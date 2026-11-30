/* Teacher dashboard: class insights (score spread, concept heatmap, most-missed ideas),
   each student's spoken answers, final marks and a marks export, and an assignment
   builder where questions can be dictated by voice. */

const teacher = {
  assignments: [],
  selectedId: new URLSearchParams(location.search).get("a") || "",
  open: new Set(), // submissions whose details are expanded
  signature: "", // changes when a new answer arrives or marks are saved
  timer: null,
};

const LANGUAGE_NAMES = { "en-IN": "English", "hi-IN": "हिंदी" };
const INPUT_WORDS = { voice: "spoken", edited: "spoken, then edited", typed: "typed, not spoken" };

/* ---------- tabs ---------- */

function setTab(name) {
  for (const tab of ["results", "new"]) {
    const selected = tab === name;
    $(`#tab-${tab}`).setAttribute("aria-selected", String(selected));
    $(`#panel-${tab}`).classList.toggle("hidden", !selected);
  }
}

/* ---------- class results ---------- */

async function loadAssignments(selectId) {
  const { assignments } = await API.get("/api/assignments");
  teacher.assignments = assignments;
  if (selectId) teacher.selectedId = selectId;
  if (!assignments.some((a) => a.id === teacher.selectedId)) teacher.selectedId = assignments.length ? assignments[0].id : "";
  const select = $("#asg-select");
  select.replaceChildren(...assignments.map((a) =>
    h("option", { value: a.id, text: `${a.title}${a.subject ? ` (${a.subject})` : ""}, ${a.submissionCount === 1 ? "1 answer" : `${a.submissionCount} answers`}` })));
  select.value = teacher.selectedId;
  updateShareLink();
  await loadResults(true);
}

function updateShareLink() {
  $("#share-link").value = teacher.selectedId ? `${location.origin}/student?a=${teacher.selectedId}` : "";
}

async function loadResults(force) {
  if (!teacher.selectedId) {
    $("#insights").replaceChildren(h("div", { class: "empty", text: "No assignments yet. Create one in the New assignment tab." }));
    $("#submissions").replaceChildren();
    return;
  }
  const data = await API.get(`/api/assignments/${teacher.selectedId}/submissions`);
  const signature = data.submissions.map((s) => `${s.id}:${s.reviewedAt || ""}`).join("|");
  if (!force && signature === teacher.signature) return; // nothing new; keep open panels as they are
  teacher.signature = signature;
  renderInsights(data.insights, data.submissions, data.assignment);
  $("#submissions").replaceChildren(
    data.submissions.length ? h("h2", { class: "section-title", text: "Every student's answers" }) : null,
    ...data.submissions.map((s) => submissionCard(s, data.assignment)));
}

function stat(label, value, extraClass) {
  return h("div", { class: extraClass ? `stat ${extraClass}` : "stat" },
    h("span", { class: "stat-label", text: label }),
    h("div", { class: "stat-value", text: value }));
}

function renderInsights(insights, submissions, assignment) {
  const box = $("#insights");
  if (!insights.count) {
    box.replaceChildren(h("div", { class: "empty", text: "No answers yet. Copy the student link above and share it with your class." }));
    return;
  }
  const needHelp = submissions.filter((s) => clarityForScore(s.aiScore) === "unclear").length;
  const missed = h("div", { class: "card insight-card" },
    h("h3", { class: "card-title", text: "Ideas the class missed most" }),
    h("p", { class: "muted small", text: "Re-teach these first." }),
    insights.mostMissed.length
      ? h("ol", { class: "missed-list" }, insights.mostMissed.map((m) =>
          h("li", {},
            h("div", { class: "missed-row" }, h("strong", { text: m.label }), h("span", { class: "muted small", text: `Q${m.question}, ${m.percent}% missed` })),
            h("div", { class: "meter", title: `${m.percent}% of the class missed this idea` }, h("span", { style: `width: ${m.percent}%` })))))
      : h("p", { class: "muted", text: "Nobody missed a key idea." }));
  box.replaceChildren(
    h("div", { class: "kpis" },
      stat("Answers", String(insights.count)),
      stat("Average AI score", `${insights.averageScore}/10`),
      stat("Clear understanding", `${insights.clearPercent}%`),
      stat("Need help", String(needHelp), needHelp ? "alert" : "")),
    h("div", { class: "insight-grid" }, scoreChart(submissions), missed),
    heatmap(submissions, assignment));
}

/* Score spread: how many students fall in each band of the AI score. */
function scoreChart(submissions) {
  const bands = ["0–2.5", "2.5–5", "5–7.5", "7.5–10"];
  const counts = [0, 0, 0, 0];
  submissions.forEach((s) => {
    counts[s.aiScore < 2.5 ? 0 : s.aiScore < 5 ? 1 : s.aiScore < 7.5 ? 2 : 3] += 1;
  });
  const most = Math.max(1, ...counts);
  const plural = (n) => (n === 1 ? "1 student" : `${n} students`);
  return h("div", { class: "card insight-card" },
    h("h3", { class: "card-title", text: "Score spread" }),
    h("p", { class: "muted small", text: "Students in each band of the AI score (out of 10)." }),
    h("div", { class: "bars", role: "img", "aria-label": `Score spread. ${bands.map((b, i) => `${b}: ${plural(counts[i])}`).join(". ")}` },
      bands.map((band, i) => h("div", { class: "bar-col", title: `${plural(counts[i])} scored ${band}` },
        h("span", { class: "bar-value", text: String(counts[i]) }),
        h("div", { class: "bar-track" }, h("div", { class: counts[i] ? "bar" : "bar zero", style: `height: ${Math.round((counts[i] / most) * 100)}%` })),
        h("span", { class: "bar-label", text: band })))));
}

/* Concept heatmap: every student against every key idea, so gaps show at a glance. */
function ideaState(submission, column) {
  const item = submission.answers.find((a) => a.questionIndex === column.q);
  if (!item) return "none";
  const result = item.result;
  if ((result.recoveredIdx || []).includes(column.k)) return "half";
  return result.coveredIdx.includes(column.k) ? "yes" : "no";
}

function heatmap(submissions, assignment) {
  const multi = assignment.questions.length > 1;
  const columns = assignment.questions.flatMap((question, q) =>
    question.keyPoints.map((point, k) => ({ q, k, title: ideaTitle(point) })));
  const SYMBOL = { yes: "✓", half: "½", no: "✗", none: "–" };
  const WORDS = { yes: "explained", half: "explained only after the follow-up", no: "missed", none: "not answered" };

  const head = h("tr", {},
    h("th", { scope: "col", class: "name-col", text: "Student" }),
    columns.map((c) => h("th", { scope: "col", title: c.title }, h("span", { class: "col-title", text: multi ? `Q${c.q + 1}: ${c.title}` : c.title }))),
    h("th", { scope: "col", text: "AI score" }));
  const rows = submissions.map((s) => h("tr", {},
    h("th", { scope: "row", class: "name-col", text: s.studentName }),
    columns.map((c) => {
      const state = ideaState(s, c);
      return h("td", { class: `cell ${state}`, title: `${s.studentName}, ${c.title}: ${WORDS[state]}` },
        h("span", { "aria-hidden": "true", text: SYMBOL[state] }),
        h("span", { class: "sr-only", text: WORDS[state] }));
    }),
    h("td", { class: "cell-score", text: String(s.aiScore) })));
  const classRow = h("tr", { class: "class-row" },
    h("th", { scope: "row", class: "name-col", text: "Explained alone" }),
    columns.map((c) => {
      const answered = submissions.filter((s) => ideaState(s, c) !== "none");
      const alone = answered.filter((s) => ideaState(s, c) === "yes").length;
      const percent = answered.length ? Math.round((alone / answered.length) * 100) : 0;
      return h("td", { class: "cell-pct", title: `${percent}% explained "${c.title}" without help`, text: `${percent}%` });
    }),
    h("td", {}));

  const download = h("button", { class: "btn btn-ghost btn-sm", type: "button" }, "⬇ Download marks (CSV)");
  download.addEventListener("click", () => downloadMarks(submissions, assignment));
  const key = (state, label) => h("span", { class: "key" }, h("span", { class: `cell mini ${state}`, "aria-hidden": "true", text: SYMBOL[state] }), label);

  return h("div", { class: "card heat-card" },
    h("div", { class: "heat-head" },
      h("div", {},
        h("h3", { class: "card-title", text: "Who understood what" }),
        h("p", { class: "muted small", text: "Each row is a student, each column a key idea. Hover a cell for details." })),
      download),
    h("div", { class: "heat-key" }, key("yes", "Explained"), key("half", "Only after follow-up"), key("no", "Missed")),
    h("div", { class: "heat-scroll" },
      h("table", { class: "heatmap" }, h("thead", {}, head), h("tbody", {}, rows), h("tfoot", {}, classRow))));
}

/* Marks as a spreadsheet file (opens in Excel or Google Sheets). */
function downloadMarks(submissions, assignment) {
  const cell = (value) => {
    const text = String(value ?? "");
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  const header = ["Student", "Roll", "Language", "Submitted", "AI score", "Final marks", "Understanding", "Ideas explained", "Flags"];
  const totalIdeas = assignment.questions.reduce((sum, q) => sum + q.keyPoints.length, 0);
  const lines = submissions.map((s) => {
    const explained = s.answers.reduce((sum, a) => sum + a.result.coveredIdx.length, 0);
    const flags = [...new Set(s.answers.flatMap((a) => a.result.flags || []))].join("; ");
    return [s.studentName, s.roll, LANGUAGE_NAMES[s.lang] || s.lang, formatWhen(s.createdAt), s.aiScore,
      s.teacherScore ?? "", { clear: "Clear", partial: "Partly clear", unclear: "Not clear yet" }[clarityForScore(s.aiScore)],
      `${explained}/${totalIdeas}`, flags].map(cell).join(",");
  });
  const csv = "﻿" + [header.join(","), ...lines].join("\r\n"); // BOM so Excel shows Hindi names correctly
  const link = h("a", { href: URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" })),
    download: `${assignment.title.replace(/[^\w\- ]+/g, "").trim() || "marks"} - marks.csv` });
  document.body.append(link);
  link.click();
  setTimeout(() => {
    URL.revokeObjectURL(link.href);
    link.remove();
  }, 1000);
}

function submissionCard(submission, assignment) {
  const isOpen = teacher.open.has(submission.id);
  const details = h("div", { class: isOpen ? "sub-details" : "sub-details hidden" },
    submission.answers.map((item) => answerBlock(item, assignment)),
    reviewForm(submission));
  const flags = [...new Set(submission.answers.flatMap((a) => a.result.flags || []))];
  const meta = [submission.roll ? `Roll ${submission.roll}` : "", formatWhen(submission.createdAt),
    LANGUAGE_NAMES[submission.lang] || submission.lang].filter(Boolean).join(", ");
  const hasFinal = submission.teacherScore !== null && submission.teacherScore !== undefined;

  const head = h("button", { class: "sub-head", type: "button", "aria-expanded": String(isOpen) },
    h("div", { class: "who" },
      h("strong", { text: submission.studentName }, submission.sample ? h("span", { class: "tag", text: "sample" }) : null),
      h("span", { class: "muted small", text: meta })),
    h("div", { class: "head-right" },
      flags.length ? h("span", { class: "badge badge-warn", title: flags.join(", "), text: flags.length === 1 ? "1 flag" : `${flags.length} flags` }) : null,
      clarityBadge(clarityForScore(submission.aiScore)),
      h("span", { class: "score", text: `${submission.aiScore}/10` }),
      hasFinal ? h("span", { class: "badge badge-brand", text: `Final ${submission.teacherScore}` }) : null));
  head.addEventListener("click", () => {
    const nowOpen = !details.classList.toggle("hidden");
    head.setAttribute("aria-expanded", String(nowOpen));
    if (nowOpen) teacher.open.add(submission.id);
    else teacher.open.delete(submission.id);
  });
  return h("article", { class: "card sub-card" }, head, details);
}

function answerLabel(name, input, seconds) {
  const details = [INPUT_WORDS[input || "voice"], seconds ? formatSeconds(seconds) : ""].filter(Boolean).join(", ");
  return `${name} (${details})`;
}

function answerBlock(item, assignment) {
  const question = assignment.questions[item.questionIndex];
  const titles = question.keyPoints.map(ideaTitle);
  const result = item.result;
  const examiner = { ai: "AI examiner", demo: "Keyword check", "demo-fallback": "Keyword check (AI unavailable)" }[result.mode] || "Examiner";
  return h("div", { class: "qa" },
    h("h3", { text: `Q${item.questionIndex + 1}. ${question.text}` }),
    h("div", { class: "qa-label", text: answerLabel("Answer", item.answerInput, item.answerSeconds) }),
    h("div", { class: "quote", text: item.answer }),
    h("div", { class: "qa-label", text: "Follow-up asked by the AI examiner" }),
    h("div", { class: "quote asked", text: item.followUp || "(none)" }),
    h("div", { class: "qa-label", text: answerLabel("Follow-up answer", item.followUpInput, item.followUpSeconds) }),
    h("div", { class: "quote", text: item.followUpAnswer || "(no answer)" }),
    h("div", { class: "ideas" },
      result.coveredIdx.map((i) => {
        const hinted = (result.recoveredIdx || []).includes(i);
        return h("div", { class: hinted ? "idea hint" : "idea ok" }, icon("check"), titles[i],
          hinted ? h("span", { class: "tag", text: "only after the follow-up, half marks" }) : null);
      }),
      result.missingIdx.map((i) => h("div", { class: "idea miss" }, icon("cross"), titles[i]))),
    result.teacherNote ? h("p", { class: "ai-note" }, h("strong", { text: `${examiner}: ` }), result.teacherNote) : null,
    (result.flags || []).length ? h("p", { class: "small muted", text: `Flags: ${result.flags.join(", ")}` }) : null);
}

function reviewForm(submission) {
  const scoreInput = h("input", {
    type: "number", min: 0, max: 10, step: 0.5, value: submission.teacherScore ?? "",
    placeholder: `AI: ${submission.aiScore}`, "aria-label": "Final marks out of 10",
  });
  const noteInput = h("input", { type: "text", maxlength: 300, value: submission.teacherNote || "", placeholder: "Note for the student (optional)" });
  const save = h("button", { class: "btn btn-primary btn-sm", type: "button", text: "Save final marks" });
  save.addEventListener("click", async () => {
    save.disabled = true;
    try {
      await API.patch(`/api/submissions/${submission.id}`, {
        teacherScore: scoreInput.value === "" ? null : Number(scoreInput.value),
        teacherNote: noteInput.value,
      });
      toast("Final marks saved", "ok");
      await loadResults(true);
    } catch (err) {
      toast(err.message, "bad");
    } finally {
      save.disabled = false;
    }
  });
  return h("div", { class: "review" },
    h("div", {}, h("label", { text: "Final marks / 10" }), scoreInput),
    h("div", {}, h("label", { text: "Note" }), noteInput),
    save);
}

/* ---------- assignment builder (with voice dictation) ---------- */

function dictateButton(target, languageSelect, joiner) {
  const button = h("button", { class: "btn btn-ghost btn-sm dictate", type: "button" }, icon("mic"), "Dictate");
  let recorder = null;
  const show = (mode) => {
    button.classList.toggle("listening", mode === "listening");
    button.disabled = mode === "writing";
    button.replaceChildren(icon(mode === "listening" ? "stop" : "mic"), { idle: "Dictate", listening: "Stop", writing: "Writing…" }[mode]);
  };
  const insert = (said) => {
    if (said) target.value = target.value.trim() ? `${target.value.trim()}${joiner}${said}` : said;
  };
  button.addEventListener("click", async () => {
    if (recorder && recorder.isListening()) {
      recorder.stop(); // onStop below inserts the words
      return;
    }
    if (!Voice.supported()) return toast("Voice dictation needs Google Chrome.", "warn");
    const health = await getHealth();
    const ai = Boolean(health && health.transcription === "ai");
    const lang = languageSelect.value;
    const rec = Voice.createRecorder({
      lang,
      record: ai, // with an AI key the recording is transcribed word for word
      onChange: (s) => {
        if (s.listening) show("listening");
        if (s.error) toast(s.error, "bad");
      },
      onStop: async (audioReady) => {
        show("writing");
        try {
          await audioReady;
          await rec.waitUntilStopped();
          let said = rec.text();
          if (ai && rec.hasAudio()) {
            try {
              const reply = await API.post("/api/transcribe", { audio: await rec.audioBase64(), lang });
              if (reply && reply.text && reply.text.trim()) said = reply.text.trim();
            } catch (err) {
              toast(`Exact transcript unavailable, live text kept (${err.message.slice(0, 200)})`, "warn");
            }
          }
          insert(said);
        } finally {
          show("idle");
        }
      },
    });
    recorder = rec;
    rec.start();
  });
  return button;
}

function questionEditor(languageSelect, renumber) {
  const text = h("textarea", { class: "q-input", rows: 3, maxlength: 600, placeholder: "Type or dictate the question" });
  const points = h("textarea", {
    class: "kp-input", rows: 5,
    placeholder: "One key idea per line, for example:\nValue for negative time :: zero when t is less than zero / t शून्य से कम",
  });
  const remove = h("button", { class: "link-btn danger", type: "button", text: "Remove" });
  const block = h("div", { class: "q-editor card-inset" },
    h("div", { class: "row between" }, h("strong", { class: "q-num", text: "Question" }), remove),
    h("div", { class: "label-row" }, h("label", { text: "Question" }), dictateButton(text, languageSelect, " ")),
    text,
    h("div", { class: "label-row" }, h("label", { text: "Key ideas students must explain" }), dictateButton(points, languageSelect, "\n")),
    points,
    h("p", { class: "hint", text: "Write a short title before :: (students only see the title, so it never gives the answer away). Separate different ways of saying the same idea with /. Add Hindi phrasings if students may answer in Hindi." }));
  remove.addEventListener("click", () => {
    if (block.parentElement.children.length === 1) return toast("An assignment needs at least one question.", "warn");
    block.remove();
    renumber();
  });
  return block;
}

function renderBuilder() {
  const form = $("#builder");
  const title = h("input", { id: "b-title", maxlength: 120, placeholder: "e.g. Fourier Series basics" });
  const subject = h("input", { id: "b-subject", maxlength: 80, placeholder: "e.g. Signals & Systems" });
  const language = h("select", { id: "b-lang" },
    h("option", { value: "en-IN", text: "English (India)" }),
    h("option", { value: "hi-IN", text: "हिंदी (Hindi)" }));
  const questions = h("div", { id: "b-questions" });
  const renumber = () => [...questions.children].forEach((block, i) => {
    block.querySelector(".q-num").textContent = `Question ${i + 1}`;
  });
  const addButton = h("button", { class: "btn btn-ghost", type: "button", text: "+ Add question" });
  addButton.addEventListener("click", () => {
    questions.append(questionEditor(language, renumber));
    renumber();
  });
  const saveButton = h("button", { class: "btn btn-primary", type: "submit", text: "Save assignment" });
  questions.append(questionEditor(language, renumber));
  renumber();

  form.replaceChildren(
    h("div", { class: "grid-2" },
      h("div", {}, h("label", { for: "b-title", text: "Title" }), title),
      h("div", {}, h("label", { for: "b-subject", text: "Subject" }), subject)),
    h("div", { class: "field" },
      h("label", { for: "b-lang", text: "Dictation language" }),
      language,
      h("p", { class: "hint", text: "Use the Dictate buttons to speak your questions and key ideas instead of typing them." })),
    questions,
    h("div", { class: "actions" }, addButton, saveButton));

  form.onsubmit = async (event) => {
    event.preventDefault();
    const payload = {
      title: title.value.trim(),
      subject: subject.value.trim(),
      questions: [...questions.children].map((block) => ({
        text: block.querySelector(".q-input").value.trim(),
        keyPoints: block.querySelector(".kp-input").value.split("\n").map((line) => line.trim()).filter(Boolean),
      })),
    };
    saveButton.disabled = true;
    try {
      const created = await API.post("/api/assignments", payload);
      toast("Assignment saved. Copy the student link and share it.", "ok");
      renderBuilder();
      setTab("results");
      await loadAssignments(created.id);
    } catch (err) {
      toast(err.message, "bad");
    } finally {
      saveButton.disabled = false;
    }
  };
}

/* ---------- start ---------- */

document.addEventListener("DOMContentLoaded", async () => {
  $("#tab-results").addEventListener("click", () => setTab("results"));
  $("#tab-new").addEventListener("click", () => setTab("new"));
  $("#asg-select").addEventListener("change", async (event) => {
    teacher.selectedId = event.target.value;
    teacher.open.clear();
    updateShareLink();
    try {
      await loadResults(true);
    } catch (err) {
      toast(err.message, "bad");
    }
  });
  $("#copy-link").addEventListener("click", async () => {
    const link = $("#share-link").value;
    try {
      await navigator.clipboard.writeText(link);
      toast("Student link copied", "ok");
    } catch (_) {
      $("#share-link").select();
      toast("Press Ctrl+C to copy the link", "warn");
    }
  });
  renderBuilder();
  try {
    await loadAssignments();
  } catch (err) {
    toast(err.message, "bad");
  }
  // New answers show up on their own (every 8 seconds) while this tab is open.
  teacher.timer = setInterval(() => {
    if (document.hidden || $("#panel-results").classList.contains("hidden")) return;
    loadResults(false).catch(() => {});
  }, 8000);
});
