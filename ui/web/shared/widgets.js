// The building blocks every format lays out: header, roster, stage, recent
// lines and the people picker. Each widget fills a container it's given and
// only looks inside it, so a page can have several of any of them (a party
// has a roster and stage per circle; a concert has one big stage and many
// small ones).

import { avatarEl, drawFace, faceEl } from "./faces.js";

export const GESTURE = {
  laugh: "*laughs*", cry: "*cries*", angry: "*angry*", surprised: "*surprised*",
  wave: "*waves*", nod: "*nods*", shrug: "*shrugs*",
};
export const REASONS = {
  max_turns: "Reached the turn limit", stopped: "Stopped", lull: "Fizzled out",
  too_few: "Ran out of people", closed: "Closed", error: "Something went wrong",
};
export const recipientsText = (rs) => (rs.includes("*") ? "" : `→ ${rs.join(", ")}`);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Models sometimes mark emphasis the markdown way, *like this*. Lines are
// speech, so the stage drops the asterisks and the recent list highlights the words.
const EMPHASIS = /\*([^*\n]+)\*/g;
export const plain = (text) => text.replace(EMPHASIS, "$1");
const escapeHtml = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const emphasized = (text) => escapeHtml(text).replace(EMPHASIS, "<em>$1</em>");

// --- speaking pace ---------------------------------------------------------------
// Lines type out at about the speed people talk (~13 characters a second, around
// 140 words a minute), with a little unevenness, and breathe at punctuation the
// way a speaker would: a beat at commas, a proper stop at the end of a sentence.

const CHAR_MS = 75;
const PAUSE = { sentence: 650, ellipsis: 950, clause: 300, dash: 380, newline: 500 };
const ABBREVIATIONS = new Set(["mr", "mrs", "ms", "dr", "st", "vs", "etc", "e.g", "i.e", "no", "jr", "sr"]);

// Extra wait after typing text[i]. Punctuation only counts when it ends a word,
// so "3.5", "U.S." and "e.g." don't stall in the middle.
function pauseAfter(text, i) {
  const ch = text[i];
  if (ch === "\n") return PAUSE.newline;
  if (ch === "—" || ch === "–") return PAUSE.dash;
  const next = text[i + 1];
  if (next !== undefined && !/[\s"”'’)\]]/.test(next)) return 0;
  if (ch === "…" || text.slice(i - 2, i + 1) === "...") return PAUSE.ellipsis;
  if (ch === ".") {
    const word = text.slice(0, i).split(/\s/).pop().toLowerCase();
    return ABBREVIATIONS.has(word) || word.includes(".") || /^[a-z]$/i.test(word) ? 0 : PAUSE.sentence;
  }
  if (ch === "!" || ch === "?") return PAUSE.sentence;
  if (ch === "," || ch === ";" || ch === ":") return PAUSE.clause;
  return 0;
}

// How long one character takes, a bit uneven so it doesn't tick like a metronome.
const charDelay = (base) => base * (0.7 + Math.random() * 0.6);

function html(container, markup) {
  container.innerHTML = markup;
  return (cls) => container.querySelector(`.${cls}`);
}

// --- header --------------------------------------------------------------------

export class Header {
  // stats: [{key, label}], shown left to right next to the status badge.
  constructor(container, { stats = [] } = {}) {
    container.classList.add("show-header", "panel");
    const $ = html(container, `
      <div class="topic-block">
        <span class="label topic-label">Topic</span>
        <h1 class="topic">—</h1>
        <div class="vibe-row"><span class="label">Vibe</span><p class="vibe">—</p></div>
      </div>
      <div class="stats">
        ${stats.map((s) => `<div class="stat"><span class="label">${s.label}</span><span class="value" data-stat="${s.key}">0</span></div>`).join("")}
        <div class="stat"><span class="label">Status</span><span class="status" role="status">idle</span></div>
        <span class="actions"></span>
      </div>`);
    this.root = container;
    this.topicEl = $("topic");
    this.vibeEl = $("vibe");
    this.statusEl = $("status");
    this.actions = $("actions");
  }

  setTopic(text) { this.topicEl.textContent = text || "—"; }
  setVibe(text) { this.vibeEl.textContent = text || "—"; }
  setStat(key, value) { const el = this.root.querySelector(`[data-stat="${key}"]`); if (el) el.textContent = value; }
  setStatus(text, live = false) {
    this.statusEl.textContent = text;
    this.statusEl.classList.toggle("live", live);
  }
}

// --- roster ----------------------------------------------------------------------

const ROSTER_SPEED = 22;  // px a second the list drifts when it doesn't fit

export class Roster {
  constructor(container, colors, { title = "The Circle" } = {}) {
    container.classList.add("roster", "panel");
    const $ = html(container, `
      <div class="roster-head"><h2 class="title"></h2><span class="label count"></span></div>
      <div class="roster-list"></div>
      <div class="roster-foot"><span class="label">Now</span><span class="now">—</span></div>`);
    $("title").textContent = title;
    this.list = $("roster-list");
    this.countEl = $("count");
    this.nowEl = $("now");
    this.colors = colors;
    this.members = new Map();  // id -> {card, el, lastGesture}
    this.loop();
  }

  add(card) {
    const known = this.members.get(card.id);
    if (known) { known.el.classList.remove("gone"); return; }
    const el = document.createElement("div");
    el.className = "agent";
    el.style.setProperty("--c", this.colors.of(card.id));
    el.title = card.description || "";
    el.innerHTML = `<div class="who"><div class="names"><span class="name"></span><span class="desc"></span></div></div><span class="chip">listening</span>`;
    el.querySelector(".who").prepend(avatarEl(card, this.colors));
    el.querySelector(".name").textContent = card.name;
    el.querySelector(".desc").textContent = card.description || "";
    this.list.appendChild(el);
    this.members.set(card.id, { card, el, lastGesture: null });
    this.updateCount();
  }

  remove(id) {
    const m = this.members.get(id);
    if (!m) return;
    m.el.classList.remove("on", "thinking");
    m.el.classList.add("gone");
    this.chip(id, "left");
    setTimeout(() => { m.el.remove(); this.members.delete(id); this.updateCount(); }, 1500);
  }

  card(id) { return this.members.get(id)?.card; }
  byName(name) { return [...this.members.values()].find((m) => m.card.name === name)?.card; }
  chip(id, text) { const m = this.members.get(id); if (m) m.el.querySelector(".chip").textContent = text; }

  // state: "speaking", "thinking", or null for nobody.
  spotlight(id, state, { gesture = null, addressed = [] } = {}) {
    for (const [mid, m] of this.members) {
      if (m.el.classList.contains("gone")) continue;
      m.el.classList.remove("on", "thinking");
      this.chip(mid, m.lastGesture ? GESTURE[m.lastGesture] : "listening");
    }
    for (const name of addressed) { const c = this.byName(name); if (c) this.chip(c.id, "addressed"); }
    const m = this.members.get(id);
    if (!m || !state) return;
    if (state === "speaking") m.lastGesture = gesture;
    m.el.classList.add(state === "speaking" ? "on" : "thinking");
    this.chip(id, state === "speaking" ? "ON AIR" : "thinking…");
  }

  // With more people than fit, the list scrolls by itself in an endless loop:
  // the cards drift up, and each one that leaves the top rejoins at the bottom,
  // so everyone keeps coming round. It holds still while the pointer is on it,
  // and stops for good once the list is taken off the page.
  loop(speed = ROSTER_SPEED) {
    const list = this.list;
    let shift = 0, last = null, paused = false;
    list.addEventListener("pointerenter", () => { paused = true; });
    list.addEventListener("pointerleave", () => { paused = false; });
    const step = (t) => {
      if (!list.isConnected && last !== null) return;
      const dt = last === null ? 0 : Math.min(t - last, 100) / 1000;
      last = t;
      // Measured from the cards' own heights, so the drift itself can't change it.
      const style = getComputedStyle(list);
      const gap = parseFloat(style.rowGap) || 0;
      const cards = [...list.children];
      const height = cards.reduce((sum, c) => sum + c.offsetHeight, 0) + gap * Math.max(0, cards.length - 1)
        + parseFloat(style.paddingTop) + parseFloat(style.paddingBottom);
      const fits = height <= list.clientHeight + 1;
      list.classList.toggle("looping", !fits);
      if (fits) shift = 0;
      else if (!paused) {
        shift += speed * dt;
        for (let first; (first = list.firstElementChild) && shift >= first.offsetHeight + gap;) {
          shift -= first.offsetHeight + gap;
          list.append(first);
        }
      }
      list.style.setProperty("--shift", `${-shift}px`);
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  get count() { return [...this.members.values()].filter((m) => !m.el.classList.contains("gone")).length; }
  updateCount() { const n = this.count; this.countEl.textContent = n ? `${n} people` : ""; this.onCount?.(n); }
  setNow(text) { this.nowEl.textContent = text || "—"; }
}

// --- stage -------------------------------------------------------------------------

const stages = new Set();

// One animation loop for every stage on the page: blinking, the mouth moving
// while a line types out, and the voice bars.
let blinkAt = 0;
function animate(t) {
  if (t > blinkAt + 150) blinkAt = t + 2000 + Math.random() * 3000;
  for (const stage of stages) stage.frame(t, t > blinkAt);
  requestAnimationFrame(animate);
}
requestAnimationFrame(animate);

export class Stage {
  constructor(container, colors, { placeholder = "Waiting for someone to speak.", charMs = CHAR_MS, holdMs = 1500 } = {}) {
    container.classList.add("stage");
    const $ = html(container, `
      <header class="stage-head">
        <div class="speaker">
          <div class="big-face"></div>
          <div class="speaker-text">
            <div class="speaker-line"><h2 class="speaker-name">Waiting…</h2><span class="chip target" hidden></span></div>
            <span class="speaker-sub"></span>
          </div>
        </div>
        <div class="activity">
          <div class="bars" aria-hidden="true"><span></span><span></span><span></span><span></span><span></span><span></span></div>
          <span class="chip mode idle">Idle</span>
        </div>
      </header>
      <div class="quote-box"><blockquote class="quote empty"></blockquote></div>
      <footer class="stage-foot">
        <div class="room"><span class="label">Room:</span></div>
        <span class="next"></span>
      </footer>`);
    this.root = container;
    this.colors = colors;
    this.faceBox = $("big-face");
    this.nameEl = $("speaker-name");
    this.targetEl = $("target");
    this.subEl = $("speaker-sub");
    this.modeEl = $("mode");
    this.quoteEl = $("quote");
    this.roomEl = $("room");
    this.nextEl = $("next");
    this.bars = [...container.querySelectorAll(".bars span")];
    this.charMs = charMs;
    this.holdMs = holdMs;
    this.current = null;
    this.typing = false;
    this.clear(placeholder);
    stages.add(this);
  }

  show(card, message, { gesture = null, sub = "" } = {}) {
    this.current = { card, gesture, until: gesture ? performance.now() + 2500 : 0 };
    this.root.style.setProperty("--c", this.colors.of(card.id));
    this.faceBox.replaceChildren(faceEl(card));
    this.nameEl.textContent = card.name;
    this.targetEl.hidden = false;
    this.targetEl.textContent = (recipientsText(message.recipients) || "→ everyone").toUpperCase();
    this.subEl.textContent = sub;
    this.subEl.title = sub;  // the whole thing, when it's cut short
    this.setMode(gesture ? GESTURE[gesture] : "Speaking now");
    const n = message.content.length;
    this.quoteEl.className = "quote" + (n > 220 ? " longer" : n > 100 ? " long" : "");
  }

  // Types the line out at speaking pace; `speed` > 1 types faster (pauses shrink
  // too). Stops early once `stopped()` says so.
  async type(text, { speed = () => 1, stopped = () => false } = {}) {
    text = plain(text);
    const box = this.quoteEl.parentElement;
    this.quoteEl.classList.add("typing");
    this.typing = true;
    for (let i = 1; i <= text.length; i++) {
      if (stopped()) break;
      this.quoteEl.textContent = `“${text.slice(0, i)}`;
      box.scrollTop = box.scrollHeight;
      await sleep((charDelay(this.charMs) + pauseAfter(text, i - 1)) / speed());
    }
    this.quoteEl.textContent = `“${text}”`;
    this.quoteEl.classList.remove("typing");
    this.typing = false;
  }

  hold(speed = 1) { return sleep(this.holdMs / speed); }

  setMode(text, idle = false) { this.modeEl.textContent = text; this.modeEl.classList.toggle("idle", idle); }
  setNext(text) { this.nextEl.textContent = text || ""; }
  setQuote(text) { this.quoteEl.className = "quote empty"; this.quoteEl.textContent = text; }

  roomEvent(text) {
    const el = document.createElement("span");
    el.className = "chip";
    el.textContent = text;
    this.roomEl.querySelector(".label").after(el);
    for (const old of [...this.roomEl.querySelectorAll(".chip")].slice(3)) old.remove();
  }

  clear(placeholder = "") {
    this.current = null;
    this.typing = false;
    this.root.style.removeProperty("--c");
    this.faceBox.replaceChildren();
    this.nameEl.textContent = "Waiting…";
    this.targetEl.hidden = true;
    this.subEl.textContent = "";
    this.setMode("Idle", true);
    this.setNext("");
    this.setQuote(placeholder);
    for (const c of this.roomEl.querySelectorAll(".chip")) c.remove();
  }

  frame(t, blink) {
    const cur = this.current;
    if (cur && !cur.card.face) {
      const canvas = this.faceBox.querySelector("canvas");
      if (canvas) drawFace(canvas, cur.card.id, {
        mouth: this.typing && Math.floor(t / 120) % 3 ? "open" : "closed",
        blink,
        gesture: t < cur.until ? cur.gesture : null,
      });
    }
    this.bars.forEach((b, i) => {
      const h = this.typing ? 6 + Math.abs(Math.sin(t / 110 + i * 1.7)) * 22 : 4;
      b.style.height = `${Math.round(h)}px`;
    });
  }

  destroy() { stages.delete(this); }
}

// --- recent lines --------------------------------------------------------------------

export class Recent {
  constructor(container, colors, { size = 5, title = "Recently in the circle" } = {}) {
    container.classList.add("recent", "panel");
    const $ = html(container, `
      <header class="recent-head"><h3 class="title"></h3><span class="label">Last ${size} turns</span></header>
      <ul></ul>`);
    $("title").textContent = title;
    this.list = container.querySelector("ul");
    this.colors = colors;
    this.size = size;
    this.clear();
  }

  push({ card, message, gesture }) {
    this.lines.unshift({ card, message, gesture });
    this.lines = this.lines.slice(0, this.size);
    this.list.replaceChildren(...this.lines.map(({ card, message, gesture }) => {
      const li = document.createElement("li");
      li.style.setProperty("--c", this.colors.of(card.id));
      li.innerHTML = `<div class="meta"><span class="who"></span><span class="tag to"></span>${gesture ? `<span class="tag">${plain(GESTURE[gesture])}</span>` : ""}</div><p></p>`;
      li.querySelector(".who").textContent = card.name;
      li.querySelector(".to").textContent = recipientsText(message.recipients);
      li.querySelector("p").innerHTML = emphasized(message.content);
      return li;
    }));
  }

  clear() {
    this.lines = [];
    this.list.innerHTML = `<li class="none">Nothing said yet.</li>`;
  }
}

// --- people picker -------------------------------------------------------------------

export class PeoplePicker {
  constructor(container, roster, colors, { onChange = () => {} } = {}) {
    container.classList.add("picker");
    this.picked = [];
    this.chips = new Map();
    for (const card of roster.values()) {
      const el = document.createElement("div");
      el.className = "pick";
      el.title = card.description || "";
      const order = document.createElement("span");
      order.className = "order";
      el.append(avatarEl(card, colors), card.name, order);
      el.onclick = () => {
        this.picked = this.picked.includes(card.id) ? this.picked.filter((i) => i !== card.id) : [...this.picked, card.id];
        this.render();
        onChange(this.picked);
      };
      container.appendChild(el);
      this.chips.set(card.id, el);
    }
  }

  render() {
    for (const [id, el] of this.chips) {
      const i = this.picked.indexOf(id);
      el.classList.toggle("on", i >= 0);
      el.querySelector(".order").textContent = i >= 0 ? i + 1 : "";
    }
  }
}
