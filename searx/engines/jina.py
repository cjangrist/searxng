# SPDX-License-Identifier: AGPL-3.0-or-later
"""Jina AI Search (Web)

Jina AI Search provides LLM-friendly web search results with full page content.
The API returns clean, markdown-formatted content optimized for AI applications.

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_JINA_API_KEY: API key for Jina AI
"""

import os
import typing as t
from urllib.parse import quote_plus

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult

# about
about = {
    "website": 'https://jina.ai/',
    "wikidata_id": None,
    "official_api_documentation": 'https://jina.ai/search/',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = False
api_key = None

# Jina Search API endpoint
base_url = 'https://s.jina.ai/'


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_JINA_API_KEY")

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    # Jina uses the query as part of the URL path
    encoded_query = quote_plus(query)
    params['url'] = f"{base_url}{encoded_query}"
    params['method'] = 'GET'
    params.setdefault('headers', {})
    params['headers']['Authorization'] = f'Bearer {api_key}'
    params['headers']['Accept'] = 'application/json'
    return params


def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    search_results = resp.json()

    # Check for error responses
    if search_results.get('code') != 200:
        error_msg = search_results.get('message', 'Unknown error')
        raise SearxEngineAPIException(f"Jina API error: {error_msg}")

    # Handle rate limiting or other status issues
    if search_results.get('status') != 20000:
        status = search_results.get('status', 'unknown')
        raise SearxEngineAPIException(f"Jina API status error: {status}")

    # Parse results from data array
    data = search_results.get('data', [])
    if not data:
        return results

    for item in data:
        url = item.get('url', '')
        if not url:
            continue

        title = item.get('title') or url
        description = item.get('description', '')
        content = item.get('content', '')

        # Use description as content, fall back to truncated content field
        if description:
            result_content = description
        elif content:
            # Truncate long content to 500 chars for display
            result_content = content[:500] + '...' if len(content) > 500 else content
        else:
            result_content = ''

        results.add(
            MainResult(
                title=title,
                url=url,
                content=result_content,
            )
        )

    return results
