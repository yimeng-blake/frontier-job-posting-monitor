from __future__ import annotations

import httpx
from bs4 import BeautifulSoup

from src.scrapers.base import BaseScraper, NormalizedPosting

BASE_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"


def _strip_html(html: str | None) -> str | None:
    if not html:
        return None
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


class GreenhouseScraper(BaseScraper):
    async def fetch_all(self) -> list[NormalizedPosting]:
        url = BASE_URL.format(token=self.board_token)
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(url, params={"content": "true"})
            resp.raise_for_status()

        data = resp.json()
        jobs = data.get("jobs", [])
        results = []
        for job in jobs:
            departments = job.get("departments") or []
            dept_name = departments[0]["name"] if departments else None
            content_html = job.get("content")

            results.append(NormalizedPosting(
                external_id=str(job["id"]),
                title=job["title"],
                description_plain=_strip_html(content_html),
                description_html=content_html,
                location=(job.get("location") or {}).get("name"),
                department=dept_name,
                url=job.get("absolute_url"),
                published_at=job.get("updated_at"),
                metadata={
                    "internal_job_id": job.get("internal_job_id"),
                    "updated_at": job.get("updated_at"),
                },
            ))
        return results
