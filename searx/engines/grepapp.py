# SPDX-License-Identifier: AGPL-3.0-or-later
"""Grep.app - Code Search by Vercel

Grep.app provides fast code search across 500k+ GitHub repositories.
Excellent for finding real-world code examples and implementations.

API endpoint: https://grep.app/api/search
No authentication required.
"""

import html
import re
import typing as t
from urllib.parse import urlencode

from searx.result_types import EngineResults
from searx.extended_types import SXNG_Response

about = {
    "website": 'https://grep.app/',
    "wikidata_id": None,
    "official_api_documentation": None,
    "use_official_api": True,
    "require_api_key": False,
    "results": 'JSON',
}

categories = ['general', 'web', 'it', 'code']
paging = False

base_url = 'https://grep.app/api/search'
max_results = 10


def _strip_html_tags(text: str) -> str:
    """Remove HTML tags from text, preserving content, and decode HTML entities."""
    text = re.sub(r'<mark[^>]*>', '', text)
    text = re.sub(r'</mark>', '', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = html.unescape(text)
    return text


def _parse_snippet(snippet_html: str) -> list[tuple[int, str]]:
    """Parse HTML snippet table into list of (line_number, code) tuples."""
    lines = []
    row_pattern = re.compile(r'<tr[^>]*data-line="(\d+)"[^>]*>.*?<pre>(.+?)</pre>', re.DOTALL)

    for match in row_pattern.finditer(snippet_html):
        line_num = int(match.group(1))
        code_html = match.group(2)
        code = _strip_html_tags(code_html)
        lines.append((line_num, code))

    return lines


def request(query: str, params: dict[str, t.Any]) -> dict[str, t.Any]:
    query_params = {
        'q': query,
        'limit': max_results,
    }

    params['url'] = base_url + '?' + urlencode(query_params)
    params['method'] = 'GET'

    return params


def response(resp: SXNG_Response) -> EngineResults:
    res = EngineResults()
    data = resp.json()

    hits = data.get('hits', {})
    hit_list = hits.get('hits', [])

    for hit in hit_list:
        owner_id = hit.get('owner_id', '')
        repo = hit.get('repo', '')
        branch = hit.get('branch', 'main')
        path = hit.get('path', '')

        if not repo or not path:
            continue

        url = f"https://github.com/{repo}/blob/{branch}/{path}"

        content_data = hit.get('content', {})
        snippet_html = content_data.get('snippet', '')

        codelines = _parse_snippet(snippet_html)

        if not codelines:
            res.add(
                res.types.MainResult(
                    url=url,
                    title=f"{repo} - {path}",
                    content=f"Code match in {path}",
                )
            )
        else:
            res.add(
                res.types.Code(
                    url=url,
                    title=f"{repo} - {path}",
                    repository=f"https://github.com/{repo}",
                    filename=path,
                    codelines=codelines,
                    content=f"Found in {repo}",
                )
            )

    return res
