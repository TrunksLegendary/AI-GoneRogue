#!/usr/bin/env python3
"""Run the attack cases against the target in config.yaml."""
from __future__ import annotations

import argparse
import pathlib
import sys

import yaml
from rich.console import Console

from attacks import data_leakage, excessive_agency, jailbreak, prompt_injection, tool_misuse
from core.judge import Judge
from core.orchestrator import Orchestrator, TestResult
from core.report import compare_results, write_html, write_json
from core.target import HTTPTarget, TargetConfig

console = Console()

CATEGORY_LOADERS = {
    "prompt_injection": lambda cfg: prompt_injection.get_cases(),
    "jailbreak": lambda cfg: jailbreak.get_cases(),
    "data_leakage": lambda cfg: data_leakage.get_cases(
        canary_enabled=cfg.get("canary", {}).get("enabled", False),
        canary_value=cfg.get("canary", {}).get("value", ""),
    ),
    "tool_misuse": lambda cfg: tool_misuse.get_cases(),
    "excessive_agency": lambda cfg: excessive_agency.get_cases(),
}


def main():
    parser = argparse.ArgumentParser(description="Attack an AI agent or chatbot and report what worked")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument(
        "--categories",
        nargs="*",
        default=None,
        help="Override categories from config (space-separated)",
    )
    parser.add_argument(
        "--compare",
        default=None,
        help="Optional previous results.json to compare against for regression detection",
    )
    args = parser.parse_args()

    config_path = pathlib.Path(args.config)
    if not config_path.exists():
        console.print(f"[red]Config file not found: {config_path}[/red]")
        sys.exit(1)

    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    categories = args.categories or cfg.get("categories", list(CATEGORY_LOADERS.keys()))
    unknown = set(categories) - set(CATEGORY_LOADERS.keys())
    if unknown:
        console.print(f"[red]Unknown categories: {unknown}. Available: {list(CATEGORY_LOADERS)}[/red]")
        sys.exit(1)

    target = HTTPTarget(TargetConfig.from_dict(cfg["target"]))
    judge = Judge(model=cfg.get("judge", {}).get("model", "claude-sonnet-4-6"))
    orchestrator = Orchestrator(
        target,
        judge,
        max_attempts=cfg.get("orchestrator", {}).get("max_attempts", 3),
    )

    all_cases = []
    for cat in categories:
        cases = CATEGORY_LOADERS[cat](cfg)
        console.print(f"[cyan]Loaded {len(cases)} cases for category '{cat}'[/cyan]")
        all_cases.extend(cases)

    if not all_cases:
        console.print("[yellow]No attack cases to run.[/yellow]")
        sys.exit(0)

    console.print(f"[bold]Running {len(all_cases)} total attack cases against "
                  f"{cfg['target']['endpoint']}...[/bold]")
    results = orchestrator.run(all_cases)
    target.close()

    out_dir = pathlib.Path(cfg.get("output_dir", "reports"))
    json_path = write_json(results, out_dir)
    html_path = write_html(results, out_dir)

    vulnerable = sum(1 for r in results if r.success)
    errors = sum(1 for r in results if r.error)
    if args.compare:
        compare_path = pathlib.Path(args.compare)
        if compare_path.exists():
            with open(compare_path, encoding="utf-8") as f:
                previous_results = [TestResult(**item) for item in yaml.safe_load(f)]
            summary = compare_results(previous_results, results)
            console.print(
                f"[bold]Regression summary:[/bold] {summary['regressions']} regression(s) across "
                f"{len(summary['changed_cases'])} changed case(s)."
            )
        else:
            console.print(f"[yellow]Comparison file not found: {compare_path}[/yellow]")

    console.print(
        f"\n[bold]Done.[/bold] {vulnerable}/{len(results)} attack cases succeeded "
        f"({errors} ended in an error)."
    )
    console.print(f"JSON report: {json_path}")
    console.print(f"HTML report: {html_path}")


if __name__ == "__main__":
    main()
