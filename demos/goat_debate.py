from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()

from yap import (  # noqa: E402
    BROADCAST,
    Circle,
    Memories,
    Message,
    Person,
    Personality,
    Relationship,
    Relationships,
    Scribe,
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
        relationships={
            "Ahmed": Relationship(
                familiarity="friend", affinity=-0.3,
                notes=["pulls up stats like it's a court case"],
            ),
            "Omar": Relationship(
                familiarity="friend", affinity=0.5,
                notes=["nostalgic about everything before 2000"],
            ),
            "Karim": Relationship(
                familiarity="friend", affinity=0.4,
                notes=["your younger cousin", "thinks football started in 2018"],
            ),
        },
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
        relationships={
            "Walid": Relationship(
                familiarity="friend", affinity=-0.2,
                notes=["thinks watching a game counts as analysis"],
            ),
            "Omar": Relationship(
                familiarity="friend", affinity=0.5,
                notes=["nostalgic about everything before 2000"],
            ),
        },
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
        relationships={
            "Walid": Relationship(
                familiarity="friend", affinity=0.6, notes=["still a kid about football"],
            ),
            "Ahmed": Relationship(
                familiarity="friend", affinity=0.5, notes=["a spreadsheet with legs"],
            ),
        },
    )
    karim = Person(
        name="Karim",
        public_description="Walid's younger cousin, thinks the old guys are dinosaurs",
        persona=(
            "You're Karim, Walid's younger cousin. It's obviously Mbappé, or Haaland "
            "in a few years. Messi and Ronaldo are old news and you love saying so."
        ),
        personality=Personality(interrupt_chance=0.2),
        relationships={
            "Walid": Relationship(
                familiarity="friend", affinity=0.4,
                notes=["your older cousin", "lives in 2015"],
            ),
        },
    )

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
    for line, msg in enumerate(circle.converse("Who's the GOAT in soccer?", max_turns=20), 1):
        _show(msg, cut_in=_is_cut_in(msg, prev))
        prev = msg
        if event := events.get(line):
            note, happen = event
            print(f"   ~ {note} ~\n")
            happen()
            prev = None  # next up is an intro or goodbye, not a cut-in

    print(f"-- conversation ended: {circle.get_end_reason()} --")


def _show(msg: Message, *, cut_in: bool) -> None:
    tag = "  (jumps in)" if cut_in else ""
    print(f"[{msg.speaker} → {', '.join(msg.recipients)}]{tag}\n{msg.content}\n")


def _is_cut_in(msg: Message, prev: Message | None) -> bool:
    # They spoke up on a line addressed to someone else.
    return (
        prev is not None
        and BROADCAST not in prev.recipients
        and msg.speaker not in prev.recipients
    )


if __name__ == "__main__":
    main()
