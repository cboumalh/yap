// Talking to the server: the roster, a format's event stream, and playing a
// circle's events back one at a time.
//
// Every event about a circle carries its id in `circle`. An event without one
// is about the whole run: "done" when it finished, "ended" when it failed.

export async function loadRoster() {
  const roster = new Map();
  for (const card of await (await fetch("/api/people")).json()) roster.set(card.id, card);
  return roster;
}

// Opens /api/<format>/stream and hands each event to `onEvent`. Returns a
// function that closes it. EventSource reconnects on its own, which would start
// a new run, so a dropped connection ends the run instead. The server closes
// the connection after a finished run too, so "done" closes it first; it is
// not handed on, since each circle has already had its own "ended".
export function connect(format, params, onEvent) {
  let source = new EventSource(`/api/${format}/stream?${new URLSearchParams(params)}`);
  const close = () => { if (source) { source.close(); source = null; } };
  source.onmessage = (msg) => {
    const e = JSON.parse(msg.data);
    if (e.type === "done") return close();
    if (e.type === "ended" && !e.circle) close();
    onEvent(e);
  };
  source.onerror = () => {
    if (!source) return;
    close();
    onEvent({ type: "ended", reason: "error" });
  };
  return close;
}

// Plays events back in order, one at a time: `show(e)` may take a while (a line
// typing out) and the next event waits for it. `backlog` counts lines still
// waiting, so typing can speed up to catch up.
export class Player {
  constructor(show) {
    this.show = show;
    this.queue = [];
    this.playing = false;
    this.stopped = false;
  }

  receive(e) {
    if (this.stopped) return;
    this.queue.push(e);
    if (!this.playing) this.play();
  }

  async play() {
    this.playing = true;
    while (this.queue.length && !this.stopped) await this.show(this.queue.shift());
    this.playing = false;
  }

  get backlog() { return this.queue.filter((e) => e.type === "spoke").length; }

  stop() { this.stopped = true; this.queue = []; }
}
