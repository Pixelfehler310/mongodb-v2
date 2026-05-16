"""Synthetischer Datengenerator. Reproduzierbar via fixem Seed."""
import random
import uuid
from datetime import datetime, timedelta, timezone
from faker import Faker

REGIONS = ["EU-WEST", "US-EAST", "APAC", "US-WEST"]
TAG_POOL = ["outdoor", "indoor", "critical", "warning", "ok", "battery-low", "tampered", "maintenance"]
UNITS = ["celsius", "pascal", "lux", "percent", "rpm"]
BUILDINGS = ["B1", "B2", "B3", "B4", "B5"]

SEED = 42


class DataGenerator:
    """Erzeugt reproduzierbare synthetische Testdaten für beide DB-Modelle."""

    def __init__(self, seed: int = SEED):
        self._rng = random.Random(seed)
        self._faker = Faker()
        Faker.seed(seed)

    def generate_sensors(self, n: int) -> list[dict]:
        sensors = []
        for i in range(n):
            sensors.append({
                "sensor_id": f"sensor-{i:03d}",
                "region": self._rng.choice(REGIONS),
                "building": self._rng.choice(BUILDINGS),
                "floor": self._rng.randint(0, 10),
                "lat": round(self._rng.uniform(-90.0, 90.0), 4),
                "lon": round(self._rng.uniform(-180.0, 180.0), 4),
            })
        return sensors

    def _random_timestamp(self) -> datetime:
        now = datetime.now(timezone.utc)
        delta_sec = self._rng.randint(0, 30 * 24 * 3600)
        return now - timedelta(seconds=delta_sec)

    def _random_tags(self) -> list[str]:
        k = self._rng.randint(1, 3)
        return self._rng.sample(TAG_POOL, k)

    def generate_events(self, num_sensors: int = 100, num_events: int = 10_000,
                        sensors: list[dict] | None = None) -> list[dict]:
        """Erzeugt Events im MongoDB-Dokumentformat (nested location, tags-Array)."""
        if sensors is None:
            sensors = self.generate_sensors(num_sensors)
        events = []
        for _ in range(num_events):
            s = self._rng.choice(sensors)
            events.append({
                "event_id": str(uuid.uuid4()),
                "sensor_id": s["sensor_id"],
                "region": s["region"],
                "timestamp": self._random_timestamp(),
                "value": round(self._rng.uniform(-50.0, 150.0), 3),
                "unit": self._rng.choice(UNITS),
                "tags": self._random_tags(),
                "location": {
                    "lat": s["lat"],
                    "lon": s["lon"],
                    "building": s["building"],
                    "floor": s["floor"],
                },
                "anomaly": self._rng.random() < 0.05,
            })
        return events

    def generate_events_relational(self, sensors: list[dict], num_events: int) -> list[dict]:
        """Erzeugt Events in flacher Form für Postgres. Tags als event['tags']."""
        events = []
        for _ in range(num_events):
            s = self._rng.choice(sensors)
            events.append({
                "event_id": str(uuid.uuid4()),
                "sensor_id": s["sensor_id"],
                "region": s["region"],
                "timestamp": self._random_timestamp(),
                "value": round(self._rng.uniform(-50.0, 150.0), 3),
                "unit": self._rng.choice(UNITS),
                "anomaly": self._rng.random() < 0.05,
                "tags": self._random_tags(),
            })
        return events

    def make_event_for_region(self, region: str, sensor_id: str = "sensor-000") -> dict:
        """Erzeugt ein einzelnes Event für eine bestimmte Region (für T4 Background-Load)."""
        return {
            "event_id": str(uuid.uuid4()),
            "sensor_id": sensor_id,
            "region": region,
            "timestamp": datetime.now(timezone.utc),
            "value": round(self._rng.uniform(-50.0, 150.0), 3),
            "unit": self._rng.choice(UNITS),
            "tags": self._random_tags(),
            "location": {"lat": 0.0, "lon": 0.0, "building": "B1", "floor": 0},
            "anomaly": False,
        }
