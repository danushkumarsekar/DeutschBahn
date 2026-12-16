# Automated Data Quality & Reconciliation Report

> Auto-generated on **2026-12-16T21:24:10Z** | Object Storage: **`local`** | MongoDB: **`local`** | Runtime: **22.75s**

---

## 1. Polyglot Bronze Ingestion & Compression Audit

| Source | Store | Raw Format / Size | Bronze Artifact | Rows / Docs |
| :--- | :--- | ---: | :--- | ---: |
| **Source A:** Open-Meteo Weather API | MongoDB (`local`) | Nested JSON (17 German hubs) | `weather_raw.json` + MongoDB `weather_daily_raw` | 17 docs (527 city-days) |
| **Source B1:** `data-2025-07__3_.csv` | Amazon S3 (`local`) | 526.56 MB CSV | `actual_stops_raw.parquet` (54.41 MB, **9.7x smaller**) | 2,051,978 |
| **Source B2:** `data-2025-07__4_.csv` | Amazon S3 (`local`) | 1028.52 MB CSV | `planned_timetable_raw.parquet` (52.42 MB, **19.6x smaller**) | 2,193,262 |
| **Source C1:** `train_category_lookup.csv` | Config / S3 | < 0.01 MB CSV | `train_category_lookup.parquet` | 65 |
| **Source C2:** `station_city_weather_lookup.csv` | Config / S3 | < 0.01 MB CSV | `station_weather_lookup.parquet` | 107 |

---

## 2. Row-Count Reconciliation (Zero Silent Data Loss)

| Source | Bronze In | Silver Passed | Quarantined | Duplicates Removed | Reconciliation |
| :--- | ---: | ---: | ---: | ---: | :---: |
| **Actual Stops (CSV)** | 2,051,978 | 2,048,628 | 3,350 | 0 | **PASS** |
| **Planned Timetable (CSV)** | 2,193,262 | 2,154,422 | 0 | 38,840 | **PASS** |
| **Open-Meteo Weather (MongoDB JSON)** | 527 | 527 | 0 | 0 | **PASS** |

### Polyglot Join Coverage
* **Actual Stops -> Planned Timetable (`id`):** `2,019,890 / 2,048,628` (**98.60%**)
* **Actual Stops -> MongoDB Weather City (`station_name -> weather_city`):** `2,048,628 / 2,048,628` (**100.00%**)

---

## 3. Quarantine Breakdown by Validation Rule

| Validation Rule | Failed Row Count | % of Bronze Actuals |
| :--- | ---: | ---: |
| `train_type_valid` | 3,307 | 0.161% |
| `delay_not_null` | 3,300 | 0.161% |
| `delay_within_bounds` | 43 | 0.002% |
| `duplicate_timetable_snapshot_id` | 38,840 | 1.771% *(of planned)* |

---

## 4. Two-Fact Star Schema & Gold Reconciliation (DuckDB)

* **Fact 1 (`fact_train_stops`):** `2,048,628` rows (Matches Silver `2,048,628` -> **PASS**)
* **Fact 2 (`fact_weather_daily`):** `527` rows (Matches Silver Weather `527` -> **PASS**)
* **Conformed Dimensions:** `dim_date` (31), `dim_time` (24), `dim_weather_city` (17), `dim_station` (131), `dim_train_service` (396)
* **All 4 Analytical Gold Marts Reconciled Exactly to `fact_train_stops`:** **PASS**

---

## 5. Headline July 2025 Network & Weather Findings

| Metric | July 2025 Value | Definition |
| :--- | ---: | :--- |
| **Total Validated Stops** | **2,048,628** | Validated station stops in July 2025 |
| **DB Punctuality Rate (< 6 min)** | **81.03%** | Active stops with `delay_in_min < 6` |
| **Strict Punctuality Rate (< 3 min)** | **65.88%** | Active stops with `delay_in_min < 3` |
| **Cancellation Rate** | **5.75%** | Canceled stops (117,816) / total stops |
| **Severe Delay Rate (>= 15 min)** | **7.02%** | Active stops delayed >= 15 min |
| **Average Active Delay** | **4.35 min** | `SUM(active_delay_min) / SUM(active_stop_flag)` |

### Performance by Service Category
| Service Category | Total Stops | DB Punctuality (<6m) | Cancellation Rate | Avg Active Delay |
| :--- | ---: | ---: | ---: | ---: |
| Regional | 924,208 | 80.16% | 5.12% | 3.96 min |
| S-Bahn | 840,246 | 87.36% | 5.97% | 2.60 min |
| Long-Distance | 213,644 | 53.26% | 9.45% | 14.71 min |
| Replacement Bus | 70,158 | 97.26% | 0.22% | 0.41 min |
| Special / Charter | 372 | 68.72% | 3.76% | 6.80 min |

### Polyglot Insight: Weather Impact on Rail Punctuality (Dry vs. Rainy Days)
| Daily Weather Condition | Total Stops | DB Punctuality (<6m) | Cancellation Rate | Avg Active Delay |
| :--- | ---: | ---: | ---: | ---: |
| Dry (<1mm) | 884,923 | 79.49% | 6.35% | 4.81 min |
| Light Rain (1-5mm) | 619,043 | 81.89% | 5.04% | 4.08 min |
| Heavy Rain (>=5mm) | 544,662 | 82.52% | 5.59% | 3.92 min |

### Top 10 Most Delayed Major/Regional Hubs (>= 20,000 Stops)
| Station | State | Hub Tier | Total Stops | DB Punctuality (<6m) | Cancellation Rate | Avg Active Delay |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| Köln Hbf | North Rhine-Westphalia | Regional Hub (20k-50k) | 37,522 | 65.73% | 8.97% | 7.84 min |
| Mannheim Hbf | Baden-Wuerttemberg | Regional Hub (20k-50k) | 21,863 | 72.12% | 3.88% | 6.88 min |
| Duisburg Hbf | North Rhine-Westphalia | Regional Hub (20k-50k) | 24,849 | 71.43% | 6.10% | 6.73 min |
| Köln Messe/Deutz | North Rhine-Westphalia | Regional Hub (20k-50k) | 32,377 | 68.41% | 8.72% | 6.52 min |
| Essen Hbf | North Rhine-Westphalia | Regional Hub (20k-50k) | 26,848 | 72.34% | 6.78% | 6.52 min |
| Hamburg-Harburg | Hamburg | Regional Hub (20k-50k) | 24,766 | 73.78% | 6.97% | 6.01 min |
| Hannover Hbf | Lower Saxony | Regional Hub (20k-50k) | 29,291 | 76.12% | 4.42% | 5.89 min |
| Düsseldorf Hbf | North Rhine-Westphalia | Regional Hub (20k-50k) | 44,916 | 75.01% | 6.01% | 5.76 min |
| München Hbf | Bavaria | Major Hub (50k+) | 67,931 | 71.64% | 6.90% | 5.38 min |
| Karlsruhe Hbf | Baden-Wuerttemberg | Regional Hub (20k-50k) | 23,329 | 76.50% | 3.88% | 5.26 min |
