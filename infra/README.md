# Infrastruktur

Docker-Compose-Dateien für die drei Topologien. Alle Container-Namen passen zu den
Defaults in `benchmark/tests/t5_resilience.py`.

## Start

```bash
docker compose -f compose/docker-compose.data-plane.postgres.yml up -d
docker compose -f compose/docker-compose.data-plane.mongo-single.yml up -d
docker compose -f compose/docker-compose.data-plane.mongo-cluster.yml up -d
```

## Cluster initialisieren

Vor dem Bootstrap-Skript müssen die Replica-Sets jedes Shards einmalig initiiert werden:

```bash
# Config-RS und Shard-RS initiieren
docker exec -it benchmark_configsvr mongosh --port 27019 --eval 'rs.initiate({_id:"cfgrs",configsvr:true,members:[{_id:0,host:"configsvr:27019"}]})'
docker exec -it benchmark_shard1    mongosh --port 27018 --eval 'rs.initiate({_id:"shard1rs",members:[{_id:0,host:"shard1:27018"}]})'
docker exec -it benchmark_shard2    mongosh --port 27018 --eval 'rs.initiate({_id:"shard2rs",members:[{_id:0,host:"shard2:27018"}]})'
docker exec -it benchmark_shard3    mongosh --port 27018 --eval 'rs.initiate({_id:"shard3rs",members:[{_id:0,host:"shard3:27018"}]})'

# Cluster bootstrappen (Shards hinzufügen, Sharding aktivieren)
docker exec -it mongos mongosh --eval "load('/scripts/bootstrap-cluster.js')"
```

Hinweis: Der Bootstrapper richtet fuer T4/T5 jetzt ein deterministisches Region-Sharding ein.
`EU-WEST` landet auf `shard1`, `US-EAST` auf `shard2`, `APAC` und `US-WEST` auf `shard3`.
Falls das Cluster vorher mit einem gehashten Shard-Key initialisiert wurde, die Cluster-Volumes erst mit `down -v` neu anlegen.

## Stop

```bash
docker compose -f compose/docker-compose.data-plane.mongo-cluster.yml down -v
docker compose -f compose/docker-compose.data-plane.mongo-single.yml  down -v
docker compose -f compose/docker-compose.data-plane.postgres.yml      down -v
```
