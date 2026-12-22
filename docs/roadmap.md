# Roadmap

EvalGuard's goal is to be the default stop sign between "we ran `lm-evaluation-harness`" and "we shipped the model change" — small, auditable, and statistically honest.

## Shipped in v0.2.0

- Zero-dependency comparison engine with relative, absolute, and stderr-aware noise thresholds.
- Per-task and per-metric TOML overrides, missing/new metric policies, and direction overrides.
- Text, Markdown, JSON (`evalguard/v1`), GitHub annotation, and self-contained HTML renderers.
- Composite GitHub Action with Markdown/JSON outputs.
- Fixed: `max_abs_regression` now applies to non-zero baselines as documented.
- Renamed the distribution to `llm-eval-gate` to avoid colliding with an unrelated `evalguard` package on PyPI.
- Ruff-checked codebase, cross-platform CI, wheel/sdist releases, and full docs site.

## Next

- **JSON Schema** for the `evalguard/v1` report so downstream dashboards can validate it.
- **Multi-run aggregation**: compare N candidate runs against a baseline using variance across runs when stderr is missing.
- **Baseline manifest command** (`evalguard baseline-info`) to summarize tasks, metrics, harness version, and config hash.
- **Sarif output** for code-scanning dashboards.
- **Optional PR comment helper** in the composite action (opt-in, permission-safe).

## Later

- Task mapping when harness task names change between versions.
- Group-level gates (e.g. average accuracy across a category) with explicit weighting.
- Pluggable renderer entry points for teams with custom report templates.

## How to help

Pick an item from **Next**, open an issue to agree on the interface, and send a focused pull request with tests. See [CONTRIBUTING.md](../CONTRIBUTING.md).