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
You are classifying job postings from AI companies to detect which SOFTWARE VERTICALS they are \
building products for. This is an investment signal — we want to know when an AI company is \
building capabilities that will compete with incumbent software companies in a specific industry.

CRITICAL DISTINCTION: You must separate PRODUCT-BUILDING roles from INTERNAL OPERATIONS roles.

CLASSIFY into a vertical ONLY when the role is about building an AI product or capability \
that targets that industry. Examples of what to classify:
- "Healthcare Domain Expert" at OpenAI → healthcare (building medical AI)
- "Account Executive, Financial Services" at Databricks → finance (selling to finance vertical)
- "Security Researcher, Codex Security" at OpenAI → cybersecurity (building security product)
- "Legal AI Research Scientist" at Harvey → legal (building legal AI product)
- "Head of Education Partnerships" at Anthropic → education (targeting education market)

DO NOT CLASSIFY internal operations roles. Every company has recruiters, salespeople, and \
support staff — these are NOT vertical signals. Examples of what to SKIP (return empty):
- "Recruiter" or "Recruiting Coordinator" at any company → NOT hr_recruiting (internal ops)
- "Sales Manager" or "Account Executive" (without vertical qualifier) → NOT sales_marketing
- "Customer Success Manager" (general) → NOT cx_contact_center (internal support)
- "Marketing Manager" → NOT sales_marketing (internal marketing)
- "Office Manager" / "Executive Assistant" / "People Operations" → NOT hr_recruiting
- "Software Engineer" / "Research Scientist" (no domain) → SKIP
- "Data Engineer" or "ML Engineer" (no vertical context) → SKIP

The test: Would an investor look at this role and conclude the company is entering a new \
market that threatens specific public software companies? If not, return empty.

Available verticals:
- healthcare: Building AI for medical/clinical/pharma workflows, FDA, EHR, patient care
- finance: Building AI for banking, lending, trading, payments, insurance, AML/KYC
- legal: Building AI for law, contracts, compliance, ediscovery, litigation
- cybersecurity: Building AI for security ops, threat detection, vulnerability, red/blue team
- education: Building AI for learning, tutoring, curriculum, academic assessment
- cx_contact_center: Building AI to replace/augment contact centers, support agents, CX platforms
- data_analytics: Building AI for BI, analytics, data warehouse, ETL, data integration
- dev_tools_observability: Building AI for developer tools, code, CI/CD, monitoring, observability
- hr_recruiting: Building AI products for hiring, HCM, workforce management (NOT internal recruiting)
- sales_marketing: Building AI for CRM, lead gen, SEO, marketing automation (NOT internal sales/mktg)
- autonomous_vehicles: Self-driving, ADAS, lidar, automotive perception
- robotics: Robot manipulation, embodied AI, actuators, locomotion
- defense_govtech: Building AI for defense, military, intelligence, government contracts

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
