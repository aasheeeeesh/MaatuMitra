// MaatuMitra Voice: voice-first visit recording (prototype). Steps:
// patient -> confirm patient -> record visit -> confirm each critical item -> send -> doctor.
"use strict";

const $ = (id) => document.getElementById(id);
const EN = {
  which_patient: "Hello. Say the patient's name.",
  confirm_patient: "{name}, age {age}, {village}. Start the visit? Say \"haudu haudu\" (yes) or \"illa illa\" (no).",
  patient_not_found: "I could not find that patient. Please say the name again.",
  start_visit: "Tap the mic 🎤 and tell me about the visit. Tap it again when you finish.",
  recording: "Recording. Speak normally. Tap the mic again when you finish.",
  mic_silent: "No sound came from the microphone. Check that the microphone is on.",
  didnt_hear: "I didn't hear anyone speaking. Please try again.",
  noisy: "It's noisy here. Move closer or go somewhere quieter.",
  confirm_item: "{item}. Correct? Say \"haudu haudu\" (yes) or \"illa illa\" (no).",
  yes_or_no: "Say \"haudu haudu\" (yes) or \"illa illa\" (no), or tap the buttons below.",
  say_again: "Please say that item again.",
  keypad: "Please type it instead.",
  nothing_found: "I found no medicine or symptom. Please record again.",
  all_confirmed: "Everything is confirmed. Tap Send to doctor.",
  dose_warning: "Please check: this dose is unusual ({why}). {item}. Correct? Say yes or no.",
  sent: "Sent to the doctor. Nothing is saved until the doctor approves.",
};
const SAMPLES = {
  patient: [["“ರೋಗಿಯ ಹೆಸರು ಲಕ್ಷ್ಮಿ” (name)", "patient-lakshmi.wav"]],
  yesno: [["“ಹೌದು ಸರಿ” (yes)", "answer-yes.wav"], ["“ಇಲ್ಲ ತಪ್ಪು” (no)", "answer-no.wav"]],
  record: [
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
  queue: [], current: -1, tries: {}, audio: null, keypadField: null,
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

// Browser speech (Hindi, Tamil): text only, recognised by the browser's service.
function browserListen() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return Promise.reject(new Error("This browser has no speech recognition. Use Chrome, or choose Kannada."));
  return new Promise((resolve, reject) => {
    const r = new SR(); r.lang = S.pack.bcp47; r.interimResults = false; r.maxAlternatives = 1;
    r.onresult = (e) => {
      const alt = e.results[0][0];
      resolve({ text: alt.transcript, words: alt.transcript.split(/\s+/).map((t) => ({ text: t, confidence: alt.confidence || 1 })), speech: true, noisy: false, engine: "browser " + r.lang });
    };
    r.onerror = (e) => (e.error === "no-speech" ? resolve({ text: "", words: [], speech: false }) : reject(new Error("Browser speech: " + e.error)));
    r.start(); S.stopBrowser = () => r.stop();
  });
}

// ------------------------------------------------------------------ one listening turn
let rec = null, timerId = null;
async function micPressed() {
  if (S.lang !== "kn") return listenBrowser();
  if (rec) return finishRecording();
  if ("speechSynthesis" in window) speechSynthesis.cancel(); // stop talking before listening
  if (S.status.speech.status !== "ready") { banner("The local Kannada speech model is not ready yet (" + S.status.speech.detail + "). Please wait a moment.", true); return; }
  rec = new Recorder();
  try { await rec.start((l) => ($("level").style.width = l * 100 + "%")); }
  catch (e) { rec = null; banner("Microphone not available: " + e.message + ". You can use a sample recording below.", true); return; }
  $("mic").classList.add("recording");
  const t0 = Date.now();
  timerId = setInterval(() => {
    const s = Math.round((Date.now() - t0) / 1000);
    $("timer").textContent = "Recording " + s + " s – tap again to stop";
    if (s >= (S.step === "record" ? 180 : 8)) finishRecording();
  }, 250);
  if (S.step === "record") show("recording");
}
async function finishRecording() {
  clearInterval(timerId); $("mic").classList.remove("recording"); $("level").style.width = "0";
  const r = rec; rec = null;
  const blob = await r.stop();
  $("timer").textContent = "Listening done";
  if (r.silent) {
    banner("No sound came from the microphone. Check it is not muted, and that Chrome uses the right microphone (click the 🎤 or 🔒 icon in the address bar). You can also play a sample below.", true);
    say("mic_silent"); $("timer").textContent = "Tap the mic and speak"; return;
  }
  await handleAudio(blob);
}
async function useSample(file) {
  if (S.status.speech.status !== "ready") { banner("The local Kannada speech model is still loading. Try the sample in a moment.", true); return; }
  const blob = await (await fetch("/static/samples/" + file)).blob();
  await handleAudio(blob);
}
async function handleAudio(blob) {
  $("mic").disabled = true; $("timer").textContent = "Understanding…";
  try {
    const res = await api("/api/transcribe?lang=kn", { method: "POST", body: blob, headers: { "Content-Type": "audio/wav" } });
    if (S.step === "record") { S.audio = blob; S.audioUrl = null; }
    await heard(res);
  } catch (e) { banner(e.status === 503 ? "Speech model not ready: " + (e.data.detail || "") : "Could not understand the audio: " + e.message, true); }
  finally { $("mic").disabled = false; $("timer").textContent = "Tap the mic and speak"; }
}
async function listenBrowser() {
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  $("mic").classList.add("recording"); $("timer").textContent = "Listening (browser speech)…";
  if (S.step === "record") show("recording");
  try { await heard(await browserListen()); }
  catch (e) { banner(e.message, true); }
  finally { $("mic").classList.remove("recording"); $("timer").textContent = "Tap the mic and speak"; }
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
  $("heard-box").classList.remove("hidden");
  $("heard").innerHTML = words.map((w) => (w.low ? `<span class="low" title="Not heard clearly">${esc(w.text)}</span>` : esc(w.text))).join(" ");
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
  banner(`I heard “${text}”, which is not a clear yes or no. Say “ಹೌದು ಹೌದು” (yes) or “ಇಲ್ಲ ಇಲ್ಲ” (no), or tap ✓ Yes / ✗ No.`);
  say("yes_or_no");
}
async function onVisit(res) {
  const out = await api("/api/extract", { method: "POST", json: { text: res.text, lang: S.lang, words: res.words } });
  if (!out.fields.length) { say("nothing_found"); return; }
  S.transcript = out.text; S.fields = out.fields; S.suggestions = out.suggestions;
  const low = new Set(out.low_confidence_words);
  showHeard(out.text.split(" ").map((t) => ({ text: t, low: low.has(t) })));
  S.noisy = !!res.noisy; S.engine = res.engine || "";
  if (res.noisy) say("noisy");
  S.queue = S.fields.filter((f) => f.critical).map((f) => f.id); S.current = 0; S.tries = {};
  render(); nextItem(res.noisy ? 3500 : 0);
}
function nextItem(delay = 0) {
  if (S.current >= S.queue.length) { S.step = "done"; setSamples(); $("send").disabled = false; render(); say("all_confirmed"); return; }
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
    <label>Status <select id="kp-status">${(medicine ? ["taken", "not_taken"] : ["present", "absent"]).map((s) => `<option ${s === f.status ? "selected" : ""}>${s}</option>`).join("")}</select></label>
    ${medicine ? `<label>Dose <input id="kp-dose" value="${esc(f.dose || "")}" placeholder="500 mg"></label>` : ""}
    <label>Days <input id="kp-days" value="${esc(f.days || "")}" inputmode="numeric"></label>`;
  $("keypad").classList.remove("hidden");
}
$("keypad-save").onclick = () => {
  const f = field(S.keypadField);
  f.name = $("kp-name").value.trim(); f.status = $("kp-status").value;
  f.dose = $("kp-dose") ? $("kp-dose").value.trim() || null : null; f.days = $("kp-days").value.trim() || null;
  f.check = "worker_typed"; f.sentence = f.sentence_en = [f.name, f.dose, f.days && f.days + " days", f.status].filter(Boolean).join(" ");
  $("keypad").classList.add("hidden"); S.current++; nextItem();
};

// ------------------------------------------------------------------ cards
function chip(f) {
  if (f.check === "needs_check") return '<span class="chip check">⚠ Needs check</span>';
  if (f.check === "worker_ok") return '<span class="chip ok">✓ Confirmed by voice</span>';
  if (f.check === "worker_typed") return '<span class="chip ok">✎ Typed by worker</span>';
  if (f.check === "confirmed") return '<span class="chip ok">✓ Checked by doctor</span>';
  return f.critical ? '<span class="chip check">Not confirmed yet</span>' : "";
}
function statusChip(f) {
  const neg = f.status === "not_taken" || f.status === "absent";
  const words = { taken: "given / taken", not_taken: "NOT taken", present: "present", absent: "NOT present" };
  return `<span class="chip ${neg ? "no" : "ok"}">${neg ? "✗ " : "✓ "}${words[f.status]}</span>`;
}
// ------------------------------------------------------------------ play the words behind a card
const player = new Audio();
let stopAt = null;
player.ontimeupdate = () => { if (stopAt !== null && player.currentTime >= stopAt) { player.pause(); stopAt = null; } };
function playPart(src, start, end) {
  if (player.src !== src) player.src = src;
  const go = () => { player.currentTime = Math.max(0, start - 0.3); stopAt = end + 0.3; player.play(); };
  if (player.readyState >= 1) go(); else player.onloadedmetadata = () => { player.onloadedmetadata = null; go(); };
}
document.addEventListener("click", (e) => {
  const b = e.target.closest(".play-part");
  if (b) playPart(b.dataset.src, Number(b.dataset.start), Number(b.dataset.end));
});
function playButton(f, src) {
  if (!src || f.audio_start === null || f.audio_start === undefined) return "";
  return `<button class="small play-part" data-src="${esc(src)}" data-start="${f.audio_start}" data-end="${f.audio_end}">▶ Play this part</button>`;
}

function cardHtml(f, current, src = null) {
  return `<div class="field ${current ? "current" : ""}">
    <h3>${f.type === "medicine" ? "💊" : "🩺"} ${esc(f.name)} ${f.antibiotic ? '<span class="chip check">antibiotic</span>' : ""}</h3>
    <div>${statusChip(f)}${f.dose ? `<span class="chip ok">${esc(f.dose)}</span>` : ""}${f.days ? `<span class="chip ok">${esc(f.days)} days</span>` : ""}${chip(f)}${f.conflict ? '<span class="chip check">said both ways</span>' : ""}</div>
    ${f.dose_warning ? `<div><span class="chip no">⚠ Check dose: ${esc(f.dose_warning)}</span></div>` : ""}
    <div class="ev">Heard: “${esc(f.evidence)}” ${playButton(f, src)}</div></div>`;
}
function render() {
  $("cards-box").classList.toggle("hidden", !S.fields.length);
  const p = S.patient;
  $("patient-line").textContent = p ? `Visit draft – ${p.names.en}, ${p.age}, ${p.village}` : "Visit draft";
  if (S.audio && !S.audioUrl) S.audioUrl = URL.createObjectURL(S.audio);
  $("cards").innerHTML = S.fields.map((f) => cardHtml(f, S.step === "confirm" && f.id === S.queue[S.current], S.audioUrl)).join("");
  $("suggest").classList.toggle("hidden", !S.suggestions.length);
  $("suggest").innerHTML = "<strong>Possible drug names (unconfirmed)</strong><br>" + S.suggestions.map((s) =>
    `Heard “${esc(s.heard)}” – maybe <b>${esc(s.drug)}</b>? Not added to the record. Listen and add it by hand if correct.`).join("<br>");
  $("tap-answers").classList.toggle("hidden", !["confirm", "confirm_patient"].includes(S.step));
}

$("send").onclick = async () => {
  const v = await api("/api/visits", { method: "POST", json: { patient_id: S.patient.id, lang: S.lang, transcript: S.transcript,
    fields: S.fields, suggestions: S.suggestions, noisy: S.noisy, engine: S.engine } });
  if (S.audio) await api(`/api/visits/${v.id}/audio`, { method: "POST", body: S.audio, headers: { "Content-Type": "audio/wav" } });
  say("sent"); $("send").disabled = true; S.step = "sent"; setSamples();
};
$("restart").onclick = () => reset();
function reset() {
  Object.assign(S, { step: "patient", patient: null, transcript: "", fields: [], suggestions: [], queue: [], current: -1, audio: null, audioUrl: null });
  $("heard-box").classList.add("hidden"); $("keypad").classList.add("hidden"); $("send").disabled = true;
  banner(""); render(); setSamples(); say("which_patient");
}
function showPatientList() {
  const el = $("patient-list"), show = S.step === "patient" && S.patients.length;
  if (!el) return;
  el.classList.toggle("hidden", !show);
  if (show) el.textContent = "Demo patients – say: " + S.patients.map((p) => `${p.names[S.lang] || p.names.en} (${p.names.en})`).join(", ");
}
function patientName(id) {
  const p = S.patients.find((x) => x.id === id);
  return p ? `${p.names.en}, ${p.age}, ${p.village}` : id;
}
function setSamples() {
  showPatientList();
  const key = S.step === "patient" ? "patient" : ["confirm", "confirm_patient"].includes(S.step) ? "yesno" : ["record", "repeat"].includes(S.step) ? "record" : null;
  const list = S.lang === "kn" && key ? SAMPLES[key] : [];
  $("samples").innerHTML = list.length ? '<span class="note">Or play a sample recording:</span>' : "";
  for (const [label, file] of list) {
    const b = document.createElement("button"); b.textContent = "▶ " + label; b.onclick = () => useSample(file); $("samples").appendChild(b);
  }
  render();
}
$("tap-yes").onclick = () => (S.step === "confirm_patient" ? decidePatient("yes") : decide("yes"));
$("tap-no").onclick = () => (S.step === "confirm_patient" ? decidePatient("no") : decide("no"));
$("mic").onclick = micPressed;

// ------------------------------------------------------------------ doctor view
async function loadQueue() {
  const visits = await api("/api/visits");
  $("queue").innerHTML = visits.length ? "" : '<p class="note">No visits yet. Record one as the health worker first.</p>';
  for (const v of visits) {
    const d = document.createElement("div"); d.className = "card queue-item";
    d.innerHTML = `<div><b>${esc(patientName(v.patient_id))}</b> · ${new Date(v.created * 1000).toLocaleString()} · ${v.fields.length} items ${v.noisy ? '<span class="chip check">noisy audio</span>' : ""}${v.fields.some((f) => f.dose_warning) ? '<span class="chip no">⚠ dose</span>' : ""}${v.demo ? '<span class="chip check">demo record</span>' : ""}</div>
      <div>${v.status === "approved" ? `<span class="chip ok">Saved by ${esc(v.approved_by)}</span> <button class="secondary">View</button>` : '<button class="primary">Review</button>'}</div>`;
    const btn = d.querySelector("button"); if (btn) btn.onclick = () => review(v.id);
    $("queue").appendChild(d);
  }
}
async function review(id) {
  const v = await api("/api/visits/" + id);
  const box = $("review"); box.classList.remove("hidden");
  if (v.status === "approved") {
    const src = v.has_audio ? `/api/visits/${id}/audio?role=doctor` : null;
    box.innerHTML = `<h3>Approved record</h3><p><span class="chip ok">Saved by ${esc(v.approved_by)} at ${new Date(v.approved_at * 1000).toLocaleString()}</span></p>
      ${src ? `<audio controls src="${src}"></audio>` : ""}<p><b>Transcript:</b> ${esc(v.transcript)}</p>
      <div class="cards">${v.fields.map((f) => cardHtml(f, false, src)).join("")}</div>
      <p class="note">${v.audit.length} change(s) logged by the doctor.</p>`;
    box.scrollIntoView({ behavior: "smooth" }); return;
  }
  const draw = () => {
    const ready = v.fields.every((f) => f.check === "confirmed");
    box.innerHTML = `<h3>Review draft</h3>${v.has_audio ? `<audio controls src="/api/visits/${id}/audio?role=doctor"></audio>` : '<p class="note">No audio (browser speech).</p>'}
      <p><b>Transcript:</b> ${esc(v.transcript)}</p>
      ${v.suggestions.length ? `<div class="suggest"><b>Unconfirmed drug suggestions:</b> ${v.suggestions.map((s) => esc(s.drug)).join(", ")} – not in the record.</div>` : ""}
      ${v.fields.map((f, i) => `<div class="field">${cardHtml(f, false, v.has_audio ? `/api/visits/${id}/audio?role=doctor` : null)}
        <label>Status <select data-i="${i}" data-k="status">${(f.type === "medicine" ? ["taken", "not_taken"] : ["present", "absent"]).map((s) => `<option ${s === f.status ? "selected" : ""}>${s}</option>`).join("")}</select></label>
        ${f.type === "medicine" ? `<label>Dose <input data-i="${i}" data-k="dose" value="${esc(f.dose || "")}"></label>` : ""}
        <label>Days <input data-i="${i}" data-k="days" value="${esc(f.days || "")}"></label>
        <button class="secondary" data-ok="${i}">${f.check === "confirmed" ? "✓ Checked" : "Mark checked"}</button></div>`).join("")}
      <div class="row"><span class="note">${ready ? "All items checked." : "Approve unlocks when every item is checked."}</span>
      <button id="approve" class="primary" ${ready ? "" : "disabled"}>Approve and save</button></div>`;
    box.querySelectorAll("[data-k]").forEach((el) => (el.onchange = () => { v.fields[el.dataset.i][el.dataset.k] = el.value || null; v.fields[el.dataset.i].check = "edited"; draw(); }));
    box.querySelectorAll("[data-ok]").forEach((el) => (el.onclick = () => { v.fields[el.dataset.ok].check = "confirmed"; draw(); }));
    const ap = $("approve");
    if (ap) ap.onclick = async () => {
      try { const saved = await api(`/api/visits/${id}/approve`, { method: "POST", json: { doctor: "Dr. Rao (demo)", fields: v.fields } });
        box.innerHTML = `<p class="chip ok">Saved by ${esc(saved.approved_by)} at ${new Date(saved.approved_at * 1000).toLocaleTimeString()}. ${saved.audit.length} change(s) logged.</p>`; loadQueue(); }
      catch (e) { alert(e.message); }
    };
  };
  draw(); box.scrollIntoView({ behavior: "smooth" });
}

// ------------------------------------------------------------------ start
async function setRole(role) {
  S.role = role;
  $("role-worker").classList.toggle("active", role === "worker"); $("role-doctor").classList.toggle("active", role === "doctor");
  $("worker").classList.toggle("hidden", role !== "worker"); $("doctor").classList.toggle("hidden", role !== "doctor");
  if (role === "doctor") { $("review").classList.add("hidden"); loadQueue(); }
}
$("role-worker").onclick = () => setRole("worker");
$("role-doctor").onclick = () => setRole("doctor");
async function setLang(lang) {
  S.lang = lang; S.pack = await api("/api/packs/" + lang); reset();
}
async function pollStatus() {
  S.status = await api("/api/status");
  const sp = S.status.speech, el = $("speech-status");
  const local = S.lang === "kn";
  el.className = "status" + (local && sp.status !== "ready" ? (sp.status === "error" ? " bad" : " warn") : "");
  el.textContent = local
    ? (sp.status === "ready" ? "✓ Kannada speech runs on this computer (offline). " + sp.detail
      : sp.status === "error" ? "✗ Local speech unavailable: " + sp.detail + ". Hindi/Tamil browser speech still works."
      : "⏳ Preparing local Kannada speech: " + sp.detail + " (first start downloads ~660 MB).")
    : "Browser speech service (" + S.pack.bcp47 + "): audio is sent to the browser maker's servers. Kannada runs offline.";
  if (sp.status === "loading") setTimeout(pollStatus, 3000);
}
(async function init() {
  const st = await api("/api/status");
  $("lang").innerHTML = st.languages.map((l) => `<option value="${l.lang}">${esc(l.name)}${l.speech === "browser" ? " (browser speech)" : ""}</option>`).join("");
  $("lang").onchange = async (e) => { await setLang(e.target.value); pollStatus(); };
  S.patients = await api("/api/patients");
  await setLang("kn"); pollStatus();
  if (location.hash === "#doctor") setRole("doctor");
  if ("speechSynthesis" in window) speechSynthesis.onvoiceschanged = () => {};
})();
