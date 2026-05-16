import time
import threading
import psycopg2
from psycopg2.extras import execute_values

from benchmark.adapters.base import IDatabaseAdapter
from benchmark.models import DatabaseType, OperationResult
from benchmark.config import Config


class PostgresAdapter(IDatabaseAdapter):
    """
    Implementierung für PostgreSQL Single Node. Rohes SQL, kein ORM.
    Alle Queries sind parametrisiert (kein SQL-Injection-Risiko).
    Thread-safe via Lock — psycopg2-Connections sind nicht thread-safe.
    """

    def __init__(self, config: Config):
        self._config = config
        self._conn = None
        self._cursor = None
        self._lock = threading.Lock()

    @property
    def db_type(self) -> DatabaseType:
        return DatabaseType.POSTGRES_SINGLE

    def connect(self) -> None:
        self._conn = psycopg2.connect(self._config.postgres_dsn)
        self._conn.autocommit = False
        self._cursor = self._conn.cursor()

    def setup_schema(self) -> None:
        with self._lock:
            self._cursor.execute("""
                CREATE TABLE IF NOT EXISTS sensors (
                    sensor_id   VARCHAR(64) PRIMARY KEY,
                    region      VARCHAR(32) NOT NULL,
                    building    VARCHAR(32),
                    floor       INTEGER,
                    lat         FLOAT,
                    lon         FLOAT
                )
            """)
            self._cursor.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    event_id    UUID PRIMARY KEY,
                    sensor_id   VARCHAR(64) REFERENCES sensors(sensor_id),
                    timestamp   TIMESTAMPTZ NOT NULL,
                    value       FLOAT,
                    unit        VARCHAR(32),
                    anomaly     BOOLEAN DEFAULT FALSE
                )
            """)
            self._cursor.execute("""
                CREATE TABLE IF NOT EXISTS event_tags (
                    event_id    UUID REFERENCES events(event_id) ON DELETE CASCADE,
                    tag         VARCHAR(64),
                    PRIMARY KEY (event_id, tag)
                )
            """)
            self._cursor.execute("CREATE INDEX IF NOT EXISTS idx_sensors_region ON sensors(region)")
            self._cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp)")
            self._cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_sensor_id ON events(sensor_id)")
            self._conn.commit()

    def seed_data(self, num_sensors: int = 100, num_events: int = 10_000) -> None:
        from benchmark.data_generator import DataGenerator
        with self._lock:
            self._cursor.execute("DELETE FROM event_tags")
            self._cursor.execute("DELETE FROM events")
            self._cursor.execute("DELETE FROM sensors")
            self._conn.commit()

            gen = DataGenerator()
            sensors = gen.generate_sensors(num_sensors)
            events = gen.generate_events_relational(sensors, num_events)

            execute_values(
                self._cursor,
                "INSERT INTO sensors VALUES %s ON CONFLICT DO NOTHING",
                [(s["sensor_id"], s["region"], s["building"], s["floor"], s["lat"], s["lon"]) for s in sensors],
            )
            execute_values(
                self._cursor,
                "INSERT INTO events (event_id, sensor_id, timestamp, value, unit, anomaly) VALUES %s ON CONFLICT DO NOTHING",
                [(e["event_id"], e["sensor_id"], e["timestamp"], e["value"], e["unit"], e["anomaly"]) for e in events],
            )
            tag_rows = []
            for e in events:
                for t in e["tags"]:
                    tag_rows.append((e["event_id"], t))
            if tag_rows:
                execute_values(
                    self._cursor,
                    "INSERT INTO event_tags VALUES %s ON CONFLICT DO NOTHING",
                    tag_rows,
                )
            self._conn.commit()

    def _safe_rollback(self) -> None:
        try:
            with self._lock:
                self._conn.rollback()
        except Exception:
            pass

    def insert_event(self, event: dict) -> OperationResult:
        start = time.perf_counter()
        try:
            with self._lock:
                self._cursor.execute(
                    "INSERT INTO events (event_id, sensor_id, timestamp, value, unit, anomaly) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    (event["event_id"], event["sensor_id"], event["timestamp"],
                     event["value"], event["unit"], event.get("anomaly", False)),
                )
                self._conn.commit()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except Exception as e:
            self._safe_rollback()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def point_read(self, event_id: str) -> OperationResult:
        start = time.perf_counter()
        try:
            with self._lock:
                self._cursor.execute("SELECT * FROM events WHERE event_id = %s", (event_id,))
                self._cursor.fetchone()
                self._conn.commit()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except Exception as e:
            self._safe_rollback()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def filter_read(self, region: str, limit: int = 100) -> OperationResult:
        start = time.perf_counter()
        try:
            with self._lock:
                self._cursor.execute(
                    "SELECT e.* FROM events e JOIN sensors s ON e.sensor_id = s.sensor_id "
                    "WHERE s.region = %s ORDER BY e.timestamp DESC LIMIT %s",
                    (region, limit),
                )
                self._cursor.fetchall()
                self._conn.commit()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except Exception as e:
            self._safe_rollback()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def aggregate_avg_value(self, region: str) -> OperationResult:
        start = time.perf_counter()
        try:
            with self._lock:
                self._cursor.execute(
                    "SELECT AVG(e.value) FROM events e "
                    "JOIN sensors s ON e.sensor_id = s.sensor_id WHERE s.region = %s",
                    (region,),
                )
                self._cursor.fetchone()
                self._conn.commit()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except Exception as e:
            self._safe_rollback()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def teardown(self) -> None:
        if self._cursor:
            try:
                self._cursor.close()
            except Exception:
                pass
        if self._conn:
            try:
                self._conn.close()
            except Exception:
                pass

    def sample_event_ids(self, n: int) -> list[str]:
        with self._lock:
            self._cursor.execute("SELECT event_id FROM events LIMIT %s", (n,))
            rows = self._cursor.fetchall()
            self._conn.commit()
        return [str(r[0]) for r in rows]
