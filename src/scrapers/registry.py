from __future__ import annotations

from src.scrapers.ashby import AshbyScraper
from src.scrapers.base import BaseScraper
from src.scrapers.greenhouse import GreenhouseScraper
from src.scrapers.lever import LeverScraper

# fmt: off
COMPANY_CONFIGS = [
    # === Tier 1: Foundation Model Labs ===
    {"name": "OpenAI",          "slug": "openai",       "platform": "ashby",      "token": "openai",               "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab"},
    {"name": "Anthropic",       "slug": "anthropic",    "platform": "greenhouse", "token": "anthropic",            "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab"},
    {"name": "Google DeepMind", "slug": "deepmind",     "platform": "greenhouse", "token": "deepmind",             "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab"},
    {"name": "xAI",             "slug": "xai",          "platform": "greenhouse", "token": "xai",                  "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab"},
    {"name": "Mistral AI",      "slug": "mistral",      "platform": "lever",      "token": "mistral",              "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab"},
    {"name": "Cohere",          "slug": "cohere",       "platform": "ashby",      "token": "cohere",               "tier": 1, "category": "frontier_lab",  "lab_type": "direct_lab"},

    # === Tier 2: Vertical AI Companies ===
    {"name": "Harvey",          "slug": "harvey",       "platform": "ashby",      "token": "harvey",               "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": "legal"},
    {"name": "Sierra",          "slug": "sierra",       "platform": "ashby",      "token": "sierra",               "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": "cx_contact_center"},
    {"name": "Cursor",          "slug": "cursor",       "platform": "ashby",      "token": "cursor",               "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": "dev_tools_observability"},
    {"name": "Cognition AI",    "slug": "cognition",    "platform": "ashby",      "token": "cognition",            "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": "dev_tools_observability"},
    {"name": "Magic.dev",       "slug": "magic",        "platform": "ashby",      "token": "magic.dev",            "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": "dev_tools_observability"},
    {"name": "Mercor",          "slug": "mercor",       "platform": "ashby",      "token": "mercor",               "tier": 2, "category": "vertical_ai",  "lab_type": "staffing_firm",  "primary_vertical": "hr_recruiting"},
    {"name": "ElevenLabs",      "slug": "elevenlabs",   "platform": "ashby",      "token": "elevenlabs",           "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": None},
    {"name": "Perplexity AI",   "slug": "perplexity",   "platform": "ashby",      "token": "perplexity",           "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": "data_analytics"},
    {"name": "Glean",           "slug": "glean",        "platform": "greenhouse", "token": "gleanwork",            "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": "data_analytics"},
    {"name": "Scale AI",        "slug": "scaleai",      "platform": "greenhouse", "token": "scaleai",              "tier": 2, "category": "vertical_ai",  "lab_type": "direct_lab",     "primary_vertical": None},

    # === Tier 3: AI Infrastructure ===
    {"name": "Databricks",              "slug": "databricks",  "platform": "greenhouse", "token": "databricks",             "tier": 3, "category": "ai_infra", "lab_type": "direct_lab"},
    {"name": "Together AI",             "slug": "together",    "platform": "greenhouse", "token": "togetherai",             "tier": 3, "category": "ai_infra", "lab_type": "direct_lab"},
    {"name": "Runway ML",               "slug": "runway",      "platform": "greenhouse", "token": "runwayml",               "tier": 3, "category": "ai_infra", "lab_type": "direct_lab"},
    {"name": "Stability AI",            "slug": "stability",   "platform": "greenhouse", "token": "stabilityai",            "tier": 3, "category": "ai_infra", "lab_type": "direct_lab"},
    {"name": "Physical Intelligence",   "slug": "pi",          "platform": "ashby",      "token": "physicalintelligence",   "tier": 3, "category": "ai_infra", "lab_type": "direct_lab"},
]
# fmt: on

PLATFORM_MAP: dict[str, type[BaseScraper]] = {
    "greenhouse": GreenhouseScraper,
    "ashby": AshbyScraper,
    "lever": LeverScraper,
}


def get_scraper(config: dict) -> BaseScraper:
    cls = PLATFORM_MAP[config["platform"]]
    return cls(company_name=config["name"], board_token=config["token"])
