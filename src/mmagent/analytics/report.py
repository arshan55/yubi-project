"""Write benchmark artifacts."""

import json
from pathlib import Path
from typing import Any

from mmagent.analytics.benchmark import Result
from mmagent.analytics.metrics import summarize


def write_report(
    results: list[Result], seeds: list[int], output: Path, metadata: dict[str, Any] | None = None
) -> dict[str, dict[str, float]]:
    grouped: dict[str, list[Result]] = {}
    matrix: dict[str, list[Result]] = {}
    for result in results:
        grouped.setdefault(result.name, []).append(result)
        matrix.setdefault(f"{result.name}|{result.regime}|{result.opponent}", []).append(result)
    summary = {
        name: {
            "pnl": summarize([r.pnl for r in rows])["mean"],
            "pnl_std": summarize([r.pnl for r in rows])["std"],
            "pnl_ci95_low": summarize([r.pnl for r in rows])["ci95_low"],
            "pnl_ci95_high": summarize([r.pnl for r in rows])["ci95_high"],
            "fills": summarize([float(r.fills) for r in rows])["mean"],
            "mean_abs_inventory": summarize([r.inventory_abs for r in rows])["mean"],
            "markout_1": summarize([r.markout_1 for r in rows])["mean"],
            "markout_5": summarize([r.markout_5 for r in rows])["mean"],
            "markout_20": summarize([r.markout_20 for r in rows])["mean"],
            "adverse_ratio": summarize([r.adverse_ratio for r in rows])["mean"],
            "max_drawdown": summarize([r.max_drawdown for r in rows])["mean"],
            "spread_capture_pnl": summarize([r.spread_capture_pnl for r in rows])["mean"],
            "inventory_markout_pnl": summarize([r.inventory_markout_pnl for r in rows])["mean"],
            "fees_paid": summarize([r.fees_paid for r in rows])["mean"],
            "fill_rate": summarize([r.fill_rate for r in rows])["mean"],
            "quote_uptime": summarize([r.quote_uptime for r in rows])["mean"],
            "messages_per_event": summarize([r.messages for r in rows])["mean"],
            "max_inventory": summarize([float(r.max_inventory) for r in rows])["mean"],
            "inventory_p95": summarize([r.inventory_p95 for r in rows])["mean"],
            "pull_events": summarize([float(r.pull_events) for r in rows])["mean"],
            "p50_latency_ns": summarize([float(r.latency_p50_ns) for r in rows])["mean"],
            "p95_latency_ns": summarize([float(r.latency_p95_ns) for r in rows])["mean"],
            "p99_latency_ns": summarize([float(r.latency_ns) for r in rows])["mean"],
            "max_latency_ns": summarize([float(r.latency_max_ns) for r in rows])["mean"],
            "throughput_events_s": summarize([r.throughput_events_s for r in rows])["mean"],
            "sharpe_per_event": summarize([r.sharpe_per_event for r in rows])["mean"],
        }
        for name, rows in grouped.items()
    }
    output.mkdir(parents=True, exist_ok=True)
    matrix_summary = {
        key: {
            "n": len(rows),
            "pnl": summarize([r.pnl for r in rows]),
            "adverse_ratio": summarize([r.adverse_ratio for r in rows]),
            "markout_1": summarize([r.markout_1 for r in rows]),
            "markout_5": summarize([r.markout_5 for r in rows]),
            "markout_20": summarize([r.markout_20 for r in rows]),
            "fills": summarize([float(r.fills) for r in rows]),
            "quote_uptime": summarize([r.quote_uptime for r in rows]),
            "p99_latency_ns": summarize([float(r.latency_ns) for r in rows]),
            "sharpe_per_event": summarize([r.sharpe_per_event for r in rows]),
            "spread_capture_pnl": summarize([r.spread_capture_pnl for r in rows]),
            "inventory_markout_pnl": summarize([r.inventory_markout_pnl for r in rows]),
            "fees_paid": summarize([r.fees_paid for r in rows]),
            "fill_rate": summarize([r.fill_rate for r in rows]),
            "inventory_p95": summarize([r.inventory_p95 for r in rows]),
            "pull_events": summarize([float(r.pull_events) for r in rows]),
            "max_inventory": max(r.max_inventory for r in rows),
            "max_drawdown": max(r.max_drawdown for r in rows),
        }
        for key, rows in matrix.items()
    }
    metric_distributions = {
        name: {
            metric: summarize(values)
            for metric, values in {
                "pnl": [r.pnl for r in rows],
                "fills": [float(r.fills) for r in rows],
                "mean_abs_inventory": [r.inventory_abs for r in rows],
                "markout_1": [r.markout_1 for r in rows],
                "markout_5": [r.markout_5 for r in rows],
                "markout_20": [r.markout_20 for r in rows],
                "adverse_ratio": [r.adverse_ratio for r in rows],
                "max_drawdown": [r.max_drawdown for r in rows],
                "quote_uptime": [r.quote_uptime for r in rows],
                "spread_capture_pnl": [r.spread_capture_pnl for r in rows],
                "inventory_markout_pnl": [r.inventory_markout_pnl for r in rows],
                "fees_paid": [r.fees_paid for r in rows],
                "fill_rate": [r.fill_rate for r in rows],
                "inventory_p95": [r.inventory_p95 for r in rows],
                "pull_events": [float(r.pull_events) for r in rows],
                "p50_latency_ns": [float(r.latency_p50_ns) for r in rows],
                "p95_latency_ns": [float(r.latency_p95_ns) for r in rows],
                "p99_latency_ns": [float(r.latency_ns) for r in rows],
                "max_latency_ns": [float(r.latency_max_ns) for r in rows],
                "throughput_events_s": [r.throughput_events_s for r in rows],
                "sharpe_per_event": [r.sharpe_per_event for r in rows],
            }.items()
        }
        for name, rows in grouped.items()
    }
    (output / "results.json").write_text(
        json.dumps(
            {
                "seeds": seeds,
                "results": summary,
                "matrix": matrix_summary,
                "metric_distributions": metric_distributions,
                "metadata": metadata or {},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    lines = [
        "# Benchmark results",
        "",
        f"Held-out deterministic seeds: {seeds}",
        f"Environment: Python {(metadata or {}).get('python', 'unknown')} | {(metadata or {}).get('platform', 'unknown')} | {(metadata or {}).get('events_per_run', 'unknown')} events/run",
        f"Config SHA-256: {(metadata or {}).get('config_sha256', 'unknown')}",
        f"Bootstrap resamples per interval: {(metadata or {}).get('bootstrap_samples', 'default')}",
        f"Matrix: {(metadata or {}).get('regimes', [])} × {(metadata or {}).get('opponents', [])} × {(metadata or {}).get('strategies', [])}",
        "",
        "Stylized latent price process and synthetic counterparty flow. One-event books enforce FIFO priority against public touch orders, with no persistent queue or network latency.",
        "Treat results as an experimental simulator comparison, not a claim of tournament profitability.",
        "Aggregate strategy rows pool regime/flow cells descriptively; use the per-cell bootstrap intervals below for comparisons within a condition.",
        "PnL is integer tick-lots marked to terminal midpoint. Latency percentiles measure strategy decision time, not adapter or venue latency.",
        "Sharpe is per event and unannualized because simulated event time has no exchange clock rate.",
        "Configured flat maker fee/rebate in ticks per lot is included; taker fees are not modeled.",
        "",
        "| Strategy | Mean PnL | 95% CI | Spread capture | Inventory PnL | Fees | Fills | Fill rate | Mean / mean-run p95 / mean-run max abs inv | Markout 1/5/20 | Adverse fills | Mean max DD | Pulls | Uptime | Sharpe/event | Mean-run p50/p95/p99/max ns | events/s |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, row in summary.items():
        latency = f"{row['p50_latency_ns']:.0f}/{row['p95_latency_ns']:.0f}/{row['p99_latency_ns']:.0f}/{row['max_latency_ns']:.0f}"
        marks = f"{row['markout_1']:.2f}/{row['markout_5']:.2f}/{row['markout_20']:.2f}"
        inv = (
            f"{row['mean_abs_inventory']:.2f}/{row['inventory_p95']:.2f}/{row['max_inventory']:.0f}"
        )
        lines.append(
            f"| {name} | {row['pnl']:.2f} | [{row['pnl_ci95_low']:.2f}, {row['pnl_ci95_high']:.2f}] | {row['spread_capture_pnl']:.2f} | {row['inventory_markout_pnl']:.2f} | {row['fees_paid']:.2f} | {row['fills']:.2f} | {row['fill_rate']:.2f} | {inv} | {marks} | {row['adverse_ratio']:.2%} | {row['max_drawdown']:.2f} | {row['pull_events']:.1f} | {row['quote_uptime']:.2%} | {row['sharpe_per_event']:.4f} | {latency} | {row['throughput_events_s']:.1f} |"
        )
    if len(matrix) > len(summary):
        lines.extend(
            [
                "",
                "## Scenario/opponent slices",
                "",
                "CI resampling is within each scenario/opponent seed group.",
                "",
                "| Strategy | Regime | Flow | Seeds | Mean PnL | Bootstrap 95% CI | Worst max inventory | Worst drawdown |",
                "|---|---|---|---:|---:|---:|---:|---:|",
            ]
        )
        for key, rows in matrix.items():
            strategy, regime, opponent = key.split("|", 2)
            stats = summarize([r.pnl for r in rows], seed=9176)
            lines.append(
                f"| {strategy} | {regime} | {opponent} | {len(rows)} | {stats['mean']:.2f} | [{stats['ci95_low']:.2f}, {stats['ci95_high']:.2f}] | {max(r.max_inventory for r in rows)} | {max(r.max_drawdown for r in rows):.2f} |"
            )
    if len(seeds) < 30:
        lines.extend(
            [
                "",
                "Warning: very few seeds are used; confidence intervals are not reliable for broad inference.",
            ]
        )
    (output / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary
