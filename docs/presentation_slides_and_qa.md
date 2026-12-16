# Presentation Slides (10-Slide Script), Miro Checklist & Lecturer Q&A Prep

Prepared directly against Steps 3 & 8 + "Questions to prepare an answer for" from the course guide.

---

## Part A · Miro Board Checklist (5 Minutes to Assemble)

1. **Top Banner:** Project Title (*Deutsche Bahn Rail & Weather Polyglot Lakehouse*) + exact 1-sentence Business Question.
2. **Center-Left:** Paste [docs/architecture_diagram.png](architecture_diagram.png) showing `Sources (A: Open-Meteo JSON API, B: DB CSVs, C: Lookups)` -> `Cloud Storage (Amazon S3) + MongoDB Atlas` -> `Polars/DuckDB (Bronze / Silver / Quarantine / Gold)` -> `3-Page Power BI`.
3. **Center-Right:** Paste [docs/star_schema_diagram.png](star_schema_diagram.png) showing `fact_train_stops` + `fact_weather_daily` linked via conformed `dim_date` and `dim_weather_city`.
4. **Bottom Strip (5 KPI Cards):** `DB Punctuality (<6m): 81.03%` · `Strict (<3m): 65.88%` · `Avg Active Delay: 4.35 min` · `Cancellation Rate: 5.75%` · `Severe Delay (>=15m): 7.02%`.

---

## Part B · 10-Slide Presentation Structure (10–15 Minutes)

1. **Slide 1 · Title:** *Deutsche Bahn Rail & Weather Polyglot Lakehouse (July 2025)* — Your Name, Course (`BST-CS4BD-08`), GitHub link.
2. **Slide 2 · The Business Question:** Stakeholder (*DB Operations & Station Planners*), Decision (*where to target buffer time & disruption recovery*), 5 KPIs, July 2025 scope.
3. **Slide 3 · The Answer Upfront (3 Key Numbers):**
   * **81.03%** overall DB punctuality hides a **53.26%** Long-Distance crisis (**14.71 min** avg delay, **9.45%** canceled).
   * **Rhine-Ruhr / NRW** dominates hub bottlenecks (**Köln Hbf: 7.84 min delay, 8.97% canceled**).
   * **Dry days (4.81 min delay)** were worse than **Heavy Rain days (3.92 min)** -> structural congestion & summer peak demand, not ordinary rain, drove July delays.
4. **Slide 4 · Polyglot Data Sources:** Source A (`Open-Meteo JSON API`, 17 German cities -> MongoDB Atlas), Source B (`DB Actuals 527 MB + Timetables 1.03 GB`, 4.24M rows -> Amazon S3 Parquet), Source C (`config/` lookup CSVs = polyglot glue).
5. **Slide 5 · Architecture (Miro Diagram):** Show `docs/architecture_diagram.png` and explain the 3 tiers + why Amazon S3 + MongoDB + Polars + DuckDB.
6. **Slide 6 · Real Data Quality Story (Your Strongest Slide!):**
   * *"When profiling Source 2 (Planned Timetables), our key check caught **38,840 duplicate stop IDs** from overlapping hourly snapshots — joining naively would have silently inflated fact counts. And on July 31, **3,300 actual stop rows** arrived with NULL delays and train types, plus **43 extreme glitches** (`-382` to `+847` min). We built a deterministic latest-snapshot dedup + 6-rule Quarantine gate so zero rows vanish silently (`Bronze = Silver + Quarantine + Dupes` proven by `pytest`)."*
7. **Slide 7 · Two-Fact Star Schema:** Show `docs/star_schema_diagram.png`. State both grains clearly (`fact_train_stops`: 1 validated stop at 1 station; `fact_weather_daily`: 1 German weather hub city per day) connected only via conformed `dim_date` and `dim_weather_city`.
8. **Slide 8 · 3-Page Power BI Dashboard Demo:** Live walkthrough of Page 1 (Overview), Page 2 (Hubs, Rush-Hour Heatmap & Dry vs Rain), and Page 3 (Data Quality & Reconciliation).
9. **Slide 9 · Limitations & Next Steps:** Single month (July 2025), 107 major/regional hubs, daily weather granularity -> Next: 12-month history, hourly storm gusts, scheduled orchestration.
10. **Slide 10 · Thank You & Q&A:** GitHub repo QR/URL + invite questions.

---

## Part C · Lecturer Q&A Cheat Sheet (All 10 Questions from Guide Page 9)

| Lecturer Question | Your Crisp, Confident Answer |
| :--- | :--- |
| **1. What is the grain of your fact tables?** | "`fact_train_stops` is **one validated train stop at one station** (`2,048,628` rows). `fact_weather_daily` is **one German weather hub city per calendar day** (`527` rows = 17 cities × 31 days)." |
| **2. Why ELT and not ETL?** | "Raw CSVs and raw Weather JSON land untouched in Bronze (Amazon S3 & MongoDB) first. When we refined our delay outlier rule (`-60..360 min`) and timetable dedup rule, we rebuilt Silver & Gold cleanly from Bronze in 22 seconds without re-downloading anything." |
| **3. Why did you store weather in MongoDB?** | "Open-Meteo returns **nested JSON documents** containing `daily` parallel arrays and `daily_units` metadata. MongoDB stores each city-month document natively as received, demonstrating polyglot persistence alongside columnar Parquet in S3." |
| **4. How do your sources connect?** | "Our authored lookup `config/station_city_weather_lookup.csv` acts as the polyglot glue: it maps all **107 DB station names** to our **17 MongoDB weather hub cities** (`100%` coverage), while `id` joins actual stops to deduplicated timetables (`98.60%` coverage)." |
| **5. Why cloud object storage (Amazon S3)?** | "Cheap, durable, immutable Bronze storage that separates storage from compute. ZSTD Parquet shrinks 1.55 GB of CSVs down to ~102 MiB in Bronze (~310 MiB total across all layers — only ~6% of AWS S3's 5 GB Free Tier)." |
| **6. Why DuckDB + Polars instead of Spark?** | "Our total raw dataset is **1.55 GB** (`< 5 GB`). Per the COST paper and Day 4 sizing rule, Polars + DuckDB process all 4.24M rows in **22.8 seconds** on one machine with zero JVM/cluster overhead — and the S3 Medallion layout scales cleanly to PySpark if we expand to 5 years (~100 GB)." |
| **7. How do you know the data is correct?** | "Three proofs: (1) explicit Quarantine with `failed_rules` reasons, (2) auto-generated `docs/data_quality_report.md` proving `Bronze = Silver + Quarantine + Dupes` across all 3 sources, and (3) **8 automated `pytest` tests** verifying zero orphan keys and exact Silver-to-Gold reconciliation." |
| **8. Why a Star Schema?** | "Clean 1-to-many single-direction joins (`dim_date`, `dim_weather_city`, `dim_station`, `dim_time`, `dim_train_service` -> two facts without fact-to-fact joins), sub-second Power BI filtering on a 25.5 MB Parquet fact table, and bug-free `SUM ÷ SUM` DAX measures." |
| **9. Show me one test and explain it.** | "Open `tests/test_pipeline.py` -> `test_gold_marts_reconcile_with_fact_table`: it queries DuckDB to prove that `SUM(total_stops)`, `SUM(canceled_stops)`, `SUM(punctual_db_stops)`, and `SUM(total_active_delay_min)` across all 4 Gold KPI marts equal `fact_train_stops` to the exact integer." |
| **10. What would you do next?** | "Add 12 months of DB data to compare winter storms vs. summer heatwaves, pull Open-Meteo hourly wind gusts/heat alerts, and automate monthly ingestion via GitHub Actions or Airflow." |
