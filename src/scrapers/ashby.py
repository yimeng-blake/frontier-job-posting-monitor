from __future__ import annotations

import httpx

from src.scrapers.base import BaseScraper, NormalizedPosting

BASE_URL = "https://api.ashbyhq.com/posting-api/job-board/{token}"


class AshbyScraper(BaseScraper):
    async def fetch_all(self) -> list[NormalizedPosting]:
        url = BASE_URL.format(token=self.board_token)
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        data = resp.json()
        jobs = data.get("jobs", [])
        results = []
        for job in jobs:
            results.append(NormalizedPosting(
                external_id=str(job["id"]),
                title=job.get("title", ""),
                description_plain=job.get("descriptionPlain"),
                description_html=job.get("descriptionHtml"),
                location=job.get("location"),
                department=job.get("department"),
                team=job.get("team"),
                employment_type=job.get("employmentType"),
                url=job.get("jobUrl"),
                published_at=job.get("publishedAt"),
                metadata={
                    "publishedAt": job.get("publishedAt"),
                    "isRemote": job.get("isRemote"),
                },
            ))
        return results
