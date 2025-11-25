# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
import os
from tests import SearxTestCase
from searx.engines import websearchapi


class TestWebSearchAPIEngine(SearxTestCase):
    """Test WebSearchAPI.ai engine"""

    def setUp(self):
        websearchapi.api_key = 'test_api_key'
        websearchapi.websearchapi_include_content = False
        websearchapi.websearchapi_max_results = 10

    def tearDown(self):
        if 'SEARXNG_WEBSEARCHAPI_API_KEY' in os.environ:
            del os.environ['SEARXNG_WEBSEARCHAPI_API_KEY']

    # ==================== setup() tests ====================

    def test_setup_valid_key_from_settings(self):
        """Test setup with valid API key from settings"""
        settings = {
            'api_key': 'valid_key',
            'websearchapi_include_content': True,
            'websearchapi_max_results': 5
        }
        result = websearchapi.setup(settings)
        self.assertTrue(result)
        self.assertEqual(websearchapi.api_key, 'valid_key')
        self.assertTrue(websearchapi.websearchapi_include_content)
        self.assertEqual(websearchapi.websearchapi_max_results, 5)

    def test_setup_valid_key_from_env(self):
        """Test setup with valid API key from environment variable"""
        os.environ['SEARXNG_WEBSEARCHAPI_API_KEY'] = 'env_api_key'
        settings = {}
        result = websearchapi.setup(settings)
        self.assertTrue(result)
        self.assertEqual(websearchapi.api_key, 'env_api_key')

    def test_setup_settings_key_takes_precedence_over_env(self):
        """Test that settings.yml API key takes precedence over env var"""
        os.environ['SEARXNG_WEBSEARCHAPI_API_KEY'] = 'env_api_key'
        settings = {'api_key': 'settings_key'}
        result = websearchapi.setup(settings)
        self.assertTrue(result)
        self.assertEqual(websearchapi.api_key, 'settings_key')

    def test_setup_invalid_key_none(self):
        """Test setup fails with None API key"""
        settings = {'api_key': None}
        result = websearchapi.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_empty(self):
        """Test setup fails with empty API key"""
        settings = {'api_key': ''}
        result = websearchapi.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_unset(self):
        """Test setup fails with 'unset' API key"""
        settings = {'api_key': 'unset'}
        result = websearchapi.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_unknown(self):
        """Test setup fails with 'unknown' API key"""
        settings = {'api_key': 'unknown'}
        result = websearchapi.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key_ellipsis(self):
        """Test setup fails with '...' API key"""
        settings = {'api_key': '...'}
        result = websearchapi.setup(settings)
        self.assertFalse(result)

    def test_setup_default_values(self):
        """Test setup uses default values when not specified"""
        settings = {'api_key': 'valid_key'}
        websearchapi.setup(settings)
        self.assertFalse(websearchapi.websearchapi_include_content)
        self.assertEqual(websearchapi.websearchapi_max_results, 10)

    # ==================== request() tests ====================

    def test_request_basic(self):
        """Test basic request construction"""
        query = 'test query'
        params = defaultdict(dict)

        result_params = websearchapi.request(query, params)

        self.assertEqual(result_params['url'], 'https://api.websearchapi.ai/ai-search')
        self.assertEqual(result_params['method'], 'POST')
        self.assertEqual(result_params['json']['query'], 'test query')
        self.assertEqual(result_params['json']['maxResults'], 10)
        self.assertFalse(result_params['json']['includeContent'])
        self.assertEqual(result_params['headers']['Authorization'], 'Bearer test_api_key')
        self.assertEqual(result_params['headers']['Content-Type'], 'application/json')

    def test_request_with_include_content(self):
        """Test request with includeContent enabled"""
        websearchapi.websearchapi_include_content = True
        query = 'test query'
        params = defaultdict(dict)

        result_params = websearchapi.request(query, params)

        self.assertTrue(result_params['json']['includeContent'])

    def test_request_with_custom_max_results(self):
        """Test request with custom max results"""
        websearchapi.websearchapi_max_results = 20
        query = 'test query'
        params = defaultdict(dict)

        result_params = websearchapi.request(query, params)

        self.assertEqual(result_params['json']['maxResults'], 20)

    def test_request_with_language(self):
        """Test request with language parameter"""
        query = 'test query'
        params = defaultdict(dict)
        params['language'] = 'en'

        result_params = websearchapi.request(query, params)

        self.assertEqual(result_params['json']['language'], 'en')

    def test_request_with_language_locale(self):
        """Test request with language-locale format (e.g., en-US)"""
        query = 'test query'
        params = defaultdict(dict)
        params['language'] = 'en-US'

        result_params = websearchapi.request(query, params)

        self.assertEqual(result_params['json']['language'], 'en')

    def test_request_with_language_all(self):
        """Test request with 'all' language doesn't add language param"""
        query = 'test query'
        params = defaultdict(dict)
        params['language'] = 'all'

        result_params = websearchapi.request(query, params)

        self.assertNotIn('language', result_params['json'])

    def test_request_without_language(self):
        """Test request without language doesn't add language param"""
        query = 'test query'
        params = defaultdict(dict)

        result_params = websearchapi.request(query, params)

        self.assertNotIn('language', result_params['json'])

    def test_request_preserves_existing_headers(self):
        """Test that request preserves existing headers"""
        query = 'test query'
        params = defaultdict(dict)
        params['headers'] = {'Existing-Header': 'value'}

        result_params = websearchapi.request(query, params)

        self.assertEqual(result_params['headers']['Existing-Header'], 'value')
        self.assertIn('Authorization', result_params['headers'])

    # ==================== response() tests ====================

    def test_response_with_results(self):
        """Test response parsing with organic results"""
        json_data = {
            "searchParameters": {"query": "test"},
            "organic": [
                {
                    "title": "Title 1",
                    "url": "https://example.com/1",
                    "description": "Description 1",
                    "position": 1
                },
                {
                    "title": "Title 2",
                    "url": "https://example.com/2",
                    "description": "Description 2",
                    "position": 2
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = websearchapi.response(response)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, 'Title 1')
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, 'Description 1')
        self.assertEqual(results[1].title, 'Title 2')

    def test_response_with_full_content(self):
        """Test response uses full content when include_content is enabled"""
        websearchapi.websearchapi_include_content = True
        json_data = {
            "organic": [
                {
                    "title": "Title 1",
                    "url": "https://example.com/1",
                    "description": "Short description",
                    "content": "Full page content that is much longer"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = websearchapi.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].content, 'Full page content that is much longer')

    def test_response_without_full_content(self):
        """Test response uses description when include_content is disabled"""
        websearchapi.websearchapi_include_content = False
        json_data = {
            "organic": [
                {
                    "title": "Title 1",
                    "url": "https://example.com/1",
                    "description": "Short description",
                    "content": "Full page content"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = websearchapi.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].content, 'Short description')

    def test_response_empty_results(self):
        """Test response with empty organic results"""
        json_data = {"organic": []}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = websearchapi.response(response)

        self.assertEqual(len(results), 0)

    def test_response_missing_organic_key(self):
        """Test response with missing organic key"""
        json_data = {"searchParameters": {"query": "test"}}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = websearchapi.response(response)

        self.assertEqual(len(results), 0)

    def test_response_missing_fields(self):
        """Test response handles missing fields in results"""
        json_data = {
            "organic": [
                {
                    "url": "https://example.com/1"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = websearchapi.response(response)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, '')
        self.assertEqual(results[0].content, '')

    def test_response_error_string(self):
        """Test response raises exception on error (string)"""
        json_data = {"error": "API rate limit exceeded"}

        response = mock.Mock(status_code=429)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            websearchapi.response(response)
        self.assertIn('API rate limit exceeded', str(context.exception))

    def test_response_error_dict(self):
        """Test response raises exception on error (dict)"""
        json_data = {"error": {"message": "Invalid API key", "code": 401}}

        response = mock.Mock(status_code=401)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            websearchapi.response(response)
        self.assertIn("{'message': 'Invalid API key', 'code': 401}", str(context.exception))

    def test_response_include_content_no_content_field(self):
        """Test response falls back to description when content field missing"""
        websearchapi.websearchapi_include_content = True
        json_data = {
            "organic": [
                {
                    "title": "Title 1",
                    "url": "https://example.com/1",
                    "description": "Description only"
                }
            ]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = websearchapi.response(response)

        self.assertEqual(results[0].content, 'Description only')
