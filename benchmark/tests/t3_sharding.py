"""T3 — Sharding-Effizienz unter Hochlast (parallel via ThreadPoolExecutor)."""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from benchmark.tests.base_test import BaseTestCase
from benchmark.data_generator import DataGenerator
from benchmark.models import TestResult, WorkloadType

NUM_INSERTS = 10_000
NUM_READS = 5_000
CONCURRENCY = 50
SEED_EVENTS = 50_000
FILTER_REGION = "EU-WEST"


class T3Sharding(BaseTestCase):
    @property
    def test_id(self) -> str:
        return "T3"

    @property
    def test_name(self) -> str:
        return "Sharding-Effizienz unter Hochlast"

    def run(self) -> TestResult:
        result = TestResult(test_id=self.test_id, test_name=self.test_name)
        gen = DataGenerator()

        for adapter in self.adapters:
            try:
                adapter.connect()
                adapter.setup_schema()
                adapter.seed_data(num_sensors=200, num_events=SEED_EVENTS)

                # INSERT (parallel)
                insert_events = gen.generate_events(num_sensors=200, num_events=NUM_INSERTS)
                insert_results = []
                t0 = time.perf_counter()
                with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
                    futures = [pool.submit(adapter.insert_event, ev) for ev in insert_events]
                    for f in as_completed(futures):
                        insert_results.append(f.result())
                dur = time.perf_counter() - t0
                result.db_results.append(self.metrics.summarize(
                    insert_results, adapter.db_type, WorkloadType.INSERT, dur))

                # READ (parallel filter_reads)
                read_results = []
                t0 = time.perf_counter()
                with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
                    futures = [pool.submit(adapter.filter_read, FILTER_REGION, 50)
                               for _ in range(NUM_READS)]
                    for f in as_completed(futures):
                        read_results.append(f.result())
                dur = time.perf_counter() - t0
                result.db_results.append(self.metrics.summarize(
                    read_results, adapter.db_type, WorkloadType.FILTER_READ, dur))
            finally:
                adapter.teardown()

        return result
