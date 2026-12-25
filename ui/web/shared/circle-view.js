// One circle on screen: turns that circle's events into what its roster, stage
// and recent list show, playing them back one at a time so all three stay in
// step with the words being typed.
//
// A format makes one CircleView per circle it shows. Roster and recent are
// optional, so a compact view (a party table, the crowd at a concert) can be
// just a stage.

import { Player } from "./stream.js";
import { REASONS } from "./widgets.js";

export class CircleView {
  // `directory` is everyone who could take part (for people who join later).
  constructor({ id, roster = null, stage, recent = null, people = [], directory = new Map(), onTurn = () => {}, onTopic = () => {}, onEnded = () => {} }) {
    this.id = id;
    this.roster = roster;
    this.stage = stage;
    this.recent = recent;
    this.onTurn = onTurn;
    this.onTopic = onTopic;
    this.onEnded = onEnded;
    this.directory = directory;
    this.cards = new Map(people.map((c) => [c.id, c]));
    this.turn = 0;
    this.shown = null;  // the line on stage; moves to "recent" when the next one starts
    this.player = new Player((e) => this.show(e));
    people.forEach((c) => roster?.add(c));
    stage.setQuote("Settling in…");
  }

  // Everything for this circle comes through here, as it arrives.
  receive(e) {
    // Who's thinking now, ahead of the line still being typed.
    if (e.type === "thinking") this.stage.setNext(`Next up: ${e.person}`);
    if (e.type === "ended") this.stage.setNext("");
    this.player.receive(e);
  }

  stop() { this.player.stop(); }

  card(id, name) {
    return this.cards.get(id) || this.directory.get(id) || { id, name: name || "?", description: "" };
  }

  now(text) { this.roster?.setNow(text); }

  async show(e) {
    switch (e.type) {
      case "thinking":
        this.roster?.spotlight(e.person_id, "thinking");
        this.now(`${e.person} is thinking…`);
        if (!this.stage.typing && !this.shown) this.stage.setMode("Thinking", true);
        break;

      case "spoke": {
        const card = this.card(e.person_id, e.message.speaker);
        if (this.shown) this.recent?.push(this.shown);
        this.shown = { card, message: e.message, gesture: e.gesture };
        this.turn += 1;
        this.onTurn(this.turn);
        const addressed = e.message.recipients.includes("*") ? [] : e.message.recipients;
        this.roster?.spotlight(e.person_id, "speaking", { gesture: e.gesture, addressed });
        this.stage.show(card, e.message, {
          gesture: e.gesture,
          sub: [`Turn ${this.turn}`, card.description].filter(Boolean).join(" · "),
        });
        this.now(`${card.name} has the floor`);
        // Stay at speaking pace; only hurry a little when lines pile up.
        const speed = () => Math.min(1.6, 1 + 0.2 * this.player.backlog);
        await this.stage.type(e.message.content, { speed, stopped: () => this.player.stopped });
        await this.stage.hold(speed());
        break;
      }

      case "joined": {
        const card = this.card(e.person_id, e.person);
        this.cards.set(card.id, card);
        this.roster?.add(card);
        this.stage.roomEvent(`${e.person} joined`);
        this.now(`${e.person} joined`);
        break;
      }

      case "left":
        this.roster?.remove(e.person_id);
        this.stage.roomEvent(`${e.person} left`);
        this.now(`${e.person} left`);
        break;

      case "topic":
        this.onTopic(e.topic);
        this.stage.roomEvent(e.person ? `${e.person} changed topic` : "new topic");
        this.now(e.person ? `${e.person} changed the topic: ${e.topic}` : `New topic: ${e.topic}`);
        break;

      case "silence":
        this.roster?.spotlight(null);
        this.stage.roomEvent("silence");
        this.now("Nobody picks it up…");
        break;

      case "ended": {
        const why = REASONS[e.reason] || e.reason;
        this.roster?.spotlight(null);
        this.stage.setMode(why, true);
        this.now(why);
        this.onEnded(e.reason);
        break;
      }
    }
  }
}
