// MaatuMitra Voice: voice-first visit recording (prototype). Steps:
// patient -> confirm patient -> record visit -> confirm each critical item -> send -> doctor.
"use strict";

const $ = (id) => document.getElementById(id);
const EN = {
  which_patient: "Hello. Say the patient's name.",
  confirm_patient: "{name}, age {age}, {village}. Start the visit? Say \"haudu haudu\" (yes) or \"illa illa\" (no).",
  patient_not_found: "I could not find that patient. Please say the name again.",
  start_visit: "Tap the mic and tell me about the visit. Tap it again when you finish.",
  recording: "Recording. Speak normally. Tap the mic again when you finish.",
  mic_silent: "No sound came from the microphone. Check that the microphone is on.",
  didnt_hear: "I didn't hear anyone speaking. Please try again.",
  noisy: "It's noisy here. Move closer or go somewhere quieter.",
  confirm_item: "{item}. Correct? Say \"haudu haudu\" (yes) or \"illa illa\" (no).",
  yes_or_no: "Say \"haudu haudu\" (yes) or \"illa illa\" (no), or tap the buttons below.",
  say_again: "Please say that item again.",
  keypad: "Please type it instead.",
  nothing_found: "I found no medicine or symptom. Please record again.",
  ready_for_doctor: "The draft is ready. Tap Send to doctor.",
  all_confirmed: "Everything is confirmed. Tap Send to doctor.",
  dose_warning: "Please check: this dose is unusual ({why}). {item}. Correct? Say yes or no.",
  sent: "Sent to the doctor. Nothing is saved until the doctor approves.",
};
const SAMPLES = {
  patient: [["“ರೋಗಿಯ ಹೆಸರು ಲಕ್ಷ್ಮಿ” (name)", "patient-lakshmi.wav"]],
  yesno: [["“ಹೌದು ಸರಿ” (yes)", "answer-yes.wav"], ["“ಇಲ್ಲ ತಪ್ಪು” (no)", "answer-no.wav"]],
  record: [
    ["Medicine-name review (clean)", "visit-medicine-review.wav"],
    ["Two names, same words: amoxiclav (clean)", "visit-amoxiclav-choice.wav"],
    ["Visit: cefazolin (clean)", "visit-cefazolin-clean.wav"],
    ["Same visit, noisy", "visit-cefazolin-noisy.wav"],
    ["Cold, no antibiotic", "visit-cold-no-antibiotic.wav"],
    ["Unusual dose (5000 mg)", "visit-unusual-dose.wav"],
  ],
};
const S = {
  patients: [],
  role: "worker", lang: "kn", pack: null, status: null, step: "patient",
  patient: null, transcript: "", fields: [], suggestions: [], noisy: false, engine: "",
  queue: [], current: -1, tries: {}, audio: null, keypadField: null, changes: [], adding: false, editing: null,
};

// ------------------------------------------------------------------ helpers
const fmt = (t, v) => t.replace(/\{(\w+)\}/g, (_, k) => (v && v[k] !== undefined ? v[k] : ""));
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
async function api(path, opts = {}) {
  const headers = { "X-Demo-Role": S.role, ...(opts.headers || {}) };
  if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(opts.json); }
  const r = await fetch(path, { ...opts, headers });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.detail || data.error || r.statusText), { status: r.status, data });
  return data;
}

function say(key, vars, en = vars, quiet = false) {
  const local = fmt(S.pack.prompts[key], vars);
  const english = fmt(EN[key], en);
  $("prompt").textContent = local;
  $("prompt-en").textContent = S.lang === "en" ? "" : english;
  $("replay").onclick = () => speak(local, english);
  if (!quiet) speak(local, english);
}
const show = (key) => say(key, null, null, true); // text only: never talk while the mic is open
function speak(local, english) {
  if (!("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const voices = speechSynthesis.getVoices();
  const want = S.pack.bcp47.toLowerCase();
  const voice = voices.find((v) => v.lang.toLowerCase().replace("_", "-") === want)
    || voices.find((v) => v.lang.toLowerCase().startsWith(S.lang));
  const u = new SpeechSynthesisUtterance(voice ? local : english);
  u.lang = voice ? voice.lang : "en-IN";
  if (voice) u.voice = voice;
  u.rate = 0.95;
  speechSynthesis.speak(u);
}
function banner(text, bad = false) {
  $("banner").textContent = text;
  $("banner").className = "banner" + (bad ? " bad" : "") + (text ? "" : " hidden");
}

// ------------------------------------------------------------------ audio capture
class Recorder {
  async start(onLevel) {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: false } });
    this.ctx = new AudioContext();
    if (this.ctx.state === "suspended") await this.ctx.resume();
    this.peak = 0;
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.node = this.ctx.createScriptProcessor(4096, 1, 1);
    this.chunks = [];
    this.node.onaudioprocess = (e) => {
      const d = e.inputBuffer.getChannelData(0);
      this.chunks.push(new Float32Array(d));
      let s = 0; for (const x of d) { s += x * x; const a = Math.abs(x); if (a > this.peak) this.peak = a; }
      onLevel(Math.min(1, Math.sqrt(s / d.length) * 6));
    };
    src.connect(this.node); this.node.connect(this.ctx.destination);
  }
  async stop() {
    this.node.disconnect(); this.stream.getTracks().forEach((t) => t.stop());
    const rate = this.ctx.sampleRate; await this.ctx.close();
    this.silent = this.peak < 0.003; // the microphone sent (almost) nothing: muted or wrong device
    const n = this.chunks.reduce((a, c) => a + c.length, 0), all = new Float32Array(n);
    let o = 0; for (const c of this.chunks) { all.set(c, o); o += c.length; }
    return wav16k(all, rate);
  }
}
function wav16k(x, rate) {
  const ratio = rate / 16000, n = Math.floor(x.length / ratio), pcm = new Int16Array(n);
  for (let i = 0; i < n; i++) pcm[i] = Math.max(-1, Math.min(1, x[Math.floor(i * ratio)])) * 32767;
  const buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
  const w = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVEfmt "); v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 16000, true);
  v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  w(36, "data"); v.setUint32(40, n * 2, true); new Int16Array(buf, 44).set(pcm);
  return new Blob([buf], { type: "audio/wav" });
}

// ------------------------------------------------------------------ one listening turn
let rec = null, timerId = null, levels = [];
function showLevel(l = 0) { // null hides the bars
  const box = $("level");
  box.classList.toggle("hidden", l === null);
  if (l === null) { levels = []; return; }
  if (!levels.length) { levels = Array(40).fill(0); box.innerHTML = "<i></i>".repeat(40); }
  levels.push(l); levels.shift();
  levels.forEach((v, i) => (box.children[i].style.height = 4 + v * 40 + "px"));
}
async function micPressed() {
  if (rec) return finishRecording();
  if ("speechSynthesis" in window) speechSynthesis.cancel(); // stop talking before listening
  stopPlaying();
  if (S.status.speech.status !== "ready") { banner("The local Kannada speech model is not ready yet (" + S.status.speech.detail + "). Please wait a moment.", true); return; }
  rec = new Recorder();
  showLevel();
  try { await rec.start(showLevel); }
  catch (e) { rec = null; showLevel(null); banner("Microphone not available: " + e.message + ". You can use a sample recording below.", true); return; }
  $("mic").classList.add("recording"); $("mic").setAttribute("aria-label", "Stop recording");
  const t0 = Date.now();
  timerId = setInterval(() => {
    const s = Math.round((Date.now() - t0) / 1000);
    $("timer").textContent = "Recording " + s + " s. Tap again to stop";
    if (s >= (S.step === "record" ? 180 : 8)) finishRecording();
  }, 250);
  if (S.step === "record") show("recording");
}
async function finishRecording() {
  clearInterval(timerId); $("mic").classList.remove("recording"); $("mic").setAttribute("aria-label", "Start speaking"); showLevel(null);
  const r = rec; rec = null;
  const blob = await r.stop();
  $("timer").textContent = "Listening done";
  if (r.silent) {
    banner("No sound came from the microphone. Check it is not muted, and that Chrome uses the right microphone (click the microphone or lock icon in the address bar). You can also play a sample below.", true);
    say("mic_silent"); $("timer").textContent = "Tap the mic and speak"; return;
  }
  await handleAudio(blob);
}
async function useSample(file) {
  if (S.status.speech.status !== "ready") { banner("The local Kannada speech model is still loading. Try the sample in a moment.", true); return; }
  const blob = await (await fetch("/static/samples/" + file)).blob();
  await handleAudio(blob, file);
}
$("visit-wav").onchange = async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (file && S.lang === "kn" && S.step === "record") await handleAudio(file);
};
async function handleAudio(blob, sampleFile = null) {
  if ($("mic").disabled) return;
  $("visit-wav").disabled = true;
  $("mic").disabled = true; $("mic").classList.add("busy"); $("timer").textContent = "Understanding…";
  try {
    const res = await api("/api/transcribe?lang=kn&medicine_context=" + (S.step === "record"), { method: "POST", body: blob, headers: { "Content-Type": "audio/wav" } });
    if (S.step === "record") { S.audio = blob; S.audioUrl = null; S.sampleFile = sampleFile; }
    await heard(res);
  } catch (e) { banner(e.status === 503 ? "Speech model not ready: " + (e.data.detail || "") : "Could not understand the audio: " + e.message, true); }
  finally { $("visit-wav").disabled = false; $("mic").disabled = false; $("mic").classList.remove("busy"); $("timer").textContent = "Tap the mic and speak"; }
}
// ------------------------------------------------------------------ what was heard
async function heard(res) {
  banner("");
  if (!res.speech || !res.text.trim()) { say("didnt_hear"); return; }
  showHeard(res.words);
  if (res.noisy) { banner("Noisy recording (signal-to-noise about " + res.snr_db + " dB). Uncertain words are marked."); }
  if (S.step === "patient") return onPatient(res);
  if (S.step === "confirm_patient") return onPatientAnswer(res);
  if (S.step === "record") return onVisit(res);
  if (S.step === "confirm") return onItemAnswer(res);
  if (S.step === "repeat") return onItemRepeat(res);
}
function showHeard(words) {
  // An answer goes under the mic, so the visit's own words stay below its waveform.
  const answering = S.step === "confirm" || S.step === "repeat";
  if (!answering) $("heard-box").classList.remove("hidden");
  $("answer-heard").textContent = "";
  $(answering ? "answer-heard" : "heard").innerHTML = words.map((w) => (w.low ? `<span class="low" title="Not heard clearly">${esc(w.text)}</span>` : esc(w.text))).join(" ");
}

async function onPatient(res) {
  const { patient } = await api("/api/patient-match", { method: "POST", json: { text: res.text, lang: S.lang } });
  if (!patient) return say("patient_not_found");
  S.patient = patient; S.step = "confirm_patient"; setSamples();
  say("confirm_patient", { name: patient.names[S.lang] || patient.names.en, age: patient.age, village: patient.village },
    { name: patient.names.en, age: patient.age, village: patient.village });
}
async function onPatientAnswer(res) {
  const a = await answer(res.text);
  if (a === "unclear") return unclearAnswer(res.text);
  decidePatient(a);
}
function decidePatient(a) {
  banner("");
  if (a === "yes") { S.step = "record"; setSamples(); say("start_visit"); }
  else if (a === "no") { S.patient = null; S.step = "patient"; setSamples(); say("which_patient"); }
}
function unclearAnswer(text) {
  banner(`I heard “${text}”, which is not a clear yes or no. Say “ಹೌದು ಹೌದು” (yes) or “ಇಲ್ಲ ಇಲ್ಲ” (no), or tap Yes / No.`);
  say("yes_or_no");
}
function comparisonText(value) {
  return value.replace(/[\uFEFF\u200B]/g, "").normalize("NFC").replace(/[\u200C\u200D]/g, "")
    .replace(/[೦-೯]/g, ch => String(ch.codePointAt(0) - 0x0CE6)).toLowerCase().trim().replace(/\s+/gu, " ");
}
function editDistance(ref, hyp) {
  let previous = Array.from({length: hyp.length + 1}, (_, j) => j);
  for (let i = 1; i <= ref.length; i++) {
    const row = [i];
    for (let j = 1; j <= hyp.length; j++) row[j] = Math.min(previous[j] + 1, row[j-1] + 1, previous[j-1] + (ref[i-1] === hyp[j-1] ? 0 : 1));
    previous = row;
  }
  return previous[hyp.length];
}
function showComparison() {
  const ref = comparisonText($("reference-text").value);
  const output = $("reference-score");
  output.replaceChildren();
  if (!ref) return;
  for (const [label, text] of [["Raw transcript", S.visitRaw], ["Proposed reading", S.visitReading]]) {
    if (!text || (label === "Proposed reading" && text === S.visitRaw)) continue;
    const hyp = comparisonText(text);
    const words = ref.split(" "), chars = Array.from(ref);
    const w = editDistance(words, hyp ? hyp.split(" ") : []);
    const c = editDistance(chars, Array.from(hyp));
    const line = document.createElement("p");
    line.textContent = label + " · WER " + (100*w/words.length).toFixed(1) + "% (" + w + "/" + words.length + ") · CER " + (100*c/chars.length).toFixed(1) + "% (" + c + "/" + chars.length + ")";
    output.append(line);
  }
}
$("reference-text").oninput = showComparison;
$("reference-kind").onchange = async e => {
  const kind = e.target.value;
  if (!kind) { $("reference-text").value = ""; showComparison(); return; }
  const refs = await (await fetch("/static/samples/visit-medicine-review.references.json")).json();
  if (S.sampleFile === "visit-medicine-review.wav" && $("reference-kind").value === kind) {
    $("reference-text").value = refs[kind]; showComparison();
  }
};
async function onVisit(res) {
  const out = res.visit_draft || await api("/api/extract", { method: "POST", json: { text: res.text, lang: S.lang, words: res.words, medicine_candidates: res.medicine_candidates || [] } });
  S.visitRaw = res.text; S.visitReading = out.medicine_reading || res.text;
  $("comparison").classList.remove("hidden"); $("comparison").open = false;
  $("sample-reference").classList.toggle("hidden", S.sampleFile !== "visit-medicine-review.wav");
  $("reference-text").value = ""; $("reference-kind").value = ""; showComparison();
  $("medicine-reading").textContent = "";
  if (!out.fields.length && !out.suggestions.length) { say("nothing_found"); return; }
  S.transcript = res.text; S.fields = out.fields; S.suggestions = out.suggestions;
  showHeard(res.words);
  $("medicine-reading").textContent = out.medicine_reading && out.medicine_reading !== res.text
    ? "Proposed medicine spelling for review: " + out.medicine_reading : "";
  S.noisy = !!res.noisy; S.engine = res.engine || "";
  if (res.noisy) say("noisy");
  S.queue = S.fields.filter((f) => f.critical && !isPrefill(f)).map((f) => f.id); S.current = 0; S.tries = {};
  render(); nextItem(res.noisy ? 3500 : 0);
}
function nextItem(delay = 0) {
  if (S.current >= S.queue.length) {
    S.step = "done"; setSamples(); $("send").disabled = false; render();
    say("ready_for_doctor");
    return;
  }
  S.step = "confirm"; setSamples(); render();
  const f = field(S.queue[S.current]);
  const key = f.dose_warning ? "dose_warning" : "confirm_item";
  setTimeout(() => say(key, { item: f.sentence }, { item: f.sentence_en, why: f.dose_warning }), delay);
}
const field = (id) => S.fields.find((f) => f.id === id);
async function answer(text) { return (await api("/api/yesno", { method: "POST", json: { text, lang: S.lang } })).answer; }

async function onItemAnswer(res) {
  const a = await answer(res.text);
  if (a === "unclear") return unclearAnswer(res.text);
  await decide(a);
}
async function decide(a) {
  banner("");
  const f = field(S.queue[S.current]);
  if (a === "yes") { f.check = f.check === "needs_check" ? "needs_check" : "worker_ok"; f.worker_confirmed = true; S.current++; nextItem(); }
  else if (a === "no") {
    S.tries[f.id] = (S.tries[f.id] || 0) + 1;
    if (S.tries[f.id] >= 2) return openKeypad(f);
    S.step = "repeat"; setSamples(); say("say_again");
  }
}
async function onItemRepeat(res) {
  const f = field(S.queue[S.current]);
  const out = await api("/api/extract", { method: "POST", json: { text: res.text, lang: S.lang, words: res.words } });
  const again = out.fields.find((g) => g.type === f.type) || null;
  if (!again) { S.tries[f.id] = (S.tries[f.id] || 0) + 1; return S.tries[f.id] >= 2 ? openKeypad(f) : say("say_again"); }
  Object.assign(f, { name: again.name, status: again.status, dose: again.dose, days: again.days, sentence: again.sentence,
    sentence_en: again.sentence_en, dose_warning: again.dose_warning, evidence: f.evidence + " | repeated: " + again.evidence, check: again.check });
  S.step = "confirm"; setSamples(); render(); say("confirm_item", { item: f.sentence }, { item: f.sentence_en });
}

// ------------------------------------------------------------------ keypad fallback
function openKeypad(f) {
  S.keypadField = f.id; say("keypad");
  const medicine = f.type === "medicine";
  $("keypad-fields").innerHTML = `
    <label>Name <input id="kp-name" value="${esc(f.name)}"></label>
    <label>Status <select id="kp-status">${statusOptions(medicine ? ["taken", "not_taken"] : ["present", "absent"], f.status)}</select></label>
    ${medicine ? `<label>Dose <input id="kp-dose" value="${esc(f.dose || "")}" placeholder="500 mg"></label>` : ""}
    <label>Days <input id="kp-days" value="${esc(f.days || "")}" inputmode="numeric"></label>`;
  $("worker").classList.add("typing");
  $("keypad").classList.remove("hidden");
}
$("keypad-save").onclick = () => {
  const f = field(S.keypadField);
  f.name = $("kp-name").value.trim(); f.status = $("kp-status").value;
  f.dose = $("kp-dose") ? $("kp-dose").value.trim() || null : null; f.days = $("kp-days").value.trim() || null;
  f.check = "worker_typed"; f.sentence = f.sentence_en = [f.name, f.dose, f.days && f.days + " days", f.status].filter(Boolean).join(" ");
  $("keypad").classList.add("hidden"); $("worker").classList.remove("typing"); S.current++; nextItem();
};

// ------------------------------------------------------------------ cards
function isPrefill(f) { return f.origin === "matched_audio_and_spelling" || f.origin === "confirmed_on_audio_excerpt"; }
function isRemovable(f) { return isPrefill(f) || f.origin === "worker_kept" || f.origin === "worker_added"; }
const WHOSE = { patient: "For this patient", household: "Family member's medicine, not a prescription", unsure: "Whose medicine: not sure" };
function changeText(c) {
  const from = c.alternatives ? `the app could not decide between ${c.alternatives.join(" and ")}; ` : "";
  const t = { kept_suggestion: `${from}kept ${c.chosen} (heard “${c.heard}”)`,
    corrected_suggestion: `${from}chose ${c.chosen} instead of suggested ${c.proposed} (heard “${c.heard}”)`,
    renamed: `changed ${c.from} → ${c.to} (heard “${c.heard}”)`, status: `${c.name}: status ${c.from} → ${c.to}`,
    dose: `${c.name}: dose ${c.from || "–"} → ${c.to || "–"}`, whose: `${c.name}: whose → ${WHOSE[c.to] || "not set"}`,
    marked_unclear: `marked ${c.name} unclear`, unmarked_unclear: `took back “unclear” on ${c.name}`,
    removed_field: `removed ${c.name} (heard “${c.heard}”)`, suggestion_unclear: `marked suggestion ${c.proposed} unclear (heard “${c.heard}”)`,
    suggestion_unclear_undone: `took back “unclear” on ${c.proposed}`, dismissed_suggestion: `said ${c.proposed} was not a medicine (heard “${c.heard}”)`,
    added_missed: `added missed medicine ${c.name} (${c.status})` }[c.what];
  return esc(t || c.what);
}
function workerLog(v) {
  const list = v.worker_changes || [];
  return `<details class="worker-log" ${list.length ? "open" : ""}><summary>What the health worker changed (${list.length})</summary>
    ${list.length ? "<ol>" + list.map((c) => `<li>${changeText(c)}</li>`).join("") + "</ol>" : '<p class="note">No changes: the worker sent the app\'s draft as it was.</p>'}</details>`;
}
const tag = (tone, sign, text) => `<span class="chip ${tone}">${sign ? icon(sign) : ""}${text}</span>`;
function chip(f) {
  if (isPrefill(f) && f.check !== "confirmed") return tag("check", "alert", "Filled by the app, needs doctor check");
  if (f.origin === "worker_kept" && f.check !== "confirmed") return tag("check", "alert", "Kept by worker, needs doctor check");
  if (f.origin === "worker_added" && f.check !== "confirmed") return tag("check", "alert", "Added by worker, no audio");
  if (f.check === "needs_check") return tag("check", "alert", "Needs check");
  if (f.check === "worker_ok") return tag("ok", "check", "Confirmed by worker");
  if (f.check === "worker_typed") return tag("ok", "edit", "Typed by worker");
  if (f.check === "confirmed") return tag("ok", "check", "Checked by doctor");
  if (f.check === "edited") return tag("check", "edit", "Edited, mark it checked");
  return f.critical ? tag("check", "help", "Not confirmed yet") : "";
}
const STATUS = { taken: "Given or taken", not_taken: "NOT taken", present: "Present", absent: "NOT present", mentioned: "Only mentioned" };
const isNegative = (f) => f.status === "not_taken" || f.status === "absent";
const statusOptions = (list, value) => list.map((v) => `<option value="${v}" ${v === value ? "selected" : ""}>${STATUS[v]}</option>`).join("");
function statusText(f) {
  if (f.status === "mentioned") return f.origin === "worker_added" ? "Not set" : isPrefill(f) && f.check !== "confirmed" ? "Name only" : STATUS.mentioned;
  return STATUS[f.status] || f.status;
}
// ------------------------------------------------------------------ play the words behind a card
document.addEventListener("click", (e) => {
  const b = e.target.closest(".play-part");
  if (b) playPart(b.dataset.src, Number(b.dataset.start), Number(b.dataset.end));
});
function hasTiming(f) { return Number.isFinite(f.audio_start) && Number.isFinite(f.audio_end) && f.audio_end > f.audio_start; }
function evidence(f, src) {
  const play = src && hasTiming(f);
  return `<div class="ev ${play ? "" : "silent"}">${play ? `<button class="play-part" aria-label="Play this part" title="Play this part" data-src="${esc(src)}" data-start="${f.audio_start}" data-end="${f.audio_end}">${icon("play")}</button>` : ""}
    <p>${f.origin === "worker_added" ? "Added by the worker. There is no recording of this name." : `Heard <span lang="kn">“${esc(f.evidence ?? f.heard)}”</span>${src && !play ? ' <span class="note">(no exact time; use the full recording)</span>' : ""}`}</p></div>`;
}
/* What to mark on the waveform. Short name timing when the server sent it, otherwise the whole phrase. */
function waveMarks(fields, suggestions) {
  const at = (f) => ({ start: f.name_start ?? f.audio_start, end: f.name_end ?? f.audio_end });
  return [...suggestions.map((s) => ({ label: (s.alternatives || [s.drug]).join(" or ") + "?", tone: "check", start: s.audio_start, end: s.audio_end })),
    ...fields.map((f) => ({ label: f.name, tone: f.dose_warning || isNegative(f) ? "no" : isPrefill(f) || f.check === "needs_check" ? "check" : "ok", ...at(f) }))];
}

function cardHtml(f, current, src = null, extra = "", tone = "") {
  const medicine = f.type === "medicine", drug = medicine && (S.pack.drugs || []).find((d) => d.id === f.name);
  const fact = (name, value, cls = "") => `<div><dt>${name}</dt><dd class="${cls}">${value}</dd></div>`;
  const flags = [chip(f), f.antibiotic ? tag("", "", "Antibiotic") : "", f.flagged_by_worker ? tag("check", "help", "Worker is not sure") : "",
    f.conflict ? tag("check", "alert", "Said both ways") : ""].join("");
  return `<article class="item ${current ? "current" : ""} ${tone}">
    <div class="item-head"><span class="item-icon">${icon(medicine ? "pill" : "symptom")}</span>
      <div class="item-name"><h3>${esc(f.name)}</h3>${drug && drug.local !== f.name ? `<p lang="kn">${esc(drug.local)}</p>` : ""}</div></div>
    ${flags ? `<div class="chips">${flags}</div>` : ""}
    ${f.dose_warning ? `<p class="warnline">${icon("alert")}<span>Check dose: ${esc(f.dose_warning)}</span></p>` : ""}
    <dl class="facts">${fact("Status", esc(statusText(f)), isNegative(f) ? "neg" : f.status === "mentioned" ? "none" : "")}
      ${medicine ? fact("Dose", f.dose ? esc(f.dose) : "not heard", f.dose ? "" : "none") : ""}
      ${f.days || medicine ? fact("Days", f.days ? esc(f.days) : "not heard", f.days ? "" : "none") : ""}
      ${f.context ? fact("Whose", esc(WHOSE[f.context]), f.context === "household" ? "neg" : "") : ""}</dl>
    ${f.model_proposal && f.model_proposal !== f.name ? `<p class="note">The app proposed <b>${esc(f.model_proposal)}</b>. The worker chose <b>${esc(f.name)}</b>.</p>` : ""}
    ${evidence(f, src)}${extra}</article>`;
}
const STEPS = ["Patient", "Record", "Check", "Send"];
function renderSteps() {
  const now = { patient: 0, confirm_patient: 0, record: 1, confirm: 2, repeat: 2, done: 3, sent: 4 }[S.step];
  $("steps").innerHTML = STEPS.map((name, i) => `<li class="${i < now ? "done" : i === now ? "now" : ""}" ${i === now ? 'aria-current="step"' : ""}>${i < now ? icon("check") : i + 1 + "."} ${name}</li>`).join("");
}
function personHtml(p, line) {
  return `<span class="avatar" lang="kn" aria-hidden="true">${esc([...new Intl.Segmenter("kn").segment(p.names.kn || p.names.en)][0].segment)}</span>
    <div><b>${esc(p.names.en)} <span lang="kn">${esc(p.names.kn || "")}</span></b><span>${line}</span></div>`;
}
let waveKey = "";
function render() {
  const draft = !!(S.fields.length || S.suggestions.length), p = S.patient;
  $("worker").dataset.step = $("cards-box").dataset.step = S.step;
  $("worker").classList.toggle("has-draft", draft);
  renderSteps();
  $("cards-box").classList.toggle("hidden", !draft);
  $("patient-line").classList.toggle("hidden", !p);
  if (p) $("patient-line").innerHTML = personHtml(p, `${p.age} years, ${esc(p.village)}`);
  if (S.audio && !S.audioUrl) S.audioUrl = URL.createObjectURL(S.audio);
  const showWave = draft && !!S.audioUrl, marks = showWave ? waveMarks(S.fields, S.suggestions) : [], key = S.audioUrl + JSON.stringify(marks);
  $("visit-wave").classList.toggle("hidden", !showWave);
  if (showWave && key !== waveKey) mountWave($("visit-wave"), S.audioUrl, marks);
  waveKey = showWave ? key : "";
  $("cards").innerHTML = S.fields.map((f, i) => cardHtml(f, S.step === "confirm" && f.id === S.queue[S.current], S.audioUrl, workerTools(f, i))).join("")
    + (S.step === "done" ? addMissedHtml() : "");
  $("suggest").classList.toggle("hidden", !S.suggestions.length);
  $("suggest").innerHTML = `<strong>${icon("alert")} ${S.step === "sent" ? "Left for the doctor to decide" : "Is this a medicine you said?"}</strong>` + S.suggestions.map(suggestionHtml).join("");
  bindWorkerTools();
  $("tap-answers").classList.toggle("hidden", !["confirm", "confirm_patient"].includes(S.step));
  const open = S.suggestions.length;
  $("send-note").textContent = S.step === "sent" ? "Sent. The doctor will review it." : S.step !== "done" ? "Answer each question first."
    : open ? `${open} possible medicine${open > 1 ? "s" : ""} still open. The doctor will decide.` : "Ready to send.";
  $("send").classList.toggle("hidden", S.step === "sent");
  $("restart").textContent = S.step === "sent" ? "Start another visit" : "Record again";
  $("restart").className = S.step === "sent" ? "primary" : "small";
}

// ------------------------------------------------------------------ worker review of medicine names
const CONTEXTS = [["", "Whose medicine? (choose)"], ["patient", "For this patient (given or prescribed)"],
  ["household", "Family member's medicine, not a prescription"], ["unsure", "Not sure"]];
const MED_STATUS = [["mentioned", "Only mentioned"], ["taken", "Taken / given"], ["not_taken", "NOT taken"]];
function logChange(what, detail) { S.changes.push({ what, at: new Date().toISOString(), ...detail }); }
function drugLabel(id) { const d = (S.pack.drugs || []).find((x) => x.id === id); return d ? `${d.id} · ${d.local}` : id; }
function drugOptions(selected, blank = "") {
  return (blank ? `<option value="">${blank}</option>` : "") + (S.pack.drugs || []).map((d) =>
    `<option value="${esc(d.id)}" ${d.id === selected ? "selected" : ""}>${esc(d.id)} · ${esc(d.local)}</option>`).join("");
}
const options = (list, value) => list.map(([v, l]) => `<option value="${v}" ${v === (value || "") ? "selected" : ""}>${l}</option>`).join("");
function workerTools(f, i) {
  if (f.type !== "medicine" || S.step !== "done") return "";
  const open = S.editing === f.id;
  return `<div class="actions"><button class="small" data-edit="${i}" aria-expanded="${open}">${icon("edit")} ${open ? "Close" : "Change"}</button>
      <button class="small" data-unclear="${i}">${icon(f.flagged_by_worker ? "undo" : "help")} ${f.flagged_by_worker ? "Undo not sure" : "Not sure, ask doctor"}</button>
      <button class="small danger" data-drop="${i}">${icon("x")} Not said, remove</button></div>
    ${open ? `<div class="tools form">
      <label>Name <select data-rename="${i}">${drugOptions(f.name)}</select></label>
      <label>Status <select data-wstatus="${i}">${options(MED_STATUS, f.status)}</select></label>
      <label>Dose <input data-wdose="${i}" value="${esc(f.dose || "")}" placeholder="e.g. 500 mg"></label>
      <label>Whose <select data-context="${i}">${options(CONTEXTS, f.context)}</select></label></div>` : ""}`;
}
function suggestionHtml(s, i) {
  const names = s.alternatives || [s.drug];
  return `<div class="suggest-card">
    ${evidence(s, S.audioUrl)}
    <p class="note">${s.alternatives ? "Two medicine names fit these words. Listen, then choose one." : `Maybe <b>${esc(drugLabel(s.drug))}</b>. ${S.step === "sent" ? "The doctor will decide." : "It is not in the draft until you keep it."}`}</p>
    ${s.worker_unclear ? `<div class="chips">${tag("check", "help", "You are not sure. The doctor will decide.")}</div>` : ""}
    ${S.step === "done" ? `<div class="row">${names.map((n) => `<button class="secondary" data-keep="${i}" data-name="${esc(n)}">${icon("check")} Keep ${esc(n)}</button>`).join("")}</div>
    <div class="form"><label>Or choose another name <select data-other="${i}">${drugOptions("", "choose…")}</select></label></div>
    <div class="actions"><button class="small" data-sunclear="${i}">${icon(s.worker_unclear ? "undo" : "help")} ${s.worker_unclear ? "Undo not sure" : "Not sure, ask doctor"}</button>
    <button class="small danger" data-sdrop="${i}">${icon("x")} Not a medicine</button></div>` : S.step === "sent" ? "" : '<p class="note">You can choose after the yes/no questions.</p>'}</div>`;
}
function addMissedHtml() {
  return S.adding ? `<div class="item add-missed"><div class="form"><label>Missed medicine <select id="add-name">${drugOptions("", "choose…")}</select></label>
      <label>Status <select id="add-status">${options(MED_STATUS, "mentioned")}</select></label></div>
      <div class="actions"><button class="secondary" id="add-save">Add to draft</button><button class="small" id="add-cancel">Cancel</button></div></div>`
    : `<button class="small add-btn" id="add-open">${icon("plus")} Add a medicine the app missed</button>`;
}
function keepSuggestion(i, name) {
  const [s] = S.suggestions.splice(i, 1);
  S.fields.push({ id: "worker-keep-" + S.changes.length, type: "medicine", name, antibiotic: !!(S.pack.drugs.find((d) => d.id === name) || {}).antibiotic,
    status: "mentioned", dose: null, days: null, evidence: s.heard, audio_start: s.audio_start ?? null, audio_end: s.audio_end ?? null,
    critical: true, check: "worker_kept", origin: "worker_kept", model_proposal: s.drug, alternatives: s.alternatives || null });
  logChange(name === s.drug ? "kept_suggestion" : "corrected_suggestion", { heard: s.heard, proposed: s.drug, chosen: name, alternatives: s.alternatives || null });
}
function bindWorkerTools() {
  const box = $("cards-box"), on = (sel, ev, fn) => box.querySelectorAll(sel).forEach((el) => (el[ev] = () => { fn(el); render(); }));
  on("[data-edit]", "onclick", (el) => { const f = S.fields[el.dataset.edit]; S.editing = S.editing === f.id ? null : f.id; });
  on("[data-rename]", "onchange", (el) => { const f = S.fields[el.dataset.rename];
    if (!f.model_proposal) f.model_proposal = f.name;
    logChange("renamed", { field: f.id, heard: f.evidence, from: f.name, to: el.value }); f.name = el.value; f.check = "worker_typed"; });
  on("[data-wstatus]", "onchange", (el) => { const f = S.fields[el.dataset.wstatus];
    logChange("status", { field: f.id, name: f.name, from: f.status, to: el.value }); f.status = el.value; });
  on("[data-wdose]", "onchange", (el) => { const f = S.fields[el.dataset.wdose];
    logChange("dose", { field: f.id, name: f.name, from: f.dose, to: el.value.trim() || null }); f.dose = el.value.trim() || null; });
  on("[data-context]", "onchange", (el) => { const f = S.fields[el.dataset.context];
    logChange("whose", { field: f.id, name: f.name, from: f.context || null, to: el.value || null }); f.context = el.value || null; });
  on("[data-unclear]", "onclick", (el) => { const f = S.fields[el.dataset.unclear]; f.flagged_by_worker = !f.flagged_by_worker;
    logChange(f.flagged_by_worker ? "marked_unclear" : "unmarked_unclear", { field: f.id, name: f.name }); });
  on("[data-drop]", "onclick", (el) => { const [f] = S.fields.splice(Number(el.dataset.drop), 1);
    logChange("removed_field", { field: f.id, name: f.name, heard: f.evidence, origin: f.origin || "rules" }); });
  on("[data-keep]", "onclick", (el) => keepSuggestion(Number(el.dataset.keep), el.dataset.name));
  on("[data-other]", "onchange", (el) => { if (el.value) keepSuggestion(Number(el.dataset.other), el.value); });
  on("[data-sunclear]", "onclick", (el) => { const s = S.suggestions[el.dataset.sunclear]; s.worker_unclear = !s.worker_unclear;
    logChange(s.worker_unclear ? "suggestion_unclear" : "suggestion_unclear_undone", { heard: s.heard, proposed: s.drug }); });
  on("[data-sdrop]", "onclick", (el) => { const [s] = S.suggestions.splice(Number(el.dataset.sdrop), 1);
    logChange("dismissed_suggestion", { heard: s.heard, proposed: s.drug }); });
  on("#add-open", "onclick", () => { S.adding = true; });
  on("#add-cancel", "onclick", () => { S.adding = false; });
  on("#add-save", "onclick", () => { const name = $("add-name").value; if (!name) return;
    S.fields.push({ id: "worker-add-" + S.changes.length, type: "medicine", name, antibiotic: !!(S.pack.drugs.find((d) => d.id === name) || {}).antibiotic,
      status: $("add-status").value, dose: null, days: null, evidence: "(added by the worker)", audio_start: null, audio_end: null,
      critical: true, check: "worker_typed", origin: "worker_added" });
    logChange("added_missed", { name, status: $("add-status").value }); S.adding = false; });
}

$("send").onclick = async () => {
  const v = await api("/api/visits", { method: "POST", json: { patient_id: S.patient.id, lang: S.lang, transcript: S.transcript,
    fields: S.fields, suggestions: S.suggestions, noisy: S.noisy, engine: S.engine, worker_changes: S.changes } });
  if (S.audio) await api(`/api/visits/${v.id}/audio`, { method: "POST", body: S.audio, headers: { "Content-Type": "audio/wav" } });
  say("sent"); $("send").disabled = true; S.step = "sent"; setSamples();
};
$("restart").onclick = () => reset();
function reset() {
  $("comparison").classList.add("hidden"); $("reference-text").value = ""; S.visitRaw = S.visitReading = S.sampleFile = null;
  Object.assign(S, { step: "patient", patient: null, transcript: "", fields: [], suggestions: [], queue: [], current: -1, audio: null, audioUrl: null, changes: [], adding: false, editing: null });
  stopPlaying();
  $("medicine-reading").textContent = $("answer-heard").textContent = ""; $("heard-box").classList.add("hidden"); $("keypad").classList.add("hidden"); $("worker").classList.remove("typing"); $("send").disabled = true;
  banner(""); render(); setSamples(); say("which_patient");
}
function showPatientList() {
  const el = $("patient-list"), show = S.step === "patient" && S.patients.length;
  el.classList.toggle("hidden", !show);
  if (show) el.innerHTML = `<div class="label">Say one of these demo names</div><ul>${S.patients.map((p) =>
    `<li><b lang="kn">${esc(p.names[S.lang] || p.names.en)}</b> ${esc(p.names.en)}</li>`).join("")}</ul>`;
}
const patientById = (id) => S.patients.find((p) => p.id === id) || { names: { en: id }, age: "?", village: "" };
function setSamples() {
  $("visit-upload").classList.toggle("hidden", S.lang !== "kn" || S.step !== "record");
  showPatientList();
  const key = S.step === "patient" ? "patient" : ["confirm", "confirm_patient"].includes(S.step) ? "yesno" : ["record", "repeat"].includes(S.step) ? "record" : null;
  const list = S.lang === "kn" && key ? SAMPLES[key] : [];
  $("samples").innerHTML = list.length ? '<div class="label">No microphone? Play a sample</div>' : "";
  for (const [label, file] of list) {
    const b = document.createElement("button"); b.innerHTML = icon("play") + `<span>${esc(label)}</span>`; b.onclick = () => useSample(file); $("samples").appendChild(b);
  }
  render();
}
$("tap-yes").onclick = () => (S.step === "confirm_patient" ? decidePatient("yes") : decide("yes"));
$("tap-no").onclick = () => (S.step === "confirm_patient" ? decidePatient("no") : decide("no"));
$("mic").onclick = micPressed;

// ------------------------------------------------------------------ doctor view
const when = (t) => new Date(t * 1000).toLocaleString([], { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
let openVisit = null;
async function loadQueue() {
  const visits = await api("/api/visits"), box = $("queue");
  box.innerHTML = visits.length ? "" : '<p class="note">No visits yet. Record one as the health worker first.</p>';
  for (const [title, list] of [["Waiting", visits.filter((v) => v.status !== "approved")], ["Saved", visits.filter((v) => v.status === "approved")]]) {
    if (!list.length) continue;
    const h = document.createElement("div"); h.className = "queue-group"; h.textContent = `${title} (${list.length})`; box.append(h);
    for (const v of list) {
      const p = patientById(v.patient_id), b = document.createElement("button");
      const flags = [v.fields.some((f) => f.dose_warning) ? tag("no", "alert", "Unusual dose") : "", v.noisy ? tag("check", "alert", "Noisy audio") : "",
        v.status !== "approved" && v.suggestions.length ? tag("check", "help", `${v.suggestions.length} possible medicine${v.suggestions.length > 1 ? "s" : ""}`) : "",
        v.status === "approved" ? tag("ok", "check", "Saved by " + esc(v.approved_by)) : ""].join("");
      b.className = "q-item"; b.dataset.id = v.id; b.setAttribute("aria-current", v.id === openVisit);
      b.innerHTML = `<div><b>${esc(p.names.en)}, ${esc(p.age)}</b><span class="note">${esc(p.village)} · ${when(v.created)} · ${v.fields.length} item${v.fields.length === 1 ? "" : "s"}${v.demo ? " · demo" : ""}</span><span class="chips">${flags}</span></div>`;
      b.onclick = () => review(v.id); box.append(b);
    }
  }
}
/* Mark the words behind each item inside the transcript. */
function markedTranscript(text, fields, suggestions) {
  const spans = [];
  for (const m of [...suggestions.map((s) => [s.heard, ""]), ...fields.map((f) => [f.name_heard || f.evidence, isNegative(f) || f.dose_warning ? "no" : "ok"])]) {
    const i = m[0] ? text.indexOf(m[0]) : -1;
    if (i >= 0 && !spans.some((s) => i < s.end && i + m[0].length > s.start)) spans.push({ start: i, end: i + m[0].length, tone: m[1] });
  }
  let out = "", at = 0;
  for (const s of spans.sort((a, b) => a.start - b.start)) { out += esc(text.slice(at, s.start)) + `<mark class="${s.tone}">${esc(text.slice(s.start, s.end))}</mark>`; at = s.end; }
  return out + esc(text.slice(at));
}
function reviewHead(v) {
  const p = patientById(v.patient_id);
  return `<button id="back" class="small" style="justify-self:start">${icon("back")} All visits</button>
    <div class="patient-line">${personHtml(p, `${esc(p.age)} years, ${esc(p.village)} · recorded ${when(v.created)}`)}</div>
    ${v.noisy ? `<div class="chips">${tag("check", "alert", "Noisy audio: listen carefully")}</div>` : ""}
    ${v.has_audio ? '<div id="review-wave"></div>' : '<p class="note">No audio was saved with this visit.</p>'}`;
}
function showReview() {
  $("review").classList.remove("hidden"); $("doctor").classList.add("reading");
  document.querySelectorAll(".q-item").forEach((b) => b.setAttribute("aria-current", b.dataset.id === String(openVisit)));
  window.scrollTo({ top: 0 });
}
function bindBack() { $("back").onclick = () => { stopPlaying(); closeReview(); }; }
function closeReview() { openVisit = null; $("review").classList.add("hidden"); $("doctor").classList.remove("reading"); loadQueue(); }
async function review(id) {
  const v = await api("/api/visits/" + id);
  const box = $("review"); stopPlaying(); openVisit = id;
  const audioUrl = v.has_audio ? `/api/visits/${id}/audio?role=doctor` : null;
  if (v.status === "approved") {
    box.innerHTML = `${reviewHead(v)}<div class="chips">${tag("ok", "lock", `Saved by ${esc(v.approved_by)}, ${when(v.approved_at)}`)}</div>
      <div><div class="label">Heard</div><p class="heard" lang="kn">${markedTranscript(v.transcript, v.fields, [])}</p></div>${workerLog(v)}
      <div class="cards">${v.fields.map((f) => cardHtml(f, false, audioUrl)).join("")}</div>
      <p class="note">${v.audit.length} change${v.audit.length === 1 ? "" : "s"} logged by the doctor.</p>`;
    if (audioUrl) mountWave($("review-wave"), audioUrl, waveMarks(v.fields, []));
    bindBack(); showReview(); return;
  }
  const rejectedPrefills = new Set();
  const accepted = new Set();
  const declined = new Set();
  const draw = () => {
    const ready = (v.fields.length > 0 || declined.size > 0) && accepted.size + declined.size === v.suggestions.length && v.fields.every((f) => rejectedPrefills.has(f.id) || f.check === "confirmed");
    const total = v.suggestions.length + v.fields.filter((f) => f.review_suggestion === undefined).length;
    const settled = declined.size + v.fields.filter((f) => rejectedPrefills.has(f.id) || f.check === "confirmed").length;
    const pending = v.suggestions.filter((_, i) => !accepted.has(i));
    box.innerHTML = `${reviewHead(v)}
      <div><div class="label">Heard</div><p class="heard" lang="kn">${markedTranscript(v.transcript, v.fields, pending)}</p></div>${workerLog(v)}
      ${v.suggestions.map((item, i) => accepted.has(i) ? "" : declined.has(i)
        ? `<div class="item removed"><span>Dismissed ${esc((item.alternatives || [item.drug]).join(" or "))}</span><button class="small" data-undo="${i}">${icon("undo")} Undo</button></div>`
        : `<div class="suggest"><strong>${icon("alert")} Did you hear ${esc((item.alternatives || [item.drug]).join(" or "))}?</strong>
        ${evidence(item, audioUrl)}
        ${item.worker_unclear ? `<div class="chips">${tag("check", "help", "The worker was not sure")}</div>` : ""}
        <div class="row">${(item.alternatives || [item.drug]).map((n) => `<button class="secondary" data-accept="${i}" data-name="${esc(n)}">I heard ${esc(n)}</button>`).join("")}
        <button class="small danger" data-dismiss="${i}">${icon("x")} Dismiss</button></div></div>`).join("")}
      <div class="cards">${v.fields.map((f, i) => rejectedPrefills.has(f.id)
        ? `<div class="item removed"><span>Removed ${esc(f.name)}</span><button class="small" data-restore-prefill="${i}">${icon("undo")} Undo</button></div>`
        : cardHtml(f, false, audioUrl, `<div class="tools"><div class="form">
          <label>Status <select data-i="${i}" data-k="status">${statusOptions(f.type === "medicine" ? ((isRemovable(f) || f.review_suggestion !== undefined) ? ["mentioned", "taken", "not_taken"] : ["taken", "not_taken"]) : ["present", "absent"], f.status)}</select></label>
          ${f.type === "medicine" ? `<label>Dose <input data-i="${i}" data-k="dose" value="${esc(f.dose || "")}"></label>` : ""}
          <label>Days <input data-i="${i}" data-k="days" value="${esc(f.days || "")}" inputmode="numeric"></label></div>
          <div class="actions"><button class="secondary ${f.check === "confirmed" ? "on" : ""}" data-ok="${i}">${icon("check")} ${f.check === "confirmed" ? "Checked" : "Mark checked"}</button>
          ${isRemovable(f) ? `<button class="small danger" data-reject-prefill="${i}">${icon("x")} Remove this name</button>` : ""}
          ${f.review_suggestion !== undefined ? `<button class="small" data-remove="${i}">${icon("undo")} Undo addition</button>` : ""}</div></div>`, f.check === "confirmed" ? "checked" : "")).join("")}</div>
      <div id="review-error" class="banner bad hidden" role="alert"></div>
      <div class="bar"><div class="progress"><span>${ready ? "Everything is checked" : `${settled} of ${total} checked`}</span><div><i style="width:${total ? (settled / total) * 100 : 0}%"></i></div></div>
      <button id="approve" class="primary" ${ready ? "" : "disabled"}>Approve and save</button></div>`;
    if (audioUrl) mountWave($("review-wave"), audioUrl, waveMarks(v.fields.filter((f) => !rejectedPrefills.has(f.id)), pending.filter((s) => !declined.has(v.suggestions.indexOf(s)))));
    bindBack();
    box.querySelectorAll("[data-reject-prefill]").forEach(button => button.onclick = () => {
      const f = v.fields[Number(button.dataset.rejectPrefill)];
      rejectedPrefills.add(f.id); f.check = "needs_check"; draw();
    });
    box.querySelectorAll("[data-restore-prefill]").forEach(button => button.onclick = () => {
      rejectedPrefills.delete(v.fields[Number(button.dataset.restorePrefill)].id); draw();
    });
    box.querySelectorAll("[data-accept]").forEach(button => button.onclick = () => {
      const i = Number(button.dataset.accept), item = v.suggestions[i];
      if (accepted.has(i)) return;
      accepted.add(i);
      v.fields.push({id: "review-drug-" + i, type: "medicine", name: button.dataset.name || item.drug, critical: true, model_proposal: item.drug,
        review_suggestion: i, status: "mentioned", dose: null, days: null, evidence: item.heard,
        audio_start: item.audio_start ?? null, audio_end: item.audio_end ?? null, check: "needs_check"});
      draw();
    });
    box.querySelectorAll("[data-remove]").forEach(button => button.onclick = () => {
      const [f] = v.fields.splice(Number(button.dataset.remove), 1);
      accepted.delete(f.review_suggestion); draw();
    });
    box.querySelectorAll("[data-undo]").forEach(button => button.onclick = () => {
      declined.delete(Number(button.dataset.undo)); draw();
    });
    box.querySelectorAll("[data-dismiss]").forEach(button => button.onclick = () => {
      declined.add(Number(button.dataset.dismiss)); draw();
    });
    box.querySelectorAll("[data-k]").forEach((el) => (el.onchange = () => { v.fields[el.dataset.i][el.dataset.k] = el.value || null; v.fields[el.dataset.i].check = "edited"; draw(); }));
    box.querySelectorAll("[data-ok]").forEach((el) => (el.onclick = () => { v.fields[el.dataset.ok].check = "confirmed"; draw(); }));
    const ap = $("approve");
    if (ap) ap.onclick = async () => {
      try { const saved = await api(`/api/visits/${id}/approve`, { method: "POST", json: { doctor: "Dr. Rao (demo)", fields: v.fields.filter(f => !rejectedPrefills.has(f.id)), rejected_prefills: [...rejectedPrefills], dismissed_suggestions: [...declined] } });
        await review(saved.id); loadQueue(); }
      catch (e) { $("review-error").textContent = "Not saved: " + e.message; $("review-error").classList.remove("hidden"); }
    };
  };
  draw(); showReview();
}

// ------------------------------------------------------------------ start
async function setRole(role) {
  S.role = role;
  $("role-worker").classList.toggle("active", role === "worker"); $("role-doctor").classList.toggle("active", role === "doctor");
  $("worker").classList.toggle("hidden", role !== "worker"); $("doctor").classList.toggle("hidden", role !== "doctor");
  stopPlaying(); if ("speechSynthesis" in window) speechSynthesis.cancel();
  if (role === "doctor") closeReview();
}
$("role-worker").onclick = () => setRole("worker");
$("role-doctor").onclick = () => setRole("doctor");
async function pollStatus() {
  S.status = await api("/api/status");
  const sp = S.status.speech, el = $("speech-status");
  el.className = "status" + (sp.status !== "ready" ? (sp.status === "error" ? " bad" : " warn") : "");
  el.textContent = sp.status === "ready" ? "Kannada speech ready, offline"
    : sp.status === "error" ? "Local Kannada speech unavailable: " + sp.detail
    : "Preparing local Kannada speech: " + sp.detail;
  if (sp.status === "loading") setTimeout(pollStatus, 3000);
}
(async function init() {
  pollStatus();
  const patients = api("/api/patients"), lang = api("/api/packs/kn"); // together, so the first screen is quick
  S.patients = await patients; S.lang = "kn"; S.pack = await lang; reset();
  if (location.hash === "#doctor") setRole("doctor");
  if ("speechSynthesis" in window) speechSynthesis.onvoiceschanged = () => {};
})();
