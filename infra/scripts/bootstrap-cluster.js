// Cluster-Bootstrap: initiiert Replica-Sets, fügt Shards hinzu, aktiviert Sharding.
// Aufruf:  docker exec -it mongos mongosh --eval "load('/scripts/bootstrap-cluster.js')"
// Vor mongos-Start ggf. einmal pro Replica-Set ausführen (siehe README/HANDOVER).

print("== Bootstrapping MongoDB Cluster ==");

const namespace = "benchmark_db.events";
const configDb = db.getSiblingDB("config");

// 1) addShard für jeden Shard.
try { sh.addShard("shard1rs/shard1:27018"); } catch (e) { print("shard1: " + e); }
try { sh.addShard("shard2rs/shard2:27018"); } catch (e) { print("shard2: " + e); }
try { sh.addShard("shard3rs/shard3:27018"); } catch (e) { print("shard3: " + e); }

// 2) Sharding für die Benchmark-DB aktivieren.
try { sh.enableSharding("benchmark_db"); } catch (e) { print("enableSharding: " + e); }

// 3) Events-Collection mit deterministischem Region-Shard-Key anlegen.
db = db.getSiblingDB("benchmark_db");
try { db.events.createIndex({ event_id: 1 }); } catch (e) { print("idx event_id: " + e); }
try { db.events.createIndex({ region: 1, timestamp: 1 }); } catch (e) { print("idx region_ts: " + e); }

const existingCollection = configDb.collections.findOne({ _id: namespace });
if (existingCollection && tojson(existingCollection.key) !== tojson({ region: 1 })) {
  print("WARNUNG: benchmark_db.events ist bereits mit einem inkompatiblen Shard-Key angelegt.");
  print("Fuer T4/T5 bitte Cluster mit frischen Volumes neu erstellen und Bootstrap erneut ausfuehren.");
  print("Aktueller Key: " + tojson(existingCollection.key));
} else {
  try {
    sh.shardCollection(namespace, { region: 1 });
  } catch (e) {
    print("shardCollection: " + e);
  }

  const zoneConfig = [
    { shard: "shard1rs", zone: "EU-WEST", min: { region: "EU-WEST" }, max: { region: "US-EAST" } },
    { shard: "shard2rs", zone: "US-EAST", min: { region: "US-EAST" }, max: { region: "US-WEST" } },
    { shard: "shard3rs", zone: "REST", min: { region: "APAC" }, max: { region: "EU-WEST" } },
    { shard: "shard3rs", zone: "REST", min: { region: "US-WEST" }, max: { region: "US-WEST~" } },
  ];

  for (const cfg of zoneConfig) {
    try {
      sh.addShardToZone(cfg.shard, cfg.zone);
    } catch (e) {
      print(`addShardToZone ${cfg.shard}/${cfg.zone}: ${e}`);
    }
    try {
      sh.updateZoneKeyRange(namespace, cfg.min, cfg.max, cfg.zone);
    } catch (e) {
      print(`updateZoneKeyRange ${cfg.zone}: ${e}`);
    }
  }
}

printjson(sh.status());
print("== Done ==");
