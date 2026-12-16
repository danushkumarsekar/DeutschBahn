"""Tier 1: Bronze Layer Ingestion (Raw CSV -> Immutable Read-Only Parquet + Optional S3)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import polars as pl

from src.pipeline.config import PipelineConfig
from src.pipeline.s3_storage import S3LakehouseSync

# Keep identifier/code columns as String in Bronze so leading zeros (e.g. EVA "08098549")
# and mixed line labels ("RE3", "1", "S6") are preserved losslessly.
ACTUALS_SCHEMA_OVERRIDES: dict[str, pl.DataType] = {
    "station_name": pl.String,
    "xml_station_name": pl.String,
    "eva": pl.String,
    "train_number": pl.String,
    "line_number": pl.String,
    "final_destination_station": pl.String,
    "delay_in_min": pl.Int64,
    "time": pl.String,
    "arrival_is_canceled": pl.Boolean,
    "departure_is_canceled": pl.Boolean,
    "train_type": pl.String,
    "is_additional_stop": pl.Boolean,
    "is_replacement_train": pl.Boolean,
    "replaced_train_type": pl.String,
    "replaced_train_number": pl.String,
    "has_plan_record": pl.Boolean,
    "train_line_ride_id": pl.String,
    "train_line_station_num": pl.Int64,
    "arrival_planned_time": pl.String,
    "arrival_change_time": pl.String,
    "departure_planned_time": pl.String,
    "departure_change_time": pl.String,
    "id": pl.String,
}

PLANNED_SCHEMA_OVERRIDES: dict[str, pl.DataType] = {
    "id": pl.String,
    "eva": pl.String,
    "station_name": pl.String,
    "xml_station_name": pl.String,
    "snapshot_timestamp": pl.String,
    "train_type": pl.String,
    "train_number": pl.String,
    "train_label_type": pl.String,
    "train_owner": pl.String,
    "train_filter_flags": pl.String,
    "arrival_planned_time": pl.String,
    "arrival_planned_path": pl.String,
    "arrival_planned_platform": pl.String,
    "arrival_planned_status": pl.String,
    "arrival_line_number": pl.String,
    "arrival_planned_distant_endpoint": pl.String,
    "arrival_transition": pl.String,
    "arrival_wings": pl.String,
    "departure_planned_time": pl.String,
    "departure_planned_path": pl.String,
    "departure_planned_platform": pl.String,
    "departure_planned_status": pl.String,
    "departure_line_number": pl.String,
    "departure_planned_distant_endpoint": pl.String,
    "departure_transition": pl.String,
    "departure_wings": pl.String,
}


def _ingest_csv_to_parquet(
    source_csv: Path,
    target_parquet: Path,
    schema_overrides: dict[str, pl.DataType] | None,
    ingested_at: str,
) -> dict[str, Any]:
    if not source_csv.exists():
        raise FileNotFoundError(f"Source CSV not found: {source_csv}")

    lf = (
        pl.scan_csv(
            source_csv,
            schema_overrides=schema_overrides,
            null_values=["", "NULL", "null"],
            infer_schema_length=10000,
        )
        .with_columns(
            pl.lit(ingested_at).alias("_ingested_at_utc"),
            pl.lit(source_csv.name).alias("_source_file"),
        )
    )
    lf.sink_parquet(target_parquet, compression="zstd", compression_level=3)

    rows = pl.scan_parquet(target_parquet).select(pl.len()).collect().item()
    raw_mb = source_csv.stat().st_size / 1e6
    pq_mb = target_parquet.stat().st_size / 1e6
    ratio = raw_mb / pq_mb if pq_mb > 0 else 0.0

    print(
        f"  [Bronze] {source_csv.name} ({raw_mb:.1f} MB) -> "
        f"{target_parquet.name} ({pq_mb:.1f} MB, {ratio:.1f}x smaller) | {rows:,} rows"
    )
    return {
        "source_file": source_csv.name,
        "target_file": target_parquet.name,
        "rows": rows,
        "raw_mb": round(raw_mb, 2),
        "parquet_mb": round(pq_mb, 2),
        "compression_ratio": round(ratio, 2),
    }


def run_bronze_ingestion(cfg: PipelineConfig) -> dict[str, Any]:
    """Ingest raw CSV sources into immutable Bronze Parquet snapshots."""
    print("\n=== TIER 1: BRONZE INGESTION (Polars Lazy -> ZSTD Parquet) ===")
    ingested_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    actuals_meta = _ingest_csv_to_parquet(
        cfg.raw_actuals_csv,
        cfg.bronze_dir / "actual_stops_raw.parquet",
        ACTUALS_SCHEMA_OVERRIDES,
        ingested_at,
    )
    planned_meta = _ingest_csv_to_parquet(
        cfg.raw_planned_csv,
        cfg.bronze_dir / "planned_timetable_raw.parquet",
        PLANNED_SCHEMA_OVERRIDES,
        ingested_at,
    )
    lookup_meta = _ingest_csv_to_parquet(
        cfg.lookup_csv,
        cfg.bronze_dir / "train_category_lookup.parquet",
        None,
        ingested_at,
    )
    station_weather_meta = _ingest_csv_to_parquet(
        cfg.station_weather_lookup_csv,
        cfg.bronze_dir / "station_weather_lookup.parquet",
        None,
        ingested_at,
    )

    s3_uris: list[str] = []
    if cfg.storage_mode == "s3":
        s3 = S3LakehouseSync(cfg)
        s3_uris = s3.sync_layer(cfg.bronze_dir, "bronze", suffixes=(".parquet", ".json"))

    return {
        "ingested_at_utc": ingested_at,
        "actuals": actuals_meta,
        "planned": planned_meta,
        "lookup": lookup_meta,
        "station_weather_lookup": station_weather_meta,
        "s3_uris": s3_uris,
    }
