from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from src.db import fetchone

logger = logging.getLogger(__name__)

VERTICALS = [
    "healthcare",
    "finance",
    "legal",
    "cybersecurity",
    "education",
    "cx_contact_center",
    "data_analytics",
    "dev_tools_observability",
    "hr_recruiting",
    "sales_marketing",
    "autonomous_vehicles",
    "robotics",
    "defense_govtech",
]

CLASSIFICATION_PROMPT = """\
You are a job posting classifier for an AI industry monitoring system.

Given a batch of job postings from AI companies, classify each posting into zero or more \
industry verticals. Only assign a vertical if the posting clearly relates to domain-specific \
work in that vertical — generic engineering, research, or operations roles with no domain \
specificity should return an empty list.

Pay special attention to:
- Domain expert / annotator / specialist roles (strongest signal)
- Titles mentioning specific industries (healthcare, finance, legal, etc.)
- Descriptions mentioning industry-specific tools, regulations, or workflows

Available verticals:
- healthcare: Medical, clinical, pharma, biotech, life sciences, FDA, EHR, patient care
- finance: Banking, lending, trading, payments, insurance, AML/KYC, credit, fintech
- legal: Law, contracts, compliance, regulatory, ediscovery, litigation, patent
- cybersecurity: Security operations, threat detection, vulnerability, red/blue team, SIEM
- education: EdTech, learning, curriculum, tutoring, academic, LMS, student
- cx_contact_center: Customer support, contact center, helpdesk, chatbot, voice agent, CX
- data_analytics: Data engineering, BI, analytics, data warehouse, ETL, data integration
- dev_tools_observability: Developer tools, IDE, CI/CD, monitoring, observability, APM, incident
- hr_recruiting: Human resources, recruiting, hiring, payroll, workforce management, HCM
- sales_marketing: CRM, lead generation, SEO, content marketing, email marketing, SDR
- autonomous_vehicles: Self-driving, ADAS, lidar, automotive perception, robotaxi
- robotics: Robot manipulation, embodied AI, actuators, locomotion, warehouse automation
- defense_govtech: Defense, military, intelligence, government, clearance, federal

Respond with a JSON array. Each element:
{{"id": <posting_id>, "verticals": [{{"slug": "<vertical>", "confidence": <0.0-1.0>, "signal": "<key phrase>"}}]}}

If a posting has no vertical match, return {{"id": <posting_id>, "verticals": []}}.

Postings to classify:
{postings_json}
"""


@dataclass
class ClassificationResult:
    posting_id: int
    vertical_slug: str
    confidence: float
    signal: str


def build_prompt(postings: list[dict]) -> str:
    compact = [{"id": p["id"], "title": p["title"], "desc": (p.get("description_plain") or "")[:500]} for p in postings]
    return CLASSIFICATION_PROMPT.format(postings_json=json.dumps(compact))


def classify_batch(cur, postings: list[dict]) -> list[ClassificationResult]:
    if not postings:
        return []

    prompt = build_prompt(postings)
    sql = "SELECT SNOWFLAKE.CORTEX.COMPLETE('claude-haiku-4-5', %s) AS result"
    row = fetchone(cur, sql, (prompt,))
    if not row or not row[0]:
        logger.warning("Cortex returned empty response for batch of %d postings", len(postings))
        return []

    raw = row[0]
    # Cortex returns a string; parse it — may have trailing text after the JSON
    if isinstance(raw, str):
        text = raw.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
        # Find the JSON array boundaries — Cortex sometimes appends explanatory text
        start = text.find("[")
        if start == -1:
            logger.warning("No JSON array found in Cortex response: %s...", text[:100])
            return []
        # Find matching closing bracket
        depth = 0
        end = start
        for i, ch in enumerate(text[start:], start):
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        parsed = json.loads(text[start:end])
    else:
        parsed = raw

    results = []
    for item in parsed:
        posting_id = item["id"]
        for v in item.get("verticals", []):
            results.append(ClassificationResult(
                posting_id=posting_id,
                vertical_slug=v["slug"],
                confidence=float(v.get("confidence", 0.5)),
                signal=v.get("signal", ""),
            ))
    return results


MAX_CORTEX_BATCHES = 50  # safety cap for pipeline runs (50 batches = 400 postings)
CORTEX_BATCH_DELAY = 1.0  # seconds between calls


def classify_all(cur, postings: list[dict], batch_size: int = 8) -> list[ClassificationResult]:
    import time

    all_results = []
    total_batches = (len(postings) + batch_size - 1) // batch_size

    if total_batches > MAX_CORTEX_BATCHES:
        logger.warning(
            "Capping classification at %d batches (%d postings). %d will be deferred.",
            MAX_CORTEX_BATCHES, MAX_CORTEX_BATCHES * batch_size,
            len(postings) - MAX_CORTEX_BATCHES * batch_size,
        )
        postings = postings[: MAX_CORTEX_BATCHES * batch_size]
        total_batches = MAX_CORTEX_BATCHES

    for i in range(0, len(postings), batch_size):
        batch = postings[i : i + batch_size]
        batch_num = i // batch_size + 1
        try:
            results = classify_batch(cur, batch)
            all_results.extend(results)
            if batch_num % 10 == 0 or batch_num == total_batches:
                logger.info("  Batch %d/%d — %d total classifications so far", batch_num, total_batches, len(all_results))
        except Exception:
            logger.exception("Classification failed for batch %d/%d (index %d)", batch_num, total_batches, i)
        time.sleep(CORTEX_BATCH_DELAY)
    return all_results
