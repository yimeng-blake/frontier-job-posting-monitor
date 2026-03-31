-- Snowpark stored procedure + scheduled task for daily pipeline
-- Run this after 001_initial.sql

-- ============================================================
-- Stored Procedure: daily scrape pipeline
-- Runs entirely inside Snowflake using Snowpark Python
-- ============================================================
CREATE OR REPLACE PROCEDURE run_daily_pipeline()
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.11'
PACKAGES = ('snowflake-snowpark-python', 'requests', 'beautifulsoup4')
HANDLER = 'main'
EXTERNAL_ACCESS_INTEGRATIONS = (frontier_api_access)
EXECUTE AS CALLER
AS
$$
import hashlib
import json
import requests
from datetime import datetime, timezone, date
from bs4 import BeautifulSoup


# ============================================================
# Scraper definitions
# ============================================================
COMPANY_CONFIGS = [
    # Tier 1: Foundation Model Labs
    {"name": "OpenAI",          "slug": "openai",       "platform": "ashby",      "token": "openai",               "tier": 1, "category": "frontier_lab",  "primary_vertical": None},
    {"name": "Anthropic",       "slug": "anthropic",    "platform": "greenhouse", "token": "anthropic",            "tier": 1, "category": "frontier_lab",  "primary_vertical": None},
    {"name": "Google DeepMind", "slug": "deepmind",     "platform": "greenhouse", "token": "deepmind",             "tier": 1, "category": "frontier_lab",  "primary_vertical": None},
    {"name": "xAI",             "slug": "xai",          "platform": "greenhouse", "token": "xai",                  "tier": 1, "category": "frontier_lab",  "primary_vertical": None},
    {"name": "Mistral AI",      "slug": "mistral",      "platform": "lever",      "token": "mistral",              "tier": 1, "category": "frontier_lab",  "primary_vertical": None},
    {"name": "Cohere",          "slug": "cohere",       "platform": "ashby",      "token": "cohere",               "tier": 1, "category": "frontier_lab",  "primary_vertical": None},
    # Tier 2: Vertical AI Companies
    {"name": "Harvey",          "slug": "harvey",       "platform": "ashby",      "token": "harvey",               "tier": 2, "category": "vertical_ai",   "primary_vertical": "legal"},
    {"name": "Sierra",          "slug": "sierra",       "platform": "ashby",      "token": "sierra",               "tier": 2, "category": "vertical_ai",   "primary_vertical": "cx_contact_center"},
    {"name": "Cursor",          "slug": "cursor",       "platform": "ashby",      "token": "cursor",               "tier": 2, "category": "vertical_ai",   "primary_vertical": "dev_tools_observability"},
    {"name": "Cognition AI",    "slug": "cognition",    "platform": "ashby",      "token": "cognition",            "tier": 2, "category": "vertical_ai",   "primary_vertical": "dev_tools_observability"},
    {"name": "Magic.dev",       "slug": "magic",        "platform": "ashby",      "token": "magic.dev",            "tier": 2, "category": "vertical_ai",   "primary_vertical": "dev_tools_observability"},
    {"name": "Mercor",          "slug": "mercor",       "platform": "ashby",      "token": "mercor",               "tier": 2, "category": "vertical_ai",   "primary_vertical": "hr_recruiting"},
    {"name": "ElevenLabs",      "slug": "elevenlabs",   "platform": "ashby",      "token": "elevenlabs",           "tier": 2, "category": "vertical_ai",   "primary_vertical": None},
    {"name": "Perplexity AI",   "slug": "perplexity",   "platform": "ashby",      "token": "perplexity",           "tier": 2, "category": "vertical_ai",   "primary_vertical": "data_analytics"},
    {"name": "Glean",           "slug": "glean",        "platform": "greenhouse", "token": "gleanwork",            "tier": 2, "category": "vertical_ai",   "primary_vertical": "data_analytics"},
    {"name": "Scale AI",        "slug": "scaleai",      "platform": "greenhouse", "token": "scaleai",              "tier": 2, "category": "vertical_ai",   "primary_vertical": None},
    # Tier 3: AI Infrastructure
    {"name": "Databricks",            "slug": "databricks",  "platform": "greenhouse", "token": "databricks",           "tier": 3, "category": "ai_infra", "primary_vertical": None},
    {"name": "Together AI",           "slug": "together",    "platform": "greenhouse", "token": "togetherai",           "tier": 3, "category": "ai_infra", "primary_vertical": None},
    {"name": "Runway ML",             "slug": "runway",      "platform": "greenhouse", "token": "runwayml",             "tier": 3, "category": "ai_infra", "primary_vertical": None},
    {"name": "Stability AI",          "slug": "stability",   "platform": "greenhouse", "token": "stabilityai",          "tier": 3, "category": "ai_infra", "primary_vertical": None},
    {"name": "Physical Intelligence", "slug": "pi",          "platform": "ashby",      "token": "physicalintelligence", "tier": 3, "category": "ai_infra", "primary_vertical": None},
]


def strip_html(html):
    if not html:
        return None
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


def content_hash(title, desc):
    raw = f"{title}|{desc or ''}"
    return hashlib.sha256(raw.encode()).hexdigest()


def scrape_greenhouse(token):
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
    resp = requests.get(url, params={"content": "true"}, timeout=30)
    resp.raise_for_status()
    jobs = resp.json().get("jobs", [])
    results = []
    for j in jobs:
        depts = j.get("departments") or []
        html = j.get("content")
        plain = strip_html(html)
        results.append({
            "external_id": str(j["id"]), "title": j["title"],
            "description_plain": plain, "description_html": html,
            "location": (j.get("location") or {}).get("name"),
            "department": depts[0]["name"] if depts else None,
            "team": None, "employment_type": None,
            "url": j.get("absolute_url"),
            "content_hash": content_hash(j["title"], plain),
        })
    return results


def scrape_ashby(token):
    url = f"https://api.ashbyhq.com/posting-api/job-board/{token}"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    jobs = resp.json().get("jobs", [])
    results = []
    for j in jobs:
        plain = j.get("descriptionPlain")
        results.append({
            "external_id": str(j["id"]), "title": j.get("title", ""),
            "description_plain": plain, "description_html": j.get("descriptionHtml"),
            "location": j.get("location"), "department": j.get("department"),
            "team": j.get("team"), "employment_type": j.get("employmentType"),
            "url": j.get("jobUrl"),
            "content_hash": content_hash(j.get("title", ""), plain),
        })
    return results


def scrape_lever(token):
    url = f"https://api.lever.co/v0/postings/{token}"
    resp = requests.get(url, params={"mode": "json"}, timeout=30)
    resp.raise_for_status()
    jobs = resp.json()
    results = []
    for j in jobs:
        cats = j.get("categories") or {}
        plain = j.get("descriptionPlain") or ""
        add_plain = j.get("additionalPlain") or ""
        full_plain = f"{plain}\n{add_plain}".strip() or None
        results.append({
            "external_id": str(j["id"]), "title": j.get("text", ""),
            "description_plain": full_plain,
            "description_html": (j.get("description") or "") + (j.get("additional") or ""),
            "location": cats.get("location"), "department": cats.get("team"),
            "team": None, "employment_type": cats.get("commitment"),
            "url": j.get("hostedUrl"),
            "content_hash": content_hash(j.get("text", ""), full_plain),
        })
    return results


SCRAPERS = {"greenhouse": scrape_greenhouse, "ashby": scrape_ashby, "lever": scrape_lever}


# ============================================================
# Main handler
# ============================================================
def main(session):
    now = datetime.now(timezone.utc)
    now_str = now.isoformat()
    today_str = str(now.date())

    # 1. Ensure companies exist
    for cfg in COMPANY_CONFIGS:
        session.sql(f"""
            MERGE INTO companies AS t
            USING (SELECT '{cfg["slug"]}' AS slug) AS s ON t.slug = s.slug
            WHEN NOT MATCHED THEN INSERT (name, slug, entity_type, tier, primary_vertical, board_platform, board_token, category)
            VALUES ('{cfg["name"]}', '{cfg["slug"]}', 'disruptor', {cfg["tier"]},
                    {'NULL' if not cfg["primary_vertical"] else "'" + cfg["primary_vertical"] + "'"},
                    '{cfg["platform"]}', '{cfg["token"]}', '{cfg["category"]}')
        """).collect()

    # Build slug->id map
    rows = session.sql("SELECT slug, id FROM companies").collect()
    id_map = {r["SLUG"]: r["ID"] for r in rows}

    # 2. Scrape all companies
    all_postings = []  # list of (config, postings_list)
    errors = []
    for cfg in COMPANY_CONFIGS:
        try:
            scraper = SCRAPERS[cfg["platform"]]
            postings = scraper(cfg["token"])
            all_postings.append((cfg, postings))
        except Exception as e:
            errors.append(f"{cfg['name']}: {str(e)[:80]}")

    # 3. Create scrape run
    session.sql(f"INSERT INTO scrape_runs (started_at) VALUES ('{now_str}')").collect()
    run_id = session.sql("SELECT MAX(id) AS id FROM scrape_runs").collect()[0]["ID"]

    # 4. Stage into temp table
    session.sql("""
        CREATE TEMPORARY TABLE IF NOT EXISTS tmp_postings (
            company_id NUMBER, external_id STRING, title STRING,
            description_plain STRING, description_html STRING,
            location STRING, department STRING, team STRING,
            employment_type STRING, url STRING, content_hash STRING,
            now_ts STRING
        )
    """).collect()
    session.sql("TRUNCATE TABLE tmp_postings").collect()

    total = 0
    for cfg, postings in all_postings:
        cid = id_map[cfg["slug"]]
        for p in postings:
            # Escape single quotes for SQL
            def esc(v):
                if v is None:
                    return "NULL"
                return "'" + str(v).replace("'", "''").replace("\\", "\\\\") + "'"

            session.sql(f"""
                INSERT INTO tmp_postings VALUES (
                    {cid}, {esc(p['external_id'])}, {esc(p['title'])},
                    {esc(p['description_plain'])}, {esc(p['description_html'])},
                    {esc(p['location'])}, {esc(p['department'])}, {esc(p['team'])},
                    {esc(p['employment_type'])}, {esc(p['url'])}, {esc(p['content_hash'])},
                    '{now_str}'
                )
            """).collect()
            total += 1

    # 5. MERGE
    session.sql("""
        MERGE INTO raw_job_postings AS t
        USING tmp_postings AS s
        ON t.company_id = s.company_id AND t.external_id = s.external_id
        WHEN MATCHED AND t.content_hash != s.content_hash THEN UPDATE SET
            title = s.title, description_plain = s.description_plain,
            description_html = s.description_html, location = s.location,
            department = s.department, team = s.team,
            employment_type = s.employment_type, url = s.url,
            content_hash = s.content_hash, last_seen_at = s.now_ts,
            updated_at = s.now_ts, is_active = TRUE, removed_at = NULL
        WHEN MATCHED THEN UPDATE SET
            last_seen_at = s.now_ts, is_active = TRUE, removed_at = NULL
        WHEN NOT MATCHED THEN INSERT (
            company_id, external_id, title, description_plain, description_html,
            location, department, team, employment_type, url,
            content_hash, first_seen_at, last_seen_at
        ) VALUES (
            s.company_id, s.external_id, s.title, s.description_plain, s.description_html,
            s.location, s.department, s.team, s.employment_type, s.url,
            s.content_hash, s.now_ts, s.now_ts
        )
    """).collect()

    # 6. Mark removed
    session.sql(f"""
        UPDATE raw_job_postings SET is_active = FALSE, removed_at = '{now_str}'
        WHERE is_active = TRUE
          AND NOT EXISTS (
              SELECT 1 FROM tmp_postings tp
              WHERE tp.company_id = raw_job_postings.company_id
                AND tp.external_id = raw_job_postings.external_id
          )
          AND company_id IN (SELECT DISTINCT company_id FROM tmp_postings)
    """).collect()

    # 7. Save snapshots
    for cfg, postings in all_postings:
        cid = id_map[cfg["slug"]]
        ext_ids = [p["external_id"] for p in postings]
        ext_json = json.dumps(ext_ids).replace("'", "''")
        session.sql(f"""
            MERGE INTO daily_snapshots AS t
            USING (SELECT {cid} AS company_id, '{today_str}' AS snapshot_date) AS s
            ON t.company_id = s.company_id AND t.snapshot_date = s.snapshot_date
            WHEN MATCHED THEN UPDATE SET
                posting_ids = PARSE_JSON('{ext_json}'), posting_count = {len(ext_ids)}, scrape_run_id = {run_id}
            WHEN NOT MATCHED THEN INSERT (scrape_run_id, company_id, snapshot_date, posting_ids, posting_count)
            VALUES ({run_id}, {cid}, '{today_str}', PARSE_JSON('{ext_json}'), {len(ext_ids)})
        """).collect()

    # 8. Update scrape run
    end_str = datetime.now(timezone.utc).isoformat()
    err_summary = "; ".join(errors) if errors else None
    status = "partial_failure" if errors else "success"
    session.sql(f"""
        UPDATE scrape_runs SET completed_at = '{end_str}', status = '{status}',
        companies_scraped = {len(all_postings)}, total_postings = {total}
        WHERE id = {run_id}
    """).collect()

    return {
        "status": status,
        "companies_scraped": len(all_postings),
        "total_postings": total,
        "errors": errors,
    }
$$;


-- ============================================================
-- Scheduled Task: runs at 1:00 PM Pacific daily
-- ============================================================
CREATE OR REPLACE TASK daily_scrape_task
  WAREHOUSE = COMPUTE_WH
  SCHEDULE = 'USING CRON 0 13 * * * America/Los_Angeles'
  COMMENT = 'Daily frontier job posting scrape — 1pm Pacific'
AS
  CALL run_daily_pipeline();


-- Enable the task (tasks are created in suspended state)
ALTER TASK daily_scrape_task RESUME;
