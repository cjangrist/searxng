# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import firecrawl
from searx import logger

logger = logger.getChild('engines')


class TestFirecrawlEngine(SearxTestCase):
    """Test Firecrawl engine"""

    def setUp(self):
        firecrawl.logger = logger.getChild('test_firecrawl')
        firecrawl.api_key = 'test_api_key'
        firecrawl.base_url = 'https://api.firecrawl.dev/v2/search'

    def test_setup_valid_key(self):
        settings = {'api_key': 'valid_key'}
        result = firecrawl.setup(settings)
        self.assertTrue(result)
        self.assertEqual(firecrawl.api_key, 'valid_key')

    def test_setup_invalid_key(self):
        settings = {'api_key': 'unset'}
        result = firecrawl.setup(settings)
        self.assertFalse(result)

    def test_request_basic(self):
        query = 'test query'
        params = defaultdict(dict)
        
        result_params = firecrawl.request(query, params)
        self.assertEqual(result_params['url'], 'https://api.firecrawl.dev/v2/search')
        self.assertEqual(result_params['json']['query'], 'test query')
        self.assertEqual(result_params['headers']['Authorization'], 'Bearer test_api_key')

    def test_response_valid(self):
        json_data = {
            "success": True,
            "data": {
                "web": [
                    {
                        "title": "Title 1",
                        "url": "https://example.com/1",
                        "description": "Content 1"
                    }
                ]
            }
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = firecrawl.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Title 1')

    def test_response_error_string(self):
        json_data = {"success": False, "error": "API Error"}
        response = mock.Mock(status_code=400)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            firecrawl.response(response)
        self.assertIn('API Error', str(context.exception))

    def test_response_error_dict(self):
        json_data = {"success": False, "error": {"message": "API Error"}}
        response = mock.Mock(status_code=400)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            firecrawl.response(response)
        self.assertIn('API Error', str(context.exception))