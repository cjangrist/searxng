# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
import os
from tests import SearxTestCase
from searx.engines import perplexity


class TestPerplexityEngine(SearxTestCase):
    """Test Perplexity Sonar API engine"""

    def setUp(self):
        perplexity.api_key = 'test_api_key'
        perplexity.perplexity_model = 'sonar'
        perplexity.perplexity_recency_filter = None

    def tearDown(self):
        if 'SEARXNG_PERPLEXITY_API_KEY' in os.environ:
            del os.environ['SEARXNG_PERPLEXITY_API_KEY']
        if 'SEARXNG_PERPLEXITY_MODEL' in os.environ:
            del os.environ['SEARXNG_PERPLEXITY_MODEL']

    # ==================== setup() tests ====================

    def test_setup_valid_key_from_settings(self):
        """Test setup with valid API key from settings"""
        settings = {
            'api_key': 'valid_key',
            'perplexity_model': 'sonar-pro',
            'perplexity_recency_filter': 'week'
        }
        result = perplexity.setup(settings)
        self.assertTrue(result)
        self.assertEqual(perplexity.api_key, 'valid_key')
        self.assertEqual(perplexity.perplexity_model, 'sonar-pro')
        self.assertEqual(perplexity.perplexity_recency_filter, 'week')

    def test_setup_valid_key_from_env(self):
        """Test setup with valid API key from environment variable"""
        os.environ['SEARXNG_PERPLEXITY_API_KEY'] = 'env_api_key'
        settings = {}
        result = perplexity.setup(settings)
        self.assertTrue(result)
        self.assertEqual(perplexity.api_key, 'env_api_key')

    def test_setup_model_from_env(self):
        """Test setup with model from environment variable"""
        os.environ['SEARXNG_PERPLEXITY_MODEL'] = 'sonar-reasoning'
        settings = {'api_key': 'valid_key'}
        result = perplexity.setup(settings)
        self.assertTrue(result)
        self.assertEqual(perplexity.perplexity_model, 'sonar-reasoning')

    def test_setup_settings_key_takes_precedence_over_env(self):
        """Test that settings.yml API key takes precedence over env var"""
        os.environ['SEARXNG_PERPLEXITY_API_KEY'] = 'env_api_key'
        settings = {'api_key': 'settings_key'}
        result = perplexity.setup(settings)
        self.assertTrue(result)
        self.assertEqual(perplexity.api_key, 'settings_key')

    def test_setup_settings_model_takes_precedence_over_env(self):
        """Test that settings.yml model takes precedence over env var"""
        os.environ['SEARXNG_PERPLEXITY_MODEL'] = 'sonar-reasoning'
        settings = {'api_key': 'valid_key', 'perplexity_model': 'sonar-pro'}
        result = perplexity.setup(settings)
        self.assertTrue(result)
        self.assertEqual(perplexity.perplexity_model, 'sonar-pro')

    def test_setup_invalid_key_none(self):
        """Test setup fails with None API key"""
        settings = {'api_key': None}
        result = perplexity.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_empty(self):
        """Test setup fails with empty API key"""
        settings = {'api_key': ''}
        result = perplexity.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_unset(self):
        """Test setup fails with 'unset' API key"""
        settings = {'api_key': 'unset'}
        result = perplexity.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_unknown(self):
        """Test setup fails with 'unknown' API key"""
        settings = {'api_key': 'unknown'}
        result = perplexity.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_ellipsis(self):
        """Test setup fails with '...' API key"""
        settings = {'api_key': '...'}
        result = perplexity.setup(settings)
        self.assertFalse(result)

    def test_setup_default_values(self):
        """Test setup uses default values when not specified"""
        settings = {'api_key': 'valid_key'}
        perplexity.setup(settings)
        self.assertEqual(perplexity.perplexity_model, 'sonar')
        self.assertIsNone(perplexity.perplexity_recency_filter)

    # ==================== request() tests ====================

    def test_request_basic(self):
        """Test basic request construction"""
        query = 'test query'
        params = defaultdict(dict)

        result_params = perplexity.request(query, params)

        self.assertEqual(result_params['url'], 'https://api.perplexity.ai/chat/completions')
        self.assertEqual(result_params['method'], 'POST')
        self.assertEqual(result_params['json']['model'], 'sonar')
        self.assertEqual(len(result_params['json']['messages']), 1)
        self.assertEqual(result_params['json']['messages'][0]['role'], 'user')
        self.assertEqual(result_params['json']['messages'][0]['content'], 'test query')
        self.assertEqual(result_params['headers']['Authorization'], 'Bearer test_api_key')
        self.assertEqual(result_params['headers']['Content-Type'], 'application/json')

    def test_request_with_custom_model(self):
        """Test request with custom model"""
        perplexity.perplexity_model = 'sonar-pro'
        query = 'test query'
        params = defaultdict(dict)

        result_params = perplexity.request(query, params)

        self.assertEqual(result_params['json']['model'], 'sonar-pro')

    def test_request_with_recency_filter(self):
        """Test request with recency filter configured"""
        perplexity.perplexity_recency_filter = 'week'
        query = 'test query'
        params = defaultdict(dict)

        result_params = perplexity.request(query, params)

        self.assertEqual(result_params['json']['search_recency_filter'], 'week')

    def test_request_with_time_range_day(self):
        """Test request with time_range=day parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'day'

        result_params = perplexity.request(query, params)

        self.assertEqual(result_params['json']['search_recency_filter'], 'day')

    def test_request_with_time_range_week(self):
        """Test request with time_range=week parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'week'

        result_params = perplexity.request(query, params)

        self.assertEqual(result_params['json']['search_recency_filter'], 'week')

    def test_request_with_time_range_month(self):
        """Test request with time_range=month parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'month'

        result_params = perplexity.request(query, params)

        self.assertEqual(result_params['json']['search_recency_filter'], 'month')

    def test_request_with_time_range_year(self):
        """Test request with time_range=year maps to month"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'year'

        result_params = perplexity.request(query, params)

        # Perplexity max is month, so year maps to month
        self.assertEqual(result_params['json']['search_recency_filter'], 'month')

    def test_request_with_invalid_time_range(self):
        """Test request with invalid time_range is ignored"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'invalid'

        result_params = perplexity.request(query, params)

        self.assertNotIn('search_recency_filter', result_params['json'])

    def test_request_time_range_overrides_recency_filter(self):
        """Test that time_range parameter overrides configured recency_filter"""
        perplexity.perplexity_recency_filter = 'month'
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'day'

        result_params = perplexity.request(query, params)

        # time_range should override the configured recency_filter
        self.assertEqual(result_params['json']['search_recency_filter'], 'day')

    def test_request_without_time_range(self):
        """Test request without time_range doesn't add recency filter"""
        query = 'test query'
        params = defaultdict(dict)

        result_params = perplexity.request(query, params)

        self.assertNotIn('search_recency_filter', result_params['json'])

    def test_request_preserves_existing_headers(self):
        """Test that request preserves existing headers"""
        query = 'test query'
        params = defaultdict(dict)
        params['headers'] = {'Existing-Header': 'value'}

        result_params = perplexity.request(query, params)

        self.assertEqual(result_params['headers']['Existing-Header'], 'value')
        self.assertIn('Authorization', result_params['headers'])

    # ==================== response() tests ====================

    def test_response_with_answer_and_citations(self):
        """Test response parsing with AI answer and citations"""
        json_data = {
            "id": "test-id",
            "model": "sonar",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "This is the AI-generated answer to your query."
                    },
                    "finish_reason": "stop"
                }
            ],
            "citations": [
                "https://example.com/source1",
                "https://example.com/source2"
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        # Should have 1 answer + 2 citations = 3 results
        self.assertEqual(len(results), 3)

        # First result should be the Answer
        answer_result = results[0]
        self.assertEqual(answer_result.answer, 'This is the AI-generated answer to your query.')

        # Next results should be citations
        self.assertEqual(results[1].title, 'Source 1')
        self.assertEqual(results[1].url, 'https://example.com/source1')
        self.assertEqual(results[2].title, 'Source 2')
        self.assertEqual(results[2].url, 'https://example.com/source2')

    def test_response_with_search_results(self):
        """Test response parsing with search_results array"""
        json_data = {
            "choices": [
                {
                    "message": {
                        "content": "Answer content"
                    }
                }
            ],
            "search_results": [
                {
                    "title": "Search Result 1",
                    "url": "https://example.com/result1",
                    "snippet": "Snippet for result 1"
                },
                {
                    "title": "Search Result 2",
                    "url": "https://example.com/result2",
                    "snippet": "Snippet for result 2"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        # Should have 1 answer + 2 search results = 3 results
        self.assertEqual(len(results), 3)

        # Check search results
        self.assertEqual(results[1].title, 'Search Result 1')
        self.assertEqual(results[1].url, 'https://example.com/result1')
        self.assertEqual(results[1].content, 'Snippet for result 1')

    def test_response_answer_only(self):
        """Test response with only AI answer (no citations)"""
        json_data = {
            "choices": [
                {
                    "message": {
                        "content": "Just an answer without citations."
                    }
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].answer, 'Just an answer without citations.')

    def test_response_empty_choices(self):
        """Test response with empty choices array"""
        json_data = {"choices": []}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        self.assertEqual(len(results), 0)

    def test_response_missing_choices(self):
        """Test response with missing choices key"""
        json_data = {}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        self.assertEqual(len(results), 0)

    def test_response_empty_answer_content(self):
        """Test response with empty answer content"""
        json_data = {
            "choices": [
                {
                    "message": {
                        "content": ""
                    }
                }
            ],
            "citations": ["https://example.com/source1"]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        # Should only have citation, no empty answer
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Source 1')

    def test_response_missing_message_content(self):
        """Test response with missing message content"""
        json_data = {
            "choices": [
                {
                    "message": {}
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        self.assertEqual(len(results), 0)

    def test_response_missing_message(self):
        """Test response with missing message in choice"""
        json_data = {
            "choices": [
                {
                    "index": 0
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        self.assertEqual(len(results), 0)

    def test_response_error_string(self):
        """Test response raises exception on error (string)"""
        json_data = {"error": "API rate limit exceeded"}

        response = mock.Mock(status_code=429)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            perplexity.response(response)
        self.assertIn('API rate limit exceeded', str(context.exception))

    def test_response_error_dict_with_message(self):
        """Test response raises exception on error (dict with message)"""
        json_data = {"error": {"message": "Invalid API key", "code": 401}}

        response = mock.Mock(status_code=401)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            perplexity.response(response)
        self.assertIn('Invalid API key', str(context.exception))

    def test_response_error_dict_without_message(self):
        """Test response raises exception on error (dict without message)"""
        json_data = {"error": {"code": 500}}

        response = mock.Mock(status_code=500)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            perplexity.response(response)
        self.assertIn('Unknown error', str(context.exception))

    def test_response_error_empty_dict(self):
        """Test response raises exception on error (empty dict)"""
        json_data = {"error": {}}

        response = mock.Mock(status_code=500)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            perplexity.response(response)
        self.assertIn('Unknown error', str(context.exception))

    def test_response_search_results_missing_fields(self):
        """Test response handles missing fields in search_results"""
        json_data = {
            "choices": [{"message": {"content": "Answer"}}],
            "search_results": [
                {
                    "url": "https://example.com/result1"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[1].title, '')
        self.assertEqual(results[1].content, '')

    def test_response_citations_and_search_results_combined(self):
        """Test response with both citations and search_results"""
        json_data = {
            "choices": [{"message": {"content": "Answer"}}],
            "citations": ["https://citation.com/1"],
            "search_results": [
                {
                    "title": "Search Result",
                    "url": "https://search.com/1",
                    "snippet": "Snippet"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = perplexity.response(response)

        # 1 answer + 1 citation + 1 search result = 3
        self.assertEqual(len(results), 3)
        self.assertEqual(results[0].answer, 'Answer')
        self.assertEqual(results[1].url, 'https://citation.com/1')
        self.assertEqual(results[2].url, 'https://search.com/1')
