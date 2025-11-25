# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

import os
from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import googleaimode


class TestGoogleAIModeEngine(SearxTestCase):
    """Test Google AI Mode engine (via SerpAPI)"""

    # ==================== setup() tests ====================

    def test_setup_with_valid_api_key(self):
        """Test setup returns True with valid API key"""
        engine_settings = {"api_key": "test-key-12345"}
        result = googleaimode.setup(engine_settings)
        self.assertTrue(result)
        self.assertEqual(googleaimode.api_key, "test-key-12345")

    def test_setup_with_no_api_key(self):
        """Test setup returns False with no API key"""
        engine_settings = {}
        with mock.patch.dict(os.environ, {}, clear=True):
            result = googleaimode.setup(engine_settings)
        self.assertFalse(result)

    def test_setup_with_unset_api_key(self):
        """Test setup returns False with 'unset' API key"""
        engine_settings = {"api_key": "unset"}
        result = googleaimode.setup(engine_settings)
        self.assertFalse(result)

    def test_setup_with_unknown_api_key(self):
        """Test setup returns False with 'unknown' API key"""
        engine_settings = {"api_key": "unknown"}
        result = googleaimode.setup(engine_settings)
        self.assertFalse(result)

    def test_setup_with_placeholder_api_key(self):
        """Test setup returns False with '...' API key"""
        engine_settings = {"api_key": "..."}
        result = googleaimode.setup(engine_settings)
        self.assertFalse(result)

    def test_setup_from_env_var(self):
        """Test setup loads API key from environment variable"""
        engine_settings = {}
        with mock.patch.dict(os.environ, {"SEARXNG_SERPAPI_API_KEY": "env-key-67890"}):
            result = googleaimode.setup(engine_settings)
        self.assertTrue(result)
        self.assertEqual(googleaimode.api_key, "env-key-67890")

    def test_setup_settings_override_env(self):
        """Test settings.yml API key takes precedence over env var"""
        engine_settings = {"api_key": "settings-key"}
        with mock.patch.dict(os.environ, {"SEARXNG_SERPAPI_API_KEY": "env-key"}):
            result = googleaimode.setup(engine_settings)
        self.assertTrue(result)
        self.assertEqual(googleaimode.api_key, "settings-key")

    # ==================== _parse_text_blocks() tests ====================

    def test_parse_text_blocks_paragraph(self):
        """Test parsing paragraph blocks"""
        blocks = [{"type": "paragraph", "snippet": "This is a paragraph."}]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertEqual(result, "This is a paragraph.")

    def test_parse_text_blocks_heading(self):
        """Test parsing heading blocks"""
        blocks = [{"type": "heading", "snippet": "A Heading"}]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertIn("**A Heading**", result)

    def test_parse_text_blocks_list_with_dicts(self):
        """Test parsing list blocks with dict items"""
        blocks = [
            {
                "type": "list",
                "list": [{"snippet": "Item 1"}, {"snippet": "Item 2"}],
            }
        ]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertIn("• Item 1", result)
        self.assertIn("• Item 2", result)

    def test_parse_text_blocks_list_with_strings(self):
        """Test parsing list blocks with string items"""
        blocks = [{"type": "list", "items": ["Item A", "Item B"]}]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertIn("• Item A", result)
        self.assertIn("• Item B", result)

    def test_parse_text_blocks_code_block(self):
        """Test parsing code blocks"""
        blocks = [{"type": "code_block", "language": "python", "code": "print('hello')"}]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertIn("```python", result)
        self.assertIn("print('hello')", result)
        self.assertIn("```", result)

    def test_parse_text_blocks_code_block_with_snippet(self):
        """Test parsing code blocks using snippet field"""
        blocks = [{"type": "code_block", "language": "js", "snippet": "console.log('hi')"}]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertIn("```js", result)
        self.assertIn("console.log('hi')", result)

    def test_parse_text_blocks_table(self):
        """Test parsing table blocks"""
        blocks = [{"type": "table", "rows": [["a", "b"], ["c", "d"], ["e", "f"]]}]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertIn("[Table with 3 rows]", result)

    def test_parse_text_blocks_mixed(self):
        """Test parsing mixed block types"""
        blocks = [
            {"type": "heading", "snippet": "Title"},
            {"type": "paragraph", "snippet": "Description text."},
            {"type": "code_block", "language": "bash", "code": "echo hello"},
        ]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertIn("**Title**", result)
        self.assertIn("Description text.", result)
        self.assertIn("```bash", result)
        self.assertIn("echo hello", result)

    def test_parse_text_blocks_empty(self):
        """Test parsing empty blocks list"""
        result = googleaimode._parse_text_blocks([])
        self.assertEqual(result, "")

    def test_parse_text_blocks_unknown_type(self):
        """Test parsing unknown block types (should be skipped)"""
        blocks = [{"type": "unknown_type", "data": "some data"}]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertEqual(result, "")

    def test_parse_text_blocks_empty_snippets_skipped(self):
        """Test that blocks with empty snippets are skipped"""
        blocks = [
            {"type": "paragraph", "snippet": ""},
            {"type": "paragraph", "snippet": "Valid content"},
        ]
        result = googleaimode._parse_text_blocks(blocks)
        self.assertEqual(result, "Valid content")

    # ==================== request() tests ====================

    def test_request_basic(self):
        """Test basic request construction"""
        googleaimode.api_key = "test-api-key"
        query = "how to use react hooks"
        params = defaultdict(dict)

        result_params = googleaimode.request(query, params)

        self.assertIn('url', result_params)
        self.assertIn('serpapi.com/search.json', result_params['url'])
        self.assertIn('q=how+to+use+react+hooks', result_params['url'])
        self.assertIn('engine=google_ai_mode', result_params['url'])
        self.assertIn('api_key=test-api-key', result_params['url'])
        self.assertEqual(result_params['method'], 'GET')

    def test_request_with_language(self):
        """Test request with language parameter"""
        googleaimode.api_key = "test-key"
        query = "test query"
        params = defaultdict(dict)
        params['language'] = 'en-US'

        result_params = googleaimode.request(query, params)

        self.assertIn('hl=en', result_params['url'])

    def test_request_with_simple_language(self):
        """Test request with simple language code"""
        googleaimode.api_key = "test-key"
        query = "test query"
        params = defaultdict(dict)
        params['language'] = 'de'

        result_params = googleaimode.request(query, params)

        self.assertIn('hl=de', result_params['url'])

    def test_request_with_locale(self):
        """Test request with searxng_locale parameter"""
        googleaimode.api_key = "test-key"
        query = "test query"
        params = defaultdict(dict)
        params['searxng_locale'] = 'en-GB'

        result_params = googleaimode.request(query, params)

        self.assertIn('gl=gb', result_params['url'])

    def test_request_language_all_ignored(self):
        """Test request ignores language='all'"""
        googleaimode.api_key = "test-key"
        query = "test query"
        params = defaultdict(dict)
        params['language'] = 'all'

        result_params = googleaimode.request(query, params)

        self.assertNotIn('hl=', result_params['url'])

    def test_request_locale_all_ignored(self):
        """Test request ignores locale='all'"""
        googleaimode.api_key = "test-key"
        query = "test query"
        params = defaultdict(dict)
        params['searxng_locale'] = 'all'

        result_params = googleaimode.request(query, params)

        self.assertNotIn('gl=', result_params['url'])

    # ==================== response() tests ====================

    def test_response_with_text_blocks_and_references(self):
        """Test response parsing with text_blocks and references"""
        json_data = {
            "text_blocks": [
                {"type": "paragraph", "snippet": "AI generated answer here."},
            ],
            "references": [
                {
                    "title": "React Docs",
                    "link": "https://react.dev/docs",
                    "snippet": "Official documentation",
                    "source": "react.dev",
                }
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = googleaimode.response(response)

        # Should have Answer + MainResult
        self.assertGreaterEqual(len(results), 2)

    def test_response_with_only_references(self):
        """Test response with only references, no text_blocks"""
        json_data = {
            "text_blocks": [],
            "references": [
                {
                    "title": "Example Site",
                    "link": "https://example.com",
                    "snippet": "Example content",
                    "source": "example.com",
                }
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = googleaimode.response(response)

        self.assertEqual(len(results), 1)

    def test_response_error_in_data(self):
        """Test response handles error in JSON data"""
        json_data = {"error": "Invalid API key"}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        from searx.exceptions import SearxEngineAPIException

        with self.assertRaises(SearxEngineAPIException) as context:
            googleaimode.response(response)
        self.assertIn("Invalid API key", str(context.exception))

    def test_response_error_in_metadata(self):
        """Test response handles error in search_metadata"""
        json_data = {
            "search_metadata": {"status": "Error", "error": "Query failed"},
            "text_blocks": [],
            "references": [],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        from searx.exceptions import SearxEngineAPIException

        with self.assertRaises(SearxEngineAPIException) as context:
            googleaimode.response(response)
        self.assertIn("Query failed", str(context.exception))

    def test_response_strips_text_fragment_from_url(self):
        """Test response strips #:~:text= fragments from URLs"""
        json_data = {
            "text_blocks": [],
            "references": [
                {
                    "title": "Page Title",
                    "link": "https://example.com/page#:~:text=some%20highlighted%20text",
                    "snippet": "Content",
                    "source": "",
                }
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = googleaimode.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, "https://example.com/page")

    def test_response_skips_references_without_link(self):
        """Test response skips references without link"""
        json_data = {
            "text_blocks": [],
            "references": [
                {"title": "No Link", "snippet": "Content", "source": "example.com"},
                {
                    "title": "Has Link",
                    "link": "https://example.com",
                    "snippet": "More content",
                    "source": "",
                },
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = googleaimode.response(response)

        # Only the one with link should be included
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, "Has Link")

    def test_response_content_with_source(self):
        """Test response formats content with source prefix"""
        json_data = {
            "text_blocks": [],
            "references": [
                {
                    "title": "Title",
                    "link": "https://example.com",
                    "snippet": "Description text",
                    "source": "example.com",
                }
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = googleaimode.response(response)

        self.assertIn("[example.com]", results[0].content)
        self.assertIn("Description text", results[0].content)

    def test_response_content_source_only(self):
        """Test response formats content with source only (no snippet)"""
        json_data = {
            "text_blocks": [],
            "references": [
                {"title": "Title", "link": "https://example.com", "snippet": "", "source": "example.com"}
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = googleaimode.response(response)

        self.assertEqual(results[0].content, "[example.com]")

    def test_response_empty_results(self):
        """Test response with no text_blocks and no references"""
        json_data = {"text_blocks": [], "references": []}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = googleaimode.response(response)

        self.assertEqual(len(results), 0)

    def test_response_truncates_long_content(self):
        """Test response truncates content over 500 chars"""
        long_snippet = "x" * 600
        json_data = {
            "text_blocks": [],
            "references": [
                {
                    "title": "Title",
                    "link": "https://example.com",
                    "snippet": long_snippet,
                    "source": "",
                }
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = googleaimode.response(response)

        self.assertLessEqual(len(results[0].content), 500)

    # ==================== Metadata tests ====================

    def test_about_website(self):
        """Test engine website metadata"""
        self.assertEqual(googleaimode.about["website"], "https://serpapi.com/")

    def test_about_requires_api_key(self):
        """Test engine requires API key"""
        self.assertTrue(googleaimode.about["require_api_key"])

    def test_categories(self):
        """Test engine categories"""
        self.assertIn("general", googleaimode.categories)
        self.assertIn("web", googleaimode.categories)
        self.assertIn("it", googleaimode.categories)

    def test_paging_disabled(self):
        """Test paging is disabled"""
        self.assertFalse(googleaimode.paging)
