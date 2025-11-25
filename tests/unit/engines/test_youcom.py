# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
import os
from tests import SearxTestCase
from searx.engines import youcom


class TestYouComEngine(SearxTestCase):
    """Test You.com Web Search API engine"""

    def setUp(self):
        youcom.api_key = 'test_api_key'
        youcom.youcom_count = 10
        youcom.youcom_include_news = True

    def tearDown(self):
        if 'SEARXNG_YOUCOM_API_KEY' in os.environ:
            del os.environ['SEARXNG_YOUCOM_API_KEY']

    # ==================== setup() tests ====================

    def test_setup_valid_key_from_settings(self):
        """Test setup with valid API key from settings"""
        settings = {
            'api_key': 'valid_key',
            'youcom_count': 20,
            'youcom_include_news': False
        }
        result = youcom.setup(settings)
        self.assertTrue(result)
        self.assertEqual(youcom.api_key, 'valid_key')
        self.assertEqual(youcom.youcom_count, 20)
        self.assertFalse(youcom.youcom_include_news)

    def test_setup_valid_key_from_env(self):
        """Test setup with valid API key from environment variable"""
        os.environ['SEARXNG_YOUCOM_API_KEY'] = 'env_api_key'
        settings = {}
        result = youcom.setup(settings)
        self.assertTrue(result)
        self.assertEqual(youcom.api_key, 'env_api_key')

    def test_setup_settings_key_takes_precedence_over_env(self):
        """Test that settings.yml API key takes precedence over env var"""
        os.environ['SEARXNG_YOUCOM_API_KEY'] = 'env_api_key'
        settings = {'api_key': 'settings_key'}
        result = youcom.setup(settings)
        self.assertTrue(result)
        self.assertEqual(youcom.api_key, 'settings_key')

    def test_setup_invalid_key_none(self):
        """Test setup fails with None API key"""
        settings = {'api_key': None}
        result = youcom.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_empty(self):
        """Test setup fails with empty API key"""
        settings = {'api_key': ''}
        result = youcom.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_unset(self):
        """Test setup fails with 'unset' API key"""
        settings = {'api_key': 'unset'}
        result = youcom.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_unknown(self):
        """Test setup fails with 'unknown' API key"""
        settings = {'api_key': 'unknown'}
        result = youcom.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_ellipsis(self):
        """Test setup fails with '...' API key"""
        settings = {'api_key': '...'}
        result = youcom.setup(settings)
        self.assertFalse(result)

    def test_setup_default_values(self):
        """Test setup uses default values when not specified"""
        settings = {'api_key': 'valid_key'}
        youcom.setup(settings)
        self.assertEqual(youcom.youcom_count, 10)
        self.assertTrue(youcom.youcom_include_news)

    # ==================== request() tests ====================

    def test_request_basic(self):
        """Test basic request construction"""
        query = 'test query'
        params = defaultdict(dict)

        result_params = youcom.request(query, params)

        self.assertIn('https://api.you.com/v1/search?', result_params['url'])
        self.assertIn('query=test+query', result_params['url'])
        self.assertIn('count=10', result_params['url'])
        self.assertEqual(result_params['method'], 'GET')
        self.assertEqual(result_params['headers']['X-API-Key'], 'test_api_key')

    def test_request_with_custom_count(self):
        """Test request with custom count"""
        youcom.youcom_count = 20
        query = 'test query'
        params = defaultdict(dict)

        result_params = youcom.request(query, params)

        self.assertIn('count=20', result_params['url'])

    def test_request_with_time_range_day(self):
        """Test request with time_range=day parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'day'

        result_params = youcom.request(query, params)

        self.assertIn('freshness=day', result_params['url'])

    def test_request_with_time_range_week(self):
        """Test request with time_range=week parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'week'

        result_params = youcom.request(query, params)

        self.assertIn('freshness=week', result_params['url'])

    def test_request_with_time_range_month(self):
        """Test request with time_range=month parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'month'

        result_params = youcom.request(query, params)

        self.assertIn('freshness=month', result_params['url'])

    def test_request_with_time_range_year(self):
        """Test request with time_range=year parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'year'

        result_params = youcom.request(query, params)

        self.assertIn('freshness=year', result_params['url'])

    def test_request_with_invalid_time_range(self):
        """Test request with invalid time_range is ignored"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'invalid'

        result_params = youcom.request(query, params)

        self.assertNotIn('freshness', result_params['url'])

    def test_request_without_time_range(self):
        """Test request without time_range doesn't add freshness filter"""
        query = 'test query'
        params = defaultdict(dict)

        result_params = youcom.request(query, params)

        self.assertNotIn('freshness', result_params['url'])

    def test_request_preserves_existing_headers(self):
        """Test that request preserves existing headers"""
        query = 'test query'
        params = defaultdict(dict)
        params['headers'] = {'Existing-Header': 'value'}

        result_params = youcom.request(query, params)

        self.assertEqual(result_params['headers']['Existing-Header'], 'value')
        self.assertIn('X-API-Key', result_params['headers'])

    # ==================== response() tests ====================

    def test_response_with_web_results(self):
        """Test response parsing with web results"""
        json_data = {
            "results": {
                "web": [
                    {
                        "url": "https://example.com/1",
                        "title": "Result 1",
                        "description": "Description 1",
                        "snippets": ["Snippet 1a", "Snippet 1b"]
                    },
                    {
                        "url": "https://example.com/2",
                        "title": "Result 2",
                        "description": "Description 2",
                        "snippets": ["Snippet 2"]
                    }
                ]
            },
            "metadata": {
                "query": "test",
                "latency": 0.5
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = youcom.response(response)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, 'Result 1')
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, 'Snippet 1a Snippet 1b')
        self.assertEqual(results[1].content, 'Snippet 2')

    def test_response_with_news_results(self):
        """Test response parsing with news results"""
        youcom.youcom_include_news = True
        json_data = {
            "results": {
                "web": [],
                "news": [
                    {
                        "url": "https://news.example.com/1",
                        "title": "News 1",
                        "description": "News description 1"
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = youcom.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'News 1')
        self.assertEqual(results[0].content, 'News description 1')

    def test_response_news_disabled(self):
        """Test response ignores news when disabled"""
        youcom.youcom_include_news = False
        json_data = {
            "results": {
                "web": [
                    {
                        "url": "https://example.com/1",
                        "title": "Web Result",
                        "snippets": ["Web snippet"]
                    }
                ],
                "news": [
                    {
                        "url": "https://news.example.com/1",
                        "title": "News Result",
                        "description": "News description"
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = youcom.response(response)

        # Should only have web result, not news
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Web Result')

    def test_response_empty_results(self):
        """Test response with empty results"""
        json_data = {"results": {"web": [], "news": []}}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = youcom.response(response)

        self.assertEqual(len(results), 0)

    def test_response_missing_results(self):
        """Test response with missing results key"""
        json_data = {}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = youcom.response(response)

        self.assertEqual(len(results), 0)

    def test_response_web_result_uses_description_if_no_snippets(self):
        """Test response uses description when snippets missing"""
        json_data = {
            "results": {
                "web": [
                    {
                        "url": "https://example.com/1",
                        "title": "Result 1",
                        "description": "Fallback description",
                        "snippets": []
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = youcom.response(response)

        self.assertEqual(results[0].content, 'Fallback description')

    def test_response_web_result_missing_fields(self):
        """Test response handles missing fields in web results"""
        json_data = {
            "results": {
                "web": [
                    {
                        "url": "https://example.com/1"
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = youcom.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, '')
        self.assertEqual(results[0].content, '')

    def test_response_error_forbidden(self):
        """Test response raises exception on Forbidden error"""
        json_data = {"message": "Forbidden"}

        response = mock.Mock(status_code=403)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            youcom.response(response)
        self.assertIn('Forbidden', str(context.exception))

    def test_response_error_unauthorized(self):
        """Test response raises exception on Unauthorized error"""
        json_data = {"message": "Unauthorized"}

        response = mock.Mock(status_code=401)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            youcom.response(response)
        self.assertIn('Unauthorized', str(context.exception))

    def test_response_error_dict_with_message(self):
        """Test response raises exception on error (dict with message)"""
        json_data = {"error": {"message": "Rate limit exceeded", "code": 429}}

        response = mock.Mock(status_code=429)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            youcom.response(response)
        self.assertIn('Rate limit exceeded', str(context.exception))

    def test_response_error_string(self):
        """Test response raises exception on error (string)"""
        json_data = {"error": "Server error"}

        response = mock.Mock(status_code=500)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            youcom.response(response)
        self.assertIn('Server error', str(context.exception))

    def test_response_combined_web_and_news(self):
        """Test response with both web and news results"""
        youcom.youcom_include_news = True
        json_data = {
            "results": {
                "web": [
                    {
                        "url": "https://web.example.com/1",
                        "title": "Web Result",
                        "snippets": ["Web snippet"]
                    }
                ],
                "news": [
                    {
                        "url": "https://news.example.com/1",
                        "title": "News Result",
                        "description": "News description"
                    }
                ]
            }
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = youcom.response(response)

        # 1 web + 1 news = 2 results
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].url, 'https://web.example.com/1')
        self.assertEqual(results[1].url, 'https://news.example.com/1')
