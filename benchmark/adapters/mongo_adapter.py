import time
from pymongo import MongoClient, ASCENDING
from pymongo.errors import PyMongoError

from benchmark.adapters.base import IDatabaseAdapter
from benchmark.models import DatabaseType, OperationResult
from benchmark.config import Config


class MongoAdapter(IDatabaseAdapter):
    """
    Implementierung für MongoDB (Single Node ODER Cluster via mongos).
    Topologie wird ausschließlich über die URI gesteuert — kein Code-Unterschied.
    """

    def __init__(self, config: Config, use_cluster: bool = False):
        self._config = config
        self._use_cluster = use_cluster
        self._uri = config.mongo_cluster_uri if use_cluster else config.mongo_single_uri
        self._db_name = config.mongo_cluster_db if use_cluster else config.mongo_single_db
        self._client: MongoClient | None = None
        self._collection = None

    @property
    def db_type(self) -> DatabaseType:
        return DatabaseType.MONGO_CLUSTER if self._use_cluster else DatabaseType.MONGO_SINGLE

    def connect(self) -> None:
        self._client = MongoClient(self._uri, serverSelectionTimeoutMS=5000)
        self._client.admin.command("ping")
        db = self._client[self._db_name]
        self._collection = db["events"]

    def setup_schema(self) -> None:
        self._collection.create_index([("event_id", ASCENDING)], background=True)
        self._collection.create_index(
            [("region", ASCENDING), ("timestamp", ASCENDING)], background=True
        )

    def seed_data(self, num_sensors: int = 100, num_events: int = 10_000) -> None:
        from benchmark.data_generator import DataGenerator
        self._collection.delete_many({})
        gen = DataGenerator()
        sensors = gen.generate_sensors(num_sensors)
        events = gen.generate_events(num_sensors=num_sensors, num_events=num_events, sensors=sensors)
        batch_size = 500
        for i in range(0, len(events), batch_size):
            self._collection.insert_many(events[i:i + batch_size], ordered=False)

    def insert_event(self, event: dict) -> OperationResult:
        start = time.perf_counter()
        try:
            self._collection.insert_one(event)
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except PyMongoError as e:
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def point_read(self, event_id: str) -> OperationResult:
        start = time.perf_counter()
        try:
            self._collection.find_one({"event_id": event_id})
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except PyMongoError as e:
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def filter_read(self, region: str, limit: int = 100) -> OperationResult:
        start = time.perf_counter()
        try:
            list(self._collection.find({"region": region}).sort("timestamp", -1).limit(limit))
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except PyMongoError as e:
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def aggregate_avg_value(self, region: str) -> OperationResult:
        start = time.perf_counter()
        try:
            pipeline = [
                {"$match": {"region": region}},
                {"$group": {"_id": None, "avg_value": {"$avg": "$value"}}},
            ]
            list(self._collection.aggregate(pipeline))
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except PyMongoError as e:
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def teardown(self) -> None:
        if self._client:
            self._client.close()

    def sample_event_ids(self, n: int) -> list[str]:
        cursor = self._collection.find({}, {"event_id": 1, "_id": 0}).limit(n)
        return [doc["event_id"] for doc in cursor]
