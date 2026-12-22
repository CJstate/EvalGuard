## Summary

Describe the problem and the change in a few sentences.

## Verification

List the commands or tests you ran.

```text
python -m pytest -q
ruff check . && ruff format --check .
bash demo/run_demo.sh
```

## Notes for reviewers

Call out verdict/threshold behavior changes, JSON contract impact, or new dependency decisions (runtime dependencies should stay at zero).

## Checklist

- [ ] Tests added or updated for behavior changes
- [ ] Documentation updated for user-facing changes
- [ ] No secrets, real API keys, or private evaluation data included
- [ ] Commit is signed off under the project's contribution rules