# Changelog

All notable changes to EvalGuard are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions use [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-22

### Fixed

- `max_abs_regression` now applies to non-zero baselines as documented. Previously the absolute limit was only consulted when the baseline was approximately zero, while the CLI help and example config described it as an always-on drop limit.
- Re-exported `evalguard` package explicitly declares `__all__`, making star re-exports lint-clean.

### Added

- Self-contained HTML report renderer: `--format html --output report.html` (summary cards, regression callouts, escaped metrics table, inline CSS, no scripts or external requests).
- `render_html` public API and `html` entry in `RENDERERS`.
- Docs site and guides: how the gate decides, CI recipes, roadmap, contribution and security policies.
- GitHub release workflow with wheel/sdist artifacts and checksums.
- Ruff lint/format configuration and CI coverage for package build/install.

### Changed

- Distribution name changed from `EvalGuard` to `llm-eval-gate` because `evalguard` on PyPI belongs to an unrelated project. The import packages remain `llm_eval_gate` and `evalguard`, and the CLI command remains `evalguard`.
- README rewritten with accurate installation instructions, an absolute-threshold verdict table, HTML output docs, and visual demo.
- CI adds lint and wheel-build jobs and upgrades actions to current major versions.

## [0.1.0] - 2026-11-01

### Added

- Initial zero-dependency evaluation gate for `lm-evaluation-harness` results: relative thresholds, stderr-aware noise band, TOML overrides, text/Markdown/JSON/GitHub renderers, and composite GitHub Action.

[0.2.0]: https://github.com/CJstate/EvalGuard/releases/tag/v0.2.0
[0.1.0]: https://github.com/CJstate/EvalGuard/releases/tag/v0.1.0