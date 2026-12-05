"""Command-line interface."""

import argparse
import hashlib
import json
import os
import platform
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from mmagent.analytics.benchmark import Result, run_seed, run_selfplay_seed
from mmagent.analytics.metrics import summarize
from mmagent.analytics.report import write_report
from mmagent.config import AppConfig, load_config


def _run_benchmark_cell(
    config: AppConfig,
    seeds: list[int],
    regime: str,
    opponent: str,
    strategies: list[str],
) -> list[Result]:
    """Run one independent matrix cell; safe to distribute across processes."""
    return [
        run_seed(config, seed, strat, regime=regime, opponent=opponent)
        for seed in seeds
        for strat in strategies
    ]


@dataclass(frozen=True, slots=True)
class LeaderboardRow:
    pnl: float
    pnl_ci95_low: float
    pnl_ci95_high: float
    max_inventory: int
    mean_abs_inventory: float
    fills: float


def main() -> None:
    parser = argparse.ArgumentParser(prog="mmagent")
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("run", help="run quick held-out benchmark")
    run.add_argument("--config", default="configs/default.yaml")
    run.add_argument("--trace", action="store_true")
    bench = sub.add_parser("bench", help="run benchmark seeds")
    bench.add_argument("--full", action="store_true")
    bench.add_argument("--config", default="configs/default.yaml")
    selfplay = sub.add_parser("selfplay", help="run competing policy leaderboard")
    selfplay.add_argument("--full", action="store_true")
    selfplay.add_argument("--config", default="configs/default.yaml")
    calibrate = sub.add_parser("calibrate", help="estimate online fill intensity on training seeds")
    calibrate.add_argument("--full", action="store_true")
    calibrate.add_argument("--config", default="configs/default.yaml")
    args = parser.parse_args()
    config = load_config(Path(args.config))
    quick = args.command == "run"
    if args.command == "selfplay":
        seeds = list(range(1000, 1100 if args.full else 1010))
        selfplay_rows = []
        for seed in seeds:
            selfplay_rows.append(run_selfplay_seed(config, seed))
        names = selfplay_rows[0].keys()
        leaderboard: dict[str, LeaderboardRow] = {}
        for name in names:
            pnl_stats = summarize([row[name].pnl for row in selfplay_rows])
            leaderboard[name] = LeaderboardRow(
                pnl=pnl_stats["mean"],
                pnl_ci95_low=pnl_stats["ci95_low"],
                pnl_ci95_high=pnl_stats["ci95_high"],
                max_inventory=max(row[name].max_inventory for row in selfplay_rows),
                mean_abs_inventory=summarize([row[name].inventory_abs for row in selfplay_rows])[
                    "mean"
                ],
                fills=summarize([float(row[name].fills) for row in selfplay_rows])["mean"],
            )
        ranking = sorted(leaderboard.items(), key=lambda item: item[1].pnl, reverse=True)
        Path("benchmarks").mkdir(exist_ok=True)
        Path("benchmarks/selfplay.json").write_text(
            json.dumps(
                {
                    "seeds": seeds,
                    "ranking": [
                        {"rank": rank, "policy": name, **asdict(values)}
                        for rank, (name, values) in enumerate(ranking, 1)
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        lines = [
            "# Tournament-style self-play leaderboard",
            "",
            f"Seeds: {seeds}",
            "All policies quote simultaneously into the same FIFO books; outcomes are synthetic and not tournament forecasts.",
            "",
            "| Rank | Policy | Mean PnL | 95% bootstrap CI | Fills | Mean abs inventory | Worst max inventory |",
            "|---:|---|---:|---:|---:|---:|---:|",
        ]
        for rank, (name, values) in enumerate(ranking, 1):
            lines.append(
                f"| {rank} | {name} | {values.pnl:.2f} | [{values.pnl_ci95_low:.2f}, {values.pnl_ci95_high:.2f}] | {values.fills:.2f} | {values.mean_abs_inventory:.2f} | {values.max_inventory} |"
            )
        Path("benchmarks/selfplay.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("Tournament-style self-play leaderboard")
        for rank, (name, values) in enumerate(ranking, 1):
            print(
                f"{rank:>2}. {name:<12} PnL {values.pnl:>10.2f}  max |inv| {values.max_inventory}"
            )
        return
    if args.command == "calibrate":
        seeds = list(range(0, 50 if args.full else 10))
        calibration_config = replace(
            config, strategy=replace(config.strategy, drawdown_limit_ticks=2**31 - 1)
        )
        calibration_rows = [
            run_seed(calibration_config, seed, "full", opponent="noise") for seed in seeds
        ]
        calibration = {
            "training_seeds": seeds,
            "A_buy": summarize([row.intensity_a for row in calibration_rows]),
            "k_buy": summarize([row.intensity_k for row in calibration_rows]),
            "note": "training-only online intensity estimates; verify by held-out bench",
        }
        Path("benchmarks").mkdir(exist_ok=True)
        Path("benchmarks/calibration.json").write_text(
            json.dumps(calibration, indent=2), encoding="utf-8"
        )
        print(json.dumps(calibration, indent=2))
        return
    seeds = list(range(1000, 1100 if getattr(args, "full", False) else (1002 if quick else 1010)))
    regimes = (
        ["quiet"]
        if quick
        else ["quiet", "trending", "mean_reverting", "high_vol", "flash_crash", "regime_switching"]
    )
    opponents = (
        ["mixed"]
        if quick
        else [
            "noise",
            "informed",
            "momentum",
            "sniper",
            "competing_mms",
            "spoofer",
            "inventory_sniffer",
            "all",
        ]
    )
    strategies = (
        [
            "fixed",
            "as",
            "glft_raw",
            "full",
            "full_no_toxicity",
            "full_no_widen",
            "full_no_size",
            "full_no_flow",
            "full_no_markout",
            "full_no_pull",
            "full_no_inventory_skew",
        ]
        if not quick
        else ["fixed", "as", "glft_raw", "full"]
    )
    trace_rows: list[dict[str, object]] = []
    results = []
    cells = [(regime, opponent) for regime in regimes for opponent in opponents]
    if quick:
        for regime, opponent in cells:
            for seed in seeds:
                for strat in strategies:
                    results.append(
                        run_seed(
                            config,
                            seed,
                            strat,
                            regime=regime,
                            opponent=opponent,
                            trace=trace_rows
                            if getattr(args, "trace", False) and strat == "full"
                            else None,
                        )
                    )
    else:
        tasks = [
            (regime, opponent, strategy) for regime, opponent in cells for strategy in strategies
        ]
        workers = min(8, os.cpu_count() or 1, len(tasks))
        print(
            f"Running {len(tasks)} cells across {workers} workers",
            flush=True,
        )
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(_run_benchmark_cell, config, seeds, regime, opponent, [strategy]): (
                    regime,
                    opponent,
                    strategy,
                )
                for regime, opponent, strategy in tasks
            }
            for future in as_completed(futures):
                regime, opponent, strategy = futures[future]
                results.extend(future.result())
                print(
                    f"Completed {regime} / {opponent} / {strategy} ({len(results)} runs)",
                    flush=True,
                )
    metadata = {
        "python": sys.version,
        "platform": platform.platform(),
        "config_sha256": hashlib.sha256(Path(args.config).read_bytes()).hexdigest(),
        "regimes": regimes,
        "opponents": opponents,
        "strategies": strategies,
        "events_per_run": config.simulation.events,
        "bootstrap_samples": 50,
    }
    report_summary = write_report(results, seeds, Path("benchmarks"), metadata)
    print("Held-out simulator benchmark (seed range 1000+)")
    print(f"{'Strategy':<12} {'Mean PnL':>12} {'Fills':>10} {'Mean |inv|':>12} {'p99 ns':>12}")
    for name, row in report_summary.items():
        print(
            f"{name:<12} {row['pnl']:>12.2f} {row['fills']:>10.2f} {row['mean_abs_inventory']:>12.2f} {row['p99_latency_ns']:>12.0f}"
        )
    if trace_rows:
        Path("benchmarks/trace.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in trace_rows), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
