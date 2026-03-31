from __future__ import annotations

import httpx

from src.scrapers.base import BaseScraper, NormalizedPosting

BASE_URL = "https://api.lever.co/v0/postings/{token}"


class LeverScraper(BaseScraper):
    async def fetch_all(self) -> list[NormalizedPosting]:
        url = BASE_URL.format(token=self.board_token)
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(url, params={"mode": "json"})
            resp.raise_for_status()

        jobs = resp.json()
        results = []
        for job in jobs:
            categories = job.get("categories") or {}
            additional = job.get("additional") or ""
            description_body = job.get("descriptionPlain") or ""
            additional_plain = job.get("additionalPlain") or ""
            full_plain = f"{description_body}\n{additional_plain}".strip() or None

            # Lever uses Unix millis for createdAt
            created_ms = job.get("createdAt")
            published_iso = None
            if created_ms:
                from datetime import datetime, timezone
                published_iso = datetime.fromtimestamp(created_ms / 1000, tz=timezone.utc).isoformat()

            results.append(NormalizedPosting(
                external_id=str(job["id"]),
                title=job.get("text", ""),
                description_plain=full_plain,
                description_html=job.get("description", "") + additional,
                location=categories.get("location"),
                department=categories.get("team"),
                employment_type=categories.get("commitment"),
                url=job.get("hostedUrl"),
                published_at=published_iso,
                metadata={
                    "createdAt": job.get("createdAt"),
                    "categories": categories,
                },
            ))
        return results
