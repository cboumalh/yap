"""What every format shares: how a run is opened, streamed and closed.

A format turns a request (people, topic, ...) into a stream of plain-dict
events for the page. Every event about a circle carries that circle's id in
"circle", so a format with several circles (a party, a concert) can send them
all down one stream and the page can route each event to the right view.

The first event of every stream is a "scene": what the format is and which
circles it has, with their people. The server ends every stream with a run-wide
event, one without "circle": "done" when the format finished, or "ended" with
reason "error" when it failed. The page needs that because a closed connection
alone can't tell a finished run from a dropped one.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any, Protocol

from yap import BROADCAST, Person
from yap.circle.dialogue import Reply

UI = Path(__file__).resolve().parent.parent
PEOPLE = UI.parent / "demos" / "people"
FACES = UI / "faces"  # optional portraits: faces/<person id>.png, .jpg or .webp
FACE_TYPES = (".png", ".jpg", ".jpeg", ".webp")

Query = Mapping[str, str]
Event = dict[str, Any]


class Session(Protocol):
    def events(self) -> Iterator[Event]: ...

    def close(self) -> None: ...


class Format(Protocol):
    name: str   # used in URLs: /<name> for the page, /api/<name>/stream for events
    title: str

    def open(self, query: Query, *, fake: bool) -> Session:
        """Check the request and set the run up. Raise ValueError if it's bad."""
        ...


def card(person: Person) -> Event:
    face = next((FACES / f"{person.id}{t}" for t in FACE_TYPES if (FACES / f"{person.id}{t}").is_file()), None)
    return {
        "id": person.id,
        "name": person.name,
        "description": person.public_description or "",
        "face": f"/faces/{face.name}" if face else None,
    }


def number(query: Query, key: str, default: int, low: int, high: int) -> int:
    raw = query.get(key, "").strip() or str(default)
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{key} must be a number") from None
    if not low <= value <= high:
        raise ValueError(f"{key} must be between {low} and {high}")
    return value


# --- fake people: canned lines, no model calls ---------------------------------

# Now and then a fake person moves the group on, to show topic changes.
_TOPICS = ["Best pizza topping", "Worst film of the decade", "Is cereal soup?", "Who'd win in a fight"]

_LINES = [
    "Nah, nah, hold on. That's not what I said at all.",
    "Look, I'll be honest with you, I've changed my mind on this.",
    "You can't be serious. Every single time with you!",
    "Fair point, fair point. But hear me out for a second.",
    "That's the worst take I've heard all year, and it's December.",
    "I was there. I saw it. Trust me on this one.",
    "Okay, but what about the other side of it?",
    "Stop. Just stop. You know I'm right.",
    "Ha! Go on then, explain that one to me.",
    "Honestly? I don't think any of us know.",
]


def fake_voice(person: Person, others: Callable[[], list[str]]) -> None:
    """Make `person` answer with canned lines. `others` gives who they could address."""

    def utter(instruction: str, schema: type) -> Any:
        time.sleep(random.uniform(0.6, 1.4))
        names = others()
        recipients = [BROADCAST] if not names or random.random() < 0.5 else [random.choice(names)]
        gesture = random.choice(["laugh", "angry", "surprised", "nod", "shrug", "wave"]) if random.random() < 0.3 else None
        if schema is Reply:
            new_topic = random.choice(_TOPICS) if random.random() < 0.08 else None
            return Reply(content=random.choice(_LINES), recipients=recipients, gesture=gesture, new_topic=new_topic)
        return schema.model_construct()

    person.utter = utter  # type: ignore[method-assign]
