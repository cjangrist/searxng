# SPDX-License-Identifier: AGPL-3.0-or-later
"""DeepWiki - AI-Generated Documentation for GitHub Repositories

DeepWiki by Cognition AI provides AI-generated documentation for 50,000+ GitHub repos.
Uses the MCP (Model Context Protocol) over SSE.

API: https://mcp.deepwiki.com/sse (free, no auth required)

The engine interprets queries by detecting repo keywords:
- "langchain authentication" -> asks DeepWiki about langchain-ai/langchain
- "react hooks" -> asks DeepWiki about facebook/react
- "kubernetes scheduling" -> asks DeepWiki about kubernetes/kubernetes

Configuration:
    Add to settings.yml:

    - name: deepwiki
      engine: deepwiki
      shortcut: dw
      disabled: false
"""

import json
import typing as t
import threading
import time
import urllib.request
from queue import Queue, Empty

from searx.result_types import EngineResults
from searx.result_types.answer import Answer

if t.TYPE_CHECKING:
    from searx.search.processors import RequestParams

# Engine configuration
engine_type = "offline"
categories = ["general", "it"]
disabled = False
timeout = 60.0

about = {
    "website": 'https://deepwiki.com/',
    "wikidata_id": None,
    "official_api_documentation": 'https://docs.devin.ai/work-with-devin/deepwiki-mcp',
    "use_official_api": True,
    "require_api_key": False,
    "results": 'JSON',
}

MCP_BASE_URL = "https://mcp.deepwiki.com"

# Map common terms to their primary GitHub repos
REPO_MAPPINGS: dict[str, str] = {
    "langchain": "langchain-ai/langchain",
    "react": "facebook/react",
    "next": "vercel/next.js",
    "nextjs": "vercel/next.js",
    "kubernetes": "kubernetes/kubernetes",
    "k8s": "kubernetes/kubernetes",
    "tensorflow": "tensorflow/tensorflow",
    "pytorch": "pytorch/pytorch",
    "torch": "pytorch/pytorch",
    "fastapi": "fastapi/fastapi",
    "django": "django/django",
    "flask": "pallets/flask",
    "rust": "rust-lang/rust",
    "go": "golang/go",
    "golang": "golang/go",
    "terraform": "hashicorp/terraform",
    "ansible": "ansible/ansible",
    "docker": "moby/moby",
    "vue": "vuejs/vue",
    "angular": "angular/angular",
    "svelte": "sveltejs/svelte",
    "express": "expressjs/express",
    "nestjs": "nestjs/nest",
    "redis": "redis/redis",
    "postgres": "postgres/postgres",
    "postgresql": "postgres/postgres",
    "mysql": "mysql/mysql-server",
    "mongodb": "mongodb/mongo",
    "elasticsearch": "elastic/elasticsearch",
    "kafka": "apache/kafka",
    "spark": "apache/spark",
    "airflow": "apache/airflow",
    "dbt": "dbt-labs/dbt-core",
    "pandas": "pandas-dev/pandas",
    "numpy": "numpy/numpy",
    "scikit": "scikit-learn/scikit-learn",
    "sklearn": "scikit-learn/scikit-learn",
    "matplotlib": "matplotlib/matplotlib",
    "jupyter": "jupyter/jupyter",
    "vscode": "microsoft/vscode",
    "typescript": "microsoft/TypeScript",
    "ts": "microsoft/TypeScript",
    "node": "nodejs/node",
    "nodejs": "nodejs/node",
    "deno": "denoland/deno",
    "bun": "oven-sh/bun",
    "llama": "meta-llama/llama",
    "openai": "openai/openai-python",
    "transformers": "huggingface/transformers",
    "huggingface": "huggingface/transformers",
    "llamaindex": "run-llama/llama_index",
    "crewai": "joaomdmoura/crewai",
    "autogen": "microsoft/autogen",
    "semantic-kernel": "microsoft/semantic-kernel",
    "aws": "aws/aws-sdk",
    "boto": "boto/boto3",
    "boto3": "boto/boto3",
    "requests": "psf/requests",
    "httpx": "encode/httpx",
    "aiohttp": "aio-libs/aiohttp",
    "celery": "celery/celery",
    "dramatiq": "Bogdanp/dramatiq",
    "ray": "ray-project/ray",
    "dask": "dask/dask",
    "prefect": "PrefectHQ/prefect",
    "dagster": "dagster-io/dagster",
    "mlflow": "mlflow/mlflow",
    "wandb": "wandb/wandb",
    "gradio": "gradio-app/gradio",
    "streamlit": "streamlit/streamlit",
    "plotly": "plotly/plotly.py",
    "seaborn": "mwaskom/seaborn",
    "sqlalchemy": "sqlalchemy/sqlalchemy",
    "prisma": "prisma/prisma",
    "drizzle": "drizzle-team/drizzle-orm",
    "supabase": "supabase/supabase",
    "firebase": "firebase/firebase-js-sdk",
    "auth0": "auth0/auth0.js",
    "clerk": "clerk/clerk-sdk",
    "stripe": "stripe/stripe-python",
    "tailwind": "tailwindlabs/tailwindcss",
    "tailwindcss": "tailwindlabs/tailwindcss",
    "chakra": "chakra-ui/chakra-ui",
    "mui": "mui/material-ui",
    "material": "mui/material-ui",
    "antd": "ant-design/ant-design",
    "shadcn": "shadcn-ui/ui",
    "radix": "radix-ui/primitives",
    "framer": "framer/motion",
    "motion": "framer/motion",
}


class DeepWikiMCPClient:
    """Minimal MCP client for DeepWiki SSE protocol."""

    def __init__(self):
        self.session_id: t.Optional[str] = None
        self.message_queue: Queue = Queue()
        self.running = False
        self.connected_event = threading.Event()
        self._thread: t.Optional[threading.Thread] = None

    def _parse_sse_line(self, line: str) -> tuple[t.Optional[str], t.Optional[str]]:
        if line.startswith("event:"):
            return ("event", line[6:].strip())
        elif line.startswith("data:"):
            return ("data", line[5:].strip())
        return (None, None)

    def _sse_listener(self) -> None:
        req = urllib.request.Request(
            f"{MCP_BASE_URL}/sse",
            headers={"Accept": "text/event-stream"}
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                current_event: t.Optional[str] = None
                current_data: t.Optional[str] = None

                for line_bytes in resp:
                    if not self.running:
                        break

                    line = line_bytes.decode('utf-8').strip()
                    if not line:
                        if current_event and current_data:
                            if current_event == "endpoint":
                                if "sessionId=" in current_data:
                                    self.session_id = current_data.split("sessionId=")[1]
                                    self.connected_event.set()
                            elif current_event == "message":
                                try:
                                    data = json.loads(current_data)
                                    self.message_queue.put(data)
                                except json.JSONDecodeError:
                                    pass
                        current_event = None
                        current_data = None
                        continue

                    key, value = self._parse_sse_line(line)
                    if key == "event":
                        current_event = value
                    elif key == "data":
                        current_data = value

        except Exception:
            pass

    def connect(self, timeout_seconds: float = 10.0) -> t.Optional[str]:
        self.running = True
        self._thread = threading.Thread(target=self._sse_listener, daemon=True)
        self._thread.start()

        if self.connected_event.wait(timeout=timeout_seconds):
            return self.session_id
        return None

    def send_request(self, method: str, params: t.Optional[dict] = None, request_id: int = 1) -> str:
        payload: dict[str, t.Any] = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
        }
        if params:
            payload["params"] = params

        url = f"{MCP_BASE_URL}/sse/message?sessionId={self.session_id}"
        data = json.dumps(payload).encode('utf-8')

        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode('utf-8')
        except Exception as e:
            return f"Error: {e}"

    def wait_for_response(self, request_id: int, timeout_seconds: float = 60.0) -> t.Optional[dict]:
        start = time.time()
        while time.time() - start < timeout_seconds:
            try:
                msg = self.message_queue.get(timeout=2.0)
                if msg.get("id") == request_id:
                    return msg
            except Empty:
                continue
        return None

    def ask_question(self, repo: str, question: str) -> t.Optional[dict]:
        request_id = int(time.time() * 1000) % 1000000
        self.send_request(
            "tools/call",
            params={"name": "ask_question", "arguments": {"repoName": repo, "question": question}},
            request_id=request_id
        )
        return self.wait_for_response(request_id, timeout_seconds=55)

    def close(self) -> None:
        self.running = False


def _detect_repo(query: str) -> t.Optional[str]:
    """Detect which repo the query is about based on keywords."""
    query_lower = query.lower()
    words = query_lower.split()

    # Check each word against our repo mappings
    for word in words:
        clean_word = word.strip('?.,!:;')
        if clean_word in REPO_MAPPINGS:
            return REPO_MAPPINGS[clean_word]

    # Check for github.com URLs in query
    if "github.com/" in query_lower:
        for word in words:
            if "github.com/" in word:
                parts = word.split("github.com/")[-1].split("/")
                if len(parts) >= 2:
                    return f"{parts[0]}/{parts[1]}"

    return None


def _extract_question(query: str, repo: str) -> str:
    """Extract the question part from the query."""
    # Just use the full query as the question - DeepWiki handles context
    return query


def search(query: str, params: "RequestParams") -> EngineResults:
    """Search DeepWiki for information about a GitHub repository."""
    res = EngineResults()

    # Detect which repo this query is about
    repo = _detect_repo(query)
    if not repo:
        # No recognized repo keyword, skip
        return res

    question = _extract_question(query, repo)

    # Connect to DeepWiki MCP
    client = DeepWikiMCPClient()

    try:
        session_id = client.connect(timeout_seconds=8)
        if not session_id:
            return res

        # Ask the question
        mcp_response = client.ask_question(repo, question)

        if mcp_response:
            if "error" in mcp_response:
                return res

            content_list = mcp_response.get("result", {}).get("content", [])
            if content_list:
                text = content_list[0].get("text", "")
                if text:
                    # Return as an Answer with the AI-generated content
                    answer_text = f"**DeepWiki ({repo}):**\n\n{text}"
                    res.add(Answer(answer=answer_text))

                    # Also add a main result linking to the wiki
                    res.add(
                        res.types.MainResult(
                            url=f"https://deepwiki.com/{repo}",
                            title=f"DeepWiki: {repo}",
                            content=text[:500] + "..." if len(text) > 500 else text,
                        )
                    )

    except Exception:
        pass
    finally:
        client.close()

    return res
