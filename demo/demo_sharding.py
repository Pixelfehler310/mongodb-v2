"""Demo: Sharding-Konfiguration einer Collection.

Verbindet sich mit MONGO_CLUSTER_URI (mongos) oder fällt auf MONGO_SINGLE_URI zurück.
Zeigt enableSharding, shardCollection und listShards/collStats.
"""
import os
from dotenv import load_dotenv
from pymongo import MongoClient, ASCENDING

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
except Exception as e:
    print(f"enableSharding: {e}")

# 2) Collection mit explizitem Shard-Key versehen.
#    Hashed Sharding auf 'region' verteilt Events gleichmäßig über alle Shards.
db["events"].create_index([("event_id", ASCENDING)], unique=True)
db["events"].create_index([("region", "hashed")])
try:
    admin.command("shardCollection", f"{db_name}.events", key={"region": "hashed"})
    print("shardCollection OK -> events / shardKey={region: hashed}")
except Exception as e:
    print(f"shardCollection: {e}")

# 3) Aktuellen Shard-Status anzeigen.
try:
    shards = admin.command("listShards")
    print("Shards:", [s["_id"] for s in shards.get("shards", [])])
    stats = db.command("collStats", "events")
    print("Collection 'events' sharded:", stats.get("sharded", False))
except Exception as e:
    print(f"Status: {e}")

client.close()
