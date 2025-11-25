# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import serper
from searx.result_types import Answer
from searx import logger

logger = logger.getChild('engines')

class TestSerperEngine(SearxTestCase):
    """Test Serper engine"""

    def setUp(self):
        serper.logger = logger.getChild('test_serper')
        serper.api_key = 'test_api_key'

    def test_setup_valid_key(self):
        settings = {'api_key': 'valid_key'}
        result = serper.setup(settings)
        self.assertTrue(result)
        self.assertEqual(serper.api_key, 'valid_key')

    def test_setup_invalid_key(self):
        settings = {'api_key': 'unset'}
        result = serper.setup(settings)
        self.assertFalse(result)

    def test_request_basic(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        result_params = serper.request(query, params)
        self.assertEqual(result_params['url'], 'https://google.serper.dev/search')
        self.assertEqual(result_params['json']['q'], 'test query')
        self.assertEqual(result_params['headers']['X-API-Key'], 'test_api_key')
        self.assertEqual(result_params['search_type'], 'web')

    def test_request_categories(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        params['category'] = 'images'
        result_params = serper.request(query, params)
        self.assertEqual(result_params['url'], 'https://google.serper.dev/images')
        self.assertEqual(result_params['search_type'], 'images')

        params['category'] = 'videos'
        result_params = serper.request(query, params)
        self.assertEqual(result_params['url'], 'https://google.serper.dev/videos')
        self.assertEqual(result_params['search_type'], 'videos')

        params['category'] = 'news'
        result_params = serper.request(query, params)
        self.assertEqual(result_params['url'], 'https://google.serper.dev/news')
        self.assertEqual(result_params['search_type'], 'news')

        params['category'] = 'maps'
        result_params = serper.request(query, params)
        self.assertEqual(result_params['url'], 'https://google.serper.dev/places')
        self.assertEqual(result_params['search_type'], 'maps')

        params['category'] = 'scholar'
        result_params = serper.request(query, params)
        self.assertEqual(result_params['url'], 'https://google.serper.dev/scholar')
        self.assertEqual(result_params['search_type'], 'scholar')

    def test_request_options(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 2
        params['safesearch'] = 1
        params['location'] = 'us'
        params['language'] = 'en'
        params['time_range'] = 'day'
        
        result_params = serper.request(query, params)
        self.assertEqual(result_params['json']['page'], 2)
        self.assertEqual(result_params['json']['safe'], 'active')
        self.assertEqual(result_params['json']['gl'], 'us')
        self.assertEqual(result_params['json']['hl'], 'en')
        self.assertEqual(result_params['json']['tbs'], 'qdr:d')

    def test_response_valid(self):
        json_data = {
            "organic": [
                {
                    "title": "Title 1",
                    "link": "https://example.com/1",
                    "snippet": "Content 1",
                    "date": "2023-01-01"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.url = "https://google.serper.dev/search"
        response.request.params = {'search_type': 'web'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Title 1')
        self.assertTrue(results[0].publishedDate)

    def test_response_organic_date_error(self):
        json_data = {
            "organic": [
                {
                    "title": "Title 1",
                    "link": "https://example.com/1",
                    "snippet": "Content 1",
                    "date": "Invalid Date"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.url = "https://google.serper.dev/search"
        response.request.params = {'search_type': 'web'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        # Date parsing should fail gracefully, no publishedDate
        self.assertIsNone(results[0].publishedDate)

    def test_response_knowledge_graph(self):
        json_data = {
            "knowledgeGraph": {
                "description": "The Knowledge"
            }
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'web'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertIsInstance(results[0], Answer)
        self.assertEqual(results[0].answer, 'The Knowledge')

    def test_response_answer_box(self):
        json_data = {
            "answerBox": {
                "answer": "The Answer"
            }
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'web'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertIsInstance(results[0], Answer)
        self.assertEqual(results[0].answer, 'The Answer')

    def test_response_answer_box_snippet(self):
        json_data = {
            "answerBox": {
                "snippet": "The Snippet"
            }
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'web'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertIsInstance(results[0], Answer)
        self.assertEqual(results[0].answer, 'The Snippet')

    def test_response_images(self):
        json_data = {
            "images": [
                {
                    "title": "Image 1",
                    "link": "https://example.com/img1.jpg",
                    "source": "Source 1",
                    "imageUrl": "https://example.com/img1_src.jpg",
                    "thumbnailUrl": "https://example.com/thumb1.jpg"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'images'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, "https://example.com/img1.jpg")
        self.assertEqual(results[0].img_src, "https://example.com/img1_src.jpg")

    def test_response_videos(self):
        json_data = {
            "videos": [
                {
                    "title": "Video 1",
                    "link": "https://example.com/vid1",
                    "snippet": "Snippet 1",
                    "imageUrl": "https://example.com/thumb.jpg"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'videos'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, "https://example.com/vid1")
        self.assertEqual(results[0].thumbnail, "https://example.com/thumb.jpg")

    def test_response_news(self):
        json_data = {
            "news": [
                {
                    "title": "News 1",
                    "link": "https://example.com/news1",
                    "snippet": "Snippet 1",
                    "date": "2023-01-01",
                    "source": "CNN"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'news'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, "https://example.com/news1")
        self.assertIn("Source: CNN", results[0].metadata)
        self.assertTrue(results[0].publishedDate)

    def test_response_news_date_error(self):
        json_data = {
            "news": [
                {
                    "title": "News 1",
                    "link": "https://example.com/news1",
                    "snippet": "Snippet 1",
                    "date": "Invalid Date",
                    "source": "CNN"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'news'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertIsNone(results[0].publishedDate)

    def test_response_maps(self):
        json_data = {
            "places": [
                {
                    "title": "Place 1",
                    "link": "https://maps.google.com/place1",
                    "address": "123 Main St",
                    "rating": 4.5,
                    "ratingCount": 100,
                    "type": "Restaurant"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'maps'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, "Place 1")
        self.assertIn("123 Main St", results[0].content)
        self.assertIn("Rating: 4.5 (100 reviews)", results[0].content)
        self.assertIn("Type: Restaurant", results[0].content)

    def test_response_maps_rating_only(self):
        json_data = {
            "places": [
                {
                    "title": "Place 1",
                    "link": "https://maps.google.com/place1",
                    "rating": 4.5
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'maps'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertIn("Rating: 4.5", results[0].content)
        self.assertNotIn("reviews", results[0].content)

    def test_response_scholar(self):
        json_data = {
            "organic": [
                {
                    "title": "Paper 1",
                    "link": "https://example.com/paper1",
                    "snippet": "Abstract 1",
                    "publicationInfo": "Journal of Science",
                    "citedBy": 50
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.request.params = {'search_type': 'scholar'}
        response.json.return_value = json_data
        results = serper.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, "Paper 1")
        self.assertIn("Journal of Science", results[0].content)
        self.assertIn("Cited by: 50", results[0].content)

    def test_response_fallback_search_type(self):
        # Test fallback when params are missing from request object
        json_data = {"organic": []}
        response = mock.Mock(status_code=200)
        del response.request.params 
        
        urls_types = [
            ('https://google.serper.dev/search', 'web'),
            ('https://google.serper.dev/images', 'images'),
            ('https://google.serper.dev/videos', 'videos'),
            ('https://google.serper.dev/news', 'news'),
            ('https://google.serper.dev/places', 'maps'),
            ('https://google.serper.dev/scholar', 'scholar'),
            ('https://google.serper.dev/unknown', 'web'),
        ]

        for url, _ in urls_types:
            response.url = url
            response.json.return_value = {} # Empty dict to avoid KeyError in specific parsers
            # We just want to ensure it runs through the detection logic without error
            # For specific types, we might need minimal data to avoid crashes if the parser runs
            if 'images' in url:
                response.json.return_value = {'images': []}
            elif 'videos' in url:
                response.json.return_value = {'videos': []}
            elif 'news' in url:
                response.json.return_value = {'news': []}
            elif 'places' in url:
                response.json.return_value = {'places': []}
            elif 'scholar' in url:
                response.json.return_value = {'organic': []}
            
            serper.response(response)

    def test_response_error(self):
        json_data = {"error": "API Error"}
        response = mock.Mock(status_code=400)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            serper.response(response)
        self.assertIn('API Error', str(context.exception))

    def test_response_message_error(self):
        json_data = {"message": "Message Error"}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            serper.response(response)
        self.assertIn('Message Error', str(context.exception))
