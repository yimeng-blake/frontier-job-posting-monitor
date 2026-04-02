-- Full pipeline stored procedure: scrape + store + classify + brief + summaries
-- Replaces 002_snowpark_pipeline.sql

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
import time
import requests
from datetime import datetime, timezone
from bs4 import BeautifulSoup


# ============================================================
# Company configs
# ============================================================
COMPANY_CONFIGS = [
    {"name": "OpenAI",          "slug": "openai",       "platform": "ashby",      "token": "openai",               "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Anthropic",       "slug": "anthropic",    "platform": "greenhouse", "token": "anthropic",            "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Google DeepMind", "slug": "deepmind",     "platform": "greenhouse", "token": "deepmind",             "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "xAI",             "slug": "xai",          "platform": "greenhouse", "token": "xai",                  "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Mistral AI",      "slug": "mistral",      "platform": "lever",      "token": "mistral",              "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Cohere",          "slug": "cohere",       "platform": "ashby",      "token": "cohere",               "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Harvey",          "slug": "harvey",       "platform": "ashby",      "token": "harvey",               "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": "legal"},
    {"name": "Sierra",          "slug": "sierra",       "platform": "ashby",      "token": "sierra",               "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": "cx_contact_center"},
    {"name": "Cursor",          "slug": "cursor",       "platform": "ashby",      "token": "cursor",               "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": "dev_tools_observability"},
    {"name": "Cognition AI",    "slug": "cognition",    "platform": "ashby",      "token": "cognition",            "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": "dev_tools_observability"},
    {"name": "Magic.dev",       "slug": "magic",        "platform": "ashby",      "token": "magic.dev",            "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": "dev_tools_observability"},
    {"name": "Mercor",          "slug": "mercor",       "platform": "ashby",      "token": "mercor",               "tier": 2, "category": "vertical_ai",  "lab_type": "staffing_firm", "primary_vertical": "hr_recruiting"},
    {"name": "ElevenLabs",      "slug": "elevenlabs",   "platform": "ashby",      "token": "elevenlabs",           "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Perplexity AI",   "slug": "perplexity",   "platform": "ashby",      "token": "perplexity",           "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": "data_analytics"},
    {"name": "Glean",           "slug": "glean",        "platform": "greenhouse", "token": "gleanwork",            "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": "data_analytics"},
    {"name": "Scale AI",        "slug": "scaleai",      "platform": "greenhouse", "token": "scaleai",              "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Databricks",      "slug": "databricks",   "platform": "greenhouse", "token": "databricks",           "tier": 3, "category": "ai_infra",     "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Together AI",     "slug": "together",     "platform": "greenhouse", "token": "togetherai",           "tier": 3, "category": "ai_infra",     "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Runway ML",       "slug": "runway",       "platform": "greenhouse", "token": "runwayml",             "tier": 3, "category": "ai_infra",     "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Stability AI",    "slug": "stability",    "platform": "greenhouse", "token": "stabilityai",          "tier": 3, "category": "ai_infra",     "lab_type": "direct_lab",    "primary_vertical": None},
    {"name": "Physical Intelligence", "slug": "pi",     "platform": "ashby",      "token": "physicalintelligence", "tier": 3, "category": "ai_infra",     "lab_type": "direct_lab",    "primary_vertical": None},
]

SCRAPERS = {}

# ============================================================
# Scrapers
# ============================================================
def strip_html(html):
    if not html:
        return None
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)

def content_hash(title, desc):
    return hashlib.sha256(f"{title}|{desc or ''}".encode()).hexdigest()

def scrape_greenhouse(token):
    resp = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", params={"content": "true"}, timeout=30)
    resp.raise_for_status()
    results = []
    for j in resp.json().get("jobs", []):
        depts = j.get("departments") or []
        html = j.get("content")
        plain = strip_html(html)
        results.append({"external_id": str(j["id"]), "title": j["title"], "description_plain": plain,
                         "description_html": html, "location": (j.get("location") or {}).get("name"),
                         "department": depts[0]["name"] if depts else None, "team": None, "employment_type": None,
                         "url": j.get("absolute_url"), "content_hash": content_hash(j["title"], plain),
                         "published_at": j.get("updated_at")})
    return results

def scrape_ashby(token):
    resp = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{token}", timeout=30)
    resp.raise_for_status()
    results = []
    for j in resp.json().get("jobs", []):
        plain = j.get("descriptionPlain")
        results.append({"external_id": str(j["id"]), "title": j.get("title", ""), "description_plain": plain,
                         "description_html": j.get("descriptionHtml"), "location": j.get("location"),
                         "department": j.get("department"), "team": j.get("team"), "employment_type": j.get("employmentType"),
                         "url": j.get("jobUrl"), "content_hash": content_hash(j.get("title", ""), plain),
                         "published_at": j.get("publishedAt")})
    return results

def scrape_lever(token):
    resp = requests.get(f"https://api.lever.co/v0/postings/{token}", params={"mode": "json"}, timeout=30)
    resp.raise_for_status()
    results = []
    for j in resp.json():
        cats = j.get("categories") or {}
        plain = (j.get("descriptionPlain") or "") + "\n" + (j.get("additionalPlain") or "")
        plain = plain.strip() or None
        pub = None
        if j.get("createdAt"):
            pub = datetime.fromtimestamp(j["createdAt"] / 1000, tz=timezone.utc).isoformat()
        results.append({"external_id": str(j["id"]), "title": j.get("text", ""), "description_plain": plain,
                         "description_html": (j.get("description") or "") + (j.get("additional") or ""),
                         "location": cats.get("location"), "department": cats.get("team"), "team": None,
                         "employment_type": cats.get("commitment"), "url": j.get("hostedUrl"),
                         "content_hash": content_hash(j.get("text", ""), plain), "published_at": pub})
    return results

SCRAPERS = {"greenhouse": scrape_greenhouse, "ashby": scrape_ashby, "lever": scrape_lever}

def esc(v):
    if v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''").replace("\\", "\\\\") + "'"


# ============================================================
# Classification prompt
# ============================================================
CLASSIFY_PROMPT = """You are classifying job postings from AI companies to detect investment-relevant signals about which SOFTWARE VERTICALS these companies are targeting. There are TWO types of signals:

SIGNAL TYPE 1 — "external_product": The company is building an AI product or capability to SELL to customers in that vertical.
SIGNAL TYPE 2 — "internal_displacement": The company is building AI-powered INTERNAL tools that replace what incumbent software vendors provide.

DO NOT CLASSIFY generic roles with no vertical context (Software Engineer, Recruiter, Marketing Manager, etc.)

Available verticals: healthcare, finance, legal, cybersecurity, education, cx_contact_center, data_analytics, dev_tools_observability, hr_recruiting, sales_marketing, autonomous_vehicles, robotics, defense_govtech

Respond with JSON array:
[{"id": <id>, "verticals": [{"slug": "<vertical>", "confidence": <0-1>, "signal": "<phrase>", "signal_type": "<external_product|internal_displacement>", "product_stage": "<research|building|post_launch>", "function": "<domain_expert|engineering|research|sales|marketing|cs|other>"}]}]

Postings:
"""

BATCH_SIZE = 8
BATCH_DELAY = 1.0
MAX_CLASSIFY_BATCHES = 50


def classify_postings(session, postings):
    """Classify a list of postings via Cortex COMPLETE. Returns list of classification dicts."""
    all_results = []
    total = min(len(postings), MAX_CLASSIFY_BATCHES * BATCH_SIZE)
    postings = postings[:total]

    for i in range(0, len(postings), BATCH_SIZE):
        batch = postings[i:i+BATCH_SIZE]
        compact = json.dumps([{"id": p["id"], "title": p["title"], "desc": (p.get("desc") or "")[:500]} for p in batch])
        prompt = CLASSIFY_PROMPT + compact

        try:
            rows = session.sql(f"SELECT SNOWFLAKE.CORTEX.COMPLETE('claude-haiku-4-5', {esc(prompt)}) AS r").collect()
            raw = rows[0]["R"].strip() if rows and rows[0]["R"] else ""

            # Extract JSON array
            start = raw.find("[")
            if start == -1:
                continue
            depth = 0
            end = start
            for ci, ch in enumerate(raw[start:], start):
                if ch == "[": depth += 1
                elif ch == "]":
                    depth -= 1
                    if depth == 0:
                        end = ci + 1
                        break
            parsed = json.loads(raw[start:end])

            for item in parsed:
                for v in item.get("verticals", []):
                    all_results.append({
                        "posting_id": item["id"],
                        "vertical_slug": v.get("slug"),
                        "confidence": v.get("confidence", 0.5),
                        "signal": v.get("signal", ""),
                        "signal_type": v.get("signal_type"),
                        "product_stage": v.get("product_stage"),
                        "function": v.get("function"),
                    })
        except Exception:
            pass  # skip batch on error

        time.sleep(BATCH_DELAY)

    return all_results


# ============================================================
# Main handler
# ============================================================
def main(session):
    now = datetime.now(timezone.utc)
    now_str = now.isoformat()
    today_str = str(now.date())

    # 1. Ensure companies exist
    for cfg in COMPANY_CONFIGS:
        pv = "NULL" if not cfg.get("primary_vertical") else f"'{cfg['primary_vertical']}'"
        lt = cfg.get("lab_type", "direct_lab")
        session.sql(f"""
            MERGE INTO companies AS t
            USING (SELECT '{cfg["slug"]}' AS slug) AS s ON t.slug = s.slug
            WHEN NOT MATCHED THEN INSERT (name, slug, entity_type, tier, primary_vertical, board_platform, board_token, category, lab_type)
            VALUES ('{cfg["name"]}', '{cfg["slug"]}', 'disruptor', {cfg["tier"]}, {pv}, '{cfg["platform"]}', '{cfg["token"]}', '{cfg["category"]}', '{lt}')
        """).collect()

    rows = session.sql("SELECT slug, id FROM companies").collect()
    id_map = {r["SLUG"]: r["ID"] for r in rows}

    # 2. Scrape all companies
    all_postings = []
    errors = []
    for cfg in COMPANY_CONFIGS:
        try:
            postings = SCRAPERS[cfg["platform"]](cfg["token"])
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
            published_at STRING, now_ts STRING
        )
    """).collect()
    session.sql("TRUNCATE TABLE tmp_postings").collect()

    total = 0
    for cfg, postings in all_postings:
        cid = id_map[cfg["slug"]]
        for p in postings:
            session.sql(f"""
                INSERT INTO tmp_postings VALUES (
                    {cid}, {esc(p['external_id'])}, {esc(p['title'])},
                    {esc(p['description_plain'])}, {esc(p['description_html'])},
                    {esc(p['location'])}, {esc(p['department'])}, {esc(p['team'])},
                    {esc(p['employment_type'])}, {esc(p['url'])}, {esc(p['content_hash'])},
                    {esc(p.get('published_at'))}, '{now_str}'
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
            content_hash = s.content_hash, published_at = TRY_TO_TIMESTAMP_TZ(s.published_at),
            last_seen_at = s.now_ts, updated_at = s.now_ts, is_active = TRUE, removed_at = NULL
        WHEN MATCHED THEN UPDATE SET
            last_seen_at = s.now_ts, is_active = TRUE, removed_at = NULL,
            published_at = COALESCE(t.published_at, TRY_TO_TIMESTAMP_TZ(s.published_at))
        WHEN NOT MATCHED THEN INSERT (
            company_id, external_id, title, description_plain, description_html,
            location, department, team, employment_type, url,
            content_hash, published_at, first_seen_at, last_seen_at
        ) VALUES (
            s.company_id, s.external_id, s.title, s.description_plain, s.description_html,
            s.location, s.department, s.team, s.employment_type, s.url,
            s.content_hash, TRY_TO_TIMESTAMP_TZ(s.published_at), s.now_ts, s.now_ts
        )
    """).collect()

    # 6. Mark removed
    session.sql(f"""
        UPDATE raw_job_postings SET is_active = FALSE, removed_at = '{now_str}'
        WHERE is_active = TRUE
          AND NOT EXISTS (SELECT 1 FROM tmp_postings tp WHERE tp.company_id = raw_job_postings.company_id AND tp.external_id = raw_job_postings.external_id)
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
            WHEN MATCHED THEN UPDATE SET posting_ids = PARSE_JSON('{ext_json}'), posting_count = {len(ext_ids)}, scrape_run_id = {run_id}
            WHEN NOT MATCHED THEN INSERT (scrape_run_id, company_id, snapshot_date, posting_ids, posting_count)
            VALUES ({run_id}, {cid}, '{today_str}', PARSE_JSON('{ext_json}'), {len(ext_ids)})
        """).collect()

    # 8. Classify NEW/CHANGED postings only (not the full backlog)
    new_postings = session.sql("""
        SELECT rjp.id, rjp.title, LEFT(rjp.description_plain, 500) AS desc
        FROM raw_job_postings rjp
        WHERE rjp.is_active = TRUE AND rjp.first_seen_at = rjp.last_seen_at
          AND NOT EXISTS (SELECT 1 FROM posting_classifications pc WHERE pc.posting_id = rjp.id)
        ORDER BY rjp.company_id
    """).collect()

    if new_postings:
        posting_dicts = [{"id": r["ID"], "title": r["TITLE"], "desc": r["DESC"]} for r in new_postings]
        classifications = classify_postings(session, posting_dicts)

        # Get vertical ID map
        v_rows = session.sql("SELECT slug, id FROM industry_verticals").collect()
        v_map = {r["SLUG"]: r["ID"] for r in v_rows}

        for c in classifications:
            vid = v_map.get(c["vertical_slug"])
            if not vid:
                continue
            try:
                session.sql(f"""
                    INSERT INTO posting_classifications
                      (posting_id, vertical_id, confidence, classification_method, matched_signals, signal_type, product_stage, function)
                    SELECT {c['posting_id']}, {vid}, {c['confidence']}, 'cortex',
                           ARRAY_CONSTRUCT({esc(c['signal'])}), {esc(c.get('signal_type'))},
                           {esc(c.get('product_stage'))}, {esc(c.get('function'))}
                """).collect()
            except Exception:
                pass

    # 9. Compute signal scores
    session.sql(f"""
        MERGE INTO signal_scores AS t
        USING (
            SELECT '{today_str}' AS score_date, iv.id AS vertical_id,
                   COALESCE(SUM(CASE WHEN c.tier = 1 THEN 1 ELSE 0 END), 0) AS tier1_postings,
                   COALESCE(SUM(CASE WHEN c.tier = 2 THEN 1 ELSE 0 END), 0) AS tier2_postings,
                   COALESCE(SUM(CASE WHEN c.tier = 3 THEN 1 ELSE 0 END), 0) AS tier3_postings
            FROM posting_classifications pc
            JOIN raw_job_postings rjp ON rjp.id = pc.posting_id
            JOIN companies c ON c.id = rjp.company_id
            JOIN industry_verticals iv ON iv.id = pc.vertical_id
            WHERE rjp.is_active = TRUE
            GROUP BY iv.id
        ) AS s ON t.score_date = s.score_date AND t.vertical_id = s.vertical_id
        WHEN MATCHED THEN UPDATE SET tier1_postings = s.tier1_postings, tier2_postings = s.tier2_postings,
            tier3_postings = s.tier3_postings, composite_score = (s.tier1_postings * 1.0) + (s.tier2_postings * 0.5) + (s.tier3_postings * 0.2)
        WHEN NOT MATCHED THEN INSERT (score_date, vertical_id, tier1_postings, tier2_postings, tier3_postings, composite_score)
        VALUES (s.score_date, s.vertical_id, s.tier1_postings, s.tier2_postings, s.tier3_postings,
                (s.tier1_postings * 1.0) + (s.tier2_postings * 0.5) + (s.tier3_postings * 0.2))
    """).collect()

    # 10. Update scrape run
    end_str = datetime.now(timezone.utc).isoformat()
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
        "new_classified": len(classifications) if new_postings else 0,
        "errors": errors,
    }
$$;


-- Update the task schedule (keep current 3pm Pacific)
CREATE OR REPLACE TASK daily_scrape_task
  WAREHOUSE = COMPUTE_WH
  SCHEDULE = 'USING CRON 0 15 * * * America/Los_Angeles'
  COMMENT = 'Daily pipeline: scrape + classify + score (3pm Pacific)'
AS
  CALL run_daily_pipeline();

ALTER TASK daily_scrape_task RESUME;
