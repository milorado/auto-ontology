# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES.
# All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Exercise the CLI's HTTP transport without opening a socket."""

import httpx
import pytest
import uvicorn

from auto_ontology_mcp import __main__, server


def test_http_clients_can_discover_tools_without_retained_sessions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTO_ONTOLOGY_API_URL", "https://fixture.example")
    monkeypatch.setenv("AUTO_ONTOLOGY_MCP_PUBLIC_URL", "https://mcp.example")
    monkeypatch.setattr(server, "build_auto_ontology_auth", lambda settings: None)

    async def serve_in_process(listener: uvicorn.Server) -> None:
        app = listener.config.app
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://127.0.0.1:3003",
                headers={"Accept": "application/json, text/event-stream"},
            ) as client,
        ):
            for index in range(3):
                response = await client.post(
                    "/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": index,
                        "method": "initialize",
                        "params": {
                            "protocolVersion": "2025-03-26",
                            "capabilities": {},
                            "clientInfo": {"name": "fixture", "version": "1"},
                        },
                    },
                )
                assert response.status_code == 200
                assert "mcp-session-id" not in response.headers

            tools = await client.post(
                "/mcp", json={"jsonrpc": "2.0", "id": 4, "method": "tools/list"}
            )
            assert tools.status_code == 200
            assert '"ask_question"' in tools.text

    monkeypatch.setattr(uvicorn.Server, "serve", serve_in_process)
    assert __main__.main() == 0
