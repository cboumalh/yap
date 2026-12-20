from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from yap import (  # noqa: E402
    BROADCAST,
    Circle,
    Ended,
    Joined,
    Left,
    Memories,
    Message,
    Relationships,
    Scribe,
    Silence,
    Spoke,
    load_people,
)


def main() -> None:
    people = load_people(Path(__file__).parent / "people")
    walid, ahmed, omar, karim = (people[i] for i in ("walid", "ahmed", "omar", "karim"))

    scribe = Scribe()
    circle = Circle(
        members=[walid, ahmed, omar],
        hooks=[Relationships(), scribe, Memories(scribe=scribe)],
        vibe=(
            "2 a.m. at the cafe, coffee cold, the argument that never ends. "
            "Casual spoken register — the way friends actually argue. "
            "Short sentences. Fragments. Trail off. Interrupt yourself. "
            "No aphorisms, no slogans, no polished one-liners. "
            "If a sentence sounds like it belongs on a poster, it doesn't belong here."
        )
    )

    # After which line each scripted moment happens.
    events = {
        6: ("Karim walks up", lambda: circle.add(karim)),
        14: ("Omar checks the time", lambda: circle.remove("Omar")),
    }

    prev = None
    lines = 0
    for event in circle.converse("Who's the GOAT in soccer?", max_turns=20):
        match event:
            case Spoke():
                _show(event, cut_in=_is_cut_in(event.message, prev))
                prev = event.message
                lines += 1
                if scripted := events.get(lines):
                    note, happen = scripted
                    print(f"   ~ {note} ~\n")
                    happen()
                    prev = None  # next up is an intro or goodbye, not a cut-in
            case Joined():
                print(f"   + {event.person} joined\n")
            case Left():
                print(f"   - {event.person} left\n")
            case Silence():
                print("   ...\n")
            case Ended():
                print(f"-- conversation ended: {event.reason} --")


def _show(event: Spoke, *, cut_in: bool) -> None:
    msg = event.message
    tag = "  (jumps in)" if cut_in else ""
    gesture = ""
    if event.gesture:
        gesture = f"  *{event.gesture}*"
    print(f"[{msg.speaker} → {', '.join(msg.recipients)}]{tag}{gesture}\n{msg.content}\n")


def _is_cut_in(msg: Message, prev: Message | None) -> bool:
    # They spoke up on a line addressed to someone else.
    return (
        prev is not None
        and BROADCAST not in prev.recipients
        and msg.speaker not in prev.recipients
    )


if __name__ == "__main__":
    main()
