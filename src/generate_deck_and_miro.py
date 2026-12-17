"""Generate:
  1. docs/Deutsche_Bahn_Polyglot_Lakehouse_Presentation.pptx  (10-slide deck + speaker notes)
  2. docs/miro_board_canvas.png                               (300-DPI Miro master canvas)
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DASH = ROOT / "dashboard"

# Clean executive color palette
NAVY = RGBColor(15, 23, 42)       # #0f172a
SLATE = RGBColor(51, 65, 85)      # #334155
MUTED = RGBColor(100, 116, 139)   # #64748b
TEAL = RGBColor(15, 118, 110)     # #0f766e
BLUE = RGBColor(29, 78, 216)      # #1d4ed8
AMBER = RGBColor(180, 83, 9)      # #b45309
RED = RGBColor(185, 28, 28)       # #b91c1c
LIGHT_BG = RGBColor(248, 250, 252)
CARD_BG = RGBColor(255, 255, 255)
BORDER = RGBColor(203, 213, 225)
WHITE = RGBColor(255, 255, 255)


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_header(slide, title: str, subtitle: str = "", page_num: int | None = None) -> None:
    # Top slim accent bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.10))
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.28), Inches(11.6), Inches(0.65))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = NAVY

    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.size = Pt(12.5)
        p2.font.color.rgb = MUTED
        p2.space_before = Pt(3)

    if page_num is not None:
        ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.12), Inches(12.2), Inches(0.30))
        ftf = ft.text_frame
        fp = ftf.paragraphs[0]
        fp.text = f"Deutsche Bahn Rail & Weather Polyglot Lakehouse (July 2025)  |  Slide {page_num} of 10"
        fp.font.size = Pt(9.5)
        fp.font.color.rgb = MUTED
        fp.alignment = PP_ALIGN.RIGHT


def _add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    body_lines: list[str],
    accent: RGBColor = TEAL,
    big_value: str | None = None,
) -> None:
    card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    card.fill.solid()
    card.fill.fore_color.rgb = CARD_BG
    card.line.color.rgb = BORDER
    card.line.width = Pt(1.0)

    # Top accent strip inside card
    strip = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.08)
    )
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(
        Inches(left + 0.18), Inches(top + 0.16), Inches(width - 0.36), Inches(height - 0.24)
    )
    tf = tb.text_frame
    tf.word_wrap = True

    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(12)
    p.font.bold = True
    p.font.color.rgb = accent

    if big_value is not None:
        pv = tf.add_paragraph()
        pv.text = big_value
        pv.font.size = Pt(28)
        pv.font.bold = True
        pv.font.color.rgb = NAVY
        pv.space_before = Pt(4)

    for line in body_lines:
        pl = tf.add_paragraph()
        pl.text = line
        pl.font.size = Pt(11.5)
        pl.font.color.rgb = SLATE
        pl.space_before = Pt(4)


def _add_notes(slide, text: str) -> None:
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = text


def build_pptx() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1 · TITLE
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1, NAVY)

    accent = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.28), Inches(7.5))
    accent.fill.solid()
    accent.fill.fore_color.rgb = TEAL
    accent.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.95), Inches(1.55), Inches(11.5), Inches(3.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "DEUTSCHE BAHN RAIL & WEATHER\nPOLYGLOT LAKEHOUSE"
    p.font.size = Pt(38)
    p.font.bold = True
    p.font.color.rgb = WHITE

    p2 = tf.add_paragraph()
    p2.text = "Diagnosing July 2025 Punctuality, Cancellations, Hub Bottlenecks & Weather Effects across 4.24M Records"
    p2.font.size = Pt(17)
    p2.font.color.rgb = RGBColor(203, 213, 225)
    p2.space_before = Pt(14)

    p3 = tf.add_paragraph()
    p3.text = "Amazon S3  ·  MongoDB Atlas  ·  Polars  ·  DuckDB SQL  ·  3-Page Power BI Desktop  ·  pytest"
    p3.font.size = Pt(13)
    p3.font.bold = True
    p3.font.color.rgb = RGBColor(94, 234, 212)
    p3.space_before = Pt(26)

    meta = s1.shapes.add_textbox(Inches(0.95), Inches(5.85), Inches(11.5), Inches(1.0))
    mtf = meta.text_frame
    mp = mtf.paragraphs[0]
    mp.text = "Danush Kumar Sekar  |  Big Data & Business Intelligence (BST-CS4BD-08)  |  M.Sc. SRH"
    mp.font.size = Pt(13)
    mp.font.color.rgb = WHITE
    mp2 = mtf.add_paragraph()
    mp2.text = "GitHub: https://github.com/danushkumarsekar/DeutschBahn"
    mp2.font.size = Pt(11.5)
    mp2.font.color.rgb = RGBColor(148, 163, 184)
    mp2.space_before = Pt(4)

    _add_notes(
        s1,
        "Good morning everyone. Today I'm presenting an end-to-end polyglot Big Data & BI project analyzing "
        "4.24 million Deutsche Bahn rail records combined with Open-Meteo historical weather data across July 2025.",
    )

    # =========================================================================
    # SLIDE 2 · THE BUSINESS QUESTION
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    _set_bg(s2, LIGHT_BG)
    _add_header(s2, "The Business Question", "Structured around one stakeholder, one operational decision, and 5 SUM/SUM KPIs", 2)

    # Highlight quote box
    qbox = s2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(1.25), Inches(12.2), Inches(1.75))
    qbox.fill.solid()
    qbox.fill.fore_color.rgb = RGBColor(240, 253, 250)
    qbox.line.color.rgb = TEAL
    qbox.line.width = Pt(1.8)
    qtf = qbox.text_frame
    qtf.word_wrap = True
    qtf.margin_left = Inches(0.3)
    qtf.margin_right = Inches(0.3)
    qtf.margin_top = Inches(0.22)
    qp = qtf.paragraphs[0]
    qp.text = (
        "“To help Deutsche Bahn Operations & Station Capacity Planners decide where to prioritize turnaround "
        "buffers and disruption-recovery capacity, we measure DB Punctuality (<6m), Strict Punctuality (<3m), "
        "Average Active Delay, Cancellation Rate, and Severe Delay Rate (>=15m) by station hub, service category, "
        "operator, hour of day, and daily weather across July 2025.”"
    )
    qp.font.size = Pt(15.5)
    qp.font.bold = True
    qp.font.color.rgb = NAVY

    _add_card(
        s2, 0.55, 3.30, 3.85, 3.45, "Stakeholder & Decision",
        [
            "• Stakeholder: DB Operations & Station Capacity Planners",
            "• Decision: Target turnaround buffers & disruption recovery at specific corridors vs. weather contingencies",
            "• Scope: Descriptive & diagnostic (explains what happened & why — no speculative forecasting)",
        ],
        accent=BLUE,
    )
    _add_card(
        s2, 4.70, 3.30, 3.90, 3.45, "5 Owned KPIs (Strict SUM / SUM)",
        [
            "• DB Punctuality (<6 min): Active stops <6m (Target: 80%)",
            "• Strict Punctuality (<3 min): Active stops <3m",
            "• Avg Active Delay: SUM(active_delay) / SUM(active_stops)",
            "• Cancellation Rate: Canceled / Total Stops (prevents bias!)",
            "• Severe Delay Rate: Active stops >=15 min",
        ],
        accent=TEAL,
    )
    _add_card(
        s2, 8.90, 3.30, 3.85, 3.45, "Dimensions & Period",
        [
            "• Period: July 2025 (31 full days, 24h coverage)",
            "• Geography: 107 German rail hubs (131 EVA codes) across 17 weather regions",
            "• Service Tiers: Long-Distance, Regional, S-Bahn, Replacement Bus, Special",
            "• Weather: Dry (<1mm), Light Rain (1-5mm), Heavy Rain (>=5mm)",
        ],
        accent=AMBER,
    )

    _add_notes(
        s2,
        "We kept the question strictly descriptive and diagnostic. Notice we always pair DB's official <6m "
        "punctuality with Cancellation Rate because DB's standard excludes canceled trains from the denominator.",
    )

    # =========================================================================
    # SLIDE 3 · THE ANSWER UPFRONT
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    _set_bg(s3, LIGHT_BG)
    _add_header(s3, "Executive Answer Upfront — 3 Key Findings", "Reconciled across 2,048,628 validated July 2025 German rail stops", 3)

    # Top 4 KPI strip
    _add_card(s3, 0.55, 1.25, 2.88, 1.55, "DB Punctuality (<6m)", ["vs 80% target (+1.0 pp)"], accent=TEAL, big_value="81.03%")
    _add_card(s3, 3.65, 1.25, 2.88, 1.55, "Avg Active Delay", ["Non-canceled stops"], accent=BLUE, big_value="4.35 min")
    _add_card(s3, 6.75, 1.25, 2.88, 1.55, "Cancellation Rate", ["117,816 stops canceled"], accent=RED, big_value="5.75%")
    _add_card(s3, 9.85, 1.25, 2.90, 1.55, "Severe Delay (>=15m)", ["Strict <3m: 65.88%"], accent=AMBER, big_value="7.02%")

    # 3 big insight cards
    _add_card(
        s3, 0.55, 3.10, 3.85, 3.70, "1 · Long-Distance Crisis",
        [
            "• Network headline (81.03%) masks a massive tier gap.",
            "• Long-Distance (ICE/IC/EC): Only 53.26% punctual, 14.71 min avg delay, 9.45% canceled.",
            "• Trails S-Bahn (87.36%, 2.60m) by 34.1 percentage points.",
            "• Regional rail sits at 80.16% punctual (3.96m delay).",
        ],
        accent=RED,
    )
    _add_card(
        s3, 4.70, 3.10, 3.90, 3.70, "2 · Rhine-Ruhr / NRW Bottleneck",
        [
            "• Delays concentrate heavily in North Rhine-Westphalia & south-west junctions:",
            "• #1 Köln Hbf: 7.84m delay | 65.73% punctual | 8.97% canceled.",
            "• #2 Mannheim Hbf: 6.88m | #3 Duisburg Hbf: 6.73m.",
            "• Köln Messe/Deutz & Essen Hbf both average 6.52m.",
            "• Evening peak cascades amplify knock-on delays.",
        ],
        accent=AMBER,
    )
    _add_card(
        s3, 8.90, 3.10, 3.85, 3.70, "3 · Weather Surprise (Polyglot)",
        [
            "• Joining MongoDB Open-Meteo daily rain overturned the obvious assumption:",
            "• Dry days (<1mm): 4.81m delay | 79.49% punctual | 6.35% canceled.",
            "• Heavy Rain (>=5mm): 3.92m delay | 82.52% punctual.",
            "• Conclusion: Structural corridor congestion & hot/dry peak travel — not July rain — drive delays.",
        ],
        accent=TEAL,
    )

    _add_notes(
        s3,
        "Starting with the answer for stakeholders: First, Long-Distance is the core pain point at 53.3% punctuality. "
        "Second, NRW hubs led by Köln Hbf dominate bottlenecks. Third, our polyglot weather join proved ordinary "
        "July rainfall did NOT cause delays — dry peak days actually averaged 0.89 minutes worse.",
    )

    # =========================================================================
    # SLIDE 4 · POLYGLOT DATA SOURCES
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    _set_bg(s4, LIGHT_BG)
    _add_header(s4, "Polyglot Data Sources", "Right store for every data shape — connected via shared config lookup keys", 4)

    _add_card(
        s4, 0.55, 1.35, 3.85, 4.10, "Source A · Open-Meteo JSON API",
        [
            "• Free Historical Weather Archive API (no key required)",
            "• Format: Nested JSON (daily arrays + daily_units)",
            "• Scope: 17 German regional hubs × 31 days (527 city-days)",
            "• Stored in: MongoDB Atlas (db_rail_lakehouse.weather_daily_raw)",
            "• Why MongoDB: Preserves nested JSON structure natively with idempotent _id upserts",
        ],
        accent=TEAL,
    )
    _add_card(
        s4, 4.70, 1.35, 3.90, 4.10, "Source B · Deutsche Bahn CSVs",
        [
            "• File 1 (Actual Stops): 526.6 MB · 2,051,978 rows (delays, cancellations, EVA stations)",
            "• File 2 (Planned Timetable): 1,028.5 MB · 2,193,262 rows (241 rail operators, platforms, routes)",
            "• Stored in: Amazon S3 (s3://db-rail-punctuality-danush/)",
            "• ZSTD Parquet compresses 1.55 GB -> 102 MiB Bronze (14.5x smaller!)",
            "• Fits easily inside AWS S3 5 GB Free Tier (~310 MiB total)",
        ],
        accent=BLUE,
    )
    _add_card(
        s4, 8.90, 1.35, 3.85, 4.10, "Source C · Authored Lookups (Glue)",
        [
            "• config/station_city_weather_lookup.csv: Maps all 107 stations -> 17 weather cities + states + lat/lon",
            "• config/train_category_lookup.csv: Maps 65 raw train_type codes -> 5 business tiers",
            "• Verified Join Coverage:",
            "  – Actuals -> Timetable (id): 98.60%",
            "  – Stops -> Weather City: 100.00%",
        ],
        accent=AMBER,
    )

    banner = s4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(5.75), Inches(12.2), Inches(1.05))
    banner.fill.solid()
    banner.fill.fore_color.rgb = RGBColor(238, 242, 255)
    banner.line.color.rgb = BLUE
    btf = banner.text_frame
    btf.word_wrap = True
    btf.margin_left = Inches(0.25)
    btf.margin_top = Inches(0.18)
    bp = btf.paragraphs[0]
    bp.text = "Privacy & Governance (GDPR Art. 4): Zero personal data (PII). Strictly public operational train telemetry & meteorological observations. Credentials stored strictly in gitignored .env."
    bp.font.size = Pt(12)
    bp.font.bold = True
    bp.font.color.rgb = NAVY

    _add_notes(
        s4,
        "We combined three genuinely different source types: nested weather JSON in MongoDB Atlas, 1.55 GB of "
        "Deutsche Bahn CSVs compressed 14.5x into Amazon S3 Parquet, and our own lookup tables acting as polyglot glue.",
    )

    # =========================================================================
    # SLIDE 5 · ARCHITECTURE (3-TIER POLYGLOT BLUEPRINT)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    _set_bg(s5, LIGHT_BG)
    _add_header(s5, "3-Tier Polyglot Lakehouse Architecture", "Cloud-separated storage (Amazon S3 + MongoDB Atlas) with Polars & DuckDB SQL compute", 5)
    s5.shapes.add_picture(str(DOCS / "architecture_diagram.png"), Inches(0.75), Inches(1.18), height=Inches(5.85))
    _add_notes(
        s5,
        "Here is our 3-tier architecture from our Miro board. Tier 1 lands raw data untouched into Bronze Parquet on "
        "Amazon S3 and nested weather JSON into MongoDB Atlas. Tier 2 runs Polars validation and DuckDB SQL to split "
        "Quarantine vs Silver and build our 2-fact Gold Star Schema. Tier 3 serves Power BI Desktop.",
    )

    # =========================================================================
    # SLIDE 6 · REAL DATA QUALITY STORY (STRONGEST SLIDE)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    _set_bg(s6, LIGHT_BG)
    _add_header(s6, "Data Quality Story: Catching Hidden Duplicates & Bad Telemetry", "Real bugs uncovered during profiling — solved with Quarantine & 8 pytest checks", 6)

    _add_card(
        s6, 0.55, 1.30, 5.95, 2.65, "The Real Problem We Caught",
        [
            "• Source 2 (Planned Timetable) had 2,193,262 rows but only 2,154,422 unique stop IDs — 38,840 overlapping hourly snapshot duplicates!",
            "• Joining naively would have silently duplicated rail stops & inflated KPIs.",
            "• Source 1 had 3,300 broken July-31 rows with NULL delays/train_types, 7 malformed train codes ('-', '305'), and 43 extreme delay glitches (-382 to +847 min).",
        ],
        accent=RED,
    )
    _add_card(
        s6, 6.80, 1.30, 5.95, 2.65, "How We Fixed & Proved It",
        [
            "• Deterministic deduplication: Sort by snapshot_timestamp DESC, keep latest per ID, quarantine all 38,840 duplicates.",
            "• 6 explicit Rail DQ rules + 4 Weather DQ rules route 3,350 failed stops to Quarantine with pipe-delimited `failed_rules` tags.",
            "• Mathematical Zero Silent Loss proof in `tests/test_pipeline.py` (8/8 PASSED): Bronze == Silver + Quarantine + Duplicates across all 3 sources.",
        ],
        accent=TEAL,
    )

    # Reconciliation summary strip
    _add_card(
        s6, 0.55, 4.25, 12.20, 2.55, "Live Cloud Audit Reconciliation Proof (storage=s3, mongo=atlas)",
        [
            "• Actual Train Stops (CSV -> S3):       2,051,978 Bronze  =  2,048,628 Silver  +  3,350 Quarantined  +  0 Dupes   [PASS]",
            "• Planned Timetable (CSV -> S3):       2,193,262 Bronze  =  2,154,422 Deduped +      0 Quarantined  +  38,840 Dupes [PASS]",
            "• Open-Meteo Weather (JSON -> MongoDB):       527 Bronze  =        527 Silver  +      0 Quarantined  +  0 Dupes   [PASS]",
            "• Silver-to-Gold Check: All 4 analytical Gold KPI Marts sum to exact `fact_train_stops` totals (0-row discrepancy).",
        ],
        accent=BLUE,
    )

    _add_notes(
        s6,
        "This is the most important engineering story in our project: when we profiled the planned timetable CSV, "
        "we found 38,840 duplicate stop IDs. Instead of silently dropping anything, we deduplicated deterministically "
        "by latest snapshot_timestamp, quarantined every bad row with a reason tag, and locked it down with 8 pytest tests.",
    )

    # =========================================================================
    # SLIDE 7 · TWO-FACT STAR SCHEMA
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    _set_bg(s7, LIGHT_BG)
    _add_header(s7, "Gold Data Model — Two-Fact Kimball Star Schema", "Conformed dim_date & dim_weather_city link Rail & Weather · Facts never join directly", 7)
    s7.shapes.add_picture(str(DOCS / "star_schema_diagram.png"), Inches(0.80), Inches(1.18), height=Inches(5.85))
    _add_notes(
        s7,
        "Our Gold layer is built declaratively in sql/gold_star_schema.sql inside DuckDB. Fact 1 is fact_train_stops "
        "at grain 1 validated stop at 1 station (2.05M rows, just 25.5 MB Parquet). Fact 2 is fact_weather_daily at "
        "grain 1 German weather city per calendar day (527 rows). Both share dim_date and dim_weather_city.",
    )

    # =========================================================================
    # SLIDE 8 · POWER BI DASHBOARD DEMO (ALL 3 REAL PAGES)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    _set_bg(s8, LIGHT_BG)
    _add_header(s8, "3-Page Power BI Desktop Dashboard", "Page 1: Overview  ·  Page 2: Drivers & Weather  ·  Page 3: Data Quality", 8)

    # Top-left: Page 1 (width=4.70 -> height=2.65in, bottom=3.85in)
    s8.shapes.add_picture(str(DASH / "page1_overview.png"), Inches(1.25), Inches(1.18), width=Inches(4.70))
    # Top-right: Page 2
    s8.shapes.add_picture(str(DASH / "page2_drivers_weather.png"), Inches(7.35), Inches(1.18), width=Inches(4.70))
    # Bottom centered: Page 3 (top=4.18 -> bottom=6.83in, cleanly above footer at 7.12in)
    s8.shapes.add_picture(str(DASH / "page3_data_quality.png"), Inches(4.30), Inches(4.18), width=Inches(4.70))

    for x, y, txt in [
        (1.25, 3.86, "Page 1 · Overview (5 SUM/SUM KPIs + Daily Trend + Service Tiers)"),
        (7.35, 3.86, "Page 2 · Drivers & Weather (Hubs, Dry vs Rain, Heatmap)"),
        (4.30, 6.84, "Page 3 · Data Quality (3-Source Reconciliation & Quarantine Rules)"),
    ]:
        ct = s8.shapes.add_textbox(Inches(x), Inches(y), Inches(4.70), Inches(0.26))
        cp = ct.text_frame.paragraphs[0]
        cp.text = txt
        cp.font.size = Pt(9.0)
        cp.font.bold = True
        cp.font.color.rgb = NAVY
        cp.alignment = PP_ALIGN.CENTER

    _add_notes(
        s8,
        "Here are all three pages of our live Power BI Desktop dashboard reading directly from Gold Parquet. "
        "Every ratio uses DIVIDE(SUM, SUM) DAX measures, dim_date is marked as the Date Table, and the service "
        "category slicer syncs cleanly across Pages 1 and 2.",
    )

    # =========================================================================
    # SLIDE 9 · DESIGN DECISIONS, LIMITATIONS & NEXT STEPS
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    _set_bg(s9, LIGHT_BG)
    _add_header(s9, "Engineering Decisions, Limitations & Next Steps", "Documented in ADR-001, ADR-002 & Governance Register", 9)

    _add_card(
        s9, 0.55, 1.30, 3.85, 5.45, "Key Design Decisions (ADRs)",
        [
            "• Polars + DuckDB over Spark: 1.55 GB (<5 GB) runs in 23s locally / 93s with S3 + Atlas sync (COST paper).",
            "• Polyglot Persistence: MongoDB for nested Weather JSON; S3 Parquet for 4.24M tabular rail rows.",
            "• ELT + Quarantine: Raw Bronze stays untouched for safe rebuilds.",
            "• Transparent KPIs: Cancellations always paired with DB <6m punctuality.",
        ],
        accent=BLUE,
    )
    _add_card(
        s9, 4.70, 1.30, 3.90, 5.45, "Honest Limitations",
        [
            "• Single Month Window: July 2025 only (summer heatwave & holiday period — no winter snow/ice storms yet).",
            "• Station Coverage: 107 monitored major/regional German hubs, not ~5,400 rural halts.",
            "• Daily Weather Granularity: Daily city rainfall averages can dilute short localized thunderstorm bursts.",
            "• Outlier Policy: 43 extreme delays (>6h or <-1h) moved to Quarantine for audit.",
        ],
        accent=AMBER,
    )
    _add_card(
        s9, 8.90, 1.30, 3.85, 5.45, "Next Steps & Scale-Out",
        [
            "• Multi-Year History: Partition Bronze/Silver Parquet by year-month across 12–24 months to compare summer heat vs. winter storms.",
            "• Hourly Weather & Heat Alerts: Switch Open-Meteo to hourly precipitation & wind-gust joins.",
            "• Orchestration & CI: Automate monthly runs via GitHub Actions / Airflow + pytest gate.",
            "• >100 GB Scale: Swap Polars/DuckDB for PySpark / AWS Glue on the exact same S3 bucket contract.",
        ],
        accent=TEAL,
    )

    _add_notes(
        s9,
        "We documented our tool trade-offs in ADR-001 and ADR-002. Being transparent about our single-month summer "
        "window and daily weather granularity sets up a clear roadmap for multi-year and hourly weather extensions.",
    )

    # =========================================================================
    # SLIDE 10 · THANK YOU & Q&A
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    _set_bg(s10, NAVY)

    accent2 = s10.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.28), Inches(7.5))
    accent2.fill.solid()
    accent2.fill.fore_color.rgb = TEAL
    accent2.line.fill.background()

    tb10 = s10.shapes.add_textbox(Inches(0.95), Inches(1.75), Inches(11.5), Inches(3.8))
    tf10 = tb10.text_frame
    tf10.word_wrap = True
    p = tf10.paragraphs[0]
    p.text = "Thank You · Questions & Live Demo"
    p.font.size = Pt(38)
    p.font.bold = True
    p.font.color.rgb = WHITE

    p2 = tf10.add_paragraph()
    p2.text = "One Command:  python run_pipeline.py --storage s3 --mongo atlas   |   Tests:  pytest -v (8/8 PASSED)"
    p2.font.size = Pt(15)
    p2.font.color.rgb = RGBColor(94, 234, 212)
    p2.space_before = Pt(20)

    p3 = tf10.add_paragraph()
    p3.text = "GitHub Repository:  https://github.com/danushkumarsekar/DeutschBahn"
    p3.font.size = Pt(14)
    p3.font.color.rgb = RGBColor(203, 213, 225)
    p3.space_before = Pt(14)

    p3b = tf10.add_paragraph()
    p3b.text = "Miro Architecture Board:  https://miro.com/app/board/uXjVEBgaLks=/?share_link_id=593147031693"
    p3b.font.size = Pt(13)
    p3b.font.color.rgb = RGBColor(203, 213, 225)
    p3b.space_before = Pt(8)

    p4 = tf10.add_paragraph()
    p4.text = "Cloud Proof:  Amazon S3 (db-rail-punctuality-danush)  ·  MongoDB Atlas (db_rail_lakehouse.weather_daily_raw)"
    p4.font.size = Pt(13)
    p4.font.color.rgb = RGBColor(148, 163, 184)
    p4.space_before = Pt(8)

    _add_notes(
        s10,
        "Thank you! I'm happy to walk through any script, pytest check, S3 bucket, MongoDB collection, or live Power BI slice.",
    )

    out_pptx = DOCS / "Deutsche_Bahn_Polyglot_Lakehouse_Presentation.pptx"
    prs.save(str(out_pptx))
    print(f"Generated 10-slide PowerPoint deck -> {out_pptx}")
    return out_pptx


def build_miro_master_canvas() -> Path:
    """Generate a single 300-DPI Miro-ready board layout PNG (Title + Question + Arch + Star Schema + 5 KPIs)."""
    fig = plt.figure(figsize=(20, 11.5), dpi=250)
    fig.patch.set_facecolor("#f1f5f9")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor("#f1f5f9")
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 11.5)
    ax.axis("off")

    # Top Title & Business Question Banner
    top = FancyBboxPatch((0.35, 9.70), 19.30, 1.45, boxstyle="round,pad=0.05,rounding_size=0.18",
                         linewidth=1.8, edgecolor="#0f766e", facecolor="#0f172a", zorder=2)
    ax.add_patch(top)
    ax.text(0.70, 10.75, "DEUTSCHE BAHN RAIL & WEATHER POLYGLOT LAKEHOUSE (JULY 2025)",
            fontsize=17, fontweight="bold", color="#ffffff", va="center", zorder=3)
    ax.text(0.70, 10.12,
            "Business Question: To help Deutsche Bahn Operations & Station Capacity Planners prioritize turnaround buffers & disruption recovery, we measure\n"
            "DB Punctuality (<6m), Strict Punctuality (<3m), Avg Active Delay, Cancellation Rate & Severe Delay (>=15m) by hub, service tier, hour & daily weather.",
            fontsize=10.2, color="#ccfbf1", va="center", linespacing=1.35, zorder=3)

    # Embed Architecture Diagram (Left) & Star Schema Diagram (Right)
    arch_img = mpimg.imread(str(DOCS / "architecture_diagram.png"))
    star_img = mpimg.imread(str(DOCS / "star_schema_diagram.png"))

    ax_arch = fig.add_axes([0.02, 0.21, 0.51, 0.61])
    ax_arch.imshow(arch_img)
    ax_arch.axis("off")

    ax_star = fig.add_axes([0.54, 0.21, 0.44, 0.61])
    ax_star.imshow(star_img)
    ax_star.axis("off")

    # Bottom 5 KPI Sticky Cards
    kpis = [
        ("DB PUNCTUALITY (<6m)", "81.03%", "Target: 80% | Long-Dist: 53.26%", "#0f766e", "#f0fdfa"),
        ("STRICT PUNCTUALITY (<3m)", "65.88%", "34.1% of active stops >=3m late", "#1d4ed8", "#eff6ff"),
        ("AVG ACTIVE DELAY", "4.35 min", "Dry: 4.81m vs Heavy Rain: 3.92m", "#0369a1", "#f0f9ff"),
        ("CANCELLATION RATE", "5.75%", "117,816 canceled | Long-Dist: 9.45%", "#b91c1c", "#fef2f2"),
        ("SEVERE DELAY (>=15m)", "7.02%", "Top Hub: Köln Hbf (7.84m delay)", "#b45309", "#fffbeb"),
    ]
    x_start = 0.35
    card_w = 3.66
    gap = 0.25
    for i, (label, val, sub, edge, bg) in enumerate(kpis):
        x = x_start + i * (card_w + gap)
        box = FancyBboxPatch((x, 0.40), card_w, 1.55, boxstyle="round,pad=0.04,rounding_size=0.14",
                             linewidth=1.8, edgecolor=edge, facecolor=bg, zorder=3)
        ax.add_patch(box)
        ax.text(x + card_w / 2, 1.62, label, ha="center", va="center", fontsize=8.8, fontweight="bold", color=edge, zorder=4)
        ax.text(x + card_w / 2, 1.12, val, ha="center", va="center", fontsize=20, fontweight="bold", color="#0f172a", zorder=4)
        ax.text(x + card_w / 2, 0.64, sub, ha="center", va="center", fontsize=8.2, color="#334155", zorder=4)

    out_png = DOCS / "miro_board_canvas.png"
    plt.savefig(out_png, dpi=250, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Generated Miro Master Canvas -> {out_png}")
    return out_png


if __name__ == "__main__":
    build_pptx()
    build_miro_master_canvas()
