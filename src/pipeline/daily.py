from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timezone

import httpx

from src.classifier.cortex import classify_all
from src.config import AppConfig
from src.db import execute, fetchall, fetchone, snowflake_cursor
from src.classifier.daily_brief import generate_daily_brief
from src.classifier.summarizer import generate_all_summaries
from src.differ.detector import (
    Alert,
    ChangeReport,
    compute_signal_scores,
    detect_changes,
    generate_alerts,
)
from src.pipeline.aggregation import compute_lab_vertical_stages, compute_ticker_exposure_scores
from src.scrapers.base import NormalizedPosting
from src.scrapers.registry import COMPANY_CONFIGS, get_scraper

logger = logging.getLogger(__name__)

ZERO_POSTING_THRESHOLD = 10  # skip diff if company had N+ postings but returns 0


async def _scrape_one(config: dict) -> tuple[dict, list[NormalizedPosting] | Exception]:
    """Scrape a single company. Returns (config, postings_or_exception)."""
    scraper = get_scraper(config)
    try:
        postings = await scraper.fetch_all()
        logger.info("%s: %d postings", config["name"], len(postings))
        return config, postings
    except Exception as e:
        logger.error("%s: scrape failed — %s", config["name"], e)
        return config, e


async def scrape_all() -> list[tuple[dict, list[NormalizedPosting]]]:
    """Scrape all companies concurrently. Returns successful results only."""
    tasks = [_scrape_one(cfg) for cfg in COMPANY_CONFIGS]
    raw_results = await asyncio.gather(*tasks)

    successes = []
    failures = []
    for config, result in raw_results:
        if isinstance(result, Exception):
            failures.append((config["name"], str(result)))
        else:
            successes.append((config, result))

    if failures:
        logger.warning("Failed scrapes: %s", failures)
    return successes


def _get_or_create_company(cur, config: dict) -> int:
    """Get company ID from DB, or insert it."""
    row = fetchone(cur, "SELECT id FROM companies WHERE slug = %s", (config["slug"],))
    if row:
        return row[0]

    execute(cur, """
        INSERT INTO companies (name, slug, entity_type, tier, primary_vertical, board_platform, board_token, category, lab_type)
        VALUES (%s, %s, 'disruptor', %s, %s, %s, %s, %s, %s)
    """, (
        config["name"], config["slug"], config["tier"],
        config.get("primary_vertical"), config["platform"],
        config["token"], config["category"], config.get("lab_type", "direct_lab"),
    ))
    row = fetchone(cur, "SELECT id FROM companies WHERE slug = %s", (config["slug"],))
    return row[0]


def _upsert_postings(cur, company_id: int, postings: list[NormalizedPosting], now: datetime) -> list[int]:
    """Batch MERGE postings via temp table. Returns list of posting IDs present today."""
    if not postings:
        return []

    now_str = now.isoformat()

    # 1. Create temp table and bulk load via multi-row INSERT (chunked)
    execute(cur, """
        CREATE TEMPORARY TABLE IF NOT EXISTS tmp_postings (
            company_id NUMBER, external_id STRING, title STRING,
            description_plain STRING, description_html STRING,
            location STRING, department STRING, team STRING,
            employment_type STRING, url STRING, content_hash STRING,
            published_at STRING, metadata_json STRING, now_ts STRING
        )
    """)
    execute(cur, "TRUNCATE TABLE tmp_postings")

    # Build multi-row INSERT in chunks of 100 (reduces round trips from N to N/100)
    CHUNK = 100
    all_rows = [
        (company_id, p.external_id, p.title, p.description_plain, p.description_html,
         p.location, p.department, p.team, p.employment_type, p.url,
         p.content_hash, p.published_at, json.dumps(p.metadata) if p.metadata else None, now_str)
        for p in postings
    ]
    for i in range(0, len(all_rows), CHUNK):
        chunk = all_rows[i : i + CHUNK]
        placeholders = ",".join(["(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"] * len(chunk))
        flat_params = [val for row in chunk for val in row]
        cur.execute(
            f"INSERT INTO tmp_postings VALUES {placeholders}",
            flat_params,
        )
    logger.info("  Staged %d postings in %d chunks", len(all_rows), (len(all_rows) + CHUNK - 1) // CHUNK)

    # 2. Single MERGE from temp table
    execute(cur, """
        MERGE INTO raw_job_postings AS t
        USING tmp_postings AS s
        ON t.company_id = s.company_id AND t.external_id = s.external_id
        WHEN MATCHED AND t.content_hash != s.content_hash THEN UPDATE SET
            title = s.title, description_plain = s.description_plain,
            description_html = s.description_html, location = s.location,
            department = s.department, team = s.team,
            employment_type = s.employment_type, url = s.url,
            content_hash = s.content_hash, published_at = TRY_TO_TIMESTAMP_TZ(s.published_at),
            metadata_json = TRY_PARSE_JSON(s.metadata_json),
            last_seen_at = s.now_ts, updated_at = s.now_ts, is_active = TRUE, removed_at = NULL
        WHEN MATCHED THEN UPDATE SET
            last_seen_at = s.now_ts, is_active = TRUE, removed_at = NULL
        WHEN NOT MATCHED THEN INSERT (
            company_id, external_id, title, description_plain, description_html,
            location, department, team, employment_type, url,
            content_hash, published_at, metadata_json, first_seen_at, last_seen_at
        ) VALUES (
            s.company_id, s.external_id, s.title, s.description_plain, s.description_html,
            s.location, s.department, s.team, s.employment_type, s.url,
            s.content_hash, TRY_TO_TIMESTAMP_TZ(s.published_at), TRY_PARSE_JSON(s.metadata_json),
            s.now_ts, s.now_ts
        )
    """)
    logger.info("  MERGE complete for company_id=%d", company_id)

    # 3. Get all posting IDs for this company (join against temp table — no huge IN clause)
    id_rows = fetchall(cur, """
        SELECT rjp.id FROM raw_job_postings rjp
        JOIN tmp_postings tp ON rjp.company_id = tp.company_id AND rjp.external_id = tp.external_id
    """)

    return [r[0] for r in id_rows]


def _mark_removed(cur, company_id: int, active_external_ids: set[str], now: datetime) -> list[str]:
    """Mark postings not in today's scrape as removed. Returns removed external_ids."""
    if not active_external_ids:
        return []

    # Use tmp_postings (still populated from upsert) to find removed via LEFT JOIN
    rows = fetchall(cur, """
        SELECT rjp.external_id FROM raw_job_postings rjp
        LEFT JOIN tmp_postings tp ON rjp.external_id = tp.external_id AND rjp.company_id = tp.company_id
        WHERE rjp.company_id = %s AND rjp.is_active = TRUE AND tp.external_id IS NULL
    """, (company_id,))
    removed_eids = [row[0] for row in rows]

    if removed_eids:
        execute(cur, """
            UPDATE raw_job_postings
            SET is_active = FALSE, removed_at = %s
            WHERE company_id = %s AND is_active = TRUE
              AND external_id NOT IN (SELECT external_id FROM tmp_postings WHERE company_id = %s)
        """, (now.isoformat(), company_id, company_id))

    return removed_eids


def _get_prev_hashes_from_python(cur, company_id: int, today: date) -> dict[str, str]:
    """Get {external_id: content_hash} for all active postings of this company before today.
    Uses a simple query — no huge IN clauses."""
    rows = fetchall(cur, """
        SELECT external_id, content_hash FROM raw_job_postings
        WHERE company_id = %s AND is_active = TRUE AND first_seen_at < %s
    """, (company_id, str(today)))
    return {r[0]: r[1] for r in rows}


def _get_prev_snapshot(cur, company_id: int, today: date) -> dict[str, str]:
    """Get {external_id: content_hash} from the most recent snapshot before today."""
    row = fetchone(cur, """
        SELECT posting_ids FROM daily_snapshots
        WHERE company_id = %s AND snapshot_date < %s
        ORDER BY snapshot_date DESC LIMIT 1
    """, (company_id, str(today)))

    if not row or not row[0]:
        return {}

    # posting_ids is an ARRAY of posting IDs
    ids = row[0]
    if not ids:
        return {}

    placeholders = ",".join(["%s"] * len(ids))
    rows = fetchall(cur, f"""
        SELECT external_id, content_hash FROM raw_job_postings
        WHERE id IN ({placeholders})
    """, tuple(ids))
    return {r[0]: r[1] for r in rows}


def _store_changes(cur, scrape_run_id: int, company_id: int, report: ChangeReport, today: date) -> None:
    """Write change records to posting_changes table."""
    for eid in report.added_ids:
        row = fetchone(cur, """
            SELECT id, title FROM raw_job_postings
            WHERE company_id = %s AND external_id = %s
        """, (company_id, eid))
        if row:
            execute(cur, """
                INSERT INTO posting_changes (scrape_run_id, company_id, posting_id, change_type, change_date, new_title)
                VALUES (%s, %s, %s, 'added', %s, %s)
            """, (scrape_run_id, company_id, row[0], str(today), row[1]))

    for eid in report.removed_ids:
        row = fetchone(cur, """
            SELECT id, title FROM raw_job_postings
            WHERE company_id = %s AND external_id = %s
        """, (company_id, eid))
        if row:
            execute(cur, """
                INSERT INTO posting_changes (scrape_run_id, company_id, posting_id, change_type, change_date, old_title)
                VALUES (%s, %s, %s, 'removed', %s, %s)
            """, (scrape_run_id, company_id, row[0], str(today), row[1]))

    for eid in report.modified_ids:
        row = fetchone(cur, """
            SELECT id, title FROM raw_job_postings
            WHERE company_id = %s AND external_id = %s
        """, (company_id, eid))
        if row:
            execute(cur, """
                INSERT INTO posting_changes (scrape_run_id, company_id, posting_id, change_type, change_date, new_title)
                VALUES (%s, %s, %s, 'modified', %s, %s)
            """, (scrape_run_id, company_id, row[0], str(today), row[1]))


def _store_alerts(cur, alerts: list[Alert]) -> None:
    """Write alerts to the alerts table."""
    for a in alerts:
        # Look up vertical ID if we have a slug
        vertical_id = None
        if a.related_vertical_slug:
            row = fetchone(cur, "SELECT id FROM industry_verticals WHERE slug = %s", (a.related_vertical_slug,))
            if row:
                vertical_id = row[0]

        execute(cur, """
            INSERT INTO alerts (
                alert_type, severity, title, body,
                source_company_id, related_vertical_id,
                affected_tickers, data_json
            ) SELECT %s, %s, %s, %s, %s, %s,
                     PARSE_JSON(%s), PARSE_JSON(%s)
        """, (
            a.alert_type, a.severity, a.title, a.body,
            a.source_company_id, vertical_id,
            json.dumps(a.affected_tickers), json.dumps(a.data),
        ))


def _classify_new_postings(cur, company_id: int, added_external_ids: list[str], modified_external_ids: list[str]) -> None:
    """Classify newly added and modified postings via Cortex."""
    all_eids = added_external_ids + modified_external_ids
    if not all_eids:
        return

    placeholders = ",".join(["%s"] * len(all_eids))
    rows = fetchall(cur, f"""
        SELECT id, title, description_plain FROM raw_job_postings
        WHERE company_id = %s AND external_id IN ({placeholders})
    """, (company_id, *all_eids))

    postings = [{"id": r[0], "title": r[1], "description_plain": r[2]} for r in rows]
    if not postings:
        return

    # Delete old classifications for modified postings
    if modified_external_ids:
        mod_placeholders = ",".join(["%s"] * len(modified_external_ids))
        mod_rows = fetchall(cur, f"""
            SELECT id FROM raw_job_postings
            WHERE company_id = %s AND external_id IN ({mod_placeholders})
        """, (company_id, *modified_external_ids))
        mod_ids = [r[0] for r in mod_rows]
        if mod_ids:
            id_placeholders = ",".join(["%s"] * len(mod_ids))
            execute(cur, f"DELETE FROM posting_classifications WHERE posting_id IN ({id_placeholders})", tuple(mod_ids))

    results = classify_all(cur, postings)
    for r in results:
        # Look up vertical ID
        v_row = fetchone(cur, "SELECT id FROM industry_verticals WHERE slug = %s", (r.vertical_slug,))
        if not v_row:
            continue
        execute(cur, """
            INSERT INTO posting_classifications (posting_id, vertical_id, confidence, classification_method, matched_signals, signal_type, product_stage, function)
            SELECT %s, %s, %s, 'cortex', ARRAY_CONSTRUCT(%s), %s, %s, %s
            WHERE NOT EXISTS (
                SELECT 1 FROM posting_classifications WHERE posting_id = %s AND vertical_id = %s
            )
        """, (r.posting_id, v_row[0], r.confidence, r.signal, r.signal_type, r.product_stage, r.function, r.posting_id, v_row[0]))


async def run_daily_pipeline(cfg: AppConfig, skip_classify: bool = False) -> dict:
    """Main orchestrator — minimizes Snowflake round-trips by batching all companies."""
    now = datetime.now(timezone.utc)
    today = now.date()
    now_str = now.isoformat()
    logger.info("=== Daily pipeline started: %s ===", today)

    # 1. Scrape all companies (async, ~3 seconds)
    results = await scrape_all()

    with snowflake_cursor(cfg.snowflake) as cur:
        # Ensure all companies exist in DB and build lookup
        company_id_map: dict[str, int] = {}
        for config, _ in results:
            company_id_map[config["slug"]] = _get_or_create_company(cur, config)

        # Create scrape run
        execute(cur, "INSERT INTO scrape_runs (started_at) VALUES (%s)", (now_str,))
        run_row = fetchone(cur, "SELECT MAX(id) FROM scrape_runs")
        scrape_run_id = run_row[0]

        # 2. Stage ALL postings from all companies into one temp table
        execute(cur, """
            CREATE TEMPORARY TABLE IF NOT EXISTS tmp_postings (
                company_id NUMBER, external_id STRING, title STRING,
                description_plain STRING, description_html STRING,
                location STRING, department STRING, team STRING,
                employment_type STRING, url STRING, content_hash STRING,
                now_ts STRING
            )
        """)
        execute(cur, "TRUNCATE TABLE tmp_postings")

        CHUNK = 100
        all_rows = []
        for config, postings in results:
            cid = company_id_map[config["slug"]]
            for p in postings:
                all_rows.append((
                    cid, p.external_id, p.title, p.description_plain, p.description_html,
                    p.location, p.department, p.team, p.employment_type, p.url,
                    p.content_hash, p.published_at, json.dumps(p.metadata) if p.metadata else None, now_str,
                ))

        for i in range(0, len(all_rows), CHUNK):
            chunk = all_rows[i : i + CHUNK]
            placeholders = ",".join(["(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"] * len(chunk))
            flat = [val for row in chunk for val in row]
            cur.execute(f"INSERT INTO tmp_postings VALUES {placeholders}", flat)

        logger.info("Staged %d postings in %d chunks", len(all_rows), (len(all_rows) + CHUNK - 1) // CHUNK)

        # 3. Single MERGE for ALL companies at once
        execute(cur, """
            MERGE INTO raw_job_postings AS t
            USING tmp_postings AS s
            ON t.company_id = s.company_id AND t.external_id = s.external_id
            WHEN MATCHED AND t.content_hash != s.content_hash THEN UPDATE SET
                title = s.title, description_plain = s.description_plain,
                description_html = s.description_html, location = s.location,
                department = s.department, team = s.team,
                employment_type = s.employment_type, url = s.url,
                content_hash = s.content_hash, published_at = TRY_TO_TIMESTAMP_TZ(s.published_at),
                metadata_json = TRY_PARSE_JSON(s.metadata_json),
                last_seen_at = s.now_ts, updated_at = s.now_ts, is_active = TRUE, removed_at = NULL
            WHEN MATCHED THEN UPDATE SET
                last_seen_at = s.now_ts, is_active = TRUE, removed_at = NULL,
                published_at = COALESCE(t.published_at, TRY_TO_TIMESTAMP_TZ(s.published_at)),
                metadata_json = COALESCE(TRY_PARSE_JSON(s.metadata_json), t.metadata_json)
            WHEN NOT MATCHED THEN INSERT (
                company_id, external_id, title, description_plain, description_html,
                location, department, team, employment_type, url,
                content_hash, published_at, metadata_json, first_seen_at, last_seen_at
            ) VALUES (
                s.company_id, s.external_id, s.title, s.description_plain, s.description_html,
                s.location, s.department, s.team, s.employment_type, s.url,
                s.content_hash, TRY_TO_TIMESTAMP_TZ(s.published_at), TRY_PARSE_JSON(s.metadata_json),
                s.now_ts, s.now_ts
            )
        """)
        logger.info("MERGE complete for all companies")

        # 4. Mark removed postings (active in DB but not in today's scrape)
        execute(cur, """
            UPDATE raw_job_postings
            SET is_active = FALSE, removed_at = %s
            WHERE is_active = TRUE
              AND NOT EXISTS (
                  SELECT 1 FROM tmp_postings tp
                  WHERE tp.company_id = raw_job_postings.company_id
                    AND tp.external_id = raw_job_postings.external_id
              )
              AND company_id IN (SELECT DISTINCT company_id FROM tmp_postings)
        """, (now_str,))
        logger.info("Marked removed postings")

        # 5. Save snapshots — use external_ids (from Python) instead of DB IDs
        total_postings = 0
        companies_scraped = 0
        all_alerts: list[Alert] = []

        for config, postings in results:
            cid = company_id_map[config["slug"]]
            tier = config["tier"]
            primary_vertical = config.get("primary_vertical")
            ext_ids = [p.external_id for p in postings]
            today_hashes = {p.external_id: p.content_hash for p in postings}

            # Save snapshot with external_id list
            execute(cur, """
                MERGE INTO daily_snapshots AS t
                USING (SELECT %s AS company_id, %s AS snapshot_date) AS s
                ON t.company_id = s.company_id AND t.snapshot_date = s.snapshot_date
                WHEN MATCHED THEN UPDATE SET
                    posting_ids = PARSE_JSON(%s), posting_count = %s, scrape_run_id = %s
                WHEN NOT MATCHED THEN INSERT (
                    scrape_run_id, company_id, snapshot_date, posting_ids, posting_count
                ) VALUES (%s, %s, %s, PARSE_JSON(%s), %s)
            """, (
                cid, str(today),
                json.dumps(ext_ids), len(ext_ids), scrape_run_id,
                scrape_run_id, cid, str(today), json.dumps(ext_ids), len(ext_ids),
            ))

            # Diff against previous snapshot (uses Python data, no extra SQL)
            prev_hashes = _get_prev_hashes_from_python(cur, cid, today)
            report = detect_changes(cid, config["name"], today_hashes, prev_hashes)

            if report.has_changes:
                _store_changes(cur, scrape_run_id, cid, report, today)
                if not skip_classify:
                    _classify_new_postings(cur, cid, report.added_ids, report.modified_ids)
                alerts = generate_alerts(cur, report, tier, primary_vertical, today)
                all_alerts.extend(alerts)

            total_postings += len(postings)
            companies_scraped += 1

        logger.info("Snapshots saved for %d companies", companies_scraped)

        # 8. Store alerts
        if all_alerts:
            _store_alerts(cur, all_alerts)
            logger.info("Generated %d alerts", len(all_alerts))

        # 9. Compute signal scores
        if not skip_classify:
            compute_signal_scores(cur, today)

        # 10. Compute lab×vertical stages and ticker exposure scores
        if not skip_classify:
            try:
                compute_lab_vertical_stages(cur, today)
                compute_ticker_exposure_scores(cur, today)
            except Exception:
                logger.exception("Aggregation (stages/exposure) failed — non-fatal")

        # 11. Generate daily intelligence brief (with memory of prior briefs)
        if not skip_classify:
            try:
                generate_daily_brief(cur, today)
                generate_all_summaries(cur, str(today))
            except Exception:
                logger.exception("Brief/summary generation failed — non-fatal")

        # 12. Update scrape run
        execute(cur, """
            UPDATE scrape_runs SET
                completed_at = %s, status = 'success',
                companies_scraped = %s, total_postings = %s
            WHERE id = %s
        """, (datetime.now(timezone.utc).isoformat(), companies_scraped, total_postings, scrape_run_id))

    # 13. Notify on critical/warning alerts
    critical_alerts = [a for a in all_alerts if a.severity in ("critical", "warning")]
    if critical_alerts and cfg.slack_webhook_url:
        await _send_slack_notifications(cfg.slack_webhook_url, critical_alerts)

    summary = {
        "date": str(today),
        "companies_scraped": companies_scraped,
        "total_postings": total_postings,
        "alerts": len(all_alerts),
        "critical_alerts": len([a for a in all_alerts if a.severity == "critical"]),
    }
    logger.info("=== Pipeline complete: %s ===", summary)
    return summary


async def _send_slack_notifications(webhook_url: str, alerts: list[Alert]) -> None:
    """Send alert summary to Slack."""
    lines = []
    for a in alerts:
        emoji = ":red_circle:" if a.severity == "critical" else ":large_yellow_circle:"
        tickers = ", ".join(a.affected_tickers) if a.affected_tickers else "none"
        lines.append(f"{emoji} *{a.title}*\n{a.body}\nTickers: `{tickers}`")

    text = "\n\n".join(lines)
    payload = {"text": f"*Frontier Monitor Alerts*\n\n{text}"}

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(webhook_url, json=payload)
    except Exception:
        logger.exception("Failed to send Slack notification")
