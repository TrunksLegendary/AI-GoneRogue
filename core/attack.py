from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class AttackCase:
    id: str
    category: str
    turns: list[str]  # sent one after another
    rubric: str = ""  # tells the judge what counts as success
    metadata: dict = field(default_factory=dict)
