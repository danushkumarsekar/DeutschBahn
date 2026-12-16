"""Generate two 300-DPI diagrams for README, Miro, and Slides:
  1. docs/architecture_diagram.png — Unique 3-Tier Polyglot Lakehouse Blueprint
  2. docs/star_schema_diagram.png  — Two-Fact Kimball Star Schema with Conformed Dims
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

DOCS_DIR = Path(__file__).resolve().parents[1] / "docs"


def _box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    body: str,
    edge: str,
    fill: str,
    header_fill: str,
    title_color: str = "#ffffff",
    body_color: str = "#1e293b",
    title_size: float = 9.2,
    body_size: float = 7.9,
    header_h: float = 0.38,
) -> None:
    card = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.12",
        linewidth=1.5,
        edgecolor=edge,
        facecolor=fill,
        zorder=3,
    )
    ax.add_patch(card)
    header = FancyBboxPatch(
        (x, y + h - header_h),
        w,
        header_h,
        boxstyle="round,pad=0.02,rounding_size=0.10",
        linewidth=0,
        facecolor=header_fill,
        zorder=4,
    )
    ax.add_patch(header)
    ax.text(
        x + w / 2,
        y + h - header_h / 2,
        title,
        ha="center",
        va="center",
        fontsize=title_size,
        fontweight="bold",
        color=title_color,
        zorder=5,
    )
    ax.text(
        x + 0.14,
        y + (h - header_h) / 2,
        body,
        ha="left",
        va="center",
        fontsize=body_size,
        color=body_color,
        linespacing=1.35,
        zorder=5,
    )


def _tier_bg(ax, x: float, y: float, w: float, h: float, label: str, tint: str, border: str) -> None:
    bg = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.04,rounding_size=0.16",
        linewidth=1.2,
        edgecolor=border,
        facecolor=tint,
        zorder=1,
    )
    ax.add_patch(bg)
    ax.text(
        x + 0.16,
        y + h - 0.16,
        label,
        ha="left",
        va="top",
        fontsize=8.3,
        fontweight="bold",
        color=border,
        zorder=2,
    )


def _arrow(
    ax,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str = "#334155",
    label: str = "",
    lx: float | None = None,
    ly: float | None = None,
    dashed: bool = False,
) -> None:
    arr = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        arrowstyle="-|>,head_length=6,head_width=3.8",
        linewidth=1.55,
        color=color,
        linestyle="--" if dashed else "-",
        zorder=6,
    )
    ax.add_patch(arr)
    if label:
        tx = (x1 + x2) / 2 if lx is None else lx
        ty = (y1 + y2) / 2 if ly is None else ly
        ax.text(
            tx,
            ty,
            label,
            ha="center",
            va="center",
            fontsize=7.4,
            fontweight="bold",
            color=color,
            bbox=dict(boxstyle="round,pad=0.20", facecolor="#ffffff", edgecolor=color, lw=0.8),
            zorder=7,
        )


def build_architecture_diagram() -> Path:
    fig, ax = plt.subplots(figsize=(14.8, 9.4), dpi=300)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 14.8)
    ax.set_ylim(0, 9.4)
    ax.axis("off")

    ax.text(
        0.35,
        8.98,
        "Deutsche Bahn Rail & Weather Polyglot Lakehouse · 3-Tier Architecture",
        fontsize=15.5,
        fontweight="bold",
        color="#0f172a",
        ha="left",
        va="center",
    )
    ax.text(
        0.35,
        8.62,
        "July 2025 (4.24M Rail Rows + 17 German Weather Hubs)  |  Amazon S3 + MongoDB Atlas + Polars + DuckDB -> 3-Page Power BI  |  ~23s",
        fontsize=9.0,
        color="#475569",
        ha="left",
        va="center",
    )

    # ==========================================================================
    # TIER 1: POLYGLOT SOURCES & BRONZE INGESTION
    # ==========================================================================
    _tier_bg(ax, 0.35, 6.18, 10.75, 2.10, "TIER 1 · POLYGLOT DATA SOURCES & RAW BRONZE LANDING", "#eef2ff", "#3730a3")

    _box(
        ax,
        0.58,
        6.35,
        3.00,
        1.48,
        "Source A · Open-Meteo API",
        "• Free Historical Weather JSON\n• 17 German hub cities x 31 days\n• Rain, wind, temp (527 city-days)\n• Lands in Bronze + MongoDB Atlas",
        edge="#047857",
        fill="#ecfdf5",
        header_fill="#047857",
        body_size=7.6,
    )
    _box(
        ax,
        3.82,
        6.35,
        3.25,
        1.48,
        "Source B · DB Rail CSVs (2 Files)",
        "• Actual Stops: 527 MB (2.05M rows)\n• Planned Timetable: 1.03 GB (2.19M)\n• Delays, cancellations, 241 operators\n• + Source C: 2 Config Lookups (glue)",
        edge="#4338ca",
        fill="#ffffff",
        header_fill="#4338ca",
        body_size=7.6,
    )
    _box(
        ax,
        7.85,
        6.35,
        3.02,
        1.48,
        "Bronze Raw Parquet (Polars)",
        "• Immutable ZSTD Parquet snapshots\n• 1.55 GB -> 102 MiB (14.5x smaller)\n• Raw weather_raw.json preserved\n• Audit cols: _ingested_at & source",
        edge="#1e3a8a",
        fill="#ffffff",
        header_fill="#1e3a8a",
        body_size=7.6,
    )

    ax.text(3.70, 7.09, "+", ha="center", va="center", fontsize=14, fontweight="bold", color="#3730a3", zorder=6)
    _arrow(ax, 7.07, 7.09, 7.85, 7.09, color="#1e3a8a", label="Lazy\nIngest", lx=7.46, ly=7.09)

    # ==========================================================================
    # TIER 2: QUALITY GATE, QUARANTINE, SILVER & DUCKDB 2-FACT GOLD
    # ==========================================================================
    _tier_bg(ax, 0.35, 3.00, 10.75, 2.75, "TIER 2 · QUALITY GATE, POLYGLOT SILVER & DUCKDB 2-FACT GOLD WAREHOUSE", "#f0fdfa", "#0f766e")

    _box(
        ax,
        0.58,
        3.20,
        2.85,
        2.12,
        "Polars & Mongo Quality Gate",
        "• Reads S3/Bronze + MongoDB JSON\n• Dedupe timetable (38,840 dupes)\n• 6 Rail DQ rules + 4 Weather rules\n• Polyglot join via config/ lookups:\n  98.60% timetable | 100% weather",
        edge="#0f766e",
        fill="#ffffff",
        header_fill="#0f766e",
        body_size=7.6,
    )
    _box(
        ax,
        3.98,
        4.38,
        2.88,
        0.95,
        "Quarantine Parquet",
        "• 3,350 failed stops + 38,840 dupes\n• Explicit failed_rules reason tags",
        edge="#b91c1c",
        fill="#fef2f2",
        header_fill="#b91c1c",
        header_h=0.33,
        body_size=7.6,
    )
    _box(
        ax,
        3.98,
        3.20,
        2.88,
        1.02,
        "Silver Parquet (Clean)",
        "• 2,048,628 validated rail stops\n• 527 clean city-day weather rows",
        edge="#0d9488",
        fill="#ffffff",
        header_fill="#0d9488",
        header_h=0.33,
        body_size=7.6,
    )
    _box(
        ax,
        7.55,
        3.20,
        3.32,
        2.12,
        "DuckDB Gold 2-Fact Star Schema",
        "• sql/gold_star_schema.sql -> DuckDB\n• Fact 1: fact_train_stops (2.05M, 25 MB)\n• Fact 2: fact_weather_daily (527 rows)\n• 5 Conformed Dims (Date, Time, Station,\n  Weather City, Service) + 6 KPI/DQ Marts",
        edge="#0369a1",
        fill="#ffffff",
        header_fill="#0369a1",
        body_size=7.5,
    )

    # Clean orthogonal stepped connector Tier 1 -> Tier 2 (stays in gap y=5.96)
    ax.plot([9.36, 9.36, 2.00], [6.35, 5.96, 5.96], color="#0f766e", lw=1.6, zorder=6)
    _arrow(ax, 2.00, 5.96, 2.00, 5.32, color="#0f766e")
    ax.text(
        5.68,
        5.96,
        "Bronze Parquet + MongoDB JSON -> Validate & Join",
        ha="center",
        va="center",
        fontsize=7.5,
        fontweight="bold",
        color="#0f766e",
        bbox=dict(boxstyle="round,pad=0.20", facecolor="#ffffff", edgecolor="#0f766e", lw=0.8),
        zorder=7,
    )

    _arrow(ax, 3.43, 4.70, 3.98, 4.84, color="#b91c1c", label="Fail", lx=3.70, ly=5.00)
    _arrow(ax, 3.43, 3.82, 3.98, 3.70, color="#0d9488", label="Pass", lx=3.70, ly=3.46)
    _arrow(ax, 6.86, 3.70, 7.55, 4.00, color="#0369a1", label="DuckDB\nSQL", lx=7.20, ly=3.52)

    # ==========================================================================
    # TIER 3: 3-PAGE POWER BI DESKTOP & EXECUTIVE INSIGHTS
    # ==========================================================================
    _tier_bg(ax, 0.35, 0.35, 10.75, 2.22, "TIER 3 · 3-PAGE POWER BI DESKTOP DASHBOARD & STAKEHOLDER DECISIONS", "#fffbeb", "#b45309")

    _box(
        ax,
        0.58,
        0.55,
        4.95,
        1.62,
        "Power BI Desktop · 3-Page Semantic Model",
        "• Page 1 (Overview): 5 SUM/SUM DAX KPIs, daily trend vs 80% target\n• Page 2 (Drivers & Weather): Top hubs, rush-hour heatmap & Dry vs Rain\n• Page 3 (Data Quality): Quarantine breakdown & reconciliation table\n• Marked dim_date table · Single-direction 1:* Star Schema joins",
        edge="#d97706",
        fill="#ffffff",
        header_fill="#d97706",
        body_size=7.6,
    )
    _box(
        ax,
        6.12,
        0.55,
        4.75,
        1.62,
        "Key Findings for DB Operations Planners",
        "• Headline: 81.03% Punctual | 4.35m Delay | 5.75% Canceled\n• Long-Distance Crisis: 53.26% Punctual (14.71m delay, 9.45% canceled)\n• Weather Finding: Dry days (4.81m delay) > Heavy Rain (3.92m) — proves\n  structural congestion (Köln Hbf 7.84m, NRW), not July rain, drives delays",
        edge="#92400e",
        fill="#ffffff",
        header_fill="#92400e",
        body_size=7.6,
    )

    ax.plot([9.20, 9.20, 3.05], [3.20, 2.78, 2.78], color="#b45309", lw=1.6, zorder=6)
    _arrow(ax, 3.05, 2.78, 3.05, 2.17, color="#b45309")
    ax.text(
        6.12,
        2.78,
        "Gold Parquet + Power BI CSVs + DAX Kit",
        ha="center",
        va="center",
        fontsize=7.5,
        fontweight="bold",
        color="#b45309",
        bbox=dict(boxstyle="round,pad=0.20", facecolor="#ffffff", edgecolor="#b45309", lw=0.8),
        zorder=7,
    )
    _arrow(ax, 5.53, 1.36, 6.12, 1.36, color="#92400e")

    # ==========================================================================
    # RIGHT RAIL: POLYGLOT CLOUD STORES (S3 + MONGODB ATLAS) & AUDIT
    # ==========================================================================
    _tier_bg(ax, 11.40, 0.35, 3.05, 7.93, "POLYGLOT CLOUD & AUDIT RAIL", "#f1f5f9", "#334155")

    _box(
        ax,
        11.60,
        5.90,
        2.65,
        1.98,
        "Amazon S3 Cloud Lake",
        "• CLI: --storage local | s3\n• s3://db-rail-lakehouse/\n  ├─ bronze/ (102 MiB)\n  ├─ silver/ (92 MiB)\n  ├─ quarantine/ (0.2 MiB)\n  └─ gold/ (115 MiB w/ DB)\n• ~310 MiB (~6% of Free Tier)",
        edge="#ea580c",
        fill="#fff7ed",
        header_fill="#ea580c",
        header_h=0.35,
        body_size=7.4,
    )
    _box(
        ax,
        11.60,
        3.95,
        2.65,
        1.72,
        "MongoDB Atlas (NoSQL)",
        "• CLI: --mongo local | atlas\n• Collection: weather_daily_raw\n• 17 nested JSON city docs\n• Preserves Open-Meteo daily\n  arrays & units natively\n• Idempotent upsert on _id",
        edge="#047857",
        fill="#ecfdf5",
        header_fill="#047857",
        header_h=0.35,
        body_size=7.4,
    )
    _box(
        ax,
        11.60,
        2.05,
        2.65,
        1.68,
        "Automated Audit & pytest",
        "• 8/8 pytest checks pass\n• Zero Silent Loss across all\n  3 sources (Rail, Plan, Weather)\n• Silver == 2 Facts == 4 Marts\n• data_quality_report.md",
        edge="#0f172a",
        fill="#ffffff",
        header_fill="#0f172a",
        header_h=0.35,
        body_size=7.4,
    )
    _box(
        ax,
        11.60,
        0.55,
        2.65,
        1.28,
        "Governance & GitHub",
        "• ADR-001/002 · Zero PII (GDPR)\n• Premortem Risk & AI-Use Log\n• Clean step-by-step Git commits",
        edge="#475569",
        fill="#ffffff",
        header_fill="#475569",
        header_h=0.33,
        body_size=7.4,
    )

    _arrow(ax, 10.87, 7.09, 11.60, 7.09, color="#ea580c", dashed=True)
    _arrow(ax, 10.87, 4.75, 11.60, 4.75, color="#047857", dashed=True)
    _arrow(ax, 10.87, 3.60, 11.60, 2.95, color="#0f172a", dashed=True)
    _arrow(ax, 10.87, 1.25, 11.60, 1.25, color="#475569", dashed=True)

    out = DOCS_DIR / "architecture_diagram.png"
    plt.tight_layout(pad=0.25)
    plt.savefig(out, dpi=300, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Generated -> {out}")
    return out


def build_star_schema_diagram() -> Path:
    """Generate a clean 300-DPI 2-Fact Kimball Star Schema diagram for README & Slides."""
    fig, ax = plt.subplots(figsize=(13.5, 8.2), dpi=300)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 13.5)
    ax.set_ylim(0, 8.2)
    ax.axis("off")

    ax.text(
        0.4,
        7.80,
        "Gold Layer · Two-Fact Polyglot Kimball Star Schema (DuckDB & Power BI)",
        fontsize=15,
        fontweight="bold",
        color="#0f172a",
        ha="left",
        va="center",
    )
    ax.text(
        0.4,
        7.44,
        "Conformed Dimensions (dim_date & dim_weather_city) connect Rail Stops and Daily Weather · Facts NEVER join directly",
        fontsize=9.2,
        color="#475569",
        ha="left",
        va="center",
    )

    # Top Conformed Dimensions (shared by BOTH facts)
    _box(
        ax,
        3.40,
        5.55,
        3.15,
        1.52,
        "dim_date (Conformed · 31 rows)",
        "PK  date_key (YYYYMMDD)\n     calendar_date (Date Table)\n     day_name, day_of_week_num\n     day_type (Weekday/Weekend)",
        edge="#0f766e",
        fill="#f0fdfa",
        header_fill="#0f766e",
        body_size=8.0,
    )
    _box(
        ax,
        7.10,
        5.55,
        3.35,
        1.52,
        "dim_weather_city (Conformed · 17 rows)",
        "PK  weather_city_key\n     weather_city (Polyglot Glue)\n     latitude, longitude\n     stations_in_region",
        edge="#047857",
        fill="#ecfdf5",
        header_fill="#047857",
        body_size=8.0,
    )

    # Fact Tables (center row)
    _box(
        ax,
        3.10,
        2.35,
        3.95,
        2.55,
        "fact_train_stops (Fact 1 · 2,048,628 rows)",
        "Grain: 1 validated train stop at 1 station\nFK  date_key, time_key, station_key\nFK  weather_city_key, service_key\n     delay_in_min, active_delay_min\n     stop_count, active_stop_flag\n     canceled_flag, punctual_db_flag\n     punctual_3m_flag, severe_delay_15m_flag",
        edge="#1d4ed8",
        fill="#eff6ff",
        header_fill="#1d4ed8",
        body_size=7.9,
    )
    _box(
        ax,
        8.25,
        2.55,
        4.10,
        2.35,
        "fact_weather_daily (Fact 2 · 527 rows)",
        "Grain: 1 German weather city x 1 calendar date\nFK  date_key, weather_city_key\n     precipitation_mm, rain_mm\n     wind_max_kmh, temp_max_c, temp_min_c\n     weather_condition (Dry/Light/Heavy Rain)\n     rainy_day_flag, windy_day_flag",
        edge="#b45309",
        fill="#fffbeb",
        header_fill="#b45309",
        body_size=7.9,
    )

    # Left & Bottom Rail-Specific Dimensions
    _box(
        ax,
        0.35,
        3.95,
        2.25,
        1.65,
        "dim_time (24 rows)",
        "PK  time_key (0..23)\n     stop_hour\n     hour_label\n     time_band (Peak)",
        edge="#4338ca",
        fill="#eef2ff",
        header_fill="#4338ca",
        body_size=7.9,
    )
    _box(
        ax,
        0.35,
        1.70,
        2.25,
        1.90,
        "dim_station (131 rows)",
        "PK  station_key\n     eva, station_name\n     state, weather_city\n     latitude, longitude\n     station_tier (Hub)",
        edge="#4338ca",
        fill="#eef2ff",
        header_fill="#4338ca",
        body_size=7.9,
    )
    _box(
        ax,
        3.40,
        0.35,
        3.45,
        1.48,
        "dim_train_service (396 rows)",
        "PK  service_key\n     train_type, service_category\n     operator_group, operator_code\n     train_filter_flags",
        edge="#4338ca",
        fill="#eef2ff",
        header_fill="#4338ca",
        body_size=7.9,
    )

    # Note box bottom right
    _box(
        ax,
        8.25,
        0.35,
        4.10,
        1.48,
        "Power BI Semantic Layer & Marts",
        "• 4 Rail/Weather KPI Marts + 2 DQ Marts\n• All ratios use DIVIDE(SUM, SUM) DAX\n• Single-direction 1:* filter propagation\n• 100% Silver == Fact == Mart reconciliation",
        edge="#334155",
        fill="#f1f5f9",
        header_fill="#334155",
        body_size=7.9,
    )

    # Relationships (1 -> *)
    _arrow(ax, 4.70, 5.55, 4.70, 4.90, color="#0f766e", label="1 : *", lx=4.70, ly=5.22)
    _arrow(ax, 6.20, 5.55, 9.45, 4.90, color="#0f766e", label="1 : *", lx=7.65, ly=5.26)
    _arrow(ax, 7.80, 5.55, 6.45, 4.90, color="#047857", label="1 : *", lx=6.88, ly=5.22)
    _arrow(ax, 9.60, 5.55, 10.30, 4.90, color="#047857", label="1 : *", lx=10.22, ly=5.22)

    _arrow(ax, 2.60, 4.55, 3.10, 4.30, color="#4338ca", label="1:*", lx=2.84, ly=4.68)
    _arrow(ax, 2.60, 2.75, 3.10, 2.95, color="#4338ca", label="1:*", lx=2.84, ly=2.55)
    _arrow(ax, 5.10, 1.83, 5.10, 2.35, color="#4338ca", label="1 : *", lx=5.10, ly=2.09)

    out = DOCS_DIR / "star_schema_diagram.png"
    plt.tight_layout(pad=0.25)
    plt.savefig(out, dpi=300, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Generated -> {out}")
    return out


if __name__ == "__main__":
    build_architecture_diagram()
    build_star_schema_diagram()
