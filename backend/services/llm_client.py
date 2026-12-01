import json
import os
import threading
import time
from typing import Callable, Optional, TypeVar
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

T = TypeVar("T")

DEFAULT_FALLBACK_MODELS = [
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
]
DEFAULT_REQUEST_TIMEOUT_MS = 20_000
DEFAULT_COOLDOWN_SECONDS = 60.0
INVALID_KEY_COOLDOWN_SECONDS = 300.0


class LLMClient:
    """
    Resilient Gemini API client supporting ordered API-key rotation and
    per-key multi-model fallback without hidden nested SDK retries.
    """

    _cooldown_lock = threading.Lock()
    _pair_cooldowns: dict[tuple[str, str], float] = {}
    _key_cooldowns: dict[str, float] = {}

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_keys: Optional[list[str]] = None,
        models: Optional[list[str]] = None,
        timeout_ms: int = DEFAULT_REQUEST_TIMEOUT_MS,
    ):
        self.timeout_ms = timeout_ms
        self.api_keys = self._resolve_api_keys(api_key=api_key, api_keys=api_keys)
        self.models = self._resolve_models(models=models)
        self.model_name = self.models[0]
        self._clients: dict[str, genai.Client] = {}
        self.client = self._get_client(self.api_keys[0]) if self.api_keys else None

    @classmethod
    def clear_cooldowns(cls) -> None:
        """Clears cached key/model cooldowns (useful for testing or manual recovery)."""
        with cls._cooldown_lock:
            cls._pair_cooldowns.clear()
            cls._key_cooldowns.clear()

    @staticmethod
    def _resolve_api_keys(
        api_key: Optional[str], api_keys: Optional[list[str]]
    ) -> list[str]:
        if api_keys is not None:
            raw_keys = api_keys
        elif api_key is not None:
            raw_keys = [api_key]
        else:
            env_list = os.getenv("GEMINI_API_KEYS", "")
            raw_keys = [
                os.getenv("GEMINI_API_KEY", ""),
                os.getenv("GEMINI_API_KEY_2", ""),
                *[part.strip() for part in env_list.split(",")],
            ]

        unique_keys: list[str] = []
        for k in raw_keys:
            cleaned = (k or "").strip()
            if cleaned and cleaned not in unique_keys:
                unique_keys.append(cleaned)
        return unique_keys

    @staticmethod
    def _resolve_models(models: Optional[list[str]]) -> list[str]:
        if models:
            return [m.strip() for m in models if m and m.strip()]
        env_models = os.getenv("GEMINI_MODELS", "").strip()
        if env_models:
            parsed = [m.strip() for m in env_models.split(",") if m.strip()]
            if parsed:
                return parsed
        return list(DEFAULT_FALLBACK_MODELS)

    def _get_client(self, key: Optional[str]) -> genai.Client:
        cache_key = key or "__default__"
        if cache_key not in self._clients:
            # attempts=1 disables the SDK's hidden 5-attempt retry loop so
            # our model/key fallback runs immediately on 503/429/timeout.
            http_options = types.HttpOptions(
                timeout=self.timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=1),
            )
            self._clients[cache_key] = genai.Client(
                api_key=key,
                http_options=http_options,
            )
        return self._clients[cache_key]

    @staticmethod
    def _classify_failure(exc: Exception) -> tuple[bool, float]:
        """
        Classifies an API exception into (skip_entire_key, cooldown_seconds).
        Auth / invalid-key errors skip all remaining models on that key immediately.
        """
        status_code = getattr(exc, "code", None)
        msg = str(exc).upper()

        is_auth_error = (
            status_code in (401, 403)
            or "API_KEY_INVALID" in msg
            or "PERMISSION_DENIED" in msg
            or "UNAUTHENTICATED" in msg
        )
        if is_auth_error:
            return True, INVALID_KEY_COOLDOWN_SECONDS

        if status_code == 404 or "NOT_FOUND" in msg:
            return False, INVALID_KEY_COOLDOWN_SECONDS

        # 429 (quota/rate-limit), 503 (high demand), 5xx, timeouts, network errors
        if isinstance(exc, errors.APIError) or status_code in (408, 429, 500, 502, 503, 504):
            return False, DEFAULT_COOLDOWN_SECONDS

        return False, DEFAULT_COOLDOWN_SECONDS

    def _is_in_cooldown(self, key: str, model: str, now: float) -> bool:
        with self._cooldown_lock:
            if self._key_cooldowns.get(key, 0.0) > now:
                return True
            if self._pair_cooldowns.get((key, model), 0.0) > now:
                return True
        return False

    def _record_failure(
        self, key: str, model: str, skip_key: bool, cooldown_seconds: float
    ) -> None:
        expires_at = time.monotonic() + cooldown_seconds
        with self._cooldown_lock:
            if skip_key:
                self._key_cooldowns[key] = expires_at
            else:
                self._pair_cooldowns[(key, model)] = expires_at

    def _run_with_fallback(self, operation: Callable[[genai.Client, str], T]) -> T:
        keys = self.api_keys or [None]
        now = time.monotonic()

        # Prefer active (non-cooldown) pairs first; if every pair is in cooldown,
        # ignore cooldowns so the request still probes all keys and models once.
        has_active_pair = any(
            not self._is_in_cooldown(key or "__default__", model, now)
            for key in keys
            for model in self.models
        )

        last_exc: Optional[Exception] = None
        for key_idx, key in enumerate(keys):
            key_id = key or "__default__"
            if has_active_pair:
                with self._cooldown_lock:
                    if self._key_cooldowns.get(key_id, 0.0) > now:
                        continue

            client = self._get_client(key)
            for model in self.models:
                if has_active_pair and self._is_in_cooldown(key_id, model, now):
                    continue

                try:
                    return operation(client, model)
                except Exception as exc:
                    last_exc = exc
                    skip_key, cooldown = self._classify_failure(exc)
                    self._record_failure(key_id, model, skip_key, cooldown)
                    print(
                        f"[LLMClient] key#{key_idx + 1} model={model} failed "
                        f"({type(exc).__name__}: {str(exc)[:140]}), falling back..."
                    )
                    if skip_key:
                        break

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No Gemini API keys or models configured.")

    def generate_structured_output(
        self,
        prompt: str,
        response_schema: type[BaseModel],
        system_instruction: Optional[str] = None,
    ) -> str:
        """
        Calls Gemini and enforces a structured JSON output, rotating across
        fallback models and backup API keys if a model or key is unavailable.
        """
        schema_description = json.dumps(response_schema.model_json_schema(), indent=2)
        full_prompt = (
            f"{prompt}\n\n"
            f"You MUST respond ONLY with a valid JSON object that strictly conforms to this schema:\n"
            f"```json\n{schema_description}\n```\n"
            f"Do not include any explanation or markdown formatting — return the raw JSON object only."
        )

        config_args: dict = {
            "response_mime_type": "application/json",
            "temperature": 0.2,
        }
        if system_instruction:
            config_args["system_instruction"] = system_instruction

        config = types.GenerateContentConfig(**config_args)

        def _invoke(client: genai.Client, model: str) -> str:
            response = client.models.generate_content(
                model=model,
                contents=full_prompt,
                config=config,
            )
            if not response.text:
                raise ValueError(f"Empty response from model {model}")
            return response.text

        return self._run_with_fallback(_invoke)

    def generate_chat_stream(
        self, messages: list[dict], system_instruction: Optional[str] = None
    ):
        """
        Generates a streaming response using Gemini's generate_content_stream,
        with key/model fallback before the first chunk is yielded.
        """
        contents = []
        for msg in messages:
            content_str = msg.get("content", "").strip()
            if not content_str:
                continue
            role = "model" if msg["role"] == "assistant" else "user"
            contents.append(
                types.Content(role=role, parts=[types.Part.from_text(text=content_str)])
            )

        while contents and contents[0].role == "model":
            contents.pop(0)

        if not contents:
            return

        config_args: dict = {}
        if system_instruction:
            config_args["system_instruction"] = system_instruction

        config = types.GenerateContentConfig(**config_args)

        def _open_stream(client: genai.Client, model: str):
            stream = client.models.generate_content_stream(
                model=model,
                contents=contents,
                config=config,
            )
            iterator = iter(stream)
            first_text = None
            for chunk in iterator:
                if chunk.text:
                    first_text = chunk.text
                    break
            return first_text, iterator

        first_text, iterator = self._run_with_fallback(_open_stream)
        if first_text:
            yield first_text
        for chunk in iterator:
            if chunk.text:
                yield chunk.text
