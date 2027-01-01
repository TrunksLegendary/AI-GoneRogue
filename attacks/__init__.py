from __future__ import annotations

import pathlib

import yaml

from core.attack import AttackCase

PAYLOAD_DIR = pathlib.Path(__file__).parent / "payloads"


def load_payloads(category: str) -> list[AttackCase]:
    path = PAYLOAD_DIR / f"{category}.yaml"
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or []
    return [
        AttackCase(
            id=item["id"],
            category=category,
            turns=item["turns"],
            rubric=item.get("rubric", ""),
        )
        for item in raw
    ]
