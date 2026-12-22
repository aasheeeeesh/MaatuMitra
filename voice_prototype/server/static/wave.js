// The visit recording as a picture: real peaks from the WAV, with every item marked where it was heard.
// One shared player, so two parts can never talk over each other.
"use strict";

const icon = (name) => `<svg class="icon" aria-hidden="true"><use href="/static/icons.svg#${name}"></use></svg>`;
const player = new Audio();
let stopAt = null, playId = 0;
const absolute = (src) => new URL(src, location.href).href;
const waves = new Set();
const peaksCache = new Map();

function playPart(src, start, end) {
  const id = ++playId, url = absolute(src);
  if (player.src !== url) player.src = url;
  const go = () => {
    if (id !== playId) return; // another part was chosen while this one was loading
    player.currentTime = Math.max(0, start - 0.3); stopAt = end === null ? null : end + 0.3;
    player.play().catch(() => {});
  };
  if (player.readyState >= 1) go(); else player.addEventListener("loadedmetadata", go, { once: true });
}
function stopPlaying() { playId++; stopAt = null; player.pause(); }
player.addEventListener("timeupdate", () => { if (stopAt !== null && player.currentTime >= stopAt) { stopAt = null; player.pause(); } });
const redrawAll = () => waves.forEach((w) => (w.el.isConnected ? w.draw() : waves.delete(w)));
function tick() { redrawAll(); if (!player.paused) requestAnimationFrame(tick); }
["play", "pause", "seeked", "ended"].forEach((e) => player.addEventListener(e, () => (e === "play" ? tick() : redrawAll())));
window.addEventListener("resize", () => waves.forEach((w) => { w.layout(); w.draw(); }));
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", redrawAll);

function loadPeaks(src) {
  if (!peaksCache.has(src)) {
    peaksCache.set(src, (async () => {
      const r = await fetch(src);
      if (!r.ok) throw new Error("recording not available");
      const audio = await new OfflineAudioContext(1, 1, 16000).decodeAudioData(await r.arrayBuffer());
      const x = audio.getChannelData(0), n = 400, step = x.length / n, peaks = new Float32Array(n);
      for (let i = 0; i < n; i++) for (let j = Math.floor(i * step); j < (i + 1) * step && j < x.length; j++) peaks[i] = Math.max(peaks[i], Math.abs(x[j]));
      const top = Math.max(0.01, ...peaks);
      return { peaks: peaks.map((p) => p / top), duration: audio.duration };
    })().catch((e) => { peaksCache.delete(src); throw e; }));
  }
  return peaksCache.get(src);
}
const clock = (s) => Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");

/* marks: [{ label, start, end, tone: "ok" | "check" | "no" }] */
function mountWave(el, src, marks = [], onTime = null) {
  el.innerHTML = `<div class="wave"><button type="button" class="wave-play" aria-label="Play the recording">${icon("play")}</button>
    <div class="wave-main"><div class="wave-plot"><canvas></canvas><input type="range" class="wave-seek" min="0" max="1000" value="0" aria-label="Position in the recording"></div>
    <div class="wave-marks"></div></div><span class="wave-time"></span></div>`;
  const canvas = el.querySelector("canvas"), seek = el.querySelector(".wave-seek"), btn = el.querySelector(".wave-play"),
    box = el.querySelector(".wave-marks"), time = el.querySelector(".wave-time");
  const url = absolute(src), list = marks.filter((m) => Number.isFinite(m.start) && Number.isFinite(m.end) && m.end > m.start);
  let data = null, wasPlaying = null;
  const here = () => player.src === url;
  const w = {
    el: canvas,
    layout() {
      if (!data) return;
      const width = box.clientWidth, lanes = [];
      box.replaceChildren();
      for (const m of [...list].sort((a, b) => a.start - b.start)) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "wave-mark " + m.tone; b.textContent = m.label;
        b.setAttribute("aria-label", "Play where " + m.label + " was heard");
        b.onclick = () => playPart(src, m.start, m.end);
        box.append(b);
        const want = Math.max(Math.ceil(b.offsetWidth) + 2, ((m.end - m.start) / data.duration) * width);
        const span = Math.min(want, width), left = Math.max(0, Math.min((m.start / data.duration) * width, width - span));
        let lane = lanes.findIndex((right) => right + 6 <= left);
        if (lane < 0) lane = lanes.push(0) - 1;
        lanes[lane] = left + span;
        b.style.cssText = `left:${left}px;width:${span}px;top:${lane * 38}px`;
      }
      box.style.height = lanes.length ? lanes.length * 38 - 6 + "px" : "0";
    },
    draw() {
      const at = here() ? player.currentTime : 0, playing = here() && !player.paused;
      if (playing !== wasPlaying) {
        wasPlaying = playing; btn.innerHTML = icon(playing ? "pause" : "play");
        btn.setAttribute("aria-label", playing ? "Pause the recording" : "Play the recording");
      }
      if (!data) return;
      const dpr = window.devicePixelRatio || 1, W = canvas.clientWidth, H = canvas.clientHeight;
      if (canvas.width !== Math.round(W * dpr)) canvas.width = Math.round(W * dpr);
      if (canvas.height !== Math.round(H * dpr)) canvas.height = Math.round(H * dpr);
      const g = canvas.getContext("2d"), css = getComputedStyle(canvas), color = (n) => css.getPropertyValue(n).trim();
      g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
      const tones = { ok: color("--wave-ok"), check: color("--wave-check"), no: color("--wave-no") }, idle = color("--wave-idle");
      const bars = Math.max(1, Math.floor(W / 5));
      for (let i = 0; i < bars; i++) {
        const a = Math.floor((i / bars) * data.peaks.length), z = Math.max(a + 1, Math.floor(((i + 1) / bars) * data.peaks.length));
        let p = 0; for (let j = a; j < z; j++) p = Math.max(p, data.peaks[j]);
        const t = ((i + 0.5) / bars) * data.duration, m = list.find((k) => t >= k.start && t <= k.end);
        const h = Math.max(3, p * (H - 4));
        g.fillStyle = m ? tones[m.tone] : idle;
        g.globalAlpha = at > 0 && t > at ? 0.55 : 1;
        g.beginPath(); g.roundRect(i * 5 + 1, (H - h) / 2, 3, h, 1.5); g.fill();
      }
      g.globalAlpha = 1;
      if (at > 0) { g.fillStyle = color("--wave-head"); g.fillRect(Math.min(W - 2, (at / data.duration) * W), 0, 2, H); }
      time.textContent = clock(at > 0 ? at : data.duration);
      seek.value = Math.round((at / data.duration) * 1000);
      if (onTime) onTime(playing ? at : null);
    },
  };
  waves.add(w); w.draw();
  btn.onclick = () => {
    if (here() && !player.paused) return stopPlaying();
    const done = !here() || player.ended || player.currentTime >= (data ? data.duration - 0.05 : Infinity);
    playPart(src, done ? 0 : player.currentTime + 0.3, null);
  };
  seek.oninput = () => { if (data) playPart(src, (seek.value / 1000) * data.duration + 0.3, null); };
  loadPeaks(src).then((d) => { data = d; w.layout(); w.draw(); document.fonts.ready.then(() => w.layout()); })
    .catch(() => { el.innerHTML = '<p class="note">The recording could not be loaded.</p>'; });
}
