# SPDX-License-Identifier: AGPL-3.0-or-later
# pylint: disable=missing-module-docstring

from collections import defaultdict
from unittest import mock
import threading
import json
from queue import Queue
from tests import SearxTestCase
from searx.engines import deepwiki


class TestDeepwikiDetectRepo(SearxTestCase):
    """Test repo detection from query."""

    def test_detect_repo_langchain(self):
        result = deepwiki._detect_repo("langchain authentication")
        self.assertEqual(result, "langchain-ai/langchain")

    def test_detect_repo_react(self):
        result = deepwiki._detect_repo("react hooks tutorial")
        self.assertEqual(result, "facebook/react")

    def test_detect_repo_kubernetes(self):
        result = deepwiki._detect_repo("kubernetes pod scheduling")
        self.assertEqual(result, "kubernetes/kubernetes")

    def test_detect_repo_k8s_alias(self):
        result = deepwiki._detect_repo("k8s deployment")
        self.assertEqual(result, "kubernetes/kubernetes")

    def test_detect_repo_fastapi(self):
        result = deepwiki._detect_repo("fastapi dependency injection")
        self.assertEqual(result, "fastapi/fastapi")

    def test_detect_repo_tensorflow(self):
        result = deepwiki._detect_repo("tensorflow custom layer")
        self.assertEqual(result, "tensorflow/tensorflow")

    def test_detect_repo_pytorch(self):
        result = deepwiki._detect_repo("pytorch autograd")
        self.assertEqual(result, "pytorch/pytorch")

    def test_detect_repo_torch_alias(self):
        result = deepwiki._detect_repo("torch neural network")
        self.assertEqual(result, "pytorch/pytorch")

    def test_detect_repo_terraform(self):
        result = deepwiki._detect_repo("terraform modules")
        self.assertEqual(result, "hashicorp/terraform")

    def test_detect_repo_nextjs(self):
        result = deepwiki._detect_repo("nextjs server rendering")
        self.assertEqual(result, "vercel/next.js")

    def test_detect_repo_next_alias(self):
        # Note: "next.js" with period gets the period stripped, so use "nextjs"
        result = deepwiki._detect_repo("nextjs api routes")
        self.assertEqual(result, "vercel/next.js")

    def test_detect_repo_django(self):
        result = deepwiki._detect_repo("django models")
        self.assertEqual(result, "django/django")

    def test_detect_repo_flask(self):
        result = deepwiki._detect_repo("flask blueprints")
        self.assertEqual(result, "pallets/flask")

    def test_detect_repo_with_punctuation(self):
        result = deepwiki._detect_repo("what is langchain?")
        self.assertEqual(result, "langchain-ai/langchain")

    def test_detect_repo_with_comma(self):
        result = deepwiki._detect_repo("react, hooks, state")
        self.assertEqual(result, "facebook/react")

    def test_detect_repo_no_match(self):
        result = deepwiki._detect_repo("generic programming question")
        self.assertIsNone(result)

    def test_detect_repo_empty_query(self):
        result = deepwiki._detect_repo("")
        self.assertIsNone(result)

    def test_detect_repo_github_url(self):
        result = deepwiki._detect_repo("explain github.com/facebook/react code")
        self.assertEqual(result, "facebook/react")

    def test_detect_repo_github_url_with_path(self):
        result = deepwiki._detect_repo("github.com/vercel/next.js/src/hooks")
        self.assertEqual(result, "vercel/next.js")

    def test_detect_repo_github_url_incomplete(self):
        """Test GitHub URL with only owner, no repo."""
        result = deepwiki._detect_repo("check github.com/someuser")
        # Should not match - needs owner/repo format
        self.assertIsNone(result)

    def test_detect_repo_case_insensitive(self):
        result = deepwiki._detect_repo("LANGCHAIN authentication")
        self.assertEqual(result, "langchain-ai/langchain")

    def test_detect_repo_first_match_wins(self):
        result = deepwiki._detect_repo("react langchain")
        self.assertEqual(result, "facebook/react")

    def test_detect_repo_tailwind(self):
        result = deepwiki._detect_repo("tailwind css classes")
        self.assertEqual(result, "tailwindlabs/tailwindcss")

    def test_detect_repo_pandas(self):
        result = deepwiki._detect_repo("pandas dataframe")
        self.assertEqual(result, "pandas-dev/pandas")

    def test_detect_repo_numpy(self):
        result = deepwiki._detect_repo("numpy array operations")
        self.assertEqual(result, "numpy/numpy")


class TestDeepwikiExtractQuestion(SearxTestCase):
    """Test question extraction from query."""

    def test_extract_question_basic(self):
        result = deepwiki._extract_question("langchain authentication", "langchain-ai/langchain")
        self.assertEqual(result, "langchain authentication")

    def test_extract_question_full_query(self):
        result = deepwiki._extract_question("how does react work", "facebook/react")
        self.assertEqual(result, "how does react work")


class TestDeepwikiMCPClient(SearxTestCase):
    """Test the MCP client class with mocking."""

    def test_client_init(self):
        client = deepwiki.DeepWikiMCPClient()
        self.assertIsNone(client.session_id)
        self.assertFalse(client.running)
        self.assertIsInstance(client.message_queue, Queue)

    def test_parse_sse_line_event(self):
        client = deepwiki.DeepWikiMCPClient()
        result = client._parse_sse_line("event: message")
        self.assertEqual(result, ("event", "message"))

    def test_parse_sse_line_data(self):
        client = deepwiki.DeepWikiMCPClient()
        result = client._parse_sse_line("data: {\"test\": 1}")
        self.assertEqual(result, ("data", "{\"test\": 1}"))

    def test_parse_sse_line_invalid(self):
        client = deepwiki.DeepWikiMCPClient()
        result = client._parse_sse_line("invalid line")
        self.assertEqual(result, (None, None))

    def test_parse_sse_line_empty(self):
        client = deepwiki.DeepWikiMCPClient()
        result = client._parse_sse_line("")
        self.assertEqual(result, (None, None))

    def test_close(self):
        client = deepwiki.DeepWikiMCPClient()
        client.running = True
        client.close()
        self.assertFalse(client.running)

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_connect_success(self, mock_urlopen):
        """Test successful MCP connection."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)
        mock_response.__iter__ = mock.Mock(return_value=iter([
            b"event: endpoint\n",
            b"data: /sse/message?sessionId=test123\n",
            b"\n"
        ]))
        mock_urlopen.return_value = mock_response

        client = deepwiki.DeepWikiMCPClient()
        client.running = True
        client._sse_listener()

        self.assertEqual(client.session_id, "test123")

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_connect_message_received(self, mock_urlopen):
        """Test MCP client receiving a message."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)

        client = deepwiki.DeepWikiMCPClient()
        client.running = True

        lines = [
            b"event: endpoint\n",
            b"data: /sse/message?sessionId=abc123\n",
            b"\n",
            b"event: message\n",
            b'data: {"id": 1, "result": "test"}\n',
            b"\n"
        ]

        def stop_after_messages():
            for line in lines:
                yield line
            client.running = False

        mock_response.__iter__ = mock.Mock(return_value=stop_after_messages())
        mock_urlopen.return_value = mock_response

        client._sse_listener()

        self.assertEqual(client.session_id, "abc123")
        self.assertFalse(client.message_queue.empty())
        msg = client.message_queue.get()
        self.assertEqual(msg["id"], 1)

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_send_request(self, mock_urlopen):
        """Test sending MCP request."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)
        mock_response.read.return_value = b"Accepted"
        mock_urlopen.return_value = mock_response

        client = deepwiki.DeepWikiMCPClient()
        client.session_id = "test_session"

        result = client.send_request("tools/list", request_id=1)

        self.assertEqual(result, "Accepted")
        mock_urlopen.assert_called_once()
        call_args = mock_urlopen.call_args
        request = call_args[0][0]
        self.assertIn("sessionId=test_session", request.full_url)

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_send_request_with_params(self, mock_urlopen):
        """Test sending MCP request with parameters."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)
        mock_response.read.return_value = b"Accepted"
        mock_urlopen.return_value = mock_response

        client = deepwiki.DeepWikiMCPClient()
        client.session_id = "test_session"

        result = client.send_request(
            "tools/call",
            params={"name": "ask_question", "arguments": {"repoName": "test/repo"}},
            request_id=42
        )

        self.assertEqual(result, "Accepted")
        call_args = mock_urlopen.call_args
        request = call_args[0][0]
        body = json.loads(request.data.decode('utf-8'))
        self.assertEqual(body["id"], 42)
        self.assertEqual(body["method"], "tools/call")
        self.assertEqual(body["params"]["name"], "ask_question")

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_send_request_error(self, mock_urlopen):
        """Test send request handles errors."""
        mock_urlopen.side_effect = Exception("Network error")

        client = deepwiki.DeepWikiMCPClient()
        client.session_id = "test_session"

        result = client.send_request("tools/list")

        self.assertIn("Error:", result)

    def test_wait_for_response_found(self):
        """Test waiting for response with matching ID."""
        client = deepwiki.DeepWikiMCPClient()
        client.message_queue.put({"id": 42, "result": "success"})

        result = client.wait_for_response(42, timeout_seconds=1)

        self.assertIsNotNone(result)
        self.assertEqual(result["id"], 42)

    def test_wait_for_response_timeout(self):
        """Test waiting for response times out."""
        client = deepwiki.DeepWikiMCPClient()

        result = client.wait_for_response(999, timeout_seconds=0.1)

        self.assertIsNone(result)

    def test_wait_for_response_wrong_id(self):
        """Test waiting ignores messages with wrong ID."""
        client = deepwiki.DeepWikiMCPClient()
        client.message_queue.put({"id": 1, "result": "wrong"})

        result = client.wait_for_response(42, timeout_seconds=0.2)

        self.assertIsNone(result)

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_sse_listener_running_false_break(self, mock_urlopen):
        """Test SSE listener breaks when running is set to False."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)

        client = deepwiki.DeepWikiMCPClient()
        client.running = False  # Set to False before starting

        # Should return immediately without processing
        lines = [
            b"event: endpoint\n",
            b"data: /sse/message?sessionId=test123\n",
            b"\n"
        ]
        mock_response.__iter__ = mock.Mock(return_value=iter(lines))
        mock_urlopen.return_value = mock_response

        client._sse_listener()

        # session_id should not be set since running was False
        self.assertIsNone(client.session_id)

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_sse_listener_endpoint_no_session_id(self, mock_urlopen):
        """Test SSE listener handles endpoint without sessionId."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)

        client = deepwiki.DeepWikiMCPClient()
        client.running = True

        lines = [
            b"event: endpoint\n",
            b"data: /sse/message\n",  # No sessionId
            b"\n"
        ]

        def stop_after():
            for line in lines:
                yield line
            client.running = False

        mock_response.__iter__ = mock.Mock(return_value=stop_after())
        mock_urlopen.return_value = mock_response

        client._sse_listener()

        # session_id should remain None
        self.assertIsNone(client.session_id)

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_sse_listener_invalid_json(self, mock_urlopen):
        """Test SSE listener handles invalid JSON in message."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)

        client = deepwiki.DeepWikiMCPClient()
        client.running = True

        lines = [
            b"event: endpoint\n",
            b"data: /sse/message?sessionId=abc123\n",
            b"\n",
            b"event: message\n",
            b"data: not valid json {{{{\n",  # Invalid JSON
            b"\n"
        ]

        def stop_after():
            for line in lines:
                yield line
            client.running = False

        mock_response.__iter__ = mock.Mock(return_value=stop_after())
        mock_urlopen.return_value = mock_response

        client._sse_listener()

        self.assertEqual(client.session_id, "abc123")
        # Queue should be empty since JSON was invalid
        self.assertTrue(client.message_queue.empty())

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_sse_listener_exception(self, mock_urlopen):
        """Test SSE listener handles exceptions gracefully."""
        mock_urlopen.side_effect = Exception("Network error")

        client = deepwiki.DeepWikiMCPClient()
        client.running = True

        # Should not raise, just return silently
        client._sse_listener()

        self.assertIsNone(client.session_id)

    @mock.patch('searx.engines.deepwiki.urllib.request.urlopen')
    def test_sse_listener_empty_event_data(self, mock_urlopen):
        """Test SSE listener skips when current_event or current_data is None."""
        mock_response = mock.MagicMock()
        mock_response.__enter__ = mock.Mock(return_value=mock_response)
        mock_response.__exit__ = mock.Mock(return_value=False)

        client = deepwiki.DeepWikiMCPClient()
        client.running = True

        # Only event, no data before blank line
        lines = [
            b"event: endpoint\n",
            b"\n",  # Blank line but no data
        ]

        def stop_after():
            for line in lines:
                yield line
            client.running = False

        mock_response.__iter__ = mock.Mock(return_value=stop_after())
        mock_urlopen.return_value = mock_response

        client._sse_listener()

        # Should not set session_id since there was no data
        self.assertIsNone(client.session_id)

    @mock.patch.object(deepwiki.DeepWikiMCPClient, '_sse_listener')
    def test_connect_timeout(self, mock_listener):
        """Test connect returns None on timeout."""
        # Listener does nothing, so connected_event is never set
        mock_listener.return_value = None

        client = deepwiki.DeepWikiMCPClient()
        result = client.connect(timeout_seconds=0.1)

        self.assertIsNone(result)
        self.assertTrue(client.running)
        mock_listener.assert_called_once()

    @mock.patch.object(deepwiki.DeepWikiMCPClient, '_sse_listener')
    def test_connect_success_returns_session_id(self, mock_listener):
        """Test connect returns session_id when connected."""
        def set_session(*args, **kwargs):
            client.session_id = "test_session_123"
            client.connected_event.set()

        mock_listener.side_effect = set_session

        client = deepwiki.DeepWikiMCPClient()
        result = client.connect(timeout_seconds=1.0)

        self.assertEqual(result, "test_session_123")

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'wait_for_response')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'send_request')
    def test_ask_question(self, mock_send, mock_wait):
        """Test ask_question method."""
        mock_send.return_value = "Accepted"
        mock_wait.return_value = {"id": 123, "result": {"content": [{"text": "Answer"}]}}

        client = deepwiki.DeepWikiMCPClient()
        client.session_id = "session123"

        result = client.ask_question("facebook/react", "How do hooks work?")

        self.assertIsNotNone(result)
        mock_send.assert_called_once()
        call_args = mock_send.call_args
        self.assertEqual(call_args[0][0], "tools/call")
        params = call_args[1]["params"]
        self.assertEqual(params["name"], "ask_question")
        self.assertEqual(params["arguments"]["repoName"], "facebook/react")
        self.assertEqual(params["arguments"]["question"], "How do hooks work?")
        mock_wait.assert_called_once()

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'wait_for_response')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'send_request')
    def test_ask_question_returns_none_on_timeout(self, mock_send, mock_wait):
        """Test ask_question returns None when wait times out."""
        mock_send.return_value = "Accepted"
        mock_wait.return_value = None

        client = deepwiki.DeepWikiMCPClient()
        client.session_id = "session123"

        result = client.ask_question("test/repo", "question")

        self.assertIsNone(result)


class TestDeepwikiSearch(SearxTestCase):
    """Test the main search function with mocking."""

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_success(self, mock_connect, mock_ask, mock_close):
        """Test successful search with mocked MCP client."""
        mock_connect.return_value = "session123"
        mock_ask.return_value = {
            "result": {
                "content": [{"text": "LangChain handles authentication via API keys..."}]
            }
        }

        params = defaultdict(dict)
        results = deepwiki.search("langchain authentication", params)

        self.assertEqual(len(results), 2)  # Answer + MainResult
        mock_connect.assert_called_once()
        mock_ask.assert_called_once_with("langchain-ai/langchain", "langchain authentication")
        mock_close.assert_called_once()

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_answer_content(self, mock_connect, mock_ask, mock_close):
        """Test search returns proper answer content."""
        mock_connect.return_value = "session123"
        mock_ask.return_value = {
            "result": {
                "content": [{"text": "Test documentation content"}]
            }
        }

        params = defaultdict(dict)
        results = deepwiki.search("react hooks", params)

        answer_result = results[0]
        self.assertIn("DeepWiki", answer_result.answer)
        self.assertIn("facebook/react", answer_result.answer)
        self.assertIn("Test documentation content", answer_result.answer)

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_main_result(self, mock_connect, mock_ask, mock_close):
        """Test search returns proper main result."""
        mock_connect.return_value = "session123"
        mock_ask.return_value = {
            "result": {
                "content": [{"text": "Kubernetes scheduling info"}]
            }
        }

        params = defaultdict(dict)
        results = deepwiki.search("kubernetes scheduling", params)

        main_result = results[1]
        self.assertEqual(main_result.url, "https://deepwiki.com/kubernetes/kubernetes")
        self.assertEqual(main_result.title, "DeepWiki: kubernetes/kubernetes")

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_no_repo_detected(self, mock_connect, mock_close):
        """Test search returns empty when no repo detected."""
        params = defaultdict(dict)
        results = deepwiki.search("generic programming question", params)

        self.assertEqual(len(results), 0)
        mock_connect.assert_not_called()

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_connection_failed(self, mock_connect, mock_close):
        """Test search handles connection failure."""
        mock_connect.return_value = None

        params = defaultdict(dict)
        results = deepwiki.search("langchain test", params)

        self.assertEqual(len(results), 0)
        mock_close.assert_called_once()

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_no_response(self, mock_connect, mock_ask, mock_close):
        """Test search handles no response from MCP."""
        mock_connect.return_value = "session123"
        mock_ask.return_value = None

        params = defaultdict(dict)
        results = deepwiki.search("langchain test", params)

        self.assertEqual(len(results), 0)

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_error_response(self, mock_connect, mock_ask, mock_close):
        """Test search handles error response from MCP."""
        mock_connect.return_value = "session123"
        mock_ask.return_value = {"error": {"message": "API Error"}}

        params = defaultdict(dict)
        results = deepwiki.search("langchain test", params)

        self.assertEqual(len(results), 0)

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_empty_content(self, mock_connect, mock_ask, mock_close):
        """Test search handles empty content list."""
        mock_connect.return_value = "session123"
        mock_ask.return_value = {"result": {"content": []}}

        params = defaultdict(dict)
        results = deepwiki.search("langchain test", params)

        self.assertEqual(len(results), 0)

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_empty_text(self, mock_connect, mock_ask, mock_close):
        """Test search handles empty text in content."""
        mock_connect.return_value = "session123"
        mock_ask.return_value = {"result": {"content": [{"text": ""}]}}

        params = defaultdict(dict)
        results = deepwiki.search("langchain test", params)

        self.assertEqual(len(results), 0)

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_exception_handling(self, mock_connect, mock_ask, mock_close):
        """Test search handles exceptions gracefully."""
        mock_connect.return_value = "session123"
        mock_ask.side_effect = Exception("Unexpected error")

        params = defaultdict(dict)
        results = deepwiki.search("langchain test", params)

        self.assertEqual(len(results), 0)
        mock_close.assert_called_once()

    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'close')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'ask_question')
    @mock.patch.object(deepwiki.DeepWikiMCPClient, 'connect')
    def test_search_long_content_truncation(self, mock_connect, mock_ask, mock_close):
        """Test search truncates long content in main result."""
        mock_connect.return_value = "session123"
        long_text = "A" * 1000
        mock_ask.return_value = {"result": {"content": [{"text": long_text}]}}

        params = defaultdict(dict)
        results = deepwiki.search("langchain test", params)

        main_result = results[1]
        self.assertTrue(len(main_result.content) <= 504)  # 500 + "..."
        self.assertTrue(main_result.content.endswith("..."))


class TestDeepwikiEngineMetadata(SearxTestCase):
    """Test engine metadata and configuration."""

    def test_engine_type(self):
        self.assertEqual(deepwiki.engine_type, "offline")

    def test_categories(self):
        self.assertIn("general", deepwiki.categories)
        self.assertIn("it", deepwiki.categories)

    def test_timeout(self):
        self.assertEqual(deepwiki.timeout, 60.0)

    def test_about_website(self):
        self.assertEqual(deepwiki.about["website"], "https://deepwiki.com/")

    def test_about_no_api_key_required(self):
        self.assertFalse(deepwiki.about["require_api_key"])

    def test_about_results_type(self):
        self.assertEqual(deepwiki.about["results"], "JSON")

    def test_mcp_base_url(self):
        self.assertEqual(deepwiki.MCP_BASE_URL, "https://mcp.deepwiki.com")


class TestDeepwikiRepoMappings(SearxTestCase):
    """Test repo mappings are comprehensive."""

    def test_mapping_count(self):
        """Ensure we have a reasonable number of mappings."""
        self.assertGreater(len(deepwiki.REPO_MAPPINGS), 50)

    def test_common_frameworks_mapped(self):
        """Test common frameworks are in mappings."""
        expected = ["react", "vue", "angular", "django", "flask", "fastapi"]
        for framework in expected:
            self.assertIn(framework, deepwiki.REPO_MAPPINGS)

    def test_ml_libraries_mapped(self):
        """Test ML libraries are in mappings."""
        expected = ["tensorflow", "pytorch", "pandas", "numpy", "sklearn"]
        for lib in expected:
            self.assertIn(lib, deepwiki.REPO_MAPPINGS)

    def test_devops_tools_mapped(self):
        """Test DevOps tools are in mappings."""
        expected = ["kubernetes", "terraform", "ansible", "docker"]
        for tool in expected:
            self.assertIn(tool, deepwiki.REPO_MAPPINGS)

    def test_mapping_format(self):
        """Test all mappings have valid owner/repo format."""
        for keyword, repo in deepwiki.REPO_MAPPINGS.items():
            self.assertIn("/", repo, f"Mapping for '{keyword}' missing owner/repo format")
            parts = repo.split("/")
            self.assertEqual(len(parts), 2, f"Mapping for '{keyword}' has invalid format: {repo}")
