# SPDX-License-Identifier: AGPL-3.0-or-later
"""Linkup Search API (Web)

Linkup provides GDPR-compliant, low-latency web search optimized for AI/LLM grounding.

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_LINKUP_API_KEY: API key for Linkup
    - SEARXNG_LINKUP_DEPTH: Search depth (standard or deep, default: standard)
    - SEARXNG_LINKUP_OUTPUT_TYPE: Output type (searchResults or sourcedAnswer, default: sourcedAnswer)
"""

import os
import typing as t

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult
from searx.result_types.answer import Answer

# about
about = {
    "website": 'https://www.linkup.so/',
    "wikidata_id": None,
    "official_api_documentation": 'https://docs.linkup.so/',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = False
api_key = None
base_url = 'https://api.linkup.so/v1/search'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True

# Search depth: 'standard' (1 credit, faster) or 'deep' (10 credits, more comprehensive)
linkup_depth = 'standard'
# Output type: 'searchResults' for just results, 'sourcedAnswer' for AI answer + sources
linkup_output_type = 'sourcedAnswer'
# Include inline citations in sourcedAnswer responses
linkup_include_inline_citations = True
# Maximum results to return
linkup_max_results = 10


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key, linkup_depth, linkup_output_type, linkup_include_inline_citations, linkup_max_results

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_LINKUP_API_KEY")

    linkup_depth = engine_settings.get(
        "linkup_depth", os.environ.get("SEARXNG_LINKUP_DEPTH", "standard")
    )
    linkup_output_type = engine_settings.get(
        "linkup_output_type", os.environ.get("SEARXNG_LINKUP_OUTPUT_TYPE", "sourcedAnswer")
    )
    linkup_include_inline_citations = engine_settings.get("linkup_include_inline_citations", True)
    linkup_max_results = engine_settings.get("linkup_max_results", 10)

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    json_payload = {
        'q': query,
        'depth': linkup_depth,
        'outputType': linkup_output_type,
    }

    # Add optional parameters based on output type
    if linkup_output_type == 'sourcedAnswer':
        json_payload['includeInlineCitations'] = linkup_include_inline_citations

    if linkup_max_results:
        json_payload['maxResults'] = linkup_max_results

    # Map SearXNG time_range to Linkup date filters
    time_range = params.get('time_range')
    if time_range:
        from datetime import datetime, timedelta
        today = datetime.now()
        time_range_days = {
            'day': 1,
            'week': 7,
            'month': 30,
            'year': 365,
        }
        if time_range in time_range_days:
            from_date = today - timedelta(days=time_range_days[time_range])
            json_payload['fromDate'] = from_date.strftime('%Y-%m-%d')
            json_payload['toDate'] = today.strftime('%Y-%m-%d')

    params['url'] = base_url
    params['method'] = 'POST'
    params.setdefault('headers', {})['Authorization'] = f'Bearer {api_key}'
    params.setdefault('headers', {})['Content-Type'] = 'application/json'
    params['json'] = json_payload

    return params


def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    data = resp.json()

    # Check for errors
    if 'error' in data:
        error = data.get('error', {})
        if isinstance(error, dict):
            error_msg = error.get('message', str(error))
        else:
            error_msg = str(error)
        raise SearxEngineAPIException(error_msg)

    # Handle sourcedAnswer output type (AI answer + sources)
    if linkup_output_type == 'sourcedAnswer':
        # Extract the AI-generated answer
        answer_content = data.get('answer', '')
        if answer_content:
            results.add(Answer(answer=answer_content))

        # Extract sources as search results
        sources = data.get('sources', [])
        for source in sources:
            results.add(
                MainResult(
                    title=source.get('name', ''),
                    url=source.get('url', ''),
                    content=source.get('snippet', ''),
                )
            )

    # Handle searchResults output type (just search results)
    elif linkup_output_type == 'searchResults':
        search_results = data.get('results', [])
        for result in search_results:
            # Skip image results, only process text
            if result.get('type') == 'text':
                results.add(
                    MainResult(
                        title=result.get('name', ''),
                        url=result.get('url', ''),
                        content=result.get('content', ''),
                    )
                )

    return results
