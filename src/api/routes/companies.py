from __future__ import annotations

from fastapi import APIRouter, Depends

from src.api.deps import get_cursor
from src.db import fetchall

router = APIRouter(tags=["companies"])


@router.get("/companies")
def list_companies(cur=Depends(get_cursor)):
    rows = fetchall(cur, """
        SELECT c.id, c.name, c.slug, c.tier, c.category, c.primary_vertical,
               COUNT(CASE WHEN p.is_active THEN 1 END) AS active_postings,
               MAX(p.last_seen_at) AS last_scraped
        FROM companies c
        LEFT JOIN raw_job_postings p ON p.company_id = c.id
        WHERE c.active = TRUE
        GROUP BY c.id, c.name, c.slug, c.tier, c.category, c.primary_vertical
        ORDER BY c.tier, active_postings DESC
    """)
    cols = ["id", "name", "slug", "tier", "category", "primary_vertical", "active_postings", "last_scraped"]
    return [dict(zip(cols, r)) for r in rows]


@router.get("/companies/{slug}")
def get_company(slug: str, cur=Depends(get_cursor)):
    rows = fetchall(cur, """
        SELECT c.id, c.name, c.slug, c.tier, c.category, c.primary_vertical,
               COUNT(CASE WHEN p.is_active THEN 1 END) AS active_postings
        FROM companies c
        LEFT JOIN raw_job_postings p ON p.company_id = c.id
        WHERE c.slug = %s
        GROUP BY c.id, c.name, c.slug, c.tier, c.category, c.primary_vertical
    """, (slug,))
    if not rows:
        return {"error": "not found"}
    cols = ["id", "name", "slug", "tier", "category", "primary_vertical", "active_postings"]
    return dict(zip(cols, rows[0]))
