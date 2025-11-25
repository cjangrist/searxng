# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import brave_search_api
from searx import logger

logger = logger.getChild('engines')


class TestBraveSearchAPIEngine(SearxTestCase):
    """Test Brave Search API engine"""

    def setUp(self):
        brave_search_api.logger = logger.getChild('test_brave_search_api')
        brave_search_api.api_key = 'test_api_key'
        brave_search_api.base_url = 'https://api.search.brave.com/res/v1/web/search'

    def test_setup_valid_key(self):
        """Test setup with valid API key"""
        settings = {'api_key': 'valid_key'}
        result = brave_search_api.setup(settings)
        self.assertTrue(result)
        self.assertEqual(brave_search_api.api_key, 'valid_key')

    def test_setup_empty_key(self):
        """Test setup with empty API key"""
        settings = {'api_key': ''}
        result = brave_search_api.setup(settings)
        self.assertFalse(result)

    def test_setup_unset_key(self):
        """Test setup with unset API key"""
        settings = {'api_key': 'unset'}
        result = brave_search_api.setup(settings)
        self.assertFalse(result)

    def test_setup_unknown_key(self):
        """Test setup with unknown API key"""
        settings = {'api_key': 'unknown'}
        result = brave_search_api.setup(settings)
        self.assertFalse(result)

    def test_setup_placeholder_key(self):
        """Test setup with placeholder API key"""
        settings = {'api_key': '...'}
        result = brave_search_api.setup(settings)
        self.assertFalse(result)

    def test_setup_missing_key(self):
        """Test setup with missing API key"""
        settings = {}
        result = brave_search_api.setup(settings)
        self.assertFalse(result)

    def test_request_basic(self):
        """Test basic request generation"""
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('url', result_params)
        self.assertIn('q=test+query', result_params['url'])
        self.assertIn('count=10', result_params['url'])
        self.assertIn('offset=0', result_params['url'])
        self.assertEqual(result_params['method'], 'GET')
        self.assertIn('headers', result_params)
        self.assertEqual(result_params['headers']['X-Subscription-Token'], 'test_api_key')
        self.assertEqual(result_params['headers']['Accept'], 'application/json')

    def test_request_pagination(self):
        """Test request with pagination"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 3
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('offset=20', result_params['url'])

    def test_request_time_range_day(self):
        """Test request with time range filter - day"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'day'
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('freshness=pd', result_params['url'])

    def test_request_time_range_week(self):
        """Test request with time range filter - week"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'week'
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('freshness=pw', result_params['url'])

    def test_request_time_range_month(self):
        """Test request with time range filter - month"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'month'
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('freshness=pm', result_params['url'])

    def test_request_time_range_year(self):
        """Test request with time range filter - year"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'year'
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('freshness=py', result_params['url'])

    def test_request_time_range_all(self):
        """Test request with time range filter - all"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'all'
        
        result_params = brave_search_api.request(query, params)
        
        self.assertNotIn('freshness', result_params['url'])

    def test_request_safesearch_enabled(self):
        """Test request with safesearch enabled"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['safesearch'] = 2
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('safesearch=strict', result_params['url'])

    def test_request_safesearch_disabled(self):
        """Test request with safesearch disabled"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['safesearch'] = 0
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('safesearch=off', result_params['url'])

    def test_request_language(self):
        """Test request with language parameter"""
        query = 'test'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['language'] = 'en'
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('search_lang=en', result_params['url'])

    def test_response_empty(self):
        """Test response with empty results"""
        response = mock.Mock(status_code=200)
        response.json.return_value = {"web": {"results": []}}
        results = brave_search_api.response(response)
        
        self.assertEqual(len(results), 0)

    def test_response_valid(self):
        """Test response with valid results"""
        json_data = {
            "web": {
                "results": [
                    {
                        "title": "Test Title 1",
                        "url": "https://example.com/1",
                        "description": "Test description 1"
                    },
                    {
                        "title": "Test Title 2",
                        "url": "https://example.com/2",
                        "description": "Test description 2"
                    }
                ]
            }
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = brave_search_api.response(response)
        
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, 'Test Title 1')
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, 'Test description 1')
        self.assertEqual(results[1].title, 'Test Title 2')
        self.assertEqual(results[1].url, 'https://example.com/2')
        self.assertEqual(results[1].content, 'Test description 2')

    def test_response_missing_fields(self):
        """Test response with missing optional fields"""
        json_data = {
            "web": {
                "results": [
                    {
                        "url": "https://example.com/1"
                    }
                ]
            }
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = brave_search_api.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, '')
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, '')

    def test_response_error(self):
        """Test response with error"""
        json_data = {
            "error": {
                "message": "Invalid API key"
            }
        }
        
        response = mock.Mock(status_code=401)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            brave_search_api.response(response)
        
        self.assertIn('Invalid API key', str(context.exception))

    def test_response_no_web_results(self):
        """Test response without web results section"""
        json_data = {"query": {"original": "test"}}
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = brave_search_api.response(response)
        
        self.assertEqual(len(results), 0)

    def test_request_all_parameters(self):
        """Test request with all parameters combined"""
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 2
        params['time_range'] = 'week'
        params['safesearch'] = 1
        params['language'] = 'fr'
        
        result_params = brave_search_api.request(query, params)
        
        self.assertIn('q=test+query', result_params['url'])
        self.assertIn('offset=10', result_params['url'])
        self.assertIn('freshness=pw', result_params['url'])
        self.assertIn('safesearch=strict', result_params['url'])
        self.assertIn('search_lang=fr', result_params['url'])
        self.assertEqual(result_params['method'], 'GET')
        self.assertEqual(result_params['headers']['X-Subscription-Token'], 'test_api_key')