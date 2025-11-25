# SPDX-License-Identifier: AGPL-3.0-or-later
"""Brave Search API (Web)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_BRAVE_API_KEY: API key for Brave Search API
"""

import logging
import os
import typing as t
from urllib.parse import urlencode

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult

logger = logging.getLogger(__name__)

# about
about = {
    "website": 'https://brave.com/search/api/',
    "wikidata_id": None,
    "official_api_documentation": 'https://api.search.brave.com/app/documentation/web-search/get-started',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = True
api_key = None
base_url = 'https://api.search.brave.com/res/v1/web/search'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key
    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_BRAVE_API_KEY")
    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    logger.debug("Brave Search API engine request function called with query: %s", query)

    query_params = {
        'q': query,
        'count': 10,
        'offset': (params['pageno'] - 1) * 10,
    }

    # Handle time range filtering
    if params.get('time_range') and params['time_range'] != 'all':
        if params['time_range'] == 'day':
            query_params['freshness'] = 'pd'  # past day
        elif params['time_range'] == 'week':
            query_params['freshness'] = 'pw'  # past week
        elif params['time_range'] == 'month':
            query_params['freshness'] = 'pm'  # past month
        elif params['time_range'] == 'year':
            query_params['freshness'] = 'py'  # past year

    # Handle safesearch
    if params.get('safesearch', 0) > 0:
        query_params['safesearch'] = 'strict'
    else:
        query_params['safesearch'] = 'off'

    # Handle language
    if params.get('language') and params['language'] != 'all':
        # Brave Search API expects 2-character language code (e.g. 'en')
        lang = params['language']
        lang_code = lang.split('-')[0] if '-' in lang else lang
        query_params['search_lang'] = lang_code

    params['url'] = base_url + '?' + urlencode(query_params)
    params['method'] = 'GET'
    headers = params.setdefault('headers', {})
    headers['X-Subscription-Token'] = api_key
    headers['Accept'] = 'application/json'

    return params


def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    search_results = resp.json()

    if 'error' in search_results:
        error = search_results.get('error', {})
        if isinstance(error, dict):
            error_msg = error.get('message', 'Unknown error')
        else:
            error_msg = str(error)
        raise SearxEngineAPIException(error_msg)

    # Extract web results
    web_results = search_results.get('web', {}).get('results', [])

    for result in web_results:
        results.add(
            MainResult(
                title=result.get('title', ''),
                url=result.get('url', ''),
                content=result.get('description', ''),
            )
        )

    return results
