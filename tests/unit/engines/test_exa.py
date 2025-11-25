# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from datetime import datetime
from unittest import mock
from tests import SearxTestCase
from searx.engines import exa
from searx import logger

logger = logger.getChild('engines')


class TestExaEngine(SearxTestCase):
    """Test Exa engine"""

    def setUp(self):
        exa.logger = logger.getChild('test_exa')
        exa.api_key = 'test_api_key'
        exa.base_url = 'https://api.exa.ai/search'

    def test_setup_valid_key(self):
        settings = {'api_key': 'valid_key'}
        result = exa.setup(settings)
        self.assertTrue(result)
        self.assertEqual(exa.api_key, 'valid_key')

    def test_setup_empty_key(self):
        settings = {'api_key': ''}
        result = exa.setup(settings)
        self.assertFalse(result)

    def test_setup_invalid_key(self):
        settings = {'api_key': 'unset'}
        result = exa.setup(settings)
        self.assertFalse(result)

    def test_request_basic(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        result_params = exa.request(query, params)
        
        self.assertEqual(result_params['url'], 'https://api.exa.ai/search')
        self.assertEqual(result_params['method'], 'POST')
        self.assertEqual(result_params['headers']['x-api-key'], 'test_api_key')
        self.assertEqual(result_params['json']['query'], 'test query')
        self.assertEqual(result_params['json']['numResults'], 10)
        self.assertEqual(result_params['json']['start'], 0)
        self.assertFalse(result_params['json']['moderation'])

    def test_request_safesearch(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['safesearch'] = 1
        
        result_params = exa.request(query, params)
        self.assertTrue(result_params['json']['moderation'])

    def test_request_time_range_day(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'day'
        
        result_params = exa.request(query, params)
        self.assertIn('startPublishedDate', result_params['json'])

    def test_request_time_range_week(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'week'
        
        result_params = exa.request(query, params)
        self.assertIn('startPublishedDate', result_params['json'])

    def test_request_time_range_month(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'month'
        
        result_params = exa.request(query, params)
        self.assertIn('startPublishedDate', result_params['json'])

    def test_request_time_range_year(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'year'
        
        result_params = exa.request(query, params)
        self.assertIn('startPublishedDate', result_params['json'])

    @mock.patch('searx.engines.exa.datetime')
    def test_request_time_range_exception(self, mock_datetime):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'day'
        
        mock_datetime.now.side_effect = Exception("Date error")
        
        result_params = exa.request(query, params)
        # Should not crash, just log warning and proceed
        self.assertNotIn('startPublishedDate', result_params['json'])

    def test_response_valid(self):
        json_data = {
            "results": [
                {
                    "title": "Title 1",
                    "url": "https://example.com/1",
                    "text": "Content 1"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = exa.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Title 1')
        self.assertEqual(results[0].url, 'https://example.com/1')
        self.assertEqual(results[0].content, 'Content 1')

    def test_response_no_results(self):
        json_data = {}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = exa.response(response)
        self.assertEqual(len(results), 0)

    def test_response_error_dict(self):
        json_data = {"error": {"message": "API Error"}}
        response = mock.Mock(status_code=400)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            exa.response(response)
        self.assertIn('API Error', str(context.exception))

    def test_response_error_string(self):
        json_data = {"error": "API Error String"}
        response = mock.Mock(status_code=400)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            exa.response(response)
        self.assertIn('API Error String', str(context.exception))