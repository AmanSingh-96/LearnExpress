/* Teacher dashboard: class insights, each student's spoken answers, final marks,
   and an assignment builder where questions can be dictated by voice. */

const teacher = {
  assignments: [],
  selectedId: new URLSearchParams(location.search).get("a") || "",
  open: new Set(), // submissions whose details are expanded
  signature: "", // changes when a new answer arrives or marks are saved
  timer: null,
};

const LANGUAGE_NAMES = { "en-IN": "English", "hi-IN": "हिंदी" };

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
    h("option", { value: a.id, text: `${a.title}${a.subject ? ` · ${a.subject}` : ""} (${a.submissionCount})` })));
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
  renderInsights(data.insights);
  $("#submissions").replaceChildren(...data.submissions.map((s) => submissionCard(s, data.assignment)));
}

function stat(label, value, extraClass) {
  return h("div", { class: extraClass ? `stat ${extraClass}` : "stat" },
    h("span", { class: "stat-label", text: label }),
    h("div", { class: "stat-value", text: value }));
}

function renderInsights(insights) {
  const box = $("#insights");
  if (!insights.count) {
    box.replaceChildren(h("div", { class: "empty", text: "No answers yet. Copy the student link above and share it with your class." }));
    return;
  }
  const missed = h("div", { class: "stat wide" },
    h("span", { class: "stat-label", text: "Ideas the class missed most" }),
    insights.mostMissed.length
      ? h("ol", { class: "missed-list" }, insights.mostMissed.map((m) =>
          h("li", {}, h("strong", { text: m.label }), ` · Q${m.question} · missed by ${m.percent}% of the class`)))
      : h("p", { class: "muted", text: "Nobody missed a key idea." }));
  box.replaceChildren(
    stat("Answers", String(insights.count)),
    stat("Average AI score", `${insights.averageScore}/10`),
    stat("Clear understanding", `${insights.clearPercent}%`),
    missed
  );
}

function submissionCard(submission, assignment) {
  const isOpen = teacher.open.has(submission.id);
  const details = h("div", { class: isOpen ? "sub-details" : "sub-details hidden" },
    submission.answers.map((item) => answerBlock(item, assignment)),
    reviewForm(submission));
  const flags = [...new Set(submission.answers.flatMap((a) => a.result.flags || []))];
  const meta = [submission.roll ? `Roll ${submission.roll}` : "", formatWhen(submission.createdAt),
    LANGUAGE_NAMES[submission.lang] || submission.lang].filter(Boolean).join(" · ");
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

function answerBlock(item, assignment) {
  const question = assignment.questions[item.questionIndex];
  const titles = question.keyPoints.map(ideaTitle);
  const result = item.result;
  const examiner = { ai: "AI examiner", demo: "Keyword check", "demo-fallback": "Keyword check (AI unavailable)" }[result.mode] || "Examiner";
  return h("div", { class: "qa" },
    h("h3", { text: `Q${item.questionIndex + 1}. ${question.text}` }),
    h("div", { class: "qa-label", text: `Spoken answer · ${formatSeconds(item.answerSeconds)}` }),
    h("div", { class: "quote", text: item.answer }),
    h("div", { class: "qa-label", text: "Follow-up asked" }),
    h("div", { class: "quote follow", text: item.followUp || "(none)" }),
    h("div", { class: "qa-label", text: `Follow-up answer · ${formatSeconds(item.followUpSeconds)}` }),
    h("div", { class: "quote follow", text: item.followUpAnswer || "(no answer)" }),
    h("div", { class: "ideas" },
      result.coveredIdx.map((i) => {
        const hinted = (result.recoveredIdx || []).includes(i);
        return h("div", { class: hinted ? "idea hint" : "idea ok" }, icon("check"), titles[i],
          hinted ? h("span", { class: "tag", text: "only after follow-up · half marks" }) : null);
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
  let wasListening = false;
  button.addEventListener("click", () => {
    if (!Voice.supported()) return toast("Voice dictation needs Google Chrome.", "warn");
    if (recorder && recorder.isListening()) return recorder.stop();
    wasListening = false;
    recorder = Voice.createRecorder({
      lang: languageSelect.value,
      onChange: (s) => {
        button.classList.toggle("listening", s.listening);
        button.replaceChildren(icon(s.listening ? "stop" : "mic"), s.listening ? "Stop" : "Dictate");
        if (s.error) toast(s.error, "bad");
        if (wasListening && !s.listening) {
          const said = recorder.text();
          if (said) target.value = target.value.trim() ? `${target.value.trim()}${joiner}${said}` : said;
        }
        wasListening = s.listening;
      },
    });
    recorder.start();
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
