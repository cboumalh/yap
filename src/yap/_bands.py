from __future__ import annotations

INF = float("inf")


def band(value: float, bands: list[tuple[float, str | None]]) -> str | None:
    # bands: (upper_bound, text) in ascending order; the first bound above
    # value wins. Leave the middle band None so defaults add nothing.
    return next((text for bound, text in bands if value < bound), None)
