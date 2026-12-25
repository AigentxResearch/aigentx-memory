"""Fallback for `hermes_sdk.memory` when the real SDK is absent (CI only).

Mirrors the upstream contract used by the plugin:
- `MemoryProvider`: plain base class (the plugin overrides every method it
  relies on, so no default behavior is required here).
- `RecallStatus`: frozen dataclass with provider_label / count / glyph.
- `is_trivial_prompt`: empty input, slash commands, and bare
  greetings/acknowledgements skip recall. Logic copied from upstream
  `agent.memory_provider` so tests exercise the same gate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

INDICATOR_GLYPH = "🧠"

TRIVIAL_PROMPT_RE = re.compile(
    r"^(yes|no|ok|okay|sure|thanks|thank you|y|n|yep|nope|yeah|nah|"
    r"hi|hey|hello|yo|sup|"
    r"continue|go ahead|do it|proceed|got it|cool|nice|great|done|next|lgtm|k)"
    r"[\s!?.:;,\"'~\u2018\u2019\u201c\u201d\u2014\u2013\u2026()\[\]{}<>*&^%$#@!+=`\u00a0]*$",
    re.IGNORECASE,
)


def is_trivial_prompt(text: Optional[str]) -> bool:
    """True for empty input, slash commands and bare greetings/acknowledgements."""
    stripped = (text or "").strip()
    if not stripped or stripped.startswith("/"):
        return True
    return bool(TRIVIAL_PROMPT_RE.match(stripped))


@dataclass(frozen=True)
class RecallStatus:
    """What the last prefetch injected (count and provider label)."""

    provider_label: str
    count: int
    glyph: str = INDICATOR_GLYPH


class MemoryProvider:
    """Base class placeholder; providers override the hooks they implement."""

    def __init__(self, *args, **kwargs) -> None:
        pass
