// Cluster-Bootstrap: initiiert Replica-Sets, fügt Shards hinzu, aktiviert Sharding.
// Aufruf:  docker exec -it mongos mongosh --eval "load('/scripts/bootstrap-cluster.js')"
// Vor mongos-Start ggf. einmal pro Replica-Set ausführen (siehe README/HANDOVER).

print("== Bootstrapping MongoDB Cluster ==");

// 1) addShard für jeden Shard.
try { sh.addShard("shard1rs/shard1:27018"); } catch (e) { print("shard1: " + e); }
try { sh.addShard("shard2rs/shard2:27018"); } catch (e) { print("shard2: " + e); }
try { sh.addShard("shard3rs/shard3:27018"); } catch (e) { print("shard3: " + e); }

// 2) Sharding für die Benchmark-DB aktivieren.
try { sh.enableSharding("benchmark_db"); } catch (e) { print("enableSharding: " + e); }

// 3) Events-Collection mit hashed shard key auf 'region' sharden.
db = db.getSiblingDB("benchmark_db");
try { db.events.createIndex({ event_id: 1 }, { unique: true }); } catch (e) { print("idx event_id: " + e); }
try { db.events.createIndex({ region: "hashed" }); } catch (e) { print("idx region hashed: " + e); }
try {
  sh.shardCollection("benchmark_db.events", { region: "hashed" });
} catch (e) { print("shardCollection: " + e); }

printjson(sh.status());
print("== Done ==");
