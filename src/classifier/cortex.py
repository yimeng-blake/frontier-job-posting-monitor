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
You are classifying job postings from AI companies to detect investment-relevant signals about \
which SOFTWARE VERTICALS these companies are targeting. There are TWO types of signals:

SIGNAL TYPE 1 — "external_product": The company is building an AI product or capability to \
SELL to customers in that vertical. This directly competes with incumbent software companies.
Examples:
- "Security Researcher, Codex Security" at OpenAI → cybersecurity / external_product (building security product to sell)
- "Account Executive, Financial Services" at Databricks → finance / external_product (selling to finance customers)
- "Legal AI Research Scientist" at Harvey → legal / external_product (building legal AI product)
- "Head of Education Partnerships" at Anthropic → education / external_product (targeting education market)

SIGNAL TYPE 2 — "internal_displacement": The company is building AI-powered INTERNAL tools \
that replace what incumbent software vendors provide. The company chose to build instead of buy, \
which validates the thesis that AI can replace that category of software. If multiple labs \
independently make this build-vs-buy decision, that's a strong signal against incumbents.
Examples:
- "Data Scientist, People Innovation Labs" at OpenAI → hr_recruiting / internal_displacement \
  (building internal AI recruiting tools instead of buying Workday/Greenhouse)
- "Internal Tools Engineer, Sales Systems" at Anthropic → sales_marketing / internal_displacement \
  (building AI-powered CRM instead of buying Salesforce)
- "ML Engineer, Finance Automation" at DeepMind → finance / internal_displacement \
  (building internal AI for finance ops instead of buying Bill.com)

DO NOT CLASSIFY — return empty verticals for:
- Generic roles with NO vertical context: "Software Engineer", "Research Scientist", "ML Engineer", "Product Manager"
- Pure operations roles using off-the-shelf tools: "Recruiter" (just using LinkedIn/Greenhouse normally), \
  "Marketing Manager" (just doing company marketing), "Office Manager", "Executive Assistant"
- The distinction: if someone is USING existing software tools in their job, that's not a signal. \
  If someone is BUILDING AI to replace those tools (even for internal use), that IS a signal.

Available verticals:
- healthcare: Medical/clinical/pharma workflows, FDA, EHR, patient care, life sciences
- finance: Banking, lending, trading, payments, insurance, AML/KYC, financial ops
- legal: Law, contracts, compliance, ediscovery, litigation, regulatory
- cybersecurity: Security ops, threat detection, vulnerability, red/blue team, security products
- education: Learning, tutoring, curriculum, academic assessment, EdTech
- cx_contact_center: Contact centers, support agents, CX platforms, voice agents, helpdesk
- data_analytics: BI, analytics, data warehouse, ETL, data integration, search infrastructure
- dev_tools_observability: Developer tools, code, CI/CD, monitoring, observability, incident response
- hr_recruiting: AI-powered hiring platforms, HCM, workforce management, talent intelligence
- sales_marketing: AI-powered CRM, lead gen, SEO, marketing automation, sales intelligence
- autonomous_vehicles: Self-driving, ADAS, lidar, automotive perception
- robotics: Robot manipulation, embodied AI, actuators, locomotion
- defense_govtech: Defense, military, intelligence, government contracts, public sector

For EACH classified posting, determine:

SIGNAL_TYPE:
- "external_product": Building/selling AI product to customers in this vertical
- "internal_displacement": Building internal AI tools that replace incumbent software in this vertical

PRODUCT STAGE:
- "research": Early exploration — research scientists, annotators, data collection
- "building": Active development — domain experts, product managers, engineers with vertical context
- "post_launch": Selling/deploying — account executives, customer success, solutions engineers

FUNCTION:
- "domain_expert": Vertical-specific expertise (doctors, lawyers, finance SMEs)
- "engineering": Building the product (software engineers, ML engineers with vertical context)
- "research": Research roles with vertical focus
- "sales": Selling to the vertical
- "marketing": Marketing to the vertical
- "cs": Customer-facing support for the vertical
- "other": Anything else that still qualifies as vertical-relevant

Respond with a JSON array. Each element:
{{"id": <posting_id>, "verticals": [{{"slug": "<vertical>", "confidence": <0.0-1.0>, "signal": "<key phrase>", "signal_type": "<external_product|internal_displacement>", "product_stage": "<research|building|post_launch>", "function": "<domain_expert|engineering|research|sales|marketing|cs|other>"}}]}}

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
    signal_type: str | None = None     # external_product, internal_displacement
    product_stage: str | None = None   # research, building, post_launch
    function: str | None = None        # domain_expert, engineering, research, sales, marketing, cs, other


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
                signal_type=v.get("signal_type"),
                product_stage=v.get("product_stage"),
                function=v.get("function"),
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
