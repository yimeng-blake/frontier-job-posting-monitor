from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class SnowflakeConfig:
    account: str
    user: str
    database: str
    schema: str
    warehouse: str
    private_key_path: str | None = None
    password: str | None = None

    @classmethod
    def from_env(cls) -> SnowflakeConfig:
        return cls(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            database=os.environ.get("SNOWFLAKE_DATABASE", "FRONTIER_MONITOR"),
            schema=os.environ.get("SNOWFLAKE_SCHEMA", "PUBLIC"),
            warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
            private_key_path=os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH"),
            password=os.environ.get("SNOWFLAKE_PASSWORD"),
        )


@dataclass(frozen=True)
class AppConfig:
    snowflake: SnowflakeConfig
    slack_webhook_url: str | None = None

    @classmethod
    def from_env(cls) -> AppConfig:
        return cls(
            snowflake=SnowflakeConfig.from_env(),
            slack_webhook_url=os.environ.get("SLACK_WEBHOOK_URL"),
        )
