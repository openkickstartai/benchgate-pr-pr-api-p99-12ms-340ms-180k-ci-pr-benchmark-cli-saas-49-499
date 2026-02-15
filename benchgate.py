#!/usr/bin/env python3
"""BenchGate - PR-level performance regression detection engine."""
import json, re, sys, os
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional

import click
import numpy as np
from scipy import stats


@dataclass
class BenchResult:
    name: str
    values: List[float]
    unit: str = "ns/op"


@dataclass
class Comparison:
    name: str
    baseline_mean: float
    current_mean: float
    change_pct: float
    p_value: float
    cohens_d: float
    unit: str
    regression: bool
    budget_exceeded: bool = False
    budget_limit: Optional[float] = None


def parse_go_bench(text: str) -> Dict[str, BenchResult]:
    """Parse Go testing.B benchmark output into BenchResult dict."""
    results: Dict[str, BenchResult] = {}
    for line in text.strip().split("\n"):
        m = re.match(r"^(Benchmark\w+)\S*\s+\d+\s+([\d.]+)\s+(ns/op)", line)
        if m:
            name, val, unit = m.group(1), float(m.group(2)), m.group(3)
            results.setdefault(name, BenchResult(name=name, values=[], unit=unit))
            results[name].values.append(val)
    return results


def parse_json_bench(text: str) -> Dict[str, BenchResult]:
    """Parse JSON benchmark format: [{name, values, unit?}]."""
    data = json.loads(text)
    return {
        d["name"]: BenchResult(d["name"], d["values"], d.get("unit", "ns/op"))
        for d in data
    }


def parse_bench(filepath: str) -> Dict[str, BenchResult]:
    """Auto-detect format and parse benchmark file."""
    text = open(filepath).read()
    return parse_json_bench(text) if filepath.endswith(".json") else parse_go_bench(text)


def compare(
    baseline: BenchResult,
    current: BenchResult,
    threshold: float = 0.05,
    min_effect: float = 0.5,
) -> Comparison:
    """Statistically compare two benchmark runs using Mann-Whitney U + Cohen's d."""
    b = np.array(baseline.values, dtype=float)
    c = np.array(current.values, dtype=float)
    b_mean, c_mean = float(np.mean(b)), float(np.mean(c))
    change_pct = ((c_mean - b_mean) / b_mean * 100) if b_mean else 0.0
    if len(b) >= 3 and len(c) >= 3:
        p_value = float(stats.mannwhitneyu(b, c, alternative="two-sided").pvalue)
    else:
        p_value = 1.0
    pooled_std = float(np.sqrt((np.var(b, ddof=1) + np.var(c, ddof=1)) / 2)) or 1.0
    cohens_d = abs(c_mean - b_mean) / pooled_std
    regression = p_value < threshold and cohens_d >= min_effect and c_mean > b_mean
    return Comparison(
        name=baseline.name, baseline_mean=b_mean, current_mean=c_mean,
        change_pct=change_pct, p_value=p_value, cohens_d=cohens_d,
        unit=baseline.unit, regression=regression,
    )


def apply_budgets(comparisons: List[Comparison], budgets: dict) -> List[Comparison]:
    """Check each comparison against absolute performance budgets."""
    for c in comparisons:
        limit = budgets.get(c.name, {}).get("max")
        if limit is not None and c.current_mean > float(limit):
            c.budget_exceeded = True
            c.budget_limit = float(limit)
    return comparisons


def format_report(comparisons: List[Comparison]) -> str:
    """Generate Markdown report table."""
    lines = [
        "## \U0001f6a6 BenchGate Report\n",
        "| Benchmark | Baseline | Current | Change | P-value | Cohen's d | Status |",
        "|-----------|----------|---------|--------|---------|-----------|--------|",
    ]
    for c in comparisons:
        if c.regression:
            st = "\U0001f534 REGRESS"
        elif c.budget_exceeded:
            st = "\u26a0\ufe0f BUDGET"
        else:
            st = "\u2705 PASS"
        lines.append(
            f"| {c.name} | {c.baseline_mean:.1f} | {c.current_mean:.1f} "
            f"| {c.change_pct:+.1f}% | {c.p_value:.4f} | {c.cohens_d:.2f} | {st} |"
        )
    return "\n".join(lines)


def load_config(path: str) -> dict:
    """Load YAML config if it exists."""
    if not os.path.exists(path):
        return {}
    import yaml
    with open(path) as f:
        return yaml.safe_load(f) or {}


@click.command()
@click.argument("baseline")
@click.argument("current")
@click.option("--config", "-c", default="benchgate.yml", help="YAML config path")
@click.option("--threshold", "-t", default=0.05, type=float, help="P-value threshold")
@click.option("--min-effect", "-e", default=0.5, type=float, help="Min Cohen's d")
@click.option("--output", "-o", default=None, help="Write report to file")
@click.option("--json-out", is_flag=True, help="Output JSON instead of Markdown")
def main(baseline, current, config, threshold, min_effect, output, json_out):
    """BenchGate: Catch performance regressions before they hit production."""
    base = parse_bench(baseline)
    curr = parse_bench(current)
    cfg = load_config(config)
    comps = [compare(base[n], curr[n], threshold, min_effect) for n in base if n in curr]
    comps = apply_budgets(comps, cfg.get("budgets", {}))
    report = json.dumps([asdict(c) for c in comps], indent=2) if json_out else format_report(comps)
    click.echo(report)
    if output:
        with open(output, "w") as f:
            f.write(report)
    fails = [c for c in comps if c.regression or c.budget_exceeded]
    if fails:
        click.echo(f"\n\u274c {len(fails)} issue(s) detected. Merge BLOCKED.")
        sys.exit(1)
    click.echo(f"\n\u2705 {len(comps)} benchmark(s) passed. Safe to merge.")


if __name__ == "__main__":
    main()
