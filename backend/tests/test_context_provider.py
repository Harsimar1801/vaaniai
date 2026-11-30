import asyncio
import json

import httpx
import pytest

from app.ai.groq import GroqProvider
from app.ai.provider import ProviderError
from app.config.settings import Settings
from app.conversation.context import Session


@pytest.mark.parametrize("patch,valid", [({"budget_inr": 3000, "location": "Velachery"}, True),
                                         ({"budget_inr": -30}, False), ({"invented_field": "x"}, False)])
def test_classifier_validates_partial_update(patch, valid):
    async def run():
        def mocked(request):
            data = json.loads(request.content)
            assert data["response_format"]["type"] == "json_object"
            content = json.dumps({"kind": "modify", "patch": patch})
            return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

        async with httpx.AsyncClient(base_url="https://groq.example/", transport=httpx.MockTransport(mocked)) as client:
            provider = GroqProvider(Settings(postgres_password="test", groq_api_key="test"), client)
            if valid:
                decision = await provider.classify(Session(), "Change the budget and locality")
                assert decision.patch.model_dump(exclude_unset=True) == patch
            else:
                with pytest.raises(ProviderError) as failure:
                    await provider.classify(Session(), "Change the budget and locality")
                assert failure.value.code == "invalid_context"

    asyncio.run(run())


def test_spoken_place_keeps_heard_form_and_discards_added_city():
    async def run():
        def mocked(request):
            content = json.dumps({"kind":"place", "query":"Kaylambakkum, Chennai",
                                  "alternate":"Kelambakkam, Chennai"})
            return httpx.Response(200, json={"choices":[{"message":{"content":content}}]})

        async with httpx.AsyncClient(base_url="https://groq.example/", transport=httpx.MockTransport(mocked)) as client:
            provider = GroqProvider(Settings(postgres_password="test", groq_api_key="test"), client)
            result = await provider.spoken_place("Kaylambakkum")
            assert result.query == "Kaylambakkum" and result.alternate is None

    asyncio.run(run())
