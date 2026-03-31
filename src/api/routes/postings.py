from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from src.api.deps import get_cursor
from src.db import fetchall, fetchone

router = APIRouter(tags=["postings"])


@router.get("/postings")
def list_postings(
    company: str | None = None,
    vertical: str | None = None,
    q: str | None = None,
    active: bool = True,
    limit: int = Query(50, le=500),
    offset: int = 0,
    cur=Depends(get_cursor),
):
    where = ["p.is_active = %s"]
    params: list = [active]

    if company:
        where.append("c.slug = %s")
        params.append(company)

    if vertical:
        where.append("""
            p.id IN (
                SELECT pc.posting_id FROM posting_classifications pc
                JOIN industry_verticals iv ON iv.id = pc.vertical_id
                WHERE iv.slug = %s
            )
        """)
        params.append(vertical)

    if q:
        where.append("(p.title ILIKE %s OR p.description_plain ILIKE %s)")
        params.extend([f"%{q}%", f"%{q}%"])

    where_sql = " AND ".join(where)
    params.extend([limit, offset])

    rows = fetchall(cur, f"""
        SELECT p.id, p.title, p.location, p.department, p.url,
               c.name AS company_name, c.slug AS company_slug, c.tier,
               p.first_seen_at, p.last_seen_at
        FROM raw_job_postings p
        JOIN companies c ON c.id = p.company_id
        WHERE {where_sql}
        ORDER BY p.last_seen_at DESC
        LIMIT %s OFFSET %s
    """, tuple(params))

    cols = ["id", "title", "location", "department", "url",
            "company_name", "company_slug", "tier", "first_seen_at", "last_seen_at"]
    return [dict(zip(cols, r)) for r in rows]


@router.get("/postings/{posting_id}")
def get_posting(posting_id: int, cur=Depends(get_cursor)):
    row = fetchone(cur, """
        SELECT p.id, p.title, p.description_plain, p.location, p.department,
               p.team, p.employment_type, p.url,
               c.name AS company_name, c.slug AS company_slug, c.tier,
               p.first_seen_at, p.last_seen_at, p.is_active
        FROM raw_job_postings p
        JOIN companies c ON c.id = p.company_id
        WHERE p.id = %s
    """, (posting_id,))
    if not row:
        return {"error": "not found"}

    cols = ["id", "title", "description_plain", "location", "department",
            "team", "employment_type", "url",
            "company_name", "company_slug", "tier",
            "first_seen_at", "last_seen_at", "is_active"]
    result = dict(zip(cols, row))

    # Get classifications
    cls_rows = fetchall(cur, """
        SELECT iv.slug, iv.name, pc.confidence, pc.matched_signals
        FROM posting_classifications pc
        JOIN industry_verticals iv ON iv.id = pc.vertical_id
        WHERE pc.posting_id = %s
    """, (posting_id,))
    result["classifications"] = [
        {"vertical_slug": r[0], "vertical_name": r[1], "confidence": r[2], "signals": r[3]}
        for r in cls_rows
    ]
    return result
