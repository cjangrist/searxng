# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tavily (Web)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_TAVILY_API_KEY: API key for Tavily
    - SEARXNG_TAVILY_CATEGORY: search, extract, crawl, or map (default: search)
    - SEARXNG_TAVILY_SEARCH_DEPTH: basic or advanced (default: basic)
    - SEARXNG_TAVILY_MAX_RESULTS: max results to return (default: 10)
    - SEARXNG_TAVILY_INCLUDE_RAW_CONTENT: true/false (default: false)
"""

import os
import typing as t

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult
from searx.result_types.answer import Answer

# about
about = {
    "website": 'https://tavily.com/',
    "wikidata_id": 'Q124259439',
    "official_api_documentation": 'https://docs.tavily.com/docs/tavily-api/rest-api',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web', 'extract', 'crawl', 'map']
paging = True
api_key = None

# Send Accept-Language header to help with language preferences
send_accept_language_header = True
base_urls = {
    'search': 'https://api.tavily.com/search',
    'extract': 'https://api.tavily.com/extract',
    'crawl': 'https://api.tavily.com/crawl',
    'map': 'https://api.tavily.com/map',
}
tavily_category = 'search'
# Use 'basic' by default for faster response times (advanced can take 7+ seconds)
tavily_search_depth = 'basic'
tavily_max_results = 10
tavily_include_raw_content = False


def _get_env_bool(key: str, default: bool) -> bool:
    """Get boolean value from environment variable."""
    val = os.environ.get(key, '').lower()
    if val in ('true', '1', 'yes'):
        return True
    if val in ('false', '0', 'no'):
        return False
    return default


def _get_env_int(key: str, default: int) -> int:
    """Get integer value from environment variable."""
    val = os.environ.get(key, '')
    if val.isdigit():
        return int(val)
    return default


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key, tavily_category, tavily_search_depth, tavily_max_results, tavily_include_raw_content

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_TAVILY_API_KEY")

    # Category: search, extract, crawl, or map
    tavily_category = engine_settings.get(
        "tavily_category", os.environ.get("SEARXNG_TAVILY_CATEGORY", "search")
    )

    # Search depth: basic (faster, ~2s) or advanced (slower, ~7s but more thorough)
    tavily_search_depth = engine_settings.get(
        "tavily_search_depth", os.environ.get("SEARXNG_TAVILY_SEARCH_DEPTH", "basic")
    )

    # Max results
    tavily_max_results = engine_settings.get(
        "tavily_max_results", _get_env_int("SEARXNG_TAVILY_MAX_RESULTS", 10)
    )

    # Include raw content (increases response size significantly)
    tavily_include_raw_content = engine_settings.get(
        "tavily_include_raw_content", _get_env_bool("SEARXNG_TAVILY_INCLUDE_RAW_CONTENT", False)
    )

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    json_payload = {}
    if tavily_category == 'search':
        json_payload['query'] = query
        json_payload['page'] = params['pageno']
        if params.get('time_range', 'all') != 'all':
            json_payload['time_range'] = params['time_range']
        if params.get('safesearch', 0) == 0:
            json_payload['safesearch'] = False
        else:
            json_payload['safesearch'] = True
        json_payload['search_depth'] = tavily_search_depth
        json_payload['include_answer'] = True
        json_payload['include_images'] = True
        json_payload['include_raw_content'] = tavily_include_raw_content
        json_payload['max_results'] = tavily_max_results
        json_payload['topic'] = 'general'
    elif tavily_category == 'extract':
        json_payload['urls'] = [query]
    elif tavily_category == 'crawl':
        json_payload['url'] = query
    elif tavily_category == 'map':
        json_payload['url'] = query

    params['url'] = base_urls[tavily_category]
    params['method'] = 'POST'
    params.setdefault('headers', {})['Authorization'] = 'Bearer ' + api_key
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

    if tavily_category == 'search':
        if 'answer' in search_results and search_results['answer']:
            results.add(Answer(answer=search_results['answer']))

        if 'results' not in search_results:
            return results

        for result in search_results['results']:
            results.add(
                MainResult(
                    title=result['title'],
                    url=result['url'],
                    content=result['content'],
                    thumbnail=result.get('thumbnail'),
                )
            )
    elif tavily_category == 'extract':
        for result in search_results.get('results', []):
            results.add(
                MainResult(
                    title=result.get('url'),
                    url=result.get('url'),
                    content=result.get('raw_content'),
                )
            )
    elif tavily_category == 'crawl':
        for result in search_results.get('results', []):
            results.add(
                MainResult(
                    title=result.get('url'),
                    url=result.get('url'),
                    content=result.get('raw_content'),
                )
            )
    elif tavily_category == 'map':
        for url in search_results.get('results', []):
            results.add(MainResult(title=url, url=url))

    return results
