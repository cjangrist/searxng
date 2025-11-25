# SPDX-License-Identifier: AGPL-3.0-or-later
"""Context7 Official Documentation Search

Context7 provides up-to-date, version-specific documentation from official sources.
Uses GitHub search to resolve library names to repos, then fetches official docs.

Query format: "<library> <topic>" e.g. "pandas groupby" or "react hooks"
"""

import re
import typing as t
from urllib.parse import quote

from searx.exceptions import SearxEngineAPIException
from searx.result_types import EngineResults, MainResult

about = {
    "website": 'https://context7.com/',
    "official_api_documentation": 'https://context7.com/docs/api-guide',
    "use_official_api": True,
    "require_api_key": False,
    "results": 'JSON',
}

categories = ['general', 'it']
paging = False

GITHUB_SEARCH_API = 'https://api.github.com/search/repositories'
DOCS_ENDPOINT = 'https://context7.com/api/v2/docs/code'

STOPWORDS = frozenset({
    'how', 'to', 'use', 'the', 'a', 'an', 'in', 'for', 'with', 'what', 'is',
    'are', 'do', 'does', 'can', 'could', 'would', 'should', 'why', 'when',
    'where', 'which', 'best', 'way', 'example', 'tutorial', 'guide', 'help',
})


def extract_library_name(query: str) -> str:
    """Extract the library name from a natural language query.

    Takes the first non-stopword as the library name.
    """
    words = query.lower().split()
    for word in words:
        cleaned = re.sub(r'[^\w\-.]', '', word)
        if cleaned and cleaned not in STOPWORDS and len(cleaned) > 1:
            return cleaned
    return words[0] if words else query


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    """Search GitHub to find the library repo."""
    library_name = extract_library_name(query)

    topic = query.replace(library_name, '', 1).strip()

    params['context7_library'] = library_name
    params['context7_topic'] = topic
    params['context7_original_query'] = query

    params['url'] = f"{GITHUB_SEARCH_API}?q={quote(library_name)}&per_page=1"
    params['method'] = 'GET'
    params['headers'] = {
        'Accept': 'application/vnd.github.v3+json',
    }

    return params


def response(resp: t.Any) -> EngineResults:
    """Parse GitHub response and fetch docs from Context7."""
    import urllib.request
    import json

    results = EngineResults()

    try:
        data = resp.json()
    except Exception:
        raise SearxEngineAPIException("Invalid JSON response from GitHub")

    if 'message' in data and 'rate limit' in data.get('message', '').lower():
        raise SearxEngineAPIException("GitHub rate limit exceeded")

    items = data.get('items', [])
    if not items:
        return results

    repo_full_name = items[0].get('full_name', '')
    if not repo_full_name:
        return results

    topic = resp.search_params.get('context7_topic', '')

    docs_url = f"{DOCS_ENDPOINT}/{repo_full_name}"
    if topic:
        docs_url += f"?topic={quote(topic)}&tokens=8000"
    else:
        docs_url += "?tokens=8000"

    try:
        req = urllib.request.Request(docs_url, headers={'Accept': 'text/plain'})
        with urllib.request.urlopen(req, timeout=15) as docs_resp:
            docs_text = docs_resp.read().decode('utf-8')
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise SearxEngineAPIException("Context7 rate limit exceeded")
        if e.code == 404:
            return results
        raise SearxEngineAPIException(f"Context7 docs error: {e.code}")
    except Exception as e:
        raise SearxEngineAPIException(f"Context7 docs fetch failed: {e}")

    sections = re.split(r'\n-{10,}\n', docs_text)

    for section in sections[:10]:
        title_match = re.search(r'^###\s*(.+)$', section, re.MULTILINE)
        source_match = re.search(r'Source:\s*(https?://[^\s]+)', section)

        if title_match:
            title = title_match.group(1).strip()
            url = source_match.group(1) if source_match else f"https://github.com/{repo_full_name}"

            content_lines = []
            for line in section.split('\n'):
                if line.startswith('###') or line.startswith('Source:') or line.startswith('```'):
                    continue
                line = line.strip()
                if line and len(line) > 10:
                    content_lines.append(line)
                    if len(' '.join(content_lines)) > 200:
                        break

            content = ' '.join(content_lines)[:300]

            results.add(
                MainResult(
                    title=f"[Docs] {title}",
                    url=url,
                    content=content,
                )
            )

    return results
