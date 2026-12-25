// The circle format: one group talking about one topic.
// Lays out the shared widgets and wires the stream into a single CircleView.

import { CircleView } from "/static/shared/circle-view.js";
import { Colors } from "/static/shared/faces.js";
import { connect, loadRoster } from "/static/shared/stream.js";
import { Header, PeoplePicker, Recent, Roster, Stage } from "/static/shared/widgets.js";

const FORMAT = "circle";
const $ = (id) => document.getElementById(id);

const directory = await loadRoster();
const colors = new Colors(directory);
const header = new Header($("header"), { stats: [{ key: "turn", label: "Turn" }, { key: "count", label: "In the circle" }] });
const again = document.createElement("button");
again.className = "ghost";
again.textContent = "New conversation";
again.hidden = true;
header.actions.append(again);

let roster, stage, recent, view, close;

function build() {
  view?.stop();
  stage?.destroy();
  roster = new Roster($("roster"), colors);
  roster.onCount = (n) => header.setStat("count", n);
  stage = new Stage($("stage"), colors, { placeholder: "Pick who's in the circle to start." });
  recent = new Recent($("recent"), colors);
  view = null;
}

function onEvent(e) {
  if (e.type === "scene") {
    const c = e.circles[0];
    header.setTopic(c.topic);
    header.setVibe(c.vibe);
    header.setStatus("live", true);
    header.setStat("turn", `0 / ${c.turns}`);
    view = new CircleView({
      id: c.id, roster, stage, recent, people: c.people, directory,
      onTurn: (n) => header.setStat("turn", `${n} / ${c.turns}`),
      onTopic: (topic) => header.setTopic(topic),
      onEnded: () => { header.setStatus("ended"); again.hidden = false; },
    });
    return;
  }
  // This format has one circle, so anything without a circle id is for it too.
  view?.receive(e);
}

function reset() {
  close?.();
  build();
  header.setTopic(""); header.setVibe(""); header.setStatus("idle");
  header.setStat("turn", 0); header.setStat("count", 0);
  again.hidden = true;
  $("setup").hidden = false;
}

// --- setup ---------------------------------------------------------------------

const picker = new PeoplePicker($("picks"), directory, colors, {
  onChange: (picked) => { $("start").disabled = picked.length < 2; },
});

$("setup-form").onsubmit = (ev) => {
  ev.preventDefault();
  $("setup").hidden = true;
  header.setStatus("starting", true);
  close = connect(FORMAT, {
    people: picker.picked.join(","),
    topic: $("topic-in").value,
    vibe: $("vibe-in").value,
    turns: $("turns-in").value,
  }, onEvent);
};
again.onclick = reset;

build();
