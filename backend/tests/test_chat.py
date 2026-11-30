import asyncio
import json
import os
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.groq import GroqProvider
from app.ai.provider import ProviderError
from app.config.settings import Settings
from app.main import create_app
from app.schemas.chat import ChatRequest


def payload():
    return {
        **{field: str(uuid4()) for field in ("request_id", "generation_id", "session_id")},
        "language": "ta-IN", "messages": [{"role": "user", "content": "வணக்கம்"}],
    }


def provider(transport, **overrides):
    settings = Settings(postgres_password="tests", **{"groq_api_key": "mock-key", **overrides})
    client = httpx.AsyncClient(base_url="https://groq.example/", transport=httpx.MockTransport(transport))
    return GroqProvider(settings, client)


def test_multilingual_stream():
    async def run():
        def mocked(request):
            body = json.loads(request.content)
            assert body["stream"]
            assert body["model"] == "openai/gpt-oss-20b"
            assert "Tamil" in body["messages"][0]["content"]
            wire = [
                {"choices": [{"delta": {"reasoning": "private"}}]},
                {"choices": [{"delta": {"content": "வணக்கம்"}}]},
                {"choices": [{"delta": {"content": "!"}}]},
            ]
            return httpx.Response(200, text="".join("data: " + json.dumps(item) + "\n\n" for item in wire)
                                  + "data: [DONE]\n\n")

        groq = provider(mocked)
        async with groq.client:
            assert [item async for item in groq.stream(ChatRequest.model_validate(payload()))] == ["வணக்கம்", "!"]

    asyncio.run(run())


@pytest.mark.parametrize("status,settings,code", [
    (200, {"groq_api_key": ""}, "missing_api_key"),
    (401, {}, "invalid_api_key"),
    (429, {}, "provider_rate_limit"),
    (404, {}, "unsupported_model"),
    (200, {"groq_llm_model": "unknown"}, "unsupported_model"),
    (503, {}, "provider_error"),
])
def test_provider_errors(status, settings, code):
    async def run():
        groq = provider(lambda _: httpx.Response(status, headers={"Retry-After": "9"}), **settings)
        async with groq.client:
            with pytest.raises(ProviderError) as failure:
                async for _ in groq.stream(ChatRequest.model_validate(payload())):
                    pass
            assert failure.value.code == code
            if status == 429:
                assert failure.value.retry_after == 9

    asyncio.run(run())


def test_timeout():
    async def stalled(_):
        await asyncio.sleep(10)

    async def run():
        groq = provider(stalled, groq_timeout_seconds=0.02)
        async with groq.client:
            with pytest.raises(ProviderError, match="too long"):
                async for _ in groq.stream(ChatRequest.model_validate(payload())):
                    pass

    asyncio.run(run())


def test_explicit_fallback_and_model_status():
    async def run():
        requested = []

        def mocked(request):
            if request.method == "GET":
                return httpx.Response(200, json={"data": [{"id": "openai/gpt-oss-20b"}]})
            requested.append(json.loads(request.content)["model"])
            if len(requested) == 1:
                return httpx.Response(404)
            return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"Hi"}}]}\n\ndata: [DONE]\n\n')

        groq = provider(mocked, groq_fallback_model="openai/gpt-oss-120b")
        async with groq.client:
            await groq.check()
            assert [item async for item in groq.stream(ChatRequest.model_validate(payload()))] == ["Hi"]
            assert requested == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]

    asyncio.run(run())


class DemoLLM:
    async def classify(self, session, message):
        from app.conversation.context import Decision
        return Decision(kind="follow_up")

    cancelled = False

    async def stream(self, request):
        try:
            yield "வணக்கம்"
            if request.messages[-1].content == "stall":
                await asyncio.sleep(100)
            yield "!"
        finally:
            self.cancelled = True


def test_routes_and_cancellation():
    app = create_app(Settings(postgres_password="tests", groq_api_key=""))
    with TestClient(app) as client:
        assert client.get("/api/v1/providers/status").json()["code"] == "missing_api_key"
        request = payload()
        request["session_id"] = client.post("/api/v1/sessions").json()["session_id"]
        response = client.post("/api/v1/chat", json=request)
        assert json.loads(response.text.splitlines()[-1])["code"] == "missing_api_key"
        demo = DemoLLM()
        app.state.llm = demo
        response = client.post("/api/v1/chat", json=request)
        data = [json.loads(line) for line in response.text.splitlines()]
        assert [event["type"] for event in data] == ["started", "delta", "delta", "done"]
        assert all(event["request_id"] == request["request_id"] for event in data)
        assert client.post("/api/v1/chat", json={**request, "messages": []}).status_code == 422
        assert client.post("/api/v1/chat", content="x" * 65537).status_code == 413
        demo.cancelled = False
        request["messages"][0]["content"] = "stall"
        with client.websocket_connect("/ws/chat") as socket:
            socket.send_json({"type": "start", **request})
            assert socket.receive_json()["type"] == "started"
            assert socket.receive_json()["text"] == "வணக்கம்"
            socket.send_json({"type": "cancel", **{key: request[key] for key in ("request_id", "generation_id")}})
            assert socket.receive_json()["type"] == "cancelled"
            assert demo.cancelled

        for _ in range(5):
            request["messages"][0]["content"] = "hello"
            client.post("/api/v1/chat", json=request)
        assert client.post("/api/v1/chat", json=request).json()["code"] == "session_rate_limit"


@pytest.mark.skipif(os.getenv("RUN_GROQ_LIVE") != "1", reason="explicitly opt in to Groq usage")
def test_live_groq():
    async def run():
        settings = Settings(postgres_password="tests")
        if not settings.groq_api_key.get_secret_value().strip():
            pytest.fail("RUN_GROQ_LIVE requires GROQ_API_KEY")
        async with httpx.AsyncClient(base_url="https://api.groq.com/openai/v1/", timeout=10) as client:
            groq = GroqProvider(settings, client)
            await groq.check()
            request = {**payload(), "language": "en-IN",
                       "messages": [{"role": "user", "content": "Reply with one short greeting."}]}
            from app.conversation.context import Session
            decision = await groq.classify(Session(), "Find Nothing Phone 2a repair in Kelambakkam today.")
            assert decision.kind == "new_task"
            assert decision.patch.location
            assert "".join([chunk async for chunk in groq.stream(ChatRequest.model_validate(request))]).strip()

    asyncio.run(run())
