"""T5 — Resilienz bei Knotenausfall.

Mixed Traffic auf alle Regionen; nach KILL_AFTER_SEC wird ein Docker-Container gestoppt.
Auswertung: Fehlerrate vor/nach Kill; für Mongo getrennt nach Region.
"""
import time
import threading
import subprocess

from benchmark.tests.base_test import BaseTestCase
from benchmark.data_generator import DataGenerator, REGIONS
from benchmark.models import TestResult, WorkloadType, DatabaseType

DURATION_SEC = 40
KILL_AFTER_SEC = 10
READS_PER_SEC = 20

DOCKER_CONTAINER_MAP = {
    DatabaseType.POSTGRES_SINGLE.value: "benchmark_postgres",
    DatabaseType.MONGO_CLUSTER.value: "benchmark_shard1",
}


class T5Resilience(BaseTestCase):
    def __init__(self, *adapters, dry_run: bool = False):
        super().__init__(*adapters)
        self._dry_run = dry_run

    @property
    def test_id(self) -> str:
        return "T5"

    @property
    def test_name(self) -> str:
        return "Resilienz bei Knotenausfall"

    def run(self) -> TestResult:
        result = TestResult(test_id=self.test_id, test_name=self.test_name)
        gen = DataGenerator()

        for adapter in self.adapters:
            stop_flag = threading.Event()
            traffic_results = []
            kill_time_ms = [None]

            def traffic_loop():
                period = 1.0 / READS_PER_SEC
                idx = 0
                next_tick = time.perf_counter()
                while not stop_flag.is_set():
                    region = REGIONS[idx % len(REGIONS)]
                    idx += 1
                    t_ms = time.perf_counter() * 1000
                    if idx % 2 == 0:
                        ev = gen.make_event_for_region(region)
                        res = adapter.insert_event(ev)
                    else:
                        res = adapter.filter_read(region, limit=10)
                    res.timestamp_ms = t_ms
                    res.region = region
                    traffic_results.append(res)
                    next_tick += period
                    sleep_for = next_tick - time.perf_counter()
                    if sleep_for > 0:
                        time.sleep(sleep_for)
                    else:
                        next_tick = time.perf_counter()

            def killer():
                time.sleep(KILL_AFTER_SEC)
                container = DOCKER_CONTAINER_MAP.get(adapter.db_type.value)
                kill_time_ms[0] = time.perf_counter() * 1000
                if container and not self._dry_run:
                    try:
                        subprocess.run(["docker", "stop", container], check=False, timeout=30)
                    except Exception:
                        pass

            try:
                adapter.connect()
                adapter.setup_schema()
                adapter.seed_data(num_sensors=100, num_events=5_000)

                t0 = time.perf_counter()
                t_traffic = threading.Thread(target=traffic_loop, daemon=True)
                t_kill = threading.Thread(target=killer, daemon=True)
                t_traffic.start()
                t_kill.start()
                time.sleep(DURATION_SEC)
                stop_flag.set()
                t_traffic.join(timeout=5)
                t_kill.join(timeout=5)
                total = time.perf_counter() - t0

                result.db_results.append(self.metrics.summarize(
                    traffic_results, adapter.db_type, WorkloadType.FILTER_READ, total))

                kt = kill_time_ms[0]
                before = [r for r in traffic_results if kt is None or r.timestamp_ms < kt]
                after = [r for r in traffic_results if kt is not None and r.timestamp_ms >= kt]
                before_err = sum(1 for r in before if not r.success)
                after_err = sum(1 for r in after if not r.success)

                per_region_after = {}
                for r in after:
                    bucket = per_region_after.setdefault(r.region or "?", {"ok": 0, "err": 0})
                    if r.success:
                        bucket["ok"] += 1
                    else:
                        bucket["err"] += 1
                region_str = "; ".join(
                    f"{reg}: {v['ok']}ok/{v['err']}err"
                    for reg, v in sorted(per_region_after.items())
                )
                note = (
                    f"{adapter.db_type.value}: vor Kill {before_err}/{len(before)} Fehler, "
                    f"nach Kill {after_err}/{len(after)} Fehler. "
                    f"Nach Kill per Region -> {region_str}"
                )
                result.notes = (result.notes + "\n" + note).strip()
            finally:
                stop_flag.set()
                adapter.teardown()

        return result
