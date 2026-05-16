"""T1 — Single-Node Baseline (sequenziell, kein Stress)."""
import time

from benchmark.tests.base_test import BaseTestCase
from benchmark.data_generator import DataGenerator
from benchmark.models import TestResult, WorkloadType

NUM_INSERTS = 1_000
NUM_POINT_READS = 500
NUM_FILTER_READS = 500
NUM_AGGREGATIONS = 100
FILTER_REGION = "EU-WEST"


class T1Baseline(BaseTestCase):
    @property
    def test_id(self) -> str:
        return "T1"

    @property
    def test_name(self) -> str:
        return "Single-Node Baseline"

    def run(self) -> TestResult:
        result = TestResult(test_id=self.test_id, test_name=self.test_name)
        gen = DataGenerator()

        for adapter in self.adapters:
            try:
                adapter.connect()
                adapter.setup_schema()
                adapter.seed_data(num_sensors=50, num_events=5_000)

                # INSERT
                insert_events = gen.generate_events(num_sensors=50, num_events=NUM_INSERTS)
                insert_results = []
                t0 = time.perf_counter()
                for ev in insert_events:
                    insert_results.append(adapter.insert_event(ev))
                dur = time.perf_counter() - t0
                result.db_results.append(self.metrics.summarize(
                    insert_results, adapter.db_type, WorkloadType.INSERT, dur))

                # POINT READ
                event_ids = adapter.sample_event_ids(NUM_POINT_READS)
                if not event_ids:
                    event_ids = [e["event_id"] for e in insert_events[:NUM_POINT_READS]]
                point_results = []
                t0 = time.perf_counter()
                for eid in event_ids[:NUM_POINT_READS]:
                    point_results.append(adapter.point_read(eid))
                dur = time.perf_counter() - t0
                result.db_results.append(self.metrics.summarize(
                    point_results, adapter.db_type, WorkloadType.POINT_READ, dur))

                # FILTER READ
                filter_results = []
                t0 = time.perf_counter()
                for _ in range(NUM_FILTER_READS):
                    filter_results.append(adapter.filter_read(FILTER_REGION, limit=50))
                dur = time.perf_counter() - t0
                result.db_results.append(self.metrics.summarize(
                    filter_results, adapter.db_type, WorkloadType.FILTER_READ, dur))

                # AGGREGATION
                agg_results = []
                t0 = time.perf_counter()
                for _ in range(NUM_AGGREGATIONS):
                    agg_results.append(adapter.aggregate_avg_value(FILTER_REGION))
                dur = time.perf_counter() - t0
                result.db_results.append(self.metrics.summarize(
                    agg_results, adapter.db_type, WorkloadType.AGGREGATION, dur))
            finally:
                adapter.teardown()

        return result
