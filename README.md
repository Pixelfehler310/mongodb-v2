# MongoDB vs. PostgreSQL — Wissenschaftliche Benchmark-Suite (Python CLI)

Praxisteil einer Master-Seminararbeit. Misst empirisch, unter welchen Workload-Profilen
ein MongoDB-Sharded-Cluster gegenüber einem PostgreSQL-Single-Node messbare Vorteile hat —
und wann nicht. Details: siehe `HANDOVER.md` und `SPECIFICATION.md`.

## Schnellstart

```bash
# 1. Python-Abhängigkeiten installieren (Python 3.11+)
python -m venv .venv
.\.venv\Scripts\Activate.ps1     # Windows PowerShell
pip install -r requirements.txt

# 2. .env aus Template anlegen
cp .env.example .env             # auf Windows: Copy-Item .env.example .env

# 3. Infrastruktur starten (Docker-Compose-Dateien in infra/compose/)
docker compose -f infra/compose/docker-compose.data-plane.postgres.yml up -d
docker compose -f infra/compose/docker-compose.data-plane.mongo-single.yml up -d
docker compose -f infra/compose/docker-compose.data-plane.mongo-cluster.yml up -d
# Cluster initialisieren (Shards/Sharding):
docker exec -it mongos mongosh --eval "load('/scripts/bootstrap-cluster.js')"

# 4. Benchmark ausführen
python -m benchmark.runner --test T1 --export
python -m benchmark.runner --test ALL --export
```

Der Bootstrapper konfiguriert fuer T4/T5 ein deterministisches Region-Sharding:
`EU-WEST -> shard1`, `US-EAST -> shard2`, `APAC/US-WEST -> shard3`.
Wenn das Cluster frueher mit gehashtem Shard-Key initialisiert wurde, vor dem Bootstrap einmal `docker compose ... down -v` fuer die Mongo-Cluster-Topologie ausfuehren.

## CLI-Optionen

| Flag         | Werte                                                  | Default |
|--------------|--------------------------------------------------------|---------|
| `--test`     | `T1` `T3` `T4` `T5` `ALL`                              | `ALL`   |
| `--db`       | `postgres-single` `mongo-single` `mongo-cluster` `all` | `all`   |
| `--export`   | (Flag) — JSON-Export in `EXPORT_DIR`                   | aus     |
| `--no-seed`  | (Flag, reserviert) — kein Reseed                       | aus     |

## Tests

- **T1** Baseline (Postgres-Single vs. Mongo-Single, sequenziell)
- **T3** Sharding-Effizienz (Postgres vs. Mongo-Cluster, parallel)
- **T4** Noisy Neighbor (paralleler Background-Write vs. Foreground-Read)
- **T5** Resilienz (kontinuierlicher Traffic; ein Container wird gestoppt)

> T5 ruft `docker stop <container>` auf. Container-Namen sind in
> `benchmark/tests/t5_resilience.py` konfiguriert.

## Demos (Präsentation)

```bash
python demo/demo_atlas.py        # MongoDB Atlas: Connect, Insert (nested+array), Find
python demo/demo_sharding.py     # enableSharding, shardCollection, listShards
```

## Was dieses Projekt explizit NICHT ist

Kein Web-Backend, kein Frontend, kein ORM, keine REST-API. Reines CLI-Benchmark-Tool.
