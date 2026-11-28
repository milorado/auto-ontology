# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES.
# All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A failed catalog embedding refresh must leave the previous index live."""

from __future__ import annotations

from typing import Any, Iterator

import pandas as pd
import pytest


class _Connector:
    database_name = "pagila"


class _RecordingVdb:
    def __init__(self) -> None:
        self.written = ["old-a", "old-b"]

    def replace_database_records(
        self, chunks: Iterator[list], *, expected_rows: int
    ) -> int:
        records = [r for chunk in chunks for r in chunk]
        assert len(records) == expected_rows
        self.written = [record["metadata"]["id"] for record in records]
        return len(records)

    def close(self) -> None:
        pass


def _row(node_id: str, embedding: list[float] | None) -> dict:
    metadata: dict[str, Any] = {
        "id": node_id,
        "label": "Table",
        "name": node_id,
        "source_path": f"auto_ontology:{node_id}",
        "database_name": "pagila",
        "content_metadata": {"id": node_id},
    }
    if embedding is not None:
        metadata["embedding"] = embedding
    return {
        "text": f"table {node_id}",
        "path": f"auto_ontology:{node_id}",
        "page_number": -1,
        "metadata": metadata,
    }


@pytest.fixture
def resets(monkeypatch: pytest.MonkeyPatch) -> list[_RecordingVdb]:
    import auto_ontology.ingestion_service.ingest as mod

    monkeypatch.setattr(mod, "get_embed_params", lambda: {})
    monkeypatch.setattr(mod, "ingest_catalog", lambda c: ([1], [1]))
    monkeypatch.setattr(mod, "is_pii_detection_enabled", lambda: False)
    monkeypatch.setattr(mod, "CatalogEmbeddingRowsOp", lambda **kw: lambda pair: pair)

    created: list[_RecordingVdb] = []

    def _get_data_vdb(**kwargs: Any) -> _RecordingVdb:
        assert not kwargs.get("reset")
        vdb = _RecordingVdb()
        created.append(vdb)
        return vdb

    monkeypatch.setattr(mod, "get_data_vdb", _get_data_vdb)
    return created


def _embed_yielding(monkeypatch: pytest.MonkeyPatch, *chunks: list[dict]) -> None:
    import auto_ontology.ingestion_service.ingest as mod

    def _chunks(rows: Any, params: Any, label: str = "") -> Iterator[pd.DataFrame]:
        for chunk in chunks:
            yield pd.DataFrame(chunk)

    monkeypatch.setattr(mod, "batch_embed_chunks", _chunks)


@pytest.mark.parametrize("failed_index", [0, 1])
def test_failed_chunk_preserves_previous_index(
    resets: list[_RecordingVdb], monkeypatch: pytest.MonkeyPatch, failed_index: int
) -> None:
    from auto_ontology.ingestion_service.ingest import run_ingest

    chunks = [[_row("a", [0.1, 0.2])], [_row("b", [0.2, 0.1])]]
    chunks[failed_index][0]["metadata"].pop("embedding")
    _embed_yielding(monkeypatch, *chunks)

    with pytest.raises(RuntimeError, match="Incomplete embedding chunk"):
        run_ingest(_Connector())

    assert resets[0].written == ["old-a", "old-b"]


def test_complete_refresh_publishes_all_chunks(
    resets: list[_RecordingVdb], monkeypatch: pytest.MonkeyPatch
) -> None:
    from auto_ontology.ingestion_service.ingest import run_ingest

    _embed_yielding(monkeypatch, [_row("a", [0.1, 0.2])], [_row("b", [0.2, 0.1])])
    run_ingest(_Connector())
    assert resets[0].written == ["a", "b"]
