from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class NormalizedPosting:
    external_id: str
    title: str
    description_plain: str | None = None
    description_html: str | None = None
    location: str | None = None
    department: str | None = None
    team: str | None = None
    employment_type: str | None = None
    url: str | None = None
    published_at: str | None = None  # ISO 8601 timestamp from the source API
    metadata: dict = field(default_factory=dict)

    @property
    def content_hash(self) -> str:
        raw = f"{self.title}|{self.description_plain or ''}"
        return hashlib.sha256(raw.encode()).hexdigest()


class BaseScraper(ABC):
    def __init__(self, company_name: str, board_token: str):
        self.company_name = company_name
        self.board_token = board_token

    @abstractmethod
    async def fetch_all(self) -> list[NormalizedPosting]:
        ...

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self.company_name!r})"
