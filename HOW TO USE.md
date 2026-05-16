# HOW TO USE

## Wofuer dieses Projekt gedacht ist

Dieses Projekt nutzt du, wenn du MongoDB und PostgreSQL unter kontrollierten Bedingungen vergleichen oder demonstrieren willst. Es eignet sich fuer:

- wissenschaftliche Benchmark-Laeufe
- Vorlesungen oder Praesentationen zu MongoDB, Sharding und Lastverhalten
- technische Demos fuer unterschiedliche Datenbanktopologien
- den Export strukturierter Ergebnisse zur spaeteren Auswertung

## Typische Use Cases

| Ziel                                                               | Empfohlener Einstieg                            |
| ------------------------------------------------------------------ | ----------------------------------------------- |
| Ich will schnell pruefen, ob das Setup funktioniert                | `python -m benchmark.runner --test T1 --export` |
| Ich will den Grundvergleich zwischen PostgreSQL und MongoDB zeigen | `pnpm run test:t1`                              |
| Ich will horizontale Skalierung mit MongoDB demonstrieren          | `pnpm run test:t3`                              |
| Ich will Mixed Load oder Noisy Neighbor erklaeren                  | `pnpm run test:t4`                              |
| Ich will Resilienz bei Ausfall eines Knotens zeigen                | `pnpm run test:t5`                              |
| Ich will alle Benchmarks nacheinander ausfuehren                   | `pnpm run test:all`                             |
| Ich brauche nur die Demo-Skripte fuer eine Praesentation           | `pnpm run demo:all`                             |

## Voraussetzungen

Vor dem ersten Lauf brauchst du:

- Python 3.11 oder neuer
- Docker mit laufendem Daemon
- Node.js 18 oder neuer
- pnpm 9 oder neuer

Optional:

- eine Python-Virtual-Environment
- MongoDB Atlas Zugangsdaten fuer `demo/demo_atlas.py`

## Schnellstart

### 1. Abhaengigkeiten installieren

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Alternativ ueber das Projekt-Skript:

```powershell
pnpm run setup:python
```

### 2. Konfiguration anlegen

Lege auf Basis des Templates eine `.env` an:

```powershell
Copy-Item .env.example .env
```

Wichtige Variablen sind:

- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`
- `MONGO_SINGLE_URI`, `MONGO_SINGLE_DB`
- `MONGO_CLUSTER_URI`, `MONGO_CLUSTER_DB`
- optional `MONGO_ATLAS_URI`, `MONGO_ATLAS_DB`
- optional `EXPORT_DIR`, `LOG_LEVEL`

Fuer das lokale Docker-Setup sind die Standardwerte aus `.env.example` gedacht.

### 3. Infrastruktur starten

Der empfohlene Weg ist ueber die pnpm-Skripte:

```powershell
pnpm run infra:start
```

Dabei passiert in Reihenfolge:

1. PostgreSQL Single Node wird gestartet.
2. MongoDB Single Node wird gestartet.
3. Der MongoDB-Cluster wird gestartet.
4. Die Replica Sets werden initialisiert.
5. Auf `mongos` wird gewartet.
6. Das Cluster-Bootstrap fuer Sharding wird ausgefuehrt.

Status pruefen:

```powershell
pnpm run infra:status
```

Alles wieder stoppen:

```powershell
pnpm run infra:stop
```

Falls alte Container oder Volumes stoeren:

```powershell
pnpm run infra:clean-orphans
```

## Benchmark-Befehle

### Schnellster sinnvoller Start

```powershell
python -m benchmark.runner --test T1 --export
```

Das ist der beste erste Lauf, wenn du:

- das Setup validieren willst
- die Exportdateien sehen willst
- eine einfache Baseline brauchst

### Einzelne Tests

#### T1 - Single-Node Baseline

```powershell
pnpm run test:t1
```

Use Case:

- fairer Erstvergleich zwischen PostgreSQL Single und MongoDB Single
- geeignet fuer Validierung, Demo und Grunddiskussion

#### T3 - Hochlast und Sharding

```powershell
pnpm run test:t3
```

Use Case:

- zeigt, ob und wie der MongoDB-Cluster unter Parallelitaet skaliert
- geeignet fuer Diskussionen zu horizontaler Verteilung und Lastspitzen

#### T4 - Noisy Neighbor / Mixed Load

```powershell
pnpm run test:t4
```

Use Case:

- zeigt, wie stabil Foreground-Reads unter konkurrierender Last bleiben
- besonders gut fuer Architektur- und Betriebsdiskussionen

#### T5 - Resilienz bei Ausfall

```powershell
pnpm run test:t5
```

Use Case:

- demonstriert das Verhalten bei gezieltem Container-Ausfall
- sinnvoll fuer Verfuegbarkeits- und Fehlertoleranzthemen

Hinweis: T5 stoppt aktiv einen Container waehrend des laufenden Szenarios.

### Gesamte Suite

```powershell
pnpm run test:all
```

Geeignet, wenn du einen vollstaendigen Vergleich fuer Dokumentation oder Auswertung brauchst.

## Nur bestimmte Datenbanken ausfuehren

Du kannst die Laeufe auf einzelne Topologien begrenzen:

```powershell
python -m benchmark.runner --test T1 --db postgres-single --export
python -m benchmark.runner --test T1 --db mongo-single --export
python -m benchmark.runner --test T3 --db mongo-cluster --export
```

Oder ueber vorbereitete Skripte:

```powershell
pnpm run test:postgres-only
pnpm run test:mongo-single-only
pnpm run test:mongo-cluster-only
```

Das ist praktisch, wenn du:

- nur ein System debuggen willst
- Laufzeit sparen musst
- gezielt Ergebnisse pro Topologie erzeugen willst

## Praesentationsmodus und Demos

Neben den Benchmarks gibt es zwei Demo-Skripte.

### Atlas-Demo

```powershell
pnpm run demo:atlas
```

Nutzen:

- zeigt eine Verbindung zu MongoDB Atlas
- demonstriert ein Dokument mit verschachtelter Struktur
- eignet sich fuer die Erklaerung des Dokumentmodells

### Sharding-Demo

```powershell
pnpm run demo:sharding
```

Nutzen:

- zeigt Sharding-Kommandos und Cluster-Struktur
- eignet sich fuer Architekturfolien oder Live-Demos

### Beide Demos zusammen

```powershell
pnpm run demo:all
```

## Ergebnisdateien verstehen

Mit `--export` werden JSON-Dateien nach `exports/` geschrieben. Typische Inhalte sind:

- `test_id`
- `test_name`
- `timestamp`
- `notes`
- `results[]` mit Kennzahlen pro Datenbank und Workload

Wichtige Kennzahlen im Export:

| Kennzahl                 | Bedeutung                                   |
| ------------------------ | ------------------------------------------- |
| `throughput_ops_per_sec` | erfolgreiche Operationen pro Sekunde        |
| `mean_latency_ms`        | durchschnittliche Latenz                    |
| `p50_latency_ms`         | Median-Latenz                               |
| `p95_latency_ms`         | relevante Obergrenze fuer langsame Requests |
| `p99_latency_ms`         | Verhalten extremer Ausreisser               |
| `max_latency_ms`         | schlechtester gemessener Einzelfall         |
| `successful_operations`  | Anzahl erfolgreicher Operationen            |
| `failed_operations`      | Anzahl fehlgeschlagener Operationen         |

Letzte Ergebnisse ansehen:

```powershell
pnpm run results:latest
```

Exports aufraeumen:

```powershell
pnpm run results:clean
```

## Hilfreiche Komplettablaeufe

Wenn du nicht jeden Schritt einzeln ausfuehren willst, gibt es zusammengesetzte Skripte:

```powershell
pnpm run bench:quick
pnpm run bench:full
pnpm run bench:presentation
```

Diese sind sinnvoll fuer:

- schnelle End-to-End-Checks
- komplette Benchmark-Durchlaeufe
- vorbereitete Praesentationsablaeufe

## Verifikation und Troubleshooting

Imports und Python-Dateien pruefen:

```powershell
pnpm run verify
```

Docker-Verfuegbarkeit pruefen:

```powershell
pnpm run verify:docker
```

Alles zusammen pruefen:

```powershell
pnpm run verify:all
```

Wenn ein Lauf sofort mit einem Konfigurationsfehler endet, ist fast immer die `.env` unvollstaendig oder nicht passend zum gestarteten Setup.

## Empfohlene Nutzung je nach Ziel

### Fuer einen schnellen Technikcheck

1. `pnpm run infra:start`
2. `python -m benchmark.runner --test T1 --export`
3. `pnpm run results:latest`

### Fuer eine Praesentation

1. `pnpm run demo:all`
2. `pnpm run test:t1`
3. `pnpm run test:t4`

### Fuer eine vollstaendige Auswertung

1. `pnpm run infra:start`
2. `pnpm run test:all`
3. Auswertung der JSON-Dateien in `exports/`
4. `pnpm run infra:stop`
   | T3 laufen lassen | `pnpm run test:t3` |
   | T4 laufen lassen | `pnpm run test:t4` |
   | T5 laufen lassen | `pnpm run test:t5` |
   | Alles testen | `pnpm run test:all` |
   | Demos ausfuehren | `pnpm run demo:all` |
   | letzte Exporte ansehen | `pnpm run results:latest` |
   | Exporte leeren | `pnpm run results:clean` |

## 9. Empfohlene Arbeitsablaeufe

### Fuer eine kurze Praesentation

1. `pnpm run infra:start`
2. `python demo\demo_atlas.py`
3. `python demo\demo_sharding.py`
4. `python -m benchmark.runner --test T1 --export`
5. optional `python -m benchmark.runner --test T4 --export`

### Fuer einen sauberen Benchmark-Durchlauf

1. Python-Umgebung aktivieren
2. `.env` pruefen
3. `pnpm run infra:start`
4. `python -m benchmark.runner --test ALL --db all --export`
5. JSON-Dateien in `exports\` auswerten
6. `pnpm run infra:stop`

### Fuer gezielte Fehlersuche

1. erst `T1` gegen nur eine DB fahren
2. dann `T3` oder `T4` isoliert wiederholen
3. Exporte vergleichen

## 10. Wann welcher Test sinnvoll ist

| Wenn du zeigen willst...        | Nimm                                |
| ------------------------------- | ----------------------------------- |
| einfache Basis-Performance      | `T1`                                |
| Skalierung unter Parallelitaet  | `T3`                                |
| Last-Isolation / Noisy Neighbor | `T4`                                |
| Verhalten bei Ausfall           | `T5`                                |
| MongoDB-Konzepte ohne Benchmark | `demo_atlas.py`, `demo_sharding.py` |

## 11. Aufraeumen

Nach dem Lauf kannst du alles wieder stoppen:

```powershell
pnpm run infra:stop
```

Falls du nur die Exporte entfernen willst:

```powershell
pnpm run results:clean
```

## Kurzfassung

- **Demos** nutzen, wenn du MongoDB-Konzepte zeigen willst.
- **T1** nutzen, wenn du einen schnellen, fairen Basisvergleich brauchst.
- **T3 bis T5** nutzen, wenn du Architektur-Effekte wie Skalierung, Isolation und Resilienz zeigen willst.
- **`--export`** immer aktivieren, wenn du Ergebnisse spaeter weiterverarbeiten oder praesentieren willst.
