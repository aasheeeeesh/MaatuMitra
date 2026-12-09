"use strict";
// Manual entry vs voice-assisted review. Both modes edit the same rows and use the same server check.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const UNITS = ["", "mg", "ml", "tablet", "capsule", "spoon"];
const WHOSE = [["", "Whose? (optional)"], ["patient", "For this patient"], ["household", "Family member's – not a prescription"], ["unsure", "Not sure"]];
const T = { setup: null, plan: [], i: 0, drugs: [], rows: [], start0: null, suggestions: [], events: [], checks: 0,
  first: null, startRows: [], correctAt: null, timer: null, nextRowId: 1 };

async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(opts.json); }
  const r = await fetch(path, { ...opts, headers });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || r.statusText);
  return data;
}
const now = () => (performance.now() - T.start0) / 1000;
function event(what, detail = {}) { T.events.push({ t: T.start0 ? +now().toFixed(2) : 0, what, ...detail }); }

(async function init() {
  T.setup = await api("/api/study/setup");
  T.drugs = (await api("/api/packs/kn")).drugs;
  $("role").innerHTML = '<option value="">choose…</option>' + Object.entries(T.setup.roles).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
})();

$("begin").onclick = async () => {
  const pid = $("pid").value.trim().toUpperCase(), role = $("role").value;
  if (!/^P\d{2,3}$/.test(pid) || !role) return alert("Enter an ID like P01 and choose the participant's role.");
  try { T.plan = await api("/api/study/plan/" + pid); } catch (e) { return alert(e.message); }
  T.pid = pid; T.role = role;
  $("plan-box").innerHTML = `<p><b>${esc(pid)}</b> starts with <b>${T.plan[0].mode === "manual" ? "manual entry" : "voice-assisted review"}</b>.</p><ol>` +
    T.plan.map((t) => `<li>${t.mode === "manual" ? "Manual" : "Assisted"} · ${t.practice ? "practice" : esc(t.pair)} · ${t.medicines} medicine(s)</li>`).join("") +
    `</ol><div class="row"><button class="primary" id="go">Start task 1</button></div>`;
  $("go").onclick = () => { $("setup").classList.add("hidden"); openTask(0); };
};

function openTask(i) {
  const t = T.plan[i];
  Object.assign(T, { i, rows: [], suggestions: [], events: [], checks: 0, first: null, startRows: [], correctAt: null, start0: null, nextRowId: 1 });
  $("task").classList.remove("hidden"); $("work").classList.add("hidden"); $("finish").classList.add("hidden");
  $("start").classList.remove("hidden"); $("check-result").textContent = ""; $("fnote").value = "";
  $("task-title").textContent = `Task ${i + 1} of ${T.plan.length} · ${t.mode === "manual" ? "Manual entry" : "Voice-assisted review"}${t.practice ? " · practice" : ""}`;
  $("task-help").textContent = t.mode === "manual"
    ? "Listen to the visit and type every medicine: its name, whether it was NOT taken, and the dose if one was said."
    : "Listen to the visit. The app has filled what it heard. Check every row, fix mistakes, keep or reject the possible names, add anything missed.";
  $("visit-audio").src = t.audio; $("timer").textContent = "0.0 s";
  $("visit-audio").onplay = () => event("played_visit_audio");
  window.scrollTo(0, 0);
}

$("start").onclick = async () => {
  const t = T.plan[T.i];
  T.start0 = performance.now(); event("start");
  T.timer = setInterval(() => ($("timer").textContent = now().toFixed(1) + " s"), 100);
  $("start").classList.add("hidden"); $("work").classList.remove("hidden");
  if (t.mode === "assisted") {
    $("assist-status").textContent = "The app is listening to the recording…";
    renderRows();
    try {
      const wav = await (await fetch(t.audio)).blob();
      const res = await api("/api/transcribe?lang=kn&medicine_context=true", { method: "POST", body: wav, headers: { "Content-Type": "audio/wav" } });
      const d = res.visit_draft || { fields: [], suggestions: [] };
      T.audioUrl = t.audio;
      for (const f of d.fields.filter((f) => f.type === "medicine")) {
        const [value, unit] = (f.dose || "").split(" ");
        T.rows.push({ id: T.nextRowId++, drug: f.name, not_taken: f.status === "not_taken", dose_value: value || "", dose_unit: unit || "", whose: "",
          origin: "app", heard: f.evidence, audio_start: f.audio_start, audio_end: f.audio_end });
      }
      T.suggestions = d.suggestions;
      $("assist-status").textContent = `The app finished in ${res.seconds} s. Heard: “${res.text}”`;
      event("draft_ready", { rows: T.rows.length, suggestions: T.suggestions.length, app_seconds: res.seconds });
    } catch (e) { $("assist-status").textContent = "The app could not process the audio: " + e.message; event("assist_failed", { error: e.message }); }
  }
  T.startRows = T.rows.map((r) => ({ ...r }));
  renderRows();
};

function play(start, end) {
  const a = $("visit-audio"); a.currentTime = Math.max(0, start - 0.3); a.play();
  const stop = () => { if (a.currentTime >= end + 0.3) { a.pause(); a.removeEventListener("timeupdate", stop); } };
  a.addEventListener("timeupdate", stop); event("played_excerpt", { start, end });
}
const drugOptions = (sel) => '<option value="">choose medicine…</option>' + T.drugs.map((d) => `<option value="${esc(d.id)}" ${d.id === sel ? "selected" : ""}>${esc(d.id)} · ${esc(d.local)}</option>`).join("");
function renderRows() {
  $("suggestions").innerHTML = T.suggestions.map((s, i) => `<div class="suggest-card suggest">
      <div>Possible medicine: heard “${esc(s.heard)}” ${Number.isFinite(s.audio_start) ? `<button class="small" data-play="${s.audio_start},${s.audio_end}">▶ Play this part</button>` : ""}</div>
      <div class="row wrap" style="justify-content:flex-start">${(s.alternatives || [s.drug]).map((n) => `<button class="secondary" data-keep="${i}" data-name="${esc(n)}">✓ Keep ${esc(n)}</button>`).join("")}
      <button class="small" data-reject="${i}">✗ Not said</button></div></div>`).join("");
  $("rows").innerHTML = T.rows.map((r, i) => `<div class="med-row">
      ${r.origin === "app" ? `<div class="origin">Filled by the app from “${esc(r.heard)}” ${Number.isFinite(r.audio_start) ? `<button class="small" data-play="${r.audio_start},${r.audio_end}">▶ Play</button>` : ""}</div>` : ""}
      ${r.origin === "kept" ? `<div class="origin">Kept from a possible name (“${esc(r.heard)}”)</div>` : ""}
      <label>Medicine <select data-i="${i}" data-k="drug">${drugOptions(r.drug)}</select></label>
      <label class="check-line"><input type="checkbox" data-i="${i}" data-k="not_taken" ${r.not_taken ? "checked" : ""}> NOT taken / stopped / advised against</label>
      <div class="inline"><label>Dose <input data-i="${i}" data-k="dose_value" value="${esc(r.dose_value)}" inputmode="decimal" placeholder="e.g. 500" size="6"></label>
      <label>Unit <select data-i="${i}" data-k="dose_unit">${UNITS.map((u) => `<option ${u === r.dose_unit ? "selected" : ""} value="${u}">${u || "–"}</option>`).join("")}</select></label>
      <label>Whose <select data-i="${i}" data-k="whose">${WHOSE.map(([v, l]) => `<option value="${v}" ${v === r.whose ? "selected" : ""}>${l}</option>`).join("")}</select></label></div>
      <div><button class="small" data-del="${i}">✗ Remove this row</button></div></div>`).join("");
  document.querySelectorAll("[data-play]").forEach((b) => (b.onclick = () => play(...b.dataset.play.split(",").map(Number))));
  document.querySelectorAll("[data-keep]").forEach((b) => (b.onclick = () => {
    const [s] = T.suggestions.splice(Number(b.dataset.keep), 1);
    T.rows.push({ id: T.nextRowId++, drug: b.dataset.name, not_taken: false, dose_value: "", dose_unit: "", whose: "", origin: "kept", heard: s.heard, proposed: s.drug });
    event("kept_suggestion", { proposed: s.drug, chosen: b.dataset.name }); renderRows();
  }));
  document.querySelectorAll("[data-reject]").forEach((b) => (b.onclick = () => {
    const [s] = T.suggestions.splice(Number(b.dataset.reject), 1); event("rejected_suggestion", { proposed: s.drug }); renderRows();
  }));
  document.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => {
    const [r] = T.rows.splice(Number(b.dataset.del), 1); event("removed_row", { drug: r.drug, origin: r.origin || "typed" }); renderRows();
  }));
  document.querySelectorAll("#rows [data-k]").forEach((el) => (el.onchange = () => {
    const r = T.rows[el.dataset.i], k = el.dataset.k, v = el.type === "checkbox" ? el.checked : el.value;
    event("edit", { row: r.id, field: k, from: r[k], to: v }); r[k] = v;
  }));
}
$("add-row").onclick = () => { T.rows.push({ id: T.nextRowId++, drug: "", not_taken: false, dose_value: "", dose_unit: "", whose: "", origin: "typed" }); event("added_row"); renderRows(); };

const submitted = () => T.rows.map(({ drug, not_taken, dose_value, dose_unit, whose }) => ({ drug, not_taken, dose_value: dose_value || null, dose_unit: dose_unit || null, whose: whose || null }));
$("check").onclick = async () => {
  const t = T.plan[T.i];
  const r = await api("/api/study/check", { json: { visit_id: t.visit_id, meds: submitted() }, method: "POST" });
  T.checks++; if (!T.first) T.first = r; event("check", { correct: r.correct });
  if (r.correct) return finish("correct");
  if (T.checks >= T.setup.max_checks) return finish("incomplete");
  $("check-result").textContent = `Not correct yet. Listen again and review every row. (${T.checks} of ${T.setup.max_checks} checks used)`;
};
$("give-up").onclick = () => { event("gave_up"); finish("incomplete"); };

function edits() {
  const start = new Map(T.startRows.map((r) => [r.id, r]));
  const end = new Map(T.rows.map((r) => [r.id, r]));
  let names = 0, status = 0, dose = 0;
  for (const [id, r] of end) {
    const s = start.get(id); if (!s) continue;
    if (s.drug !== r.drug) names++;
    if (!!s.not_taken !== !!r.not_taken) status++;
    if ((s.dose_value || "") !== (r.dose_value || "") || (s.dose_unit || "") !== (r.dose_unit || "")) dose++;
  }
  return { names_changed: names, rows_removed: [...start.keys()].filter((id) => !end.has(id)).length,
    rows_added: [...end.keys()].filter((id) => !start.has(id)).length, status_changed: status, dose_changed: dose,
    suggestions_left: T.suggestions.length };
}
function finish(outcome) {
  clearInterval(T.timer);
  T.outcome = outcome; T.total = now(); if (outcome === "correct") T.correctAt = T.total;
  $("work").classList.add("hidden"); $("finish").classList.remove("hidden");
  $("finish-line").innerHTML = outcome === "correct"
    ? `<span class="chip ok">✓ Correct draft in ${T.total.toFixed(1)} s</span>`
    : `<span class="chip no">Left incomplete after ${T.total.toFixed(1)} s</span>`;
}
$("next").onclick = async () => {
  const t = T.plan[T.i];
  const strip = (rows) => rows.map(({ drug, not_taken, dose_value, dose_unit, whose, origin }) => ({ drug, not_taken, dose_value: dose_value || null, dose_unit: dose_unit || null, whose: whose || null, origin }));
  try {
    await api("/api/study/observations", { method: "POST", json: {
      participant: T.pid, role: T.role, task: t.task, mode: t.mode, visit_id: t.visit_id, practice: t.practice,
      outcome: T.outcome, seconds_to_correct: T.correctAt === null ? null : +T.correctAt.toFixed(2), seconds_total: +T.total.toFixed(2),
      checks: T.checks, first_check: T.first, starting_rows: strip(T.startRows), final_rows: strip(T.rows), edits: edits(),
      events: T.events, facilitator_note: $("fnote").value.trim() } });
  } catch (e) { return alert("Not saved: " + e.message); }
  if (T.i + 1 < T.plan.length) openTask(T.i + 1);
  else { $("task").classList.add("hidden"); $("done").classList.remove("hidden"); }
};
