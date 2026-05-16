from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class DatabaseType(str, Enum):
    POSTGRES_SINGLE = "postgres-single"
    MONGO_SINGLE = "mongo-single"
    MONGO_CLUSTER = "mongo-cluster"


class WorkloadType(str, Enum):
    INSERT = "insert"
    POINT_READ = "point_read"
    FILTER_READ = "filter_read"
    AGGREGATION = "aggregation"


@dataclass
class OperationResult:
    """Repräsentiert das Ergebnis einer einzelnen DB-Operation."""
    success: bool
    latency_ms: float
    error: Optional[str] = None
    timestamp_ms: Optional[float] = None
    region: Optional[str] = None


@dataclass
class MetricsSummary:
    """Statistische Zusammenfassung über eine Liste von OperationResults."""
    workload: WorkloadType
    db_type: DatabaseType
    total_operations: int
    successful_operations: int
    failed_operations: int
    throughput_ops_per_sec: float
    mean_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    max_latency_ms: float
    duration_total_sec: float


@dataclass
class TestResult:
    """Vollständiges Ergebnis eines einzelnen Testfalls (z.B. T1)."""
    test_id: str
    test_name: str
    db_results: list[MetricsSummary] = field(default_factory=list)
    notes: str = ""
