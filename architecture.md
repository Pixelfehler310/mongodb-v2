# Architektur

## Zweck des Systems

Dieses Repository ist eine Python-basierte Benchmark-Suite fuer den Vergleich von drei Datenbanktopologien:

- PostgreSQL als Single Node
- MongoDB als Single Node
- MongoDB als Sharded Cluster

Der Fokus liegt nicht auf einer Anwendungslogik oder einem Webservice, sondern auf reproduzierbaren Messungen von Durchsatz, Latenz und Verhalten unter Last oder Teilausfall.

## Architektur auf einen Blick

```text
Nutzer
  |
  v
python -m benchmark.runner
  |
  +-- benchmark.config         liest .env und erzeugt die Laufzeitkonfiguration
  +-- benchmark.tests.*        definiert die Benchmark-Szenarien T1, T3, T4, T5
  +-- benchmark.adapters.*     kapselt alle Datenbankzugriffe
  +-- benchmark.data_generator erzeugt reproduzierbare Testdaten
  +-- benchmark.metrics        berechnet Kennzahlen aus Einzeloperationen
  +-- benchmark.models         beschreibt Ergebnis- und Metrikmodelle
  +-- exports/                 optionaler JSON-Export der Resultate

Infrastruktur ausserhalb der Python-App:
  infra/compose/*.yml          Docker-Topologien fuer Postgres und MongoDB
  infra/scripts/*              Initialisierung des MongoDB-Clusters
```

Die Kernidee ist eine klare Trennung zwischen:

- Orchestrierung
- Benchmark-Logik
- Datenbankabstraktion
- Messung und Auswertung
- Infrastruktur

## Hauptbausteine

| Baustein           | Aufgabe                                                                       | Wichtige Dateien                              |
| ------------------ | ----------------------------------------------------------------------------- | --------------------------------------------- |
| CLI-Runner         | verarbeitet CLI-Optionen, startet Tests, zeigt Ergebnisse und exportiert JSON | `benchmark/runner.py`                         |
| Konfiguration      | laedt Pflichtwerte aus `.env` und validiert sie frueh                         | `benchmark/config.py`                         |
| Adapter-Interface  | definiert eine einheitliche API fuer alle DB-Operationen                      | `benchmark/adapters/base.py`                  |
| PostgreSQL-Adapter | implementiert Schema, Seed, Inserts, Reads und Aggregationen fuer Postgres    | `benchmark/adapters/postgres_adapter.py`      |
| MongoDB-Adapter    | implementiert dieselben Operationen fuer MongoDB Single und Cluster           | `benchmark/adapters/mongo_adapter.py`         |
| Testfaelle         | beschreiben die Workloads T1, T3, T4 und T5                                   | `benchmark/tests/*.py`                        |
| Datengenerierung   | erzeugt deterministische Sensor- und Eventdaten                               | `benchmark/data_generator.py`                 |
| Metrikberechnung   | aggregiert Einzeloperationen zu Kennzahlen wie p95 und Throughput             | `benchmark/metrics.py`, `benchmark/models.py` |
| Demos              | enthalten praesentationsorientierte Beispiele fuer Atlas und Sharding         | `demo/demo_atlas.py`, `demo/demo_sharding.py` |
| Infrastruktur      | startet die benoetigten Datenbanktopologien per Docker Compose                | `infra/compose/*.yml`, `infra/scripts/*.js`   |

## Schichtenmodell

### 1. Infrastruktur-Schicht

Unter `infra/compose/` liegen drei getrennte Topologien:

- `docker-compose.data-plane.postgres.yml`
- `docker-compose.data-plane.mongo-single.yml`
- `docker-compose.data-plane.mongo-cluster.yml`

Der MongoDB-Cluster besteht logisch aus:

```text
mongos Router
  |
  +-- Config Server Replica Set
  +-- Shard 1 Replica Set
  +-- Shard 2 Replica Set
  +-- Shard 3 Replica Set
```

Die Python-Anwendung verbindet sich beim Cluster ausschliesslich mit dem `mongos`-Router. Die Initialisierung des Clusters erfolgt ueber pnpm-Skripte und JavaScript-Helfer in `infra/scripts/`.

### 2. Konfigurations-Schicht

`benchmark/config.py` laedt die benoetigten Verbindungsdaten aus `.env`.

Konfiguriert werden insbesondere:

- PostgreSQL Host, Port, Datenbank, Benutzer und Passwort
- MongoDB Single URI und Datenbankname
- MongoDB Cluster URI und Datenbankname
- optionale Atlas-Zugangsdaten fuer die Demo
- Export-Verzeichnis und Logging-Einstellungen

Fehlende Pflichtfelder fuehren frueh zu einem Konfigurationsfehler. Dadurch schlagen fehlerhafte Setups direkt beim Start auf und nicht erst mitten im Lauf.

### 3. Adapter-Schicht

Die Adapter-Schicht kapselt alle konkreten Datenbankzugriffe. Das gemeinsame Interface definiert Operationen wie:

- `connect()`
- `setup_schema()`
- `seed_data()`
- `insert_event()`
- `point_read()`
- `filter_read()`
- `aggregate_avg_value()`
- `teardown()`

Diese Abstraktion ist der wichtigste Architekturpunkt: Die Testfaelle muessen nicht wissen, ob sie gegen SQL-Tabellen oder MongoDB-Dokumente arbeiten. Sie rufen nur das gemeinsame Interface auf.

### 4. Benchmark-Schicht

Die Testklassen in `benchmark/tests/` definieren die fachlichen Lastprofile:

- `T1`: sequenzielle Single-Node-Baseline
- `T3`: Hochlast mit Parallelitaet
- `T4`: Noisy-Neighbor-Szenario mit konkurrierender Last
- `T5`: Resilienztest mit gezieltem Knotenausfall

Die Tests steuern den Ablauf, die Parallelitaet und die Hypothesen des jeweiligen Szenarios. Die eigentliche Datenbanklogik bleibt in den Adaptern.

### 5. Auswertungs-Schicht

Jede einzelne DB-Operation liefert ein `OperationResult`. Daraus werden ueber `MetricsCollector` zusammengefasste Kennzahlen gebildet, unter anderem:

- Gesamtzahl der Operationen
- erfolgreiche und fehlgeschlagene Operationen
- Throughput in Operationen pro Sekunde
- Durchschnittslatenz
- p50, p95 und p99
- maximale Latenz
- Gesamtdauer

Der Runner zeigt diese Werte als Terminal-Tabelle ueber `rich` an und exportiert sie bei Bedarf als JSON nach `exports/`.

## Kontrollfluss eines Benchmark-Laufs

```text
1. Nutzer startet den Runner mit --test, optional --db und --export
2. Die Konfiguration wird aus .env geladen und validiert
3. Der Runner waehlt passende Adapter fuer das Test-Szenario aus
4. Der Test verbindet sich mit den Ziel-Datenbanken
5. Der Adapter erstellt Schema, Collections und Indizes
6. Seed-Daten werden erzeugt und geschrieben
7. Der Test fuehrt seine Workloads aus
8. Jede Operation erzeugt ein OperationResult
9. Die Metrikschicht verdichtet die Ergebnisse
10. Der Runner zeigt Tabellen, Fazit und optional JSON-Export an
```

## Datenmodell und Vergleichsidee

Die Benchmark-Suite arbeitet mit Sensor- und Eventdaten. Das Datenmodell ist absichtlich so angelegt, dass sich Unterschiede zwischen relationaler und dokumentenorientierter Speicherung zeigen.

### MongoDB

Ein Event wird als Dokument gespeichert, inklusive:

- Metadaten
- Tags als Array
- eingebetteter Ortsstruktur

### PostgreSQL

Dasselbe fachliche Modell wird relational normalisiert ueber mehrere Tabellen abgebildet, typischerweise:

- `sensors`
- `events`
- `event_tags`

Dadurch entstehen in Postgres klassische Join-Pfade, waehrend MongoDB zusammenhaengende Strukturen direkt in einem Dokument speichern kann.

## Parallelitaet und Lastmodell

Die Architektur trennt bewusst die Steuerung von Last und die konkrete Ausfuehrung:

- `T1` arbeitet sequentiell fuer eine saubere Baseline
- `T3` nutzt parallele Worker fuer hohen Durchsatz
- `T4` kombiniert Hintergrund- und Vordergrundlast
- `T5` erzeugt laufenden Traffic und loest parallel einen Ausfall aus

Dadurch bleibt klar, wo welches Verhalten definiert ist:

- Laststeuerung in den Testklassen
- Datenzugriff in den Adaptern
- Messung in Modellen und Metrics Collector

## Warum diese Architektur sinnvoll ist

Diese Struktur ist fuer das Projektziel passend, weil sie:

1. den Fokus auf Datenbankverhalten statt auf Anwendungsschichten legt
2. dieselbe Testlogik ueber mehrere Datenbanktypen wiederverwendbar macht
3. reproduzierbare Laeufe durch kontrollierte Konfiguration und Seed-Daten erlaubt
4. Verantwortlichkeiten sauber trennt
5. sowohl Benchmarking als auch Demo-Skripte im selben Repo ermoeglicht, ohne beides zu vermischen

## Ordnerstruktur mit Verantwortung

```text
benchmark/
  adapters/    gemeinsame DB-Abstraktion und konkrete Adapter
  tests/       Benchmark-Szenarien T1, T3, T4, T5
  config.py    .env-Parsing und Laufzeitkonfiguration
  data_generator.py
  metrics.py
  models.py
  runner.py    CLI-Einstiegspunkt

demo/
  demo_atlas.py
  demo_sharding.py

infra/
  compose/     Docker-Compose-Dateien fuer die Datenbanktopologien
  scripts/     Cluster-Bootstrap und Hilfsskripte

exports/
  JSON-Ergebnisse der Benchmark-Laeufe
```

## Fazit

Die Anwendung folgt einer schlanken, wissenschaftlich gut nachvollziehbaren CLI-Architektur. Der Runner orchestriert, die Tests definieren Lastprofile, die Adapter kapseln die Datenbankzugriffe und die Metrikschicht verdichtet die Ergebnisse. Genau diese Trennung macht das Projekt wartbar, vergleichbar und fuer Benchmark-Zwecke geeignet.
