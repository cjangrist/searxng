# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exa (Web)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_EXA_API_KEY: API key for Exa
"""

import logging
import os
import typing as t
from datetime import datetime, timedelta

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult

logger = logging.getLogger(__name__)

# about
about = {
    "website": 'https://exa.ai/',
    "wikidata_id": 'Q124259439',
    "official_api_documentation": 'https://docs.exa.ai/reference/search',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = True
api_key = None
base_url = 'https://api.exa.ai/search'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key
    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_EXA_API_KEY")
    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    logger.debug("Exa engine request function called with query: %s", query)
    json_payload = {
        'query': query,
        'numResults': 10,
        # Exa uses 'start' instead of 'offset' for pagination
        'start': (params['pageno'] - 1) * 10,
    }

    if params.get('time_range') and params['time_range'] != 'all':
        try:
            now = datetime.now()
            if params['time_range'] == 'day':
                start_date = now - timedelta(days=1)
                json_payload['startPublishedDate'] = start_date.strftime('%Y-%m-%d')
            elif params['time_range'] == 'week':
                start_date = now - timedelta(weeks=1)
                json_payload['startPublishedDate'] = start_date.strftime('%Y-%m-%d')
            elif params['time_range'] == 'month':
                start_date = now - timedelta(days=30)
                json_payload['startPublishedDate'] = start_date.strftime('%Y-%m-%d')
            elif params['time_range'] == 'year':
                start_date = now - timedelta(days=365)
                json_payload['startPublishedDate'] = start_date.strftime('%Y-%m-%d')
        except Exception as e:
            logger.warning(f"Failed to set date range: {e}")

    # Handle safesearch using Exa's moderation parameter
    if params.get('safesearch', 0) > 0:
        json_payload['moderation'] = True
    else:
        json_payload['moderation'] = False

    params['url'] = base_url
    params['method'] = 'POST'
    headers = params.setdefault('headers', {})
    headers['x-api-key'] = api_key
    headers['Content-Type'] = 'application/json'
    headers['Accept'] = 'application/json'
    params['json'] = json_payload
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

    if 'results' not in search_results:
        return results

    for result in search_results['results']:
        results.add(
            MainResult(
                title=result['title'],
                url=result['url'],
                content=result.get('text', ''),
            )
        )

    return results
