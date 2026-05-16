from dataclasses import dataclass
from dotenv import load_dotenv
import os

load_dotenv()


@dataclass(frozen=True)
class Config:
    postgres_host: str
    postgres_port: int
    postgres_db: str
    postgres_user: str
    postgres_password: str

    mongo_single_uri: str
    mongo_single_db: str

    mongo_cluster_uri: str
    mongo_cluster_db: str

    mongo_atlas_uri: str
    mongo_atlas_db: str

    export_dir: str
    log_level: str

    @property
    def postgres_dsn(self) -> str:
        return (
            f"host={self.postgres_host} port={self.postgres_port} "
            f"dbname={self.postgres_db} user={self.postgres_user} "
            f"password={self.postgres_password}"
        )


def load_config() -> Config:
    """Liest alle Werte aus Umgebungsvariablen / .env. Wirft ValueError bei fehlenden Pflichtfeldern."""
    required = [
        "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
        "MONGO_SINGLE_URI", "MONGO_SINGLE_DB",
        "MONGO_CLUSTER_URI", "MONGO_CLUSTER_DB",
    ]
    for key in required:
        if not os.getenv(key):
            raise ValueError(f"Pflichtfeld fehlt in .env: {key}")

    return Config(
        postgres_host=os.getenv("POSTGRES_HOST"),
        postgres_port=int(os.getenv("POSTGRES_PORT", "5432")),
        postgres_db=os.getenv("POSTGRES_DB"),
        postgres_user=os.getenv("POSTGRES_USER"),
        postgres_password=os.getenv("POSTGRES_PASSWORD"),
        mongo_single_uri=os.getenv("MONGO_SINGLE_URI"),
        mongo_single_db=os.getenv("MONGO_SINGLE_DB"),
        mongo_cluster_uri=os.getenv("MONGO_CLUSTER_URI"),
        mongo_cluster_db=os.getenv("MONGO_CLUSTER_DB"),
        mongo_atlas_uri=os.getenv("MONGO_ATLAS_URI", ""),
        mongo_atlas_db=os.getenv("MONGO_ATLAS_DB", "demo_db"),
        export_dir=os.getenv("EXPORT_DIR", "./exports"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )
