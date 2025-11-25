# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import grepapp


class TestGrepappEngine(SearxTestCase):
    """Test grep.app engine with comprehensive mocked tests."""

    def test_strip_html_tags_basic(self):
        """Test stripping simple HTML tags."""
        text = "<mark>highlighted</mark>"
        result = grepapp._strip_html_tags(text)
        self.assertEqual(result, "highlighted")

    def test_strip_html_tags_nested(self):
        """Test stripping nested HTML tags."""
        text = "<span><mark>nested</mark></span>"
        result = grepapp._strip_html_tags(text)
        self.assertEqual(result, "nested")

    def test_strip_html_tags_with_attributes(self):
        """Test stripping tags with attributes."""
        text = '<mark class="highlight">code</mark>'
        result = grepapp._strip_html_tags(text)
        self.assertEqual(result, "code")

    def test_strip_html_tags_html_entities(self):
        """Test decoding HTML entities."""
        text = "don&#39;t &amp; won&#39;t &lt;test&gt;"
        result = grepapp._strip_html_tags(text)
        self.assertEqual(result, "don't & won't <test>")

    def test_strip_html_tags_mixed(self):
        """Test mixed HTML tags and entities."""
        text = "<mark>It&#39;s</mark> a &quot;test&quot;"
        result = grepapp._strip_html_tags(text)
        self.assertEqual(result, "It's a \"test\"")

    def test_strip_html_tags_empty(self):
        """Test empty string."""
        result = grepapp._strip_html_tags("")
        self.assertEqual(result, "")

    def test_strip_html_tags_no_tags(self):
        """Test string with no HTML tags."""
        text = "plain text"
        result = grepapp._strip_html_tags(text)
        self.assertEqual(result, "plain text")

    def test_parse_snippet_valid(self):
        """Test parsing valid HTML snippet table."""
        snippet = '''
        <tr class="row" data-line="42"><td>42</td><td><pre>const foo = "bar";</pre></td></tr>
        <tr class="row" data-line="43"><td>43</td><td><pre>return foo;</pre></td></tr>
        '''
        result = grepapp._parse_snippet(snippet)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0], (42, 'const foo = "bar";'))
        self.assertEqual(result[1], (43, 'return foo;'))

    def test_parse_snippet_with_marks(self):
        """Test parsing snippet with mark tags."""
        snippet = '<tr data-line="10"><td>10</td><td><pre><mark>highlight</mark> code</pre></td></tr>'
        result = grepapp._parse_snippet(snippet)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], (10, 'highlight code'))

    def test_parse_snippet_with_entities(self):
        """Test parsing snippet with HTML entities."""
        snippet = '<tr data-line="5"><td>5</td><td><pre>if (x &lt; 10 &amp;&amp; y &gt; 5)</pre></td></tr>'
        result = grepapp._parse_snippet(snippet)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], (5, 'if (x < 10 && y > 5)'))

    def test_parse_snippet_empty(self):
        """Test parsing empty snippet."""
        result = grepapp._parse_snippet("")
        self.assertEqual(result, [])

    def test_parse_snippet_no_matches(self):
        """Test parsing snippet with no valid rows."""
        snippet = '<div>no valid rows here</div>'
        result = grepapp._parse_snippet(snippet)
        self.assertEqual(result, [])

    def test_parse_snippet_multiline_pre(self):
        """Test parsing snippet with multiline pre content."""
        snippet = '''<tr data-line="1"><td>1</td><td><pre>line one
line two</pre></td></tr>'''
        result = grepapp._parse_snippet(snippet)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][0], 1)
        self.assertIn('line one', result[0][1])

    def test_request_basic(self):
        """Test basic request construction."""
        query = 'test query'
        params = defaultdict(dict)

        result = grepapp.request(query, params)

        self.assertIn('url', result)
        self.assertIn('grep.app/api/search', result['url'])
        self.assertIn('q=test+query', result['url'])
        self.assertIn('limit=10', result['url'])
        self.assertEqual(result['method'], 'GET')

    def test_request_special_chars(self):
        """Test request with special characters in query."""
        query = 'test & query <>'
        params = defaultdict(dict)

        result = grepapp.request(query, params)

        self.assertIn('url', result)
        self.assertIn('q=test+%26+query', result['url'])

    def test_request_empty_query(self):
        """Test request with empty query."""
        query = ''
        params = defaultdict(dict)

        result = grepapp.request(query, params)

        self.assertIn('url', result)
        self.assertIn('q=', result['url'])

    def test_response_valid_with_codelines(self):
        """Test response parsing with valid code results."""
        json_data = {
            "hits": {
                "hits": [
                    {
                        "owner_id": "facebook",
                        "repo": "facebook/react",
                        "branch": "main",
                        "path": "src/hooks.js",
                        "content": {
                            "snippet": '<tr data-line="10"><td>10</td><td><pre>useEffect(() =&gt; {});</pre></td></tr>'
                        }
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, 'https://github.com/facebook/react/blob/main/src/hooks.js')
        self.assertEqual(results[0].title, 'facebook/react - src/hooks.js')
        self.assertEqual(results[0].repository, 'https://github.com/facebook/react')
        self.assertEqual(results[0].filename, 'src/hooks.js')
        self.assertEqual(len(results[0].codelines), 1)
        self.assertEqual(results[0].codelines[0], (10, 'useEffect(() => {});'))

    def test_response_valid_no_codelines(self):
        """Test response parsing when snippet parsing fails."""
        json_data = {
            "hits": {
                "hits": [
                    {
                        "owner_id": "test",
                        "repo": "test/repo",
                        "branch": "master",
                        "path": "file.py",
                        "content": {
                            "snippet": '<div>no valid code rows</div>'
                        }
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, 'https://github.com/test/repo/blob/master/file.py')
        self.assertEqual(results[0].title, 'test/repo - file.py')
        self.assertEqual(results[0].content, 'Code match in file.py')

    def test_response_missing_repo(self):
        """Test response skips entries without repo."""
        json_data = {
            "hits": {
                "hits": [
                    {
                        "owner_id": "test",
                        "repo": "",
                        "path": "file.py",
                        "content": {"snippet": ""}
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 0)

    def test_response_missing_path(self):
        """Test response skips entries without path."""
        json_data = {
            "hits": {
                "hits": [
                    {
                        "owner_id": "test",
                        "repo": "test/repo",
                        "path": "",
                        "content": {"snippet": ""}
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 0)

    def test_response_empty_hits(self):
        """Test response with empty hits."""
        json_data = {"hits": {"hits": []}}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 0)

    def test_response_no_hits_key(self):
        """Test response with no hits key."""
        json_data = {}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 0)

    def test_response_multiple_results(self):
        """Test response with multiple results."""
        json_data = {
            "hits": {
                "hits": [
                    {
                        "repo": "user/repo1",
                        "branch": "main",
                        "path": "file1.js",
                        "content": {"snippet": '<tr data-line="1"><td>1</td><td><pre>code1</pre></td></tr>'}
                    },
                    {
                        "repo": "user/repo2",
                        "branch": "dev",
                        "path": "file2.py",
                        "content": {"snippet": '<tr data-line="5"><td>5</td><td><pre>code2</pre></td></tr>'}
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 2)
        self.assertIn('repo1', results[0].url)
        self.assertIn('repo2', results[1].url)
        self.assertIn('main', results[0].url)
        self.assertIn('dev', results[1].url)

    def test_response_default_branch(self):
        """Test response uses default branch when not specified."""
        json_data = {
            "hits": {
                "hits": [
                    {
                        "repo": "user/repo",
                        "path": "file.js",
                        "content": {"snippet": '<tr data-line="1"><td>1</td><td><pre>code</pre></td></tr>'}
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 1)
        self.assertIn('/main/', results[0].url)

    def test_response_missing_content(self):
        """Test response handles missing content key."""
        json_data = {
            "hits": {
                "hits": [
                    {
                        "repo": "user/repo",
                        "branch": "main",
                        "path": "file.js"
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].content, 'Code match in file.js')

    def test_response_missing_snippet(self):
        """Test response handles missing snippet key."""
        json_data = {
            "hits": {
                "hits": [
                    {
                        "repo": "user/repo",
                        "branch": "main",
                        "path": "file.js",
                        "content": {}
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = grepapp.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].content, 'Code match in file.js')

    def test_about_metadata(self):
        """Test engine metadata is correctly defined."""
        self.assertEqual(grepapp.about['website'], 'https://grep.app/')
        self.assertFalse(grepapp.about['require_api_key'])
        self.assertEqual(grepapp.about['results'], 'JSON')

    def test_categories(self):
        """Test engine categories are correctly defined."""
        self.assertIn('code', grepapp.categories)
        self.assertIn('it', grepapp.categories)

    def test_paging_disabled(self):
        """Test paging is disabled."""
        self.assertFalse(grepapp.paging)

    def test_base_url(self):
        """Test base URL is correct."""
        self.assertEqual(grepapp.base_url, 'https://grep.app/api/search')

    def test_max_results(self):
        """Test max results setting."""
        self.assertEqual(grepapp.max_results, 10)
