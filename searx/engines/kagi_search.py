# SPDX-License-Identifier: AGPL-3.0-or-later
"""Kagi Search API (Beta)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_KAGI_API_KEY: API key for Kagi Search
"""

import logging
import os
import typing as t
from datetime import datetime
from urllib.parse import urlencode

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult

logger = logging.getLogger(__name__)

# about
about = {
    "website": 'https://kagi.com',
    "wikidata_id": None,
    "official_api_documentation": 'https://help.kagi.com/kagi/api/search.html',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = False  # Kagi Search API currently does not support pagination
api_key = None
base_url = 'https://kagi.com/api/v0/search'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key
    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_KAGI_API_KEY")
    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    logger.debug("Kagi Search API engine request function called with query: %s", query)

    query_params = {
        'q': query,
    }

    params['url'] = base_url + '?' + urlencode(query_params)
    params['method'] = 'GET'
    headers = params.setdefault('headers', {})
    headers['Authorization'] = f'Bot {api_key}'
    headers['Accept'] = 'application/json'

    return params


def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    search_results = resp.json()

    if 'error' in search_results:
        error_list = search_results.get('error', [])
        if error_list:
            error_msg = error_list[0].get('msg', 'Unknown error')
            raise SearxEngineAPIException(error_msg)

    # Extract data results
    data_results = search_results.get('data', [])

    for result in data_results:
        # Type 0 = Search Result, Type 1 = Related Searches
        if result.get('t') == 0:
            title = result.get('title', '')
            url = result.get('url', '')
            snippet = result.get('snippet', '')
            published = result.get('published')

            # Convert published timestamp to datetime if present
            publishedDate = None
            if published:
                try:
                    publishedDate = datetime.fromisoformat(published.replace('Z', '+00:00'))
                except (ValueError, AttributeError) as e:
                    logger.debug(f"Failed to parse date '{published}': {e}")

            results.add(
                MainResult(
                    title=title,
                    url=url,
                    content=snippet,
                    publishedDate=publishedDate,
                )
            )

    return results
