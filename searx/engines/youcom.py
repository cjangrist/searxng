# SPDX-License-Identifier: AGPL-3.0-or-later
"""You.com Web Search API

You.com provides LLM-ready web search results with high accuracy (93% on SimpleQA).
Returns web results and news with snippets optimized for AI/LLM grounding.

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_YOUCOM_API_KEY: API key for You.com
"""

import os
import typing as t
from urllib.parse import urlencode

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult

# about
about = {
    "website": 'https://you.com/',
    "wikidata_id": 'Q111045814',
    "official_api_documentation": 'https://documentation.you.com/',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = False
api_key = None
base_url = 'https://api.you.com/v1/search'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True

# Maximum results per section (web/news)
youcom_count = 10
# Include news results
youcom_include_news = True


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key, youcom_count, youcom_include_news

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_YOUCOM_API_KEY")

    youcom_count = engine_settings.get("youcom_count", 10)
    youcom_include_news = engine_settings.get("youcom_include_news", True)

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    query_params = {
        'query': query,
        'count': youcom_count,
    }

    # Map SearXNG time_range to You.com freshness filter
    time_range = params.get('time_range')
    if time_range:
        # You.com supports: day, week, month, year, or date range YYYY-MM-DDtoYYYY-MM-DD
        time_range_map = {
            'day': 'day',
            'week': 'week',
            'month': 'month',
            'year': 'year',
        }
        if time_range in time_range_map:
            query_params['freshness'] = time_range_map[time_range]

    # Add country/region support
    if params.get('searxng_locale') and params['searxng_locale'] != 'all':
        locale = params['searxng_locale']
        # Extract country code from locale (e.g., 'en-US' -> 'US')
        if '-' in locale:
            country_code = locale.split('-')[1].upper()
            query_params['country'] = country_code

    # Build URL with query params directly (SearXNG pattern)
    params['url'] = f'{base_url}?{urlencode(query_params)}'
    params['method'] = 'GET'
    params.setdefault('headers', {})['X-API-Key'] = api_key
    params['headers']['Accept'] = 'application/json'
    # Disable automatic compression to avoid decompression errors
    params['headers']['Accept-Encoding'] = 'identity'

    return params


def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    data = resp.json()

    # Check for errors
    if 'message' in data and data.get('message') in ('Forbidden', 'Unauthorized'):
        raise SearxEngineAPIException(f"API error: {data.get('message')}")

    if 'error' in data:
        error = data.get('error', {})
        if isinstance(error, dict):
            error_msg = error.get('message', str(error))
        else:
            error_msg = str(error)
        raise SearxEngineAPIException(error_msg)

    # Extract web results
    results_data = data.get('results', {})
    web_results = results_data.get('web', [])

    for result in web_results:
        # Combine snippets into content
        snippets = result.get('snippets', [])
        content = ' '.join(snippets) if snippets else result.get('description', '')

        results.add(
            MainResult(
                title=result.get('title', ''),
                url=result.get('url', ''),
                content=content,
            )
        )

    # Extract news results if enabled
    if youcom_include_news:
        news_results = results_data.get('news', [])
        for result in news_results:
            results.add(
                MainResult(
                    title=result.get('title', ''),
                    url=result.get('url', ''),
                    content=result.get('description', ''),
                )
            )

    return results
