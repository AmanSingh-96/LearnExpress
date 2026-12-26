/* The teacher's page: who needs a look first, a map of who understood what, every viva with the
   student's own words as evidence, one-tap corrections, and a form for new assignments. */

const LANGUAGE = { "en-IN": "English / Hinglish", "hi-IN": "हिंदी" };
const HOW = { voice: "spoken", edited: "spoken, then edited", typed: "typed" };
const room = { data: null, id: new URLSearchParams(location.search).get("a") || "", results: null, seen: "" };

/* ---------- loading ---------- */

async function load() {
  room.data = await API.get("/api/class");
  const list = room.data.assignments;
  if (!list.some((a) => a.id === room.id)) room.id = (list.find((a) => a.answers) || list[0] || {}).id || "";
  renderHead();
  await loadResults(true);
}

async function loadResults(force) {
  if (!room.id) {
    $("#results").replaceChildren(h("div", { class: "sheet empty" }, h("h2", { text: "No assignments yet" }), h("p", { text: "Make your first one. It takes about two minutes." }),
      h("button", { class: "btn primary", type: "button", style: "margin-top: 18px", onclick: () => tab("new") }, icon("plus"), "New assignment")));
    return;
  }
  const results = await API.get(`/api/assignments/${room.id}/results`);
  const seen = results.vivas.map((v) => v.id + v.final + JSON.stringify(v.body.voice || "")).join();
  if (!force && seen === room.seen) return;
  if (!force && room.results && results.vivas.length > room.results.vivas.length) toast("A new viva has arrived", "ok");
  Object.assign(room, { results, seen });
  renderResults();
}

function renderHead() {
  const { data } = room;
  $("#class-name").textContent = data.demo ? "Practice class" : data.name;
  $("#practice-note").hidden = !data.demo;
  const select = $("#assignment");
  select.replaceChildren(...data.assignments.map((a) => h("option", { value: a.id, text: `${a.title}, ${a.answers} ${a.answers === 1 ? "viva" : "vivas"}` })));
  select.value = room.id;
}

function tab(name) {
  for (const part of ["class", "new"]) {
    $(`#tab-${part}`).setAttribute("aria-selected", String(part === name));
    $(`#panel-${part}`).hidden = part !== name;
  }
  if (name === "new") renderBuilder();
}

/* ---------- the class ---------- */

function renderResults() {
  const { insights, vivas, assignment } = room.results;
  const box = $("#results");
  if (!insights.count) {
    box.replaceChildren(h("div", { class: "sheet empty" }, h("h2", { text: "No vivas yet" }),
      h("p", { text: "Show the QR code in class or send the link. Results appear here by themselves." }),
      h("div", { class: "row", style: "justify-content: center; margin-top: 18px" },
        h("button", { class: "btn primary", type: "button", onclick: share }, icon("qr"), "Share with students"),
        h("a", { class: "btn quiet", href: `/student?a=${room.id}`, text: "Try it as a student" }))));
    return;
  }
  const { agreement, courseOutcomes: outcomes, levels } = insights;
  box.replaceChildren(...[
    h("div", { class: "numbers" },
      number(insights.count, insights.count === 1 ? "viva" : "vivas"),
      number(`${insights.average}/10`, "average"),
      number(levels.clear, "understood clearly"),
      number(levels.unclear, "need help"),
      agreement.checked ? number(`${agreement.percent}%`, `agreement with you on ${agreement.checked} checked ideas`) : null),
    insights.look.length ? [
      h("div", { class: "section-head" }, h("h2", { text: `Look at ${insights.look.length === 1 ? "this one" : `these ${insights.look.length}`} first` }),
        h("p", { class: "dim", text: `The other ${insights.count - insights.look.length} are clear cases.` })),
      h("ul", { class: "look" }, insights.look.map((item) => h("li", {}, h("button", { type: "button", onclick: () => openViva(item.id) },
        h("strong", { text: item.student }),
        h("ul", { class: "reasons" }, item.reasons.map((r) => h("li", { text: r }))),
        h("span", { class: "dim small", text: `${vivas.find((v) => v.id === item.id).final}/10` })))))] : null,
    h("div", { class: "section-head" }, h("h2", { text: "Who understood what" }),
      h("button", { class: "btn quiet small", type: "button", onclick: download }, "Download marks (CSV)")),
    h("div", { class: "sheet" }, map(assignment, vivas, insights),
      h("div", { class: "key", style: "margin-top: 14px" }, [["full", "explained"], ["half", "after a question, or partly"], ["none", "missed or wrong"]].map(([kind, words]) =>
        h("span", {}, h("i", { class: `sign ${kind}`, "aria-hidden": "true", text: SIGN[kind] }), words)))),
    outcomes.length ? [
      h("div", { class: "section-head" }, h("h2", { text: "Course outcomes" }), h("p", { class: "dim", text: "Students with 6 marks or more, for your attainment sheet" })),
      h("div", { class: "sheet" }, h("ul", { class: "co-list" }, outcomes.map((o) => h("li", {},
        h("strong", { text: o.co }), h("div", { class: "meter" }, h("i", { style: `width: ${o.percent}%` })), h("span", { text: `${o.reached} of ${o.students} (${o.percent}%)` })))))] : null,
    h("div", { class: "row wrap", style: "margin-top: 34px" },
      agreement.checked ? h("a", { class: "btn quiet small", href: `/api/assignments/${room.id}/labels`, text: "Export checked answers for the benchmark" }) : null,
      h("button", { class: "btn quiet small", type: "button", onclick: removeAssignment }, icon("trash"), "Delete this assignment")),
  ].flat().filter(Boolean));
}

function number(value, words) {
  return h("div", {}, h("strong", { text: String(value) }), h("span", { class: "dim", text: words }));
}

const shareOf = (outcome) => room.results.outcomes[outcome].share;
const ended = (result, i) => (result.corrected || {})[i] || result.outcomes[i];

function map(assignment, vivas, insights) {
  const many = assignment.questions.length > 1;
  const sorted = [...vivas].sort((a, b) => a.final - b.final);
  return h("div", { class: "map-scroll" }, h("table", { class: "map" },
    h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "Student" }),
      insights.ideas.map((i) => h("th", { scope: "col", text: many ? `Q${i.question + 1}: ${i.title}` : i.title })), h("th", { scope: "col", text: "Marks" }))),
    h("tbody", {}, sorted.map((v) => h("tr", { onclick: () => openViva(v.id) },
      h("td", {}, h("button", { class: "name", type: "button", text: v.student })),
      insights.ideas.map((idea) => {
        const result = v.body.results[idea.question];
        const outcome = ended(result, idea.idea);
        const kind = shareKind(shareOf(outcome));
        const words = room.results.outcomes[outcome].text;
        return h("td", { class: `cell ${kind}${(result.corrected || {})[idea.idea] ? " changed" : ""}`, title: words }, h("span", { "aria-hidden": "true", text: SIGN[kind] }), h("span", { class: "sr-only", text: words }));
      }),
      h("td", { class: "score", text: String(v.final) })))),
    h("tfoot", {}, h("tr", {}, h("td", { text: "Class" }), insights.ideas.map((i) => h("td", {}, `${i.percent}%`, h("div", { class: "meter" }, h("i", { style: `width: ${i.percent}%` })))), h("td", {})))));
}

function download() {
  const { vivas, assignment, insights } = room.results;
  const cell = (value) => (/[",\n]/.test(String(value)) ? `"${String(value).replace(/"/g, '""')}"` : String(value));
  const head = ["Roll", "Student", "Marks", "Marks by the rule", ...insights.ideas.map((i) => `Q${i.question + 1} ${i.title}`), "Look at", "Note"];
  const rows = vivas.map((v) => [v.roll, v.student, v.final, v.score, ...insights.ideas.map((i) => shareOf(ended(v.body.results[i.question], i.idea))),
    ((insights.look.find((l) => l.id === v.id) || {}).reasons || []).join("; "), (v.body.review || {}).note || ""]);
  const file = new Blob(["\ufeff" + [head, ...rows].map((r) => r.map(cell).join(",")).join("\r\n")], { type: "text/csv;charset=utf-8" });
  const link = h("a", { href: URL.createObjectURL(file), download: `${assignment.title.replace(/[^\w\- ]+/g, "").trim() || "marks"}.csv` });
  document.body.append(link);
  link.click();
  setTimeout(() => link.remove(), 500);
}

async function removeAssignment(event) {
  const button = event.currentTarget;
  if (button.dataset.sure !== "yes") { // two taps instead of a browser dialog
    button.dataset.sure = "yes";
    button.lastChild.textContent = `Tap again to delete it with ${room.results.insights.count} vivas`;
    setTimeout(() => {
      button.dataset.sure = "";
      button.lastChild.textContent = "Delete this assignment";
    }, 4000);
    return;
  }
  await API.remove(`/api/assignments/${room.id}`);
  room.id = "";
  toast("Assignment deleted", "ok");
  load();
}

/* ---------- one viva ---------- */

function openViva(id) {
  const viva = room.results.vivas.find((v) => v.id === id);
  const { assignment, insights } = room.results;
  const reasons = (insights.look.find((l) => l.id === id) || {}).reasons || [];
  const corrections = viva.body.results.map((r) => ({ ...(r.corrected || {}) }));
  const dialog = $("#viva");
  const review = viva.body.review || {};
  const marks = h("input", { type: "number", id: "final", min: 0, max: 10, step: 0.5, value: review.score ?? "", placeholder: String(viva.score) });
  const note = h("input", { type: "text", id: "note", maxlength: 300, value: review.note || "", placeholder: "The student sees this on the result page" });
  const save = h("button", { class: "btn primary", type: "button", text: "Save and mark as checked" });
  save.addEventListener("click", async () => {
    save.disabled = true;
    try {
      await API.post(`/api/vivas/${id}/review`, { score: marks.value, note: note.value, corrections: Object.fromEntries(corrections.map((c, i) => [i, c])) });
      toast("Saved", "ok");
      dialog.close();
      await loadResults(true);
    } catch (error) {
      toast(error.message, "bad");
      save.disabled = false;
    }
  });
  const voice = viva.body.voice;
  dialog.replaceChildren(
    h("header", { class: "drawer-head" },
      h("div", { class: "grow" }, h("h2", { text: viva.student }),
        h("p", { class: "dim small", text: [viva.roll ? `Roll ${viva.roll}` : "", LANGUAGE[viva.lang], formatWhen(viva.created_at), viva.sample ? "sample" : ""].filter(Boolean).join(", ") })),
      h("span", { class: "big-score", text: `${viva.final}/10` }),
      h("button", { class: "close", type: "button", "aria-label": "Close", onclick: () => dialog.close() }, icon("cross"))),
    h("div", { class: "drawer-body" },
      reasons.length || voice ? h("section", { class: "sheet" }, h("h3", { text: reasons.length ? "Why to look" : "Voice" }),
        h("ul", { class: "why", style: "margin-top: 10px" }, reasons.map((r) => h("li", { text: r }))),
        voice ? h("p", { class: "dim small", style: "margin-top: 10px", text: `Voice check: first answer and follow-ups are ${Math.round(voice.likeness * 100)}% alike. ${voice.same ? "That is normal for one person." : "One person usually scores above 45%. It is a hint, not proof."}` }) : null) : null,
      ...assignment.questions.map((question, n) => questionBlock(viva, question, n, corrections[n])),
      h("section", { class: "sheet" }, h("h3", { text: "Your decision", style: "margin-bottom: 12px" }),
        h("div", { class: "final-form" }, h("div", {}, h("label", { for: "final", text: "Marks / 10" }), marks), h("div", {}, h("label", { for: "note", text: "Note" }), note), save))));
  dialog.showModal();
  dialog.scrollTop = 0;
}

function questionBlock(viva, question, n, corrections) {
  const state = viva.body.states[n];
  const result = viva.body.results[n];
  const talk = state.turns.flatMap((turn, k) => [
    h("p", { class: "q", text: turn.question }),
    h("div", { class: "a" }, marked(turn, question), h("footer", { text: delivery(turn, k, state) }))]);
  const rows = question.ideas.map((idea, i) => {
    const line = h("li", {});
    const draw = () => {
      const outcome = corrections[i] || result.outcomes[i];
      const kind = shareKind(shareOf(outcome));
      line.className = kind;
      line.replaceChildren(
        h("span", { class: "sign", "aria-hidden": "true", text: SIGN[kind] }),
        h("div", {}, h("strong", { text: idea.title }),
          h("p", { class: "dim small", text: corrections[i] ? `You changed this. The examiner had: ${room.results.outcomes[result.outcomes[i]].text.toLowerCase()}` : room.results.outcomes[outcome].text }),
          belief(state.beliefs.map((b) => b[i]))),
        h("div", { class: "fix", role: "group", "aria-label": `Correct ${idea.title}` }, [["own", "full"], ["partial", "half"], ["missed", "none"]].map(([value, look]) => h("button", {
          type: "button", class: look, "aria-pressed": String(kind === look), "aria-label": { full: "Full marks", half: "Half marks", none: "No marks" }[look], text: SIGN[look],
          onclick: () => {
            if (shareKind(shareOf(result.outcomes[i])) === look) delete corrections[i];
            else corrections[i] = value;
            draw();
          },
        }))));
    };
    draw();
    return line;
  });
  return h("section", { class: "sheet" },
    h("div", { class: "talk" }, talk),
    h("ul", { class: "ideas verdicts" }, rows));
}

/* The student's words, with the evidence for each idea highlighted. */
function marked(turn, question) {
  const spans = turn.readings.map((r, i) => ({ ...r, title: question.ideas[i].title })).filter((r) => r.end > r.start && r.status !== "absent").sort((a, b) => a.start - b.start);
  const nodes = [];
  let at = 0;
  for (const span of spans) {
    if (span.end <= at) continue;
    const from = Math.max(at, span.start);
    nodes.push(turn.answer.slice(at, from), h("mark", { class: span.status, title: `${span.title}: ${span.status}`, text: turn.answer.slice(from, span.end) }));
    at = span.end;
  }
  nodes.push(turn.answer.slice(at));
  return h("p", {}, nodes);
}

function delivery(turn) {
  const s = turn.speech || {};
  const words = turn.answer.trim().split(/\s+/).length;
  const parts = [HOW[turn.input || "voice"]];
  if (s.seconds) parts.push(formatSeconds(s.seconds));
  if (s.talk > 3) parts.push(`${Math.round((words / s.talk) * 60)} words a minute`);
  if (s.pauses !== undefined) parts.push(`${s.pauses} ${s.pauses === 1 ? "pause" : "pauses"}${s.longest >= 1.5 ? `, longest ${s.longest} s` : ""}`);
  if (turn.reader === "rules") parts.push("read by the rules");
  return parts.join(", ");
}

/* How sure the examiner was after each answer: a small line from 0 to 100%. */
function belief(values) {
  const x = (i) => (values.length < 2 ? 0 : (i / (values.length - 1)) * 80) + 2;
  const y = (v) => 20 - v * 18;
  const last = values[values.length - 1];
  const svg = `<svg viewBox="0 0 84 22" aria-hidden="true"><path d="M2 11H82" stroke="#dde3ec" stroke-dasharray="3 3"/><polyline fill="none" stroke="#2b4acb" stroke-width="2" stroke-linejoin="round" points="${values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}"/><circle cx="${x(values.length - 1)}" cy="${y(last).toFixed(1)}" r="3.2" fill="#2b4acb"/></svg>`;
  return h("span", { class: "belief", title: "The examiner's belief that the student understands this idea, after each answer" }, h("span", { svg }), `${Math.round(last * 100)}% sure`);
}

/* ---------- sharing ---------- */

function share() {
  const dialog = $("#share");
  const link = `${location.origin}/student?a=${room.id}`;
  const field = h("input", { readonly: true, value: link, "aria-label": "Student link", onfocus: (e) => e.target.select() });
  dialog.replaceChildren(
    h("div", { class: "row" }, h("h2", { class: "grow", text: "Scan to start" }), h("button", { class: "close", type: "button", "aria-label": "Close", onclick: () => dialog.close() }, icon("cross"))),
    h("p", { class: "dim", text: room.data.assignments.find((a) => a.id === room.id).title }),
    h("img", { src: `/api/assignments/${room.id}/qr.svg`, alt: "QR code of the student link", width: 340, height: 340 }),
    h("div", { class: "copy-row" }, field, h("button", { class: "btn primary", type: "button", onclick: () => copy(link) }, icon("copy"), "Copy")));
  dialog.showModal();
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("Copied", "ok");
  } catch (_) {
    toast("Select the link and copy it", "warn");
  }
}

function classSettings() {
  const dialog = $("#share");
  const link = `${location.origin}/teacher?key=${room.data.key}`;
  const name = h("input", { placeholder: "e.g. ECE 3rd year, Section B", maxlength: 80, "aria-label": "Class name" });
  const make = h("button", { class: "btn primary", type: "button", text: "Create class" });
  make.addEventListener("click", async () => {
    try {
      await API.post("/api/class", { name: name.value });
      dialog.close();
      room.id = "";
      await load();
      tab("new");
      toast("Class created. Save your teacher link from the Class menu.", "ok");
    } catch (error) {
      toast(error.message, "bad");
    }
  });
  dialog.replaceChildren(
    h("div", { class: "row" }, h("h2", { class: "grow", text: "Your class", style: "text-align: left" }), h("button", { class: "close", type: "button", "aria-label": "Close", onclick: () => dialog.close() }, icon("cross"))),
    h("div", { style: "text-align: left; display: grid; gap: 8px; margin-top: 10px" },
      h("p", { text: "There is no password. This private link opens this class on any device, so save it and don't share it." }),
      h("div", { class: "copy-row" }, h("input", { readonly: true, value: link, "aria-label": "Teacher link" }), h("button", { class: "btn quiet", type: "button", onclick: () => copy(link) }, icon("copy"), "Copy")),
      h("h3", { text: "Start a new, empty class", style: "margin-top: 20px" }),
      h("div", { class: "copy-row", style: "margin-top: 0" }, name, make)));
  dialog.showModal();
}

/* ---------- a new assignment ---------- */

function renderBuilder() {
  const title = h("input", { id: "b-title", maxlength: 120, placeholder: "e.g. Sampling Theorem" });
  const subject = h("input", { id: "b-subject", maxlength: 80, placeholder: "e.g. Signals & Systems" });
  const question = h("textarea", { id: "b-question", rows: 3, placeholder: "e.g. What does the sampling theorem say, and what goes wrong if we sample too slowly?" });
  const co = h("input", { id: "b-co", maxlength: 12, placeholder: "e.g. CO2" });
  const followups = h("select", { id: "b-followups" }, [1, 2, 3].map((n) => h("option", { value: n, text: `up to ${n}` })));
  followups.value = "2";
  const ideas = h("div", {});
  const add = (idea = {}) => ideas.append(ideaForm(idea));
  add();
  add();
  const suggest = h("button", { class: "btn small", type: "button" }, icon("spark"), "Suggest with AI");
  suggest.addEventListener("click", async () => {
    suggest.disabled = true;
    suggest.lastChild.textContent = "Thinking…";
    try {
      const reply = await API.post("/api/draft", { question: question.value });
      ideas.replaceChildren(...reply.ideas.map(ideaForm));
      toast("Check every line before you save. You know your class, the AI doesn't.", "ok");
    } catch (error) {
      toast(error.message, "warn");
    } finally {
      suggest.disabled = false;
      suggest.lastChild.textContent = "Suggest with AI";
    }
  });
  const save = h("button", { class: "btn primary big", type: "submit", text: "Create and share" });
  const form = h("form", { class: "builder", novalidate: true },
    h("section", { class: "sheet" },
      h("div", { class: "two" }, h("div", {}, h("label", { for: "b-title", text: "Title" }), title), h("div", {}, h("label", { for: "b-subject", text: "Subject" }), subject)),
      h("div", { class: "field-row" }, h("label", { for: "b-question", text: "Question" }), dictate(question)), question,
      h("div", { class: "two" }, h("div", {}, h("label", { for: "b-co" }, "Course outcome", h("span", { class: "dim", text: " optional" })), co), h("div", {}, h("label", { for: "b-followups", text: "Follow-up questions" }), followups))),
    h("section", { class: "sheet" },
      h("div", { class: "field-row", style: "align-items: center" }, h("h2", { text: "Key ideas" }), suggest),
      h("p", { class: "dim", style: "margin: 6px 0 14px", text: "What must a good answer explain? Students see only the title, and only when the examiner asks about it." }),
      ideas,
      h("button", { class: "btn quiet small", type: "button", onclick: () => add() }, icon("plus"), "Add a key idea")),
    h("div", {}, save));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    save.disabled = true;
    try {
      const { id } = await API.post("/api/assignments", {
        title: title.value, subject: subject.value, followups: followups.value,
        questions: [{ text: question.value, co: co.value, ideas: [...ideas.children].map((form) => form.read()) }],
      });
      room.id = id;
      tab("class");
      await load();
      share();
    } catch (error) {
      toast(error.message, "bad");
      save.disabled = false;
    }
  });
  $("#panel-new").replaceChildren(form);
}

let ideaCount = 0;
function ideaForm(idea) {
  const id = `idea-${++ideaCount}`;
  const title = h("input", { id: `${id}-t`, maxlength: 80, value: idea.title || "", placeholder: "e.g. The minimum rate" });
  const say = h("textarea", { id: `${id}-s`, rows: 3, placeholder: "One per line, short, as a student would say it.\nsampling frequency at least twice the highest frequency" });
  const mistakes = h("textarea", { id: `${id}-m`, rows: 2, placeholder: "e.g. sampling frequency is half of the highest frequency" });
  say.value = (idea.say || []).join("\n");
  mistakes.value = (idea.mistakes || []).join("\n");
  const box = h("div", { class: "idea-form" },
    h("label", { for: `${id}-t`, text: "Title" }), title,
    h("button", { class: "icon-btn remove", type: "button", "aria-label": "Remove this idea", onclick: () => box.remove() }, icon("trash")),
    h("label", { for: `${id}-s`, text: "Ways to say it" }), say,
    h("label", { for: `${id}-m` }, "Common mistakes", h("span", { class: "dim", text: " optional" })), mistakes);
  box.read = () => ({ title: title.value, say: say.value.split("\n"), mistakes: mistakes.value.split("\n") });
  return box;
}

/* Teachers can speak the question too. */
function dictate(target) {
  const button = h("button", { class: "btn small", type: "button" }, icon("mic"), "Dictate");
  let recorder = null;
  const label = (text, name) => button.replaceChildren(icon(name), text);
  button.addEventListener("click", async () => {
    if (recorder) return recorder.stop();
    const health = await getHealth();
    const needAudio = Boolean(health && health.speech !== "browser");
    const before = target.value.trim();
    const write = (text) => {
      target.value = [before, text].filter(Boolean).join(" ");
    };
    recorder = new Recorder("en-IN", {
      caption: write, level() {}, quiet() {}, problem: () => toast("The microphone could not be opened.", "bad"),
      stop: async () => {
        const done = recorder;
        label("Writing…", "mic");
        await done.finished;
        if (needAudio && done.heardSpeech) {
          try {
            write((await API.post("/api/dictate", { audio: done.wav(), lang: "en-IN" })).text);
          } catch (error) {
            toast(error.message, "warn");
          }
        }
        recorder = null;
        label("Dictate", "mic");
      },
    }, { needAudio });
    label("Stop", "stop");
    recorder.start();
  });
  return button;
}

/* ---------- start ---------- */

$("#tab-class").addEventListener("click", () => tab("class"));
$("#tab-new").addEventListener("click", () => tab("new"));
$("#assignment").addEventListener("change", (event) => {
  room.id = event.target.value;
  loadResults(true).catch((error) => toast(error.message, "bad"));
});
$("#share-button").addEventListener("click", () => room.id && share());
$("#class-button").addEventListener("click", classSettings);
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("click", (event) => event.target === dialog && dialog.close());
}
load().catch((error) => toast(error.message, "bad"));
setInterval(() => {
  if (!document.hidden && !document.querySelector("dialog[open]") && !$("#panel-class").hidden) loadResults(false).catch(() => {});
}, 8000);
