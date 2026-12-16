"""Central configuration, S3/MongoDB settings, and quality thresholds."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class PipelineConfig:
    """Immutable runtime paths, cloud settings, and quality thresholds."""

    project_root: Path = PROJECT_ROOT
    config_dir: Path = PROJECT_ROOT / "config"
    sql_dir: Path = PROJECT_ROOT / "sql"
    data_dir: Path = PROJECT_ROOT / "data"
    bronze_dir: Path = PROJECT_ROOT / "data" / "bronze"
    silver_dir: Path = PROJECT_ROOT / "data" / "silver"
    quarantine_dir: Path = PROJECT_ROOT / "data" / "quarantine"
    gold_dir: Path = PROJECT_ROOT / "data" / "gold"
    powerbi_csv_dir: Path = PROJECT_ROOT / "data" / "gold" / "powerbi_csv"
    docs_dir: Path = PROJECT_ROOT / "docs"

    # Source B: Raw Deutsche Bahn July 2025 CSV paths (overridable via .env)
    raw_actuals_csv: Path = Path(
        os.getenv(
            "RAW_ACTUALS_CSV",
            r"d:\Msc SRH\BI Sem 2\data-2025-07__3_\data-2025-07__3_.csv",
        )
    )
    raw_planned_csv: Path = Path(
        os.getenv(
            "RAW_PLANNED_CSV",
            r"d:\Msc SRH\BI Sem 2\data-2025-07__4_\data-2025-07__4_.csv",
        )
    )

    # Source C: Polyglot Lookup Tables (stored in config/ and committed to Git)
    lookup_csv: Path = PROJECT_ROOT / "config" / "train_category_lookup.csv"
    station_weather_lookup_csv: Path = (
        PROJECT_ROOT / "config" / "station_city_weather_lookup.csv"
    )

    # DuckDB Gold analytical warehouse file
    duckdb_path: Path = PROJECT_ROOT / "data" / "gold" / "db_rail_warehouse.duckdb"

    # Cloud Object Storage (Amazon S3) settings
    storage_mode: str = os.getenv("STORAGE_MODE", "local").strip().lower()
    aws_s3_bucket: str = os.getenv("AWS_S3_BUCKET", "db-rail-punctuality-lakehouse")
    aws_s3_prefix: str = os.getenv("AWS_S3_PREFIX", "db_rail_2025_07")
    aws_region: str = os.getenv("AWS_REGION", "eu-central-1")

    # MongoDB Atlas settings (Source A: Nested Weather JSON Documents)
    mongo_mode: str = os.getenv("MONGO_MODE", "local").strip().lower()
    mongodb_uri: str = os.getenv("MONGODB_URI", "")
    mongodb_db: str = os.getenv("MONGODB_DB", "db_rail_lakehouse")
    mongodb_collection: str = os.getenv("MONGODB_COLLECTION", "weather_daily_raw")

    # Domain & data-quality rules (July 2025 batch)
    batch_month: str = "2025-07"
    weather_start_date: str = "2025-07-01"
    weather_end_date: str = "2025-07-31"
    batch_start: str = "2025-07-01 00:00:00"
    batch_end: str = "2025-08-01 00:00:00"
    min_valid_delay_min: int = -60
    max_valid_delay_min: int = 360
    db_punctual_threshold_min: int = 6  # Official DB threshold: < 6 min = punctual

    def ensure_directories(self) -> None:
        """Create all lakehouse, config, SQL, and documentation directories if missing."""
        for path in (
            self.config_dir,
            self.sql_dir,
            self.bronze_dir,
            self.silver_dir,
            self.quarantine_dir,
            self.gold_dir,
            self.powerbi_csv_dir,
            self.docs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


def get_config(
    storage_mode: str | None = None,
    mongo_mode: str | None = None,
) -> PipelineConfig:
    """Return pipeline configuration with optional CLI overrides."""
    overrides: dict[str, str] = {}
    if storage_mode is not None:
        overrides["storage_mode"] = storage_mode.strip().lower()
    if mongo_mode is not None:
        overrides["mongo_mode"] = mongo_mode.strip().lower()
    cfg = PipelineConfig(**overrides)
    cfg.ensure_directories()
    return cfg
