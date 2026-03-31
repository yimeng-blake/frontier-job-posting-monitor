from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date

from src.db import fetchall, fetchone

logger = logging.getLogger(__name__)


@dataclass
class ChangeReport:
    company_id: int
    company_name: str
    added_ids: list[str] = field(default_factory=list)
    removed_ids: list[str] = field(default_factory=list)
    modified_ids: list[str] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return bool(self.added_ids or self.removed_ids or self.modified_ids)


@dataclass
class Alert:
    alert_type: str
    severity: str  # 'info', 'warning', 'critical'
    title: str
    body: str
    source_company_id: int
    related_vertical_slug: str | None = None
    affected_tickers: list[str] = field(default_factory=list)
    data: dict = field(default_factory=dict)


def detect_changes(
    company_id: int,
    company_name: str,
    today_postings: dict[str, str],  # {external_id: content_hash}
    prev_postings: dict[str, str],   # {external_id: content_hash}
) -> ChangeReport:
    today_ids = set(today_postings.keys())
    prev_ids = set(prev_postings.keys())

    added = list(today_ids - prev_ids)
    removed = list(prev_ids - today_ids)
    common = today_ids & prev_ids
    modified = [eid for eid in common if today_postings[eid] != prev_postings[eid]]

    return ChangeReport(
        company_id=company_id,
        company_name=company_name,
        added_ids=added,
        removed_ids=removed,
        modified_ids=modified,
    )


def generate_alerts(
    cur,
    change_report: ChangeReport,
    tier: int,
    primary_vertical: str | None,
    today: date,
) -> list[Alert]:
    alerts: list[Alert] = []
    cid = change_report.company_id
    name = change_report.company_name

    if not change_report.has_changes:
        return alerts

    total_added = len(change_report.added_ids)
    total_removed = len(change_report.removed_ids)

    # --- Tier 1: Foundation Model Labs ---
    if tier == 1:
        alerts.extend(_tier1_alerts(cur, change_report, today))

    # --- Tier 2: Vertical AI Companies ---
    elif tier == 2:
        alerts.extend(_tier2_alerts(cur, change_report, primary_vertical, today))

    # --- Universal: major growth/shrink ---
    prev_count = _get_prev_posting_count(cur, cid, today)
    if prev_count and prev_count > 0:
        today_count = prev_count + total_added - total_removed
        pct = (today_count - prev_count) / prev_count
        if pct >= 0.20 and total_added >= 5:
            alerts.append(Alert(
                alert_type="major_growth",
                severity="info",
                title=f"{name}: posting count up {pct:.0%}",
                body=f"{total_added} new, {total_removed} removed. Was {prev_count}, now {today_count}.",
                source_company_id=cid,
                data={"prev": prev_count, "now": today_count, "pct": round(pct, 3)},
            ))
        elif pct <= -0.20 and total_removed >= 5:
            alerts.append(Alert(
                alert_type="major_shrink",
                severity="info",
                title=f"{name}: posting count down {abs(pct):.0%}",
                body=f"{total_removed} removed, {total_added} new. Was {prev_count}, now {today_count}.",
                source_company_id=cid,
                data={"prev": prev_count, "now": today_count, "pct": round(pct, 3)},
            ))

    return alerts


def _tier1_alerts(cur, report: ChangeReport, today: date) -> list[Alert]:
    """Check for new vertical entry and domain expert surges for Tier 1 labs."""
    alerts = []
    if not report.added_ids:
        return alerts

    # Get classifications for newly added postings
    vertical_counts = _get_vertical_counts_for_new_postings(cur, report.company_id, report.added_ids)

    for vertical_slug, count in vertical_counts.items():
        # Check if this is the lab's first-ever posting in this vertical
        is_first = _is_first_vertical_entry(cur, report.company_id, vertical_slug, today)
        tickers = _get_tickers_for_vertical(cur, vertical_slug)

        if is_first:
            alerts.append(Alert(
                alert_type="new_vertical_entry",
                severity="critical",
                title=f"{report.company_name} enters {vertical_slug}",
                body=f"First-ever posting in {vertical_slug}. {count} new role(s). Affected tickers: {', '.join(tickers)}",
                source_company_id=report.company_id,
                related_vertical_slug=vertical_slug,
                affected_tickers=tickers,
                data={"new_count": count},
            ))
        elif count >= 5:
            alerts.append(Alert(
                alert_type="domain_expert_surge",
                severity="warning",
                title=f"{report.company_name}: {count} new {vertical_slug} roles",
                body=f"Surge of {count} new postings in {vertical_slug}. Affected tickers: {', '.join(tickers)}",
                source_company_id=report.company_id,
                related_vertical_slug=vertical_slug,
                affected_tickers=tickers,
                data={"new_count": count},
            ))

    return alerts


def _tier2_alerts(cur, report: ChangeReport, primary_vertical: str | None, today: date) -> list[Alert]:
    """Check for cross-vertical expansion and velocity spikes for Tier 2 companies."""
    alerts = []
    if not report.added_ids:
        return alerts

    vertical_counts = _get_vertical_counts_for_new_postings(cur, report.company_id, report.added_ids)

    for vertical_slug, count in vertical_counts.items():
        if primary_vertical and vertical_slug != primary_vertical:
            # Cross-vertical expansion
            tickers = _get_tickers_for_vertical(cur, vertical_slug)
            alerts.append(Alert(
                alert_type="cross_vertical_expansion",
                severity="critical",
                title=f"{report.company_name} expands into {vertical_slug}",
                body=(
                    f"Vertical AI company (primary: {primary_vertical}) now hiring "
                    f"for {vertical_slug}. {count} new role(s). Tickers: {', '.join(tickers)}"
                ),
                source_company_id=report.company_id,
                related_vertical_slug=vertical_slug,
                affected_tickers=tickers,
                data={"primary_vertical": primary_vertical, "new_vertical": vertical_slug, "count": count},
            ))

    return alerts


# --- Helpers ---

def _get_vertical_counts_for_new_postings(cur, company_id: int, external_ids: list[str]) -> dict[str, int]:
    """Get vertical classification counts for a set of new postings."""
    if not external_ids:
        return {}
    placeholders = ",".join(["%s"] * len(external_ids))
    sql = f"""
        SELECT iv.slug, COUNT(*)
        FROM posting_classifications pc
        JOIN raw_job_postings rjp ON rjp.id = pc.posting_id
        JOIN industry_verticals iv ON iv.id = pc.vertical_id
        WHERE rjp.company_id = %s AND rjp.external_id IN ({placeholders})
        GROUP BY iv.slug
    """
    rows = fetchall(cur, sql, (company_id, *external_ids))
    return {row[0]: row[1] for row in rows}


def _is_first_vertical_entry(cur, company_id: int, vertical_slug: str, today: date) -> bool:
    """Check if this company has ever had a posting in this vertical before today."""
    sql = """
        SELECT COUNT(*)
        FROM posting_classifications pc
        JOIN raw_job_postings rjp ON rjp.id = pc.posting_id
        JOIN industry_verticals iv ON iv.id = pc.vertical_id
        WHERE rjp.company_id = %s AND iv.slug = %s
          AND rjp.first_seen_at < %s
    """
    row = fetchone(cur, sql, (company_id, vertical_slug, str(today)))
    return row is not None and row[0] == 0


def _get_tickers_for_vertical(cur, vertical_slug: str) -> list[str]:
    """Get all tickers mapped to a vertical."""
    sql = """
        SELECT vc.ticker
        FROM vertical_companies vc
        JOIN industry_verticals iv ON iv.id = vc.vertical_id
        WHERE iv.slug = %s
        ORDER BY vc.ticker
    """
    rows = fetchall(cur, sql, (vertical_slug,))
    return [row[0] for row in rows]


def _get_prev_posting_count(cur, company_id: int, today: date) -> int | None:
    """Get the previous day's snapshot posting count."""
    sql = """
        SELECT posting_count FROM daily_snapshots
        WHERE company_id = %s AND snapshot_date < %s
        ORDER BY snapshot_date DESC LIMIT 1
    """
    row = fetchone(cur, sql, (company_id, str(today)))
    return row[0] if row else None


def compute_signal_scores(cur, today: date) -> None:
    """Compute and store daily signal scores per vertical."""
    sql = """
        MERGE INTO signal_scores AS t
        USING (
            SELECT
                %s AS score_date,
                iv.id AS vertical_id,
                COALESCE(SUM(CASE WHEN c.tier = 1 THEN 1 ELSE 0 END), 0) AS tier1_postings,
                COALESCE(SUM(CASE WHEN c.tier = 2 THEN 1 ELSE 0 END), 0) AS tier2_postings,
                COALESCE(SUM(CASE WHEN c.tier = 3 THEN 1 ELSE 0 END), 0) AS tier3_postings
            FROM posting_classifications pc
            JOIN raw_job_postings rjp ON rjp.id = pc.posting_id
            JOIN companies c ON c.id = rjp.company_id
            JOIN industry_verticals iv ON iv.id = pc.vertical_id
            WHERE rjp.is_active = TRUE
            GROUP BY iv.id
        ) AS s
        ON t.score_date = s.score_date AND t.vertical_id = s.vertical_id
        WHEN MATCHED THEN UPDATE SET
            tier1_postings = s.tier1_postings,
            tier2_postings = s.tier2_postings,
            tier3_postings = s.tier3_postings,
            composite_score = (s.tier1_postings * 1.0) + (s.tier2_postings * 0.5) + (s.tier3_postings * 0.2)
        WHEN NOT MATCHED THEN INSERT (
            score_date, vertical_id, tier1_postings, tier2_postings, tier3_postings, composite_score
        ) VALUES (
            s.score_date, s.vertical_id, s.tier1_postings, s.tier2_postings, s.tier3_postings,
            (s.tier1_postings * 1.0) + (s.tier2_postings * 0.5) + (s.tier3_postings * 0.2)
        )
    """
    cur.execute(sql, (str(today),))

    # Compute deltas from yesterday
    delta_sql = """
        UPDATE signal_scores s
        SET
            tier1_delta = s.tier1_postings - COALESCE(prev.tier1_postings, 0),
            tier2_delta = s.tier2_postings - COALESCE(prev.tier2_postings, 0),
            tier3_delta = s.tier3_postings - COALESCE(prev.tier3_postings, 0)
        FROM (
            SELECT vertical_id, tier1_postings, tier2_postings, tier3_postings
            FROM signal_scores
            WHERE score_date = DATEADD(day, -1, %s)
        ) prev
        WHERE s.score_date = %s AND s.vertical_id = prev.vertical_id
    """
    cur.execute(delta_sql, (str(today), str(today)))
