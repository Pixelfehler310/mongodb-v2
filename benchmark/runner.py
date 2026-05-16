"""CLI Entry Point: python -m benchmark.runner [OPTIONEN]."""
import argparse
import json
import os
import re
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

    if result.test_id == "T1":
        _conclusion_t1(by_workload)
        return
    if result.test_id == "T4":
        _conclusion_t4(by_workload)
        return
    if result.test_id == "T5":
        _conclusion_t5(result)
        return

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


def _conclusion_t1(by_workload: dict[str, dict[str, object]]) -> None:
    workload_labels = {
        "insert": "Insert-Basislast",
        "point_read": "Point Reads",
        "filter_read": "einfache Filter-Reads",
        "aggregation": "Aggregation",
    }
    workload_order = ["insert", "point_read", "filter_read", "aggregation"]
    lines = []
    winners: dict[str, str] = {}

    for wl in workload_order:
        dbs = by_workload.get(wl)
        if not dbs or len(dbs) < 2:
            continue

        pg = dbs.get("postgres-single")
        mongo = dbs.get("mongo-single")
        if pg is None or mongo is None:
            continue

        faster_name, faster_result, slower_result = (
            ("postgres-single", pg, mongo)
            if pg.throughput_ops_per_sec >= mongo.throughput_ops_per_sec
            else ("mongo-single", mongo, pg)
        )
        winners[wl] = faster_name

        slower_thr = slower_result.throughput_ops_per_sec
        faster_thr = faster_result.throughput_ops_per_sec
        throughput_pct = (faster_thr / slower_thr - 1) * 100 if slower_thr > 0 else 0.0

        lower_p95_name, lower_p95_ms = (
            ("postgres-single", mongo.p95_latency_ms - pg.p95_latency_ms)
            if pg.p95_latency_ms <= mongo.p95_latency_ms
            else ("mongo-single", pg.p95_latency_ms - mongo.p95_latency_ms)
        )

        label = workload_labels[wl]
        lines.append(
            f"[{wl}] {label}: {faster_name} war {throughput_pct:.1f}% schneller bei Throughput; "
            f"{lower_p95_name} hatte {lower_p95_ms:.2f}ms niedrigere p95-Latenz."
        )

    interpretation = []
    if winners.get("insert") == "mongo-single":
        interpretation.append("MongoDB bestaetigt die Insert-Hypothese der Baseline.")
    elif winners.get("insert") == "postgres-single":
        interpretation.append("Bei Inserts widerspricht das Ergebnis der erwarteten MongoDB-Staerke.")

    if winners.get("aggregation") == "postgres-single":
        interpretation.append("Postgres bestaetigt die Aggregations-Hypothese.")
    elif winners.get("aggregation") == "mongo-single":
        interpretation.append("Bei Aggregationen widerspricht das Ergebnis der erwarteten Postgres-Staerke.")

    if winners.get("point_read"):
        interpretation.append(
            f"Bei Point Reads liegt in diesem Lauf {winners['point_read']} vorne; "
            "das sollte als Einzelbeobachtung interpretiert werden, nicht als Architekturbeweis."
        )

    if winners.get("filter_read"):
        interpretation.append(
            f"Bei einfachen Filter-Reads liegt in diesem Lauf {winners['filter_read']} vorne."
        )

    panel_lines = interpretation + lines
    if panel_lines:
        console.print(Panel("\n".join(panel_lines), title="Fazit", border_style="green"))


def _conclusion_t4(by_workload: dict[str, dict[str, object]]) -> None:
    lines = []
    foreground = by_workload.get("filter_read", {})
    background = by_workload.get("insert", {})

    pg_fg = foreground.get("postgres-single")
    mongo_fg = foreground.get("mongo-cluster")
    if pg_fg is not None and mongo_fg is not None:
        faster_fg, slower_fg = (
            (mongo_fg, pg_fg)
            if mongo_fg.p95_latency_ms <= pg_fg.p95_latency_ms
            else (pg_fg, mongo_fg)
        )
        faster_fg_name = faster_fg.db_type.value
        p95_diff_ms = slower_fg.p95_latency_ms - faster_fg.p95_latency_ms
        p95_pct = (p95_diff_ms / slower_fg.p95_latency_ms) * 100 if slower_fg.p95_latency_ms > 0 else 0.0
        lines.append(
            f"T4 bewertet primaer die Foreground-Isolation unter paralleler Hintergrundlast. "
            f"Hier war {faster_fg_name} klar stabiler: p95 {faster_fg.p95_latency_ms:.2f}ms statt {slower_fg.p95_latency_ms:.2f}ms "
            f"({p95_diff_ms:.2f}ms bzw. {p95_pct:.1f}% niedriger)."
        )

        if faster_fg_name == "mongo-cluster":
            lines.append(
                "Das stuetzt die T4-Hypothese: Der Foreground-Read auf US-EAST blieb vom Write-Stoerer auf EU-WEST weitgehend entkoppelt."
            )
        else:
            lines.append(
                "Das widerspricht der T4-Hypothese: In diesem Lauf blieb der Foreground auf Postgres stabiler als im Cluster."
            )

    pg_bg = background.get("postgres-single")
    mongo_bg = background.get("mongo-cluster")
    if pg_bg is not None and mongo_bg is not None:
        faster_bg, slower_bg = (
            (pg_bg, mongo_bg)
            if pg_bg.throughput_ops_per_sec >= mongo_bg.throughput_ops_per_sec
            else (mongo_bg, pg_bg)
        )
        throughput_pct = ((faster_bg.throughput_ops_per_sec / slower_bg.throughput_ops_per_sec) - 1) * 100 if slower_bg.throughput_ops_per_sec > 0 else 0.0
        lines.append(
            f"Der Background-Write-Durchsatz ist hier nur Sekundaerbefund: {faster_bg.db_type.value} lag bei Inserts um {throughput_pct:.1f}% vorne."
        )
        lines.append(
            "Fuer T4 ist entscheidend, ob die Foreground-Reads unter Stoerlast stabil bleiben, nicht welche DB den Stoerer selbst schneller verarbeitet."
        )

    if lines:
        console.print(Panel("\n".join(lines), title="Fazit", border_style="green"))


def _conclusion_t5(result: TestResult) -> None:
    note_pattern = re.compile(
        r"^(?P<db>[\w-]+): vor Kill (?P<before_ok>\d+)/(?P<before_total>\d+) ok \((?P<before_pct>[\d.]+)%\), "
        r"nach Kill (?P<after_ok>\d+)/(?P<after_total>\d+) ok \((?P<after_pct>[\d.]+)%\)\. "
        r"Nach Kill per Region -> (?P<regions>.*)$"
    )
    region_pattern = re.compile(r"(?P<region>[A-Z-]+): (?P<ok>\d+)ok/(?P<err>\d+)err")
    lines = []

    for note_line in filter(None, (line.strip() for line in result.notes.splitlines())):
        match = note_pattern.match(note_line)
        if not match:
            continue

        db_name = match.group("db")
        before_pct = float(match.group("before_pct"))
        after_ok = int(match.group("after_ok"))
        after_total = int(match.group("after_total"))
        after_pct = float(match.group("after_pct"))
        per_region = {
            region_match.group("region"): {
                "ok": int(region_match.group("ok")),
                "err": int(region_match.group("err")),
            }
            for region_match in region_pattern.finditer(match.group("regions"))
        }
        failed_regions = sorted(region for region, stats in per_region.items() if stats["err"] > 0)
        healthy_regions = sorted(
            region for region, stats in per_region.items() if stats["ok"] > 0 and stats["err"] == 0
        )

        if db_name == "postgres-single":
            lines.append(
                f"[{db_name}] Vor dem Kill stabil ({before_pct:.1f}% Erfolg); "
                f"nach dem Kill blieb kein Dienst verfuegbar ({after_ok}/{after_total} ok, {after_pct:.1f}%)."
            )
            continue

        if db_name == "mongo-cluster":
            if failed_regions and healthy_regions:
                lines.append(
                    f"[{db_name}] Nach dem Kill blieben {after_ok}/{after_total} Requests erfolgreich ({after_pct:.1f}%). "
                    f"Der Ausfall blieb auf {', '.join(failed_regions)} begrenzt; verfuegbar blieben {', '.join(healthy_regions)}."
                )
            else:
                lines.append(
                    f"[{db_name}] Nach dem Kill blieben {after_ok}/{after_total} Requests erfolgreich ({after_pct:.1f}%)."
                )
            continue

        lines.append(
            f"[{db_name}] Vor dem Kill {before_pct:.1f}% Erfolg, nach dem Kill {after_ok}/{after_total} ok ({after_pct:.1f}%)."
        )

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
