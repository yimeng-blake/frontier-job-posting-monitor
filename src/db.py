from __future__ import annotations

from contextlib import contextmanager
from typing import Any

import snowflake.connector

from src.config import SnowflakeConfig


def get_connection(cfg: SnowflakeConfig) -> snowflake.connector.SnowflakeConnection:
    kwargs = dict(
        account=cfg.account,
        user=cfg.user,
        database=cfg.database,
        schema=cfg.schema,
        warehouse=cfg.warehouse,
    )
    if cfg.private_key_path:
        from cryptography.hazmat.primitives import serialization
        with open(cfg.private_key_path, "rb") as f:
            p_key = serialization.load_pem_private_key(f.read(), password=None)
        kwargs["private_key"] = p_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    else:
        kwargs["password"] = cfg.password
    kwargs["client_session_keep_alive"] = True  # prevent session timeout during long runs
    return snowflake.connector.connect(**kwargs)


@contextmanager
def snowflake_cursor(cfg: SnowflakeConfig):
    conn = get_connection(cfg)
    try:
        cur = conn.cursor()
        try:
            yield cur
        finally:
            cur.close()
    finally:
        conn.close()


def execute(cur, sql: str, params: dict[str, Any] | None = None) -> None:
    if params:
        cur.execute(sql, params)
    else:
        cur.execute(sql)


def fetchall(cur, sql: str, params: dict[str, Any] | None = None) -> list[tuple]:
    execute(cur, sql, params)
    return cur.fetchall()


def fetchone(cur, sql: str, params: dict[str, Any] | None = None) -> tuple | None:
    execute(cur, sql, params)
    return cur.fetchone()


def execute_many(cur, sql: str, params_list: list[tuple]) -> None:
    cur.executemany(sql, params_list)
