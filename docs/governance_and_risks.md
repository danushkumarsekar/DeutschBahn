# Governance, Ethics, Privacy & Project Risk Register

This document satisfies the Day 1 (*Ethics, Privacy & Governance*) and Day 4 (*Premortem & Risk Register*) portfolio requirements.

---

## 1. GDPR, Privacy & Ethics Assessment

| Dimension | Assessment for Deutsche Bahn Rail Punctuality Project | Control / Action Taken |
| :--- | :--- | :--- |
| **Personal Data (GDPR Art. 4)** | **Zero PII present.** Both CSV sources contain public operational railway timetable & station telemetry (`station_name`, `eva`, `train_number`, `delay_in_min`, `train_owner`). No passenger names, ticket IDs, driver IDs, or location tracks of individuals exist. | Verified schema across all 49 source columns; documented in Bronze schema contracts. |
| **Data Minimisation (Art. 5)** | Raw timetable files include verbose pipe-delimited stop lists (`arrival_planned_path`, `departure_planned_path`) totaling hundreds of MB. | Summarized into integer `planned_route_stops` in Silver/Gold; raw strings remain read-only in Bronze and are not copied into Power BI. |
| **Fairness & Metric Bias** | **Cancellation Bias Risk:** Deutsche Bahn's official `< 6 min` punctuality KPI excludes canceled trains, which can hide reliability failures at hubs like München Hbf (9.62% canceled) or on Long-Distance routes (9.45% canceled). **Coverage Bias:** Dataset covers 107 major/regional German stations, not all ~5,400 rural halts. | Dashboard always pairs **DB Punctuality %** with **Cancellation Rate %** and **Severe Delay Rate (>=15m)**; scope explicitly states *107 monitored stations in July 2025*. |
| **Access & Secret Hygiene** | Amazon S3 sync requires AWS IAM credentials. | `.env` is excluded via `.gitignore`; only `.env.example` (blank keys) is committed; least-privilege IAM policy limited to one S3 bucket prefix. |
| **Retention & Lineage** | Reproducibility requires knowing exactly how Gold metrics trace back to raw files. | Bronze snapshots include `_ingested_at_utc` and `_source_file`; `data/gold/pipeline_audit.json` and `docs/data_quality_report.md` record full run lineage. |

---

## 2. Project Premortem Risk Register

| Risk | Likelihood | Impact | Early Warning Signal | Mitigation Implemented |
| :--- | :--- | :--- | :--- | :--- |
| **1. Join fan-out from duplicate timetable IDs** | High *(Occurred!)* | High | `planned` row count (2.19M) > unique IDs (2.15M) | Deterministic latest-`snapshot_timestamp` deduplication in `build_silver.py`; verified by `pytest`. |
| **2. Silent row drops distorting KPIs** | Medium | High | `Bronze != Silver + Quarantine + Dupes` | Hard assertions in `build_silver.py`, `build_gold.py`, and `tests/test_pipeline.py` fail the build on any 1-row mismatch. |
| **3. RAM exhaustion on 1.55 GB CSVs** | Medium | Medium | Out-of-memory error in `pandas` | Switched to Polars LazyFrame streaming sinks (`sink_parquet`) -> full pipeline runs in **~16 seconds**. |
| **4. Power BI slow load or wrong averages** | Medium | High | Power BI loading raw CSVs or using `AVG(punctuality_pct)` | Gold exports 26 MB Parquet Star Schema + DAX uses strict `DIVIDE(SUM(...), SUM(...))` measures. |
| **5. AWS S3 auth/billing friction during demo** | Low | Medium | `NoCredentialsError` or offline demo room | Dual-mode `--storage local | s3` switch lets the pipeline run offline locally and sync to AWS S3 on demand within the 5 GB Free Tier (~310 MiB total). |
| **6. Misleading punctuality without cancellations** | High | High | Stakeholders misreading 81% punctuality as full reliability | Always co-display Cancellation Rate (5.75%) and Strict <3m Punctuality (65.88%). |

---

## 3. MoSCoW Scope Discipline

* **Must Have (Completed):** End-to-end one-command Medallion pipeline (Bronze -> Silver/Quarantine -> DuckDB Gold Star Schema), reconciliation report, `pytest` suite, Power BI Desktop Ready Kit (Parquet + DAX + layout guide), ADRs & Governance docs.
* **Should Have (Completed):** Amazon S3 cloud lakehouse sync (`boto3` + `.env`), 3 pre-aggregated Gold KPI marts, top-to-bottom runnable portfolio notebook, custom 3-tier architecture PNG diagram.
* **Could Have (Future Extension):** Multi-month historical trend ingestion (Jan–Dec 2025), weather API correlation (Open-Meteo rain/wind vs. delay spikes), automated GitHub Actions CI.
* **Won't Have (Out of Scope):** Real-time Kafka streaming, live passenger delay prediction ML serving.
