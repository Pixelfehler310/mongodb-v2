import numpy as np
from benchmark.models import OperationResult, MetricsSummary, DatabaseType, WorkloadType


class MetricsCollector:
    """Sammelt OperationResults und berechnet daraus statistische Kennzahlen."""

    def summarize(
        self,
        results: list[OperationResult],
        db_type: DatabaseType,
        workload: WorkloadType,
        total_duration_sec: float,
    ) -> MetricsSummary:
        successful = [r for r in results if r.success]
        failed = [r for r in results if not r.success]
        latencies = np.array([r.latency_ms for r in successful]) if successful else np.array([0.0])

        return MetricsSummary(
            workload=workload,
            db_type=db_type,
            total_operations=len(results),
            successful_operations=len(successful),
            failed_operations=len(failed),
            throughput_ops_per_sec=len(successful) / total_duration_sec if total_duration_sec > 0 else 0.0,
            mean_latency_ms=float(np.mean(latencies)),
            p50_latency_ms=float(np.percentile(latencies, 50)),
            p95_latency_ms=float(np.percentile(latencies, 95)),
            p99_latency_ms=float(np.percentile(latencies, 99)),
            max_latency_ms=float(np.max(latencies)),
            duration_total_sec=total_duration_sec,
        )
