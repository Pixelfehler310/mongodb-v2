# Projekt Handover: MongoDB vs. PostgreSQL — Wissenschaftliche Benchmark-Suite

Dieses Dokument ist das einzige Kontextobjekt für die Neu-Entwicklung des Projekts in einem frischen Repository. Es muss vollständig und selbsterklärend sein, da keinerlei anderer Code übernommen wird.

---

## 1. Akademischer Kontext

Das Projekt ist Teil einer Seminararbeit in einem berufsbegleitenden Informatik-Master-Studiengang. Es gibt zwei Teile der Präsentation, die von zwei Partnern verantwortet werden:

**Partner A – Theorieteil (NICHT dieses Projekt):**
Deckt die grundlegende Theorie ab: Was ist MongoDB, was ist ein Dokument, BSON, das CAP-Theorem, ACID vs. BASE, Indextypen, Aggregation-Pipeline. Diese Inhalte werden vorausgesetzt und müssen in diesem Projekt nicht erklärt oder implementiert werden.

**Partner B – Praxisteil (DIESES Projekt):**
Zeigt empirisch, unter welchen konkreten Bedingungen MongoDB einem relationalen System vorzuziehen ist und wann nicht. Der Praxisteil hat einen eigenen wissenschaftlichen Anspruch: Er stellt überprüfbare Hypothesen auf, misst Latenzen und Durchsatz unter kontrollierten Bedingungen, und interpretiert die Ergebnisse methodisch. Es ist kein Tutorial, sondern ein Experiment.

### 1.1 Wissenschaftliche Leitfrage

> Unter welchen Workload-Profilen und Topologien bietet ein horizontal verteiltes, dokumentenorientiertes System (MongoDB Sharded Cluster) gegenüber einem relationalen Single-Node-System (PostgreSQL) messbare Vorteile in Durchsatz, Latenz und Verfügbarkeit — und wann ist das Gegenteil der Fall?

### 1.2 Asymmetrie des Vergleichs (methodisch begründet)

PostgreSQL wird nur als Single Node verglichen, weil das der reale Einsatzkontext der Mehrheit produktiver relationaler Systeme ist. MongoDB wird in zwei Topologien getestet (Single Node für faire Baseline, Cluster für den eigentlichen Architekturvergleich). Diese Asymmetrie ist wissenschaftlich sauber, weil sie praxisrelevant ist: Man entscheidet sich nicht gegen PostgreSQL Cluster, sondern gegen PostgreSQL-Single — und für MongoDB-Cluster.

---

## 2. Infrastruktur (vollständige Beschreibung)

Die gesamte Infrastruktur läuft lokal via Docker. Das Python-Benchmark-Tool ist reiner Client — es startet keine Container, es wird davon ausgegangen, dass die Container laufen.

### 2.1 Topologien und Verbindungsparameter

| Topologie-Name         | Typ                           | Host/Port (Standard)          | Beschreibung |
|------------------------|-------------------------------|-------------------------------|--------------|
| `postgres-single`      | PostgreSQL 15, Single Node    | `localhost:5432`              | Relationales Referenzsystem. 1 CPU, 1 GB RAM (via Docker Resource Limits). User: `benchmark`, Passwort: `benchmark`, DB: `benchmark_db` |
| `mongo-single`         | MongoDB 7, Single Node        | `localhost:27017`             | Dokumentenorientierte Baseline. Gleiche Resource Limits wie `postgres-single`. |
| `mongo-cluster`        | MongoDB 7, Sharded Cluster    | `localhost:27020` (mongos)    | 3 Shards, je 1 Replica-Set-Member (vereinfacht, kein Multi-Replica für Seminarzwecke). Config Server auf Port 27019. Der Python-Client spricht **ausschließlich mit dem mongos-Router** auf Port 27020. |

### 2.2 MongoDB Cluster — interne Topologie

```
mongos (Router)         :27020   <-- Python-Client verbindet sich hier
  |
  +-- Config Server RS  :27019
  |
  +-- Shard 1 RS        :27021
  +-- Shard 2 RS        :27022
  +-- Shard 3 RS        :27023
```

Das Cluster muss mittels `sh.enableSharding("benchmark_db")` und `sh.shardCollection()` initialisiert sein (einmalig nach Start, via Admin-Shell oder Init-Skript). Das Python-Tool setzt voraus, dass Sharding bereits aktiviert ist.

### 2.3 Docker-Compose Startbefehle

Die Compose-Dateien befinden sich im Unterordner `infra/compose/`:

```bash
# Postgres starten
docker compose -f infra/compose/docker-compose.data-plane.postgres.yml up -d

# MongoDB Single Node starten
docker compose -f infra/compose/docker-compose.data-plane.mongo-single.yml up -d

# MongoDB Cluster starten (dauert länger, da Replica Sets initialisiert werden)
docker compose -f infra/compose/docker-compose.data-plane.mongo-cluster.yml up -d

# NACH dem Start des Clusters: Sharding initialisieren
docker exec -it mongos mongosh --eval "load('/scripts/bootstrap-cluster.js')"
```

Alle Compose-Dateien sind **Bestandteil des neuen Repos** unter `infra/`. Das Python-CLI-Tool braucht `infra/` nicht, referenziert es aber in seiner README für den Nutzer.

---

## 3. Datenmodell

Das Datenmodell muss in beiden Datenbanken vergleichbar sein und gleichzeitig das strukturelle Grundproblem klar herausarbeiten: MongoDB kann hierarchische Daten nativ als ein Dokument speichern, während PostgreSQL normalisierte Tabellen mit JOINs benötigt.

### 3.1 Domäne: Sensorereignisse (IoT-ähnlich)

Wir modellieren Messereignisse von verteilten Sensoren. Diese Domäne ist bewusst gewählt, weil:
- Die Datenmenge skalierbar ist (man kann beliebig viele Events generieren)
- Sharding natürlich über `region` möglich ist (US-EAST, EU-WEST, APAC, US-WEST)
- Nested-Strukturen (Metadaten, Tags) einen echten dokumentenorientierten Vorteil demonstrieren

### 3.2 MongoDB-Dokument

```json
{
  "_id": ObjectId("..."),
  "event_id": "uuid-v4-string",
  "sensor_id": "sensor-042",
  "region": "EU-WEST",
  "timestamp": ISODate("2026-05-16T10:00:00Z"),
  "value": 23.7,
  "unit": "celsius",
  "tags": ["outdoor", "critical", "battery-low"],
  "location": {
    "lat": 48.137,
    "lon": 11.576,
    "building": "B3",
    "floor": 2
  },
  "anomaly": false
}
```

**Shard Key:** `{ "region": 1 }` — Range-/Zone-basiertes Sharding auf `region` sorgt für eine feste Zuordnung der Benchmark-Regionen zu Shards (`EU-WEST -> shard1`, `US-EAST -> shard2`, `APAC/US-WEST -> shard3`).

### 3.3 PostgreSQL-Schema (3 Tabellen, normalisiert)

```sql
CREATE TABLE sensors (
    sensor_id   VARCHAR(64) PRIMARY KEY,
    region      VARCHAR(32) NOT NULL,
    building    VARCHAR(32),
    floor       INTEGER,
    lat         FLOAT,
    lon         FLOAT
);

CREATE TABLE events (
    event_id    UUID PRIMARY KEY,
    sensor_id   VARCHAR(64) REFERENCES sensors(sensor_id),
    timestamp   TIMESTAMPTZ NOT NULL,
    value       FLOAT,
    unit        VARCHAR(32),
    anomaly     BOOLEAN DEFAULT FALSE
);

CREATE TABLE event_tags (
    event_id    UUID REFERENCES events(event_id),
    tag         VARCHAR(64),
    PRIMARY KEY (event_id, tag)
);
```

Für Lesezugriffe auf Events nach Region ist ein Index auf `sensors(region)` und ein Index auf `events(timestamp)` nötig.

### 3.4 Seed-Daten

Das Tool generiert Seed-Daten synthetisch zur Laufzeit (kein externes Fixture). Der Datengenerator erzeugt:
- 4 Regionen: `["EU-WEST", "US-EAST", "APAC", "US-WEST"]`
- Sensor-IDs: `sensor-{000..999}`, jeweils einer Region zugeordnet
- Tags: zufällige Teilmenge aus `["outdoor","indoor","critical","warning","ok","battery-low","tampered"]`
- Timestamps: gleichmäßig über die letzten 30 Tage verteilt

---

## 4. Wissenschaftliche Testmatrix (vollständig)

### T1 — Single-Node Baseline

| Aspekt | Beschreibung |
|---|---|
| **Vergleich** | PostgreSQL Single vs. MongoDB Single |
| **Wissenschaftliche Hypothese** | Unter gleichen Single-Node-Bedingungen und bei einfachen Zugriffsmustern (Point Read, einfache Filter, Insert) sind die Performance-Unterschiede primär auf Datenmodell-Overhead zurückzuführen, nicht auf Infrastruktur-Architektur. PostgreSQL ist bei JOIN-intensiven Abfragen effizienter; MongoDB bei reinem Insert und dokumentnahem Lesen. |
| **Workloads** | (a) 1.000 sequenzielle Inserts, (b) 500 Point Reads by event_id, (c) 500 gefilterte Reads (WHERE region = 'EU-WEST'), (d) 100 Aggregationen (AVG(value) per sensor) |
| **Gemessene Metriken** | Durchsatz (ops/s), p50/p95/p99 Latenz, Mean-Latenz, Max-Latenz |
| **Parallelität** | Alle 4 Workloads laufen sequenziell, nicht parallel. Ziel: Basis-Charakterisierung, kein Stress. |
| **Erwartetes Ergebnis** | Mongo Insert schneller; Postgres Aggregation mit Index schneller; Point Read vergleichbar. |

### T3 — Sharding-Effizienz unter Hochlast

| Aspekt | Beschreibung |
|---|---|
| **Vergleich** | PostgreSQL Single vs. MongoDB Cluster |
| **Wissenschaftliche Hypothese** | Ab einem bestimmten Concurrency-Level limitiert die Single-CPU des Postgres-Knotens den Durchsatz messbar. Der MongoDB-Cluster kann diesen Engpass durch horizontale Verteilung aufbrechen, sofern der Shard-Key eine gleichmäßige Verteilung erzwingt. |
| **Workloads** | 10.000 parallele Inserts (Concurrency: 50 Workers), danach 5.000 parallele Reads (Concurrency: 50 Workers). |
| **Gemessene Metriken** | Durchsatz gesamt (ops/s), Durchsatz per Worker, p95/p99 Latenz, CPU-Auslastung (wenn messbar via Docker stats). |
| **Parallelität** | Thread-Pool mit konfigurierbarer Concurrency. Standard: 50 parallele Workers. |
| **Erwartetes Ergebnis** | Postgres CPU nähert sich 100% und Throughput stagniert; Mongo skaliert linear mit der Anzahl Shards. |

### T4 — Noisy Neighbor / Mixed-Load-Isolation

| Aspekt | Beschreibung |
|---|---|
| **Vergleich** | PostgreSQL Single vs. MongoDB Cluster |
| **Wissenschaftliche Hypothese** | Ein MongoDB-Cluster kann Störlast auf einzelne Shards begrenzen, sofern Foreground- und Background-Workloads auf unterschiedliche Shard-Bereiche (Regionen) fallen. Bei PostgreSQL kann ein einzelner "lauter Nachbar" die Gesamtlatenz für alle User erhöhen. |
| **Workloads** | Gleichzeitig: (a) Background-Task: dauerhafter massen Write-Load auf Region `EU-WEST` (200 writes/s, 30 Sekunden), (b) Foreground-Task: 1 Read alle 500ms auf Region `US-EAST`, Latenz wird für jeden Request einzeln aufgezeichnet. |
| **Gemessene Metriken** | Foreground-p50/p95/p99 und Mean-Latenz, Foreground-Erfolgsrate, Background-Durchsatz, Latenzentwicklung über Zeit (zeitlich aufgelöst in 5s-Buckets). |
| **Parallelität** | Zwei vollständig unabhängige asyncio-Tasks oder Threads. Foreground und Background laufen simultan. Die Messung des Foreground-Traffics ist isoliert. |
| **Erwartetes Ergebnis** | Postgres: Foreground-Latenz steigt unter Background-Last signifikant. Mongo: Foreground-Latenz bleibt stabil, da sie auf Shard 2 (US-EAST) trifft, während Background auf Shard 1 (EU-WEST) trifft. |

### T5 — Resilienz bei Knotenausfall

| Aspekt | Beschreibung |
|---|---|
| **Vergleich** | PostgreSQL Single vs. MongoDB Cluster |
| **Wissenschaftliche Hypothese** | PostgreSQL Single verliert bei Ausfall des einzigen Knotens den vollständigen Dienst. Ein MongoDB-Cluster ohne Replikation verliert bei Ausfall eines Shards nur den betroffenen Shard-Bereich (ca. 1/3 der Daten), der Rest bleibt verfügbar. |
| **Workloads** | Kontinuierlicher Mixed Read/Write Traffic auf alle Regionen, während nach 10 Sekunden der Befehl `docker stop shard1` oder `docker stop postgres` ausgeführt wird. |
| **Gemessene Metriken** | Erfolgsrate gesamt, Erfolgsrate per Region (Mongo), Zeitpunkt erster Fehler, Anteil fehlerhafter Requests, Fehlerklassifizierung (Timeout vs. Connection Refused vs. Partial Data). |
| **Parallelität** | Ein Traffic-Thread läuft kontinuierlich durch. Ein separater Thread wartet 10s und führt dann den Docker-Stopp-Befehl aus (über `subprocess.run`). |
| **Erwartetes Ergebnis** | Postgres: 100% Fehlerrate nach Stopp. Mongo: ~66% Requests weiterhin erfolgreich (Shards 2 und 3 verfügbar), ~33% Fehler für Region EU-WEST. |

---

## 5. Demo-Anforderungen (für die Präsentation am Donnerstag)

Diese Anforderungen stehen über allem. Sie müssen erfüllt sein, bevor T1-T5 fertig sind.

### MUST SHOW (zwingend)

1. **PyMongo Grundlagen** — via `demo/demo_atlas.py`:
   - Verbindungsaufbau zu MongoDB Atlas via Connection-String
   - Einfügen eines Python-Dicts als Dokument (mit nested dict und array)
   - Abfrage mit `find_one()` und Filter auf Array-Inhalt
   - Maximal 30 Codezeilen, kein OOP, vollständig kommentiert
   - Kontrast zu SQL wird im Kommentar erwähnt (kein Schema, kein Migration, nested nativ)

2. **Sharding konfigurieren** — via `demo/demo_sharding.py`:
   - Verbindung zur lokalen Mongo-Instanz (Single Node, kein Cluster nötig)
   - Zeigen: `sh.enableSharding()` ist ein Admin-Befehl
   - Zeigen: wie ein Shard-Key beim Erstellen einer Collection definiert wird (`validator`, `createIndexes`, `shardCollection`)
   - Dieses Skript verbindet sich mit dem Admin-User gegen den lokalen `mongos` oder Single-Node

3. **Atlas Anbindung** — im `demo_atlas.py` bereits abgedeckt. Zusätzlich: zeigen, dass die URI der einzige Unterschied zum lokalen Setup ist.

### NICE TO SHOW (wenn Zeit bleibt)

4. **T4 Live-Demo** (Noisy Neighbor): Der beeindruckendste Test für "wann MongoDB und wann Postgres". Kann als fertiger CLI-Lauf gezeigt werden, muss nicht live ablaufen (Export der Messergebnisse als Tabelle genügt).

---

## 6. Begründung des Resets (TypeScript → Python)

Das vorherige Projekt wurde irrtümlich zu einer vollständigen Web-Applikation ausgebaut:
- TypeScript Backend mit Express.js, REST-Endpunkten, und einem Polling-Mechanismus
- React/Vite Frontend mit State Management
- Komplexer Test-Orchestrator, der Ergebnisse in JSONL-Dateien schrieb

Das war für ein Datenbank-Benchmark-Projekt architektonisch falsch. Die Web-Schicht bot keinen wissenschaftlichen Mehrwert und erzeugte enormen Zusatz-Overhead. Der Reset auf Python erlaubt:
- Direkten Datenbankzugriff ohne HTTP-Overhead
- Klare wissenschaftliche Messung ohne Netzwerklatenz-Artefakte
- Einfache Demo-fähige Skripte (für die Präsentation)
- Concurrency über `concurrent.futures` oder `asyncio` statt einer eigenen SSE-Infrastruktur

---

## 7. Was explizit NICHT gebaut wird

- Kein Web-Server, keine REST-API, kein HTTP
- Kein Frontend (Web, React, HTML)
- Kein ORM (kein SQLAlchemy, kein Mongoose)
- Keine Echtzeit-Visualisierung via WebSocket oder SSE
- Keine persistente Datenbank für Testergebnisse (Ergebnisse werden als JSON-Datei exportiert und im Terminal ausgegeben)
- Keine Docker-Compose-Dateien (Infrastruktur ist extern, bereits vorhanden — siehe Abschnitt 2)
- Kein Kubernetes, kein Cloud-Deployment

---

## 8. Ordnerstruktur des neuen Repos

```
/
├── README.md                        # Schnellstart, Setup-Anleitung, Abhängigkeiten
├── requirements.txt                 # Python-Dependencies, gepinnte Versionen
├── .env.example                     # Template für alle Connection-Strings
│
├── demo/                            # ISOLIERTE Demo-Skripte für die Präsentation
│   ├── demo_atlas.py                # ~30 Zeilen: Atlas-Connect, Insert, Find. Kein OOP.
│   └── demo_sharding.py             # ~40 Zeilen: Sharding-Config zeigen.
│
├── benchmark/                       # Der wissenschaftliche Kern
│   ├── __init__.py
│   ├── config.py                    # Liest .env, stellt Config-Objekt bereit
│   ├── models.py                    # Dataclasses: TestResult, MetricsSummary
│   │
│   ├── adapters/                    # Datenbank-Adapter (Interface + Implementierungen)
│   │   ├── __init__.py
│   │   ├── base.py                  # IDatabaseAdapter (ABC)
│   │   ├── mongo_adapter.py         # MongoDB Implementierung (PyMongo)
│   │   └── postgres_adapter.py      # PostgreSQL Implementierung (psycopg2)
│   │
│   ├── tests/                       # Testfall-Implementierungen
│   │   ├── __init__.py
│   │   ├── base_test.py             # BaseTestCase (ABC)
│   │   ├── t1_baseline.py
│   │   ├── t3_sharding.py
│   │   ├── t4_noisy_neighbor.py
│   │   └── t5_resilience.py
│   │
│   ├── metrics.py                   # MetricsCollector, Perzentil-Berechnung
│   ├── data_generator.py            # Synthetischer Datengenerator
│   └── runner.py                    # Orchestriert Tests, speichert Ergebnisse
│
├── infra/                           # Docker-Compose-Dateien für die Infrastruktur
│   └── compose/
│       ├── docker-compose.data-plane.postgres.yml
│       ├── docker-compose.data-plane.mongo-single.yml
│       ├── docker-compose.data-plane.mongo-cluster.yml
│       └── ... (Initialisierungs-Skripte)
│
└── exports/                         # Automatisch generiert. JSON-Exporte der Ergebnisse.
    └── .gitkeep
```

