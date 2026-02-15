"""Tests for BenchGate — performance regression detection engine."""
import json
import tempfile
import os

import pytest

from benchgate import (
    BenchResult,
    Comparison,
    apply_budgets,
    compare,
    format_report,
    parse_go_bench,
    parse_json_bench,
    parse_bench,
)


class TestGoParser:
    def test_parses_multiple_benchmarks(self):
        text = (
            "BenchmarkSort-8    1000    1234.00 ns/op\n"
            "BenchmarkSort-8    1000    1256.00 ns/op\n"
            "BenchmarkSort-8    1000    1245.00 ns/op\n"
            "BenchmarkHash-8    5000    456.00 ns/op\n"
            "BenchmarkHash-8    5000    461.00 ns/op\n"
            "BenchmarkHash-8    5000    458.00 ns/op"
        )
        r = parse_go_bench(text)
        assert len(r) == 2
        assert "BenchmarkSort" in r
        assert "BenchmarkHash" in r
        assert len(r["BenchmarkSort"].values) == 3
        assert r["BenchmarkHash"].values[0] == 456.0

    def test_ignores_non_benchmark_lines(self):
        text = "goos: linux\ngoarch: amd64\nBenchmarkX-4    100    500.00 ns/op\nPASS\n"
        r = parse_go_bench(text)
        assert len(r) == 1
        assert "BenchmarkX" in r


class TestJsonParser:
    def test_parses_json_format(self):
        data = [{"name": "api_handler", "values": [100, 110, 105], "unit": "ms"}]
        r = parse_json_bench(json.dumps(data))
        assert "api_handler" in r
        assert r["api_handler"].unit == "ms"
        assert len(r["api_handler"].values) == 3

    def test_defaults_unit_to_nsop(self):
        data = [{"name": "bench1", "values": [50, 55]}]
        r = parse_json_bench(json.dumps(data))
        assert r["bench1"].unit == "ns/op"


class TestFileParsing:
    def test_parse_bench_json_file(self):
        data = [{"name": "test", "values": [10, 20, 30]}]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            f.flush()
            r = parse_bench(f.name)
        os.unlink(f.name)
        assert "test" in r
        assert r["test"].values == [10, 20, 30]


class TestStatisticalComparison:
    def test_no_regression_for_similar_values(self):
        base = BenchResult("test", [100, 102, 101, 99, 103])
        curr = BenchResult("test", [101, 103, 100, 102, 104])
        result = compare(base, curr)
        assert not result.regression
        assert abs(result.change_pct) < 5

    def test_detects_clear_regression(self):
        base = BenchResult("test", [100, 102, 101, 99, 103])
        curr = BenchResult("test", [300, 310, 295, 305, 320])
        result = compare(base, curr)
        assert result.regression
        assert result.change_pct > 100
        assert result.p_value < 0.05
        assert result.cohens_d > 1.0

    def test_improvement_is_not_regression(self):
        base = BenchResult("test", [300, 310, 295, 305, 320])
        curr = BenchResult("test", [100, 102, 101, 99, 103])
        result = compare(base, curr)
        assert not result.regression  # current is faster, not a regression
        assert result.change_pct < 0

    def test_insufficient_samples_returns_no_regression(self):
        base = BenchResult("test", [100, 200])
        curr = BenchResult("test", [500, 600])
        result = compare(base, curr)
        assert result.p_value == 1.0
        assert not result.regression


class TestBudgets:
    def test_budget_exceeded(self):
        c = Comparison("BenchAPI", 100.0, 200.0, 100.0, 0.5, 0.3, "ns/op", False)
        comps = apply_budgets([c], {"BenchAPI": {"max": 150}})
        assert comps[0].budget_exceeded
        assert comps[0].budget_limit == 150.0

    def test_budget_within_limit(self):
        c = Comparison("BenchAPI", 100.0, 120.0, 20.0, 0.5, 0.3, "ns/op", False)
        comps = apply_budgets([c], {"BenchAPI": {"max": 150}})
        assert not comps[0].budget_exceeded

    def test_no_budget_configured(self):
        c = Comparison("BenchOther", 100.0, 999.0, 899.0, 0.01, 5.0, "ns/op", True)
        comps = apply_budgets([c], {})
        assert not comps[0].budget_exceeded


class TestReport:
    def test_report_shows_regression(self):
        c = Comparison("BenchSort", 100.0, 300.0, 200.0, 0.001, 5.0, "ns/op", True)
        report = format_report([c])
        assert "REGRESS" in report
        assert "BenchSort" in report
        assert "+200.0%" in report

    def test_report_shows_pass(self):
        c = Comparison("BenchOK", 100.0, 102.0, 2.0, 0.8, 0.1, "ns/op", False)
        report = format_report([c])
        assert "PASS" in report
        assert "BenchOK" in report

    def test_report_shows_budget_violation(self):
        c = Comparison("BenchBudget", 100.0, 200.0, 100.0, 0.5, 0.3, "ns/op", False, True, 150.0)
        report = format_report([c])
        assert "BUDGET" in report
