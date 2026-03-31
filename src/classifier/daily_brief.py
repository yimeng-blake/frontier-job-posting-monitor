"""Generate daily intelligence brief with memory of prior analysis."""
from __future__ import annotations

import json
import logging
from datetime import date

from src.db import fetchall, fetchone, execute

logger = logging.getLogger(__name__)

DAILY_BRIEF_PROMPT = """\
You are an investment research analyst writing a daily intelligence memo about AI company hiring patterns.

Your job is to tell the reader: what changed today, what it means, and how it connects to what you've observed before.

Write like a sharp analyst briefing a portfolio manager at 7am. Be direct. Name tickers. Skip the preamble.

## Today's date: {today}

## What changed today (new postings added, postings removed, postings modified):
{changes_json}

## Vertical signal scores (current state, with day-over-day delta):
{scores_json}

## Yesterday's brief (for continuity — reference it if today's changes extend or contradict a pattern):
{prev_brief}

## Instructions:
1. Write a HEADLINE (one sentence, max 15 words). This is the single most important thing that happened today. If nothing significant changed, say so honestly.

2. Write the BODY (3-6 paragraphs). Structure:
   - Open with the biggest change and what it means. Don't bury the lead.
   - Group changes by vertical, not by company. The reader cares about which software sectors are under pressure.
   - Connect today's changes to the trailing pattern. "Anthropic added 3 more healthcare roles, bringing its total to 12 over the past week" is useful. "Anthropic added 3 healthcare roles" without context is not.
   - Name the tickers that should be watching their backs. Be specific about WHY.
   - If nothing meaningful changed, say so in one paragraph. Don't manufacture significance.

3. Write CHANGES_SUMMARY (2-3 sentences). Quantitative summary: X new postings across Y companies, Z removed. Net change by tier.

4. Write VERTICAL_MOVEMENTS (2-3 sentences). Which verticals gained or lost signal today. Focus on tier 1 lab movements since those are the strongest signal.

Respond in JSON:
{{
  "headline": "...",
  "body": "...",
  "changes_summary": "...",
  "vertical_movements": "..."
}}
"""


def generate_daily_brief(cur, today: date) -> dict | None:
    """Generate the daily intelligence brief after the diff runs."""

    # 1. Get today's changes
    changes = fetchall(cur, """
        SELECT c.name, c.tier, pc.change_type, COALESCE(pc.new_title, pc.old_title) AS title,
               iv.slug AS vertical_slug
        FROM posting_changes pc
        JOIN companies c ON c.id = pc.company_id
        LEFT JOIN raw_job_postings rjp ON rjp.id = pc.posting_id
        LEFT JOIN posting_classifications pcl ON pcl.posting_id = rjp.id
        LEFT JOIN industry_verticals iv ON iv.id = pcl.vertical_id
        WHERE pc.change_date = %s
        ORDER BY c.tier, c.name
    """, (str(today),))

    if not changes:
        logger.info("No changes today — generating quiet-day brief")

    changes_data = []
    for name, tier, change_type, title, vert in changes:
        changes_data.append({
            "company": name, "tier": tier,
            "change": change_type, "title": title,
            "vertical": vert,
        })

    # 2. Get signal scores with deltas
    scores = fetchall(cur, """
        SELECT iv.slug, iv.name, ss.composite_score,
               ss.tier1_postings, ss.tier2_postings, ss.tier3_postings,
               ss.tier1_delta, ss.tier2_delta, ss.tier3_delta
        FROM signal_scores ss
        JOIN industry_verticals iv ON iv.id = ss.vertical_id
        WHERE ss.score_date = %s
        ORDER BY ss.composite_score DESC
    """, (str(today),))

    scores_data = [
        {"vertical": s[1], "score": s[2], "t1": s[3], "t2": s[4], "t3": s[5],
         "t1_delta": s[6], "t2_delta": s[7], "t3_delta": s[8]}
        for s in scores
    ]

    # 3. Get yesterday's brief for memory/continuity
    prev = fetchone(cur, """
        SELECT brief_date, headline, body FROM daily_briefs
        WHERE brief_date < %s ORDER BY brief_date DESC LIMIT 1
    """, (str(today),))

    if prev:
        prev_brief = f"[{prev[0]}] {prev[1]}\n{prev[2]}"
    else:
        prev_brief = "No prior brief. This is the first day of monitoring."

    # 4. Build prompt
    prompt = DAILY_BRIEF_PROMPT.format(
        today=str(today),
        changes_json=json.dumps(changes_data, indent=2) if changes_data else "No changes detected today.",
        scores_json=json.dumps(scores_data, indent=2) if scores_data else "Signal scores not yet computed.",
        prev_brief=prev_brief[:2000],  # cap context window
    )

    # 5. Call Cortex
    try:
        row = fetchone(cur, "SELECT SNOWFLAKE.CORTEX.COMPLETE('claude-haiku-4-5', %s) AS result", (prompt,))
        if not row or not row[0]:
            logger.warning("Cortex returned empty for daily brief")
            return None

        raw = row[0].strip()
        start = raw.find("{")
        if start == -1:
            return None
        depth = 0
        end = start
        for i, ch in enumerate(raw[start:], start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break

        parsed = json.loads(raw[start:end])

        # 6. Store
        execute(cur, """
            MERGE INTO daily_briefs AS t
            USING (SELECT %s AS brief_date) AS s
            ON t.brief_date = s.brief_date
            WHEN MATCHED THEN UPDATE SET
                headline = %s, body = %s, changes_summary = %s,
                vertical_movements = %s, context_window = %s
            WHEN NOT MATCHED THEN INSERT (
                brief_date, headline, body, changes_summary, vertical_movements, context_window
            ) VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            str(today),
            parsed.get("headline", ""), parsed.get("body", ""),
            parsed.get("changes_summary", ""), parsed.get("vertical_movements", ""),
            prev_brief[:500],
            str(today),
            parsed.get("headline", ""), parsed.get("body", ""),
            parsed.get("changes_summary", ""), parsed.get("vertical_movements", ""),
            prev_brief[:500],
        ))

        logger.info("Daily brief generated: %s", parsed.get("headline", "")[:60])
        return parsed

    except Exception:
        logger.exception("Failed to generate daily brief")
        return None
