# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES.
# All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Reject trust bundles carrying the root affected by GHSA-6q48-6c7w-9gw2."""

from pathlib import Path

import certifi
from cryptography import x509
from cryptography.hazmat.primitives import hashes


def test_compromised_emsign_chain_is_not_trusted() -> None:
    affected = "86a1ecba089c4a8d3bbe2734c612ba341d813e043cf9e8a862cd5c57a36bbe6b"
    certificates = x509.load_pem_x509_certificates(Path(certifi.where()).read_bytes())
    assert affected not in {
        certificate.fingerprint(hashes.SHA256()).hex() for certificate in certificates
    }
