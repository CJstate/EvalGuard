<p align="center">
  <img src="assets/banner.svg" alt="EvalGuard — fail CI for real LLM regressions, not statistical noise" width="100%">
</p>

<p align="center">
  <a href="https://github.com/CJstate/EvalGuard/actions/workflows/ci.yml"><img src="https://github.com/CJstate/EvalGuard/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776ab?logo=python&logoColor=white" alt="Python 3.11 to 3.13">
  <img src="https://img.shields.io/badge/runtime%20dependencies-0-a78bfa" alt="Zero runtime dependencies">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-22c55e" alt="MIT License"></a>
  <a href="https://github.com/CJstate/EvalGuard/releases"><img src="https://img.shields.io/github/v/release/CJstate/EvalGuard?display_name=tag&color=818cf8" alt="Latest release"></a>
</p>

<p align="center">
  <strong>Compare two <code>lm-evaluation-harness</code> result files. Fail CI only when a metric drops beyond both your threshold and its standard-error noise band.</strong><br>
  Zero runtime dependencies · stdlib only · GitHub Action included.
</p>

<p align="center">
  <a href="#try-it-in-10-seconds"><strong>10-second demo</strong></a> ·
  <a href="#install"><strong>Install</strong></a> ·
  <a href="#how-the-gate-decides"><strong>How it decides</strong></a> ·
  <a href="#use-as-a-github-action"><strong>GitHub Action</strong></a> ·
  <a href="#documentation"><strong>Docs</strong></a> ·
  <a href="https://cjstate.github.io/EvalGuard/"><strong>Website</strong></a>
</p>

---

> [!IMPORTANT]
> **Package name note.** An unrelated project owns `evalguard` on PyPI. This repository's distribution is named **`llm-eval-gate`**; do not run `pip install evalguard`. Install the wheel attached to [GitHub Releases](https://github.com/CJstate/EvalGuard/releases) or install directly from this repository:
>
> ```bash
> python -m pip install "git+https://github.com/CJstate/EvalGuard.git@v0.2.0"
> ```

## Try it in 10 seconds

No API key, no model download, no evaluation job. The demo compares a candidate checkpoint against a baseline. MMLU moved, but stayed inside its noise band; GSM8K genuinely regressed.

```bash
git clone https://github.com/CJstate/EvalGuard.git
cd EvalGuard
bash demo/run_demo.sh
```

<p align="center">
  <img src="assets/demo.svg" alt="Terminal demo: EvalGuard reports a GSM8K regression, passes MMLU inside its noise band, and exits 1 as expected" width="94%">
</p>

MMLU's 0.0328-point move exceeds the relative threshold, but the reported standard errors give a band of ±0.05643, so EvalGuard does not fail the build on noise. GSM8K's drop is far outside both the band and the 5% limit, so the gate exits `1` and explains what to check first.

## Why EvalGuard?

Every LLM pipeline eventually has a step like this:

```yaml
- run: lm_eval --model hf --tasks arc_easy,hellaswag,gsm8k --output_path candidate.json
- run: <compare candidate.json to baseline.json>
```

Hand-rolled diffs and spreadsheets fail in both directions:

- **False alarms.** `acc` moves `0.75 → 0.74` on a 200-sample task whose reported stderr is `0.03`. The change is noise, but a naive `if new < old: fail` blocks an unrelated refactor until people start ignoring the gate.
- **Missed regressions.** `word_perplexity` moves `12.5 → 13.4` with a small stderr. Metrics live on different scales, so one naive "allow 2%" rule is too loose for perplexity or too tight for accuracy.

EvalGuard compares movement in the metric's bad direction, applies relative and absolute thresholds, and checks the result against the pooled standard-error band the harness already gives you.

## Install

Build and install from source:

```bash
git clone https://github.com/CJstate/EvalGuard.git
cd EvalGuard
python -m pip install -e ".[dev]"
```

Or install a tagged release directly:

```bash
python -m pip install "git+https://github.com/CJstate/EvalGuard.git@v0.2.0"
```

Release wheels and source archives are attached to [GitHub Releases](https://github.com/CJstate/EvalGuard/releases). Python 3.11+ is required.

## Quickstart

```bash
evalguard baseline.json candidate.json
```

Exit code `1` fails the CI step. A passing run — including a metric that dropped but stayed inside its noise band — exits `0`.

### Output formats

```bash
evalguard baseline.json candidate.json --format markdown --output report.md
evalguard baseline.json candidate.json --format json
evalguard baseline.json candidate.json --format html --output report.html
evalguard baseline.json candidate.json --format github    # ::error:: PR annotations
evalguard baseline.json candidate.json --json-output      # clean JSON on stdout
evalguard baseline.json candidate.json --json-output guard.json
```

`--format html` writes a self-contained report with summary cards, regression callouts, and an escaped metrics table — easy to upload as a CI artifact. `--json-output PATH` writes the stable `evalguard/v1` JSON while preserving normal terminal or GitHub output. `--json-output` without a path emits only JSON on stdout, with no ANSI codes. `--color auto|always|never` controls dependency-free ANSI coloring; `auto` colors only a TTY and honors `NO_COLOR`; `--ascii` forces ASCII markers on legacy consoles.

## How the gate decides

For every metric of every task, EvalGuard computes movement in the metric's bad direction, compares it with your thresholds, and checks it against a pooled standard-error noise band:

```text
band        = sigma * sqrt(se_baseline^2 + se_candidate^2)
significant = |candidate - baseline| > band
```

| Condition | Verdict |
| --- | --- |
| Bad-direction move exceeds `max_abs_regression` | **REGRESSION → exit 1** (an absolute rule applies regardless of baseline magnitude) |
| Bad-direction move exceeds `max_rel_regression`, is significant, and is outside the noise band | **REGRESSION → exit 1** |
| Exceeds `max_rel_regression` but stays inside the noise band | **PASS (noise)** |
| Baseline is ~0 (relative change undefined) | Judged by `max_abs_regression` when configured |
| Improved beyond the threshold | improvement (never fails) |

The noise band formula is:

```text
pooled_se = hypot(se_baseline, se_candidate)
band      = sigma * pooled_se
```

### The noise band, concretely

Both rows below are a `0.75 → 0.69` drop on `arc_easy/acc` (−8%, well past the 5% relative limit). Only the reported standard error differs:

| Baseline SE | Candidate SE | Pooled band (σ=2) | Verdict |
| ---: | ---: | ---: | --- |
| 0.02 | 0.02 | 0.057 | regression — the 0.06 drop is bigger than the band |
| 0.02 | 0.25 | 0.502 | pass — a 0.06 drop on a 0.50 band is noise |

This behavior is covered by `tests/fixtures/candidate_noisy.json` and the comparison tests.

## Configuration

CLI flags cover simple cases; TOML is easier to review and share:

```toml
[gate]
max_rel_regression = 0.05   # relative movement in the bad direction that fails
max_abs_regression = 0.03   # optional absolute drop that always fails
sigma = 2.0                 # noise-band multiplier; higher = more forgiving
require_significance = true # do not fail a relative breach inside the band
fail_on_missing_metric = true

# Most specific key wins: "task.metric" > "task" > [gate] defaults.
[overrides."arc_easy.acc"]
max_rel_regression = 0.02

[overrides."gsm8k.exact_match"]
sigma = 3.0                 # math benchmarks are high-variance

[overrides."wikitext.word_perplexity"]
max_rel_regression = 0.01
```

```bash
evalguard baseline.json candidate.json --config gate.toml
```

See [`gate.example.toml`](gate.example.toml) for every field. CLI flags override the file, so one shared policy works locally and in CI.

### Direction detection

Perplexity-style metrics must go **down**; accuracy-style metrics must go **up**. EvalGuard infers this from metric names (`perplexity`, `bits_per_byte`, `error_rate`, and `ppl / loss / bpw / wer / cer / ter` are lower-is-better). Override when needed:

```bash
evalguard b.json c.json --lower-is-better latency_ms --higher-is-better exact_match
```

## Use as a GitHub Action

This repository is itself a composite action — no build step, no Node, no Docker.

```yaml
name: eval regression gate
on: [pull_request]

jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5

      - name: Run candidate evals
        run: |
          lm_eval --model hf --model_args pretrained=${{ github.event.pull_request.head.sha }} \
                  --tasks arc_easy,hellaswag --output_path candidate.json

      - id: gate
        uses: CJstate/EvalGuard@v0.2.0
        with:
          baseline: evals/baseline.json
          candidate: candidate.json
          config: gate.toml
          report-path: evalguard-report.md
          json-output: evalguard-report.json

      - name: Comment on the PR
        if: always() && steps.gate.outputs.passed == 'false'
        uses: marocchino/sticky-pull-request-comment@v2
        with:
          path: evalguard-report.md

      - name: Upload machine-readable report
        if: always()
        run: echo '${{ steps.gate.outputs.json }}' > gate-summary.json
```

The action captures the gate's exit code and exposes:

| Output | Meaning |
| --- | --- |
| `passed` | `true` when the gate passed, `false` on regression or error |
| `exit-code` | `0` pass, `1` regression, `2` input error |
| `report-path` | Markdown report path |
| `json` | Compact `evalguard/v1` JSON document |
| `json-path` | JSON report path |

The gate step still exits non-zero on regression, so downstream steps should use `if: always()` where needed.

## Exit codes

| Code | Meaning |
| ---: | --- |
| `0` | the gate passed |
| `1` | a regression (or another configured failure) was detected |
| `2` | usage or input error — unreadable/invalid results file, bad config |

## Design notes

- **Verdicts and presentation are separate.** `compare_runs()` returns a plain `ComparisonReport`; text, Markdown, JSON, HTML, and GitHub renderers are pure functions of it. Every verdict is testable without capturing stdout.
- **Missing data is explicit.** A task absent from the candidate run, a disappeared metric, and a candidate-only task are distinct states with their own flags. Treating "absent" as "unchanged" is how regressions hide.
- **Harness formats are normalized carefully.** `acc,none` and `acc_stderr,none` become `acc` plus its stderr; filtered variants like `acc,strict-match` keep their filter instead of overwriting the plain metric; non-numeric entries, booleans, and `NaN`/`Inf` are dropped.
- **Never crash on a wall of Unicode.** Windows consoles still use legacy code pages, so the CLI degrades markers to ASCII when stdout cannot encode them (`--ascii` forces it).

## Limitations

- The noise band is only as good as the standard errors in the results file. Sparse tasks (`limit: 10`) report optimistic stderr — pass `--sigma 3` or add an override.
- Metrics are not independent (e.g. `acc` and `acc_norm` correlate strongly); EvalGuard does not correct for multiple comparisons.
- An explicitly configured `max_abs_regression` is a hard rule: it fails even when the relative breach falls inside the statistical noise band.
- It compares results files only. It does not run evaluations, shard them, normalize across harness versions, or publish to PyPI under the taken `evalguard` name.
- `tomllib` is standard library from Python 3.11.

## Documentation

- [How the gate decides](docs/how-it-works.md) — formulas, worked examples, threshold selection, and edge cases.
- [CI recipes](docs/ci-recipes.md) — GitHub Actions, GitLab CI, artifacts, baseline updates, and PR comments.
- [Roadmap](docs/roadmap.md) — planned improvements and good first issues.
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Citation](CITATION.cff)

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest -q          # 113 offline tests, no network, no API keys
ruff check . && ruff format --check .
bash demo/run_demo.sh
python -m build
```

CI runs tests on Linux across Python 3.11–3.13 plus Windows and macOS on Python 3.12, verifies the console script and JSON contract, runs the one-command demo, lints with ruff, exercises the composite action against its own fixtures, and builds and installs the wheel outside the source tree.

## License

[MIT](LICENSE)

---

Prove your AI agent runs are tamper-evident and replayable with [Veritas-Harness](https://github.com/CJstate/Veritas-Harness) — a zero-dependency agent harness with hash-chained sessions and byte-level offline replay.