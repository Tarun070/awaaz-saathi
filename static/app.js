// Awaaz Saathi front end: browser speech in, browser speech out, no framework.
"use strict";

const $ = (id) => document.getElementById(id);
const FORM_ICONS = { address_update: "🏠", ration_card: "🍚", old_age_pension: "👵" };

const state = {
  config: null,
  lang: "hi",
  formId: null,
  sid: null,
  form: null,
  hidden: 0,
  listening: false,
  busy: false,
};

// ---------------------------------------------------------------- helpers

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Something went wrong (${res.status})`);
  return data;
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c != null) node.append(c);
  return node;
}

function speechTag() {
  const l = state.config.languages.find((x) => x.code === state.lang);
  return l ? l.speech : "hi-IN";
}

// ---------------------------------------------------------------- speaking

let voices = [];
function loadVoices() { voices = window.speechSynthesis ? speechSynthesis.getVoices() : []; }
if (window.speechSynthesis) { loadVoices(); speechSynthesis.onvoiceschanged = loadVoices; }

function pickVoice(tag) {
  const base = tag.split("-")[0];
  return voices.find((v) => v.lang === tag) || voices.find((v) => v.lang.replace("_", "-").startsWith(base));
}

function speak(text, onend) {
  if (!window.speechSynthesis || !text) { if (onend) onend(); return; }
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = speechTag();
  const v = pickVoice(u.lang);
  if (v) u.voice = v;
  u.rate = 0.9; // a little slower, easier to follow
  u.onend = () => onend && onend();
  u.onerror = () => onend && onend();
  speechSynthesis.speak(u);
}

// ---------------------------------------------------------------- listening

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognizer = null;

function setMicStatus(text, cls = "") {
  $("micStatus").innerHTML = text;
  $("micBtn").className = "mic " + cls;
}

function listen() {
  if (state.busy) return;
  if (state.config.demo_mode) { sendTurn(""); return; } // the demo plays its script
  if (!Recognition) { $("typeInput").focus(); return; }
  if (state.listening) { recognizer && recognizer.stop(); return; }
  if (window.speechSynthesis) speechSynthesis.cancel();

  recognizer = new Recognition();
  recognizer.lang = speechTag();
  recognizer.interimResults = true;
  recognizer.continuous = false;
  recognizer.maxAlternatives = 1;
  let finalText = "";

  recognizer.onstart = () => { state.listening = true; setMicStatus("Listening… speak now · <span class='hi'>बोलिए…</span>", "on"); };
  recognizer.onresult = (e) => {
    let interim = "";
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const r = e.results[i];
      if (r.isFinal) finalText += r[0].transcript; else interim += r[0].transcript;
    }
    $("interim").textContent = finalText + interim;
  };
  recognizer.onerror = (e) => {
    const msg = e.error === "not-allowed" ? "Microphone permission was refused. Allow it in the address bar, or type instead."
      : e.error === "no-speech" ? "I didn't hear anything. Press the mic and try again."
      : `Voice input error: ${e.error}. You can type instead.`;
    setMicStatus(msg);
  };
  recognizer.onend = () => {
    state.listening = false;
    $("interim").textContent = "";
    if (finalText.trim()) sendTurn(finalText.trim());
    else if (!state.busy) setMicStatus("Press the mic and speak · <span class='hi'>माइक दबाकर बोलिए</span>");
  };
  recognizer.start();
}

// ---------------------------------------------------------------- setup screen

function renderSetup() {
  const langs = $("langs");
  langs.innerHTML = "";
  for (const l of state.config.languages) {
    langs.append(el("button", {
      class: "chip" + (l.code === state.lang ? " selected" : ""), role: "radio",
      "aria-checked": l.code === state.lang ? "true" : "false",
      onclick: () => { state.lang = l.code; renderSetup(); },
    }, l.name));
  }
  if (state.config.demo_mode) {
    langs.append(el("p", { class: "fine" }, "The demo conversation is in Hindi. With an API key, every language above works."));
  }
  const forms = $("forms");
  forms.innerHTML = "";
  for (const f of state.config.forms) {
    forms.append(el("button", {
      class: "form-card" + (f.id === state.formId ? " selected" : ""), role: "radio",
      "aria-checked": f.id === state.formId ? "true" : "false",
      onclick: () => { state.formId = f.id; renderSetup(); },
    },
    el("span", { class: "icon" }, FORM_ICONS[f.id] || "📄"),
    el("span", { class: "t-hi hi" }, f.title_hi),
    el("span", { class: "t-en" }, f.title_en),
    el("span", { class: "purpose" }, f.purpose)));
  }
  $("startBtn").disabled = !state.formId;
}

async function start() {
  $("startBtn").disabled = true;
  try {
    const data = await api("/api/sessions", { method: "POST", body: { form_id: state.formId, lang: state.lang } });
    state.sid = data.session_id;
    state.lang = data.form.lang;
    state.hidden = 0;
    $("setup").hidden = true;
    $("fill").hidden = false;
    const f = state.config.forms.find((x) => x.id === state.formId);
    $("formTitle").textContent = `${FORM_ICONS[f.id] || "📄"} ${state.lang === "hi" ? f.title_hi : f.title_en}`;
    $("chat").innerHTML = "";
    $("readback").hidden = true;
    $("printLink").href = `/print/${state.sid}`;
    renderForm(data.form);
    say(data.greeting);
    setDemoNext(data.demo_next);
  } catch (e) {
    alertBox(e.message);
    $("startBtn").disabled = false;
  }
}

// ---------------------------------------------------------------- conversation

function bubble(who, text, extra) {
  const b = el("div", { class: `bubble ${who}` },
    el("div", { class: "who" }, who === "saathi" ? "🎙️ Saathi" : "🙂 You · आप"),
    el("div", { class: "text" }, text));
  if (who === "saathi") b.append(el("button", { class: "replay", title: "Hear again", onclick: () => speak(text) }, "🔊"));
  if (extra) b.append(extra);
  $("chat").append(b);
  $("chat").scrollTop = $("chat").scrollHeight;
}

function say(text) {
  bubble("saathi", text);
  if ($("autoSpeak").checked) {
    speak(text, () => { if ($("handsFree").checked && !state.form.complete) listen(); });
  }
}

function setDemoNext(line) {
  const b = $("demoNext");
  if (state.config.demo_mode && line) {
    b.hidden = false;
    b.textContent = `▶ Next demo line: “${line}”`;
  } else b.hidden = true;
}

async function sendTurn(text) {
  if (state.busy) return;
  state.busy = true;
  setMicStatus("Thinking… · <span class='hi'>समझ रहे हैं…</span>", "busy");
  try {
    const r = await api("/api/turn", { method: "POST", body: { session_id: state.sid, text } });
    const note = r.numbers_hidden
      ? el("div", { class: "note" }, `🔒 ${r.numbers_hidden} number(s) hidden from the AI`)
      : null;
    bubble("person", r.heard, note);
    state.hidden += r.numbers_hidden;
    renderForm(r.form, r.accepted.map((a) => a.field_id), r.rejected.map((x) => x.field_id));
    say(r.reply);
    setDemoNext(r.demo_next);
    if (r.wants_to_review && r.complete) setTimeout(() => readBack(true), 400);
  } catch (e) {
    bubble("saathi", "⚠️ " + e.message);
  } finally {
    state.busy = false;
    setMicStatus("Press the mic and speak · <span class='hi'>माइक दबाकर बोलिए</span>");
  }
}

// ---------------------------------------------------------------- the form

function renderForm(form, changed = [], failed = []) {
  state.form = form;
  const list = $("fields");
  list.innerHTML = "";
  const required = form.fields.filter((f) => f.required);
  const done = required.filter((f) => !f.missing).length;
  $("progressBar").style.width = `${Math.round((100 * done) / Math.max(1, required.length))}%`;

  for (const f of form.fields) {
    const cls = ["field"];
    if (f.value) cls.push("filled");
    if (f.confidence === "low") cls.push("unsure");
    if (changed.includes(f.id)) cls.push("flash");
    if (failed.includes(f.id)) cls.push("failed");
    const label = el("div", { class: "label" },
      f.label, f.label !== f.label_en ? el("small", {}, f.label_en) : null,
      f.required ? null : el("small", { class: "opt" }, " (optional)"));
    const value = el("div", { class: "value" },
      f.value || "—",
      f.sensitive && f.value ? el("span", { class: "lock-mini", title: "Hidden from the AI" }, " 🔒") : null,
      f.confidence === "low" ? el("span", { class: "check-me" }, " please check") : null);
    const editBtn = el("button", { class: "edit", title: "Type a correction", onclick: () => editField(f, li) }, "✏️");
    const li = el("li", { class: cls.join(" "), "data-id": f.id }, label, value, editBtn);
    list.append(li);
  }

  const w = $("warnings");
  w.innerHTML = "";
  for (const msg of form.warnings) w.append(el("p", { class: "warn-box" }, "⚠️ " + msg));

  $("confirmBtn").disabled = !form.complete || form.confirmed;
  $("confirmBtn").innerHTML = form.confirmed ? "✅ Confirmed · <span class='hi'>पक्का</span>" : "✅ All correct · <span class='hi'>सब सही है</span>";
  const badge = $("privacyBadge");
  badge.hidden = !state.hidden;
  badge.textContent = `🔒 ${state.hidden} number(s) never sent to AI`;
}

function editField(f, li) {
  const input = f.kind === "choice"
    ? el("select", {}, el("option", { value: "" }, "—"), ...f.choices.map((c) => el("option", { value: c, selected: f.value === c }, c)))
    : el("input", { type: "text", value: f.sensitive ? "" : f.value, placeholder: f.sensitive ? "Type the full number" : f.label_en });
  const save = el("button", { class: "secondary" }, "Save");
  const box = el("form", { class: "edit-box" }, input, save);
  box.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const r = await api("/api/edit", { method: "POST", body: { session_id: state.sid, field_id: f.id, value: input.value } });
      renderForm(r.form, [f.id]);
    } catch (err) {
      box.append(el("div", { class: "err" }, err.message));
    }
  });
  li.querySelector(".value").replaceWith(box);
  input.focus();
}

async function readBack(auto = false) {
  try {
    const r = await api(`/api/readback/${state.sid}`);
    const panel = $("readback");
    panel.hidden = false;
    panel.innerHTML = "";
    panel.append(el("h3", {}, "🔊 Listen and check · ", el("span", { class: "hi" }, "सुनिए और जाँचिए")));
    const ol = el("ol");
    r.lines.forEach((line) => ol.append(el("li", { "data-id": line.field_id }, el("b", {}, line.label + ": "), line.value)));
    panel.append(ol);
    if (r.missing.length) panel.append(el("p", { class: "warn-box" }, "Still empty: " + r.missing.map((m) => m.label).join(", ")));
    panel.append(el("p", { class: "closing" }, r.closing));
    panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    speakLines(r.lines, r.closing, ol);
  } catch (e) {
    if (!auto) bubble("saathi", "⚠️ " + e.message);
  }
}

function speakLines(lines, closing, ol) {
  // Read one line at a time and highlight it, so the person can follow along.
  let i = 0;
  const next = () => {
    ol.querySelectorAll("li").forEach((li) => li.classList.remove("speaking"));
    if (i < lines.length) {
      const li = ol.children[i];
      li.classList.add("speaking");
      speak(lines[i++].speak, next);
    } else speak(closing, () => { if ($("handsFree").checked) listen(); });
  };
  next();
}

async function confirmForm() {
  try {
    const r = await api(`/api/confirm/${state.sid}`, { method: "POST" });
    renderForm(r.form);
    const msg = state.lang === "hi"
      ? "बहुत अच्छा! फ़ॉर्म पक्का हो गया। प्रैक्टिस कॉपी छापकर अपने नज़दीकी जन सेवा केंद्र (CSC) ले जाइए। याद रखिए, OTP या PIN किसी को मत बताइए।"
      : "Great! The form is confirmed. Print the practice copy and take it to your nearest Common Service Centre (CSC). Never share an OTP or PIN with anyone.";
    say(msg);
  } catch (e) {
    bubble("saathi", "⚠️ " + e.message);
  }
}

async function forget() {
  if (state.sid) await api(`/api/sessions/${state.sid}`, { method: "DELETE" }).catch(() => {});
  if (window.speechSynthesis) speechSynthesis.cancel();
  state.sid = null;
  state.form = null;
  $("fill").hidden = true;
  $("setup").hidden = false;
  renderSetup();
}

function alertBox(msg) {
  const p = el("p", { class: "warn-box" }, "⚠️ " + msg);
  $("setup").append(p);
  setTimeout(() => p.remove(), 8000);
}

// ---------------------------------------------------------------- start up

async function init() {
  state.config = await api("/api/config");
  if (state.config.demo_mode) {
    $("demoBadge").hidden = false;
    $("demoBanner").hidden = false;
  }
  if (!Recognition && !state.config.demo_mode) {
    $("noVoice").hidden = false;
    $("micBtn").disabled = true;
  }
  renderSetup();
  $("startBtn").onclick = start;
  $("micBtn").onclick = listen;
  $("demoNext").onclick = () => sendTurn("");
  $("readBtn").onclick = () => readBack(false);
  $("confirmBtn").onclick = confirmForm;
  $("forgetBtn").onclick = forget;
  $("typeForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const text = $("typeInput").value.trim();
    if (!text && !state.config.demo_mode) return;
    $("typeInput").value = "";
    sendTurn(text);
  });
}

init().catch((e) => document.body.prepend(el("p", { class: "warn-box" }, "Could not start: " + e.message)));
