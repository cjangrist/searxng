# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import serpapi
from searx.result_types import Answer

class TestSerpApiEngine(SearxTestCase):
    """Test SerpAPI engine"""

    def setUp(self):
        serpapi.api_key = 'test_api_key'
        serpapi.search_engine = 'google'

    def test_setup_valid_key(self):
        settings = {'api_key': 'valid_key'}
        result = serpapi.setup(settings)
        self.assertTrue(result)
        self.assertEqual(serpapi.api_key, 'valid_key')

    def test_setup_invalid_key(self):
        settings = {'api_key': 'unset'}
        result = serpapi.setup(settings)
        self.assertFalse(result)

    def test_setup_unsupported_engine(self):
        settings = {'api_key': 'valid_key', 'search_engine': 'invalid_engine'}
        with self.assertRaises(Exception) as context:
            serpapi.setup(settings)
        self.assertIn('Unsupported SerpAPI search engine', str(context.exception))

    def test_request_basic(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        result_params = serpapi.request(query, params)
        self.assertIn('q=test+query', result_params['url'])
        self.assertIn('api_key=test_api_key', result_params['url'])
        self.assertIn('start=0', result_params['url'])
        self.assertIn('num=10', result_params['url'])
        self.assertIn('safe=off', result_params['url'])

    def test_request_safesearch(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['safesearch'] = 1
        
        result_params = serpapi.request(query, params)
        self.assertIn('safe=active', result_params['url'])

    def test_request_time_range(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        params['time_range'] = 'day'
        
        result_params = serpapi.request(query, params)
        self.assertIn('tbs=qdr%3Ad', result_params['url'])

    def test_request_categories(self):
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        params['category'] = 'images'
        result_params = serpapi.request(query, params)
        self.assertIn('tbm=isch', result_params['url'])

        params['category'] = 'videos'
        result_params = serpapi.request(query, params)
        self.assertIn('tbm=vid', result_params['url'])

        params['category'] = 'news'
        result_params = serpapi.request(query, params)
        self.assertIn('tbm=nws', result_params['url'])

        params['category'] = 'maps'
        result_params = serpapi.request(query, params)
        self.assertIn('tbm=lcl', result_params['url'])

    def test_request_bing(self):
        serpapi.search_engine = 'bing'
        query = 'test query'
        params = defaultdict(dict)
        params['pageno'] = 1
        
        result_params = serpapi.request(query, params)
        self.assertIn('engine=bing', result_params['url'])
        # Bing supports pagination
        self.assertIn('start=0', result_params['url'])
        # Should not have tbs (google specific) even if time_range is set (though code checks search_engine == google for time_range)
        
        params['time_range'] = 'day'
        result_params = serpapi.request(query, params)
        self.assertNotIn('tbs', result_params['url'])

    def test_response_edge_cases(self):
        # Metadata success
        json_data = {
            "search_metadata": {"status": "Success"},
            "organic_results": [{"title": "T", "link": "L", "snippet": "S"}] # No thumbnail
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].thumbnail, '')

        # Answer box empty
        json_data = {"answer_box": {}}
        response.json.return_value = json_data
        results = serpapi.response(response)
        self.assertEqual(len(results), 0)

        # Knowledge graph empty
        json_data = {"knowledge_graph": {}}
        response.json.return_value = json_data
        results = serpapi.response(response)
        self.assertEqual(len(results), 0)

        # Local results partial fields
        json_data = {
            "local_results": {
                "places": [
                    {"title": "P", "link": "L", "address": "A"} # No rating, no reviews
                ]
            }
        }
        response.json.return_value = json_data
        results = serpapi.response(response)
        self.assertEqual(len(results), 1)
        self.assertIn("A", results[0].content)
        self.assertNotIn("Rating", results[0].content)

    def test_response_valid(self):
        json_data = {
            "organic_results": [
                {
                    "title": "Title 1",
                    "link": "https://example.com/1",
                    "snippet": "Content 1",
                    "thumbnail": "http://thumb.url"
                }
            ]
        }
        
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, 'Title 1')
        self.assertEqual(results[0].thumbnail, 'http://thumb.url')

    def test_response_answer_box(self):
        json_data = {
            "answer_box": {
                "answer": "The Answer"
            }
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        
        self.assertIsInstance(results[0], Answer)
        self.assertEqual(results[0].answer, 'The Answer')

    def test_response_answer_box_snippet(self):
        json_data = {
            "answer_box": {
                "snippet": "The Snippet"
            }
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        
        self.assertIsInstance(results[0], Answer)
        self.assertEqual(results[0].answer, 'The Snippet')

    def test_response_knowledge_graph(self):
        json_data = {
            "knowledge_graph": {
                "description": "The Knowledge"
            }
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        
        self.assertIsInstance(results[0], Answer)
        self.assertEqual(results[0].answer, 'The Knowledge')

    def test_response_images(self):
        json_data = {
            "images_results": [
                {
                    "title": "Image 1",
                    "link": "http://img.url",
                    "snippet": "Desc",
                    "thumbnail": "http://thumb.url"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, 'http://img.url')
        self.assertEqual(results[0].img_src, 'http://thumb.url')

    def test_response_videos(self):
        json_data = {
            "video_results": [
                {
                    "title": "Video 1",
                    "link": "http://vid.url",
                    "snippet": "Desc",
                    "thumbnail": "http://thumb.url"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, 'http://vid.url')
        self.assertEqual(results[0].thumbnail, 'http://thumb.url')

    def test_response_news(self):
        json_data = {
            "news_results": [
                {
                    "title": "News 1",
                    "link": "http://news.url",
                    "snippet": "Desc",
                    "thumbnail": "http://thumb.url"
                }
            ]
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, 'http://news.url')
        self.assertEqual(results[0].thumbnail, 'http://thumb.url')

    def test_response_local(self):
        json_data = {
            "local_results": {
                "places": [
                    {
                        "title": "Place 1",
                        "link": "http://place.url",
                        "address": "Address",
                        "rating": 4.5,
                        "reviews": 100
                    }
                ]
            }
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)
        
        self.assertEqual(len(results), 1)
        self.assertIn('Address', results[0].content)
        self.assertIn('Rating: 4.5', results[0].content)
        self.assertIn('(100 reviews)', results[0].content)

    def test_response_error(self):
        json_data = {"error": "API Error"}
        response = mock.Mock(status_code=400)
        response.json.return_value = json_data
        
        with self.assertRaises(Exception) as context:
            serpapi.response(response)
        self.assertIn('API Error', str(context.exception))

    def test_response_metadata_error(self):
        json_data = {
            "search_metadata": {
                "status": "Error",
                "error": "Metadata Error"
            }
        }
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            serpapi.response(response)
        self.assertIn('Metadata Error', str(context.exception))

    def test_fetch_ai_overview_no_token(self):
        """Test _fetch_ai_overview returns None when no page_token."""
        result = serpapi._fetch_ai_overview(None)
        self.assertIsNone(result)

    def test_fetch_ai_overview_no_api_key(self):
        """Test _fetch_ai_overview returns None when no api_key."""
        original_key = serpapi.api_key
        serpapi.api_key = None
        result = serpapi._fetch_ai_overview("some_token")
        serpapi.api_key = original_key
        self.assertIsNone(result)

    @mock.patch('searx.engines.serpapi.urllib.request.urlopen')
    def test_fetch_ai_overview_success(self, mock_urlopen):
        """Test _fetch_ai_overview with successful response."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)
        mock_response.read.return_value = b'{"ai_overview": {"text_blocks": []}}'
        mock_urlopen.return_value = mock_response

        result = serpapi._fetch_ai_overview("test_token")
        self.assertIsNotNone(result)
        self.assertIn('ai_overview', result)

    @mock.patch('searx.engines.serpapi.urllib.request.urlopen')
    def test_fetch_ai_overview_exception(self, mock_urlopen):
        """Test _fetch_ai_overview returns None on exception."""
        mock_urlopen.side_effect = Exception("Network error")
        result = serpapi._fetch_ai_overview("test_token")
        self.assertIsNone(result)

    def test_parse_ai_overview_text_paragraph(self):
        """Test parsing paragraph blocks."""
        text_blocks = [
            {"type": "paragraph", "snippet": "This is a paragraph."}
        ]
        result = serpapi._parse_ai_overview_text(text_blocks)
        self.assertEqual(result, "This is a paragraph.")

    def test_parse_ai_overview_text_list(self):
        """Test parsing list blocks."""
        text_blocks = [
            {"type": "list", "items": [
                {"snippet": "Item 1"},
                {"snippet": "Item 2"}
            ]}
        ]
        result = serpapi._parse_ai_overview_text(text_blocks)
        self.assertIn("• Item 1", result)
        self.assertIn("• Item 2", result)

    def test_parse_ai_overview_text_heading(self):
        """Test parsing heading blocks."""
        text_blocks = [
            {"type": "heading", "snippet": "My Heading"}
        ]
        result = serpapi._parse_ai_overview_text(text_blocks)
        self.assertIn("**My Heading**", result)

    def test_parse_ai_overview_text_expandable(self):
        """Test parsing expandable sections."""
        text_blocks = [
            {
                "type": "expandable_section",
                "title": "Expand Me",
                "text_blocks": [
                    {"type": "paragraph", "snippet": "Nested content"}
                ]
            }
        ]
        result = serpapi._parse_ai_overview_text(text_blocks)
        self.assertIn("Expand Me", result)
        self.assertIn("Nested content", result)

    def test_parse_ai_overview_text_empty(self):
        """Test parsing empty blocks."""
        result = serpapi._parse_ai_overview_text([])
        self.assertEqual(result, "")

    def test_parse_ai_overview_text_empty_snippets(self):
        """Test parsing blocks with empty snippets."""
        text_blocks = [
            {"type": "paragraph", "snippet": ""},
            {"type": "list", "items": [{"snippet": ""}]},
            {"type": "heading", "snippet": ""},
            {"type": "expandable_section", "title": ""}
        ]
        result = serpapi._parse_ai_overview_text(text_blocks)
        self.assertEqual(result, "")

    @mock.patch('searx.engines.serpapi._fetch_ai_overview')
    def test_response_with_ai_overview(self, mock_fetch):
        """Test response parsing with AI overview enabled."""
        mock_fetch.return_value = {
            "ai_overview": {
                "text_blocks": [{"type": "paragraph", "snippet": "AI generated text"}],
                "references": [
                    {"title": "Source 1", "link": "http://source1.com", "snippet": "Description 1"},
                    {"title": "Source 2", "link": "http://source2.com", "snippet": "Description 2"}
                ]
            }
        }

        json_data = {
            "ai_overview": {"page_token": "test_token"},
            "organic_results": []
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)

        # Should have 1 Answer (AI overview) + 2 references
        self.assertEqual(len(results), 3)
        self.assertIn("Google AI Overview", results[0].answer)
        self.assertIn("AI generated text", results[0].answer)

    @mock.patch('searx.engines.serpapi._fetch_ai_overview')
    def test_response_ai_overview_disabled(self, mock_fetch):
        """Test AI overview is skipped when fetch_ai_overview is False."""
        original_setting = serpapi.fetch_ai_overview
        serpapi.fetch_ai_overview = False

        json_data = {
            "ai_overview": {"page_token": "test_token"},
            "organic_results": [{"title": "T", "link": "L", "snippet": "S"}]
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)

        serpapi.fetch_ai_overview = original_setting

        mock_fetch.assert_not_called()
        self.assertEqual(len(results), 1)

    @mock.patch('searx.engines.serpapi._fetch_ai_overview')
    def test_response_ai_overview_no_text_blocks(self, mock_fetch):
        """Test response when AI overview has no text blocks."""
        mock_fetch.return_value = {
            "ai_overview": {
                "text_blocks": [],
                "references": []
            }
        }

        json_data = {
            "ai_overview": {"page_token": "test_token"},
            "organic_results": []
        }

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = serpapi.response(response)

        # Should have no results (empty text blocks)
        self.assertEqual(len(results), 0)