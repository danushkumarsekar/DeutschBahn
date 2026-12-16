"""Tier 2A: Polars Quality Gate, MongoDB Weather Cleaning, Deduplication & Polyglot Join."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import polars as pl

from src.pipeline.config import PipelineConfig
from src.pipeline.mongo_storage import WeatherMongoStore
from src.pipeline.s3_storage import S3LakehouseSync

MALFORMED_TRAIN_TYPES = ["-", "305", "32.5", "T4U"]


def _parse_iso_dt(col_name: str) -> pl.Expr:
    return pl.col(col_name).str.to_datetime(format="%Y-%m-%d %H:%M:%S", strict=False)


def _count_path_stops(col_name: str) -> pl.Expr:
    return (
        pl.when(pl.col(col_name).is_null() | (pl.col(col_name) == ""))
        .then(pl.lit(0, dtype=pl.Int32))
        .otherwise(pl.col(col_name).str.count_matches(r"\|").cast(pl.Int32) + 1)
    )


def _build_silver_weather(cfg: PipelineConfig) -> dict[str, Any]:
    """Read nested Weather JSON docs from MongoDB store, flatten, validate & split Quarantine."""
    docs = WeatherMongoStore(cfg).read_documents()

    flat_rows: list[dict[str, Any]] = []
    for doc in docs:
        city = doc.get("weather_city")
        lat = doc.get("requested_latitude")
        lon = doc.get("requested_longitude")
        daily = doc.get("daily", {})
        dates = daily.get("time", [])
        wcodes = daily.get("weather_code", [None] * len(dates))
        tmax = daily.get("temperature_2m_max", [None] * len(dates))
        tmin = daily.get("temperature_2m_min", [None] * len(dates))
        precip = daily.get("precipitation_sum", [None] * len(dates))
        rain = daily.get("rain_sum", [None] * len(dates))
        wind = daily.get("wind_speed_10m_max", [None] * len(dates))

        for i, d_str in enumerate(dates):
            flat_rows.append(
                {
                    "weather_city": city,
                    "weather_date_str": d_str,
                    "latitude": float(lat) if lat is not None else None,
                    "longitude": float(lon) if lon is not None else None,
                    "weather_code": int(wcodes[i]) if wcodes[i] is not None else None,
                    "temp_max_c": float(tmax[i]) if tmax[i] is not None else None,
                    "temp_min_c": float(tmin[i]) if tmin[i] is not None else None,
                    "precipitation_mm": float(precip[i]) if precip[i] is not None else None,
                    "rain_mm": float(rain[i]) if rain[i] is not None else None,
                    "wind_max_kmh": float(wind[i]) if wind[i] is not None else None,
                }
            )

    raw_df = pl.DataFrame(flat_rows)
    weather_bronze_rows = raw_df.height

    deduped = raw_df.unique(subset=["weather_city", "weather_date_str"], keep="last")
    weather_dupes = weather_bronze_rows - deduped.height

    validated = (
        deduped.with_columns(
            pl.col("weather_date_str")
            .str.to_date(format="%Y-%m-%d", strict=False)
            .alias("weather_date")
        )
        .with_columns(
            (pl.col("weather_city").is_not_null() & (pl.col("weather_city").str.len_chars() > 0))
            .fill_null(False)
            .alias("_ok_city"),
            (
                (pl.col("weather_date") >= pl.lit(date(2025, 7, 1)))
                & (pl.col("weather_date") <= pl.lit(date(2025, 7, 31)))
            )
            .fill_null(False)
            .alias("_ok_date"),
            (pl.col("precipitation_mm") >= 0.0).fill_null(False).alias("_ok_precip"),
            (
                (pl.col("temp_max_c") >= -20.0)
                & (pl.col("temp_max_c") <= 50.0)
                & (pl.col("temp_min_c") >= -30.0)
                & (pl.col("temp_min_c") <= 45.0)
            )
            .fill_null(False)
            .alias("_ok_temp"),
        )
        .with_columns(
            pl.concat_list(
                [
                    pl.when(~pl.col("_ok_city")).then(pl.lit("weather_city_not_null")),
                    pl.when(~pl.col("_ok_date")).then(pl.lit("weather_date_in_july_2025")),
                    pl.when(~pl.col("_ok_precip")).then(pl.lit("precip_non_negative")),
                    pl.when(~pl.col("_ok_temp")).then(pl.lit("temp_within_bounds")),
                ]
            )
            .list.drop_nulls()
            .list.join("|")
            .alias("failed_rules")
        )
    )

    ok_cols = ["_ok_city", "_ok_date", "_ok_precip", "_ok_temp"]
    weather_q_path = cfg.quarantine_dir / "weather_quarantine.parquet"
    weather_q_df = validated.filter(pl.col("failed_rules") != "").drop(ok_cols)
    weather_q_df.write_parquet(weather_q_path, compression="zstd")

    weather_silver_path = cfg.silver_dir / "silver_weather_daily.parquet"
    weather_s_df = (
        validated.filter(pl.col("failed_rules") == "")
        .drop(ok_cols + ["failed_rules", "weather_date_str"])
        .with_columns(
            (pl.col("precipitation_mm") >= 1.0).alias("is_rainy_day"),
            (pl.col("precipitation_mm") >= 5.0).alias("is_heavy_rain_day"),
            (pl.col("wind_max_kmh") >= 35.0).alias("is_windy_day"),
            pl.when(pl.col("precipitation_mm") < 1.0)
            .then(pl.lit("Dry (<1mm)"))
            .when(pl.col("precipitation_mm") < 5.0)
            .then(pl.lit("Light Rain (1-5mm)"))
            .otherwise(pl.lit("Heavy Rain (>=5mm)"))
            .alias("weather_condition"),
        )
        .sort(["weather_city", "weather_date"])
    )
    weather_s_df.write_parquet(weather_silver_path, compression="zstd")

    assert weather_bronze_rows == weather_s_df.height + weather_q_df.height + weather_dupes
    print(
        f"  [Weather]   MongoDB Bronze: {weather_bronze_rows:,} -> "
        f"Silver: {weather_s_df.height:,} | Quarantine: {weather_q_df.height:,} | "
        f"Dupes: {weather_dupes:,}"
    )

    return {
        "weather_bronze_rows": weather_bronze_rows,
        "weather_silver_rows": weather_s_df.height,
        "weather_quarantine_rows": weather_q_df.height,
        "weather_duplicates_removed": weather_dupes,
        "weather_reconciliation_passed": (
            weather_bronze_rows == weather_s_df.height + weather_q_df.height + weather_dupes
        ),
    }


def run_silver_and_quarantine(cfg: PipelineConfig) -> dict[str, Any]:
    """Validate Bronze actuals + MongoDB weather, dedupe timetables, split Quarantine vs Silver."""
    print("\n=== TIER 2A: QUALITY GATE -> SILVER & QUARANTINE (Polars + MongoDB) ===")

    actuals_bronze_path = cfg.bronze_dir / "actual_stops_raw.parquet"
    planned_bronze_path = cfg.bronze_dir / "planned_timetable_raw.parquet"
    lookup_bronze_path = cfg.bronze_dir / "train_category_lookup.parquet"
    station_weather_lookup_path = cfg.bronze_dir / "station_weather_lookup.parquet"

    # ------------------------------------------------------------------
    # 0. Clean & Validate Weather JSON from MongoDB (Source A)
    # ------------------------------------------------------------------
    weather_audit = _build_silver_weather(cfg)

    # ------------------------------------------------------------------
    # 1. Deduplicate Planned Timetable (keep latest snapshot_timestamp per id)
    # ------------------------------------------------------------------
    planned_raw = pl.scan_parquet(planned_bronze_path)
    planned_bronze_rows = planned_raw.select(pl.len()).collect().item()

    planned_ranked = (
        planned_raw.with_columns(
            _parse_iso_dt("snapshot_timestamp").alias("snapshot_ts"),
            _count_path_stops("arrival_planned_path").alias("arrival_route_stops"),
            _count_path_stops("departure_planned_path").alias("departure_route_stops"),
        )
        .sort(["id", "snapshot_ts"], descending=[False, True], nulls_last=True)
        .with_columns(pl.col("id").cum_count().over("id").alias("_dup_rank"))
    )

    planned_dupes_path = cfg.quarantine_dir / "planned_timetable_duplicates.parquet"
    (
        planned_ranked.filter(pl.col("_dup_rank") > 1)
        .select(
            "id",
            "eva",
            "station_name",
            "snapshot_timestamp",
            "train_type",
            "train_owner",
            pl.lit("duplicate_timetable_snapshot_id").alias("failed_rules"),
        )
        .sink_parquet(planned_dupes_path, compression="zstd")
    )
    planned_dupes_rows = pl.scan_parquet(planned_dupes_path).select(pl.len()).collect().item()

    planned_silver_path = cfg.silver_dir / "planned_timetable_deduped.parquet"
    (
        planned_ranked.filter(pl.col("_dup_rank") == 1)
        .select(
            "id",
            "snapshot_ts",
            pl.col("train_owner").fill_null("UNKNOWN").alias("operator_code"),
            pl.col("train_filter_flags").fill_null("UNKNOWN").alias("train_filter_flags"),
            pl.col("arrival_planned_platform").alias("arrival_planned_platform"),
            pl.col("departure_planned_platform").alias("departure_planned_platform"),
            pl.col("arrival_planned_status").alias("arrival_planned_status"),
            pl.col("departure_planned_status").alias("departure_planned_status"),
            "arrival_route_stops",
            "departure_route_stops",
        )
        .sink_parquet(planned_silver_path, compression="zstd")
    )
    planned_deduped_rows = pl.scan_parquet(planned_silver_path).select(pl.len()).collect().item()

    assert planned_bronze_rows == planned_deduped_rows + planned_dupes_rows
    print(
        f"  [Timetable] Bronze: {planned_bronze_rows:,} -> "
        f"Deduped: {planned_deduped_rows:,} | Duplicates Quarantined: {planned_dupes_rows:,}"
    )

    # ------------------------------------------------------------------
    # 2. Deduplicate & Validate Actual Stops (6 Explicit DQ Rules)
    # ------------------------------------------------------------------
    batch_start_dt = datetime.strptime(cfg.batch_start, "%Y-%m-%d %H:%M:%S")
    batch_end_dt = datetime.strptime(cfg.batch_end, "%Y-%m-%d %H:%M:%S")

    actuals_raw = pl.scan_parquet(actuals_bronze_path)
    actuals_bronze_rows = actuals_raw.select(pl.len()).collect().item()

    actuals_dedup_check = actuals_raw.with_columns(
        pl.col("id").cum_count().over("id").alias("_id_rank")
    )
    actuals_dupes_rows = (
        actuals_dedup_check.filter(pl.col("_id_rank") > 1)
        .select(pl.len())
        .collect()
        .item()
    )

    validated = (
        actuals_dedup_check.filter(pl.col("_id_rank") == 1)
        .drop("_id_rank")
        .with_columns(
            _parse_iso_dt("time").alias("stop_timestamp"),
            _parse_iso_dt("arrival_planned_time").alias("arrival_planned_ts"),
            _parse_iso_dt("arrival_change_time").alias("arrival_change_ts"),
            _parse_iso_dt("departure_planned_time").alias("departure_planned_ts"),
            _parse_iso_dt("departure_change_time").alias("departure_change_ts"),
        )
        .with_columns(
            (pl.col("id").is_not_null() & (pl.col("id").str.len_chars() > 0))
            .fill_null(False)
            .alias("_ok_id_not_null"),
            (
                pl.col("station_name").is_not_null()
                & (pl.col("station_name").str.len_chars() > 0)
                & pl.col("eva").is_not_null()
                & (pl.col("eva").str.len_chars() > 0)
            )
            .fill_null(False)
            .alias("_ok_station_eva"),
            (
                (pl.col("stop_timestamp") >= pl.lit(batch_start_dt))
                & (pl.col("stop_timestamp") < pl.lit(batch_end_dt))
            )
            .fill_null(False)
            .alias("_ok_in_batch_month"),
            (
                pl.col("train_type").is_not_null()
                & (~pl.col("train_type").is_in(MALFORMED_TRAIN_TYPES))
            )
            .fill_null(False)
            .alias("_ok_train_type_valid"),
            pl.col("delay_in_min").is_not_null().alias("_ok_delay_not_null"),
            (
                (pl.col("delay_in_min") >= cfg.min_valid_delay_min)
                & (pl.col("delay_in_min") <= cfg.max_valid_delay_min)
            )
            .fill_null(False)
            .alias("_ok_delay_within_bounds"),
        )
        .with_columns(
            pl.concat_list(
                [
                    pl.when(~pl.col("_ok_id_not_null")).then(pl.lit("id_not_null")),
                    pl.when(~pl.col("_ok_station_eva")).then(pl.lit("station_eva_valid")),
                    pl.when(~pl.col("_ok_in_batch_month")).then(pl.lit("in_batch_month")),
                    pl.when(~pl.col("_ok_train_type_valid")).then(pl.lit("train_type_valid")),
                    pl.when(~pl.col("_ok_delay_not_null")).then(pl.lit("delay_not_null")),
                    pl.when(
                        pl.col("_ok_delay_not_null") & (~pl.col("_ok_delay_within_bounds"))
                    ).then(pl.lit("delay_within_bounds")),
                ]
            )
            .list.drop_nulls()
            .list.join("|")
            .alias("failed_rules")
        )
    )

    quarantine_actuals_path = cfg.quarantine_dir / "actual_stops_quarantine.parquet"
    ok_cols = [
        "_ok_id_not_null",
        "_ok_station_eva",
        "_ok_in_batch_month",
        "_ok_train_type_valid",
        "_ok_delay_not_null",
        "_ok_delay_within_bounds",
    ]
    (
        validated.filter(pl.col("failed_rules") != "")
        .drop(ok_cols)
        .sink_parquet(quarantine_actuals_path, compression="zstd")
    )

    quarantine_df = pl.scan_parquet(quarantine_actuals_path)
    quarantine_rows = quarantine_df.select(pl.len()).collect().item()
    rule_breakdown_df = (
        quarantine_df.select(pl.col("failed_rules").str.split("|").alias("rule"))
        .explode("rule")
        .group_by("rule")
        .len()
        .sort("len", descending=True)
        .collect()
    )
    rule_breakdown = {row[0]: int(row[1]) for row in rule_breakdown_df.iter_rows()}

    # ------------------------------------------------------------------
    # 3. Polyglot Join: Clean Actuals + Timetable + Category Lookup + Station-Weather Lookup
    # ------------------------------------------------------------------
    planned_silver = pl.scan_parquet(planned_silver_path)
    lookup_silver = pl.scan_parquet(lookup_bronze_path).select(
        "train_type",
        "service_category",
        "operator_group",
    )
    station_weather_lookup = pl.scan_parquet(station_weather_lookup_path).select(
        "station_name",
        "weather_city",
        "state",
        "latitude",
        "longitude",
    )

    silver_stops_path = cfg.silver_dir / "silver_train_stops.parquet"
    (
        validated.filter(pl.col("failed_rules") == "")
        .drop(ok_cols + ["failed_rules"])
        .join(planned_silver, on="id", how="left")
        .join(lookup_silver, on="train_type", how="left")
        .join(station_weather_lookup, on="station_name", how="left")
        .with_columns(
            pl.col("operator_code").is_not_null().alias("has_timetable_match"),
            pl.col("weather_city").is_not_null().alias("has_weather_city_match"),
            pl.col("operator_code").fill_null("UNMATCHED"),
            pl.col("train_filter_flags").fill_null("UNKNOWN"),
            pl.col("service_category").fill_null("Other"),
            pl.col("operator_group").fill_null("Other Operator"),
            pl.col("weather_city").fill_null("Unknown"),
            pl.col("state").fill_null("Unknown"),
            pl.col("line_number").fill_null("N/A"),
            pl.col("final_destination_station").fill_null("Unknown"),
            pl.col("arrival_is_canceled").fill_null(False),
            pl.col("departure_is_canceled").fill_null(False),
            pl.col("is_additional_stop").fill_null(False),
            pl.col("is_replacement_train").fill_null(False),
            pl.col("has_plan_record").fill_null(False),
            pl.col("arrival_route_stops").fill_null(0),
            pl.col("departure_route_stops").fill_null(0),
        )
        .with_columns(
            (pl.col("arrival_is_canceled") | pl.col("departure_is_canceled")).alias("is_canceled"),
        )
        .with_columns(
            (
                (~pl.col("is_canceled"))
                & (pl.col("delay_in_min") < cfg.db_punctual_threshold_min)
            ).alias("is_punctual_db"),
            ((~pl.col("is_canceled")) & (pl.col("delay_in_min") < 3)).alias(
                "is_punctual_strict_3m"
            ),
            ((~pl.col("is_canceled")) & (pl.col("delay_in_min") >= 15)).alias(
                "is_severely_delayed_15m"
            ),
            pl.when(pl.col("is_canceled"))
            .then(pl.lit("Canceled"))
            .when(pl.col("delay_in_min") <= 0)
            .then(pl.lit("Early / On-Time (<=0m)"))
            .when(pl.col("delay_in_min") <= 5)
            .then(pl.lit("Minor (1-5m)"))
            .when(pl.col("delay_in_min") <= 14)
            .then(pl.lit("Moderate (6-14m)"))
            .when(pl.col("delay_in_min") <= 29)
            .then(pl.lit("Severe (15-29m)"))
            .otherwise(pl.lit("Extreme (30m+)"))
            .alias("delay_bucket"),
            pl.col("stop_timestamp").dt.date().alias("stop_date"),
            pl.col("stop_timestamp").dt.hour().cast(pl.Int8).alias("stop_hour"),
            pl.col("stop_timestamp").dt.weekday().cast(pl.Int8).alias("day_of_week_num"),
            (pl.col("stop_timestamp").dt.weekday() >= 6).alias("is_weekend"),
            pl.when(pl.col("stop_timestamp").dt.hour().is_between(0, 5))
            .then(pl.lit("Night (00-05)"))
            .when(pl.col("stop_timestamp").dt.hour().is_between(6, 9))
            .then(pl.lit("Morning Peak (06-09)"))
            .when(pl.col("stop_timestamp").dt.hour().is_between(10, 15))
            .then(pl.lit("Midday (10-15)"))
            .when(pl.col("stop_timestamp").dt.hour().is_between(16, 19))
            .then(pl.lit("Evening Peak (16-19)"))
            .otherwise(pl.lit("Late Evening (20-23)"))
            .alias("time_band"),
            pl.coalesce(
                pl.col("departure_planned_platform"), pl.col("arrival_planned_platform")
            )
            .fill_null("N/A")
            .alias("planned_platform"),
        )
        .sink_parquet(silver_stops_path, compression="zstd")
    )

    silver_stats = (
        pl.scan_parquet(silver_stops_path)
        .select(
            pl.len().alias("silver_rows"),
            pl.col("has_timetable_match").sum().alias("matched_timetable_rows"),
            pl.col("has_weather_city_match").sum().alias("matched_weather_city_rows"),
            pl.col("is_canceled").sum().alias("canceled_rows"),
            pl.col("is_punctual_db").sum().alias("punctual_db_rows"),
            pl.when(~pl.col("is_canceled"))
            .then(pl.col("delay_in_min"))
            .mean()
            .alias("avg_delay_active_min"),
            pl.col("delay_in_min").sum().alias("total_delay_min_all"),
        )
        .collect()
        .to_dicts()[0]
    )

    silver_rows = int(silver_stats["silver_rows"])
    matched_rows = int(silver_stats["matched_timetable_rows"])
    weather_matched_rows = int(silver_stats["matched_weather_city_rows"])
    join_coverage_pct = round(100.0 * matched_rows / silver_rows, 2) if silver_rows else 0.0
    weather_coverage_pct = (
        round(100.0 * weather_matched_rows / silver_rows, 2) if silver_rows else 0.0
    )

    assert actuals_bronze_rows == silver_rows + quarantine_rows + actuals_dupes_rows
    print(
        f"  [Actuals]   Bronze: {actuals_bronze_rows:,} -> "
        f"Silver: {silver_rows:,} | Quarantine: {quarantine_rows:,} | "
        f"Dupes: {actuals_dupes_rows:,}"
    )
    print(
        f"  [Joins]     Timetable Match: {join_coverage_pct:.2f}% | "
        f"Weather City Polyglot Match: {weather_coverage_pct:.2f}%"
    )
    print(f"  [DQ Rules]  Failures by rule: {rule_breakdown}")

    s3_uris: list[str] = []
    if cfg.storage_mode == "s3":
        s3 = S3LakehouseSync(cfg)
        s3_uris.extend(s3.sync_layer(cfg.quarantine_dir, "quarantine"))
        s3_uris.extend(s3.sync_layer(cfg.silver_dir, "silver"))

    return {
        "actuals_bronze_rows": actuals_bronze_rows,
        "actuals_duplicates_removed": actuals_dupes_rows,
        "quarantine_rows": quarantine_rows,
        "silver_rows": silver_rows,
        "reconciliation_passed": (
            actuals_bronze_rows == silver_rows + quarantine_rows + actuals_dupes_rows
        ),
        "planned_bronze_rows": planned_bronze_rows,
        "planned_deduped_rows": planned_deduped_rows,
        "planned_duplicates_removed": planned_dupes_rows,
        "planned_reconciliation_passed": (
            planned_bronze_rows == planned_deduped_rows + planned_dupes_rows
        ),
        **weather_audit,
        "timetable_matched_rows": matched_rows,
        "timetable_join_coverage_pct": join_coverage_pct,
        "weather_city_matched_rows": weather_matched_rows,
        "weather_city_coverage_pct": weather_coverage_pct,
        "rule_breakdown": rule_breakdown,
        "silver_canceled_rows": int(silver_stats["canceled_rows"]),
        "silver_punctual_db_rows": int(silver_stats["punctual_db_rows"]),
        "silver_avg_delay_active_min": round(float(silver_stats["avg_delay_active_min"]), 3),
        "silver_total_delay_min_all": int(silver_stats["total_delay_min_all"]),
        "s3_uris": s3_uris,
    }
