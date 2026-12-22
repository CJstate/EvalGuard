# CI recipes

EvalGuard is designed to be a single deterministic step between "we ran the evaluation" and "we merged the change". These recipes use the GitHub Action, CLI, and report artifacts.

## GitHub Actions: PR gate with comment

```yaml
name: eval regression gate
on:
  pull_request:
    paths:
      - "evals/**"
      - "src/**"
      - "gate.toml"

permissions:
  contents: read
  pull-requests: write

jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5

      - name: Run candidate evaluation
        run: |
          lm_eval --model hf \
            --model_args pretrained=${{ github.event.pull_request.head.sha }} \
            --tasks arc_easy,hellaswag,gsm8k \
            --output_path candidate.json

      - id: gate
        uses: CJstate/EvalGuard@v0.2.0
        with:
          baseline: evals/baseline.json
          candidate: candidate.json
          config: gate.toml
          report-path: evalguard-report.md
          json-output: evalguard-report.json

      - name: Comment with the report
        if: always() && steps.gate.outputs.passed == 'false'
        uses: marocchino/sticky-pull-request-comment@v2
        with:
          path: evalguard-report.md

      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: evalguard-reports
          path: |
            evalguard-report.md
            evalguard-report.json
```

The gate step exits non-zero on regression, which fails the job as intended. Steps that must run anyway use `if: always()`.

## GitHub Actions: no third-party actions

If you prefer not to use the composite action, install the distribution from the repository and run the CLI directly:

```yaml
- uses: actions/setup-python@v6
  with:
    python-version: "3.12"
- run: python -m pip install "git+https://github.com/CJstate/EvalGuard.git@v0.2.0"
- run: evalguard evals/baseline.json candidate.json --config gate.toml --format github
```

## HTML artifact for humans

```bash
evalguard baseline.json candidate.json \
  --config gate.toml \
  --format html \
  --output evalguard-report.html
```

Upload `evalguard-report.html` as a workflow artifact. It is self-contained (inline CSS, no scripts, no external requests) and escapes task/metric names. A regression run still exits `1`; in a workflow use `if: always()` on the upload step.

## Parsing the JSON contract

`--json-output` emits the stable `evalguard/v1` document:

```bash
set +e
evalguard baseline.json candidate.json --json-output --quiet > report.json
status=$?
set -e

python - <<'PY'
import json
report = json.load(open("report.json", encoding="utf-8"))
assert report["schema"] == "evalguard/v1"
print("passed:", report["passed"], "regressions:", report["summary"]["regressions"])
for item in report["regressions"]:
    print(f"{item['task']}/{item['metric']}: {item['reason']}")
PY

exit "$status"
```

`--json-output PATH` writes the JSON document and still prints the configured `--format` to stdout. `--json-output` with no value prints only JSON to stdout.

## GitLab CI

```yaml
eval-gate:
  image: python:3.12-slim
  script:
    - python -m pip install "git+https://github.com/CJstate/EvalGuard.git@v0.2.0"
    - lm_eval --model hf --tasks arc_easy,hellaswag --output_path candidate.json
    - evalguard evals/baseline.json candidate.json --config gate.toml --format markdown --output report.md
  artifacts:
    when: always
    paths:
      - report.md
```

## Baseline update workflow

Treat baselines like code:

1. Store `evals/baseline.json` in the repository or in versioned artifact storage.
2. Update the baseline in a dedicated pull request that runs the gate against the old baseline and records the intended improvement.
3. Require review on baseline changes, and never auto-overwrite a baseline from an unreviewed candidate run.
4. Keep the harness version, model revision, and config hash next to the baseline file.

## Choosing what to gate

- Gate on task metrics that map to product quality (accuracy, exact match, pass@k, win rate).
- Ignore diagnostic metrics that are informational only with `ignore_metrics`.
- Use `include_tasks` / `include_metrics` for focused jobs, but keep a nightly full-suite gate.
- Use `--allow-missing-metric` only for intentional metric renames, and document why in the config commit.

## Exit-code handling

| Code | Meaning | Typical CI handling |
| ---: | --- | --- |
| `0` | pass | continue |
| `1` | regression or configured missing/new-task failure | fail job, keep artifacts and PR comment |
| `2` | usage or input error (bad JSON/TOML, missing file) | fix pipeline or input; never retry blindly |

See [`gate.example.toml`](../gate.example.toml) for a documented policy template.