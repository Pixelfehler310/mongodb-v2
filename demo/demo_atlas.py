"""Demo: MongoDB Atlas — Connect, Insert (nested + array), Find. Kein OOP."""
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

uri = os.getenv("MONGO_ATLAS_URI")
db_name = os.getenv("MONGO_ATLAS_DB", "demo_db")
if not uri or "REPLACE_ME" in uri:
    raise SystemExit("MONGO_ATLAS_URI fehlt oder ist Platzhalter (.env anpassen).")

# In SQL bräuchten wir hier eine Schema-Migration. In MongoDB nicht —
# Collections entstehen bei erstem Insert ohne vorab definiertes Schema.
client = MongoClient(uri, serverSelectionTimeoutMS=5000)
collection = client[db_name]["sensor_events"]

# In SQL bräuchten wir mind. 3 Tabellen (sensors, events, event_tags) plus JOINs.
# In MongoDB: ein einziges Dokument mit nested dict (location) und Array (tags).
doc = {
    "event_id": "demo-001",
    "sensor_id": "sensor-042",
    "region": "EU-WEST",
    "timestamp": datetime.now(timezone.utc),
    "value": 23.7,
    "unit": "celsius",
    "tags": ["outdoor", "critical", "battery-low"],
    "location": {"lat": 48.137, "lon": 11.576, "building": "B3", "floor": 2},
}
collection.insert_one(doc)

# Filter auf Array-Inhalt — in SQL wäre dafür eine JOIN-Tabelle und EXISTS-Subquery nötig.
found = collection.find_one({"tags": "critical"})
print("Gefunden:", found)

client.close()
