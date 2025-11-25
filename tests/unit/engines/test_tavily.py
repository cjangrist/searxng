# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import tavily
from searx import logger

logger = logger.getChild('engines')


class TestTavilyEngine(SearxTestCase):
    """Test Tavily engine"""

    def setUp(self):
        tavily.api_key = 'test_api_key'
        tavily.tavily_category = 'search'
        tavily.tavily_search_depth = 'advanced'
        tavily.tavily_max_results = 20
        tavily.tavily_include_raw_content = True

    def test_setup_valid_key(self):
        settings = {
            'api_key': 'valid_key',
            'tavily_category': 'search',
            'tavily_search_depth': 'basic',
            'tavily_max_results': 5,
            'tavily_include_raw_content': False
        }
        result = tavily.setup(settings)
        self.assertTrue(result)
        self.assertEqual(tavily.api_key, 'valid_key')
        self.assertEqual(tavily.tavily_category, 'search')
        self.assertEqual(tavily.tavily_search_depth, 'basic')
        self.assertEqual(tavily.tavily_max_results, 5)
        self.assertFalse(tavily.tavily_include_raw_content)

    def test_setup_invalid_key(self):
        settings = {'api_key': 'unset'}
        result = tavily.setup(settings)
        self.assertFalse(result)

    def test_request_search(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        result_params = tavily.request(query, params)
        self.assertEqual(result_params['url'], 'https://api.tavily.com/search')
        self.assertEqual(result_params['json']['query'], 'test query')
        self.assertTrue(result_params['json']['include_answer'])
        self.assertEqual(result_params['json']['search_depth'], 'advanced')

    def test_request_search_options(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'day'
        params['safesearch'] = 1
        
        result_params = tavily.request(query, params)
        self.assertEqual(result_params['json']['time_range'], 'day')
        self.assertTrue(result_params['json']['safesearch'])

    def test_request_search_safesearch_off(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['safesearch'] = 0
        
        result_params = tavily.request(query, params)
        self.assertFalse(result_params['json']['safesearch'])

    def test_request_extract(self):
        tavily.tavily_category = 'extract'
        query = 'http://example.com'
        params = defaultdict(dict)
        
        result_params = tavily.request(query, params)
        self.assertEqual(result_params['url'], 'https://api.tavily.com/extract')
        self.assertEqual(result_params['json']['urls'], ['http://example.com'])

    def test_request_crawl(self):
        tavily.tavily_category = 'crawl'
        query = 'http://example.com'
        params = defaultdict(dict)
        
        result_params = tavily.request(query, params)
        self.assertEqual(result_params['url'], 'https://api.tavily.com/crawl')
        self.assertEqual(result_params['json']['url'], 'http://example.com')

    def test_request_map(self):
        tavily.tavily_category = 'map'
        query = 'query'
        params = defaultdict(dict)
        
        result_params = tavily.request(query, params)
        self.assertEqual(result_params['url'], 'https://api.tavily.com/map')
        self.assertEqual(result_params['json']['url'], 'query')

    def test_response_search(self):
        tavily.tavily_category = 'search'
        json_data = {
            "answer": "Test answer",
            "results": [
                {
                    "title": "Title 1",
                    "url": "https://example.com/1",
                    "content": "Content 1",
                    "thumbnail": "https://example.com/img.jpg"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = tavily.response(response)
        
        self.assertEqual(len(results), 2) # Answer + 1 result
        self.assertEqual(results[0].answer, 'Test answer')
        self.assertEqual(results[1].title, 'Title 1')

    def test_response_search_no_answer(self):
        tavily.tavily_category = 'search'
        json_data = {
            "results": [
                {
                    "title": "Title 1",
                    "url": "https://example.com/1",
                    "content": "Content 1"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = tavily.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Title 1')

    def test_response_search_empty(self):
        tavily.tavily_category = 'search'
        json_data = {}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = tavily.response(response)
        
        self.assertEqual(len(results), 0)

    def test_response_extract(self):
        tavily.tavily_category = 'extract'
        json_data = {
            "results": [
                {
                    "url": "https://example.com/1",
                    "raw_content": "Extracted Content"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = tavily.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, 'Extracted Content')

    def test_response_crawl(self):
        tavily.tavily_category = 'crawl'
        json_data = {
            "results": [
                {
                    "url": "https://example.com/1",
                    "raw_content": "Crawled Content"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = tavily.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, 'Crawled Content')

    def test_response_map(self):
        tavily.tavily_category = 'map'
        json_data = {
            "results": [
                "https://example.com/1",
                "https://example.com/2"
            ]
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = tavily.response(response)
        
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[1].url, 'https://example.com/2')

    def test_response_error_dict(self):
        json_data = {"error": {"message": "API Error"}}
        response = mock.Mock(status_code=400)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            tavily.response(response)
        self.assertIn('API Error', str(context.exception))

    def test_response_error_string(self):
        json_data = {"error": "API Error String"}
        response = mock.Mock(status_code=400)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            tavily.response(response)
        self.assertIn('API Error String', str(context.exception))

    @mock.patch.dict('os.environ', {'TEST_BOOL_VAR': 'true'})
    def test_get_env_bool_true(self):
        result = tavily._get_env_bool('TEST_BOOL_VAR', False)
        self.assertTrue(result)

    @mock.patch.dict('os.environ', {'TEST_BOOL_VAR': 'false'})
    def test_get_env_bool_false(self):
        result = tavily._get_env_bool('TEST_BOOL_VAR', True)
        self.assertFalse(result)

    @mock.patch.dict('os.environ', {'TEST_BOOL_VAR': 'invalid'})
    def test_get_env_bool_default(self):
        result = tavily._get_env_bool('TEST_BOOL_VAR', True)
        self.assertTrue(result)

    @mock.patch.dict('os.environ', {'TEST_INT_VAR': '42'})
    def test_get_env_int_valid(self):
        result = tavily._get_env_int('TEST_INT_VAR', 10)
        self.assertEqual(result, 42)

    @mock.patch.dict('os.environ', {'TEST_INT_VAR': 'not_a_number'})
    def test_get_env_int_invalid(self):
        result = tavily._get_env_int('TEST_INT_VAR', 10)
        self.assertEqual(result, 10)

    @mock.patch.dict('os.environ', {}, clear=True)
    def test_get_env_int_missing(self):
        result = tavily._get_env_int('MISSING_VAR', 99)
        self.assertEqual(result, 99)