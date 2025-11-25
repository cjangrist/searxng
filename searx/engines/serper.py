# SPDX-License-Identifier: AGPL-3.0-or-later
"""Serper.dev (Web)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_SERPER_API_KEY: API key for Serper
"""

import logging
import os
import typing as t
from dateutil.parser import parse as date_parse

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult
from searx.result_types.answer import Answer

logger = logging.getLogger(__name__)

# about
about = {
    "website": 'https://serper.dev/',
    "wikidata_id": None,
    "official_api_documentation": 'https://serper.dev/docs',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web', 'images', 'videos', 'news', 'maps', 'scholar']
paging = True
api_key = None
base_url = 'https://google.serper.dev/search'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True

# Search type endpoints
SEARCH_TYPES = {
    'web': 'https://google.serper.dev/search',
    'images': 'https://google.serper.dev/images',
    'videos': 'https://google.serper.dev/videos',
    'news': 'https://google.serper.dev/news',
    'maps': 'https://google.serper.dev/places',
    'scholar': 'https://google.serper.dev/scholar',
}


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_SERPER_API_KEY")

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False

    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    # Determine search type based on category
    search_type = 'web'
    if params.get('category') == 'images':
        search_type = 'images'
    elif params.get('category') == 'videos':
        search_type = 'videos'
    elif params.get('category') == 'news':
        search_type = 'news'
    elif params.get('category') == 'maps':
        search_type = 'maps'
    elif params.get('category') == 'scholar':
        search_type = 'scholar'

    # Set the appropriate endpoint URL
    params['url'] = SEARCH_TYPES[search_type]
    # Store search type for response handling (if supported by framework/reviewer suggestion)
    params['search_type'] = search_type

    # Build request payload
    payload = {
        'q': query,
    }

    # Add pagination (Serper uses page parameter, starting from 1)
    if params['pageno'] > 1:
        payload['page'] = params['pageno']

    # Add number of results
    payload['num'] = 10

    # Add safe search if applicable
    if params.get('safesearch', 0) > 0:
        payload['safe'] = 'active'

    # Add language and region support
    if params.get('language') and params['language'] != 'all':
        lang = params['language']
        # Extract 2-character language code
        lang_code = lang.split('-')[0] if '-' in lang else lang
        payload['hl'] = lang_code

    if params.get('searxng_locale') and params['searxng_locale'] != 'all':
        locale = params['searxng_locale']
        # Extract country code from locale (e.g., 'en-US' -> 'us')
        if '-' in locale:
            country_code = locale.split('-')[1].lower()
            payload['gl'] = country_code
    elif params.get('location'):
        # Fallback to location if specified
        payload['gl'] = params['location']

    # Add time range filter (for web, news, and videos)
    if search_type in ['web', 'news', 'videos'] and params.get('time_range', 'all') != 'all':
        time_range_map = {
            'day': 'qdr:d',
            'week': 'qdr:w',
            'month': 'qdr:m',
            'year': 'qdr:y',
        }
        if params['time_range'] in time_range_map:
            payload['tbs'] = time_range_map[params['time_range']]

    # Set request parameters
    params['method'] = 'POST'
    params['headers'] = {
        'X-API-Key': api_key,
        'Content-Type': 'application/json',
    }
    params['json'] = payload

    return params


def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    search_results = resp.json()

    # Check for API errors
    if 'error' in search_results:
        raise SearxEngineAPIException(search_results['error'])

    # Check for message field which may contain errors
    if 'message' in search_results and 'organic' not in search_results:
        raise SearxEngineAPIException(search_results.get('message', 'Unknown error'))

    # Handle knowledge graph
    if 'knowledgeGraph' in search_results:
        kg = search_results['knowledgeGraph']
        if 'description' in kg:
            results.add(Answer(answer=kg['description']))

    # Handle answer box
    if 'answerBox' in search_results:
        answer_data = search_results['answerBox']
        if 'answer' in answer_data:
            results.add(Answer(answer=answer_data['answer']))
        elif 'snippet' in answer_data:
            results.add(Answer(answer=answer_data['snippet']))

    # Determine search type to know how to handle results
    # Use params if available, otherwise fall back to URL checking
    try:
        search_type = resp.request.params.get('search_type', 'web')
    except AttributeError:
        # Fallback if resp.request.params is not available
        if 'scholar' in str(resp.url):
            search_type = 'scholar'
        elif 'images' in str(resp.url):
            search_type = 'images'
        elif 'videos' in str(resp.url):
            search_type = 'videos'
        elif 'news' in str(resp.url):
            search_type = 'news'
        elif 'places' in str(resp.url):
            search_type = 'maps'
        else:
            search_type = 'web'

    is_scholar = search_type == 'scholar'

    # Handle organic results (web search) - but not for scholar since scholar has its own handling
    if 'organic' in search_results and not is_scholar:
        for result in search_results['organic']:
            main_result = MainResult(
                title=result.get('title', ''),
                url=result.get('link', ''),
                content=result.get('snippet', ''),
            )

            # Add date if available
            if 'date' in result:
                try:
                    main_result.publishedDate = date_parse(result['date'])
                except Exception as e:
                    logger.debug(f"Failed to parse date '{result['date']}': {e}")

            results.add(main_result)

    # Handle image results
    if 'images' in search_results:
        for result in search_results['images']:
            results.add(
                MainResult(
                    title=result.get('title', ''),
                    url=result.get('link', result.get('imageUrl', '')),
                    content=result.get('source', ''),
                    img_src=result.get('imageUrl', ''),
                    thumbnail=result.get('thumbnailUrl', result.get('imageUrl', '')),
                )
            )

    # Handle video results
    if 'videos' in search_results:
        for result in search_results['videos']:
            results.add(
                MainResult(
                    title=result.get('title', ''),
                    url=result.get('link', ''),
                    content=result.get('snippet', ''),
                    thumbnail=result.get('imageUrl'),
                )
            )

    # Handle news results
    if 'news' in search_results:
        for result in search_results['news']:
            main_result = MainResult(
                title=result.get('title', ''),
                url=result.get('link', ''),
                content=result.get('snippet', ''),
                thumbnail=result.get('imageUrl'),
            )

            # Add date and source if available
            if 'date' in result:
                try:
                    main_result.publishedDate = date_parse(result['date'])
                except Exception as e:
                    logger.debug(f"Failed to parse date '{result['date']}': {e}")
            if 'source' in result:
                main_result.metadata = f"Source: {result['source']}"

            results.add(main_result)

    # Handle places/maps results
    if 'places' in search_results:
        for result in search_results['places']:
            content_parts = []

            # Add address
            if 'address' in result:
                content_parts.append(result['address'])

            # Add rating and reviews
            if 'rating' in result:
                rating_text = f"Rating: {result['rating']}"
                if 'ratingCount' in result:
                    rating_text += f" ({result['ratingCount']} reviews)"
                content_parts.append(rating_text)

            # Add category/type
            if 'type' in result:
                content_parts.append(f"Type: {result['type']}")

            content = ' | '.join(content_parts)

            results.add(
                MainResult(
                    title=result.get('title', ''),
                    url=result.get('link', ''),
                    content=content,
                )
            )

    # Handle scholar results
    if 'organic' in search_results and is_scholar:
        # Scholar results use the same 'organic' field
        for result in search_results['organic']:
            content_parts = [result.get('snippet', '')]

            # Add publication info
            if 'publicationInfo' in result:
                content_parts.append(result['publicationInfo'])

            # Add citation count
            if 'citedBy' in result:
                content_parts.append(f"Cited by: {result['citedBy']}")

            main_result = MainResult(
                title=result.get('title', ''),
                url=result.get('link', ''),
                content=' | '.join(content_parts),
            )

            results.add(main_result)

    return results
