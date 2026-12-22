# Contributing to EvalGuard

Thanks for helping make LLM evaluation gates trustworthy. EvalGuard intentionally has zero runtime dependencies and a small, pure decision core.

## Development setup

```bash
git clone https://github.com/CJstate/EvalGuard.git
cd EvalGuard
python -m pip install -e ".[dev]"
python -m pytest -q
ruff check . && ruff format --check .
bash demo/run_demo.sh
python -m build
```

Tests are offline and deterministic. Use fixtures in `tests/fixtures/` or construct `RunResults` directly.

## Pull request checklist

- [ ] `python -m pytest -q` passes
- [ ] `ruff check . && ruff format --check .` passes
- [ ] New behavior has tests; threshold/verdict changes include edge cases
- [ ] User-facing changes update `README.md` and/or `docs/`
- [ ] No runtime dependencies added without a strong, documented reason
- [ ] No secrets, model outputs with private data, or API keys included
- [ ] Commits are signed off (`Signed-off-by: Your Name <you@users.noreply.github.com>`) and contain no AI attribution footers

## What makes a good change

- **Correct decision math first.** If you touch threshold or noise logic, add tests for pass, regression, improvement, zero baseline, missing stderr, and overrides.
- **Keep renderers pure.** All formats (`text`, `markdown`, `json`, `github`, `html`) are functions of `ComparisonReport`.
- **Preserve the JSON contract.** `evalguard/v1` is additive where possible; document any change.
- **Explain default changes.** Changing default thresholds or verdict behavior affects every user; open an issue first.

## Reporting bugs

Use the bug report template and include:

1. EvalGuard version (`evalguard --version`) and Python version
2. Minimal baseline/candidate JSON snippets (redact private model details)
3. Command and config used, expected verdict, actual verdict

For security issues, follow [SECURITY.md](SECURITY.md).