# SPDX-License-Identifier: AGPL-3.0-or-later
"""SerpAPI (Web)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_SERPAPI_API_KEY: API key for SerpAPI
    - SEARXNG_SERPAPI_SEARCH_ENGINE: search engine to use (default: google)

Supports Google AI Overview when available (requires Google search engine).
"""

import json
import os
import typing as t
import urllib.request
from urllib.parse import urlencode

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult
from searx.result_types.answer import Answer

# about
about = {
    "website": 'https://serpapi.com/',
    "wikidata_id": None,
    "official_api_documentation": 'https://serpapi.com/search-api',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web', 'images', 'videos', 'news', 'maps']
paging = True
api_key = None
base_url = 'https://serpapi.com/search.json'
search_engine = 'google'  # Default search engine
fetch_ai_overview = True  # Fetch Google AI Overview when available

# Send Accept-Language header to help with language preferences
send_accept_language_header = True

# Supported search engines from SerpAPI documentation
SUPPORTED_ENGINES = [
    'google',
    'bing',
    'baidu',
    'yandex',
    'yahoo',
    'duckduckgo',
    'google_scholar',
    'google_news',
    'google_images',
    'google_videos',
    'google_shopping',
    'google_maps',
    'youtube',
    'walmart',
    'ebay',
    'apple_app_store',
    'naver',
    'home_depot',
]


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key, search_engine, fetch_ai_overview

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_SERPAPI_API_KEY")

    # Search engine: settings.yml takes precedence, then env var
    search_engine = engine_settings.get(
        "search_engine", os.environ.get("SEARXNG_SERPAPI_SEARCH_ENGINE", "google")
    )

    # AI Overview: enabled by default for Google
    fetch_ai_overview = engine_settings.get("fetch_ai_overview", True)

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False

    if search_engine not in SUPPORTED_ENGINES:
        raise SearxEngineAPIException(
            f"Unsupported SerpAPI search engine: {search_engine}. "
            f"Supported engines: {', '.join(SUPPORTED_ENGINES)}"
        )

    return True


def _fetch_ai_overview(page_token: str) -> dict | None:
    """Fetch Google AI Overview using page_token. Token expires in 4 minutes."""
    if not page_token or not api_key:
        return None

    params = {
        'engine': 'google_ai_overview',
        'page_token': page_token,
        'api_key': api_key,
    }

    url = base_url + '?' + urlencode(params)

    try:
        req = urllib.request.Request(url, headers={'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=4) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception:
        return None


def _parse_ai_overview_text(text_blocks: list) -> str:
    """Extract readable text from AI Overview text_blocks."""
    parts = []

    for block in text_blocks:
        block_type = block.get('type', '')

        if block_type == 'paragraph':
            snippet = block.get('snippet', '')
            if snippet:
                parts.append(snippet)

        elif block_type == 'list':
            items = block.get('items', [])
            for item in items:
                snippet = item.get('snippet', '')
                if snippet:
                    parts.append(f"• {snippet}")

        elif block_type == 'heading':
            snippet = block.get('snippet', '')
            if snippet:
                parts.append(f"\n**{snippet}**")

        elif block_type == 'expandable_section':
            title = block.get('title', '')
            if title:
                parts.append(f"\n{title}")
            nested = block.get('text_blocks', [])
            if nested:
                parts.append(_parse_ai_overview_text(nested))

    return ' '.join(parts).strip()


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    query_params = {
        'q': query,
        'engine': search_engine,
    }

    # Add pagination for supported engines
    if search_engine in ['google', 'bing', 'yahoo', 'duckduckgo', 'baidu', 'yandex']:
        query_params['start'] = (params['pageno'] - 1) * 10
        query_params['num'] = 10

    # Add safe search if applicable
    if params.get('safesearch', 0) > 0:
        query_params['safe'] = 'active'
    else:
        query_params['safe'] = 'off'

    # Add language and region support
    if params.get('language') and params['language'] != 'all':
        lang = params['language']
        # Extract 2-character language code
        lang_code = lang.split('-')[0] if '-' in lang else lang
        query_params['hl'] = lang_code

    if params.get('searxng_locale') and params['searxng_locale'] != 'all':
        locale = params['searxng_locale']
        # Extract country code from locale (e.g., 'en-US' -> 'us')
        if '-' in locale:
            country_code = locale.split('-')[1].lower()
            query_params['gl'] = country_code

    # Add time range filter for Google
    if search_engine == 'google' and params.get('time_range', 'all') != 'all':
        time_range_map = {
            'day': 'qdr:d',
            'week': 'qdr:w',
            'month': 'qdr:m',
            'year': 'qdr:y',
        }
        if params['time_range'] in time_range_map:
            query_params['tbs'] = time_range_map[params['time_range']]

    # Set category-specific parameters
    if params.get('category') == 'images' and search_engine == 'google':
        query_params['tbm'] = 'isch'
    elif params.get('category') == 'videos' and search_engine == 'google':
        query_params['tbm'] = 'vid'
    elif params.get('category') == 'news' and search_engine == 'google':
        query_params['tbm'] = 'nws'
    elif params.get('category') == 'maps' and search_engine == 'google':
        query_params['tbm'] = 'lcl'

    # Add API key to query parameters
    query_params['api_key'] = api_key

    params['url'] = base_url + '?' + urlencode(query_params)
    params['method'] = 'GET'
    
    return params



def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    search_results = resp.json()

    # Check for API errors
    if 'error' in search_results:
        raise SearxEngineAPIException(search_results['error'])

    # Check for search metadata errors
    if 'search_metadata' in search_results:
        status = search_results['search_metadata'].get('status')
        if status and status.lower() == 'error':
            error_msg = search_results['search_metadata'].get('error', 'Unknown error')
            raise SearxEngineAPIException(error_msg)

    # Handle Google AI Overview (if available and enabled)
    if fetch_ai_overview and search_engine == 'google':
        ai_overview = search_results.get('ai_overview', {})
        page_token = ai_overview.get('page_token')

        if page_token:
            ai_data = _fetch_ai_overview(page_token)
            if ai_data and 'ai_overview' in ai_data:
                overview = ai_data['ai_overview']
                text_blocks = overview.get('text_blocks', [])
                references = overview.get('references', [])

                if text_blocks:
                    ai_text = _parse_ai_overview_text(text_blocks)
                    if ai_text:
                        results.add(Answer(answer=f"🤖 **Google AI Overview:**\n\n{ai_text}"))

                for ref in references[:5]:
                    results.add(
                        MainResult(
                            title=f"[AI Source] {ref.get('title', '')}",
                            url=ref.get('link', ''),
                            content=ref.get('snippet', ''),
                        )
                    )

    # Handle answer box (knowledge graph)
    if 'answer_box' in search_results:
        answer_data = search_results['answer_box']
        if 'answer' in answer_data:
            results.add(Answer(answer=answer_data['answer']))
        elif 'snippet' in answer_data:
            results.add(Answer(answer=answer_data['snippet']))

    # Handle knowledge graph
    if 'knowledge_graph' in search_results:
        kg = search_results['knowledge_graph']
        if 'description' in kg:
            results.add(Answer(answer=kg['description']))

    # Handle organic results
    if 'organic_results' in search_results:
        for result in search_results['organic_results']:
            main_result = MainResult(
                title=result.get('title', ''),
                url=result.get('link', ''),
                content=result.get('snippet', ''),
            )

            # Add thumbnail if available
            if 'thumbnail' in result:
                main_result.thumbnail = result['thumbnail']

            results.add(main_result)

    # Handle image results
    if 'images_results' in search_results:
        for result in search_results['images_results']:
            results.add(
                MainResult(
                    title=result.get('title', ''),
                    url=result.get('link', result.get('original', '')),
                    content=result.get('snippet', ''),
                    img_src=result.get('thumbnail', result.get('original', '')),
                )
            )

    # Handle video results
    if 'video_results' in search_results:
        for result in search_results['video_results']:
            results.add(
                MainResult(
                    title=result.get('title', ''),
                    url=result.get('link', ''),
                    content=result.get('snippet', ''),
                    thumbnail=result.get('thumbnail'),
                )
            )

    # Handle news results
    if 'news_results' in search_results:
        for result in search_results['news_results']:
            results.add(
                MainResult(
                    title=result.get('title', ''),
                    url=result.get('link', ''),
                    content=result.get('snippet', ''),
                    thumbnail=result.get('thumbnail'),
                )
            )

    # Handle local/maps results
    if 'local_results' in search_results:
        places = search_results['local_results'].get('places', [])
        for result in places:
            content = result.get('address', '')
            if 'rating' in result:
                content += f" | Rating: {result['rating']}"
            if 'reviews' in result:
                content += f" ({result['reviews']} reviews)"

            results.add(
                MainResult(
                    title=result.get('title', ''),
                    url=result.get('link', ''),
                    content=content,
                )
            )

    return results