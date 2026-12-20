from __future__ import annotations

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
    Person,
    Personality,
    Relationship,
    Relationships,
    Scribe,
    Silence,
    Spoke,
)


def main() -> None:
    walid = Person(
        name="Walid",
        public_description="Messi guy, Argentine romantic",
        persona=(
            "You're Walid. Messi is the greatest. You care about how he plays, "
            "not stats. You get annoyed when people bring numbers."
        ),
        # Never lets a Messi slight go unanswered.
        personality=Personality(responsiveness=1.0),
    )
    ahmed = Person(
        name="Ahmed",
        public_description="Numbers guy, Ronaldo fan",
        persona=(
            "You're Ahmed. Ronaldo, obviously. You cite stats because they're real. "
            "Vibes-arguments annoy you."
        ),
        # Can't resist cutting in with a number; short and punchy.
        personality=Personality(interrupt_chance=0.4, verbosity=0.3),
    )
    omar = Person(
        name="Omar",
        public_description="Old-school, thinks modern football is ruined",
        persona=(
            "You're Omar. Maradona and Pelé are the real conversation. Modern "
            "football is ruined — too much money, too much analytics. You're "
            "tired of this argument but can't stop."
        ),
        # Rambles about the old days, but sometimes too tired to bite.
        personality=Personality(verbosity=0.85, responsiveness=0.7),
    )
    karim = Person(
        name="Karim",
        public_description="Walid's younger cousin, thinks the old guys are dinosaurs",
        persona=(
            "You're Karim, Walid's younger cousin. It's obviously Mbappé, or Haaland "
            "in a few years. Messi and Ronaldo are old news and you love saying so."
        ),
        personality=Personality(interrupt_chance=0.2),
    )

    # Relationships point at people, so they're set once everyone exists.
    walid.know(ahmed, Relationship(
        familiarity="friend", affinity=-0.3,
        notes=["pulls up stats like it's a court case"],
    ))
    walid.know(omar, Relationship(
        familiarity="friend", affinity=0.5,
        notes=["nostalgic about everything before 2000"],
    ))
    walid.know(karim, Relationship(
        familiarity="friend", affinity=0.4,
        notes=["your younger cousin", "thinks football started in 2018"],
    ))
    ahmed.know(walid, Relationship(
        familiarity="friend", affinity=-0.2,
        notes=["thinks watching a game counts as analysis"],
    ))
    ahmed.know(omar, Relationship(
        familiarity="friend", affinity=0.5,
        notes=["nostalgic about everything before 2000"],
    ))
    omar.know(walid, Relationship(
        familiarity="friend", affinity=0.6, notes=["still a kid about football"],
    ))
    omar.know(ahmed, Relationship(
        familiarity="friend", affinity=0.5, notes=["a spreadsheet with legs"],
    ))
    karim.know(walid, Relationship(
        familiarity="friend", affinity=0.4,
        notes=["your older cousin", "lives in 2015"],
    ))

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
                print(f"   + {event.character} joined\n")
            case Left():
                print(f"   - {event.character} left\n")
            case Silence():
                print("   ...\n")
            case Ended():
                print(f"-- conversation ended: {event.reason} --")


def _show(event: Spoke, *, cut_in: bool) -> None:
    msg = event.message
    tag = "  (jumps in)" if cut_in else ""
    gesture = ""
    if action := event.action:
        gesture = f"  *{action.action}*"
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
