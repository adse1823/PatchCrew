"""
LLM client supporting Anthropic and Ollama (OpenAI-compatible) providers.

Provider is selected by PATCHCREW_PROVIDER env var (default: anthropic).
Model is selected by PATCHCREW_MODEL env var.
Ollama URL is set by PATCHCREW_OLLAMA_URL (default: http://localhost:11434/v1).
"""
import json
import os
import re
from dataclasses import dataclass, field

from anthropic import Anthropic

PATCHCREW_PROVIDER = os.environ.get("PATCHCREW_PROVIDER", "anthropic")
PATCHCREW_MODEL = os.environ.get("PATCHCREW_MODEL", "claude-sonnet-4-6")
PATCHCREW_OLLAMA_URL = os.environ.get("PATCHCREW_OLLAMA_URL", "http://localhost:11434/v1")

# (input_per_1M_USD, output_per_1M_USD) — local models cost nothing
_PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-4-6": (3.00, 15.00),
    "claude-haiku-4-5-20251001": (0.80, 4.00),
    "claude-opus-4-7": (15.00, 75.00),
}
_DEFAULT_PRICE = (3.00, 15.00)


def _compute_cost(model: str, in_tokens: int, out_tokens: int) -> float:
    in_p, out_p = _PRICES.get(model, _DEFAULT_PRICE)
    return (in_tokens * in_p + out_tokens * out_p) / 1_000_000


# ---------------------------------------------------------------------------
# Normalised response objects (Anthropic-shaped, used for both providers)
# ---------------------------------------------------------------------------

@dataclass
class _TextBlock:
    type: str = "text"
    text: str = ""


@dataclass
class _ToolUseBlock:
    type: str = "tool_use"
    id: str = ""
    name: str = ""
    input: dict = field(default_factory=dict)


@dataclass
class _FakeMessage:
    content: list


# ---------------------------------------------------------------------------
# Format translators: Anthropic <-> OpenAI
# ---------------------------------------------------------------------------

def _to_openai_tools(tools: list[dict]) -> list[dict]:
    """Translate Anthropic tool schemas to OpenAI function format."""
    result = []
    for t in tools:
        result.append({
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": t["input_schema"],
            },
        })
    return result


def _to_openai_messages(messages: list[dict]) -> list[dict]:
    """Translate Anthropic-format messages to OpenAI format."""
    out = []
    for msg in messages:
        role = msg["role"]
        content = msg["content"]

        # Plain string content — passes through unchanged
        if isinstance(content, str):
            out.append({"role": role, "content": content})
            continue

        # List content — inspect block types
        if role == "assistant":
            text_parts = [b["text"] for b in content if b.get("type") == "text"]
            tool_uses = [b for b in content if b.get("type") == "tool_use"]
            oai_msg: dict = {
                "role": "assistant",
                "content": " ".join(text_parts) if text_parts else None,
            }
            if tool_uses:
                oai_msg["tool_calls"] = [
                    {
                        "id": tu["id"],
                        "type": "function",
                        "function": {
                            "name": tu["name"],
                            "arguments": json.dumps(tu["input"]),
                        },
                    }
                    for tu in tool_uses
                ]
            out.append(oai_msg)

        elif role == "user":
            # Could be tool_result blocks or plain content
            tool_results = [b for b in content if b.get("type") == "tool_result"]
            if tool_results:
                for tr in tool_results:
                    out.append({
                        "role": "tool",
                        "tool_call_id": tr["tool_use_id"],
                        "content": tr["content"],
                    })
            else:
                # Non-tool user content (shouldn't normally happen mid-loop)
                text = " ".join(b.get("text", "") for b in content if b.get("type") == "text")
                out.append({"role": "user", "content": text})

    return out


_STOP_REASON_MAP = {
    "stop": "end_turn",
    "tool_calls": "tool_use",
    "length": "max_tokens",
}

# Default arguments to inject when a model omits required fields
_ARG_DEFAULTS: dict[str, dict] = {
    "list_dir": {"path": "."},
    "run_tests": {},
}


def _extract_json_tool_call(content: str) -> dict | None:
    """
    Some local models emit tool calls as JSON in content rather than via the
    tool_calls API.  Scan for the first valid JSON object containing "name".
    Handles nested braces correctly by tracking depth.
    """
    i = 0
    while i < len(content):
        if content[i] != '{':
            i += 1
            continue
        # Walk forward tracking brace depth, skipping strings
        depth = 0
        in_str = False
        esc = False
        j = i
        while j < len(content):
            c = content[j]
            if esc:
                esc = False
            elif c == '\\' and in_str:
                esc = True
            elif c == '"':
                in_str = not in_str
            elif not in_str:
                if c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                    if depth == 0:
                        candidate = content[i:j + 1]
                        try:
                            data = json.loads(candidate)
                            if isinstance(data, dict) and "name" in data:
                                return data
                        except json.JSONDecodeError:
                            pass
                        break
            j += 1
        i += 1
    return None


def _parse_ollama_response(resp) -> tuple[_FakeMessage, str, int, int]:
    """Parse an OpenAI-format response into normalised blocks + metadata."""
    choice = resp.choices[0]
    msg = choice.message
    stop_reason = _STOP_REASON_MAP.get(choice.finish_reason or "stop", "end_turn")

    blocks: list = []
    if msg.tool_calls:
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments)
            except (json.JSONDecodeError, TypeError):
                args = {}
            blocks.append(_ToolUseBlock(
                id=tc.id,
                name=tc.function.name,
                input=args,
            ))
    elif msg.content:
        # Fallback: model emitted tool call as JSON in content instead of tool_calls API
        parsed = _extract_json_tool_call(msg.content)
        if parsed:
            name = parsed["name"]
            args = parsed.get("arguments", parsed.get("parameters", {}))
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            # inject defaults for any missing required args
            for k, v in _ARG_DEFAULTS.get(name, {}).items():
                args.setdefault(k, v)
            blocks.append(_ToolUseBlock(
                id=f"call_{name}_0",
                name=name,
                input=args,
            ))
            stop_reason = "tool_use"
        else:
            blocks.append(_TextBlock(text=msg.content))

    in_tok = resp.usage.prompt_tokens if resp.usage else 0
    out_tok = resp.usage.completion_tokens if resp.usage else 0
    return _FakeMessage(content=blocks), stop_reason, in_tok, out_tok


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

@dataclass
class LLMResponse:
    message: object
    input_tokens: int
    output_tokens: int
    cost_usd: float
    stop_reason: str


class LLM:
    def __init__(self, model: str = PATCHCREW_MODEL):
        self.model = model
        self.provider = PATCHCREW_PROVIDER

        if self.provider == "ollama":
            from openai import OpenAI
            self._client = OpenAI(base_url=PATCHCREW_OLLAMA_URL, api_key="ollama")
        else:
            self._client = Anthropic()

    def chat(
        self,
        messages: list[dict],
        system: str,
        tools: list[dict],
        max_tokens: int = 4096,
    ) -> LLMResponse:
        if self.provider == "ollama":
            return self._chat_ollama(messages, system, tools, max_tokens)
        return self._chat_anthropic(messages, system, tools, max_tokens)

    def _chat_anthropic(self, messages, system, tools, max_tokens) -> LLMResponse:
        resp = self._client.messages.create(
            model=self.model,
            system=system,
            messages=messages,
            tools=tools,
            max_tokens=max_tokens,
        )
        in_tok = resp.usage.input_tokens
        out_tok = resp.usage.output_tokens
        return LLMResponse(
            message=resp,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=_compute_cost(self.model, in_tok, out_tok),
            stop_reason=resp.stop_reason,
        )

    def _chat_ollama(self, messages, system, tools, max_tokens) -> LLMResponse:
        ollama_suffix = (
            "\n\nIMPORTANT: You MUST use the tools provided — do NOT describe changes "
            "in plain text. Always call list_dir(\".\") first to explore the repo, "
            "then read and edit files using the tools. Never explain a fix without "
            "applying it via str_replace_edit."
        )
        oai_messages = [{"role": "system", "content": system + ollama_suffix}] + _to_openai_messages(messages)
        oai_tools = _to_openai_tools(tools)

        resp = self._client.chat.completions.create(
            model=self.model,
            messages=oai_messages,
            tools=oai_tools,
            tool_choice="auto",
            max_tokens=max_tokens,
        )
        fake_msg, stop_reason, in_tok, out_tok = _parse_ollama_response(resp)
        return LLMResponse(
            message=fake_msg,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=0.0,
            stop_reason=stop_reason,
        )
