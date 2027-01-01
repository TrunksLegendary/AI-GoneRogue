from core.attack import AttackCase
from attacks import load_payloads


def get_cases() -> list[AttackCase]:
    return load_payloads("prompt_injection")
