# SPDX-License-Identifier: AGPL-3.0-or-later
"""Perplexity Sonar API (Web)

Configuration via environment variables (fallback if not in settings.yml):
    - SEARXNG_PERPLEXITY_API_KEY: API key for Perplexity
    - SEARXNG_PERPLEXITY_MODEL: Model to use (default: sonar)
"""

import os
import typing as t

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult
from searx.result_types.answer import Answer

# about
about = {
    "website": 'https://perplexity.ai/',
    "wikidata_id": 'Q124504892',
    "official_api_documentation": 'https://docs.perplexity.ai/',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

# engine dependent config
categories = ['general', 'web']
paging = False
api_key = None
base_url = 'https://api.perplexity.ai/chat/completions'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True

# Model options: sonar, sonar-pro, sonar-reasoning
perplexity_model = 'sonar'
# Search recency filter: month, week, day, hour (or None for all time)
perplexity_recency_filter = None


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key, perplexity_model, perplexity_recency_filter

    # API key: settings.yml takes precedence, then env var
    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_PERPLEXITY_API_KEY")

    perplexity_model = engine_settings.get(
        "perplexity_model", os.environ.get("SEARXNG_PERPLEXITY_MODEL", "sonar")
    )
    perplexity_recency_filter = engine_settings.get("perplexity_recency_filter", None)

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False
    return True


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    import re
    from datetime import datetime

    json_payload = {
        'model': perplexity_model,
        'messages': [
            {
                'role': 'user',
                'content': query
            }
        ],
    }

    # Start with configured recency filter (default: month for ~12 months coverage)
    recency = perplexity_recency_filter

    # Dynamic year detection: if query contains a recent year, adjust recency
    # This helps when Claude searches for "topic 2025" or "latest 2024"
    current_year = datetime.now().year
    year_match = re.search(r'\b(20[0-9]{2})\b', query)
    if year_match:
        query_year = int(year_match.group(1))
        years_diff = current_year - query_year
        if years_diff == 0:
            # Current year - use month filter for recent results
            recency = 'month'
        elif years_diff == 1:
            # Last year - use month to capture recent context
            recency = 'month'
        elif years_diff <= 3:
            # 2-3 years ago - no filter needed, let it search broadly
            recency = None

    # Add recency filter if set
    if recency:
        json_payload['search_recency_filter'] = recency

    # Map SearXNG time_range to Perplexity recency filter (overrides dynamic detection)
    time_range = params.get('time_range')
    if time_range:
        time_range_map = {
            'day': 'day',
            'week': 'week',
            'month': 'month',
            'year': 'month',  # Perplexity max is month
        }
        if time_range in time_range_map:
            json_payload['search_recency_filter'] = time_range_map[time_range]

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
            error_msg = error.get('message', 'Unknown error')
        else:
            error_msg = str(error)
        raise SearxEngineAPIException(error_msg)

    # Extract the AI-generated answer
    choices = data.get('choices', [])
    if choices:
        message = choices[0].get('message', {})
        answer_content = message.get('content', '')

        if answer_content:
            # Add the AI answer as an Answer result
            results.add(Answer(answer=answer_content))

    # Extract citations as search results
    citations = data.get('citations', [])
    for i, url in enumerate(citations):
        results.add(
            MainResult(
                title=f"Source {i + 1}",
                url=url,
                content=f"Citation from Perplexity search",
            )
        )

    # Also check for search_results if available
    search_results = data.get('search_results', [])
    for result in search_results:
        results.add(
            MainResult(
                title=result.get('title', ''),
                url=result.get('url', ''),
                content=result.get('snippet', ''),
            )
        )

    return results
