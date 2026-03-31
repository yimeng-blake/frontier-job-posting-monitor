-- Frontier Job Posting Monitor — Initial Schema
-- Run against Snowflake Data Cloud

-- ============================================================
-- 1. Companies (disruptors + future incumbents)
-- ============================================================
CREATE TABLE IF NOT EXISTS companies (
    id              NUMBER AUTOINCREMENT PRIMARY KEY,
    name            STRING NOT NULL,
    slug            STRING NOT NULL,
    entity_type     STRING NOT NULL,            -- 'disruptor' or 'incumbent'
    tier            NUMBER,                     -- 1, 2, 3 (disruptors only)
    primary_vertical STRING,                    -- slug of primary vertical (Tier 2)
    board_platform  STRING,                     -- 'greenhouse', 'ashby', 'lever'
    board_token     STRING,
    careers_url     STRING,
    category        STRING,                     -- 'frontier_lab', 'vertical_ai', 'ai_infra', 'public_saas'
    active          BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- ============================================================
-- 2. Scrape runs (audit trail)
-- ============================================================
CREATE TABLE IF NOT EXISTS scrape_runs (
    id              NUMBER AUTOINCREMENT PRIMARY KEY,
    started_at      TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    completed_at    TIMESTAMP_TZ,
    status          STRING NOT NULL DEFAULT 'running',
    companies_scraped NUMBER DEFAULT 0,
    total_postings  NUMBER DEFAULT 0,
    error_summary   STRING
);

-- ============================================================
-- 3. Raw job postings (central table, upserted daily via MERGE)
-- ============================================================
CREATE TABLE IF NOT EXISTS raw_job_postings (
    id                  NUMBER AUTOINCREMENT PRIMARY KEY,
    company_id          NUMBER NOT NULL REFERENCES companies(id),
    external_id         STRING NOT NULL,
    title               STRING NOT NULL,
    description_plain   STRING,
    description_html    STRING,
    location            STRING,
    department          STRING,
    team                STRING,
    employment_type     STRING,
    url                 STRING,
    first_seen_at       TIMESTAMP_TZ NOT NULL,
    last_seen_at        TIMESTAMP_TZ NOT NULL,
    removed_at          TIMESTAMP_TZ,
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    metadata_json       VARIANT,
    content_hash        STRING NOT NULL,
    created_at          TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    updated_at          TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    UNIQUE (company_id, external_id)
);

-- ============================================================
-- 4. Daily snapshots (which postings existed per company per day)
-- ============================================================
CREATE TABLE IF NOT EXISTS daily_snapshots (
    id              NUMBER AUTOINCREMENT PRIMARY KEY,
    scrape_run_id   NUMBER NOT NULL REFERENCES scrape_runs(id),
    company_id      NUMBER NOT NULL REFERENCES companies(id),
    snapshot_date   DATE NOT NULL,
    posting_ids     ARRAY NOT NULL,
    posting_count   NUMBER NOT NULL,
    created_at      TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    UNIQUE (company_id, snapshot_date)
);

-- ============================================================
-- 5. Posting changes (diff records)
-- ============================================================
CREATE TABLE IF NOT EXISTS posting_changes (
    id               NUMBER AUTOINCREMENT PRIMARY KEY,
    scrape_run_id    NUMBER NOT NULL REFERENCES scrape_runs(id),
    company_id       NUMBER NOT NULL REFERENCES companies(id),
    posting_id       NUMBER REFERENCES raw_job_postings(id),
    change_type      STRING NOT NULL,           -- 'added', 'removed', 'modified'
    change_date      DATE NOT NULL,
    old_title        STRING,
    new_title        STRING,
    old_content_hash STRING,
    new_content_hash STRING,
    details_json     VARIANT,
    created_at       TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- ============================================================
-- 6. Industry verticals
-- ============================================================
CREATE TABLE IF NOT EXISTS industry_verticals (
    id          NUMBER AUTOINCREMENT PRIMARY KEY,
    name        STRING NOT NULL,
    slug        STRING NOT NULL,
    description STRING,
    created_at  TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- ============================================================
-- 7. Posting classifications (many-to-many: postings <-> verticals)
-- ============================================================
CREATE TABLE IF NOT EXISTS posting_classifications (
    id                    NUMBER AUTOINCREMENT PRIMARY KEY,
    posting_id            NUMBER NOT NULL REFERENCES raw_job_postings(id),
    vertical_id           NUMBER NOT NULL REFERENCES industry_verticals(id),
    confidence            FLOAT NOT NULL DEFAULT 1.0,
    classification_method STRING NOT NULL DEFAULT 'cortex',
    matched_signals       ARRAY,
    created_at            TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    UNIQUE (posting_id, vertical_id)
);

-- ============================================================
-- 8. Vertical -> public company ticker mappings
-- ============================================================
CREATE TABLE IF NOT EXISTS vertical_companies (
    id                NUMBER AUTOINCREMENT PRIMARY KEY,
    vertical_id       NUMBER NOT NULL REFERENCES industry_verticals(id),
    company_name      STRING NOT NULL,
    ticker            STRING NOT NULL,
    market_cap_b      FLOAT,
    disruption_thesis STRING NOT NULL,
    risk_level        STRING DEFAULT 'medium',
    created_at        TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    UNIQUE (vertical_id, ticker)
);

-- ============================================================
-- 9. Alerts
-- ============================================================
CREATE TABLE IF NOT EXISTS alerts (
    id                    NUMBER AUTOINCREMENT PRIMARY KEY,
    alert_type            STRING NOT NULL,
    severity              STRING NOT NULL DEFAULT 'info',
    title                 STRING NOT NULL,
    body                  STRING NOT NULL,
    source_company_id     NUMBER REFERENCES companies(id),
    related_vertical_id   NUMBER REFERENCES industry_verticals(id),
    affected_tickers      ARRAY,
    data_json             VARIANT,
    is_read               BOOLEAN NOT NULL DEFAULT FALSE,
    created_at            TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- ============================================================
-- 10. Signal scores (daily aggregate per vertical)
-- ============================================================
CREATE TABLE IF NOT EXISTS signal_scores (
    id              NUMBER AUTOINCREMENT PRIMARY KEY,
    score_date      DATE NOT NULL,
    vertical_id     NUMBER NOT NULL REFERENCES industry_verticals(id),
    tier1_postings  NUMBER NOT NULL DEFAULT 0,
    tier2_postings  NUMBER NOT NULL DEFAULT 0,
    tier3_postings  NUMBER NOT NULL DEFAULT 0,
    tier1_delta     NUMBER NOT NULL DEFAULT 0,
    tier2_delta     NUMBER NOT NULL DEFAULT 0,
    tier3_delta     NUMBER NOT NULL DEFAULT 0,
    composite_score FLOAT NOT NULL DEFAULT 0.0,
    created_at      TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    UNIQUE (score_date, vertical_id)
);
