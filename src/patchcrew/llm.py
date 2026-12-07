"""
Thin wrapper around the Anthropic SDK.

Model is selected by PATCHCREW_MODEL env var (default: claude-sonnet-4-6).
Tracks token usage and computes USD cost per call.
"""
import os
from dataclasses import dataclass

from anthropic import Anthropic

PATCHCREW_MODEL = os.environ.get("PATCHCREW_MODEL", "claude-sonnet-4-6")

# (input_per_1M_USD, output_per_1M_USD)
_PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-4-6": (3.00, 15.00),
    "claude-haiku-4-5-20251001": (0.80, 4.00),
    "claude-opus-4-7": (15.00, 75.00),
}
_DEFAULT_PRICE = (3.00, 15.00)


def _compute_cost(model: str, in_tokens: int, out_tokens: int) -> float:
    in_p, out_p = _PRICES.get(model, _DEFAULT_PRICE)
    return (in_tokens * in_p + out_tokens * out_p) / 1_000_000


@dataclass
class LLMResponse:
    message: object       # raw anthropic.types.Message
    input_tokens: int
    output_tokens: int
    cost_usd: float
    stop_reason: str


class LLM:
    def __init__(self, model: str = PATCHCREW_MODEL):
        self.model = model
        self._client = Anthropic()

    def chat(
        self,
        messages: list[dict],
        system: str,
        tools: list[dict],
        max_tokens: int = 4096,
    ) -> LLMResponse:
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
