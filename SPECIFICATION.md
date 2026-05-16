# System Specification: Python Database Benchmark CLI

Dieses Dokument ist die vollständige technische Spezifikation für die Neu-Implementierung der Benchmark-Suite. Es ist selbsterklärend und enthält alle Informationen, die für eine KI oder einen Entwickler zur Implementierung nötig sind — ohne externen Kontext.

Lies zuerst `HANDOVER.md` für den wissenschaftlichen Kontext. Dieses Dokument baut darauf auf.

---

## 1. Technologie-Stack

| Komponente | Technologie | Begründung |
|---|---|---|
| Sprache | Python 3.11+ | Wissenschaftliche Scripte, direkter DB-Zugriff, minimaler Overhead |
| MongoDB-Client | `pymongo==4.7.*` | Offizielle, stabile Synchron-Bibliothek. Kein Async nötig für Sync-Tests. |
| MongoDB-Async (nur T4) | `motor==3.4.*` | Asyncio-kompatibler MongoDB-Treiber, nur für T4 Noisy Neighbor verwendet. |
| PostgreSQL-Client | `psycopg2-binary==2.9.*` | Stabiler, direkter Zugriff. Kein ORM. |
| CLI / Terminal-UI | `rich==13.*` | Tabellen, Fortschrittsbalken, farbiges Logging. Wissenschaftlich wirkendes Terminal-Output. |
| Konfiguration | `python-dotenv==1.0.*` | Liest `.env`-Datei für Connection-Strings. |
| Datengenerierung | `faker==24.*` | Realistische Zufallsdaten (Timestamps, Sensor-IDs). |
| Statistik | `numpy==1.26.*` | Berechnung von p50/p95/p99-Perzentilen aus Latenz-Arrays. |
| Testausführung | `pytest==8.*` | Nur für Unit-Tests des Datenmodells und der Metrik-Berechnung. NICHT für Benchmark-Tests. |

**Was explizit NICHT verwendet wird:**
- SQLAlchemy oder andere ORMs
- FastAPI, Flask, Django oder jegliche Web-Frameworks
- Redis, Kafka, oder andere Middleware
- Any JavaScript/TypeScript

---

## 2. Dependencies (`requirements.txt`)

```
pymongo==4.7.3
motor==3.4.0
psycopg2-binary==2.9.9
rich==13.7.1
python-dotenv==1.0.1
faker==24.11.0
numpy==1.26.4
pytest==8.2.0
```

---

## 3. Konfiguration

### 3.1 `.env.example`-Datei (muss im Repo liegen, `.env` in `.gitignore`)

```env
# PostgreSQL Single Node (lokaler Docker-Container)
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=benchmark_db
POSTGRES_USER=benchmark
POSTGRES_PASSWORD=benchmark

# MongoDB Single Node (lokaler Docker-Container)
MONGO_SINGLE_URI=mongodb://localhost:27017/
MONGO_SINGLE_DB=benchmark_db

# MongoDB Cluster — ACHTUNG: Nur mit dem mongos-Router verbinden (Port 27020)
MONGO_CLUSTER_URI=mongodb://localhost:27020/
MONGO_CLUSTER_DB=benchmark_db

# MongoDB Atlas (für die Demo-Skripte in demo/)
# Format: mongodb+srv://<user>:<password>@cluster0.xxxxx.mongodb.net/
MONGO_ATLAS_URI=mongodb+srv://REPLACE_ME:REPLACE_ME@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
MONGO_ATLAS_DB=demo_db

# Verhalten des Runners
LOG_LEVEL=INFO
EXPORT_DIR=./exports
```

### 3.2 `benchmark/config.py` — Spezifikation

```python
from dataclasses import dataclass
from dotenv import load_dotenv
import os

load_dotenv()

@dataclass(frozen=True)
class Config:
    # PostgreSQL
    postgres_host: str
    postgres_port: int
    postgres_db: str
    postgres_user: str
    postgres_password: str

    # MongoDB Single
    mongo_single_uri: str
    mongo_single_db: str

    # MongoDB Cluster
    mongo_cluster_uri: str
    mongo_cluster_db: str

    # Atlas (Demo)
    mongo_atlas_uri: str
    mongo_atlas_db: str

    # Runner
    export_dir: str
    log_level: str

    @property
    def postgres_dsn(self) -> str:
        return (
            f"host={self.postgres_host} port={self.postgres_port} "
            f"dbname={self.postgres_db} user={self.postgres_user} "
            f"password={self.postgres_password}"
        )


def load_config() -> Config:
    """Liest alle Werte aus Umgebungsvariablen / .env. Wirft ValueError bei fehlenden Pflichtfeldern."""
    required = [
        "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
        "MONGO_SINGLE_URI", "MONGO_SINGLE_DB",
        "MONGO_CLUSTER_URI", "MONGO_CLUSTER_DB",
    ]
    for key in required:
        if not os.getenv(key):
            raise ValueError(f"Pflichtfeld fehlt in .env: {key}")

    return Config(
        postgres_host=os.getenv("POSTGRES_HOST"),
        postgres_port=int(os.getenv("POSTGRES_PORT", 5432)),
        postgres_db=os.getenv("POSTGRES_DB"),
        postgres_user=os.getenv("POSTGRES_USER"),
        postgres_password=os.getenv("POSTGRES_PASSWORD"),
        mongo_single_uri=os.getenv("MONGO_SINGLE_URI"),
        mongo_single_db=os.getenv("MONGO_SINGLE_DB"),
        mongo_cluster_uri=os.getenv("MONGO_CLUSTER_URI"),
        mongo_cluster_db=os.getenv("MONGO_CLUSTER_DB"),
        mongo_atlas_uri=os.getenv("MONGO_ATLAS_URI", ""),
        mongo_atlas_db=os.getenv("MONGO_ATLAS_DB", "demo_db"),
        export_dir=os.getenv("EXPORT_DIR", "./exports"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )
```

---

## 4. Datenmodelle (`benchmark/models.py`)

```python
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

class DatabaseType(str, Enum):
    POSTGRES_SINGLE = "postgres-single"
    MONGO_SINGLE    = "mongo-single"
    MONGO_CLUSTER   = "mongo-cluster"

class WorkloadType(str, Enum):
    INSERT      = "insert"
    POINT_READ  = "point_read"
    FILTER_READ = "filter_read"
    AGGREGATION = "aggregation"

@dataclass
class OperationResult:
    """Repräsentiert das Ergebnis einer einzelnen DB-Operation."""
    success: bool
    latency_ms: float                    # Gemessene Latenz in Millisekunden
    error: Optional[str] = None          # Fehlermeldung, wenn success=False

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
    test_id: str                         # z.B. "T1", "T3", "T4", "T5"
    test_name: str
    db_results: list[MetricsSummary]     # Ein Eintrag pro getesteter DB-Topologie
    notes: str = ""                      # Freitext für wissenschaftliche Beobachtungen
```

---

## 5. Core Interface: `IDatabaseAdapter` (`benchmark/adapters/base.py`)

Alle Datenbank-Zugriffe für Benchmarks erfolgen **ausschließlich** über dieses Interface. Kein Testfall importiert jemals direkt `pymongo` oder `psycopg2`. Nur die konkreten Adapter-Implementierungen dürfen das tun.

```python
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
    def db_type(self) -> DatabaseType:
        """Gibt den Typ der Datenbank zurück (für Logging und Metriken)."""
        ...

    @abstractmethod
    def connect(self) -> None:
        """
        Baut die Verbindung zur Datenbank auf.
        Wirft ConnectionError wenn Verbindung fehlschlägt.
        """
        ...

    @abstractmethod
    def setup_schema(self) -> None:
        """
        Stellt sicher, dass Schema und Indizes korrekt erstellt sind.
        - PostgreSQL: CREATE TABLE IF NOT EXISTS, CREATE INDEX IF NOT EXISTS
        - MongoDB: createIndex(), für Cluster: setzt Shard-Key falls noch nicht gesetzt
        Idempotent: Darf mehrfach aufgerufen werden ohne Fehler.
        """
        ...

    @abstractmethod
    def seed_data(self, num_sensors: int = 100, num_events: int = 10_000) -> None:
        """
        Füllt die Datenbank mit synthetischen Testdaten aus dem DataGenerator.
        Löscht vorherige Testdaten vor dem Einfügen (Idempotenz).
        """
        ...

    @abstractmethod
    def insert_event(self, event: dict[str, Any]) -> OperationResult:
        """
        Fügt ein einzelnes Sensor-Event ein.
        Misst Latenz von Beginn des Aufruf bis zur Bestätigung durch die DB.
        Exceptions werden gefangen und als OperationResult(success=False, error=...) zurückgegeben.
        """
        ...

    @abstractmethod
    def point_read(self, event_id: str) -> OperationResult:
        """
        Liest ein einzelnes Event per primärem Schlüssel (event_id).
        Misst Latenz und gibt Erfolg/Fehler zurück.
        """
        ...

    @abstractmethod
    def filter_read(self, region: str, limit: int = 100) -> OperationResult:
        """
        Liest bis zu `limit` Events für eine bestimmte Region.
        - MongoDB: db.events.find({"region": region}).limit(limit)
        - PostgreSQL: SELECT e.* FROM events e JOIN sensors s ON ... WHERE s.region = %s LIMIT %s
        Gibt OperationResult zurück (success=True wenn Abfrage ausgeführt, auch wenn 0 Ergebnisse).
        """
        ...

    @abstractmethod
    def aggregate_avg_value(self, region: str) -> OperationResult:
        """
        Berechnet den Durchschnittswert aller Events in einer Region.
        - MongoDB: Aggregation-Pipeline mit $match + $group
        - PostgreSQL: SELECT AVG(e.value) FROM events e JOIN sensors s ON ... WHERE s.region = %s
        """
        ...

    @abstractmethod
    def teardown(self) -> None:
        """Schließt Verbindung, gibt Ressourcen frei."""
        ...
```

---

## 6. Konkrete Adapter-Implementierungen

### 6.1 `benchmark/adapters/mongo_adapter.py`

```python
from pymongo import MongoClient, ASCENDING
from pymongo.errors import PyMongoError
from benchmark.adapters.base import IDatabaseAdapter
from benchmark.models import DatabaseType, OperationResult
from benchmark.config import Config
import time, uuid

class MongoAdapter(IDatabaseAdapter):
    """
    Implementierung für MongoDB (Single Node ODER Cluster via mongos).
    Die Topologie wird ausschließlich über die URI gesteuert — kein Code-Unterschied.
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
        self._client.admin.command("ping")  # Wirft ConnectionFailure wenn nicht erreichbar
        db = self._client[self._db_name]
        self._collection = db["events"]

    def setup_schema(self) -> None:
        # Index auf event_id (Point Read Performance)
        self._collection.create_index([("event_id", ASCENDING)], unique=True, background=True)
        # Index auf region (Filter Read Performance) + timestamp (Sortierung)
        self._collection.create_index([("region", ASCENDING), ("timestamp", ASCENDING)], background=True)
        # Für Cluster: Shard-Key. Achtung: Kann nur über Admin-Shell gesetzt werden.
        # Der Adapter loggt lediglich eine Warnung, wenn use_cluster=True und kein Shard-Key gesetzt ist.
        # Das eigentliche sh.shardCollection() muss beim Cluster-Bootstrap passieren (infra/scripts/).

    def seed_data(self, num_sensors: int = 100, num_events: int = 10_000) -> None:
        from benchmark.data_generator import DataGenerator
        self._collection.delete_many({})  # Alte Daten löschen
        gen = DataGenerator()
        batch_size = 500
        events = gen.generate_events(num_sensors=num_sensors, num_events=num_events)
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
            list(self._collection.find({"region": region}).limit(limit))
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
                {"$group": {"_id": None, "avg_value": {"$avg": "$value"}}}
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
```

### 6.2 `benchmark/adapters/postgres_adapter.py`

```python
import psycopg2
from psycopg2.extras import execute_values
from benchmark.adapters.base import IDatabaseAdapter
from benchmark.models import DatabaseType, OperationResult
from benchmark.config import Config
import time

class PostgresAdapter(IDatabaseAdapter):
    """
    Implementierung für PostgreSQL Single Node.
    Verwendet rohes SQL — kein ORM, kein SQLAlchemy.
    Alle Queries sind parametrisiert (kein SQL-Injection-Risiko).
    """

    def __init__(self, config: Config):
        self._config = config
        self._conn = None
        self._cursor = None

    @property
    def db_type(self) -> DatabaseType:
        return DatabaseType.POSTGRES_SINGLE

    def connect(self) -> None:
        self._conn = psycopg2.connect(self._config.postgres_dsn)
        self._conn.autocommit = False
        self._cursor = self._conn.cursor()

    def setup_schema(self) -> None:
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
        self._cursor.execute("DELETE FROM event_tags")
        self._cursor.execute("DELETE FROM events")
        self._cursor.execute("DELETE FROM sensors")
        self._conn.commit()
        gen = DataGenerator()
        sensors = gen.generate_sensors(num_sensors)
        events = gen.generate_events_relational(sensors, num_events)
        execute_values(self._cursor, "INSERT INTO sensors VALUES %s ON CONFLICT DO NOTHING",
                       [(s["sensor_id"], s["region"], s["building"], s["floor"], s["lat"], s["lon"]) for s in sensors])
        execute_values(self._cursor, "INSERT INTO events VALUES %s ON CONFLICT DO NOTHING",
                       [(e["event_id"], e["sensor_id"], e["timestamp"], e["value"], e["unit"], e["anomaly"]) for e in events])
        self._conn.commit()

    def insert_event(self, event: dict) -> OperationResult:
        start = time.perf_counter()
        try:
            self._cursor.execute(
                "INSERT INTO events (event_id, sensor_id, timestamp, value, unit, anomaly) VALUES (%s,%s,%s,%s,%s,%s)",
                (event["event_id"], event["sensor_id"], event["timestamp"], event["value"], event["unit"], event.get("anomaly", False))
            )
            self._conn.commit()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except Exception as e:
            self._conn.rollback()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def point_read(self, event_id: str) -> OperationResult:
        start = time.perf_counter()
        try:
            self._cursor.execute("SELECT * FROM events WHERE event_id = %s", (event_id,))
            self._cursor.fetchone()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except Exception as e:
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def filter_read(self, region: str, limit: int = 100) -> OperationResult:
        start = time.perf_counter()
        try:
            self._cursor.execute(
                "SELECT e.* FROM events e JOIN sensors s ON e.sensor_id = s.sensor_id "
                "WHERE s.region = %s ORDER BY e.timestamp DESC LIMIT %s",
                (region, limit)
            )
            self._cursor.fetchall()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except Exception as e:
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def aggregate_avg_value(self, region: str) -> OperationResult:
        start = time.perf_counter()
        try:
            self._cursor.execute(
                "SELECT AVG(e.value) FROM events e "
                "JOIN sensors s ON e.sensor_id = s.sensor_id WHERE s.region = %s",
                (region,)
            )
            self._cursor.fetchone()
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=True, latency_ms=latency_ms)
        except Exception as e:
            latency_ms = (time.perf_counter() - start) * 1000
            return OperationResult(success=False, latency_ms=latency_ms, error=str(e))

    def teardown(self) -> None:
        if self._cursor:
            self._cursor.close()
        if self._conn:
            self._conn.close()
```

---

## 7. MetricsCollector (`benchmark/metrics.py`)

```python
import numpy as np
from benchmark.models import OperationResult, MetricsSummary, DatabaseType, WorkloadType

class MetricsCollector:
    """
    Sammelt OperationResults und berechnet daraus statistische Kennzahlen.
    Wird von jedem Testfall verwendet.
    """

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
```

---

## 8. BaseTestCase (`benchmark/tests/base_test.py`)

```python
from abc import ABC, abstractmethod
from benchmark.adapters.base import IDatabaseAdapter
from benchmark.metrics import MetricsCollector
from benchmark.models import TestResult

class BaseTestCase(ABC):
    """
    Alle Testfall-Klassen (T1, T3, T4, T5) erben von dieser Klasse.
    Der Runner ruft ausschließlich `run()` auf.
    """

    def __init__(self, *adapters: IDatabaseAdapter):
        """
        Nimmt einen oder mehrere IDatabaseAdapter. T1 bekommt z.B. PostgresAdapter + MongoSingleAdapter,
        T3 bekommt PostgresAdapter + MongoClusterAdapter.
        """
        self.adapters = list(adapters)
        self.metrics = MetricsCollector()

    @property
    @abstractmethod
    def test_id(self) -> str:
        """z.B. 'T1'"""
        ...

    @property
    @abstractmethod
    def test_name(self) -> str:
        """z.B. 'Single-Node Baseline'"""
        ...

    @abstractmethod
    def run(self) -> TestResult:
        """
        Führt den Test vollständig durch:
        1. Adapter verbinden und Schema einrichten
        2. Seed-Daten einfügen
        3. Workload ausführen und Latenzen messen
        4. TestResult zusammenstellen und zurückgeben
        5. Adapter trennen (auch bei Exception via try/finally)
        """
        ...
```

---

## 9. Testfall-Spezifikationen

### 9.1 T1 — `benchmark/tests/t1_baseline.py`

**Adapter:** `PostgresAdapter` + `MongoAdapter(use_cluster=False)`

**Workload-Parameter:**
```python
NUM_INSERTS      = 1_000
NUM_POINT_READS  = 500
NUM_FILTER_READS = 500   # region="EU-WEST", limit=50
NUM_AGGREGATIONS = 100   # region="EU-WEST"
CONCURRENCY      = 1     # Rein sequenziell — Baseline, kein Stress
```

**Ablauf pro Adapter:**
1. `adapter.connect()`, `adapter.setup_schema()`, `adapter.seed_data(num_sensors=50, num_events=5_000)`
2. 1.000 Inserts messen → `OperationResult`-Liste
3. 500 Point Reads aus bereits vorhandenen event_ids messen
4. 500 Filter Reads auf Region "EU-WEST" messen
5. 100 Aggregationen messen
6. Für jeden Workload-Typ: `MetricsCollector.summarize()` aufrufen
7. `TestResult` mit allen `MetricsSummary`-Objekten zurückgeben

### 9.2 T3 — `benchmark/tests/t3_sharding.py`

**Adapter:** `PostgresAdapter` + `MongoAdapter(use_cluster=True)`

**Workload-Parameter:**
```python
NUM_INSERTS      = 10_000
NUM_READS        = 5_000
CONCURRENCY      = 50    # Parallele Workers via ThreadPoolExecutor
```

**Ablauf:**
1. Setup + Seed (50.000 Events vorab)
2. Mit `concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENCY)`:
   - Alle Insert-Tasks einreichen, Futures sammeln
   - Gesamte Dauer messen (von erstem Submit bis letztem `.result()`)
3. Gleiche Struktur für Read-Phase
4. Metriken zusammenführen

### 9.3 T4 — `benchmark/tests/t4_noisy_neighbor.py`

**Adapter:** `PostgresAdapter` + `MongoAdapter(use_cluster=True)`

**Workload-Parameter:**
```python
DURATION_SEC         = 30       # Gesamtlaufzeit des Tests
BACKGROUND_WRITES_PER_SEC = 200  # Störer-Load auf Region EU-WEST
FOREGROUND_INTERVAL_SEC   = 0.5  # User-Read alle 500ms auf Region US-EAST
```

**Ablauf:**
- Zwei Python-Threads gleichzeitig starten:
  - **Thread 1 (Background):** In einer Schleife über DURATION_SEC: Insert auf Region "EU-WEST", Rate-Limiting auf 200/s via `time.sleep`
  - **Thread 2 (Foreground):** Alle 0.5s ein `filter_read(region="US-EAST", limit=10)` ausführen, Latenz einzeln aufzeichnen
- Nach DURATION_SEC: Beide Threads stoppen
- Metriken getrennt auswerten: Foreground-Latenz als Zeitreihe (in 5s-Buckets)
- **Visualisierung:** Die zeitliche Entwicklung der Foreground-Latenz (steigt Postgres-Latenz mit der Zeit? Bleibt Mongo stabil?) ist die Kernaussage.

### 9.4 T5 — `benchmark/tests/t5_resilience.py`

**Adapter:** `PostgresAdapter` + `MongoAdapter(use_cluster=True)`

**Workload-Parameter:**
```python
DURATION_SEC         = 40
KILL_AFTER_SEC       = 10      # Container wird nach 10s gestoppt
READS_PER_SEC        = 20      # Mixed Load auf alle Regionen
DOCKER_CONTAINER_MAP = {
    "postgres-single": "benchmark_postgres",   # Docker-Container-Name
    "mongo-cluster":   "benchmark_shard1",     # Nur Shard 1 stoppen
}
```

**Ablauf:**
- Kontinuierlicher Mixed-Traffic-Thread (inserts + reads auf alle 4 Regionen, 20 ops/s)
- Ein separater Timer-Thread wartet KILL_AFTER_SEC, dann:
  ```python
  import subprocess
  subprocess.run(["docker", "stop", DOCKER_CONTAINER_MAP[adapter.db_type.value]], check=False)
  ```
- Alle OperationResults mit Timestamp aufzeichnen
- Auswertung: Fehlerrate vor dem Kill vs. nach dem Kill. Für Mongo: Fehlerrate nach Shard getrennt analysieren (via `region`-Feld im OperationResult).
- **WICHTIG:** `OperationResult` muss bei T5 zusätzlich einen `timestamp_ms`-Wert enthalten.

---

## 10. DataGenerator (`benchmark/data_generator.py`)

```python
# Erzeugt reproduzierbare synthetische Testdaten.
# Seed via: random.seed(42) und Faker(seed=42) für Reproduzierbarkeit.

REGIONS    = ["EU-WEST", "US-EAST", "APAC", "US-WEST"]
TAG_POOL   = ["outdoor","indoor","critical","warning","ok","battery-low","tampered","maintenance"]
UNITS      = ["celsius","pascal","lux","percent","rpm"]

# generate_sensors(n) -> list[dict] mit sensor_id, region, building, floor, lat, lon
# generate_events(sensors, n) -> list[dict] im MongoDB-Format (für insert_many)
# generate_events_relational(sensors, n) -> Tupel (events_list, tags_list) für PostgreSQL
```

---

## 11. CLI (`benchmark/runner.py`)

```python
# CLI Entry Point. Aufruf: python -m benchmark.runner [OPTIONEN]
#
# Optionen:
#   --test   T1|T3|T4|T5|ALL        Welche Tests ausführen (Standard: ALL)
#   --db     postgres|mongo-single|mongo-cluster|all  (Standard: all)
#   --export                          Ergebnisse als JSON in exports/ speichern
#   --no-seed                         Seed-Daten nicht neu generieren
#
# Ausgabe via `rich`:
#   - Panel mit Test-Beschreibung und Hypothese
#   - Progress Bar während der Ausführung
#   - Tabelle mit MetricsSummary (Spalten: DB, Workload, Ops, OK%, Throughput, p50, p95, p99, Max)
#   - Abschließendes Fazit: "PostgreSQL war X% schneller bei Inserts. MongoDB war X ms stabiler unter Last."
```

---

## 12. Demo-Skripte (für die Präsentation)

### 12.1 `demo/demo_atlas.py`

**Anforderungen:**
- Maximal 35 Zeilen sichtbarer Code
- Kein OOP, keine Klassen, keine Abstraktion
- Liest `MONGO_ATLAS_URI` aus Umgebungsvariable oder `.env`
- Zeigt: Connect → Insert (dict mit nested dict + array) → find_one()
- Kommentare auf Deutsch, die den Kontrast zu SQL erklären ("In SQL bräuchten wir hier ein JOIN...")

### 12.2 `demo/demo_sharding.py`

**Anforderungen:**
- Verbindet sich mit `MONGO_SINGLE_URI` (oder Cluster wenn verfügbar)
- Zeigt, wie eine Collection mit einem expliziten Shard-Key erstellt wird
- Zeigt, wie man den aktuellen Shard-Status abfragt (`sh.status()`)
- Maximal 50 Zeilen, keine Abstraktion

---

## 13. Export-Format (`exports/`)

Jeder abgeschlossene Testlauf wird als JSON-Datei gespeichert:

```
exports/
└── T1_baseline_20260516_142305.json
```

```json
{
  "test_id": "T1",
  "test_name": "Single-Node Baseline",
  "timestamp": "2026-05-16T14:23:05Z",
  "notes": "",
  "results": [
    {
      "db_type": "postgres-single",
      "workload": "insert",
      "total_operations": 1000,
      "successful_operations": 1000,
      "failed_operations": 0,
      "throughput_ops_per_sec": 423.1,
      "mean_latency_ms": 2.36,
      "p50_latency_ms": 2.1,
      "p95_latency_ms": 4.8,
      "p99_latency_ms": 7.2,
      "max_latency_ms": 14.3,
      "duration_total_sec": 2.363
    }
  ]
}
```

---

## 14. Nicht-Funktionale Anforderungen

| NFR | Anforderung |
|-----|-------------|
| **Sicherheit** | Keine Passwörter im Code. Alle Credentials ausschließlich via `.env`. `.env` in `.gitignore`. Alle SQL-Queries parametrisiert (`%s`-Syntax), niemals String-Konkatenation. |
| **Fehlerbehandlung** | Exceptions in `insert_event`, `point_read` etc. werden immer gefangen. `OperationResult(success=False)` statt Crash. Der Test-Runner läuft durch, auch wenn einzelne Operations fehlschlagen. |
| **Reproduzierbarkeit** | DataGenerator nutzt fixen Seed (`42`). Gleiche Eingabeparameter = gleiche Testdaten = vergleichbare Ergebnisse. |
| **Erweiterbarkeit** | Ein neuer Testfall T6 muss nur `BaseTestCase` erben und `run()` implementieren. Er braucht keinerlei Änderungen an Adaptern, Metrics oder Runner. |
| **Kein ORM** | Weder SQLAlchemy noch Pydantic-ORM. Nur `dataclasses` für interne Modelle. Rohe SQL-Strings, rohes PyMongo-API. Dies ist methodisch wichtig: Der Overhead der Bibliothek soll nicht Teil der Messung sein. |
| **Messung** | Latenz wird nur für die DB-Operation selbst gemessen (`time.perf_counter()`), nicht für Datengenerierung oder Logging. |

---

## 15. KI-Bootstrapping-Prompt für das neue Repo

Kopiere diesen Prompt in ein neues Chat-Fenster im neuen (leeren) Repo, nachdem du `HANDOVER.md` und `SPECIFICATION.md` dort eingefügt hast:

> Ich entwickle eine wissenschaftliche Python-CLI-Benchmark-Suite für meine Masterarbeit. Lies bitte zuerst vollständig `HANDOVER.md` und dann `SPECIFICATION.md`. Danach baue das Projekt exakt nach Spec auf. Beginne mit folgenden Schritten in dieser Reihenfolge:
> 1. Erstelle `requirements.txt` und `.env.example` gemäß Spec Abschnitt 2 und 3.
> 2. Erstelle die Ordnerstruktur aus `HANDOVER.md` Abschnitt 8 (leere `__init__.py`-Dateien einschließen).
> 3. Implementiere `benchmark/config.py`, `benchmark/models.py`, `benchmark/metrics.py` vollständig nach Spec.
> 4. Implementiere `benchmark/adapters/base.py` (Interface) und beide Adapter (`mongo_adapter.py`, `postgres_adapter.py`).
> 5. Implementiere `benchmark/data_generator.py`.
> 6. Implementiere als erstes den Testfall `benchmark/tests/t1_baseline.py`.
> 7. Erstelle `demo/demo_atlas.py` (maximal 35 Zeilen, kein OOP, vollständig kommentiert).
> Halte dich exakt an die Interface-Definitionen in der Spec. Kein Web-Framework, kein ORM, kein Frontend.

