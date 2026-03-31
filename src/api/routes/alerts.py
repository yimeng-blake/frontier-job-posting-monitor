from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from src.api.deps import get_cursor
from src.db import fetchall, execute

router = APIRouter(tags=["alerts"])


@router.get("/alerts")
def list_alerts(
    unread: bool | None = None,
    severity: str | None = None,
    limit: int = Query(50, le=200),
    cur=Depends(get_cursor),
):
    where = []
    params: list = []

    if unread is not None:
        where.append("a.is_read = %s")
        params.append(not unread)

    if severity:
        where.append("a.severity = %s")
        params.append(severity)

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    params.append(limit)

    rows = fetchall(cur, f"""
        SELECT a.id, a.alert_type, a.severity, a.title, a.body,
               c.name AS company_name, c.slug AS company_slug,
               iv.slug AS vertical_slug, iv.name AS vertical_name,
               a.affected_tickers, a.is_read, a.created_at
        FROM alerts a
        LEFT JOIN companies c ON c.id = a.source_company_id
        LEFT JOIN industry_verticals iv ON iv.id = a.related_vertical_id
        {where_sql}
        ORDER BY a.created_at DESC
        LIMIT %s
    """, tuple(params))

    cols = ["id", "alert_type", "severity", "title", "body",
            "company_name", "company_slug", "vertical_slug", "vertical_name",
            "affected_tickers", "is_read", "created_at"]
    return [dict(zip(cols, r)) for r in rows]


@router.patch("/alerts/{alert_id}")
def mark_alert_read(alert_id: int, cur=Depends(get_cursor)):
    execute(cur, "UPDATE alerts SET is_read = TRUE WHERE id = %s", (alert_id,))
    return {"ok": True}


@router.get("/briefs")
def list_briefs(limit: int = Query(30, le=90), cur=Depends(get_cursor)):
    rows = fetchall(cur, """
        SELECT brief_date, headline, body, changes_summary, vertical_movements
        FROM daily_briefs
        ORDER BY brief_date DESC
        LIMIT %s
    """, (limit,))
    cols = ["date", "headline", "body", "changes_summary", "vertical_movements"]
    return [dict(zip(cols, r)) for r in rows]


@router.get("/briefs/latest")
def get_latest_brief(cur=Depends(get_cursor)):
    row = fetchone(cur, """
        SELECT brief_date, headline, body, changes_summary, vertical_movements
        FROM daily_briefs ORDER BY brief_date DESC LIMIT 1
    """)
    if not row:
        return {"error": "no briefs yet"}
    return dict(zip(["date", "headline", "body", "changes_summary", "vertical_movements"], row))
