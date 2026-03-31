"""CLI entry point for the daily pipeline."""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import AppConfig
from src.pipeline.daily import run_daily_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def main():
    skip_classify = "--skip-classify" in sys.argv
    cfg = AppConfig.from_env()
    summary = asyncio.run(run_daily_pipeline(cfg, skip_classify=skip_classify))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
