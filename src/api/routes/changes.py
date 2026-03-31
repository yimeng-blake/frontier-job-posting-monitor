from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from src.api.deps import get_cursor
from src.db import fetchall

router = APIRouter(tags=["changes"])


@router.get("/changes")
def list_changes(
    company: str | None = None,
    change_type: str | None = None,
    days: int = Query(7, le=90),
    limit: int = Query(100, le=500),
    cur=Depends(get_cursor),
):
    where = ["pc.change_date >= DATEADD(day, -%s, CURRENT_DATE())"]
    params: list = [days]

    if company:
        where.append("c.slug = %s")
        params.append(company)

    if change_type:
        where.append("pc.change_type = %s")
        params.append(change_type)

    where_sql = " AND ".join(where)
    params.append(limit)

    rows = fetchall(cur, f"""
        SELECT pc.change_date, pc.change_type, c.name AS company_name, c.slug AS company_slug,
               c.tier, COALESCE(pc.new_title, pc.old_title) AS title, pc.posting_id
        FROM posting_changes pc
        JOIN companies c ON c.id = pc.company_id
        WHERE {where_sql}
        ORDER BY pc.change_date DESC, pc.created_at DESC
        LIMIT %s
    """, tuple(params))

    cols = ["date", "change_type", "company_name", "company_slug", "tier", "title", "posting_id"]
    return [dict(zip(cols, r)) for r in rows]


@router.get("/changes/summary")
def change_summary(days: int = Query(7, le=90), cur=Depends(get_cursor)):
    rows = fetchall(cur, """
        SELECT c.name, c.slug, c.tier,
               COUNT(CASE WHEN pc.change_type = 'added' THEN 1 END) AS added,
               COUNT(CASE WHEN pc.change_type = 'removed' THEN 1 END) AS removed,
               COUNT(CASE WHEN pc.change_type = 'modified' THEN 1 END) AS modified
        FROM posting_changes pc
        JOIN companies c ON c.id = pc.company_id
        WHERE pc.change_date >= DATEADD(day, -%s, CURRENT_DATE())
        GROUP BY c.name, c.slug, c.tier
        ORDER BY (added + removed + modified) DESC
    """, (days,))
    cols = ["company_name", "company_slug", "tier", "added", "removed", "modified"]
    return [dict(zip(cols, r)) for r in rows]
