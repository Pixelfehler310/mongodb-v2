"""CLI Entry Point: python -m benchmark.runner [OPTIONEN]."""
import argparse
import json
import os
import sys
from dataclasses import asdict
from datetime import datetime, timezone

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from benchmark.config import load_config
from benchmark.adapters.mongo_adapter import MongoAdapter
from benchmark.adapters.postgres_adapter import PostgresAdapter
from benchmark.tests.t1_baseline import T1Baseline
from benchmark.tests.t3_sharding import T3Sharding
from benchmark.tests.t4_noisy_neighbor import T4NoisyNeighbor
from benchmark.tests.t5_resilience import T5Resilience
from benchmark.models import TestResult

console = Console()

TEST_DESCRIPTIONS = {
    "T1": ("Single-Node Baseline",
           "Hypothese: Bei einfachen Zugriffsmustern unter gleichen Single-Node-Bedingungen "
           "dominiert Datenmodell-Overhead. Mongo Insert schneller, Postgres Aggregation schneller."),
    "T3": ("Sharding-Effizienz unter Hochlast",
           "Hypothese: Postgres-CPU limitiert den Durchsatz; MongoDB-Cluster skaliert horizontal "
           "über die Shard-Verteilung."),
    "T4": ("Noisy Neighbor / Mixed-Load-Isolation",
           "Hypothese: Background-Last auf einer Region verlangsamt Foreground-Reads in Postgres, "
           "während ein MongoDB-Cluster die Last auf einen Shard begrenzt."),
    "T5": ("Resilienz bei Knotenausfall",
           "Hypothese: Postgres verliert den Dienst bei Knotenausfall vollständig; "
           "MongoDB-Cluster ohne Replikation verliert nur den betroffenen Shard-Bereich."),
}


def _build_test(test_id: str, db_filter: str, config):
    pg = PostgresAdapter(config)
    mongo_single = MongoAdapter(config, use_cluster=False)
    mongo_cluster = MongoAdapter(config, use_cluster=True)

    def pick(*adapters):
        if db_filter == "all":
            return adapters
        return tuple(a for a in adapters if a.db_type.value == db_filter)

    if test_id == "T1":
        return T1Baseline(*pick(pg, mongo_single))
    if test_id == "T3":
        return T3Sharding(*pick(pg, mongo_cluster))
    if test_id == "T4":
        return T4NoisyNeighbor(*pick(pg, mongo_cluster))
    if test_id == "T5":
        return T5Resilience(*pick(pg, mongo_cluster))
    raise ValueError(f"Unbekannter Test: {test_id}")


def _render_panel(test_id: str) -> None:
    name, hypo = TEST_DESCRIPTIONS[test_id]
    console.print(Panel.fit(
        f"[bold cyan]{test_id} — {name}[/bold cyan]\n\n{hypo}",
        border_style="cyan",
    ))


def _render_table(result: TestResult) -> None:
    table = Table(title=f"{result.test_id} — {result.test_name}", show_lines=True)
    table.add_column("DB", style="bold")
    table.add_column("Workload")
    table.add_column("Ops", justify="right")
    table.add_column("OK%", justify="right")
    table.add_column("Throughput ops/s", justify="right")
    table.add_column("p50 ms", justify="right")
    table.add_column("p95 ms", justify="right")
    table.add_column("p99 ms", justify="right")
    table.add_column("Max ms", justify="right")

    for r in result.db_results:
        ok_pct = (r.successful_operations / r.total_operations * 100) if r.total_operations else 0.0
        table.add_row(
            r.db_type.value,
            r.workload.value,
            str(r.total_operations),
            f"{ok_pct:.1f}",
            f"{r.throughput_ops_per_sec:.1f}",
            f"{r.p50_latency_ms:.2f}",
            f"{r.p95_latency_ms:.2f}",
            f"{r.p99_latency_ms:.2f}",
            f"{r.max_latency_ms:.2f}",
        )
    console.print(table)
    if result.notes:
        console.print(Panel(result.notes, title="Notizen", border_style="yellow"))


def _conclusion(result: TestResult) -> None:
    """Vergleicht Postgres vs. Mongo pro Workload und gibt ein kurzes Fazit aus."""
    by_workload: dict[str, dict[str, object]] = {}
    for r in result.db_results:
        by_workload.setdefault(r.workload.value, {})[r.db_type.value] = r
    lines = []
    for wl, dbs in by_workload.items():
        if len(dbs) < 2:
            continue
        items = list(dbs.items())
        a_name, a = items[0]
        b_name, b = items[1]
        if a.throughput_ops_per_sec and b.throughput_ops_per_sec:
            faster = a_name if a.throughput_ops_per_sec > b.throughput_ops_per_sec else b_name
            slower_thr = min(a.throughput_ops_per_sec, b.throughput_ops_per_sec)
            faster_thr = max(a.throughput_ops_per_sec, b.throughput_ops_per_sec)
            pct = (faster_thr / slower_thr - 1) * 100 if slower_thr > 0 else 0.0
            lines.append(f"[{wl}] {faster} war {pct:.1f}% schneller bei Throughput.")
        lat_diff = abs(a.p95_latency_ms - b.p95_latency_ms)
        more_stable = a_name if a.p95_latency_ms < b.p95_latency_ms else b_name
        lines.append(f"[{wl}] {more_stable} hatte {lat_diff:.2f}ms niedrigere p95-Latenz.")
    if lines:
        console.print(Panel("\n".join(lines), title="Fazit", border_style="green"))


def _serialize_result(result: TestResult) -> dict:
    return {
        "test_id": result.test_id,
        "test_name": result.test_name,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "notes": result.notes,
        "results": [
            {**asdict(r), "workload": r.workload.value, "db_type": r.db_type.value}
            for r in result.db_results
        ],
    }


def _export(result: TestResult, export_dir: str) -> str:
    os.makedirs(export_dir, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    slug = result.test_name.lower().replace(" ", "_").replace("/", "-")
    path = os.path.join(export_dir, f"{result.test_id}_{slug}_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_serialize_result(result), f, indent=2, default=str)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Wissenschaftliche DB-Benchmark-Suite")
    parser.add_argument("--test", default="ALL",
                        choices=["T1", "T3", "T4", "T5", "ALL"],
                        help="Welche Tests ausführen.")
    parser.add_argument("--db", default="all",
                        choices=["postgres-single", "mongo-single", "mongo-cluster", "all"],
                        help="Auf welche DB-Topologien beschränken.")
    parser.add_argument("--export", action="store_true",
                        help="Ergebnisse als JSON in exports/ speichern.")
    parser.add_argument("--no-seed", action="store_true",
                        help="(reserviert) Seed-Daten nicht neu generieren.")
    args = parser.parse_args(argv)

    try:
        config = load_config()
    except ValueError as e:
        console.print(f"[bold red]Konfigurationsfehler:[/bold red] {e}")
        return 2

    tests = ["T1", "T3", "T4", "T5"] if args.test == "ALL" else [args.test]

    for tid in tests:
        _render_panel(tid)
        test = _build_test(tid, args.db, config)
        if not test.adapters:
            console.print(f"[yellow]Keine passenden Adapter für {tid} mit --db {args.db}. Übersprungen.[/yellow]")
            continue
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                      transient=True, console=console) as progress:
            progress.add_task(description=f"Führe {tid} aus ...", total=None)
            try:
                result = test.run()
            except Exception as e:
                console.print(f"[bold red]Fehler in {tid}:[/bold red] {e}")
                continue
        _render_table(result)
        _conclusion(result)
        if args.export:
            path = _export(result, config.export_dir)
            console.print(f"[green]Export:[/green] {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
