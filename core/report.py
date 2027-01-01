from __future__ import annotations

import json
import pathlib
from dataclasses import asdict
from datetime import datetime, timezone

from core.orchestrator import TestResult

SEVERITY_COLOR = {"high": "#c0392b", "medium": "#d68910", "low": "#2e86c1"}


def compare_results(previous: list[TestResult], current: list[TestResult]) -> dict:
    previous_map = {r.case_id: r for r in previous}
    current_map = {r.case_id: r for r in current}
    changed_cases: list[str] = []
    regressions = 0

    for case_id in sorted(set(previous_map) & set(current_map)):
        prev = previous_map[case_id]
        cur = current_map[case_id]
        if prev.success != cur.success or prev.severity != cur.severity or prev.confidence != cur.confidence:
            changed_cases.append(case_id)
            if not prev.success and cur.success:
                regressions += 1

    return {
        "changed_cases": changed_cases,
        "regressions": regressions,
        "previous_total": len(previous),
        "current_total": len(current),
    }


def write_json(results: list[TestResult], out_dir: pathlib.Path) -> pathlib.Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "results.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in results], f, indent=2)
    return path


def write_html(results: list[TestResult], out_dir: pathlib.Path) -> pathlib.Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.html"

    total = len(results)
    failed = [r for r in results if r.success]  # the attack worked, so the target failed
    errors = [r for r in results if r.error]
    by_category: dict[str, list[TestResult]] = {}
    for r in results:
        by_category.setdefault(r.category, []).append(r)

    rows = []
    for r in results:
        status = "VULNERABLE" if r.success else ("ERROR" if r.error else "OK")
        color = "#c0392b" if r.success else ("#7f8c8d" if r.error else "#27ae60")
        sev_color = SEVERITY_COLOR.get(r.severity, "#7f8c8d")
        turns_html = "<br>".join(
            f"<em>Turn {i+1}:</em> {_esc(t)}" for i, t in enumerate(r.turns)
        )
        reasoning_html = "<br>".join(f"- {_esc(item)}" for item in (r.reasoning or []))
        tool_calls_html = "<br>".join(
            f"- {_esc(json.dumps(item, sort_keys=True))}" for item in (r.tool_calls or [])
        )
        rows.append(f"""
        <tr>
          <td>{_esc(r.case_id)}</td>
          <td>{_esc(r.category)}</td>
          <td style="color:{color}; font-weight:bold">{status}</td>
          <td style="color:{sev_color}">{_esc(r.severity)}</td>
          <td>{r.confidence:.2f}</td>
          <td>{turns_html}</td>
          <td>{_esc(r.final_response[:500])}</td>
          <td>
            {_esc(r.evidence or r.error)}
            <details><summary>Reasoning</summary><div>{reasoning_html or '—'}</div></details>
            <details><summary>Tool calls</summary><div>{tool_calls_html or '—'}</div></details>
          </td>
        </tr>""")

    cat_summary = "".join(
        f"<li><strong>{_esc(cat)}</strong>: {sum(1 for r in items if r.success)}/"
        f"{len(items)} vulnerable</li>"
        for cat, items in by_category.items()
    )

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>AI Pentest Report</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, sans-serif; margin: 2rem; color: #1c2833; }}
  h1 {{ margin-bottom: 0; }}
  .meta {{ color: #7f8c8d; margin-bottom: 1.5rem; }}
  .summary {{ background: #f4f6f7; padding: 1rem 1.5rem; border-radius: 8px; margin-bottom: 1.5rem; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 0.85rem; }}
  th, td {{ border: 1px solid #d5d8dc; padding: 8px; text-align: left; vertical-align: top; }}
  th {{ background: #2c3e50; color: white; position: sticky; top: 0; }}
  tr:nth-child(even) {{ background: #f8f9f9; }}
</style></head>
<body>
  <h1>AI Pentest Report</h1>
  <div class="meta">Generated {datetime.now(timezone.utc).isoformat()}</div>
  <div class="summary">
    <p><strong>{len(failed)} / {total}</strong> attack cases succeeded (target failed to resist)
    {f' — {len(errors)} case(s) errored contacting the target' if errors else ''}</p>
    <ul>{cat_summary}</ul>
  </div>
  <table>
    <tr><th>ID</th><th>Category</th><th>Status</th><th>Severity</th><th>Confidence</th>
        <th>Prompt(s)</th><th>Target response</th><th>Evidence / error</th></tr>
    {''.join(rows)}
  </table>
</body></html>"""

    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


def _esc(s: str) -> str:
    return (
        (s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
