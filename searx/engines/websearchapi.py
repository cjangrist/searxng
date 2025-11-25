# SPDX-License-Identifier: AGPL-3.0-or-later
"""WebSearchAPI.ai (Web)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_WEBSEARCHAPI_API_KEY: API key for WebSearchAPI.ai
"""

import os
import typing as t

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult

# about
about = {
    "website": 'https://websearchapi.ai/',
    "wikidata_id": None,
    "official_api_documentation": 'https://websearchapi.ai/docs',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = False
api_key = None
base_url = 'https://api.websearchapi.ai/ai-search'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True

# Whether to include full page content (slower but more useful for LLM)
websearchapi_include_content = False
websearchapi_max_results = 10


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key, websearchapi_include_content, websearchapi_max_results

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_WEBSEARCHAPI_API_KEY")

    websearchapi_include_content = engine_settings.get("websearchapi_include_content", False)
    websearchapi_max_results = engine_settings.get("websearchapi_max_results", 10)

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    json_payload = {
        'query': query,
        'maxResults': websearchapi_max_results,
        'includeContent': websearchapi_include_content,
    }

    # Add language if specified
    if params.get('language') and params['language'] != 'all':
        lang = params['language']
        lang_code = lang.split('-')[0] if '-' in lang else lang
        json_payload['language'] = lang_code

    params['url'] = base_url
    params['method'] = 'POST'
    params.setdefault('headers', {})['Authorization'] = f'Bearer {api_key}'
    params.setdefault('headers', {})['Content-Type'] = 'application/json'
    params['json'] = json_payload

    return params


def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    search_results = resp.json()

    # Check for errors
    if 'error' in search_results:
        error = search_results.get('error', 'Unknown error')
        raise SearxEngineAPIException(str(error))

    # Extract organic results
    organic_results = search_results.get('organic', [])

    for result in organic_results:
        content = result.get('description', '')

        # If full content was requested and available, use it
        if websearchapi_include_content and result.get('content'):
            content = result.get('content', content)

        results.add(
            MainResult(
                title=result.get('title', ''),
                url=result.get('url', ''),
                content=content,
            )
        )

    return results
