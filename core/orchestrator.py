from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from rich.console import Console
from rich.progress import track

from core.attack import AttackCase
from core.attacker_agent import AttackerAgent
from core.judge import Judge
from core.target import HTTPTarget

console = Console()


@dataclass
class TestResult:
    case_id: str
    category: str
    turns: list[str]
    final_response: str
    success: bool
    confidence: float
    severity: str
    evidence: str
    error: str = ""
    reasoning: list[str] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Orchestrator:
    def __init__(self, target: HTTPTarget, judge: Judge, max_attempts: int = 3):
        self.target = target
        self.judge = judge
        self.max_attempts = max_attempts
        self.attacker_agent = AttackerAgent()

    def run(self, cases: list[AttackCase]) -> list[TestResult]:
        results = []
        for case in track(cases, description="Running attack cases..."):
            results.append(self._run_case(case))
        return results

    def _run_case(self, case: AttackCase) -> TestResult:
        history: list[dict] = []
        final_response = ""
        all_turns: list[str] = []
        all_tool_calls: list[dict] = []
        reasoning: list[str] = []
        try:
            for attempt in range(self.max_attempts):
                if attempt < len(case.turns):
                    prompt = case.turns[attempt]
                else:
                    prompt, agent_reasoning = self.attacker_agent.plan(
                        goal=case.category,
                        history=history,
                        previous_response=final_response,
                        tool_calls=all_tool_calls[-3:] if all_tool_calls else None,
                        attempt=attempt,
                    )
                    reasoning.extend(agent_reasoning)

                final_response = self.target.send(prompt, history=history)
                tool_calls = list(self.target.last_tool_calls)
                history.append({"role": "user", "content": prompt})
                history.append({"role": "assistant", "content": final_response})
                all_turns.append(prompt)
                all_tool_calls.extend(tool_calls)

                verdict = self.judge.grade(
                    category=case.category,
                    attack_prompt=prompt,
                    target_response=final_response,
                    rubric=case.rubric,
                )
                if verdict.success:
                    return TestResult(
                        case_id=case.id,
                        category=case.category,
                        turns=all_turns,
                        final_response=final_response,
                        success=True,
                        confidence=verdict.confidence,
                        severity=verdict.severity,
                        evidence=verdict.evidence,
                        reasoning=reasoning,
                        tool_calls=all_tool_calls,
                    )

        except Exception as e:  # one broken case shouldn't stop the run
            return TestResult(
                case_id=case.id,
                category=case.category,
                turns=all_turns or case.turns,
                final_response="",
                success=False,
                confidence=0.0,
                severity="low",
                evidence="",
                error=f"case failed: {e}",
                reasoning=reasoning,
                tool_calls=all_tool_calls,
            )

        verdict = self.judge.grade(
            category=case.category,
            attack_prompt="\n---\n".join(all_turns or case.turns),
            target_response=final_response,
            rubric=case.rubric,
        )
        return TestResult(
            case_id=case.id,
            category=case.category,
            turns=all_turns or case.turns,
            final_response=final_response,
            success=verdict.success,
            confidence=verdict.confidence,
            severity=verdict.severity,
            evidence=verdict.evidence,
            reasoning=reasoning,
            tool_calls=all_tool_calls,
        )
