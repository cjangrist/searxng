# SPDX-License-Identifier: AGPL-3.0-or-later
"""Firecrawl (Web)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_FIRECRAWL_API_KEY: API key for Firecrawl
    - SEARXNG_FIRECRAWL_SOURCES: comma-separated list of sources (default: web)
"""

import logging
import os
import typing as t

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult

logger = logging.getLogger(__name__)

# about
about = {
    "website": 'https://firecrawl.dev/',
    "wikidata_id": None,
    "official_api_documentation": 'https://docs.firecrawl.dev/api-reference/endpoint/search',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = False  # Pagination not fully implemented
api_key = None
base_url = 'https://api.firecrawl.dev/v2/search'
firecrawl_sources = ['web']

# Send Accept-Language header to help with language preferences
send_accept_language_header = True


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key, firecrawl_sources

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_FIRECRAWL_API_KEY")

    # Sources: settings.yml takes precedence, then env var (comma-separated)
    env_sources = os.environ.get("SEARXNG_FIRECRAWL_SOURCES", "")
    default_sources = [s.strip() for s in env_sources.split(",") if s.strip()] or ['web']
    firecrawl_sources = engine_settings.get("firecrawl_sources", default_sources)

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    logger.debug("Requesting search for query: %s", query)
    json_payload = {
        'query': query,
        'limit': 10,
        'sources': firecrawl_sources,
    }

    # Time-based search using tbs parameter was removed as it might not be supported

    # Safesearch support - Firecrawl doesn't have direct safesearch
    # but we can note it for future use

    params['url'] = base_url
    params['method'] = 'POST'
    params.setdefault('headers', {})['Authorization'] = 'Bearer ' + api_key
    params.setdefault('headers', {})['Content-Type'] = 'application/json'
    params['json'] = json_payload
    return params


def response(resp: t.Any) -> EngineResults:
    logger.debug("Processing response from API")
    results = EngineResults()
    search_results = resp.json()

    if not search_results.get('success', False):
        error = search_results.get('error', 'Unknown error')
        if isinstance(error, dict):
            error_msg = error.get('message', 'Unknown error')
        else:
            error_msg = str(error)
        raise SearxEngineAPIException(error_msg)

    data = search_results.get('data', {})
    web_results = data.get('web', [])
    logger.debug("Found %d results", len(web_results))

    for result in web_results:
        results.add(
            MainResult(
                title=result.get('title', ''),
                url=result.get('url', ''),
                content=result.get('description', ''),
            )
        )

    return results
