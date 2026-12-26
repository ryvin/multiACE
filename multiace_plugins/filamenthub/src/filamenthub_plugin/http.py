# License: GPL-3.0
"""HTTP clients that share one TLS context.

``httpx.AsyncClient()`` parses the whole CA bundle each time, blocking the
event loop for ~0.2 s. One tag apply makes about ten requests.
"""
from __future__ import annotations

import ssl
from functools import cache

import httpx


@cache
def _tls_context() -> ssl.SSLContext:
    return httpx.create_ssl_context()


def http_client(timeout_s: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout_s, verify=_tls_context())
