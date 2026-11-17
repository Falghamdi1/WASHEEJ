"""Local LLM backends. WASHEEJ never calls a proprietary or cloud model API.

Two adapters, both over HTTP to an inference server inside the approved environment:
  * OllamaBackend        native Ollama API (/api/chat): tools, JSON-schema constrained output, think flag
  * OpenAICompatBackend  OpenAI-compatible endpoint served LOCALLY by llama.cpp `llama-server`, vLLM
                         or SGLang (/v1/chat/completions). This is a wire format, not the OpenAI service.

Safety rails (enforced in code, tested):
  * the endpoint host must be loopback, or listed in WASHEEJ_LLM_ALLOWED_HOSTS (an internal server
    approved for production). Anything else is refused before a request is made.
  * Ollama "cloud" model tags (which proxy inference to ollama.com) are refused.
  * no API keys are read or sent. Standard library only (urllib), no SDK with its own telemetry.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlparse

LOOPBACK = {"127.0.0.1", "localhost", "::1"}
# ignore HTTP(S)_PROXY: evidence for the model must never be routed through a proxy
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class BackendError(RuntimeError):
    pass


def allowed_hosts() -> set[str]:
    extra = os.environ.get("WASHEEJ_LLM_ALLOWED_HOSTS", "")
    return LOOPBACK | {h.strip().lower() for h in extra.split(",") if h.strip()}


def check_endpoint(url: str) -> None:
    host = (urlparse(url).hostname or "").lower()
    if host not in allowed_hosts():
        raise BackendError(f"LLM endpoint host '{host}' is not local or approved (set WASHEEJ_LLM_ALLOWED_HOSTS "
                           "only for an internal inference server inside the approved environment)")


def check_model_name(model: str) -> None:
    m = model.lower()
    if m.endswith(":cloud") or m.endswith("-cloud") or ":cloud" in m:
        raise BackendError(f"model '{model}' is an Ollama cloud model (remote inference); only local weights are allowed")


@dataclass
class ToolCall:
    name: str
    arguments: dict


@dataclass
class ChatResult:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    prompt_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    tokens_per_s: float | None = None
    raw: dict = field(default_factory=dict, repr=False)


@dataclass
class OllamaBackend:
    model: str
    base_url: str = "http://127.0.0.1:11434"
    num_ctx: int = 8192
    temperature: float = 0.0
    seed: int = 7
    think: bool = False
    timeout: float = 300.0
    keep_alive: str = "10m"

    def __post_init__(self):
        check_endpoint(self.base_url)
        check_model_name(self.model)

    def _post(self, path: str, payload: dict) -> dict:
        req = urllib.request.Request(self.base_url.rstrip("/") + path, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with _OPENER.open(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise BackendError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise BackendError(f"local inference server unreachable at {self.base_url}: {e}") from e

    def _soft_no_think(self) -> bool:
        # Qwen3 (not Qwen3.5) ignores think=false when tools are passed in Ollama 0.40 and writes an inline
        # <think> block; its documented "/no_think" soft switch disables it. Measured: 2,747 wasted tokens/call.
        m = self.model.lower()
        return not self.think and (m.startswith("qwen3:") or m.startswith("qwen3-"))

    def chat(self, messages: list[dict], tools: list[dict] | None = None, schema: dict | None = None,
             max_tokens: int | None = None) -> ChatResult:
        if self._soft_no_think() and messages and messages[-1]["role"] == "user":
            messages = messages[:-1] + [dict(messages[-1], content=messages[-1]["content"] + "\n/no_think")]
        payload = {"model": self.model, "messages": messages, "stream": False, "keep_alive": self.keep_alive,
                   "think": self.think,
                   "options": {"temperature": self.temperature, "seed": self.seed, "num_ctx": self.num_ctx}}
        if max_tokens:
            payload["options"]["num_predict"] = max_tokens
        if tools:
            payload["tools"] = [{"type": "function", "function": t} for t in tools]
        if schema:
            payload["format"] = schema          # grammar-constrained decoding to this JSON schema
        t0 = time.time()
        r = self._post("/api/chat", payload)
        msg = r.get("message", {})
        calls = []
        for c in msg.get("tool_calls") or []:
            f = c.get("function", {})
            args = f.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            calls.append(ToolCall(name=f.get("name", ""), arguments=args or {}))
        ec, ed = r.get("eval_count", 0) or 0, r.get("eval_duration", 0) or 0
        content = msg.get("content", "") or ""
        if "</think>" in content:                      # drop any inline reasoning block
            content = content.split("</think>", 1)[1].strip()
        return ChatResult(content=content, tool_calls=calls, prompt_tokens=r.get("prompt_eval_count", 0) or 0,
                          output_tokens=ec, seconds=time.time() - t0, tokens_per_s=(ec / (ed / 1e9)) if ed else None, raw=r)

    def describe(self) -> dict:
        return {"backend": "ollama", "model": self.model, "url": self.base_url, "num_ctx": self.num_ctx, "think": self.think}


@dataclass
class OpenAICompatBackend:
    """Local OpenAI-compatible server (llama.cpp llama-server, vLLM, SGLang). No API key is sent."""
    model: str
    base_url: str = "http://127.0.0.1:8080/v1"
    temperature: float = 0.0
    seed: int = 7
    timeout: float = 300.0

    def __post_init__(self):
        check_endpoint(self.base_url)
        check_model_name(self.model)

    def chat(self, messages: list[dict], tools: list[dict] | None = None, schema: dict | None = None,
             max_tokens: int | None = None) -> ChatResult:
        payload = {"model": self.model, "messages": messages, "temperature": self.temperature, "seed": self.seed}
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if tools:
            payload["tools"] = [{"type": "function", "function": t} for t in tools]
        if schema:
            payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "report", "schema": schema}}
        req = urllib.request.Request(self.base_url.rstrip("/") + "/chat/completions", data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        t0 = time.time()
        try:
            with _OPENER.open(req, timeout=self.timeout) as r:
                body = json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise BackendError(f"local inference server unreachable at {self.base_url}: {e}") from e
        msg = body["choices"][0]["message"]
        calls = []
        for c in msg.get("tool_calls") or []:
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(name=c["function"]["name"], arguments=args))
        u = body.get("usage", {})
        dt = time.time() - t0
        return ChatResult(content=msg.get("content") or "", tool_calls=calls, prompt_tokens=u.get("prompt_tokens", 0),
                          output_tokens=u.get("completion_tokens", 0), seconds=dt,
                          tokens_per_s=(u.get("completion_tokens", 0) / dt) if dt else None, raw=body)

    def describe(self) -> dict:
        return {"backend": "openai_compat", "model": self.model, "url": self.base_url}


def backend_from_env():
    """Build the configured local backend. Defaults: Ollama on loopback, model WASHEEJ_LLM_MODEL."""
    kind = os.environ.get("WASHEEJ_LLM_BACKEND", "ollama")
    model = os.environ.get("WASHEEJ_LLM_MODEL", "qwen3:8b")   # selected by eval/llm_eval.py, see docs/LOCAL_MODELS.md
    if kind == "ollama":
        return OllamaBackend(model=model, base_url=os.environ.get("WASHEEJ_LLM_URL", "http://127.0.0.1:11434"),
                             num_ctx=int(os.environ.get("WASHEEJ_LLM_NUM_CTX", "8192")),
                             think=os.environ.get("WASHEEJ_LLM_THINK", "0") == "1")
    if kind == "openai_compat":
        return OpenAICompatBackend(model=model, base_url=os.environ.get("WASHEEJ_LLM_URL", "http://127.0.0.1:8080/v1"))
    raise BackendError(f"unknown WASHEEJ_LLM_BACKEND '{kind}'")
