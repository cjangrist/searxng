# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
import os
from tests import SearxTestCase
from searx.engines import linkup


class TestLinkupEngine(SearxTestCase):
    """Test Linkup Search API engine"""

    def setUp(self):
        linkup.api_key = 'test_api_key'
        linkup.linkup_depth = 'standard'
        linkup.linkup_output_type = 'sourcedAnswer'
        linkup.linkup_include_inline_citations = True
        linkup.linkup_max_results = 10

    def tearDown(self):
        if 'SEARXNG_LINKUP_API_KEY' in os.environ:
            del os.environ['SEARXNG_LINKUP_API_KEY']
        if 'SEARXNG_LINKUP_DEPTH' in os.environ:
            del os.environ['SEARXNG_LINKUP_DEPTH']
        if 'SEARXNG_LINKUP_OUTPUT_TYPE' in os.environ:
            del os.environ['SEARXNG_LINKUP_OUTPUT_TYPE']

    # ==================== setup() tests ====================

    def test_setup_valid_key_from_settings(self):
        """Test setup with valid API key from settings"""
        settings = {
            'api_key': 'valid_key',
            'linkup_depth': 'deep',
            'linkup_output_type': 'searchResults',
            'linkup_include_inline_citations': False,
            'linkup_max_results': 5
        }
        result = linkup.setup(settings)
        self.assertTrue(result)
        self.assertEqual(linkup.api_key, 'valid_key')
        self.assertEqual(linkup.linkup_depth, 'deep')
        self.assertEqual(linkup.linkup_output_type, 'searchResults')
        self.assertFalse(linkup.linkup_include_inline_citations)
        self.assertEqual(linkup.linkup_max_results, 5)

    def test_setup_valid_key_from_env(self):
        """Test setup with valid API key from environment variable"""
        os.environ['SEARXNG_LINKUP_API_KEY'] = 'env_api_key'
        settings = {}
        result = linkup.setup(settings)
        self.assertTrue(result)
        self.assertEqual(linkup.api_key, 'env_api_key')

    def test_setup_depth_from_env(self):
        """Test setup with depth from environment variable"""
        os.environ['SEARXNG_LINKUP_DEPTH'] = 'deep'
        settings = {'api_key': 'valid_key'}
        result = linkup.setup(settings)
        self.assertTrue(result)
        self.assertEqual(linkup.linkup_depth, 'deep')

    def test_setup_output_type_from_env(self):
        """Test setup with output type from environment variable"""
        os.environ['SEARXNG_LINKUP_OUTPUT_TYPE'] = 'searchResults'
        settings = {'api_key': 'valid_key'}
        result = linkup.setup(settings)
        self.assertTrue(result)
        self.assertEqual(linkup.linkup_output_type, 'searchResults')

    def test_setup_settings_takes_precedence_over_env(self):
        """Test that settings.yml values take precedence over env vars"""
        os.environ['SEARXNG_LINKUP_API_KEY'] = 'env_api_key'
        os.environ['SEARXNG_LINKUP_DEPTH'] = 'deep'
        settings = {'api_key': 'settings_key', 'linkup_depth': 'standard'}
        result = linkup.setup(settings)
        self.assertTrue(result)
        self.assertEqual(linkup.api_key, 'settings_key')
        self.assertEqual(linkup.linkup_depth, 'standard')

    def test_setup_invalid_key_none(self):
        """Test setup fails with None API key"""
        settings = {'api_key': None}
        result = linkup.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_empty(self):
        """Test setup fails with empty API key"""
        settings = {'api_key': ''}
        result = linkup.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_unset(self):
        """Test setup fails with 'unset' API key"""
        settings = {'api_key': 'unset'}
        result = linkup.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_unknown(self):
        """Test setup fails with 'unknown' API key"""
        settings = {'api_key': 'unknown'}
        result = linkup.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_ellipsis(self):
        """Test setup fails with '...' API key"""
        settings = {'api_key': '...'}
        result = linkup.setup(settings)
        self.assertFalse(result)

    def test_setup_default_values(self):
        """Test setup uses default values when not specified"""
        settings = {'api_key': 'valid_key'}
        linkup.setup(settings)
        self.assertEqual(linkup.linkup_depth, 'standard')
        self.assertEqual(linkup.linkup_output_type, 'sourcedAnswer')
        self.assertTrue(linkup.linkup_include_inline_citations)
        self.assertEqual(linkup.linkup_max_results, 10)

    # ==================== request() tests ====================

    def test_request_basic(self):
        """Test basic request construction"""
        query = 'test query'
        params = defaultdict(dict)

        result_params = linkup.request(query, params)

        self.assertEqual(result_params['url'], 'https://api.linkup.so/v1/search')
        self.assertEqual(result_params['method'], 'POST')
        self.assertEqual(result_params['json']['q'], 'test query')
        self.assertEqual(result_params['json']['depth'], 'standard')
        self.assertEqual(result_params['json']['outputType'], 'sourcedAnswer')
        self.assertTrue(result_params['json']['includeInlineCitations'])
        self.assertEqual(result_params['json']['maxResults'], 10)
        self.assertEqual(result_params['headers']['Authorization'], 'Bearer test_api_key')
        self.assertEqual(result_params['headers']['Content-Type'], 'application/json')

    def test_request_with_deep_depth(self):
        """Test request with deep search depth"""
        linkup.linkup_depth = 'deep'
        query = 'test query'
        params = defaultdict(dict)

        result_params = linkup.request(query, params)

        self.assertEqual(result_params['json']['depth'], 'deep')

    def test_request_with_search_results_output_type(self):
        """Test request with searchResults output type doesn't include citations param"""
        linkup.linkup_output_type = 'searchResults'
        query = 'test query'
        params = defaultdict(dict)

        result_params = linkup.request(query, params)

        self.assertEqual(result_params['json']['outputType'], 'searchResults')
        self.assertNotIn('includeInlineCitations', result_params['json'])

    def test_request_with_time_range_day(self):
        """Test request with time_range=day parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'day'

        result_params = linkup.request(query, params)

        self.assertIn('fromDate', result_params['json'])
        self.assertIn('toDate', result_params['json'])

    def test_request_with_time_range_week(self):
        """Test request with time_range=week parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'week'

        result_params = linkup.request(query, params)

        self.assertIn('fromDate', result_params['json'])
        self.assertIn('toDate', result_params['json'])

    def test_request_with_time_range_month(self):
        """Test request with time_range=month parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'month'

        result_params = linkup.request(query, params)

        self.assertIn('fromDate', result_params['json'])
        self.assertIn('toDate', result_params['json'])

    def test_request_with_time_range_year(self):
        """Test request with time_range=year parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'year'

        result_params = linkup.request(query, params)

        self.assertIn('fromDate', result_params['json'])
        self.assertIn('toDate', result_params['json'])

    def test_request_with_invalid_time_range(self):
        """Test request with invalid time_range is ignored"""
        query = 'test query'
        params = defaultdict(dict)
        params['time_range'] = 'invalid'

        result_params = linkup.request(query, params)

        self.assertNotIn('fromDate', result_params['json'])
        self.assertNotIn('toDate', result_params['json'])

    def test_request_without_time_range(self):
        """Test request without time_range doesn't add date filters"""
        query = 'test query'
        params = defaultdict(dict)

        result_params = linkup.request(query, params)

        self.assertNotIn('fromDate', result_params['json'])
        self.assertNotIn('toDate', result_params['json'])

    def test_request_preserves_existing_headers(self):
        """Test that request preserves existing headers"""
        query = 'test query'
        params = defaultdict(dict)
        params['headers'] = {'Existing-Header': 'value'}

        result_params = linkup.request(query, params)

        self.assertEqual(result_params['headers']['Existing-Header'], 'value')
        self.assertIn('Authorization', result_params['headers'])

    def test_request_with_custom_max_results(self):
        """Test request with custom max results"""
        linkup.linkup_max_results = 20
        query = 'test query'
        params = defaultdict(dict)

        result_params = linkup.request(query, params)

        self.assertEqual(result_params['json']['maxResults'], 20)

    # ==================== response() tests - sourcedAnswer ====================

    def test_response_sourced_answer_with_answer_and_sources(self):
        """Test response parsing with sourcedAnswer output type"""
        linkup.linkup_output_type = 'sourcedAnswer'
        json_data = {
            "answer": "Paris is the capital of France.",
            "sources": [
                {
                    "name": "Wikipedia - Paris",
                    "url": "https://en.wikipedia.org/wiki/Paris",
                    "snippet": "Paris is the capital and largest city of France."
                },
                {
                    "name": "France Info",
                    "url": "https://france.info/paris",
                    "snippet": "Information about Paris, the French capital."
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        # Should have 1 answer + 2 sources = 3 results
        self.assertEqual(len(results), 3)

        # First result should be the Answer
        answer_result = results[0]
        self.assertEqual(answer_result.answer, 'Paris is the capital of France.')

        # Next results should be sources
        self.assertEqual(results[1].title, 'Wikipedia - Paris')
        self.assertEqual(results[1].url, 'https://en.wikipedia.org/wiki/Paris')
        self.assertEqual(results[1].content, 'Paris is the capital and largest city of France.')
        self.assertEqual(results[2].title, 'France Info')

    def test_response_sourced_answer_only(self):
        """Test response with answer but no sources"""
        linkup.linkup_output_type = 'sourcedAnswer'
        json_data = {
            "answer": "The answer to your question.",
            "sources": []
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].answer, 'The answer to your question.')

    def test_response_sourced_answer_empty_answer(self):
        """Test response with empty answer"""
        linkup.linkup_output_type = 'sourcedAnswer'
        json_data = {
            "answer": "",
            "sources": [
                {
                    "name": "Source 1",
                    "url": "https://example.com/1",
                    "snippet": "Source snippet"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        # Should only have source, no empty answer
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Source 1')

    def test_response_sourced_answer_missing_source_fields(self):
        """Test response handles missing fields in sources"""
        linkup.linkup_output_type = 'sourcedAnswer'
        json_data = {
            "answer": "Answer",
            "sources": [
                {
                    "url": "https://example.com/1"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[1].title, '')
        self.assertEqual(results[1].content, '')

    # ==================== response() tests - searchResults ====================

    def test_response_search_results_text_only(self):
        """Test response parsing with searchResults output type"""
        linkup.linkup_output_type = 'searchResults'
        json_data = {
            "results": [
                {
                    "type": "text",
                    "name": "Result 1",
                    "url": "https://example.com/1",
                    "content": "Content 1"
                },
                {
                    "type": "text",
                    "name": "Result 2",
                    "url": "https://example.com/2",
                    "content": "Content 2"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, 'Result 1')
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, 'Content 1')

    def test_response_search_results_skips_images(self):
        """Test response skips image results"""
        linkup.linkup_output_type = 'searchResults'
        json_data = {
            "results": [
                {
                    "type": "text",
                    "name": "Text Result",
                    "url": "https://example.com/text",
                    "content": "Text content"
                },
                {
                    "type": "image",
                    "name": "Image Result",
                    "url": "https://example.com/image.jpg",
                    "content": "Image content"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        # Should only have 1 text result
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Text Result')

    def test_response_search_results_empty(self):
        """Test response with empty results"""
        linkup.linkup_output_type = 'searchResults'
        json_data = {"results": []}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        self.assertEqual(len(results), 0)

    def test_response_search_results_missing_fields(self):
        """Test response handles missing fields in results"""
        linkup.linkup_output_type = 'searchResults'
        json_data = {
            "results": [
                {
                    "type": "text",
                    "url": "https://example.com/1"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, '')
        self.assertEqual(results[0].content, '')

    # ==================== response() tests - errors ====================

    def test_response_error_string(self):
        """Test response raises exception on error (string)"""
        json_data = {"error": "API rate limit exceeded"}

        response = mock.Mock(status_code=429)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            linkup.response(response)
        self.assertIn('API rate limit exceeded', str(context.exception))

    def test_response_error_dict_with_message(self):
        """Test response raises exception on error (dict with message)"""
        json_data = {"error": {"message": "Invalid API key", "code": 401}}

        response = mock.Mock(status_code=401)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            linkup.response(response)
        self.assertIn('Invalid API key', str(context.exception))

    def test_response_error_dict_without_message(self):
        """Test response raises exception on error (dict without message)"""
        json_data = {"error": {"code": 500}}

        response = mock.Mock(status_code=500)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            linkup.response(response)
        # Should stringify the dict
        self.assertIn('code', str(context.exception))

    def test_response_missing_answer_key(self):
        """Test response handles missing answer key"""
        linkup.linkup_output_type = 'sourcedAnswer'
        json_data = {
            "sources": [
                {
                    "name": "Source 1",
                    "url": "https://example.com/1",
                    "snippet": "Snippet 1"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        # Should only have source
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Source 1')

    def test_response_missing_sources_key(self):
        """Test response handles missing sources key"""
        linkup.linkup_output_type = 'sourcedAnswer'
        json_data = {
            "answer": "Just an answer"
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        # Should only have answer
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].answer, 'Just an answer')

    def test_response_missing_results_key(self):
        """Test response handles missing results key"""
        linkup.linkup_output_type = 'searchResults'
        json_data = {}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = linkup.response(response)

        self.assertEqual(len(results), 0)
