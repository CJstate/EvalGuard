"""Renderers: text for terminals, Markdown for PR comments, JSON and HTML for machines.

Every renderer is a pure function of a :class:`~llm_eval_gate.compare.ComparisonReport`,
which keeps the gate decision and its presentation testable in isolation.
"""

from __future__ import annotations

import json
from html import escape as _html_escape
from typing import Any

from .compare import (
    STATUS_IMPROVEMENT,
    STATUS_MISSING,
    STATUS_NEW,
    STATUS_PASS,
    STATUS_REGRESSION,
    ComparisonReport,
    MetricComparison,
)

__all__ = [
    "RENDERERS",
    "ASCII_MARKERS",
    "render_github",
    "render_html",
    "render_json",
    "render_markdown",
    "render_text",
    "report_to_dict",
    "to_ascii",
]

#: Substitutions used when the output stream cannot encode the pretty markers.
#: Windows consoles still default to legacy code pages (cp936, cp1252, ...),
#: where printing ``❌`` raises ``UnicodeEncodeError`` and kills the process
#: before it can report the regression it had just found.
ASCII_MARKERS = {
    "❌": "[FAIL]",
    "✅": "[PASS]",
    "➖": "[ok]",
    "⚠️": "[WARN]",
    "⚠": "[WARN]",
    "🆕": "[NEW]",
    "—": "-",
    "–": "-",
    "·": "|",
    "→": "->",
    "Δ": "delta",
    "σ": "sigma",
    "≈": "~",
    "≤": "<=",
    "≥": ">=",
}


def to_ascii(text: str) -> str:
    """Degrade a rendered report to pure ASCII.

    Used when the target stream's encoding cannot represent the Unicode
    markers, so a regression report stays readable (and its exit code stays
    meaningful) on a legacy console or a log aggregator.
    """
    for pretty, plain in ASCII_MARKERS.items():
        text = text.replace(pretty, plain)
    return text.encode("ascii", "replace").decode("ascii")


_STATUS_ICON = {
    STATUS_REGRESSION: "❌",
    STATUS_IMPROVEMENT: "✅",
    STATUS_PASS: "➖",
    STATUS_MISSING: "⚠️",
    STATUS_NEW: "🆕",
}

RESET = "\033[0m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BOLD = "\033[1m"


def _paint(text: str, color: str, enabled: bool) -> str:
    return f"{color}{text}{RESET}" if enabled else text


def _fmt(value: float | None, digits: int = 4) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}g}"


def _fmt_delta(comparison: MetricComparison) -> str:
    if comparison.rel_change is None:
        if comparison.delta is None:
            return "—"
        return f"{comparison.delta:+.3g}"
    return f"{comparison.rel_change * 100:+.2f}%"


def _stderr_note(comparison: MetricComparison) -> str:
    if comparison.significant is False:
        return "within noise"
    return comparison.reason


def report_to_dict(report: ComparisonReport) -> dict[str, Any]:
    """A stable, JSON-serialisable view of the report."""

    def metric_dict(m: MetricComparison) -> dict[str, Any]:
        return {
            "task": m.task,
            "metric": m.metric,
            "status": m.status,
            "baseline": m.baseline,
            "candidate": m.candidate,
            "baseline_stderr": m.baseline_stderr,
            "candidate_stderr": m.candidate_stderr,
            "delta": m.delta,
            "rel_change": m.rel_change,
            "worsened_by": m.worsened_by,
            "significant": m.significant,
            "threshold": m.threshold,
            "noise_band": m.noise_band,
            "lower_is_better": m.lower_is_better,
            "reason": m.reason,
        }

    return {
        "schema": "evalguard/v1",
        "passed": not report.failed,
        "exit_code": report.exit_code,
        "baseline": {
            "path": report.baseline.path,
            "model_name": report.baseline.model_name,
            "git_hash": report.baseline.git_hash,
            "harness_version": report.baseline.harness_version,
            "tasks": report.baseline.task_names,
        },
        "candidate": {
            "path": report.candidate.path,
            "model_name": report.candidate.model_name,
            "git_hash": report.candidate.git_hash,
            "harness_version": report.candidate.harness_version,
            "tasks": report.candidate.task_names,
        },
        "config": {
            "max_rel_regression": report.config.max_rel_regression,
            "max_abs_regression": report.config.max_abs_regression,
            "sigma": report.config.sigma,
            "require_significance": report.config.require_significance,
            "fail_on_missing_task": report.config.fail_on_missing_task,
            "fail_on_missing_metric": report.config.fail_on_missing_metric,
            "fail_on_new_task": report.config.fail_on_new_task,
        },
        "summary": {
            "tasks": len(report.tasks),
            "metrics": len(report.metrics),
            "regressions": len(report.regressions),
            "improvements": len(report.improvements),
            "missing_tasks": list(report.missing_tasks),
            "new_tasks": list(report.new_tasks),
        },
        "tasks": [
            {
                "task": task.task,
                "status": task.status,
                "metrics": [metric_dict(m) for m in task.metrics],
            }
            for task in report.tasks
        ],
        "regressions": [metric_dict(m) for m in report.regressions],
    }


def _headline(report: ComparisonReport) -> str:
    if report.failed:
        failing = len(report.regressions)
        detail = f"{failing} regression{'s' if failing != 1 else ''}"
        if report.config.fail_on_missing_task and report.missing_tasks:
            detail += f", {len(report.missing_tasks)} missing task(s)"
        if report.config.fail_on_new_task and report.new_tasks:
            detail += f", {len(report.new_tasks)} new task(s)"
        return f"FAIL — {detail}"
    return "PASS — no regressions beyond threshold"


def _status_text(metric: MetricComparison) -> str:
    if metric.status == STATUS_PASS:
        return "PASS (noise)" if metric.significant is False else "PASS"
    return metric.status.upper()


def _noise_text(metric: MetricComparison) -> str:
    if metric.noise_band is None:
        return "n/a"
    return f"+/- {metric.noise_band:.4g}"


def _diagnosis(metric: MetricComparison) -> str:
    if metric.delta is None or metric.baseline is None or metric.candidate is None:
        return f"{metric.task}/{metric.metric}: {metric.reason}"
    falling = metric.delta < 0
    if metric.lower_is_better:
        falling = not falling
    movement = "dropped" if falling else "rose"
    if metric.rel_change is None:
        change = f"{abs(metric.delta):.4g}"
    else:
        change = f"{abs(metric.rel_change):.2%}"
    band = (
        f"noise band +/- {metric.noise_band:.4g}"
        if metric.noise_band is not None
        else "an unavailable noise band"
    )
    limit = f" and the {metric.threshold:.2%} limit" if metric.threshold is not None else ""
    return (
        f"{metric.task}/{metric.metric} {movement} from {_fmt(metric.baseline)} "
        f"to {_fmt(metric.candidate)} ({change}), outside the {band}{limit}. "
        "Check the model checkpoint, tokenizer/chat template, decoding parameters, "
        "and evaluation sample counts; rerun on the same harness version before merging."
    )


def _table_row(cells: tuple[str, ...], widths: list[int], color: bool) -> str:
    padded = [cell.ljust(width) for cell, width in zip(cells, widths, strict=True)]
    status_color = RED if cells[4] == "REGRESSION" else YELLOW
    painted = _paint(padded[4], status_color, color and cells[4] != "PASS")
    return f"| {padded[0]} | {padded[1]} | {padded[2]} | {padded[3]} | {painted} |"


def render_text(report: ComparisonReport, *, color: bool = False) -> str:
    """Human-readable terminal output with an ASCII comparison table."""
    lines: list[str] = []
    mark = "❌ " if report.failed else ""
    headline = f"evalguard: {mark}{_headline(report)}"
    lines.append(_paint(headline, RED if report.failed else GREEN, color))
    lines.append("")

    baseline_name = report.baseline.model_name or report.baseline.path
    candidate_name = report.candidate.model_name or report.candidate.path
    lines.append(f"  baseline : {baseline_name}")
    lines.append(f"  candidate: {candidate_name}")
    if report.baseline.git_hash or report.candidate.git_hash:
        lines.append(
            f"  git      : {(report.baseline.git_hash or '?')[:8]} -> "
            f"{(report.candidate.git_hash or '?')[:8]}"
        )
    lines.append("")

    headers = ("Task", "Baseline", "Candidate", "Noise Band", "Status")
    rows = [
        (
            f"{metric.task}/{metric.metric}",
            _fmt(metric.baseline),
            _fmt(metric.candidate),
            _noise_text(metric),
            _status_text(metric),
        )
        for metric in report.metrics
    ]
    if not rows:
        lines.append("  No tracked metrics compared.")
    else:
        widths = [max(len(row[index]) for row in (headers, *rows)) for index in range(5)]
        border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
        lines.append(border)
        lines.append(
            "| " + " | ".join(h.ljust(w) for h, w in zip(headers, widths, strict=True)) + " |"
        )
        lines.append(border)
        for row in rows:
            rendered = _table_row(row, widths, color)
            lines.append(rendered)
        lines.append(border)

    for task in report.tasks:
        if task.status == STATUS_MISSING:
            lines.append(f"  [WARN] task missing from candidate: {task.task}")
        elif task.status == STATUS_NEW and config_allows_new(report):
            lines.append(f"  [NEW] task only present in candidate: {task.task}")

    lines.append("")
    lines.append(
        f"  {len(report.metrics)} metrics compared | "
        f"{len(report.regressions)} regression(s) | "
        f"{len(report.improvements)} improvement(s)"
    )
    if report.regressions:
        lines.append("")
        header = "  Regressions:"
        lines.append(_paint(header, RED, color))
        for metric in report.regressions:
            lines.append(_paint(f"    - {_diagnosis(metric)}", RED, color))
    return "\n".join(lines)


def config_allows_new(report: ComparisonReport) -> bool:
    return report.config.fail_on_new_task


def render_markdown(report: ComparisonReport) -> str:
    """Markdown suitable for a pull-request comment."""
    lines: list[str] = []
    headline = "❌ **FAIL**" if report.failed else "✅ **PASS**"
    lines.append(f"## EvalGuard — {headline}")
    lines.append("")
    lines.append(
        f"`{(report.baseline.git_hash or 'baseline')[:8]}` → "
        f"`{(report.candidate.git_hash or 'candidate')[:8]}` · "
        f"{len(report.metrics)} metrics · {len(report.regressions)} regression(s) · "
        f"{len(report.improvements)} improvement(s)"
    )
    lines.append("")

    if report.regressions:
        lines.append("### Regressions")
        lines.append("")
        lines.append("| Task | Metric | Baseline | Candidate | Δ | Detail |")
        lines.append("| --- | --- | ---: | ---: | ---: | --- |")
        for m in report.regressions:
            lines.append(
                f"| `{m.task}` | `{m.metric}` | {_fmt(m.baseline)} | {_fmt(m.candidate)} | "
                f"{_fmt_delta(m)} | {_stderr_note(m)} |"
            )
        lines.append("")

    lines.append("<details><summary>All compared metrics</summary>")
    lines.append("")
    lines.append("| Task | Metric | Baseline | Candidate | Δ | Status |")
    lines.append("| --- | --- | ---: | ---: | ---: | --- |")
    for m in report.metrics:
        icon = _STATUS_ICON.get(m.status, "")
        lines.append(
            f"| `{m.task}` | `{m.metric}` | {_fmt(m.baseline)} | {_fmt(m.candidate)} | "
            f"{_fmt_delta(m)} | {icon} {m.status} |"
        )
    lines.append("")
    lines.append("</details>")
    lines.append("")

    missing = report.missing_tasks
    if missing:
        lines.append(
            "> ⚠️ Tasks missing from the candidate run: " + ", ".join(f"`{t}`" for t in missing)
        )
        lines.append("")

    lines.append(
        f"<sub>Gate: max relative regression {report.config.max_rel_regression:.1%}, "
        f"σ={report.config.sigma:g}, "
        f"require significance: {'yes' if report.config.require_significance else 'no'}</sub>"
    )
    return "\n".join(lines)


def render_html(report: ComparisonReport) -> str:
    """Self-contained HTML report for browsers, CI artifacts, or PR attachments."""
    failed = report.failed
    verdict = "FAIL" if failed else "PASS"
    verdict_class = "fail" if failed else "pass"
    headline = _html_escape(_headline(report))
    baseline = _html_escape(report.baseline.model_name or report.baseline.path)
    candidate = _html_escape(report.candidate.model_name or report.candidate.path)
    baseline_hash = _html_escape((report.baseline.git_hash or "baseline")[:8])
    candidate_hash = _html_escape((report.candidate.git_hash or "candidate")[:8])

    def metric_row(metric: MetricComparison) -> str:
        status_text = _status_text(metric)
        status_key = metric.status.replace(" ", "-")
        if metric.significant is False and metric.status == STATUS_PASS:
            status_key = "pass-noise"
        detail = _stderr_note(metric) if metric.regressed else metric.reason
        return (
            f'<tr class="row-{_html_escape(status_key)}">'
            f"<td><code>{_html_escape(metric.task)}</code></td>"
            f"<td><code>{_html_escape(metric.metric)}</code></td>"
            f'<td class="num">{_html_escape(_fmt(metric.baseline))}</td>'
            f'<td class="num">{_html_escape(_fmt(metric.candidate))}</td>'
            f'<td class="num">{_html_escape(_fmt_delta(metric))}</td>'
            f'<td class="num">{_html_escape(_noise_text(metric))}</td>'
            f'<td><span class="pill pill-{_html_escape(status_key)}">'
            f"{_html_escape(status_text)}</span></td>"
            f"<td>{_html_escape(detail)}</td>"
            "</tr>"
        )

    rows = "\n".join(metric_row(metric) for metric in report.metrics)
    if not rows:
        rows = '<tr><td colspan="8" class="empty">No tracked metrics compared.</td></tr>'

    regression_items = "".join(
        f"<li><code>{_html_escape(m.task)}/{_html_escape(m.metric)}</code> "
        f"{_html_escape(_diagnosis(m))}</li>"
        for m in report.regressions
    )
    regressions_block = (
        f'<section class="panel regressions"><h2>Regressions</h2>'
        f"<ul>{regression_items}</ul></section>"
        if report.regressions
        else ""
    )
    missing_block = ""
    if report.missing_tasks:
        missing_items = "".join(
            f"<li><code>{_html_escape(t)}</code></li>" for t in report.missing_tasks
        )
        missing_block = (
            f'<section class="panel warning"><h2>Tasks missing from candidate</h2>'
            f"<ul>{missing_items}</ul></section>"
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EvalGuard report — {verdict}</title>
<style>
  :root {{ color-scheme: light dark; --bg: #f8fafc; --panel: #ffffff; --text: #0f172a; --muted: #64748b; --line: #e2e8f0; --red: #dc2626; --green: #15803d; --amber: #b45309; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg: #07111f; --panel: #0e1b2e; --text: #e2e8f0; --muted: #94a3b8; --line: #243449; --red: #fb7185; --green: #4ade80; --amber: #fbbf24; }} }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 32px 20px 48px; background: var(--bg); color: var(--text); font: 14px/1.6 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }}
  main {{ max-width: 1120px; margin: 0 auto; }}
  header {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 22px; }}
  .brand {{ font-size: 13px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }}
  h1 {{ margin: 6px 0 0; font-size: 28px; letter-spacing: -0.03em; }}
  .verdict {{ display: inline-flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 999px; font-weight: 800; letter-spacing: .04em; border: 1px solid; }}
  .verdict.pass {{ color: var(--green); background: color-mix(in srgb, var(--green) 12%, transparent); border-color: color-mix(in srgb, var(--green) 40%, transparent); }}
  .verdict.fail {{ color: var(--red); background: color-mix(in srgb, var(--red) 12%, transparent); border-color: color-mix(in srgb, var(--red) 40%, transparent); }}
  .meta {{ color: var(--muted); font-size: 13px; margin: 0 0 20px; }}
  .meta code {{ color: var(--text); }}
  .cards {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 0 0 20px; }}
  .card {{ padding: 14px 16px; border: 1px solid var(--line); border-radius: 12px; background: var(--panel); }}
  .card .label {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .06em; }}
  .card .value {{ font-size: 24px; font-weight: 800; margin-top: 2px; }}
  .panel {{ padding: 18px 20px; border: 1px solid var(--line); border-radius: 14px; background: var(--panel); margin-bottom: 18px; overflow-x: auto; }}
  .panel h2 {{ margin: 0 0 10px; font-size: 16px; }}
  .panel ul {{ margin: 0; padding-left: 20px; }}
  .regressions {{ border-color: color-mix(in srgb, var(--red) 40%, var(--line)); }}
  .warning {{ border-color: color-mix(in srgb, var(--amber) 40%, var(--line)); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }}
  th {{ color: var(--muted); font-size: 11px; letter-spacing: .06em; text-transform: uppercase; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  code {{ font: 12.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; border: 1px solid var(--line); white-space: nowrap; }}
  .pill-regression {{ color: var(--red); border-color: color-mix(in srgb, var(--red) 40%, transparent); }}
  .pill-improvement {{ color: var(--green); border-color: color-mix(in srgb, var(--green) 40%, transparent); }}
  .pill-pass, .pill-pass-noise {{ color: var(--muted); }}
  .pill-missing, .pill-new {{ color: var(--amber); border-color: color-mix(in srgb, var(--amber) 40%, transparent); }}
  .row-regression td {{ background: color-mix(in srgb, var(--red) 7%, transparent); }}
  .empty {{ color: var(--muted); text-align: center; padding: 24px; }}
  footer {{ margin-top: 20px; color: var(--muted); font-size: 12px; }}
  @media (max-width: 720px) {{ .cards {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
</style>
</head>
<body>
<main>
  <header>
    <div>
      <div class="brand">EvalGuard report</div>
      <h1>{headline}</h1>
    </div>
    <div class="verdict {verdict_class}">{verdict}</div>
  </header>
  <p class="meta">
    baseline <code>{baseline}</code> <code>{baseline_hash}</code> →
    candidate <code>{candidate}</code> <code>{candidate_hash}</code>
  </p>
  <div class="cards">
    <div class="card"><div class="label">Metrics</div><div class="value">{len(report.metrics)}</div></div>
    <div class="card"><div class="label">Regressions</div><div class="value">{len(report.regressions)}</div></div>
    <div class="card"><div class="label">Improvements</div><div class="value">{len(report.improvements)}</div></div>
    <div class="card"><div class="label">Tasks</div><div class="value">{len(report.tasks)}</div></div>
  </div>
  {regressions_block}
  {missing_block}
  <section class="panel">
    <h2>All compared metrics</h2>
    <table>
      <thead>
        <tr>
          <th>Task</th><th>Metric</th><th class="num">Baseline</th><th class="num">Candidate</th>
          <th class="num">Delta</th><th class="num">Noise band</th><th>Status</th><th>Detail</th>
        </tr>
      </thead>
      <tbody>
        {rows}
      </tbody>
    </table>
  </section>
  <footer>
    Gate: max relative regression {report.config.max_rel_regression:.1%},
    sigma {report.config.sigma:g},
    require significance {"yes" if report.config.require_significance else "no"}
    {f", max absolute regression {report.config.max_abs_regression:g}" if report.config.max_abs_regression is not None else ""}.
    Generated by EvalGuard.
  </footer>
</main>
</body>
</html>"""


def render_json(report: ComparisonReport) -> str:
    """Machine-readable output for downstream tooling."""
    return json.dumps(report_to_dict(report), indent=2, sort_keys=False)


def render_github(report: ComparisonReport) -> str:
    """GitHub Actions workflow commands (annotations) plus a terse summary."""
    lines: list[str] = []
    for m in report.regressions:
        message = (
            f"{m.task}/{m.metric}: {_fmt(m.baseline)} -> {_fmt(m.candidate)} "
            f"({_fmt_delta(m)}) — {_stderr_note(m)}"
        )
        lines.append(f"::error title=EvalGuard regression::{_escape(message)}")
    if report.config.fail_on_missing_task:
        for task in report.missing_tasks:
            lines.append(
                f"::error title=Missing eval task::{_escape(f'{task} is missing from the candidate run')}"
            )
    if report.config.fail_on_new_task:
        for task in report.new_tasks:
            lines.append(
                f"::error title=Unexpected new eval task::{_escape(f'{task} only exists in the candidate run')}"
            )
    for m in report.improvements:
        lines.append(
            f"::notice title=EvalGuard improvement::{_escape(f'{m.task}/{m.metric}: {_fmt_delta(m)}')}"
        )
    lines.append(_headline(report))
    return "\n".join(lines)


def _escape(message: str) -> str:
    return message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


RENDERERS = {
    "text": render_text,
    "markdown": render_markdown,
    "md": render_markdown,
    "json": render_json,
    "github": render_github,
    "html": render_html,
}
