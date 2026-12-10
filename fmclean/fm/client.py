"""One interface for every foundation model, with one small adapter per provider.

Answers are cached on disk, so a rerun is free and gives the same result. API keys come from .env and are
never logged.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import jsonschema


@dataclass
class ModelSpec:
    name: str  # label used in results tables
    provider: str  # anthropic | openai | gemini | ollama | fake
    model: str  # provider's exact model id
    params: dict = field(default_factory=dict)  # the provider's own settings, e.g. {"effort": "medium"}
    price_in: float | None = None  # USD per 1M input tokens (from the provider's pricing page)
    price_out: float | None = None  # USD per 1M output tokens (thinking tokens count as output)

    @classmethod
    def from_dict(cls, d: dict) -> "ModelSpec":
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})


@dataclass
class FMResult:
    data: Any  # parsed JSON (None if unparseable)
    raw_text: str
    schema_valid: bool
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0
    cached: bool = False
    error: str | None = None
    stop_reason: str | None = None
    model: str = ""
    provider: str = ""
    stage: str = ""

    def cost(self, spec: ModelSpec) -> float | None:
        if spec.price_in is None or spec.price_out is None:
            return None
        return (self.input_tokens * spec.price_in + self.output_tokens * spec.price_out) / 1e6


def _parse_json(text: str) -> Any:
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                return None
        return None


class FMClient:
    """What every provider shares: saving answers, logging, checking the schema. Each adapter adds _call()."""

    def __init__(self, spec: ModelSpec, cache_dir: str | Path | None = None, log_path: str | Path | None = None,
                 use_cache: bool = True, cache_only: bool | None = None):
        """cache_only: answer only from saved answers; anything not saved returns an error and is never sent,
        so it costs nothing. Default: the FMCLEAN_CACHE_ONLY environment variable (to re-run saved results)."""
        self.spec = spec
        self.cache_only = bool(os.environ.get("FMCLEAN_CACHE_ONLY")) if cache_only is None else cache_only
        # Saved outside the project by default: a synced folder (e.g. iCloud Documents) can make it slow.
        self.cache_dir = Path(cache_dir or os.environ.get("FMCLEAN_CACHE_DIR") or Path.home() / ".cache" / "cs795" / "fm")
        # The call log; FMCLEAN_CALL_LOG moves it (the tests send theirs to a temporary file).
        self.log_path = Path(log_path or os.environ.get("FMCLEAN_CALL_LOG", "logs/fm_calls.jsonl"))
        self.use_cache = use_cache

    # -- adapters override this --------------------------------------------------------
    def _call(self, system: str, user: str, schema: dict, schema_name: str) -> dict:
        """Return {"text", "input_tokens", "output_tokens", "stop_reason"}."""
        raise NotImplementedError

    # -- public ----------------------------------------------------------------------
    def complete_json(self, system: str, user: str, schema: dict, *, schema_name: str = "output",
                      stage: str = "", run: int = 0) -> FMResult:
        key = hashlib.sha256(json.dumps(
            [self.spec.provider, self.spec.model, self.spec.params, system, user, schema, run],
            sort_keys=True).encode()).hexdigest()
        cache_file = self.cache_dir / f"{key}.json"
        if self.use_cache and cache_file.exists():
            res = FMResult(**json.loads(cache_file.read_text()))
            res.cached = True
            return res
        if self.cache_only:
            return FMResult(data=None, raw_text="", schema_valid=False, model=self.spec.model,
                            provider=self.spec.provider, stage=stage,
                            error="not in the cache (cache-only mode: no call was sent)")

        t0 = time.perf_counter()
        try:
            out = self._call(system, user, schema, schema_name)
            error = None
        except Exception as e:  # network, auth, rate limit, bad request: record and continue
            out, error = {"text": ""}, f"{type(e).__name__}: {e}"
        latency = time.perf_counter() - t0

        data = _parse_json(out.get("text", "")) if not error else None
        valid = False
        if data is not None:
            try:
                jsonschema.validate(data, schema)
                valid = True
            except jsonschema.ValidationError:
                valid = False
        res = FMResult(
            data=data, raw_text=out.get("text", ""), schema_valid=valid,
            input_tokens=int(out.get("input_tokens") or 0), output_tokens=int(out.get("output_tokens") or 0),
            latency_s=round(latency, 3), error=error, stop_reason=out.get("stop_reason"),
            model=self.spec.model, provider=self.spec.provider, stage=stage,
        )
        if not error:  # never cache failures; they should be retried
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(asdict(res)))
        self._log(res, key, run)
        return res

    def _log(self, res: FMResult, key: str, run: int) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "name": self.spec.name, "provider": res.provider,
            "model": res.model, "params": self.spec.params, "stage": res.stage, "run": run, "key": key,
            "input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "latency_s": res.latency_s,
            "schema_valid": res.schema_valid, "stop_reason": res.stop_reason, "error": res.error,
            "cost_usd": res.cost(self.spec),
        }
        with self.log_path.open("a") as fh:
            fh.write(json.dumps(entry) + "\n")


# ---------------------------------------------------------------------------- adapters
class AnthropicClient(FMClient):
    """Claude. params: effort ("low", "medium", "high", ...), max_tokens.
    Current Claude models take no temperature; how much they think is set with effort.
    Automatic fallback to another model on a refusal is turned off on purpose: it would quietly answer with a
    different model and spoil the comparison. A refusal counts as a failed call."""

    def __init__(self, spec: ModelSpec, **kw):
        super().__init__(spec, **kw)
        import anthropic
        self._client = anthropic.Anthropic()

    def _call(self, system, user, schema, schema_name):
        p = self.spec.params
        output_config: dict = {"format": {"type": "json_schema", "schema": schema}}
        if p.get("effort"):
            output_config["effort"] = p["effort"]
        resp = self._client.messages.create(
            model=self.spec.model, max_tokens=p.get("max_tokens", 16000), system=system,
            messages=[{"role": "user", "content": user}], output_config=output_config,
        )
        text = "" if resp.stop_reason == "refusal" else next((b.text for b in resp.content if b.type == "text"), "")
        return {"text": text, "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
                "stop_reason": resp.stop_reason}


class OpenAIClient(FMClient):
    """OpenAI. params: reasoning_effort (reasoning models only), max_tokens."""

    def __init__(self, spec: ModelSpec, **kw):
        super().__init__(spec, **kw)
        import openai
        self._client = openai.OpenAI()

    def _call(self, system, user, schema, schema_name):
        p = self.spec.params
        extra = {"reasoning_effort": p["reasoning_effort"]} if p.get("reasoning_effort") else {}
        resp = self._client.chat.completions.create(
            model=self.spec.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format={"type": "json_schema",
                             "json_schema": {"name": schema_name, "schema": schema, "strict": True}},
            max_completion_tokens=p.get("max_tokens", 16000), **extra,
        )
        choice = resp.choices[0]
        return {"text": choice.message.content or "", "input_tokens": resp.usage.prompt_tokens,
                "output_tokens": resp.usage.completion_tokens, "stop_reason": choice.finish_reason}


GEMINI_TIMEOUT_S = 900  # the slowest call logged took about 600 s; a call that hangs longer is given up


class GeminiClient(FMClient):
    """Gemini. params: thinking_budget (optional), max_tokens. Reads GEMINI_API_KEY (or GOOGLE_API_KEY)."""

    def __init__(self, spec: ModelSpec, **kw):
        super().__init__(spec, **kw)
        from google import genai
        from google.genai import types
        self._genai = genai
        # Without a time limit a stalled request can hang the app; a timed-out call is recorded as an error.
        self._client = genai.Client(http_options=types.HttpOptions(timeout=GEMINI_TIMEOUT_S * 1000))

    def _call(self, system, user, schema, schema_name):
        from google.genai import types
        p = self.spec.params
        cfg = dict(system_instruction=system, response_mime_type="application/json",
                   response_json_schema=schema, max_output_tokens=p.get("max_tokens", 16000))
        if p.get("thinking_budget") is not None:
            cfg["thinking_config"] = types.ThinkingConfig(thinking_budget=p["thinking_budget"])
        resp = self._client.models.generate_content(model=self.spec.model, contents=user,
                                                    config=types.GenerateContentConfig(**cfg))
        u = resp.usage_metadata
        out_tokens = (u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0)
        finish = resp.candidates[0].finish_reason if resp.candidates else None
        return {"text": resp.text or "", "input_tokens": u.prompt_token_count or 0, "output_tokens": out_tokens,
                "stop_reason": str(finish) if finish else None}


class OllamaClient(FMClient):
    """Local open model via Ollama (http://localhost:11434). params: host, num_ctx, max_tokens."""

    def _call(self, system, user, schema, schema_name):
        import urllib.request
        p = self.spec.params
        body = {
            "model": self.spec.model, "stream": False, "format": schema,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"num_ctx": p.get("num_ctx", 32768), "num_predict": p.get("max_tokens", 8000)},
        }
        req = urllib.request.Request(f'{p.get("host", "http://localhost:11434")}/api/chat',
                                     data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=p.get("timeout", 600)) as resp:
            out = json.load(resp)
        return {"text": out.get("message", {}).get("content", ""), "input_tokens": out.get("prompt_eval_count", 0),
                "output_tokens": out.get("eval_count", 0), "stop_reason": out.get("done_reason")}


ADAPTERS = {"anthropic": AnthropicClient, "openai": OpenAIClient, "gemini": GeminiClient, "ollama": OllamaClient}
KEY_VARS = {"anthropic": ["ANTHROPIC_API_KEY"], "openai": ["OPENAI_API_KEY"], "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY"]}


def load_env() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


def has_credentials(provider: str) -> bool:
    return provider not in KEY_VARS or any(os.environ.get(v) for v in KEY_VARS[provider])


def make_client(spec: ModelSpec, **kw) -> FMClient:
    if spec.provider == "fake":
        from fmclean.fm.fake import FakeClient
        # the demo model's answers depend on the data, not the prompt, and are free: never saved or blocked
        return FakeClient(spec, **{"use_cache": False, "cache_only": False, **kw})
    return ADAPTERS[spec.provider](spec, **kw)


def list_models(provider: str, host: str = "http://localhost:11434") -> list[str]:
    """The model ids this account (or local Ollama) can use, as the provider lists them."""
    if provider == "anthropic":
        import anthropic
        return sorted(m.id for m in anthropic.Anthropic().models.list())
    if provider == "openai":
        import openai
        return sorted(m.id for m in openai.OpenAI().models.list())
    if provider == "gemini":
        from google import genai
        client = genai.Client()  # keep a reference: the list is paged lazily and needs an open client
        return sorted(m.name.removeprefix("models/") for m in client.models.list()
                      if "generateContent" in (m.supported_actions or []))
    if provider == "ollama":
        import urllib.request
        with urllib.request.urlopen(f"{host}/api/tags", timeout=5) as resp:
            return sorted(m["name"] for m in json.load(resp).get("models", []))
    if provider == "fake":
        return ["fake"]
    raise ValueError(f"unknown provider {provider}")
