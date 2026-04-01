"""Classify all unclassified active postings via Cortex — writes per-batch, crash-safe."""
from __future__ import annotations

import logging
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import AppConfig
from src.classifier.cortex import classify_batch
from src.db import snowflake_cursor, fetchall, fetchone, execute

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

BATCH_SIZE = 8
QUERY_TIMEOUT = 60     # seconds per Cortex call
BATCH_DELAY = 1.0      # seconds between batches
MAX_BATCHES = 100      # hard cap per run — prevent account lockout on backfills
                       # 100 batches = 800 postings. If more need classifying,
                       # run the script again. Better to take 2 runs than get locked out.


def main():
    cfg = AppConfig.from_env()
    with snowflake_cursor(cfg.snowflake) as cur:
        # Set query timeout
        execute(cur, f"ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = {QUERY_TIMEOUT}")

        # Get unclassified postings
        rows = fetchall(cur, """
            SELECT p.id, p.title, p.description_plain
            FROM raw_job_postings p
            WHERE p.is_active = TRUE
              AND NOT EXISTS (
                  SELECT 1 FROM posting_classifications pc WHERE pc.posting_id = p.id
              )
            ORDER BY p.company_id
        """)
        logger.info("Found %d unclassified postings", len(rows))

        if not rows:
            logger.info("Nothing to classify")
            return

        postings = [{"id": r[0], "title": r[1], "description_plain": r[2]} for r in rows]
        total_batches = (len(postings) + BATCH_SIZE - 1) // BATCH_SIZE
        total_inserted = 0
        total_classified = 0

        if total_batches > MAX_BATCHES:
            logger.info("Capping at %d batches (%d postings). Run again for the rest.",
                        MAX_BATCHES, MAX_BATCHES * BATCH_SIZE)
            postings = postings[: MAX_BATCHES * BATCH_SIZE]
            total_batches = MAX_BATCHES

        for i in range(0, len(postings), BATCH_SIZE):
            batch = postings[i : i + BATCH_SIZE]
            batch_num = i // BATCH_SIZE + 1
            start = time.time()

            try:
                results = classify_batch(cur, batch)
                elapsed = time.time() - start
                total_classified += len(results)

                # Write immediately to DB
                for r in results:
                    v_row = fetchone(cur, "SELECT id FROM industry_verticals WHERE slug = %s", (r.vertical_slug,))
                    if not v_row:
                        continue
                    try:
                        execute(cur, """
                            INSERT INTO posting_classifications
                              (posting_id, vertical_id, confidence, classification_method, matched_signals, signal_type, product_stage, function)
                            SELECT %s, %s, %s, 'cortex', ARRAY_CONSTRUCT(%s), %s, %s, %s
                        """, (r.posting_id, v_row[0], r.confidence, r.signal, r.signal_type, r.product_stage, r.function))
                        total_inserted += 1
                    except Exception:
                        pass  # duplicate

                if batch_num % 10 == 0 or batch_num <= 3 or batch_num == total_batches:
                    logger.info(
                        "Batch %d/%d — %.1fs — %d classified, %d inserted total",
                        batch_num, total_batches, elapsed, total_classified, total_inserted,
                    )

            except Exception as e:
                elapsed = time.time() - start
                logger.warning("Batch %d/%d failed (%.1fs): %s", batch_num, total_batches, elapsed, str(e)[:80])

            # Pace requests to avoid account lockout
            time.sleep(BATCH_DELAY)

        logger.info("=== Done: %d classifications, %d inserted ===", total_classified, total_inserted)

        # Summary
        summary = fetchall(cur, """
            SELECT iv.slug, iv.name, COUNT(*) AS cnt
            FROM posting_classifications pc
            JOIN industry_verticals iv ON iv.id = pc.vertical_id
            GROUP BY iv.slug, iv.name ORDER BY cnt DESC
        """)
        for slug, name, cnt in summary:
            logger.info("  %-35s %d", name, cnt)


if __name__ == "__main__":
    main()
