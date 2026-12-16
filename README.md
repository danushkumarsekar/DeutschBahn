# Deutsche Bahn Rail & Weather Polyglot Lakehouse (July 2025)

An end-to-end Big Data & Business Intelligence polyglot lakehouse combining **4.24 million Deutsche Bahn rail operational & timetable records** (Amazon S3 / Parquet) with **Open-Meteo daily German weather JSON** (MongoDB Atlas) via **Polars**, **DuckDB SQL**, and a **3-page Power BI Desktop Star Schema dashboard**.

---

## 1. Business Question, Stakeholder & KPIs

> **Business Question:** *"To help **Deutsche Bahn Operations & Station Capacity Planners** decide where to prioritize turnaround buffers and disruption-recovery capacity, we measure **DB Punctuality Rate (< 6 min), Average Active Delay (min), Cancellation Rate (%), and Severe Delay Rate (>= 15 min)** by **station hub, train service category, rail operator, hour of day, and daily weather condition** across **July 2025**, using **Deutsche Bahn Actual Stops & Planned Timetables (4.24M rows)** joined with **Open-Meteo Historical Weather JSON (17 German hub cities)**."*

* **Stakeholder:** Deutsche Bahn Operations & Station Capacity Planners
* **Decision Supported:** Targeting corridor buffer times and hub interventions (structural hubs vs. weather-triggered contingencies)
* **5 Owned KPIs (all computed via `SUM ÷ SUM` in DAX & SQL):**
  1. **DB Punctuality Rate (< 6 min)** — active non-canceled stops with `delay_in_min < 6` (target: `80%`)
  2. **Strict Punctuality Rate (< 3 min)** — active stops with `delay_in_min < 3`
  3. **Average Active Delay (min)** — `SUM(active_delay_min) / SUM(active_stop_flag)`
  4. **Cancellation Rate (%)** — `SUM(canceled_flag) / SUM(stop_count)`
  5. **Severe Delay Rate (>= 15 min)** — active stops delayed `>= 15` minutes

---

## 2. Key Findings (July 2025 Reconciled Gold Layer)

* **Network Headline Masks a Severe Long-Distance Crisis:** Across **2,048,628** validated stops, network DB punctuality is **81.03%** (**4.35 min** avg active delay, **5.75%** canceled), but **Long-Distance (`ICE/IC/EC`)** collapses to **53.26% punctual**, **14.71 min** avg delay, and **9.45% canceled** — trailing **S-Bahn (87.36%)** by **34.1 percentage points**.
* **Rhine-Ruhr / NRW Corridor Dominates Hub Bottlenecks:** Among high-volume hubs (`>= 20,000` stops), **Köln Hbf** is the worst bottleneck (**65.73%** punctual, **8.97%** canceled, **7.84 min** avg delay), followed by **Mannheim Hbf (6.88 min)**, **Duisburg Hbf (6.73 min)**, **Köln Messe/Deutz (6.52 min)**, and **Essen Hbf (6.52 min)**.
* **Polyglot Weather Finding — July Rain Does NOT Explain the Delay Crisis:** Joining MongoDB Open-Meteo daily rainfall (`100%` station coverage) shows **Dry days (< 1 mm)** averaged **4.81 min delay & 79.49% punctuality** (6.35% canceled) versus **Heavy Rain days (>= 5 mm)** at **3.92 min delay & 82.52% punctuality** — proving structural corridor congestion and hot/dry peak travel days, not ordinary summer rain, drove July 2025 unreliability.
* **Hidden Duplicate Risk Prevented:** Source 2 (Planned Timetable) contained **38,840 duplicate stop IDs** from overlapping hourly snapshots; deterministic latest-snapshot deduplication prevented silent join fan-out.

---

## 3. Dashboard Screenshots & 3-Page Power BI Kit

The Power BI Desktop model reads exclusively from the Gold Parquet Star Schema (`data/gold/`). Full step-by-step assembly instructions and copy-paste DAX measures are in [dashboard/powerbi_setup_guide.md](dashboard/powerbi_setup_guide.md) and [dashboard/dax_measures.dax](dashboard/dax_measures.dax).

* **Page 1 — Overview (*What happened?*):** 5 headline KPI cards, daily punctuality trend vs. 80% target, and service category comparison.
* **Page 2 — Drivers & Weather (*Why did it happen?*):** Top 15 delayed hubs, Dry vs. Rainy polyglot comparison, weekday × hour delay heatmap, and Germany station map.
* **Page 3 — Data Quality (*Can we trust it?*):** Source reconciliation matrix (`gold_data_quality_summary`), quarantine rule breakdown (`gold_quarantine_rule_breakdown`), and `8/8 pytest` audit badge.

*(Add exported screenshots `dashboard/page1_overview.png`, `dashboard/page2_drivers_weather.png`, and `dashboard/page3_data_quality.png` here after saving your `.pbix` file.)*

---

## 4. Architecture Diagram (3-Tier Polyglot Lakehouse)

![Deutsche Bahn Rail & Weather 3-Tier Polyglot Architecture](docs/architecture_diagram.png)

---

## 5. Data Sources (Polyglot Persistence)

| Source | Provider / Access | Format | Raw Size / Volume | Storage Layer | Polyglot Join Key |
| :--- | :--- | :--- | ---: | :--- | :--- |
| **Source A · Weather** | [Open-Meteo Historical Archive API](https://open-meteo.com/en/docs/historical-weather-api) (Free, no key) | Nested JSON | 17 German hub docs (527 city-days) | **MongoDB Atlas** (`weather_daily_raw`) + Bronze JSON | `weather_city` + `calendar_date` |
| **Source B1 · Actual Stops** | Deutsche Bahn July 2025 Stop Telemetry | CSV | 526.6 MB · 2,051,978 rows | **Amazon S3** (`bronze/actual_stops_raw.parquet`, 54.4 MB) | `id` (unique), `station_name`, `train_type` |
| **Source B2 · Planned Timetable** | Deutsche Bahn July 2025 Schedule Snapshots | CSV | 1,028.5 MB · 2,193,262 rows | **Amazon S3** (`bronze/planned_timetable_raw.parquet`, 52.4 MB) | `id` (deduped by latest `snapshot_timestamp`) |
| **Source C1 · Station-Weather Lookup** | Authored in `config/station_city_weather_lookup.csv` | Small CSV | 107 stations -> 17 weather cities + states | Git (`config/`) + S3 Bronze | `station_name` -> `weather_city` *(Polyglot glue)* |
| **Source C2 · Train Category Lookup** | Authored in `config/train_category_lookup.csv` | Small CSV | 65 raw `train_type` codes -> 5 tiers | Git (`config/`) + S3 Bronze | `train_type` -> `service_category` |

---

## 6. Data Model — Two-Fact Kimball Star Schema

![Gold Layer Two-Fact Kimball Star Schema](docs/star_schema_diagram.png)

| Gold Table | Type | Grain (What One Row Represents) | Row Count |
| :--- | :--- | :--- | ---: |
| `fact_train_stops` | **Fact 1** | One validated train stop at one German station (`stop_id`) | 2,048,628 |
| `fact_weather_daily` | **Fact 2** | One German regional weather hub city on one calendar date | 527 |
| `dim_date` | Conformed Dim | One calendar date in July 2025 *(marked as Date Table in Power BI)* | 31 |
| `dim_weather_city` | Conformed Dim | One German weather hub region linking rail stations to weather | 17 |
| `dim_time` | Rail Dim | One hour of day (`00:00`–`23:00`) with operational peak band | 24 |
| `dim_station` | Rail Dim | One EVA station code with station name, federal state, coords & hub tier | 131 |
| `dim_train_service` | Rail Dim | One distinct `train_type × operator_code × filter_flags` combination | 396 |
| `gold_*` (6 Marts) | Serving Marts | Pre-aggregated Station Daily, Service Hourly, Operator, Weather Impact & DQ tables | 11,053 total |

---

## 7. Data Quality, Quarantine & Automated Tests

Full auto-generated audit report: [docs/data_quality_report.md](docs/data_quality_report.md)

| Source | Bronze In | Silver Passed | Quarantined | Duplicates Removed | Reconciliation |
| :--- | ---: | ---: | ---: | ---: | :---: |
| **Actual Stops (CSV)** | 2,051,978 | 2,048,628 | 3,350 | 0 | **PASS** |
| **Planned Timetable (CSV)** | 2,193,262 | 2,154,422 | 0 | 38,840 | **PASS** |
| **Open-Meteo Weather (MongoDB)** | 527 | 527 | 0 | 0 | **PASS** |

* **Polyglot Join Coverage:** `98.60%` Actuals-to-Timetable match (`id`) · `100.00%` Station-to-Weather match (`station_name -> weather_city`).
* **Quarantine Rules Triggered:** `duplicate_timetable_snapshot_id` (`38,840`), `train_type_valid` (`3,307`), `delay_not_null` (`3,300`), `delay_within_bounds` (`43`). Zero rows are silently deleted.
* **8 Automated `pytest` Checks (`tests/test_pipeline.py`):** Verify all 26 Medallion artifacts, exact `Bronze == Silver + Quarantine + Duplicates` math across all 3 sources, non-empty `failed_rules` tags, domain/date bounds, PK uniqueness & zero orphan FKs across both fact tables, Silver-to-Gold mart reconciliation, MongoDB JSON schema, and S3 URI generation.

---

## 8. Repository Structure

```text
DeutschBahn/
├── config/
│   ├── station_city_weather_lookup.csv        # Source C: Polyglot glue (107 stations -> 17 weather hubs)
│   └── train_category_lookup.csv              # Source C: 65 train_type codes -> business tiers
├── src/
│   ├── pipeline/
│   │   ├── config.py                          # Runtime paths, AWS S3, MongoDB & DQ thresholds
│   │   ├── extract_weather_api.py             # Source A: Open-Meteo JSON API extractor
│   │   ├── mongo_storage.py                   # MongoDB Atlas (pymongo) & local JSON mirror
│   │   ├── s3_storage.py                      # Amazon S3 (boto3) cloud lake sync
│   │   ├── ingest_bronze.py                   # Tier 1: Polars lazy CSV -> ZSTD Bronze Parquet
│   │   ├── build_silver.py                    # Tier 2A: Dedupe, DQ Gate, Quarantine & Polyglot Join
│   │   ├── build_gold.py                      # Tier 2B: DuckDB SQL Star Schema & Power BI exports
│   │   └── run_all.py                         # Pipeline orchestrator & DQ report generator
│   └── generate_architecture_diagram.py       # Generates 300-DPI Architecture & Star Schema PNGs
├── sql/
│   └── gold_star_schema.sql                   # Declarative DuckDB 2-Fact Star Schema & KPI Marts SQL
├── tests/
│   └── test_pipeline.py                       # 8 automated pytest reconciliation & schema checks
├── dashboard/
│   ├── powerbi_setup_guide.md                 # 3-page Power BI Desktop step-by-step guide
│   └── dax_measures.dax                       # Copy-paste SUM/SUM DAX semantic layer
├── notebooks/
│   └── portfolio_pipeline_walkthrough.ipynb   # Top-to-bottom runnable portfolio notebook
├── docs/
│   ├── architecture_diagram.png               # 3-Tier Polyglot Architecture graphic
│   ├── star_schema_diagram.png                # 2-Fact Kimball Star Schema graphic
│   ├── data_quality_report.md                 # Auto-generated reconciliation & KPI report
│   ├── governance_and_risks.md                # GDPR, bias, premortem risks & MoSCoW scope
│   ├── presentation_slides_and_qa.md          # 10-slide script, Miro checklist & Lecturer Q&A
│   ├── ai_use_log.md                          # AI transparency & verification log
│   └── adr/
│       ├── 0001-storage-and-engine-selection.md
│       └── 0002-quality-dedup-and-metric-policy.md
├── run_pipeline.py                            # Single root command to run entire pipeline
├── requirements.txt
├── pyproject.toml
├── .env.example
└── .gitignore                                 # Excludes data/, .env, .venv/, __pycache__/
```

---

## 9. How to Run It

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy environment template and set your CSV paths + optional AWS S3 / MongoDB Atlas keys
copy .env.example .env

# 3. Run the complete 4.24M-row polyglot pipeline locally (~23 seconds)
python run_pipeline.py

# 4. Run in full cloud mode (Amazon S3 Bronze/Silver/Gold + MongoDB Atlas Weather JSON)
python run_pipeline.py --storage s3 --mongo atlas --refresh-weather

# 5. Run all 8 automated data-quality & reconciliation tests (~1.3 seconds)
pytest -v
```

---

## 10. Design Decisions & Why

Full Architecture Decision Records live in [docs/adr/0001-storage-and-engine-selection.md](docs/adr/0001-storage-and-engine-selection.md) and [docs/adr/0002-quality-dedup-and-metric-policy.md](docs/adr/0002-quality-dedup-and-metric-policy.md):

* **Why Polars + DuckDB instead of Spark:** Total raw input is **1.55 GB** (`< 5 GB`). Per the COST paper and Day 4 sizing guidelines, a single-node columnar engine runs end-to-end in **22.8 seconds** without JVM/cluster overhead.
* **Why Polyglot Persistence (MongoDB + Amazon S3):** Open-Meteo returns nested JSON documents with variable metadata and daily arrays — a natural fit for **MongoDB Atlas**. Tabular 4.24M-row rail logs compress **14.5x** into ZSTD Parquet (**102 MiB** in Bronze) inside **Amazon S3**.
* **Why ELT + Quarantine:** Raw data remains immutable in Bronze so cleaning rules can be refined and re-run anytime; bad rows are quarantined with reason tags rather than silently dropped.
* **Why Show Cancellations Beside DB Punctuality:** Official DB punctuality excludes canceled trains from the denominator; co-displaying Cancellation Rate (`5.75%`) prevents misleading stakeholders.

---

## 11. Limitations & Next Steps

* **Time Horizon:** Covers one full summer month (**July 2025**, 31 days). Extending to 12+ months would reveal winter ice/snow disruptions vs. summer heatwaves.
* **Station Granularity:** Covers **107 monitored major/regional German hubs** (131 EVA codes), not small rural halts, and daily (rather than hourly) city weather averages.
* **Next Steps:** Add hourly Open-Meteo precipitation/wind gusts (`hourly=` endpoint), schedule monthly runs via GitHub Actions / Apache Airflow, and add multi-month partitioned Parquet history in S3.

---

## 12. Governance, Ethics & Risks

Zero personal data (GDPR Art. 4 — strictly public rail telemetry and weather observations). Full GDPR, metric-bias, premortem risk register, and MoSCoW scope are documented in [docs/governance_and_risks.md](docs/governance_and_risks.md).

---

## 13. AI Use Disclosure

AI assistance was used for scaffolding pipeline modules, SQL star schema structure, diagram generation, and test drafting. Every single metric, row count, join coverage rate (`98.60%` / `100%`), quarantine breakdown, and reconciliation proof was verified by running `python run_pipeline.py` and `pytest -v` directly on the real July 2025 Deutsche Bahn & Open-Meteo datasets. Full transparency log: [docs/ai_use_log.md](docs/ai_use_log.md).
