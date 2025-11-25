# SPDX-License-Identifier: AGPL-3.0-or-later
"""Google AI Mode (via SerpAPI)

Google AI Mode provides AI-generated answers with code examples, structured content,
and source references. Excellent for technical documentation queries like:
- "does X support Y"
- "how to configure X"
- "syntax for X in Y"

Configuration:
    - api_key: SerpAPI key (required)
    - SEARXNG_SERPAPI_API_KEY: Environment variable fallback

Note: This uses the same SerpAPI key as the serpapi engine.
"""

import os
import typing as t
from urllib.parse import urlencode

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult
from searx.result_types.answer import Answer

about = {
    "website": 'https://serpapi.com/',
    "wikidata_id": None,
    "official_api_documentation": 'https://serpapi.com/google-ai-mode-api',
    "use_official_api": True,
    "require_api_key": True,
    "results": 'JSON',
}

categories = ['general', 'web', 'it']
paging = False
api_key = None
base_url = 'https://serpapi.com/search.json'

# Send Accept-Language header to help with language preferences
send_accept_language_header = True


def setup(engine_settings: dict[str, t.Any]) -> bool:
    global api_key

    api_key = engine_settings.get("api_key") or os.environ.get("SEARXNG_SERPAPI_API_KEY")

    if not api_key or api_key in ("unset", "unknown", "..."):
        return False

    return True


def _parse_text_blocks(text_blocks: list) -> str:
    """Parse text_blocks into readable markdown-style text."""
    parts = []

    for block in text_blocks:
        block_type = block.get('type', '')

        if block_type == 'paragraph':
            snippet = block.get('snippet', '')
            if snippet:
                parts.append(snippet)

        elif block_type == 'heading':
            snippet = block.get('snippet', '')
            if snippet:
                parts.append(f"\n**{snippet}**\n")

        elif block_type == 'list':
            items = block.get('list', block.get('items', []))
            for item in items:
                if isinstance(item, dict):
                    snippet = item.get('snippet', '')
                else:
                    snippet = str(item)
                if snippet:
                    parts.append(f"• {snippet}")

        elif block_type == 'code_block':
            language = block.get('language', '')
            code = block.get('code', block.get('snippet', ''))
            if code:
                parts.append(f"\n```{language}\n{code}\n```\n")

        elif block_type == 'table':
            rows = block.get('rows', [])
            if rows:
                parts.append(f"\n[Table with {len(rows)} rows]\n")

    return '\n'.join(parts).strip()


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    query_params = {
        'q': query,
        'engine': 'google_ai_mode',
        'api_key': api_key,
    }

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

    params['url'] = base_url + '?' + urlencode(query_params)
    params['method'] = 'GET'

    return params


def response(resp: t.Any) -> EngineResults:
    results = EngineResults()
    data = resp.json()

    if 'error' in data:
        raise SearxEngineAPIException(data['error'])

    if 'search_metadata' in data:
        status = data['search_metadata'].get('status', '')
        if status.lower() == 'error':
            error_msg = data['search_metadata'].get('error', 'Unknown error')
            raise SearxEngineAPIException(error_msg)

    text_blocks = data.get('text_blocks', [])
    references = data.get('references', [])

    if text_blocks:
        ai_text = _parse_text_blocks(text_blocks)
        if ai_text:
            results.add(Answer(answer=ai_text))

    for ref in references:
        title = ref.get('title', '')
        link = ref.get('link', '')
        snippet = ref.get('snippet', '')
        source = ref.get('source', '')

        if link:
            if link.startswith('http') and '#:~:text=' in link:
                link = link.split('#:~:text=')[0]

            content = snippet
            if source:
                content = f"[{source}] {snippet}" if snippet else f"[{source}]"

            results.add(
                MainResult(
                    title=title,
                    url=link,
                    content=content[:500] if content else '',
                )
            )

    return results
