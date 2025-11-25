# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
from tests import SearxTestCase
from searx.engines import context7


class TestContext7Engine(SearxTestCase):
    """Test Context7 official documentation search engine"""

    # ==================== extract_library_name() tests ====================

    def test_extract_library_name_simple(self):
        """Test extraction of simple library name"""
        result = context7.extract_library_name("pandas groupby")
        self.assertEqual(result, "pandas")

    def test_extract_library_name_with_stopwords(self):
        """Test extraction skips stopwords"""
        result = context7.extract_library_name("how to use react hooks")
        self.assertEqual(result, "react")

    def test_extract_library_name_with_many_stopwords(self):
        """Test extraction with many stopwords before library"""
        result = context7.extract_library_name("what is the best way to use django")
        self.assertEqual(result, "django")

    def test_extract_library_name_single_word(self):
        """Test extraction with single word query"""
        result = context7.extract_library_name("tensorflow")
        self.assertEqual(result, "tensorflow")

    def test_extract_library_name_empty_string(self):
        """Test extraction with empty string"""
        result = context7.extract_library_name("")
        self.assertEqual(result, "")

    def test_extract_library_name_with_punctuation(self):
        """Test extraction removes punctuation"""
        result = context7.extract_library_name("next.js routing")
        self.assertEqual(result, "next.js")

    def test_extract_library_name_all_stopwords(self):
        """Test extraction when all words are stopwords returns first word"""
        result = context7.extract_library_name("how to is")
        self.assertEqual(result, "how")

    def test_extract_library_name_with_special_chars(self):
        """Test extraction handles special characters"""
        result = context7.extract_library_name("vue?? components")
        self.assertEqual(result, "vue")

    def test_extract_library_name_single_char_skipped(self):
        """Test that single character words are skipped"""
        result = context7.extract_library_name("a b c react hooks")
        self.assertEqual(result, "react")

    # ==================== request() tests ====================

    def test_request_basic(self):
        """Test basic request construction"""
        query = 'pandas groupby'
        params = defaultdict(dict)

        result_params = context7.request(query, params)

        self.assertIn('url', result_params)
        self.assertIn('api.github.com/search/repositories', result_params['url'])
        self.assertIn('q=pandas', result_params['url'])
        self.assertEqual(result_params['method'], 'GET')
        self.assertEqual(result_params['headers']['Accept'], 'application/vnd.github.v3+json')
        self.assertEqual(result_params['context7_library'], 'pandas')
        self.assertEqual(result_params['context7_topic'], 'groupby')

    def test_request_stores_original_query(self):
        """Test that original query is stored in params"""
        query = 'react hooks tutorial'
        params = defaultdict(dict)

        result_params = context7.request(query, params)

        self.assertEqual(result_params['context7_original_query'], 'react hooks tutorial')

    def test_request_extracts_topic(self):
        """Test that topic is extracted correctly"""
        query = 'django authentication best practices'
        params = defaultdict(dict)

        result_params = context7.request(query, params)

        self.assertEqual(result_params['context7_library'], 'django')
        self.assertEqual(result_params['context7_topic'], 'authentication best practices')

    def test_request_url_encodes_library(self):
        """Test that library name is URL encoded"""
        query = 'next.js routing'
        params = defaultdict(dict)

        result_params = context7.request(query, params)

        self.assertIn('q=next.js', result_params['url'])

    # ==================== response() tests ====================

    def test_response_no_items(self):
        """Test response with empty items"""
        json_data = {"items": []}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = context7.response(response)

        self.assertEqual(len(results), 0)

    def test_response_missing_full_name(self):
        """Test response when item has no full_name"""
        json_data = {"items": [{"name": "test"}]}

        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        results = context7.response(response)

        self.assertEqual(len(results), 0)

    def test_response_github_rate_limit(self):
        """Test response handles GitHub rate limit"""
        json_data = {"message": "API rate limit exceeded"}

        response = mock.Mock(status_code=403)
        response.json.return_value = json_data

        with self.assertRaises(Exception) as context:
            context7.response(response)
        self.assertIn('rate limit', str(context.exception))

    def test_response_invalid_json(self):
        """Test response handles invalid JSON"""
        response = mock.Mock(status_code=200)
        response.json.side_effect = Exception("JSON error")

        with self.assertRaises(Exception) as context:
            context7.response(response)
        self.assertIn('Invalid JSON', str(context.exception))

    @mock.patch('urllib.request.urlopen')
    def test_response_with_docs(self, mock_urlopen):
        """Test response parsing with valid docs response"""
        mock_docs_response = mock.MagicMock()
        mock_docs_response.__enter__ = mock.Mock(return_value=mock_docs_response)
        mock_docs_response.__exit__ = mock.Mock(return_value=False)
        mock_docs_response.read.return_value = b'''
### Getting Started
Source: https://example.com/docs/start
This is the getting started documentation for the library.
It contains useful information about setup.
----------
### API Reference
Source: https://example.com/docs/api
The API reference documentation provides detailed information.
'''
        mock_urlopen.return_value = mock_docs_response

        json_data = {"items": [{"full_name": "test/library"}]}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        response.search_params = {'context7_topic': 'getting started'}

        results = context7.response(response)

        self.assertGreater(len(results), 0)
        self.assertIn('[Docs]', results[0].title)

    @mock.patch('urllib.request.urlopen')
    def test_response_docs_404(self, mock_urlopen):
        """Test response handles 404 from Context7"""
        import urllib.error
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url='test', code=404, msg='Not Found', hdrs={}, fp=None
        )

        json_data = {"items": [{"full_name": "test/library"}]}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        response.search_params = {'context7_topic': ''}

        results = context7.response(response)

        self.assertEqual(len(results), 0)

    @mock.patch('urllib.request.urlopen')
    def test_response_docs_rate_limit(self, mock_urlopen):
        """Test response handles 429 rate limit from Context7"""
        import urllib.error
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url='test', code=429, msg='Rate Limited', hdrs={}, fp=None
        )

        json_data = {"items": [{"full_name": "test/library"}]}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        response.search_params = {'context7_topic': ''}

        with self.assertRaises(Exception) as context:
            context7.response(response)
        self.assertIn('rate limit', str(context.exception))

    @mock.patch('urllib.request.urlopen')
    def test_response_docs_other_error(self, mock_urlopen):
        """Test response handles other HTTP errors from Context7"""
        import urllib.error
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url='test', code=500, msg='Server Error', hdrs={}, fp=None
        )

        json_data = {"items": [{"full_name": "test/library"}]}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        response.search_params = {'context7_topic': ''}

        with self.assertRaises(Exception) as context:
            context7.response(response)
        self.assertIn('Context7 docs error', str(context.exception))

    @mock.patch('urllib.request.urlopen')
    def test_response_docs_fetch_exception(self, mock_urlopen):
        """Test response handles generic exception during docs fetch"""
        mock_urlopen.side_effect = Exception("Network error")

        json_data = {"items": [{"full_name": "test/library"}]}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        response.search_params = {'context7_topic': ''}

        with self.assertRaises(Exception) as context:
            context7.response(response)
        self.assertIn('Context7 docs fetch failed', str(context.exception))

    @mock.patch('urllib.request.urlopen')
    def test_response_no_title_in_section(self, mock_urlopen):
        """Test response skips sections without title"""
        mock_docs_response = mock.MagicMock()
        mock_docs_response.__enter__ = mock.Mock(return_value=mock_docs_response)
        mock_docs_response.__exit__ = mock.Mock(return_value=False)
        mock_docs_response.read.return_value = b'''
No title here
Just some content without proper formatting.
----------
### Valid Section
Source: https://example.com/valid
This section has a proper title.
'''
        mock_urlopen.return_value = mock_docs_response

        json_data = {"items": [{"full_name": "test/library"}]}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        response.search_params = {'context7_topic': ''}

        results = context7.response(response)

        # Only the valid section should be parsed
        self.assertEqual(len(results), 1)
        self.assertIn('Valid Section', results[0].title)

    @mock.patch('urllib.request.urlopen')
    def test_response_section_without_source_url(self, mock_urlopen):
        """Test response uses github URL when no source in section"""
        mock_docs_response = mock.MagicMock()
        mock_docs_response.__enter__ = mock.Mock(return_value=mock_docs_response)
        mock_docs_response.__exit__ = mock.Mock(return_value=False)
        mock_docs_response.read.return_value = b'''
### No Source Section
This section has no source URL.
But it should still be parsed.
'''
        mock_urlopen.return_value = mock_docs_response

        json_data = {"items": [{"full_name": "test/library"}]}
        response = mock.Mock(status_code=200)
        response.json.return_value = json_data
        response.search_params = {'context7_topic': ''}

        results = context7.response(response)

        self.assertEqual(len(results), 1)
        self.assertIn('github.com/test/library', results[0].url)

    # ==================== Metadata tests ====================

    def test_about_website(self):
        """Test engine website metadata"""
        self.assertEqual(context7.about["website"], "https://context7.com/")

    def test_about_no_api_key_required(self):
        """Test engine doesn't require API key"""
        self.assertFalse(context7.about["require_api_key"])

    def test_categories(self):
        """Test engine categories"""
        self.assertIn("general", context7.categories)
        self.assertIn("it", context7.categories)

    def test_paging_disabled(self):
        """Test paging is disabled"""
        self.assertFalse(context7.paging)

    def test_stopwords_defined(self):
        """Test stopwords are defined"""
        self.assertIn("how", context7.STOPWORDS)
        self.assertIn("tutorial", context7.STOPWORDS)
        self.assertIn("example", context7.STOPWORDS)
