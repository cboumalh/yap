from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()
os.environ.pop("AWS_PROFILE", None)  # force bearer token path

from yap import Circle, Person  # noqa: E402


def main() -> None:
    walid = Person(
        name="Walid",
        public_description="Messi guy, Argentine romantic",
        system_prompt=(
            "You're Walid. Messi is the greatest. You care about how he plays, "
            "not stats. You get annoyed when people bring numbers."
        ),
    )
    ahmed = Person(
        name="Ahmed",
        public_description="Numbers guy, Ronaldo fan",
        system_prompt=(
            "You're Ahmed. Ronaldo, obviously. You cite stats because they're real. "
            "Vibes-arguments annoy you."
        ),
    )
    omar = Person(
        name="Omar",
        public_description="Old-school, thinks modern football is ruined",
        system_prompt=(
            "You're Omar. Maradona and Pelé are the real conversation. Modern "
            "football is ruined — too much money, too much analytics. You're "
            "tired of this argument but can't stop."
        ),
    )

    circle = Circle(
        members=[walid, ahmed, omar],
        vibe=(
            "2 a.m. at the cafe, coffee cold, nobody's leaving until this is settled. "
            "Casual spoken register — the way three friends actually argue. "
            "Short sentences. Fragments. Trail off. Interrupt yourself. "
            "No aphorisms, no slogans, no polished one-liners. "
            "If a sentence sounds like it belongs on a poster, it doesn't belong here. "
            "Replies stay under 25 words."
        ),
    )

    for msg in circle.converse("Who's the GOAT in soccer?", max_turns=8):
        target = ", ".join(msg.recipients)
        print(f"[{msg.speaker} → {target}]\n{msg.content}\n")


if __name__ == "__main__":
    main()
