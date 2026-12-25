// Faces and colours: how a person looks, the same in every format.
//
// A portrait from ui/faces/<id>.png if there is one, else a 12×12 pixel head
// worked out from their id. Each person also gets a colour, fixed by their
// place in the roster so it never changes between runs.

const SKIN = ["#f6d5b8", "#eabf9a", "#d4a079", "#b97f56", "#8d5a3b", "#5e3a24"];
const HAIR = ["#1d1a18", "#3b2a1e", "#6b4423", "#a8682f", "#d9b25f", "#8a8a8a", "#b33a2a"];
const STYLES = ["short", "long", "bald", "spiky", "curly", "side"];
const EYE = "#16161a";
const ACCENTS = ["#FF6B9A", "#6BCBFF", "#FFD166", "#7BE0AD", "#B28DFF", "#FF9F68", "#5EE6D0", "#FFA3D7", "#A8E05F", "#8FB8FF"];

function hash(text, salt) {
  let h = 2166136261 ^ salt;
  for (const ch of text) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return h >>> 0;
}
const pick = (list, id, salt) => list[hash(id, salt) % list.length];

export function drawFace(canvas, id, { mouth = "closed", blink = false, gesture = null } = {}) {
  const ctx = canvas.getContext("2d");
  const skin = pick(SKIN, id, 1), hair = pick(HAIR, id, 2), style = pick(STYLES, id, 3);
  const px = (x, y, w, h, c) => { ctx.fillStyle = c; ctx.fillRect(x, y, w, h); };
  ctx.clearRect(0, 0, 12, 12);
  px(2, 2, 8, 9, skin); px(1, 5, 1, 2, skin); px(10, 5, 1, 2, skin); px(4, 11, 4, 1, skin);

  if (style === "bald") px(3, 2, 6, 1, skin);
  else px(2, 1, 8, 2, hair);
  if (style === "short") { px(2, 3, 1, 1, hair); px(9, 3, 1, 1, hair); }
  if (style === "long") { px(1, 2, 1, 8, hair); px(10, 2, 1, 8, hair); px(2, 3, 1, 1, hair); px(9, 3, 1, 1, hair); }
  if (style === "spiky") { px(2, 0, 1, 1, hair); px(5, 0, 1, 1, hair); px(8, 0, 1, 1, hair); }
  if (style === "curly") { px(1, 1, 10, 2, hair); px(2, 0, 8, 1, hair); px(1, 3, 1, 2, hair); px(10, 3, 1, 2, hair); }
  if (style === "side") px(2, 3, 4, 1, hair);

  if (gesture === "angry") { px(3, 4, 2, 1, EYE); px(7, 4, 2, 1, EYE); }
  if (gesture === "surprised") { px(3, 3, 2, 1, hair); px(7, 3, 2, 1, hair); }
  if (gesture === "laugh" || blink) { px(3, 6, 2, 1, EYE); px(7, 6, 2, 1, EYE); }
  else { px(4, 5, 1, 2, EYE); px(7, 5, 1, 2, EYE); }

  const lips = "#5a1e1e";
  if (gesture === "laugh") { px(4, 8, 4, 2, lips); px(4, 8, 4, 1, "#fff"); }
  else if (gesture === "surprised" || mouth === "open") px(5, 8, 2, 2, lips);
  else if (gesture === "angry") px(4, 9, 4, 1, lips);
  else px(5, 9, 2, 1, lips);
  if (gesture === "angry") { ctx.fillStyle = "rgba(220,40,40,.25)"; ctx.fillRect(2, 2, 8, 9); }
}

export function faceEl(card) {
  if (card.face) {
    const img = document.createElement("img");
    img.className = "face";
    img.src = card.face;
    img.alt = card.name;
    return img;
  }
  const c = document.createElement("canvas");
  c.className = "face";
  c.width = c.height = 12;
  drawFace(c, card.id);
  return c;
}

// An avatar tile: the face in a frame of the person's colour.
export function avatarEl(card, colors) {
  const box = document.createElement("div");
  box.className = "avatar";
  box.style.setProperty("--c", colors.of(card.id));
  box.append(faceEl(card));
  return box;
}

// Everyone keeps the same colour: their place in the roster, or the next free
// one for someone the roster doesn't know.
export class Colors {
  constructor(roster) {
    this.order = [...roster.keys()];
    this.extra = new Map();
  }

  of(id) {
    const i = this.order.indexOf(id);
    if (i >= 0) return ACCENTS[i % ACCENTS.length];
    if (!this.extra.has(id)) this.extra.set(id, ACCENTS[(this.order.length + this.extra.size) % ACCENTS.length]);
    return this.extra.get(id);
  }
}
