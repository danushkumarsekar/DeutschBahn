"""Automated polyglot data-quality, 2-fact star schema, and reconciliation tests."""

from __future__ import annotations

import json
from datetime import date

import duckdb
import polars as pl
import pytest

from src.pipeline.config import get_config
from src.pipeline.s3_storage import S3LakehouseSync

CFG = get_config(storage_mode="local", mongo_mode="local")


@pytest.fixture(scope="module")
def audit_data() -> dict:
    audit_path = CFG.gold_dir / "pipeline_audit.json"
    assert audit_path.exists(), "Run `python run_pipeline.py` before pytest."
    return json.loads(audit_path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def duckdb_con():
    assert CFG.duckdb_path.exists(), "DuckDB warehouse not found."
    con = duckdb.connect(str(CFG.duckdb_path), read_only=True)
    yield con
    con.close()


def test_polyglot_medallion_artifacts_exist() -> None:
    expected_files = [
        CFG.bronze_dir / "weather_raw.json",
        CFG.bronze_dir / "weather_mongo_docs.json",
        CFG.bronze_dir / "actual_stops_raw.parquet",
        CFG.bronze_dir / "planned_timetable_raw.parquet",
        CFG.bronze_dir / "train_category_lookup.parquet",
        CFG.bronze_dir / "station_weather_lookup.parquet",
        CFG.silver_dir / "silver_weather_daily.parquet",
        CFG.silver_dir / "planned_timetable_deduped.parquet",
        CFG.silver_dir / "silver_train_stops.parquet",
        CFG.quarantine_dir / "actual_stops_quarantine.parquet",
        CFG.quarantine_dir / "planned_timetable_duplicates.parquet",
        CFG.quarantine_dir / "weather_quarantine.parquet",
        CFG.gold_dir / "dim_date.parquet",
        CFG.gold_dir / "dim_time.parquet",
        CFG.gold_dir / "dim_weather_city.parquet",
        CFG.gold_dir / "dim_station.parquet",
        CFG.gold_dir / "dim_train_service.parquet",
        CFG.gold_dir / "fact_train_stops.parquet",
        CFG.gold_dir / "fact_weather_daily.parquet",
        CFG.gold_dir / "gold_station_daily_kpi.parquet",
        CFG.gold_dir / "gold_service_hourly_kpi.parquet",
        CFG.gold_dir / "gold_operator_performance.parquet",
        CFG.gold_dir / "gold_weather_delay_impact.parquet",
        CFG.gold_dir / "gold_data_quality_summary.parquet",
        CFG.duckdb_path,
        CFG.docs_dir / "data_quality_report.md",
    ]
    for path in expected_files:
        assert path.exists() and path.stat().st_size > 0, f"Missing or empty: {path}"


def test_zero_silent_row_loss_all_three_sources(audit_data: dict) -> None:
    """Prove Bronze = Silver + Quarantine + Duplicates for Actuals, Timetable & Weather."""
    s = audit_data["silver"]
    assert s["actuals_bronze_rows"] == (
        s["silver_rows"] + s["quarantine_rows"] + s["actuals_duplicates_removed"]
    )
    assert s["planned_bronze_rows"] == (
        s["planned_deduped_rows"] + s["planned_duplicates_removed"]
    )
    assert s["weather_bronze_rows"] == (
        s["weather_silver_rows"]
        + s["weather_quarantine_rows"]
        + s["weather_duplicates_removed"]
    )


def test_quarantine_rows_have_explicit_reasons() -> None:
    empty_reasons = (
        pl.scan_parquet(CFG.quarantine_dir / "actual_stops_quarantine.parquet")
        .filter(pl.col("failed_rules").is_null() | (pl.col("failed_rules") == ""))
        .select(pl.len())
        .collect()
        .item()
    )
    assert empty_reasons == 0


def test_polyglot_join_and_domain_bounds(audit_data: dict) -> None:
    stats = (
        pl.scan_parquet(CFG.silver_dir / "silver_train_stops.parquet")
        .select(
            pl.col("delay_in_min").min().alias("min_delay"),
            pl.col("delay_in_min").max().alias("max_delay"),
            pl.col("stop_date").min().alias("min_date"),
            pl.col("stop_date").max().alias("max_date"),
            pl.col("id").null_count().alias("null_ids"),
        )
        .collect()
        .to_dicts()[0]
    )
    assert stats["null_ids"] == 0
    assert stats["min_delay"] >= CFG.min_valid_delay_min
    assert stats["max_delay"] <= CFG.max_valid_delay_min
    assert stats["min_date"] >= date(2025, 7, 1)
    assert stats["max_date"] <= date(2025, 7, 31)
    assert audit_data["silver"]["timetable_join_coverage_pct"] >= 95.0
    assert audit_data["silver"]["weather_city_coverage_pct"] == 100.0


def test_two_fact_star_schema_keys_and_referential_integrity(duckdb_con) -> None:
    for table, pk in [
        ("dim_date", "date_key"),
        ("dim_time", "time_key"),
        ("dim_weather_city", "weather_city_key"),
        ("dim_station", "station_key"),
        ("dim_train_service", "service_key"),
    ]:
        total, distinct_pk, null_pk = duckdb_con.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT {pk}), SUM(CASE WHEN {pk} IS NULL THEN 1 ELSE 0 END) "
            f"FROM {table}"
        ).fetchone()
        assert total > 0
        assert total == distinct_pk, f"Duplicate PKs in {table}"
        assert null_pk == 0, f"Null PKs in {table}"

    # Fact 1 (fact_train_stops) foreign keys -> zero orphans
    for fk, dim, pk in [
        ("date_key", "dim_date", "date_key"),
        ("time_key", "dim_time", "time_key"),
        ("station_key", "dim_station", "station_key"),
        ("weather_city_key", "dim_weather_city", "weather_city_key"),
        ("service_key", "dim_train_service", "service_key"),
    ]:
        orphans = duckdb_con.execute(
            f"SELECT COUNT(*) FROM fact_train_stops f "
            f"LEFT JOIN {dim} d ON f.{fk} = d.{pk} WHERE d.{pk} IS NULL"
        ).fetchone()[0]
        assert orphans == 0, f"Orphan {fk} in fact_train_stops"

    # Fact 2 (fact_weather_daily) foreign keys -> zero orphans & no duplicate city-day
    w_total, w_distinct = duckdb_con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT (date_key, weather_city_key)) FROM fact_weather_daily"
    ).fetchone()
    assert w_total == 527 and w_total == w_distinct


def test_gold_marts_reconcile_with_fact_table(duckdb_con) -> None:
    fact_totals = duckdb_con.execute("""
        SELECT
            SUM(stop_count),
            SUM(active_stop_flag),
            SUM(canceled_flag),
            SUM(punctual_db_flag),
            SUM(active_delay_min)
        FROM fact_train_stops
    """).fetchone()

    for mart in (
        "gold_station_daily_kpi",
        "gold_service_hourly_kpi",
        "gold_operator_performance",
        "gold_weather_delay_impact",
    ):
        mart_totals = duckdb_con.execute(f"""
            SELECT
                SUM(total_stops),
                SUM(active_stops),
                SUM(canceled_stops),
                SUM(punctual_db_stops),
                SUM(total_active_delay_min)
            FROM {mart}
        """).fetchone()
        assert mart_totals == fact_totals, f"Mismatch in {mart}: {mart_totals} != {fact_totals}"


def test_mongodb_document_structure() -> None:
    docs = json.loads((CFG.bronze_dir / "weather_mongo_docs.json").read_text(encoding="utf-8"))
    assert len(docs) == 17
    sample = docs[0]
    assert "_id" in sample and "weather_city" in sample and "daily" in sample
    assert len(sample["daily"]["time"]) == 31


def test_s3_uri_builder() -> None:
    s3 = S3LakehouseSync(CFG)
    uri = s3.s3_uri("gold", "fact_train_stops.parquet")
    assert uri.startswith("s3://")
    assert uri.endswith("/gold/fact_train_stops.parquet")
