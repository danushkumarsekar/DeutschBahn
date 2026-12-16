"""Tier 2B: DuckDB 2-Fact Polyglot Gold Star Schema, KPI Marts & Power BI Exports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

from src.pipeline.config import PipelineConfig
from src.pipeline.s3_storage import S3LakehouseSync


def _sql_path(path: Path) -> str:
    return path.resolve().as_posix()


def run_gold_warehouse(cfg: PipelineConfig, silver_audit: dict[str, Any]) -> dict[str, Any]:
    """Execute sql/gold_star_schema.sql in DuckDB, reconcile, and export Parquet + CSV."""
    print("\n=== TIER 2B: 2-FACT GOLD STAR SCHEMA & KPI MARTS (DuckDB SQL) ===")

    silver_stops_pq = _sql_path(cfg.silver_dir / "silver_train_stops.parquet")
    silver_weather_pq = _sql_path(cfg.silver_dir / "silver_weather_daily.parquet")
    gold_sql_path = cfg.sql_dir / "gold_star_schema.sql"

    if cfg.duckdb_path.exists():
        cfg.duckdb_path.unlink()

    con = duckdb.connect(str(cfg.duckdb_path))
    try:
        con.execute(
            f"CREATE OR REPLACE VIEW v_silver_stops AS SELECT * FROM read_parquet('{silver_stops_pq}')"
        )
        con.execute(
            f"CREATE OR REPLACE VIEW v_silver_weather AS SELECT * FROM read_parquet('{silver_weather_pq}')"
        )

        # Execute the declarative SQL model from sql/gold_star_schema.sql
        con.execute(gold_sql_path.read_text(encoding="utf-8"))

        # Build Page-3 Power BI Data Quality Summary & Quarantine Rule Breakdown tables
        con.execute("""
            CREATE OR REPLACE TABLE gold_data_quality_summary (
                source_name VARCHAR,
                source_store VARCHAR,
                bronze_rows BIGINT,
                silver_rows BIGINT,
                quarantine_rows BIGINT,
                duplicates_removed BIGINT,
                pass_rate_pct DOUBLE,
                reconciled VARCHAR
            )
        """)
        dq_rows = [
            (
                "Actual Train Stops (CSV)",
                "Amazon S3 / Parquet",
                silver_audit["actuals_bronze_rows"],
                silver_audit["silver_rows"],
                silver_audit["quarantine_rows"],
                silver_audit["actuals_duplicates_removed"],
                round(100.0 * silver_audit["silver_rows"] / silver_audit["actuals_bronze_rows"], 3),
                "PASS" if silver_audit["reconciliation_passed"] else "FAIL",
            ),
            (
                "Planned Timetable (CSV)",
                "Amazon S3 / Parquet",
                silver_audit["planned_bronze_rows"],
                silver_audit["planned_deduped_rows"],
                0,
                silver_audit["planned_duplicates_removed"],
                round(
                    100.0 * silver_audit["planned_deduped_rows"] / silver_audit["planned_bronze_rows"],
                    3,
                ),
                "PASS" if silver_audit["planned_reconciliation_passed"] else "FAIL",
            ),
            (
                "Open-Meteo Weather (JSON API)",
                "MongoDB Atlas / JSON",
                silver_audit["weather_bronze_rows"],
                silver_audit["weather_silver_rows"],
                silver_audit["weather_quarantine_rows"],
                silver_audit["weather_duplicates_removed"],
                round(
                    100.0 * silver_audit["weather_silver_rows"] / silver_audit["weather_bronze_rows"],
                    3,
                ),
                "PASS" if silver_audit["weather_reconciliation_passed"] else "FAIL",
            ),
        ]
        con.executemany(
            "INSERT INTO gold_data_quality_summary VALUES (?, ?, ?, ?, ?, ?, ?, ?)", dq_rows
        )

        con.execute("""
            CREATE OR REPLACE TABLE gold_quarantine_rule_breakdown (
                rule_name VARCHAR,
                failed_rows BIGINT,
                pct_of_bronze DOUBLE
            )
        """)
        rule_rows = [
            (
                rule,
                cnt,
                round(100.0 * cnt / silver_audit["actuals_bronze_rows"], 4),
            )
            for rule, cnt in silver_audit["rule_breakdown"].items()
        ]
        rule_rows.append(
            (
                "duplicate_timetable_snapshot_id",
                silver_audit["planned_duplicates_removed"],
                round(
                    100.0
                    * silver_audit["planned_duplicates_removed"]
                    / silver_audit["planned_bronze_rows"],
                    4,
                ),
            )
        )
        con.executemany("INSERT INTO gold_quarantine_rule_breakdown VALUES (?, ?, ?)", rule_rows)

        # ------------------------------------------------------------------
        # Strict Silver -> Gold Reconciliation Checks
        # ------------------------------------------------------------------
        fact_totals = con.execute("""
            SELECT
                COUNT(*) AS rows,
                SUM(canceled_flag) AS canceled,
                SUM(punctual_db_flag) AS punctual_db,
                SUM(active_stop_flag) AS active_stops,
                SUM(active_delay_min) AS active_delay_min,
                SUM(delay_in_min) AS all_delay_min
            FROM fact_train_stops
        """).fetchone()

        assert fact_totals[0] == silver_audit["silver_rows"]
        assert fact_totals[1] == silver_audit["silver_canceled_rows"]
        assert fact_totals[2] == silver_audit["silver_punctual_db_rows"]
        assert fact_totals[5] == silver_audit["silver_total_delay_min_all"]

        weather_fact_rows = con.execute("SELECT COUNT(*) FROM fact_weather_daily").fetchone()[0]
        assert weather_fact_rows == silver_audit["weather_silver_rows"]

        for mart_name in (
            "gold_station_daily_kpi",
            "gold_service_hourly_kpi",
            "gold_operator_performance",
            "gold_weather_delay_impact",
        ):
            m_tot = con.execute(f"""
                SELECT
                    SUM(total_stops),
                    SUM(canceled_stops),
                    SUM(punctual_db_stops),
                    SUM(total_active_delay_min)
                FROM {mart_name}
            """).fetchone()
            assert m_tot == (
                fact_totals[0],
                fact_totals[1],
                fact_totals[2],
                fact_totals[4],
            ), f"Reconciliation failed for {mart_name}: {m_tot} vs {fact_totals}"

        # ------------------------------------------------------------------
        # Export Gold Parquet (all 13 tables) + Power BI CSVs (all except 2M Fact)
        # ------------------------------------------------------------------
        gold_tables = [
            "dim_date",
            "dim_time",
            "dim_weather_city",
            "dim_station",
            "dim_train_service",
            "fact_train_stops",
            "fact_weather_daily",
            "gold_station_daily_kpi",
            "gold_service_hourly_kpi",
            "gold_operator_performance",
            "gold_weather_delay_impact",
            "gold_data_quality_summary",
            "gold_quarantine_rule_breakdown",
        ]
        table_counts: dict[str, int] = {}
        for tbl in gold_tables:
            pq_out = cfg.gold_dir / f"{tbl}.parquet"
            con.execute(f"COPY {tbl} TO '{_sql_path(pq_out)}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            table_counts[tbl] = int(cnt)
            size_mb = pq_out.stat().st_size / 1e6
            print(f"  [Gold] {tbl:<32} | {cnt:>10,} rows | {size_mb:>6.2f} MB Parquet")

            if tbl != "fact_train_stops":
                csv_out = cfg.powerbi_csv_dir / f"{tbl}.csv"
                con.execute(f"COPY {tbl} TO '{_sql_path(csv_out)}' (HEADER, DELIMITER ',')")

        # Headline KPIs & analytical summaries
        headline = con.execute("""
            SELECT
                COUNT(*) AS total_stops,
                SUM(active_stop_flag) AS active_stops,
                SUM(canceled_flag) AS canceled_stops,
                ROUND(100.0 * SUM(punctual_db_flag) / SUM(active_stop_flag), 2) AS punctuality_db_pct,
                ROUND(100.0 * SUM(punctual_3m_flag) / SUM(active_stop_flag), 2) AS punctuality_3m_pct,
                ROUND(100.0 * SUM(canceled_flag) / COUNT(*), 2) AS cancellation_rate_pct,
                ROUND(100.0 * SUM(severe_delay_15m_flag) / SUM(active_stop_flag), 2) AS severe_delay_15m_pct,
                ROUND(1.0 * SUM(active_delay_min) / SUM(active_stop_flag), 2) AS avg_delay_active_min
            FROM fact_train_stops
        """).fetchone()

        category_summary = con.execute("""
            SELECT
                sv.service_category,
                SUM(f.stop_count) AS total_stops,
                ROUND(100.0 * SUM(f.punctual_db_flag) / SUM(f.active_stop_flag), 2) AS punctuality_db_pct,
                ROUND(100.0 * SUM(f.canceled_flag) / SUM(f.stop_count), 2) AS cancellation_rate_pct,
                ROUND(1.0 * SUM(f.active_delay_min) / SUM(f.active_stop_flag), 2) AS avg_delay_active_min
            FROM fact_train_stops f
            INNER JOIN dim_train_service sv ON f.service_key = sv.service_key
            GROUP BY sv.service_category
            ORDER BY total_stops DESC
        """).fetchall()

        weather_summary = con.execute("""
            SELECT
                weather_condition,
                SUM(total_stops) AS total_stops,
                ROUND(100.0 * SUM(punctual_db_stops) / SUM(active_stops), 2) AS punctuality_db_pct,
                ROUND(100.0 * SUM(canceled_stops) / SUM(total_stops), 2) AS cancellation_rate_pct,
                ROUND(1.0 * SUM(total_active_delay_min) / SUM(active_stops), 2) AS avg_delay_active_min
            FROM gold_weather_delay_impact
            GROUP BY weather_condition
            ORDER BY avg_delay_active_min DESC
        """).fetchall()

        top_delayed_hubs = con.execute("""
            SELECT
                st.station_name,
                st.station_tier,
                st.state,
                SUM(f.stop_count) AS total_stops,
                ROUND(100.0 * SUM(f.punctual_db_flag) / SUM(f.active_stop_flag), 2) AS punctuality_db_pct,
                ROUND(100.0 * SUM(f.canceled_flag) / SUM(f.stop_count), 2) AS cancellation_rate_pct,
                ROUND(1.0 * SUM(f.active_delay_min) / SUM(f.active_stop_flag), 2) AS avg_delay_active_min
            FROM fact_train_stops f
            INNER JOIN dim_station st ON f.station_key = st.station_key
            GROUP BY st.station_name, st.station_tier, st.state
            HAVING SUM(f.stop_count) >= 20000
            ORDER BY avg_delay_active_min DESC
            LIMIT 10
        """).fetchall()

    finally:
        con.close()

    s3_uris: list[str] = []
    if cfg.storage_mode == "s3":
        s3 = S3LakehouseSync(cfg)
        s3_uris = s3.sync_layer(cfg.gold_dir, "gold", suffixes=(".parquet", ".duckdb"))

    print(
        f"  [Audit] Silver-to-Gold 2-Fact Reconciliation PASSED | "
        f"Punctuality (<6m): {headline[3]}% | Avg Delay: {headline[7]}m | Canceled: {headline[5]}%"
    )

    return {
        "duckdb_file": cfg.duckdb_path.name,
        "table_counts": table_counts,
        "silver_to_gold_reconciled": True,
        "headline_kpis": {
            "total_stops": int(headline[0]),
            "active_stops": int(headline[1]),
            "canceled_stops": int(headline[2]),
            "punctuality_db_pct": float(headline[3]),
            "punctuality_3m_pct": float(headline[4]),
            "cancellation_rate_pct": float(headline[5]),
            "severe_delay_15m_pct": float(headline[6]),
            "avg_delay_active_min": float(headline[7]),
        },
        "category_summary": [
            {
                "service_category": r[0],
                "total_stops": int(r[1]),
                "punctuality_db_pct": float(r[2]),
                "cancellation_rate_pct": float(r[3]),
                "avg_delay_active_min": float(r[4]),
            }
            for r in category_summary
        ],
        "weather_summary": [
            {
                "weather_condition": r[0],
                "total_stops": int(r[1]),
                "punctuality_db_pct": float(r[2]),
                "cancellation_rate_pct": float(r[3]),
                "avg_delay_active_min": float(r[4]),
            }
            for r in weather_summary
        ],
        "top_delayed_hubs": [
            {
                "station_name": r[0],
                "station_tier": r[1],
                "state": r[2],
                "total_stops": int(r[3]),
                "punctuality_db_pct": float(r[4]),
                "cancellation_rate_pct": float(r[5]),
                "avg_delay_active_min": float(r[6]),
            }
            for r in top_delayed_hubs
        ],
        "s3_uris": s3_uris,
    }
