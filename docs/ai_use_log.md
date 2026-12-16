# AI-Use Transparency Log

In line with the module's academic integrity guidelines (`BST-CS4BD-08`, Day 4 & Day 5–6), this log records how AI assistance was used during the portfolio project and how every output was verified.

| Date | Task / Artifact | How AI Was Used | Human / Automated Verification Performed |
| :--- | :--- | :--- | :--- |
| 2026-12-16 | Dataset Profiling & Business Question Formulation | Profiled schemas, row counts, null distributions, and join key coverage across both July 2025 Deutsche Bahn CSVs; structured the stakeholder business question using the Day 4 template. | Verified exact row counts (`2,051,978` actuals, `2,193,262` planned), duplicate count (`38,840`), and join coverage (`98.60%`) directly via Polars on local files. |
| 2026-12-16 | Architecture Design & Diagram | Designed a unique 3-tier vertical Lakehouse architecture (`Polars + Amazon S3 + DuckDB -> Power BI Desktop`) distinct from peer examples and generated a 300-DPI PNG diagram. | Visually inspected the generated PNG diagram and cross-checked tool choices against Day 4 Sec. 6.4 (`< 5 GB` sizing guidelines). |
| 2026-12-16 | Medallion Pipeline Code (`src/pipeline/*`) | Scaffolded modular Python code for Bronze Parquet ingestion, Amazon S3 `boto3` sync, Silver 6-rule validation + Quarantine, DuckDB Gold Star Schema, and one-command orchestration. | Executed `python -m src.pipeline.run_all --storage local` end-to-end (completed in 15.84s) and reviewed every audit log and output Parquet table. |
| 2026-12-16 | Automated Testing (`tests/test_pipeline.py`) | Drafted 7 `pytest` tests checking artifact presence, exact Bronze/Silver/Quarantine reconciliation, PK uniqueness, FK integrity, and Gold mart reconciliation. | Ran `pytest -v` locally — all 7 tests passed (`7 passed in 0.99s`). |
| 2026-12-16 | Power BI Ready Kit, ADRs & Governance Docs | Generated copy-paste `SUM/SUM` DAX measures, Star Schema relationship guide, ADR-001/002, Governance/Risk Register, and runnable walkthrough notebook. | Verified all DAX metrics and written interpretations match the exact reconciled numbers in `docs/data_quality_report.md` and `data/gold/pipeline_audit.json`. |
