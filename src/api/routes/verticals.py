from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from src.api.deps import get_cursor
from src.db import fetchall

router = APIRouter(tags=["verticals"])


@router.get("/verticals")
def list_verticals(cur=Depends(get_cursor)):
    rows = fetchall(cur, """
        SELECT iv.id, iv.name, iv.slug,
               COUNT(DISTINCT pc.posting_id) AS classified_postings,
               COUNT(DISTINCT vc.id) AS ticker_count
        FROM industry_verticals iv
        LEFT JOIN posting_classifications pc ON pc.vertical_id = iv.id
        LEFT JOIN vertical_companies vc ON vc.vertical_id = iv.id
        GROUP BY iv.id, iv.name, iv.slug
        ORDER BY classified_postings DESC
    """)
    cols = ["id", "name", "slug", "classified_postings", "ticker_count"]
    return [dict(zip(cols, r)) for r in rows]


@router.get("/verticals/{slug}")
def get_vertical(slug: str, cur=Depends(get_cursor)):
    # Vertical info
    rows = fetchall(cur, """
        SELECT iv.id, iv.name, iv.slug, iv.description
        FROM industry_verticals iv WHERE iv.slug = %s
    """, (slug,))
    if not rows:
        return {"error": "not found"}
    vertical = dict(zip(["id", "name", "slug", "description"], rows[0]))

    # Companies at risk
    ticker_rows = fetchall(cur, """
        SELECT vc.ticker, vc.company_name, vc.risk_level, vc.disruption_thesis, vc.market_cap_b
        FROM vertical_companies vc
        WHERE vc.vertical_id = %s
        ORDER BY vc.risk_level DESC, vc.ticker
    """, (vertical["id"],))
    vertical["companies"] = [
        dict(zip(["ticker", "company_name", "risk_level", "disruption_thesis", "market_cap_b"], r))
        for r in ticker_rows
    ]

    # Per-company posting counts in this vertical
    posting_rows = fetchall(cur, """
        SELECT c.name, c.slug, c.tier, COUNT(*) AS posting_count
        FROM posting_classifications pc
        JOIN raw_job_postings p ON p.id = pc.posting_id
        JOIN companies c ON c.id = p.company_id
        WHERE pc.vertical_id = %s AND p.is_active = TRUE
        GROUP BY c.name, c.slug, c.tier
        ORDER BY posting_count DESC
    """, (vertical["id"],))
    vertical["posting_sources"] = [
        dict(zip(["company_name", "company_slug", "tier", "posting_count"], r))
        for r in posting_rows
    ]

    # Latest intelligence summary
    summary_row = fetchall(cur, """
        SELECT role_breakdown, signal_analysis, incumbent_impact, key_findings, summary_date
        FROM vertical_summaries
        WHERE vertical_id = %s
        ORDER BY summary_date DESC LIMIT 1
    """, (vertical["id"],))
    if summary_row:
        s = summary_row[0]
        vertical["summary"] = {
            "role_breakdown": s[0],
            "signal_analysis": s[1],
            "incumbent_impact": s[2],
            "key_findings": s[3],
            "date": str(s[4]),
        }
    else:
        vertical["summary"] = None

    # Classified posting titles (for transparency)
    title_rows = fetchall(cur, """
        SELECT c.name, c.tier, p.title, pc.confidence
        FROM posting_classifications pc
        JOIN raw_job_postings p ON p.id = pc.posting_id
        JOIN companies c ON c.id = p.company_id
        WHERE pc.vertical_id = %s AND p.is_active = TRUE
        ORDER BY pc.confidence DESC, c.tier
        LIMIT 30
    """, (vertical["id"],))
    vertical["classified_postings"] = [
        {"company": r[0], "tier": r[1], "title": r[2], "confidence": r[3]}
        for r in title_rows
    ]

    return vertical


@router.get("/verticals/{slug}/trends")
def get_vertical_trends(slug: str, days: int = Query(30, le=90), cur=Depends(get_cursor)):
    rows = fetchall(cur, """
        SELECT ss.score_date, ss.tier1_postings, ss.tier2_postings, ss.tier3_postings,
               ss.composite_score, ss.tier1_delta, ss.tier2_delta, ss.tier3_delta
        FROM signal_scores ss
        JOIN industry_verticals iv ON iv.id = ss.vertical_id
        WHERE iv.slug = %s
        ORDER BY ss.score_date DESC
        LIMIT %s
    """, (slug, days))
    cols = ["date", "tier1_postings", "tier2_postings", "tier3_postings",
            "composite_score", "tier1_delta", "tier2_delta", "tier3_delta"]
    return [dict(zip(cols, r)) for r in rows]


@router.get("/dashboard/sankey")
def get_sankey_data(cur=Depends(get_cursor)):
    """Returns nodes and links for a Sankey diagram: Companies -> Verticals -> Tickers."""
    # Links: company -> vertical (via classified postings)
    company_vertical = fetchall(cur, """
        SELECT c.name, c.tier, iv.slug AS vertical_slug, iv.name AS vertical_name,
               COUNT(*) AS posting_count
        FROM posting_classifications pc
        JOIN raw_job_postings p ON p.id = pc.posting_id
        JOIN companies c ON c.id = p.company_id
        JOIN industry_verticals iv ON iv.id = pc.vertical_id
        WHERE p.is_active = TRUE
        GROUP BY c.name, c.tier, iv.slug, iv.name
        HAVING COUNT(*) >= 1
        ORDER BY posting_count DESC
    """)

    # Links: vertical -> tickers
    vertical_ticker = fetchall(cur, """
        SELECT iv.name AS vertical_name, vc.ticker, vc.company_name, vc.risk_level
        FROM vertical_companies vc
        JOIN industry_verticals iv ON iv.id = vc.vertical_id
        ORDER BY iv.name, vc.ticker
    """)

    return {
        "company_to_vertical": [
            {"source": r[0], "tier": r[1], "target": r[3], "value": r[4]}
            for r in company_vertical
        ],
        "vertical_to_ticker": [
            {"source": r[0], "target": r[1], "company_name": r[2], "risk_level": r[3]}
            for r in vertical_ticker
        ],
    }


@router.get("/dashboard/overview")
def get_overview(cur=Depends(get_cursor)):
    """Main dashboard overview data."""
    # Company counts by tier
    tier_rows = fetchall(cur, """
        SELECT c.tier, COUNT(DISTINCT c.id) AS company_count,
               COUNT(CASE WHEN p.is_active THEN 1 END) AS posting_count
        FROM companies c
        LEFT JOIN raw_job_postings p ON p.company_id = c.id
        WHERE c.active = TRUE
        GROUP BY c.tier ORDER BY c.tier
    """)

    # Recent signal scores
    score_rows = fetchall(cur, """
        SELECT iv.slug, iv.name, ss.composite_score, ss.tier1_postings, ss.tier2_postings, ss.tier3_postings
        FROM signal_scores ss
        JOIN industry_verticals iv ON iv.id = ss.vertical_id
        WHERE ss.score_date = (SELECT MAX(score_date) FROM signal_scores)
        ORDER BY ss.composite_score DESC
    """)

    # Recent alerts
    alert_rows = fetchall(cur, """
        SELECT a.alert_type, a.severity, a.title, a.body, a.affected_tickers, a.created_at
        FROM alerts a
        ORDER BY a.created_at DESC
        LIMIT 10
    """)

    # Last scrape run
    run_row = fetchall(cur, """
        SELECT id, started_at, completed_at, status, companies_scraped, total_postings
        FROM scrape_runs ORDER BY id DESC LIMIT 1
    """)

    return {
        "tiers": [
            {"tier": r[0], "companies": r[1], "postings": r[2]}
            for r in tier_rows
        ],
        "signal_scores": [
            {"vertical_slug": r[0], "vertical_name": r[1], "composite_score": r[2],
             "tier1": r[3], "tier2": r[4], "tier3": r[5]}
            for r in score_rows
        ],
        "recent_alerts": [
            {"type": r[0], "severity": r[1], "title": r[2], "body": r[3],
             "tickers": r[4], "created_at": str(r[5])}
            for r in alert_rows
        ],
        "last_run": dict(zip(
            ["id", "started_at", "completed_at", "status", "companies_scraped", "total_postings"],
            run_row[0]
        )) if run_row else None,
    }
