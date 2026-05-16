from abc import ABC, abstractmethod
from typing import Any
from benchmark.models import DatabaseType, OperationResult


class IDatabaseAdapter(ABC):
    """
    Abstraktes Interface für alle Datenbankoperationen innerhalb der Benchmark-Suite.
    Jede Testfall-Implementierung akzeptiert ein Objekt dieses Typs — nie eine konkrete Klasse.
    """

    @property
    @abstractmethod
    def db_type(self) -> DatabaseType: ...

    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def setup_schema(self) -> None: ...

    @abstractmethod
    def seed_data(self, num_sensors: int = 100, num_events: int = 10_000) -> None: ...

    @abstractmethod
    def insert_event(self, event: dict[str, Any]) -> OperationResult: ...

    @abstractmethod
    def point_read(self, event_id: str) -> OperationResult: ...

    @abstractmethod
    def filter_read(self, region: str, limit: int = 100) -> OperationResult: ...

    @abstractmethod
    def aggregate_avg_value(self, region: str) -> OperationResult: ...

    @abstractmethod
    def teardown(self) -> None: ...

    def sample_event_ids(self, n: int) -> list[str]:
        """Optional helper used by tests to pick existing event_ids for point reads."""
        return []
