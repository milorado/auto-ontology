# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES.
# All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Refresh visibility and rollback against the real PostgreSQL collection."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
import threading
from typing import Any
import uuid

import psycopg
from psycopg import sql
import pytest

from auto_ontology.infra.postgres import get_postgres_connection_string
from auto_ontology.vdb.postgres import PostgresVDB


@pytest.fixture
def vdb() -> Iterator[PostgresVDB]:
    try:
        url = get_postgres_connection_string()
        with psycopg.connect(url, connect_timeout=3):
            pass
    except (KeyError, psycopg.OperationalError):
        pytest.skip("No test PostgreSQL connection configured")
    store = PostgresVDB(
        connection_string=url,
        schema_name="vdb",
        collection_name=f"refresh_test_{uuid.uuid4().hex}",
        vector_size=3,
        database_name="fixture",
    )
    try:
        yield store
    finally:
        store.close()
        with psycopg.connect(url) as conn:
            conn.execute(
                sql.SQL("DROP TABLE IF EXISTS {}").format(
                    sql.Identifier("vdb", store.collection_name)
                )
            )


def _record(name: str, database: str = "fixture") -> dict[str, Any]:
    return {
        "document_type": "text",
        "metadata": {
            "id": name,
            "label": "Column",
            "database_name": database,
            "content": name,
            "embedding": [0.1, 0.2, 0.3],
        },
    }


def _contents(store: PostgresVDB) -> list[tuple[str, str, str, str]]:
    with psycopg.connect(store.connection_string) as conn:
        return conn.execute(
            sql.SQL(
                "SELECT database_name, label, content, langchain_metadata ->> 'id' "
                "FROM {} ORDER BY database_name, content"
            ).format(sql.Identifier("vdb", store.collection_name))
        ).fetchall()


def test_refresh_visibility_and_rollback(vdb: PostgresVDB) -> None:
    vdb.replace_database_records([[_record("old")]], expected_rows=1)
    other = PostgresVDB(
        connection_string=vdb.connection_string,
        schema_name="vdb",
        collection_name=vdb.collection_name,
        database_name="other",
        vector_size=3,
    )
    other.replace_database_records([[_record("independent", "other")]], expected_rows=1)
    old = _contents(vdb)
    assert old == [
        ("fixture", "Column", "old", "old"),
        ("other", "Column", "independent", "independent"),
    ]

    def chunks() -> Iterator[list[dict[str, Any]]]:
        yield [_record("new-a")]
        # A second database connection reads while the first chunk is staged.
        assert _contents(vdb) == old
        yield [_record("new-b")]

    with pytest.raises(RuntimeError, match="2 of 3 rows"):
        vdb.replace_database_records(chunks(), expected_rows=3)
    assert _contents(vdb) == old

    # This constraint applies at publication, after the transaction's DELETE.
    table = sql.Identifier("vdb", vdb.collection_name)
    with psycopg.connect(vdb.connection_string) as conn:
        conn.execute(
            sql.SQL("ALTER TABLE {} ADD CHECK (content <> 'invalid')").format(table)
        )
    with pytest.raises(psycopg.errors.CheckViolation):
        vdb.replace_database_records([[_record("invalid")]], expected_rows=1)
    assert _contents(vdb) == old

    assert vdb.replace_database_records(chunks(), expected_rows=2) == 2
    assert _contents(vdb) == [
        ("fixture", "Column", "new-a", "new-a"),
        ("fixture", "Column", "new-b", "new-b"),
        ("other", "Column", "independent", "independent"),
    ]


def test_concurrent_refreshes_publish_one_complete_generation(vdb: PostgresVDB) -> None:
    barrier = threading.Barrier(2)

    def publish(generation: str) -> None:
        def chunks() -> Iterator[list[dict[str, Any]]]:
            yield [_record(f"{generation}-a")]
            barrier.wait(timeout=15)
            yield [_record(f"{generation}-b")]

        vdb.replace_database_records(chunks(), expected_rows=2)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(publish, ("one", "two")))
    assert [row[2] for row in _contents(vdb)] in (
        ["one-a", "one-b"],
        ["two-a", "two-b"],
    )
