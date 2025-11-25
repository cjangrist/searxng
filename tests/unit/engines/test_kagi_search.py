# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import kagi_search
from searx import logger

logger = logger.getChild('engines')


class TestKagiSearchEngine(SearxTestCase):
    """Test Kagi Search API engine"""

    def setUp(self):
        kagi_search.logger = logger.getChild('test_kagi_search')
        kagi_search.api_key = 'test_api_key'
        kagi_search.base_url = 'https://kagi.com/api/v0/search'

    def test_setup_valid_key(self):
        """Test setup with valid API key"""
        settings = {'api_key': 'valid_key'}
        result = kagi_search.setup(settings)
        self.assertTrue(result)
        self.assertEqual(kagi_search.api_key, 'valid_key')

    def test_setup_empty_key(self):
        """Test setup with empty API key"""
        settings = {'api_key': ''}
        result = kagi_search.setup(settings)
        self.assertFalse(result)

    def test_setup_unset_key(self):
        """Test setup with unset API key"""
        settings = {'api_key': 'unset'}
        result = kagi_search.setup(settings)
        self.assertFalse(result)

    def test_setup_unknown_key(self):
        """Test setup with unknown API key"""
        settings = {'api_key': 'unknown'}
        result = kagi_search.setup(settings)
        self.assertFalse(result)

    def test_setup_placeholder_key(self):
        """Test setup with placeholder API key"""
        settings = {'api_key': '...'}
        result = kagi_search.setup(settings)
        self.assertFalse(result)

    def test_setup_missing_key(self):
        """Test setup with missing API key"""
        settings = {}
        result = kagi_search.setup(settings)
        self.assertFalse(result)

    def test_request_basic(self):
        """Test basic request generation"""
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        result_params = kagi_search.request(query, params)
        
        self.assertIn('url', result_params)
        self.assertIn('q=test+query', result_params['url'])
        self.assertEqual(result_params['method'], 'GET')
        self.assertIn('headers', result_params)
        self.assertEqual(result_params['headers']['Authorization'], 'Bot test_api_key')
        self.assertEqual(result_params['headers']['Accept'], 'application/json')

    def test_response_empty(self):
        """Test response with empty results"""
        response = mock.Mock(status_code=200)
        response.json.return_value = {"data": []}
        results = kagi_search.response(response)
        
        self.assertEqual(len(results), 0)

    def test_response_valid(self):
        """Test response with valid results"""
        json_data = {
            "meta": {
                "id": "test-id",
                "node": "us-east",
                "ms": 500
            },
            "data": [
                {
                    "t": 0,
                    "url": "https://example.com/1",
                    "title": "Test Title 1",
                    "snippet": "Test snippet 1",
                    "published": "2023-01-01T00:00:00Z"
                },
                {
                    "t": 0,
                    "url": "https://example.com/2",
                    "title": "Test Title 2",
                    "snippet": "Test snippet 2"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = kagi_search.response(response)
        
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, 'Test Title 1')
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, 'Test snippet 1')
        self.assertIsNotNone(results[0].publishedDate)
        self.assertEqual(results[1].title, 'Test Title 2')
        self.assertEqual(results[1].url, 'https://example.com/2')
        self.assertEqual(results[1].content, 'Test snippet 2')
        self.assertIsNone(results[1].publishedDate)

    def test_response_missing_fields(self):
        """Test response with missing optional fields"""
        json_data = {
            "data": [
                {
                    "t": 0,
                    "url": "https://example.com/1"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = kagi_search.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, '')
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, '')

    def test_response_error(self):
        """Test response with error"""
        json_data = {
            "error": [
                {
                    "code": 100,
                    "msg": "No billing information"
                }
            ]
        }
        
        response = mock.Mock(status_code=402)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            kagi_search.response(response)
        
        self.assertIn('No billing information', str(context.exception))

    def test_response_type_1_ignored(self):
        """Test that type 1 results (related searches) are ignored"""
        json_data = {
            "data": [
                {
                    "t": 0,
                    "url": "https://example.com/1",
                    "title": "Test Title 1",
                    "snippet": "Test snippet 1"
                },
                {
                    "t": 1,
                    "list": ["related search 1", "related search 2"]
                },
                {
                    "t": 0,
                    "url": "https://example.com/2",
                    "title": "Test Title 2",
                    "snippet": "Test snippet 2"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = kagi_search.response(response)
        
        # Should only return the two type 0 results, not the type 1
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].title, 'Test Title 1')
        self.assertEqual(results[1].title, 'Test Title 2')

    def test_response_invalid_published_date(self):
        """Test response with invalid published date format"""
        json_data = {
            "data": [
                {
                    "t": 0,
                    "url": "https://example.com/1",
                    "title": "Test Title",
                    "snippet": "Test snippet",
                    "published": "invalid-date-format"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = kagi_search.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertIsNone(results[0].publishedDate)

    def test_response_no_data(self):
        """Test response without data section"""
        json_data = {"meta": {"id": "test"}}
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = kagi_search.response(response)
        
        self.assertEqual(len(results), 0)

    def test_response_empty_error_list(self):
        """Test response with empty error list"""
        json_data = {"error": [], "data": []}
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = kagi_search.response(response)
        
        self.assertEqual(len(results), 0)

    def test_request_url_encoding(self):
        """Test request with special characters in query"""
        query = 'test query with & and ='
        params = defaultdict(dict)
        params['pageno'] = 1
        
        result_params = kagi_search.request(query, params)
        
        self.assertIn('url', result_params)
        # URL encoding should handle special characters
        self.assertIn('q=test', result_params['url'])
        self.assertNotIn('&', result_params['url'].split('?')[1].split('=')[1])