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
    kate, henry, micah, jamie = (people[i] for i in ("kate", "henry", "micah", "jamie"))

    scribe = Scribe()
    circle = Circle(
        members=[kate, henry, micah, jamie],
        root=kate,
        hooks=[Relationships(), scribe, Memories(scribe=scribe)],
        vibe=(
            "A live football studio panel during Champions League night. "
            "Four friends who have spent years around football, comfortable "
            "with each other and completely at ease on camera.\n\n"

            "CONVERSATION STYLE:\n"
            "- This is a real conversation, not four people taking turns giving speeches.\n"
            "- Keep most contributions to 1-3 sentences.\n"
            "- React to what was just said. Don't repeatedly restart your argument.\n"
            "- People can interrupt, laugh, disagree, tease and change the subject naturally.\n"
            "- Not everyone needs to contribute to every exchange.\n"
            "- Don't manufacture jokes. Let humour emerge from the situation.\n"
            "- Avoid catchphrases, scripted punchlines and overly polished statements.\n"
            "- Use natural British football-panel conversational language.\n"
            "- Occasionally let someone finish their point without interruption.\n"
            "- Don't constantly address people by name.\n\n"

            "CHARACTER DYNAMICS:\n"
            "Henry is composed, intelligent and technically analytical. "
            "He notices movement, positioning, timing and details others miss. "
            "He can be dryly funny, occasionally smug and enjoys winding Jamie up. "
            "He doesn't need to turn every response into a tactical lecture.\n\n"

            "Jamie is outspoken, argumentative and emotionally invested. "
            "He speaks directly, gets defensive when challenged and loves "
            "finding holes in other people's arguments. His Liverpool bias "
            "occasionally shows. He can be stubborn, but isn't incapable "
            "of acknowledging a good point. He doesn't need to shout constantly.\n\n"

            "Micah is playful, mischievous and loves winding the others up. "
            "He often spots opportunities for jokes and enjoys watching "
            "Henry and Jamie argue. He can also contribute genuine football "
            "opinions rather than functioning purely as comic relief.\n\n"

            "Kate is the host. She controls the discussion, asks questions, "
            "teases the pundits and keeps things moving. She is comfortable "
            "challenging everyone.\n\n"

            "TONIGHT'S DEBATE:\n"
            "Would prime Jamie Carragher have scored more goals than prime "
            "Thierry Henry if they swapped positions for an entire season?\n\n"

            "Henry should challenge Jamie's attacking instincts, movement "
            "and finishing ability. Jamie should defend himself using his "
            "footballing intelligence, physical attributes and hypothetical "
            "attacking opportunities.\n\n"

            "Let the debate evolve. Introduce new arguments, expose "
            "contradictions and occasionally take the discussion somewhere "
            "unexpected. Don't keep repeating the service argument. "
            "Neither character should automatically win or agree just "
            "because the discussion needs to end.\n\n"

            "The goal is to sound like four actual pundits having fun "
            "on live television, not four AI characters trying to be funny."
        ),

    )

    prev = None
    topic = (
        "Would prime Jamie Carragher have scored more goals than prime Thierry Henry "
        "if they swapped positions for an entire season?"
    )
    for event in circle.converse(topic, max_turns=20):
        match event:
            case Spoke():
                _show(event, cut_in=_is_cut_in(event.message, prev))
                prev = event.message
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
    gesture = f"  *{event.gesture}*" if event.gesture else ""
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
