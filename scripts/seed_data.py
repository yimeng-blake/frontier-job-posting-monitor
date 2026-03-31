"""Seed the database with companies, verticals, and ticker mappings."""
from __future__ import annotations

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import AppConfig
from src.db import execute, fetchone, snowflake_cursor
from src.scrapers.registry import COMPANY_CONFIGS

# ============================================================
# Industry Verticals
# ============================================================
VERTICALS = [
    ("Healthcare", "healthcare", "Medical, clinical, pharma, biotech, life sciences"),
    ("Finance & Fintech", "finance", "Banking, lending, trading, payments, insurance"),
    ("Legal", "legal", "Law, contracts, compliance, regulatory, ediscovery"),
    ("Cybersecurity", "cybersecurity", "Security operations, threat detection, vulnerability management"),
    ("Education", "education", "EdTech, learning, curriculum, tutoring, academic"),
    ("Customer Experience / Contact Center", "cx_contact_center", "Customer support, contact center, helpdesk, CX"),
    ("Data & Analytics Infrastructure", "data_analytics", "Data engineering, BI, analytics, data warehouse"),
    ("Developer Tools & Observability", "dev_tools_observability", "Developer tools, IDE, CI/CD, monitoring, observability"),
    ("HR & Recruiting", "hr_recruiting", "Human resources, recruiting, hiring, payroll, workforce"),
    ("Sales & Marketing", "sales_marketing", "CRM, lead generation, SEO, content marketing"),
    ("Autonomous Vehicles", "autonomous_vehicles", "Self-driving, ADAS, lidar, automotive"),
    ("Robotics", "robotics", "Robot manipulation, embodied AI, warehouse automation"),
    ("Defense & GovTech", "defense_govtech", "Defense, military, intelligence, government"),
]

# ============================================================
# Vertical -> Public Company Ticker Mappings
# (ticker, company_name, risk_level, disruption_thesis)
# ============================================================
COMPANY_MAPPINGS: dict[str, list[tuple[str, str, str, str]]] = {
    "healthcare": [
        ("VEEV", "Veeva Systems", "medium",
         "AI could automate clinical trial data management and regulatory submission workflows"),
        ("DOCS", "Doximity", "high",
         "AI-assisted diagnosis and medical knowledge reduces value of doctor networking platform"),
        ("HCAT", "Health Catalyst", "high",
         "AI analytics layer directly replaces their data-warehousing-as-insight business model"),
        ("EVH", "Evolent Health", "high",
         "AI care coordination agents automate the human-intensive care management workflows"),
        ("PHR", "Phreesia", "medium",
         "AI chatbots and voice agents replace patient intake, check-in, and registration"),
        ("ACCD", "Accolade", "high",
         "AI health navigation replaces human health advocates — core offering"),
        ("DH", "Definitive Healthcare", "high",
         "AI can synthesize healthcare market intelligence from public sources without a structured database"),
    ],
    "finance": [
        ("NCNO", "nCino", "high",
         "AI automates loan origination and underwriting — core bank operating system function"),
        ("BILL", "Bill Holdings", "high",
         "AI agents handle AP/AR, invoice processing, and vendor payments end-to-end"),
        ("UPST", "Upstart", "medium",
         "Already AI-native, but labs building competing credit models erode differentiation"),
        ("QTWO", "Q2 Holdings", "medium",
         "AI banking assistants could bypass Q2's digital banking UX layer"),
        ("FLYW", "Flywire", "medium",
         "AI payment orchestration reduces complexity that Flywire abstracts"),
        ("PGY", "Pagaya Technologies", "high",
         "Labs building better credit risk models directly compete with Pagaya's AI lending network"),
    ],
    "legal": [
        ("LAW", "CS Disco", "high",
         "AI document review and ediscovery directly replaces core product; Harvey is a direct competitor"),
        ("TRI", "Thomson Reuters", "medium",
         "AI legal research threatens Westlaw/Practical Law, but diversification limits exposure"),
    ],
    "cybersecurity": [
        ("CRWD", "CrowdStrike", "low",
         "AI augments more than replaces; strong moat in endpoint telemetry data"),
        ("S", "SentinelOne", "low",
         "Same moat as CRWD — AI enhances but doesn't disintermediate"),
        ("TENB", "Tenable", "medium",
         "AI-automated vulnerability scanning could replace analyst-in-the-loop model"),
        ("RPD", "Rapid7", "medium",
         "AI automates managed detection and response workflows"),
        ("VRNS", "Varonis", "medium",
         "AI data classification and access governance could be handled by general-purpose AI"),
        ("QLYS", "Qualys", "medium",
         "Cloud-native AI security scanning could subsume vulnerability management"),
    ],
    "education": [
        ("DUOL", "Duolingo", "medium",
         "AI-native already, but general-purpose AI tutors are a free substitute for language learning"),
        ("COUR", "Coursera", "high",
         "AI tutors replace recorded lectures; interactive AI teaching obsoletes static video courses"),
        ("UDMY", "Udemy", "high",
         "AI personalized learning obsoletes static course catalogs"),
        ("INST", "Instructure", "medium",
         "Canvas is infrastructure (LMS), harder to replace, but AI reduces need for structured course management"),
    ],
    "cx_contact_center": [
        ("FIVN", "Five9", "high",
         "AI voice agents replace call center agents entirely — Sierra targets this directly"),
        ("NICE", "NICE Systems", "medium",
         "Large installed base provides moat, but AI agents erode per-seat revenue model"),
        ("VRNT", "Verint Systems", "high",
         "AI automates workforce engagement analytics and quality management"),
        ("LPSN", "LivePerson", "high",
         "AI chatbots are better chatbots — LivePerson's product category gets commoditized"),
        ("FRSH", "Freshworks", "high",
         "AI resolves support tickets automatically; Freshdesk becomes unnecessary middleware"),
        ("CXM", "Sprinklr", "high",
         "AI handles social media engagement, routing, and response without a unified CX platform"),
    ],
    "data_analytics": [
        ("SNOW", "Snowflake", "medium",
         "AI query generation reduces need for data engineering; but benefits from AI workload compute"),
        ("MDB", "MongoDB", "medium",
         "AI abstracts away database choice; but developer ecosystem is a moat"),
        ("CFLT", "Confluent", "medium",
         "AI could simplify stream processing; but real-time data infra is hard to replace"),
        ("ESTC", "Elastic", "medium",
         "AI search (Perplexity, Glean) could replace Elasticsearch-powered search stacks"),
        ("INFA", "Informatica", "high",
         "AI automates data integration, ETL, and data quality — bread and butter"),
        ("TDC", "Teradata", "high",
         "Legacy analytics warehouse; AI + modern cloud warehouses erode remaining value"),
        ("PLTR", "Palantir", "low",
         "AI-native and defense moat; more likely to benefit than be disrupted"),
    ],
    "dev_tools_observability": [
        ("GTLB", "GitLab", "high",
         "AI handles code review, testing, CI/CD configuration — Cursor/Cognition directly compete"),
        ("DDOG", "Datadog", "medium",
         "AI auto-diagnoses and remediates issues, reducing need for human-operated dashboards"),
        ("DT", "Dynatrace", "medium",
         "AI observability agents reduce dashboard dependency"),
        ("FROG", "JFrog", "medium",
         "AI-automated artifact management and security scanning"),
        ("PD", "PagerDuty", "high",
         "AI incident response agents detect, triage, and resolve without paging a human"),
        ("TEAM", "Atlassian", "medium",
         "AI project management (auto-tickets, auto-status) reduces need for Jira/Confluence"),
    ],
    "hr_recruiting": [
        ("WDAY", "Workday", "medium",
         "AI hiring platforms (Mercor) disintermediate HCM; finance/ERP diversification limits exposure"),
        ("PCTY", "Paylocity", "high",
         "AI automates payroll, benefits admin, and HR workflows — pure-play exposure"),
        ("PAYC", "Paycom", "high",
         "Single-product payroll/HR at risk from AI automation"),
        ("DAY", "Dayforce", "medium",
         "Workforce management scheduling could be AI-optimized, but deep integrations provide moat"),
    ],
    "sales_marketing": [
        ("HUBS", "HubSpot", "medium",
         "AI SDR agents handle lead nurture and qualification; but HUBS is building AI features fast"),
        ("ZI", "ZoomInfo", "high",
         "AI finds, enriches, and scores leads from public data without needing a contact database"),
        ("YEXT", "Yext", "high",
         "AI search makes structured listings less relevant; AI generates answers directly"),
        ("SEMR", "Semrush", "high",
         "AI content generation and SEO automation commoditizes analytics"),
        ("KVYO", "Klaviyo", "medium",
         "AI-generated personalized marketing reduces need for template-based email/SMS platforms"),
    ],
    "autonomous_vehicles": [
        ("MBLY", "Mobileye", "low",
         "Deep automotive integration moat; AI labs aren't building ADAS chips"),
        ("AUR", "Aurora Innovation", "low",
         "Self-driving requires physical fleet + regulatory — not easily disrupted by lab hiring"),
    ],
    "robotics": [
        ("ISRG", "Intuitive Surgical", "low",
         "Regulatory moat + surgical training ecosystem; AI enhances but doesn't replace"),
        ("SYM", "Symbotic", "low",
         "Warehouse automation requires physical robots + integration; AI improves but doesn't commoditize"),
        ("TER", "Teradyne", "low",
         "Test equipment + Universal Robots; hardware moat"),
    ],
    "defense_govtech": [
        ("BAH", "Booz Allen Hamilton", "low",
         "Clearance requirements + government relationships are the moat, not software"),
        ("LDOS", "Leidos", "low",
         "Defense contracting moat is regulatory, not technical"),
        ("PL", "Planet Labs", "medium",
         "AI-powered satellite imagery analysis could be commoditized by labs with vision models"),
    ],
}


def seed(cfg: AppConfig) -> None:
    with snowflake_cursor(cfg.snowflake) as cur:
        # 1. Seed companies from registry
        print("Seeding companies...")
        for config in COMPANY_CONFIGS:
            row = fetchone(cur, "SELECT id FROM companies WHERE slug = %s", (config["slug"],))
            if row:
                print(f"  {config['name']} already exists (id={row[0]})")
                continue
            execute(cur, """
                INSERT INTO companies (name, slug, entity_type, tier, primary_vertical,
                                       board_platform, board_token, category)
                VALUES (%s, %s, 'disruptor', %s, %s, %s, %s, %s)
            """, (
                config["name"], config["slug"], config["tier"],
                config.get("primary_vertical"), config["platform"],
                config["token"], config["category"],
            ))
            print(f"  + {config['name']}")

        # 2. Seed verticals
        print("\nSeeding verticals...")
        for name, slug, description in VERTICALS:
            row = fetchone(cur, "SELECT id FROM industry_verticals WHERE slug = %s", (slug,))
            if row:
                print(f"  {name} already exists (id={row[0]})")
                continue
            execute(cur, """
                INSERT INTO industry_verticals (name, slug, description)
                VALUES (%s, %s, %s)
            """, (name, slug, description))
            print(f"  + {name}")

        # 3. Seed company mappings
        print("\nSeeding vertical -> company mappings...")
        for vertical_slug, companies in COMPANY_MAPPINGS.items():
            v_row = fetchone(cur, "SELECT id FROM industry_verticals WHERE slug = %s", (vertical_slug,))
            if not v_row:
                print(f"  WARNING: vertical '{vertical_slug}' not found, skipping")
                continue
            vertical_id = v_row[0]

            for ticker, company_name, risk_level, thesis in companies:
                existing = fetchone(cur, """
                    SELECT id FROM vertical_companies
                    WHERE vertical_id = %s AND ticker = %s
                """, (vertical_id, ticker))
                if existing:
                    continue
                execute(cur, """
                    INSERT INTO vertical_companies (vertical_id, company_name, ticker, risk_level, disruption_thesis)
                    VALUES (%s, %s, %s, %s, %s)
                """, (vertical_id, company_name, ticker, risk_level, thesis))
                print(f"  + {vertical_slug} -> {ticker} ({company_name})")

        print("\nSeed complete.")


if __name__ == "__main__":
    cfg = AppConfig.from_env()
    seed(cfg)
