from abc import ABC, abstractmethod
from benchmark.adapters.base import IDatabaseAdapter
from benchmark.metrics import MetricsCollector
from benchmark.models import TestResult


class BaseTestCase(ABC):
    """Alle Testfall-Klassen (T1, T3, T4, T5) erben von dieser Klasse."""

    def __init__(self, *adapters: IDatabaseAdapter):
        self.adapters = list(adapters)
        self.metrics = MetricsCollector()

    @property
    @abstractmethod
    def test_id(self) -> str: ...

    @property
    @abstractmethod
    def test_name(self) -> str: ...

    @abstractmethod
    def run(self) -> TestResult: ...
