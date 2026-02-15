# 🚦 BenchGate

**PR-level performance regression detection with statistical rigor.**

Catch the "small refactor" that pushes your API p99 from 12ms to 340ms — **before** it merges.

BenchGate uses **Mann-Whitney U hypothesis testing** and **Cohen's d effect size** to distinguish real regressions from benchmark noise, directly in your CI pipeline.

> *"We lost $180K in orders because a refactor PR degraded our core API. We found out 3 weeks later from production alerts."*
>
> BenchGate prevents this.

## 🚀 Quick Start

```bash
pip install -r requirements.txt

# Compare baseline (main) vs current (PR) benchmark results
python benchgate.py baseline.txt current.txt

# With performance budgets
python benchgate.py baseline.txt current.txt -c benchgate.yml

# JSON output for CI integration
python benchgate.py baseline.json current.json --json-out -o report.json
```

### GitHub Actions Integration

```yaml
- name: Run benchmarks (baseline)
  run: git stash && go test -bench=. -count=5 ./... > baseline.txt
- name: Run benchmarks (PR)
  run: git stash pop && go test -bench=. -count=5 ./... > current.txt
- name: BenchGate check
  run: python benchgate.py baseline.txt current.txt
```

Exit code `1` = regression detected → PR blocked. Exit code `0` = safe to merge.

## ⚙️ How It Works

1. **Parse** benchmark results from Go `testing.B` output or JSON format
2. **Compare** each benchmark using Mann-Whitney U (non-parametric, noise-resistant)
3. **Filter** false positives with Cohen's d effect size threshold (default ≥ 0.5)
4. **Enforce** absolute performance budgets from `benchgate.yml`
5. **Gate** the merge with CI exit code + Markdown report

## 📁 Supported Formats

| Language | Format | Tier |
|----------|--------|------|
| Go | `go test -bench` text output | ✅ Free |
| Any | JSON `[{name, values, unit}]` | ✅ Free |
| Python | pytest-benchmark JSON | 🔜 Pro |
| Rust | Criterion JSON | 🔜 Pro |
| Java | JMH JSON | 🔜 Enterprise |

## 💰 Pricing

| Feature | Free (OSS) | Pro $49/mo | Enterprise $499/mo |
|---------|:----------:|:----------:|:-------------------:|
| Go + JSON parsing | ✅ | ✅ | ✅ |
| Mann-Whitney U test | ✅ | ✅ | ✅ |
| Cohen's d effect size | ✅ | ✅ | ✅ |
| Performance budgets (YAML) | ✅ | ✅ | ✅ |
| CI exit-code gating | ✅ | ✅ | ✅ |
| Markdown report | ✅ | ✅ | ✅ |
| GitHub PR comment bot | ❌ | ✅ | ✅ |
| Historical trend tracking | ❌ | ✅ | ✅ |
| pytest / Criterion / JMH | ❌ | ✅ | ✅ |
| Slack / Teams alerts | ❌ | ✅ | ✅ |
| Trend dashboard (SaaS) | ❌ | ❌ | ✅ |
| SSO / SAML | ❌ | ❌ | ✅ |
| Multi-repo support | ❌ | ❌ | ✅ |
| Dedicated support + SLA | Community | Email 48h | Dedicated 4h |

## 📊 Why Pay?

**The ROI math is trivial:**

- 1 performance regression reaching production → **$10K–$500K** (lost revenue, SLA penalties, incident response)
- BenchGate Pro → **$49/month**
- **ROI: 200x–10,000x** on the first prevented incident

If your team ships >10 PRs/week to a latency-sensitive service, BenchGate pays for itself on day one.

## 🎯 Config (`benchgate.yml`)

```yaml
threshold: 0.05          # p-value significance level
min_effect_size: 0.5     # minimum Cohen's d
budgets:
  BenchmarkAPIHandler:
    max: 12000           # ns/op — hard SLA ceiling
  BenchmarkDBQuery:
    max: 5000
```

## License

Apache-2.0 — Free CLI forever. Pro/Enterprise for teams that need more.
