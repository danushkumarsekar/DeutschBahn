# Power BI Desktop Ready Kit — 3-Page Dashboard Guide

This guide builds a complete **3-page Power BI Desktop dashboard** matching the course structure (*Page 1: Overview — What happened? · Page 2: Drivers & Weather — Why did it happen? · Page 3: Data Quality — Can we trust it?*) in ~15 minutes.

---

## 1. Load Gold Tables into Power BI Desktop

Power BI Desktop reads **Parquet natively** (`Get Data -> Parquet`). Load these tables from `data/gold/`:

* **2 Fact Tables:**
  * `fact_train_stops.parquet` (2,048,628 rows, **25.5 MB**)
  * `fact_weather_daily.parquet` (527 rows, from MongoDB Open-Meteo JSON)
* **5 Conformed / Rail Dimensions:**
  * `dim_date.parquet` (31 rows)
  * `dim_time.parquet` (24 rows)
  * `dim_weather_city.parquet` (17 rows)
  * `dim_station.parquet` (131 rows)
  * `dim_train_service.parquet` (396 rows)
* **Supporting Pre-Aggregated Marts (for Page 2 Weather & Page 3 Data Quality):**
  * `gold_weather_delay_impact.parquet` (15 rows)
  * `gold_data_quality_summary.parquet` (3 rows)
  * `gold_quarantine_rule_breakdown.parquet` (4 rows)

*(Compact CSV copies of every table except the 2M-row fact are also in `data/gold/powerbi_csv/`.)*

---

## 2. Configure the 2-Fact Star Schema (Model View)

Create **single-direction (`1:*`) relationships** only. **Never connect `fact_train_stops` directly to `fact_weather_daily`** — they align through the shared conformed dimensions (`dim_date` and `dim_weather_city`):

| From (Dimension — `1`) | To (Fact — `*`) | Filter Direction |
| :--- | :--- | :--- |
| `dim_date[date_key]` | `fact_train_stops[date_key]` | Single |
| `dim_date[date_key]` | `fact_weather_daily[date_key]` | Single |
| `dim_weather_city[weather_city_key]` | `fact_train_stops[weather_city_key]` | Single |
| `dim_weather_city[weather_city_key]` | `fact_weather_daily[weather_city_key]` | Single |
| `dim_time[time_key]` | `fact_train_stops[time_key]` | Single |
| `dim_station[station_key]` | `fact_train_stops[station_key]` | Single |
| `dim_train_service[service_key]` | `fact_train_stops[service_key]` | Single |

**Required Power BI Polish:**
1. Right-click `dim_date` -> **Mark as date table** -> choose `calendar_date`.
2. In Table View, sort `dim_date[day_name]` by `day_of_week_num` and `dim_time[hour_label]` by `stop_hour`.
3. Paste all measures from [dax_measures.dax](file:///d:/Msc%20SRH/BI%20Project/dashboard/dax_measures.dax) into a blank `_Measures` table.
4. Add a `dim_train_service[service_category]` slicer and **Sync Slicers** across Pages 1 & 2.

---

## 3. Exact 3-Page Layout Blueprint

### Page 1 · Overview (*"What happened across Germany's rail network in July 2025?"*)
* **Top Slicers:** `dim_train_service[service_category]` (Tile) · `dim_station[station_tier]` · `dim_date[day_type]`
* **5 Headline KPI Cards (Verified Numbers):**
  1. `DB Punctuality % (<6m)` -> **81.0%** *(vs 80% target)*
  2. `Avg Active Delay (min)` -> **4.35 min**
  3. `Cancellation Rate %` -> **5.8%** *(117,816 stops)*
  4. `Severe Delay Rate % (>=15m)` -> **7.0%**
  5. `Total Stops` -> **2.05M**
* **Main Trend Chart (Line + Constant Reference Line):** Daily `DB Punctuality % (<6m)` and `Avg Active Delay (min)` across `dim_date[calendar_date]` with an **80% Target** dashed line. Title: *"Daily network punctuality hovered near 81%, dipping sharply on peak dry weekday corridors."*
* **Category Comparison Bar Chart:** Sorted horizontal bars showing `DB Punctuality % (<6m)` and `Cancellation Rate %` by `dim_train_service[service_category]`. Title: *"Long-Distance (53.3% punctual) trails S-Bahn (87.4%) by 34 percentage points."*

### Page 2 · Drivers & Weather Impact (*"Why did delays happen — hubs, rush hours, or rain?"*)
* **Chart 1 (Top-Left — Sorted Horizontal Bar):** Top 15 Most Delayed Hubs (`dim_station[station_name]`, filtered `[Total Stops] >= 20,000`) by `Avg Active Delay (min)` — highlights **Köln Hbf (7.84m)**, **Mannheim Hbf (6.88m)**, **Duisburg Hbf (6.73m)**.
* **Chart 2 (Top-Right — Polyglot Weather Impact Clustered Bar):** Using `gold_weather_delay_impact`, compare `Avg Active Delay (min)` and `DB Punctuality %` across `weather_condition` (`Dry (<1mm)` vs `Light Rain (1-5mm)` vs `Heavy Rain (>=5mm)`). Title: *"Dry July days averaged 4.81 min delay vs 3.92 min on Heavy Rain days — corridor congestion, not rain, drives delays."*
* **Chart 3 (Bottom-Left — Weekday x Hour Heatmap Matrix):** Rows = `dim_date[day_name]`, Columns = `dim_time[stop_hour]`, Values = `Avg Active Delay (min)` with conditional red/amber gradient exposing afternoon/evening knock-on cascades.
* **Chart 4 (Bottom-Right — Germany Bubble Map):** `dim_station[latitude]` & `longitude`, Bubble Size = `Total Stops`, Color Saturation = `Avg Active Delay (min)`.

### Page 3 · Data Quality & Trust (*"Can stakeholders trust every number?"*)
* **Top Trust KPI Cards:** `Total Bronze Rows Ingested` (**4.25M**) · `Timetable Join Coverage %` (**98.60%**) · `Weather City Polyglot Match` (**100.00%**) · `Automated pytest Suite` (**8/8 PASSED**).
* **Table Visual (Left):** Display `gold_data_quality_summary` (`source_name`, `source_store`, `bronze_rows`, `silver_rows`, `quarantine_rows`, `duplicates_removed`, `pass_rate_pct`, `reconciled`) proving **PASS** across all 3 polyglot sources.
* **Horizontal Bar Chart (Right):** Display `gold_quarantine_rule_breakdown` (`rule_name` vs `failed_rows`) showing `duplicate_timetable_snapshot_id` (**38,840**), `train_type_valid` (**3,307**), `delay_not_null` (**3,300**), and `delay_within_bounds` (**43**).
* **Footer Note:** *"Source: Deutsche Bahn July 2025 Actuals & Timetables (Amazon S3) + Open-Meteo Historical Weather API (MongoDB Atlas). Export PDF & screenshots of all 3 pages into `dashboard/` before final presentation."*
