from __future__ import annotations

from typing import Generator

from src.config import AppConfig
from src.db import get_connection

_cfg = AppConfig.from_env()


def get_cursor() -> Generator:
    conn = get_connection(_cfg.snowflake)
    cur = conn.cursor()
    try:
        yield cur
    finally:
        cur.close()
        conn.close()
