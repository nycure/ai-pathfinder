import os
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest
from pydantic import BaseModel
from services.llm_client import LLMClient


class DummyUserSchema(BaseModel):
    name: str
    age: int
    is_student: bool


@pytest.fixture(autouse=True)
def reset_llm_cooldowns():
    LLMClient.clear_cooldowns()
    yield
    LLMClient.clear_cooldowns()


def test_model_fallback_on_key1():
    """Falls back to second model on Key 1 when first model returns 503."""
    calls = []

    def fake_client_factory(api_key=None, http_options=None):
        client = MagicMock()

        def generate_content(model, contents, config):
            calls.append((api_key, model))
            if model == "m1":
                raise RuntimeError("503 UNAVAILABLE")
            return SimpleNamespace(
                text=json.dumps({"name": "John", "age": 25, "is_student": True})
            )

        client.models.generate_content.side_effect = generate_content
        return client

    with patch("services.llm_client.genai.Client", side_effect=fake_client_factory):
        llm = LLMClient(api_keys=["key-1", "key-2"], models=["m1", "m2", "m3"])
        res = llm.generate_structured_output("extract", DummyUserSchema)

    assert json.loads(res)["name"] == "John"
    assert calls == [("key-1", "m1"), ("key-1", "m2")]


def test_key_fallback_then_model_fallback_when_key1_exhausted():
    """When all models on Key 1 fail (e.g. quota exhausted), falls back to Key 2 and runs model fallback."""
    calls = []

    def fake_client_factory(api_key=None, http_options=None):
        client = MagicMock()

        def generate_content(model, contents, config):
            calls.append((api_key, model))
            if api_key == "key-1":
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            if api_key == "key-2" and model == "m1":
                raise RuntimeError("503 UNAVAILABLE")
            return SimpleNamespace(
                text=json.dumps({"name": "Alice", "age": 30, "is_student": False})
            )

        client.models.generate_content.side_effect = generate_content
        return client

    with patch("services.llm_client.genai.Client", side_effect=fake_client_factory):
        llm = LLMClient(api_keys=["key-1", "key-2"], models=["m1", "m2", "m3"])
        res = llm.generate_structured_output("extract", DummyUserSchema)

    assert json.loads(res)["name"] == "Alice"
    assert calls == [
        ("key-1", "m1"),
        ("key-1", "m2"),
        ("key-1", "m3"),
        ("key-2", "m1"),
        ("key-2", "m2"),
    ]


def test_auth_error_immediately_switches_to_backup_key():
    """401/API_KEY_INVALID skips remaining models on Key 1 and immediately switches to Key 2."""
    calls = []

    def fake_client_factory(api_key=None, http_options=None):
        client = MagicMock()

        def generate_content(model, contents, config):
            calls.append((api_key, model))
            if api_key == "key-1":
                raise RuntimeError("401 API_KEY_INVALID")
            return SimpleNamespace(
                text=json.dumps({"name": "Bob", "age": 22, "is_student": True})
            )

        client.models.generate_content.side_effect = generate_content
        return client

    with patch("services.llm_client.genai.Client", side_effect=fake_client_factory):
        llm = LLMClient(api_keys=["key-1", "key-2"], models=["m1", "m2"])
        res = llm.generate_structured_output("extract", DummyUserSchema)

    assert json.loads(res)["name"] == "Bob"
    assert calls == [("key-1", "m1"), ("key-2", "m1")]


def test_chat_stream_fallback_across_key_and_model():
    """Streaming chat also falls back across keys and models before yielding first chunk."""
    calls = []

    def fake_client_factory(api_key=None, http_options=None):
        client = MagicMock()

        def generate_content_stream(model, contents, config):
            calls.append((api_key, model))
            if api_key == "key-1":
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            if model == "m1":
                raise RuntimeError("503 UNAVAILABLE")
            return iter([SimpleNamespace(text="Hello "), SimpleNamespace(text="world!")])

        client.models.generate_content_stream.side_effect = generate_content_stream
        return client

    with patch("services.llm_client.genai.Client", side_effect=fake_client_factory):
        llm = LLMClient(api_keys=["key-1", "key-2"], models=["m1", "m2"])
        chunks = list(llm.generate_chat_stream([{"role": "user", "content": "Hi"}]))

    assert "".join(chunks) == "Hello world!"
    assert calls == [("key-1", "m1"), ("key-1", "m2"), ("key-2", "m1"), ("key-2", "m2")]


@pytest.mark.skipif(not os.environ.get("GEMINI_API_KEY"), reason="GEMINI_API_KEY not set")
def test_llm_client_structured_output():
    client = LLMClient()

    prompt = "Extract the following information: John is 25 years old and he is a student."
    system_instruction = "You are a helpful data extraction assistant."

    response_text = client.generate_structured_output(
        prompt=prompt,
        response_schema=DummyUserSchema,
        system_instruction=system_instruction,
    )

    data = json.loads(response_text)

    assert data["name"] == "John"
    assert data["age"] == 25
    assert data["is_student"] is True
