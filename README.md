# multicurrency-revops-warehouse

> Status: Under active construction (`DE-02` — ingestion foundation).

End-to-end multi-currency RevOps data warehouse for a Southeast Asian B2B SaaS/fintech startup (`Python` → `PostgreSQL` → `dbt` → `Snowflake` → BI dashboard).

## Data Provenance
- **Live external FX rates:** Official daily reference rates from **Bank Indonesia (`BI`)** and the **European Central Bank (`ECB`)** via the free, open-source **Frankfurter v2 API** (`api.frankfurter.dev`).
- **Startup business ledger:** Fixed-seed synthetic CSV dataset (2025–2026) generated locally with realistic messiness injected (casing issues, weekend dates, duplicate webhooks, late-arriving rows) for engineering practice.
