-- ==============================================================================
-- Gold Layer: 2-Fact Polyglot Kimball Star Schema & KPI Marts (DuckDB SQL)
--
-- Shared Conformed Dimensions:
--   1. dim_date          (31 days of July 2025 — Mark as Date Table in Power BI)
--   2. dim_time          (24 hours + operational rush-hour time bands)
--   3. dim_weather_city  (17 German weather hub regions — shared polyglot glue)
--   4. dim_station       (131 EVA station codes with hub tier, state & coords)
--   5. dim_train_service (396 train_type x operator combinations)
--
-- Fact Tables (NEVER connect facts directly to each other; join via shared dims):
--   1. fact_train_stops   (Grain: 1 validated train stop at 1 station)
--   2. fact_weather_daily (Grain: 1 German weather hub city x 1 calendar date)
-- ==============================================================================

-- 1. Conformed Dimension: dim_date
CREATE OR REPLACE TABLE dim_date AS
WITH distinct_dates AS (
    SELECT DISTINCT stop_date, day_of_week_num, is_weekend FROM v_silver_stops
    UNION
    SELECT DISTINCT weather_date AS stop_date,
           EXTRACT(ISODOW FROM weather_date)::INTEGER AS day_of_week_num,
           (EXTRACT(ISODOW FROM weather_date) >= 6) AS is_weekend
    FROM v_silver_weather
)
SELECT
    CAST(strftime(stop_date, '%Y%m%d') AS INTEGER) AS date_key,
    stop_date AS calendar_date,
    day_of_week_num::INTEGER AS day_of_week_num,
    CASE day_of_week_num
        WHEN 1 THEN 'Monday'
        WHEN 2 THEN 'Tuesday'
        WHEN 3 THEN 'Wednesday'
        WHEN 4 THEN 'Thursday'
        WHEN 5 THEN 'Friday'
        WHEN 6 THEN 'Saturday'
        WHEN 7 THEN 'Sunday'
    END AS day_name,
    CASE WHEN is_weekend THEN 'Weekend' ELSE 'Weekday' END AS day_type,
    is_weekend
FROM distinct_dates
ORDER BY date_key;

-- 2. Dimension: dim_time (Hour of Day)
CREATE OR REPLACE TABLE dim_time AS
SELECT DISTINCT
    stop_hour::INTEGER AS time_key,
    stop_hour::INTEGER AS stop_hour,
    LPAD(CAST(stop_hour AS VARCHAR), 2, '0') || ':00' AS hour_label,
    time_band
FROM v_silver_stops
ORDER BY time_key;

-- 3. Conformed Dimension: dim_weather_city (Shared Polyglot Glue between Rail & Weather)
CREATE OR REPLACE TABLE dim_weather_city AS
WITH city_stations AS (
    SELECT
        weather_city,
        COUNT(DISTINCT station_name)::INTEGER AS stations_in_region
    FROM v_silver_stops
    GROUP BY weather_city
)
SELECT
    ROW_NUMBER() OVER (ORDER BY w.weather_city)::INTEGER AS weather_city_key,
    w.weather_city,
    ANY_VALUE(w.latitude) AS latitude,
    ANY_VALUE(w.longitude) AS longitude,
    COALESCE(ANY_VALUE(cs.stations_in_region), 0)::INTEGER AS stations_in_region
FROM v_silver_weather w
LEFT JOIN city_stations cs ON w.weather_city = cs.weather_city
GROUP BY w.weather_city
ORDER BY weather_city_key;

-- 4. Dimension: dim_station (1 row per EVA code)
CREATE OR REPLACE TABLE dim_station AS
WITH eva_counts AS (
    SELECT
        eva,
        ANY_VALUE(station_name) AS station_name,
        ANY_VALUE(xml_station_name) AS xml_station_name,
        ANY_VALUE(weather_city) AS weather_city,
        ANY_VALUE(state) AS state,
        ANY_VALUE(latitude) AS latitude,
        ANY_VALUE(longitude) AS longitude,
        COUNT(*) AS eva_monthly_stops
    FROM v_silver_stops
    GROUP BY eva
),
station_totals AS (
    SELECT
        station_name,
        SUM(eva_monthly_stops) AS station_total_stops
    FROM eva_counts
    GROUP BY station_name
)
SELECT
    ROW_NUMBER() OVER (ORDER BY e.eva)::INTEGER AS station_key,
    e.eva,
    e.station_name,
    e.xml_station_name,
    e.weather_city,
    e.state,
    e.latitude,
    e.longitude,
    e.eva_monthly_stops::BIGINT AS total_monthly_stops,
    t.station_total_stops::BIGINT AS hub_total_monthly_stops,
    CASE
        WHEN t.station_total_stops >= 50000 THEN 'Major Hub (50k+)'
        WHEN t.station_total_stops >= 20000 THEN 'Regional Hub (20k-50k)'
        WHEN t.station_total_stops >= 5000  THEN 'Medium Station (5k-20k)'
        ELSE 'Local Station (<5k)'
    END AS station_tier
FROM eva_counts e
INNER JOIN station_totals t ON e.station_name = t.station_name
ORDER BY station_key;

-- 5. Dimension: dim_train_service
CREATE OR REPLACE TABLE dim_train_service AS
WITH distinct_services AS (
    SELECT DISTINCT
        train_type,
        service_category,
        operator_group,
        operator_code,
        train_filter_flags
    FROM v_silver_stops
)
SELECT
    ROW_NUMBER() OVER (
        ORDER BY service_category, train_type, operator_code, train_filter_flags
    )::INTEGER AS service_key,
    train_type,
    service_category,
    operator_group,
    operator_code,
    train_filter_flags
FROM distinct_services
ORDER BY service_key;

-- 6. Fact Table 1: fact_train_stops (Grain: 1 validated train stop at 1 station)
CREATE OR REPLACE TABLE fact_train_stops AS
SELECT
    s.id AS stop_id,
    CAST(strftime(s.stop_date, '%Y%m%d') AS INTEGER) AS date_key,
    s.stop_hour::INTEGER AS time_key,
    st.station_key,
    wc.weather_city_key,
    sv.service_key,
    s.train_number,
    s.line_number,
    s.planned_platform,
    s.delay_bucket,
    s.has_timetable_match,
    s.is_replacement_train,
    s.is_additional_stop,
    s.delay_in_min::INTEGER AS delay_in_min,
    CASE WHEN s.is_canceled THEN 0 ELSE s.delay_in_min END::INTEGER AS active_delay_min,
    1::TINYINT AS stop_count,
    CASE WHEN s.is_canceled THEN 0 ELSE 1 END::TINYINT AS active_stop_flag,
    CASE WHEN s.is_canceled THEN 1 ELSE 0 END::TINYINT AS canceled_flag,
    CASE WHEN s.is_punctual_db THEN 1 ELSE 0 END::TINYINT AS punctual_db_flag,
    CASE WHEN s.is_punctual_strict_3m THEN 1 ELSE 0 END::TINYINT AS punctual_3m_flag,
    CASE WHEN s.is_severely_delayed_15m THEN 1 ELSE 0 END::TINYINT AS severe_delay_15m_flag,
    GREATEST(s.arrival_route_stops, s.departure_route_stops)::INTEGER AS planned_route_stops
FROM v_silver_stops s
INNER JOIN dim_station st ON s.eva = st.eva
INNER JOIN dim_weather_city wc ON s.weather_city = wc.weather_city
INNER JOIN dim_train_service sv
    ON s.train_type = sv.train_type
   AND s.service_category = sv.service_category
   AND s.operator_group = sv.operator_group
   AND s.operator_code = sv.operator_code
   AND s.train_filter_flags = sv.train_filter_flags;

-- 7. Fact Table 2: fact_weather_daily (Grain: 1 weather hub city x 1 calendar date)
CREATE OR REPLACE TABLE fact_weather_daily AS
SELECT
    CAST(strftime(w.weather_date, '%Y%m%d') AS INTEGER) AS date_key,
    wc.weather_city_key,
    w.weather_city,
    w.weather_date AS calendar_date,
    w.weather_code,
    w.temp_max_c,
    w.temp_min_c,
    w.precipitation_mm,
    w.rain_mm,
    w.wind_max_kmh,
    w.weather_condition,
    CASE WHEN w.is_rainy_day THEN 1 ELSE 0 END::TINYINT AS rainy_day_flag,
    CASE WHEN w.is_heavy_rain_day THEN 1 ELSE 0 END::TINYINT AS heavy_rain_day_flag,
    CASE WHEN w.is_windy_day THEN 1 ELSE 0 END::TINYINT AS windy_day_flag
FROM v_silver_weather w
INNER JOIN dim_weather_city wc ON w.weather_city = wc.weather_city
ORDER BY date_key, weather_city_key;

-- 8. Gold Mart 1: Station Daily KPI (includes daily weather attributes for Page 1 & 2)
CREATE OR REPLACE TABLE gold_station_daily_kpi AS
SELECT
    d.calendar_date,
    d.day_name,
    d.day_type,
    st.station_key,
    st.eva,
    st.station_name,
    st.state,
    st.weather_city,
    st.station_tier,
    w.weather_condition,
    w.precipitation_mm,
    w.wind_max_kmh,
    SUM(f.stop_count)::BIGINT AS total_stops,
    SUM(f.active_stop_flag)::BIGINT AS active_stops,
    SUM(f.canceled_flag)::BIGINT AS canceled_stops,
    SUM(f.punctual_db_flag)::BIGINT AS punctual_db_stops,
    SUM(f.punctual_3m_flag)::BIGINT AS punctual_3m_stops,
    SUM(f.severe_delay_15m_flag)::BIGINT AS severe_delay_15m_stops,
    SUM(f.active_delay_min)::BIGINT AS total_active_delay_min,
    ROUND(100.0 * SUM(f.punctual_db_flag) / NULLIF(SUM(f.active_stop_flag), 0), 2) AS punctuality_db_pct,
    ROUND(100.0 * SUM(f.canceled_flag) / NULLIF(SUM(f.stop_count), 0), 2) AS cancellation_rate_pct,
    ROUND(1.0 * SUM(f.active_delay_min) / NULLIF(SUM(f.active_stop_flag), 0), 2) AS avg_delay_active_min
FROM fact_train_stops f
INNER JOIN dim_date d ON f.date_key = d.date_key
INNER JOIN dim_station st ON f.station_key = st.station_key
INNER JOIN fact_weather_daily w ON f.date_key = w.date_key AND f.weather_city_key = w.weather_city_key
GROUP BY ALL
ORDER BY d.calendar_date, total_stops DESC;

-- 9. Gold Mart 2: Service x Hour KPI (Rush-hour bottleneck heatmap)
CREATE OR REPLACE TABLE gold_service_hourly_kpi AS
SELECT
    sv.service_category,
    sv.train_type,
    d.day_of_week_num,
    d.day_name,
    d.day_type,
    t.stop_hour,
    t.time_band,
    SUM(f.stop_count)::BIGINT AS total_stops,
    SUM(f.active_stop_flag)::BIGINT AS active_stops,
    SUM(f.canceled_flag)::BIGINT AS canceled_stops,
    SUM(f.punctual_db_flag)::BIGINT AS punctual_db_stops,
    SUM(f.punctual_3m_flag)::BIGINT AS punctual_3m_stops,
    SUM(f.severe_delay_15m_flag)::BIGINT AS severe_delay_15m_stops,
    SUM(f.active_delay_min)::BIGINT AS total_active_delay_min,
    ROUND(100.0 * SUM(f.punctual_db_flag) / NULLIF(SUM(f.active_stop_flag), 0), 2) AS punctuality_db_pct,
    ROUND(100.0 * SUM(f.canceled_flag) / NULLIF(SUM(f.stop_count), 0), 2) AS cancellation_rate_pct,
    ROUND(1.0 * SUM(f.active_delay_min) / NULLIF(SUM(f.active_stop_flag), 0), 2) AS avg_delay_active_min
FROM fact_train_stops f
INNER JOIN dim_train_service sv ON f.service_key = sv.service_key
INNER JOIN dim_date d ON f.date_key = d.date_key
INNER JOIN dim_time t ON f.time_key = t.time_key
GROUP BY ALL
ORDER BY sv.service_category, d.day_of_week_num, t.stop_hour;

-- 10. Gold Mart 3: Operator Leaderboard
CREATE OR REPLACE TABLE gold_operator_performance AS
SELECT
    sv.operator_code,
    sv.service_category,
    COUNT(DISTINCT f.station_key)::INTEGER AS stations_served,
    SUM(f.stop_count)::BIGINT AS total_stops,
    SUM(f.active_stop_flag)::BIGINT AS active_stops,
    SUM(f.canceled_flag)::BIGINT AS canceled_stops,
    SUM(f.punctual_db_flag)::BIGINT AS punctual_db_stops,
    SUM(f.severe_delay_15m_flag)::BIGINT AS severe_delay_15m_stops,
    SUM(f.active_delay_min)::BIGINT AS total_active_delay_min,
    ROUND(100.0 * SUM(f.punctual_db_flag) / NULLIF(SUM(f.active_stop_flag), 0), 2) AS punctuality_db_pct,
    ROUND(100.0 * SUM(f.canceled_flag) / NULLIF(SUM(f.stop_count), 0), 2) AS cancellation_rate_pct,
    ROUND(1.0 * SUM(f.active_delay_min) / NULLIF(SUM(f.active_stop_flag), 0), 2) AS avg_delay_active_min
FROM fact_train_stops f
INNER JOIN dim_train_service sv ON f.service_key = sv.service_key
GROUP BY ALL
ORDER BY total_stops DESC;

-- 11. Gold Mart 4: Polyglot Weather Impact on Rail Reliability (Dry vs Rain vs Heavy Rain)
CREATE OR REPLACE TABLE gold_weather_delay_impact AS
SELECT
    w.weather_condition,
    sv.service_category,
    COUNT(DISTINCT (f.date_key, f.weather_city_key))::INTEGER AS city_days_observed,
    SUM(f.stop_count)::BIGINT AS total_stops,
    SUM(f.active_stop_flag)::BIGINT AS active_stops,
    SUM(f.canceled_flag)::BIGINT AS canceled_stops,
    SUM(f.punctual_db_flag)::BIGINT AS punctual_db_stops,
    SUM(f.severe_delay_15m_flag)::BIGINT AS severe_delay_15m_stops,
    SUM(f.active_delay_min)::BIGINT AS total_active_delay_min,
    ROUND(100.0 * SUM(f.punctual_db_flag) / NULLIF(SUM(f.active_stop_flag), 0), 2) AS punctuality_db_pct,
    ROUND(100.0 * SUM(f.canceled_flag) / NULLIF(SUM(f.stop_count), 0), 2) AS cancellation_rate_pct,
    ROUND(1.0 * SUM(f.active_delay_min) / NULLIF(SUM(f.active_stop_flag), 0), 2) AS avg_delay_active_min
FROM fact_train_stops f
INNER JOIN dim_train_service sv ON f.service_key = sv.service_key
INNER JOIN fact_weather_daily w
    ON f.date_key = w.date_key AND f.weather_city_key = w.weather_city_key
GROUP BY ALL
ORDER BY sv.service_category, w.weather_condition;
