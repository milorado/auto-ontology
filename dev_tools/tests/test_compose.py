# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES.
# All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path

import pytest
import yaml


@pytest.mark.parametrize(
    "service,port", [("auto-ontology", 3001), ("ingestion-service", 3002)]
)
def test_internal_api_is_only_published_on_loopback(service: str, port: int) -> None:
    compose = Path(__file__).resolve().parents[2] / "docker-compose.yml"
    services = yaml.safe_load(compose.read_text())["services"]

    assert services[service]["ports"] == [f"127.0.0.1:{port}:{port}"]
