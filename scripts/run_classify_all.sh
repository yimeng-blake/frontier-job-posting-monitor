#!/bin/bash
# Run classification batches back-to-back until all postings are processed.
# Each batch is capped at 100 (800 postings) with 1s delay between Cortex calls.

cd /Users/yimengwang/Desktop/Development/frontier-job-posting-monitor
source .venv/bin/activate

BATCH=1
while true; do
    echo "=== Batch run $BATCH starting at $(date) ==="
    python3.13 scripts/run_classify.py 2>&1
    EXIT_CODE=$?

    if [ $EXIT_CODE -ne 0 ]; then
        echo "ERROR: Batch $BATCH failed with exit code $EXIT_CODE. Stopping."
        exit $EXIT_CODE
    fi

    # Check if there are any remaining unclassified postings
    REMAINING=$(python3.13 -c "
from src.config import AppConfig
from src.db import snowflake_cursor, fetchone
cfg = AppConfig.from_env()
with snowflake_cursor(cfg.snowflake) as cur:
    r = fetchone(cur, '''
        SELECT COUNT(*) FROM raw_job_postings p
        WHERE p.is_active = TRUE
          AND NOT EXISTS (SELECT 1 FROM posting_classifications pc WHERE pc.posting_id = p.id)
    ''')
    print(r[0])
" 2>/dev/null)

    echo "Remaining unclassified: $REMAINING"

    if [ "$REMAINING" = "0" ]; then
        echo "=== All postings classified! ==="
        exit 0
    fi

    BATCH=$((BATCH + 1))
    echo "Starting next batch in 5 seconds..."
    sleep 5
done
