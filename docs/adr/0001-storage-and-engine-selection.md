# ADR-001: Polyglot Persistence, Storage Format & Processing Engine Selection

## Status
Accepted (2026-12-16)

## Context
Our project integrates **three distinct data sources** spanning structured tabular files, nested semi-structured API responses, and relational lookup mappings:
1. **Source A (API, Nested JSON):** Open-Meteo Historical Weather API for 17 German rail hub cities across July 2025 (nested `daily` arrays and `daily_units` metadata).
2. **Source B (Files, Tabular CSV — 1.55 GB / 4.24M rows):** Deutsche Bahn Actual Stops (`526.6 MB`, 2.05M rows) and Planned Timetable snapshots (`1,028.5 MB`, 2.19M rows).
3. **Source C (Config Lookup CSVs):** `config/station_city_weather_lookup.csv` (polyglot glue connecting all 107 German stations to their weather city coordinates & federal state) and `config/train_category_lookup.csv`.

We must apply **polyglot persistence** (choosing the best store for each data shape) while keeping infrastructure right-sized for `< 5 GB` data (Day 4, Sec. 6.4 & COST paper).

## Options Considered
1. **Single-Store Relational / Spark Cluster:** Over-engineered for 1.55 GB; JVM cluster startup takes longer than our entire pipeline runtime.
2. **All Data in MongoDB:** Poor fit for 4.24M tabular OLAP stop joins and Star Schema BI aggregations; Power BI lacks free native MongoDB support.
3. **Polyglot Lakehouse: Amazon S3 (Parquet) + MongoDB Atlas (Nested Weather JSON) + Polars + DuckDB SQL -> Power BI Desktop *(Chosen)***
   * **MongoDB Atlas** stores Source A's nested JSON weather documents naturally without premature flattening.
   * **Amazon S3** stores Source B's immutable raw Bronze Parquet snapshots (1.55 GB CSV compressed 14.5x down to **102 MiB**), plus Silver, Quarantine, and Gold (~310 MiB total, ~6% of AWS S3's 5 GB Free Tier).
   * **Polars + DuckDB** process all 4.24M rows and execute `sql/gold_star_schema.sql` locally in **~23 seconds**, outperforming Spark on sub-5 GB workloads while maintaining cloud-separated storage.

## Decision
Adopt the Polyglot Lakehouse architecture with CLI flags `--storage local|s3` and `--mongo local|atlas`, enabling reproducible offline testing and one-command cloud execution.

## Consequences
* **Positive:** Demonstrates real polyglot persistence (Document DB + Object Storage + Columnar Analytical SQL), runs end-to-end in ~23s, stays completely inside AWS S3 & MongoDB Atlas Free Tiers.
* **Scale-Out Path:** Scaling from 1 month (1.55 GB) to 5 years (~100 GB) keeps the exact same S3 bucket prefixes, MongoDB weather collection, and Gold Star Schema contract, swapping only the Polars/DuckDB compute engine for PySpark / AWS Glue.
