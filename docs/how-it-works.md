# How the gate decides

EvalGuard is a pure decision function over two normalized `lm-evaluation-harness` result files. This page explains the math, the precedence rules, and edge cases so you can choose thresholds deliberately.

## 1. Normalization

The loader expects a top-level `results` object:

```json
{
  "results": {
    "arc_easy": {"acc,none": 0.75, "acc_stderr,none": 0.02},
    "gsm8k": {"exact_match,strict-match": 0.7814, "exact_match_stderr,strict-match": 0.012}
  },
  "configs": {"model": "hf", "model_args": "pretrained=..."},
  "git_hash": "7d4b1e92",
  "lm_eval_version": "0.4.5"
}
```

- Metric keys are split on the first comma. `none`/empty filters are dropped; other filters are preserved in the label: `exact_match[strict-match]`.
- Sibling keys ending in `_stderr` attach a standard error to the matching metric label.
- Non-numeric values, booleans, `NaN`, and `Inf` are ignored.
- A stderr without a matching value is dropped.
- Missing files, invalid JSON, missing `results`, and files with no numeric metrics raise a clear input error (exit `2`).

## 2. Direction

EvalGuard needs to know which direction is "bad". If not overridden, it infers:

- Lower is better when the metric contains `perplexity`, `bits_per_byte`, or `error_rate`, or has a token in `ppl`, `perplexity`, `loss`, `bpw`, `wer`, `cer`, `ter`.
- Everything else is treated as higher-is-better.

Override per metric with CLI flags (`--lower-is-better latency_ms`, `--higher-is-better exact_match`) or TOML:

```toml
[overrides."my_task.latency_ms"]
lower_is_better = true
```

Precedence for direction: metric override > global `lower_is_better`/`higher_is_better` sets > name heuristic.

## 3. Movement and thresholds

For a matched metric (`baseline` and `candidate` both numeric):

```text
delta       = candidate - baseline
rel_change  = delta / |baseline|              (undefined when baseline ≈ 0)
worsened_by = rel_change if lower_is_better else -rel_change
bad_delta   = delta if lower_is_better else -delta
```

`worsened_by > 0` means the candidate got worse; `worsened_by < 0` means it improved.

Thresholds:

- `max_rel_regression` (default `0.05`): maximum allowed bad-direction relative move.
- `max_abs_regression` (default unset): optional hard limit on bad-direction absolute move, independent of baseline magnitude.
- `zero_epsilon` (default `1e-12`): baselines with `|baseline| <= zero_epsilon` are treated as zero, so relative change is undefined and only the absolute rule can judge them.

Most-specific override wins: `task.metric` > `task` > `[gate]` defaults.

## 4. Noise band

When both runs report a standard error:

```text
pooled_se   = sqrt(se_baseline^2 + se_candidate^2)
noise_band  = sigma * pooled_se
significant = (delta == 0) or |delta| > noise_band
```

`sigma` defaults to `2.0` (roughly a 95% interval under a normal approximation). If either side lacks a stderr, `significant` stays `None` and the change cannot be waived as noise.

## 5. Verdict precedence

For each matched metric:

1. **Absolute breach.** If `max_abs_regression` is configured and `bad_delta > max_abs_regression`, the metric is a **REGRESSION** — regardless of relative threshold or noise band. This is a hard rule.
2. **Relative breach.** If `worsened_by > max_rel_regression`:
   - If `require_significance` is true (default) and `significant is False`, the metric is **PASS (noise)** with an explanatory reason.
   - Otherwise it is **REGRESSION**.
3. **Improvement.** If `worsened_by < -max_rel_regression`, it is an **IMPROVEMENT** (never fails).
4. Otherwise **PASS**.

When both the absolute and relative rules are breached, the reason string mentions both.

### Why absolute is a hard rule

`max_abs_regression` is explicit operator intent: "never allow more than this much drop, even if it is statistically noisy." Use `require_significance` + relative thresholds for noise-aware decisions; use `max_abs_regression` as a safety rail (for example, `max_abs_regression = 0.03` on an accuracy score).

## 6. Missing, new, and untracked data

Task-level states:

- **Baseline task absent from candidate:** `missing`. Fails only when `fail_on_missing_task = true`.
- **Candidate task absent from baseline:** `new`. Fails only when `fail_on_new_task = true`.
- **Metric missing inside a task:** `missing`; fails by default (`fail_on_missing_metric = true`), can be relaxed with `--allow-missing-metric`.
- **Metric only in candidate:** `new`; reported, does not fail by itself.
- **Metric absent from both:** skipped.
- **Filtered out:** `ignore_metrics`, `include_tasks`, and `include_metrics` are applied before comparison.

A task is marked `regression` if any metric regressed; otherwise `missing` if a metric is missing and `fail_on_missing_metric` is enabled; otherwise `new` if any metric is new; otherwise `pass`.

## 7. Worked examples

### Noise saves a small relative drop

- Baseline `mmlu/acc = 0.6518 ± 0.02`, candidate `0.6190 ± 0.02`, threshold `5%`.
- Relative drop is 5.03% (>5%), but `noise_band = 2 * hypot(0.02, 0.02) = 0.0566`, and `|Δ| = 0.0328 <= 0.0566`.
- Verdict: **PASS (noise)**.

### Real regression fails

- Baseline `gsm8k/exact_match[strict-match] = 0.7814`, candidate `0.6123`, stderrs give a band of `0.02433`.
- Relative drop is 21.64% (>5%), and `|Δ| = 0.1691 > 0.02433`.
- Verdict: **REGRESSION → exit 1**.

### Absolute rail catches a small relative drop

- Baseline `acc = 0.90`, candidate `0.86`; relative drop is 4.44% (inside default 5%), but `max_abs_regression = 0.03` and `bad_delta = 0.04 > 0.03`.
- Verdict: **REGRESSION → exit 1**.

### Zero baseline

- Baseline `ppl = 0.0`, candidate `0.5`; relative change undefined. Without `max_abs_regression` the metric passes; with `max_abs_regression = 0.1` it is a regression.

## 8. Choosing thresholds

Start conservative and adjust with evidence:

- Accuracy-style metrics: `max_rel_regression = 0.02–0.05`, optional `max_abs_regression = 0.02–0.03`.
- Perplexity/loss: `max_rel_regression = 0.01–0.03`; these metrics are sensitive to tokenizer and dataset split changes.
- Sparse tasks (`limit` under ~500): prefer `sigma = 3` or per-task overrides; reported stderr can be optimistic.
- High-variance math tasks (GSM8K): consider `sigma = 2.5–3` per task while keeping a meaningful absolute floor.

## 9. Statistical limitations

- The band assumes independent, approximately normal errors and uses reported SEs as-is.
- Metrics from the same run are correlated; EvalGuard does not correct for multiple comparisons.
- A `max_abs_regression` hard rule intentionally ignores statistical significance.
- EvalGuard compares files; it does not verify that both runs used the same harness version, task version, prompts, or decoding parameters. Record those in artifacts and review them alongside the gate report.