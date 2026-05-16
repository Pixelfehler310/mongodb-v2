"""Demo: Sharding-Konfiguration einer Collection.

Verbindet sich mit MONGO_CLUSTER_URI (mongos) oder fällt auf MONGO_SINGLE_URI zurück.
Zeigt deterministisches Region-Sharding inklusive Zone-Mapping.
"""
import os
from dotenv import load_dotenv
from pymongo import MongoClient, ASCENDING
from pymongo.errors import PyMongoError

load_dotenv()

uri = os.getenv("MONGO_CLUSTER_URI") or os.getenv("MONGO_SINGLE_URI")
db_name = os.getenv("MONGO_CLUSTER_DB", "benchmark_db")
if not uri:
    raise SystemExit("Weder MONGO_CLUSTER_URI noch MONGO_SINGLE_URI gesetzt (.env).")

client = MongoClient(uri, serverSelectionTimeoutMS=5000)
admin = client.admin
db = client[db_name]

# 1) Sharding für die Datenbank aktivieren (idempotent — Fehler ignorieren, wenn bereits aktiv).
try:
    admin.command("enableSharding", db_name)
    print(f"enableSharding OK für {db_name}")
except PyMongoError as e:
    print(f"enableSharding: {e}")

# 2) Collection mit explizitem Region-Shard-Key versehen.
#    T4/T5 brauchen eine feste Region-zu-Shard-Zuordnung statt Hashed Sharding.
db["events"].create_index([("event_id", ASCENDING)])
db["events"].create_index([("region", ASCENDING), ("timestamp", ASCENDING)])
try:
    admin.command("shardCollection", f"{db_name}.events", key={"region": 1})
    print("shardCollection OK -> events / shardKey={region: 1}")
except PyMongoError as e:
    print(f"shardCollection: {e}")

for shard_id, zone in [("shard1rs", "EU-WEST"), ("shard2rs", "US-EAST"), ("shard3rs", "REST")]:
    try:
        admin.command({"addShardToZone": shard_id, "zone": zone})
        print(f"Zone OK -> {shard_id} / {zone}")
    except PyMongoError as e:
        print(f"addShardToZone {shard_id}/{zone}: {e}")

for min_key, max_key, zone in [
    ({"region": "EU-WEST"}, {"region": "US-EAST"}, "EU-WEST"),
    ({"region": "US-EAST"}, {"region": "US-WEST"}, "US-EAST"),
    ({"region": "APAC"}, {"region": "EU-WEST"}, "REST"),
    ({"region": "US-WEST"}, {"region": "US-WEST~"}, "REST"),
]:
    try:
        admin.command({
            "updateZoneKeyRange": f"{db_name}.events",
            "min": min_key,
            "max": max_key,
            "zone": zone,
        })
        print(f"Zone-Range OK -> {zone} / {min_key} .. {max_key}")
    except PyMongoError as e:
        print(f"updateZoneKeyRange {zone}: {e}")

# 3) Aktuellen Shard-Status anzeigen.
try:
    shards = admin.command("listShards")
    print("Shards:", [s["_id"] for s in shards.get("shards", [])])
    stats = db.command("collStats", "events")
    print("Collection 'events' sharded:", stats.get("sharded", False))
except PyMongoError as e:
    print(f"Status: {e}")

client.close()
