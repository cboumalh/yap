"""The conversation formats the UI can show. Add a new one here.

Each format has a page at /<name> (ui/web/<name>/index.html) and an event
stream at /api/<name>/stream.
"""

from __future__ import annotations

from .base import FACE_TYPES, FACES, PEOPLE, Format, Session, card
from .circle import CircleFormat

FORMATS: dict[str, Format] = {f.name: f for f in [CircleFormat()]}

__all__ = ["FACES", "FACE_TYPES", "FORMATS", "PEOPLE", "Format", "Session", "card"]
