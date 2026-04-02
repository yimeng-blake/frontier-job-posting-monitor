-- Backfill classification task
-- Runs every 30 minutes, classifies up to 400 unclassified postings per run.
-- Automatically suspends itself when the backlog is empty.

CREATE OR REPLACE PROCEDURE backfill_classifications()
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.11'
PACKAGES = ('snowflake-snowpark-python')
HANDLER = 'main'
EXECUTE AS CALLER
AS
$$
import json
import time

BATCH_SIZE = 8
MAX_BATCHES = 50
BATCH_DELAY = 1.0

CLASSIFY_PROMPT = """You are classifying job postings from AI companies to detect investment-relevant signals about which SOFTWARE VERTICALS these companies are targeting. There are TWO types of signals:

SIGNAL TYPE 1 — "external_product": The company is building an AI product or capability to SELL to customers in that vertical.
SIGNAL TYPE 2 — "internal_displacement": The company is building AI-powered INTERNAL tools that replace what incumbent software vendors provide.

DO NOT CLASSIFY generic roles with no vertical context (Software Engineer, Recruiter, Marketing Manager, etc.)

Available verticals: healthcare, finance, legal, cybersecurity, education, cx_contact_center, data_analytics, dev_tools_observability, hr_recruiting, sales_marketing, autonomous_vehicles, robotics, defense_govtech

Respond with JSON array:
[{"id": <id>, "verticals": [{"slug": "<vertical>", "confidence": <0-1>, "signal": "<phrase>", "signal_type": "<external_product|internal_displacement>", "product_stage": "<research|building|post_launch>", "function": "<domain_expert|engineering|research|sales|marketing|cs|other>"}]}]

Postings:
"""


def esc(v):
    if v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''").replace("\\", "\\\\") + "'"


def main(session):
    # Check how many need classifying
    remaining = session.sql("""
        SELECT COUNT(*) AS cnt FROM raw_job_postings p
        WHERE p.is_active = TRUE
          AND NOT EXISTS (SELECT 1 FROM posting_classifications pc WHERE pc.posting_id = p.id)
    """).collect()[0]["CNT"]

    if remaining == 0:
        # Nothing to do — suspend the task so it stops running
        session.sql("ALTER TASK backfill_classify_task SUSPEND").collect()
        return {"status": "complete", "remaining": 0, "message": "Backlog empty, task suspended"}

    # Get batch of unclassified postings
    rows = session.sql(f"""
        SELECT p.id, p.title, LEFT(p.description_plain, 500) AS desc
        FROM raw_job_postings p
        WHERE p.is_active = TRUE
          AND NOT EXISTS (SELECT 1 FROM posting_classifications pc WHERE pc.posting_id = p.id)
        ORDER BY p.company_id
        LIMIT {MAX_BATCHES * BATCH_SIZE}
    """).collect()

    postings = [{"id": r["ID"], "title": r["TITLE"], "desc": r["DESC"]} for r in rows]

    # Get vertical ID map
    v_rows = session.sql("SELECT slug, id FROM industry_verticals").collect()
    v_map = {r["SLUG"]: r["ID"] for r in v_rows}

    total_inserted = 0

    for i in range(0, len(postings), BATCH_SIZE):
        batch = postings[i:i+BATCH_SIZE]
        compact = json.dumps([{"id": p["id"], "title": p["title"], "desc": (p.get("desc") or "")[:500]} for p in batch])
        prompt = CLASSIFY_PROMPT + compact

        try:
            result_rows = session.sql(f"SELECT SNOWFLAKE.CORTEX.COMPLETE('claude-haiku-4-5', {esc(prompt)}) AS r").collect()
            raw = result_rows[0]["R"].strip() if result_rows and result_rows[0]["R"] else ""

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
                    vid = v_map.get(v.get("slug"))
                    if not vid:
                        continue
                    try:
                        session.sql(f"""
                            INSERT INTO posting_classifications
                              (posting_id, vertical_id, confidence, classification_method,
                               matched_signals, signal_type, product_stage, function)
                            SELECT {item['id']}, {vid}, {v.get('confidence', 0.5)}, 'cortex',
                                   ARRAY_CONSTRUCT({esc(v.get('signal', ''))}),
                                   {esc(v.get('signal_type'))},
                                   {esc(v.get('product_stage'))},
                                   {esc(v.get('function'))}
                        """).collect()
                        total_inserted += 1
                    except Exception:
                        pass
        except Exception:
            pass

        time.sleep(BATCH_DELAY)

    new_remaining = remaining - len(postings)
    return {
        "status": "progress",
        "classified_this_run": total_inserted,
        "processed": len(postings),
        "remaining_estimate": max(new_remaining, 0),
    }
$$;


-- Task: runs every 30 minutes until backlog is empty, then suspends itself
CREATE OR REPLACE TASK backfill_classify_task
  WAREHOUSE = COMPUTE_WH
  SCHEDULE = 'USING CRON */30 * * * * America/Los_Angeles'
  COMMENT = 'Backfill classification — runs every 30 min, self-suspends when done'
AS
  CALL backfill_classifications();

ALTER TASK backfill_classify_task RESUME;
