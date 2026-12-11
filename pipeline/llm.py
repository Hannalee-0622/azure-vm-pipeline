"""
The only place that knows about a language model service.

The rest of the code needs an object with a `name` and `write(system, prompt) -> Reply`.
Another provider means one more class here and one more line in MODELS; tests pass in a fake.
"""
import os
import time
from typing import NamedTuple

from common import ROOT

MODEL = "claude-haiku-5-5"  # change this line to use another model from MODELS

RETRIES = 2  # by the SDK, after network errors, rate limits and server errors
MAX_OUTPUT_TOKENS = 3000  # includes the model's thinking; also the most one call can cost


class Reply(NamedTuple):
    text: str
    input_tokens: int
    output_tokens: int
    seconds: float
    complete: bool  # False if the text was cut off or the model declined


class ModelError(Exception):
    """Carries only the kind of error, so nothing from the request can end up in a log.
    calls_maybe_billed: if the connection broke, the service may have answered (and charged) anyway."""

    def __init__(self, kind: str, calls_maybe_billed: int = 0):
        super().__init__(kind)
        self.calls_maybe_billed = calls_maybe_billed


class Claude:
    def __init__(self, name: str):
        # Imported here, so facts, checks and tests run without these packages or a key.
        import anthropic
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env", override=True)  # the key in .env wins over one set elsewhere
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise SystemExit("ANTHROPIC_API_KEY is not set in .env")
        self.name, self.errors = name, anthropic
        # A fixed address: the key is never sent to a server named in some other setting.
        # gzip only: the SDK fails to unpack Brotli answers when an old brotli package is installed, as in Anaconda.
        self.client = anthropic.Anthropic(api_key=key, base_url="https://api.anthropic.com", max_retries=RETRIES,
                                          default_headers={"Accept-Encoding": "gzip"})

    def write(self, system: str, prompt: str) -> Reply:
        t0 = time.time()
        try:
            r = self.client.messages.create(
                model=self.name, max_tokens=MAX_OUTPUT_TOKENS, system=system,
                output_config={"effort": "low"},  # copying facts needs little thinking; same for both models
                messages=[{"role": "user", "content": prompt}])
        except self.errors.APIStatusError as e:
            raise ModelError(f"{type(e).__name__} {e.status_code}") from None
        except self.errors.APIConnectionError as e:
            raise ModelError(type(e).__name__, RETRIES + 1) from None
        text = "".join(b.text for b in r.content if b.type == "text")  # replies can start with thinking blocks
        return Reply(text, r.usage.input_tokens, r.usage.output_tokens, time.time() - t0, r.stop_reason == "end_turn")


# class, then USD per million input and output tokens
# (platform.claude.com/docs/en/about-claude/pricing, read on 2026-12-12; Haiku's price is for prompts up to 100K tokens)
MODELS = {
    "claude-haiku-5-5": (Claude, 0.10, 0.50),
    "claude-sonnet-5-5": (Claude, 2.00, 10.00),
}


def cost(name: str, input_tokens: float, output_tokens: float) -> float:
    _, price_in, price_out = MODELS[name]
    return (input_tokens * price_in + output_tokens * price_out) / 1e6
