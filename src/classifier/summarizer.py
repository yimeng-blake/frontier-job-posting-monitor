"""Generate intelligence summaries for each vertical using Cortex COMPLETE."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from src.db import fetchall, fetchone, execute

logger = logging.getLogger(__name__)

SUMMARY_PROMPT = """\
You are an investment analyst monitoring AI company hiring as a leading indicator for software disruption.

Below are job postings from AI companies that have been classified into the "{vertical_name}" vertical. \
Analyze these postings and produce a structured intelligence brief.

For each AI company represented, examine:
- What specific capabilities are being built (based on role titles AND descriptions)
- Whether these are domain experts / annotators (strongest signal) vs general engineering roles
- What product or capability this hiring pattern suggests

Then assess the implications for incumbent software companies in this vertical.

Respond in JSON with these fields:
{{
  "role_breakdown": "2-3 sentence summary of the types of roles being hired, grouped by company. Be specific about what the roles suggest is being built.",
  "signal_analysis": "2-3 sentences analyzing the strength and meaning of this hiring signal. Is this exploratory (1-2 roles) or committed (dedicated team)? Are these domain experts or engineers? What capability is being built?",
  "incumbent_impact": "2-3 sentences on which specific incumbent companies (by ticker) are most threatened and why. Connect the hiring pattern to specific product lines or revenue streams.",
  "key_findings": ["Finding 1: most important takeaway", "Finding 2: second takeaway", "Finding 3: third takeaway"]
}}

Postings:
{postings_json}
"""


@dataclass
class VerticalSummary:
    vertical_slug: str
    role_breakdown: str
    signal_analysis: str
    incumbent_impact: str
    key_findings: list[str]


def generate_vertical_summary(cur, vertical_slug: str, vertical_name: str) -> VerticalSummary | None:
    """Generate an intelligence summary for a single vertical."""

    # Get all classified postings for this vertical with company info
    rows = fetchall(cur, """
        SELECT c.name AS company_name, c.tier, p.title,
               LEFT(p.description_plain, 400) AS desc_snippet
        FROM posting_classifications pc
        JOIN raw_job_postings p ON p.id = pc.posting_id
        JOIN companies c ON c.id = p.company_id
        JOIN industry_verticals iv ON iv.id = pc.vertical_id
        WHERE iv.slug = %s AND p.is_active = TRUE
        ORDER BY c.tier, c.name, p.title
    """, (vertical_slug,))

    if not rows:
        return None

    # Also get the at-risk companies for context
    ticker_rows = fetchall(cur, """
        SELECT vc.ticker, vc.company_name, vc.disruption_thesis
        FROM vertical_companies vc
        JOIN industry_verticals iv ON iv.id = vc.vertical_id
        WHERE iv.slug = %s
    """, (vertical_slug,))

    postings_data = []
    for company_name, tier, title, desc in rows:
        postings_data.append({
            "company": company_name,
            "tier": tier,
            "title": title,
            "description": desc or "",
        })

    incumbents = [{"ticker": r[0], "company": r[1], "thesis": r[2]} for r in ticker_rows]

    prompt = SUMMARY_PROMPT.format(
        vertical_name=vertical_name,
        postings_json=json.dumps({
            "postings": postings_data,
            "at_risk_incumbents": incumbents,
        }, indent=2),
    )

    try:
        row = fetchone(cur, "SELECT SNOWFLAKE.CORTEX.COMPLETE('claude-haiku-4-5', %s) AS result", (prompt,))
        if not row or not row[0]:
            logger.warning("Cortex returned empty for %s summary", vertical_slug)
            return None

        raw = row[0].strip()
        # Extract JSON from response
        start = raw.find("{")
        if start == -1:
            logger.warning("No JSON object in Cortex response for %s", vertical_slug)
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

        return VerticalSummary(
            vertical_slug=vertical_slug,
            role_breakdown=parsed.get("role_breakdown", ""),
            signal_analysis=parsed.get("signal_analysis", ""),
            incumbent_impact=parsed.get("incumbent_impact", ""),
            key_findings=parsed.get("key_findings", []),
        )

    except Exception:
        logger.exception("Failed to generate summary for %s", vertical_slug)
        return None


def generate_all_summaries(cur, today_str: str) -> list[VerticalSummary]:
    """Generate summaries for all verticals that have classified postings."""
    verticals = fetchall(cur, """
        SELECT iv.slug, iv.name, COUNT(*) AS cnt
        FROM posting_classifications pc
        JOIN industry_verticals iv ON iv.id = pc.vertical_id
        JOIN raw_job_postings p ON p.id = pc.posting_id
        WHERE p.is_active = TRUE
        GROUP BY iv.slug, iv.name
        HAVING COUNT(*) >= 1
        ORDER BY cnt DESC
    """)

    summaries = []
    for slug, name, cnt in verticals:
        logger.info("Generating summary for %s (%d postings)...", name, cnt)
        summary = generate_vertical_summary(cur, slug, name)
        if not summary:
            continue

        # Store in DB
        v_row = fetchone(cur, "SELECT id FROM industry_verticals WHERE slug = %s", (slug,))
        if v_row:
            execute(cur, """
                MERGE INTO vertical_summaries AS t
                USING (SELECT %s AS vertical_id, %s AS summary_date) AS s
                ON t.vertical_id = s.vertical_id AND t.summary_date = s.summary_date
                WHEN MATCHED THEN UPDATE SET
                    role_breakdown = %s, signal_analysis = %s, incumbent_impact = %s,
                    key_findings = PARSE_JSON(%s)
                WHEN NOT MATCHED THEN INSERT (
                    vertical_id, summary_date, role_breakdown, signal_analysis,
                    incumbent_impact, key_findings
                ) VALUES (%s, %s, %s, %s, %s, PARSE_JSON(%s))
            """, (
                v_row[0], today_str,
                summary.role_breakdown, summary.signal_analysis,
                summary.incumbent_impact, json.dumps(summary.key_findings),
                v_row[0], today_str,
                summary.role_breakdown, summary.signal_analysis,
                summary.incumbent_impact, json.dumps(summary.key_findings),
            ))

        summaries.append(summary)
        logger.info("  %s: done", name)

    return summaries
