# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

import os
from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import jina


class TestJinaEngine(SearxTestCase):
    """Test Jina AI Search engine"""

    # ==================== setup() tests ====================

    def test_setup_with_valid_api_key(self):
        """Test setup returns True with valid API key"""
        engine_settings = {"api_key": "test-key-12345"}
        result = jina.setup(engine_settings)
        self.assertTrue(result)
        self.assertEqual(jina.api_key, "test-key-12345")

    def test_setup_with_no_api_key(self):
        """Test setup returns False with no API key"""
        engine_settings = {}
        with mock.patch.dict(os.environ, {}, clear=True):
            result = jina.setup(engine_settings)
        self.assertFalse(result)

    def test_setup_with_unset_api_key(self):
        """Test setup returns False with 'unset' API key"""
        engine_settings = {"api_key": "unset"}
        result = jina.setup(engine_settings)
        self.assertFalse(result)

    def test_setup_with_unknown_api_key(self):
        """Test setup returns False with 'unknown' API key"""
        engine_settings = {"api_key": "unknown"}
        result = jina.setup(engine_settings)
        self.assertFalse(result)

    def test_setup_with_placeholder_api_key(self):
        """Test setup returns False with '...' API key"""
        engine_settings = {"api_key": "..."}
        result = jina.setup(engine_settings)
        self.assertFalse(result)

    def test_setup_from_env_var(self):
        """Test setup loads API key from environment variable"""
        engine_settings = {}
        with mock.patch.dict(os.environ, {"SEARXNG_JINA_API_KEY": "env-key-67890"}):
            result = jina.setup(engine_settings)
        self.assertTrue(result)
        self.assertEqual(jina.api_key, "env-key-67890")

    def test_setup_settings_override_env(self):
        """Test settings.yml API key takes precedence over env var"""
        engine_settings = {"api_key": "settings-key"}
        with mock.patch.dict(os.environ, {"SEARXNG_JINA_API_KEY": "env-key"}):
            result = jina.setup(engine_settings)
        self.assertTrue(result)
        self.assertEqual(jina.api_key, "settings-key")

    # ==================== request() tests ====================

    def test_request_basic(self):
        """Test basic request construction"""
        jina.api_key = "test-api-key"
        query = "python web framework"
        params = defaultdict(dict)

        result_params = jina.request(query, params)

        self.assertIn('url', result_params)
        self.assertIn('s.jina.ai', result_params['url'])
        self.assertIn('python+web+framework', result_params['url'])
        self.assertEqual(result_params['method'], 'GET')
        self.assertEqual(result_params['headers']['Authorization'], 'Bearer test-api-key')
        self.assertEqual(result_params['headers']['Accept'], 'application/json')

    def test_request_url_encodes_query(self):
        """Test request URL encodes special characters"""
        jina.api_key = "test-key"
        query = "test query with spaces & special chars?"
        params = defaultdict(dict)

        result_params = jina.request(query, params)

        # Check URL encoding of spaces and special chars
        self.assertIn('s.jina.ai', result_params['url'])
        self.assertNotIn(' ', result_params['url'])
        self.assertIn('+', result_params['url'])  # space becomes +

    def test_request_authorization_header(self):
        """Test request sets authorization header correctly"""
        jina.api_key = "my-secret-key"
        query = "test"
        params = defaultdict(dict)

        result_params = jina.request(query, params)

        self.assertEqual(result_params['headers']['Authorization'], 'Bearer my-secret-key')

    # ==================== response() tests ====================

    def test_response_with_results(self):
        """Test response parsing with valid results"""
        json_data = {
            "code": 200,
            "status": 20000,
            "data": [
                {
                    "title": "Python Tutorial",
                    "url": "https://python.org/tutorial",
                    "description": "Learn Python programming",
                    "content": "Full tutorial content here...",
                    "date": "Jan 1, 2024",
                },
                {
                    "title": "Django Docs",
                    "url": "https://djangoproject.com/docs",
                    "description": "Django web framework documentation",
                    "content": "Django is a high-level Python web framework...",
                    "date": "Feb 15, 2024",
                },
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = jina.response(response)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, "Python Tutorial")
        self.assertEqual(results[0].url, "https://python.org/tutorial")
        self.assertEqual(results[0].content, "Learn Python programming")

    def test_response_uses_content_when_no_description(self):
        """Test response uses content field when description is empty"""
        json_data = {
            "code": 200,
            "status": 20000,
            "data": [
                {
                    "title": "Test Page",
                    "url": "https://example.com/test",
                    "description": "",
                    "content": "This is the full page content.",
                    "date": "Mar 1, 2024",
                }
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = jina.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].content, "This is the full page content.")

    def test_response_truncates_long_content(self):
        """Test response truncates content over 500 chars"""
        long_content = "x" * 600
        json_data = {
            "code": 200,
            "status": 20000,
            "data": [
                {
                    "title": "Test",
                    "url": "https://example.com",
                    "description": "",
                    "content": long_content,
                }
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = jina.response(response)

        self.assertEqual(len(results), 1)
        self.assertLessEqual(len(results[0].content), 503)  # 500 + '...'
        self.assertTrue(results[0].content.endswith('...'))

    def test_response_error_code(self):
        """Test response handles error code"""
        json_data = {
            "code": 401,
            "status": 40100,
            "message": "Invalid API key",
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        from searx.exceptions import SearxEngineAPIException

        with self.assertRaises(SearxEngineAPIException) as context:
            jina.response(response)
        self.assertIn("Invalid API key", str(context.exception))

    def test_response_status_error(self):
        """Test response handles status error"""
        json_data = {
            "code": 200,
            "status": 42900,  # Rate limit error
            "message": "Rate limit exceeded",
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        from searx.exceptions import SearxEngineAPIException

        with self.assertRaises(SearxEngineAPIException) as context:
            jina.response(response)
        self.assertIn("status error", str(context.exception))

    def test_response_empty_data(self):
        """Test response handles empty data array"""
        json_data = {
            "code": 200,
            "status": 20000,
            "data": [],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = jina.response(response)

        self.assertEqual(len(results), 0)

    def test_response_skips_results_without_url(self):
        """Test response skips results without URL"""
        json_data = {
            "code": 200,
            "status": 20000,
            "data": [
                {"title": "No URL", "description": "Missing URL field"},
                {
                    "title": "Has URL",
                    "url": "https://example.com",
                    "description": "Valid result",
                },
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = jina.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, "Has URL")

    def test_response_uses_url_as_title_fallback(self):
        """Test response uses URL as title when title is missing"""
        json_data = {
            "code": 200,
            "status": 20000,
            "data": [
                {
                    "title": "",
                    "url": "https://example.com/page",
                    "description": "A page without title",
                }
            ],
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = jina.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, "https://example.com/page")

    def test_response_handles_missing_data_key(self):
        """Test response handles response without data key"""
        json_data = {
            "code": 200,
            "status": 20000,
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        results = jina.response(response)

        self.assertEqual(len(results), 0)

    # ==================== Metadata tests ====================

    def test_about_website(self):
        """Test engine website metadata"""
        self.assertEqual(jina.about["website"], "https://jina.ai/")

    def test_about_requires_api_key(self):
        """Test engine requires API key"""
        self.assertTrue(jina.about["require_api_key"])

    def test_categories(self):
        """Test engine categories"""
        self.assertIn("general", jina.categories)
        self.assertIn("web", jina.categories)

    def test_paging_disabled(self):
        """Test paging is disabled"""
        self.assertFalse(jina.paging)

    def test_base_url(self):
        """Test base URL is correct"""
        self.assertEqual(jina.base_url, "https://s.jina.ai/")
