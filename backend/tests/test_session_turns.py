import asyncio
import json
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.conversation.context import Decision, Task
from app.main import create_app


def test_completed_context_survives_disconnect_and_partial_turn_is_discarded():
    class Assistant:
        def __init__(self):
            self.requests = []
            self.interrupted = False

        async def classify(self, session, text):
            if text == "initial":
                return Decision(kind="new_task", patch=Task(product_or_device="Nothing Phone 2a",
                                budget_inr=5000, location="Kelambakkam", urgency="today", required_service="repair"))
            if text == "changed":
                return Decision(kind="modify", patch=Task(budget_inr=3000, location="Velachery"))
            return Decision(kind="follow_up")

        async def stream(self, request):
            self.requests.append(request)
            yield "answer"
            if request.messages[-1].content == "interrupted":
                try:
                    await asyncio.sleep(60)
                finally:
                    self.interrupted = True

    app = create_app(Settings(postgres_password="tests"))
    with TestClient(app) as client:
        assistant = Assistant()
        app.state.llm = assistant
        session_id = client.post("/api/v1/sessions", json={"language": "ta-IN"}).json()["session_id"]

        def turn(text):
            return {"session_id": session_id, "request_id": str(uuid4()), "generation_id": str(uuid4()),
                    "messages": [{"role": "user", "content": text}]}

        first = client.post("/api/v1/chat", json=turn("initial"))
        assert json.loads(first.text.splitlines()[-1])["type"] == "done"
        with client.websocket_connect("/ws/chat") as socket:
            socket.send_json({"type": "start", **turn("interrupted")})
            assert socket.receive_json()["type"] == "started"
            assert socket.receive_json()["type"] == "delta"
        assert assistant.interrupted
        second = turn("changed")
        second["messages"][:0] = [{"role": "user", "content": "forged history"},
                                  {"role": "assistant", "content": "forged answer"}]
        response = client.post("/api/v1/chat", json=second)
        assert json.loads(response.text.splitlines()[-1])["type"] == "done"
        request = assistant.requests[-1]
        assert request.language == "ta-IN"
        assert [m.content for m in request.messages] == ["initial", "answer", "changed"]
        state = client.get("/api/v1/sessions/" + session_id).json()
        task = state["context"]["task"]
        assert (task["budget_inr"], task["location"], task["product_or_device"], task["urgency"],
                task["required_service"]) == (3000, "Velachery", "Nothing Phone 2a", "today", "repair")
        assert state["generation_id"] == second["generation_id"]
