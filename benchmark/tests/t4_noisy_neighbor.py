"""T4 — Noisy Neighbor / Mixed-Load-Isolation.

Background-Last (writes auf EU-WEST) parallel zu Foreground-Reads auf US-EAST.
Foreground-Latenz wird zeitlich aufgelöst (5s-Buckets) in den Notes festgehalten.
"""
import time
import threading

from benchmark.tests.base_test import BaseTestCase
from benchmark.data_generator import DataGenerator
from benchmark.models import TestResult, WorkloadType

DURATION_SEC = 90
BACKGROUND_WRITES_PER_SEC = 800
FOREGROUND_INTERVAL_SEC = 0.1
FOREGROUND_LIMIT = 100
BUCKET_SEC = 5
BACKGROUND_REGION = "EU-WEST"
FOREGROUND_REGION = "US-EAST"


def _bucket_summary(foreground_results) -> list[dict]:
    import numpy as np
    buckets: dict[int, list[float]] = {}
    if not foreground_results:
        return []
    t_min = min(r.timestamp_ms for r in foreground_results)
    for r in foreground_results:
        idx = int((r.timestamp_ms - t_min) / (BUCKET_SEC * 1000))
        buckets.setdefault(idx, []).append(r.latency_ms)
    out = []
    for idx in sorted(buckets):
        lats = buckets[idx]
        out.append({
            "bucket_start_sec": idx * BUCKET_SEC,
            "count": len(lats),
            "p50_ms": float(np.percentile(lats, 50)),
            "p95_ms": float(np.percentile(lats, 95)),
            "mean_ms": float(np.mean(lats)),
        })
    return out


class T4NoisyNeighbor(BaseTestCase):
    @property
    def test_id(self) -> str:
        return "T4"

    @property
    def test_name(self) -> str:
        return "Noisy Neighbor / Mixed-Load-Isolation"

    def run(self) -> TestResult:
        result = TestResult(test_id=self.test_id, test_name=self.test_name)
        gen = DataGenerator()

        for adapter in self.adapters:
            stop_flag = threading.Event()
            background_results = []
            foreground_results = []

            def background_loop():
                period = 1.0 / BACKGROUND_WRITES_PER_SEC
                next_tick = time.perf_counter()
                while not stop_flag.is_set():
                    ev = gen.make_event_for_region(BACKGROUND_REGION)
                    res = adapter.insert_event(ev)
                    res.region = BACKGROUND_REGION
                    background_results.append(res)
                    next_tick += period
                    sleep_for = next_tick - time.perf_counter()
                    if sleep_for > 0:
                        time.sleep(sleep_for)
                    else:
                        next_tick = time.perf_counter()

            def foreground_loop():
                while not stop_flag.is_set():
                    t_ms = time.perf_counter() * 1000
                    res = adapter.filter_read(FOREGROUND_REGION, limit=FOREGROUND_LIMIT)
                    res.region = FOREGROUND_REGION
                    res.timestamp_ms = t_ms
                    foreground_results.append(res)
                    time.sleep(FOREGROUND_INTERVAL_SEC)

            try:
                adapter.connect()
                adapter.setup_schema()
                adapter.seed_data(num_sensors=200, num_events=100_000)

                t0 = time.perf_counter()
                t_bg = threading.Thread(target=background_loop, daemon=True)
                t_fg = threading.Thread(target=foreground_loop, daemon=True)
                t_bg.start()
                t_fg.start()
                time.sleep(DURATION_SEC)
                stop_flag.set()
                t_bg.join(timeout=5)
                t_fg.join(timeout=5)
                total = time.perf_counter() - t0

                result.db_results.append(self.metrics.summarize(
                    foreground_results, adapter.db_type, WorkloadType.FILTER_READ, total))
                result.db_results.append(self.metrics.summarize(
                    background_results, adapter.db_type, WorkloadType.INSERT, total))

                buckets = _bucket_summary(foreground_results)
                bucket_str = "; ".join(
                    f"[{b['bucket_start_sec']}s] p95={b['p95_ms']:.1f}ms n={b['count']}"
                    for b in buckets
                )
                note = f"{adapter.db_type.value}: foreground p95-Verlauf -> {bucket_str}"
                result.notes = (result.notes + "\n" + note).strip()
            finally:
                stop_flag.set()
                adapter.teardown()

        return result
