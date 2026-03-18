"""HTTP request tool for making API calls."""

from __future__ import annotations

import json
from typing import Any

import httpx

from agentforge.tools.registry import tool


@tool(name="http_request", category="builtin", timeout=30)
async def http_request(
    url: str,
    method: str = "GET",
    headers: str = "",
    body: str = "",
    timeout: int = 15,
) -> str:
    """Make an HTTP request.

    Args:
        url: The URL to request
        method: HTTP method (GET, POST, PUT, DELETE, PATCH)
        headers: JSON string of headers (e.g. '{"Authorization": "Bearer token"}')
        body: Request body (JSON string for POST/PUT/PATCH)
        timeout: Request timeout in seconds
    """
    parsed_headers: dict[str, str] = {}
    if headers:
        parsed_headers = json.loads(headers)

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        response = await client.request(
            method=method.upper(),
            url=url,
            headers=parsed_headers,
            content=body if body else None,
        )

    # Format response
    result_parts = [
        f"Status: {response.status_code} {response.reason_phrase}",
        f"Headers: {dict(response.headers)}",
    ]

    content_type = response.headers.get("content-type", "")
    if "json" in content_type:
        try:
            result_parts.append(f"Body:\n{json.dumps(response.json(), indent=2)}")
        except Exception:
            result_parts.append(f"Body:\n{response.text[:5000]}")
    else:
        result_parts.append(f"Body:\n{response.text[:5000]}")

    return "\n".join(result_parts)
