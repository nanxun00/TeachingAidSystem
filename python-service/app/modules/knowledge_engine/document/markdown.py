"""Shared Markdown fence handling."""

from __future__ import annotations

import re
from dataclasses import dataclass

OPENING_FENCE_PATTERN = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
CLOSING_FENCE_PATTERN = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")


@dataclass(frozen=True, slots=True)
class FenceState:
    marker: str
    length: int


def fence_transition(
    line: str,
    state: FenceState | None,
) -> FenceState | None:
    if state is None:
        opening = OPENING_FENCE_PATTERN.fullmatch(line)
        if opening is None:
            return None
        marker = opening.group(1)
        if marker[0] == "`" and "`" in opening.group(2):
            return None
        return FenceState(marker=marker[0], length=len(marker))

    closing = CLOSING_FENCE_PATTERN.fullmatch(line)
    if (
        closing is not None
        and closing.group(1)[0] == state.marker
        and len(closing.group(1)) >= state.length
    ):
        return None
    return state
