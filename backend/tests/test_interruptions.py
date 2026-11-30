import asyncio
import threading
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.conversation.context import Decision, Task
from app.main import create_app
from app.speech.transcription import Recognition


def test_multiple_interruptions_and_termination():
    entered = threading.Event()
    cancelled = threading.Event()

    class STT:
        calls = 0
        async def transcribe(self, *args):
            self.calls += 1
            if self.calls == 1:
                entered.set()
                try:
                    await asyncio.sleep(60)
                except asyncio.CancelledError:
                    cancelled.set()
                    # Simulate an upstream adapter that still returns after cancellation.
                    return Recognition(text="obsolete transcript")
            return Recognition(text="new request")

    class LLM:
        async def classify(self, session, message):
            assert message == "new request"
            return Decision(kind="modify", patch=Task(budget_inr=3000))

        async def stream(self, request):
            yield "First words. The remainder."
            if stt.calls in (2, 4):
                await asyncio.sleep(60)

    app = create_app(Settings(postgres_password="tests"))
    with TestClient(app) as client:
        stt = STT()
        app.state.stt, app.state.llm = stt, LLM()
        session = client.post("/api/v1/sessions").json()["session_id"]
        with client.websocket_connect("/ws/voice") as ws:
            ws.send_json({"type":"join","session_id":session})
            assert ws.receive_json()["type"] == "session_started"
            previous = None
            for version in range(1, 5):
                generation = str(uuid4())
                def command(kind):
                    ws.send_json({"type":kind, "generation_id":generation, "version":version,
                                  "previous_generation":previous,"played_chars":5})
                def receive(kind):
                    message = ws.receive_json()
                    assert (message["generation_id"],message["type"]) == (generation,kind)
                    return message
                command("speech_started")
                receive("speech_started")
                ws.send_bytes(bytes(640))
                receive("audio_received")
                command("speech_ended")
                receive("speech_ended")
                receive("processing")
                if version == 1:
                    assert entered.wait(2)
                else:
                    assert cancelled.is_set()
                    receive("transcription")
                    assert receive("ai_response")["text"].startswith("First")
                    if version == 3:
                        assert receive("ai_response")["final"]
                    if version == 4:
                        state = client.get("/api/v1/sessions/" + session).json()
                        assert state["transcript"][-3]["content"] == "First"
                        assert state["context"]["task"]["budget_inr"] == 3000
                        command("end")
                        receive("session_ended")
                previous = generation
        assert client.get("/api/v1/sessions/" + session).status_code == 404

def test_delayed_search_result_is_rejected_after_invalidation():
    from app.orchestration.interruption import GenerationOwner

    async def run():
        owner = GenerationOwner()
        entered = asyncio.Event()
        published = []

        async def synthetic_search():
            entered.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                return ["obsolete test fixture"]

        async def search_turn(token):
            published.extend(await owner.result(token, synthetic_search()))

        owner.start(search_turn)
        pending = owner.task
        await entered.wait()
        owner.invalidate()
        await asyncio.gather(pending, return_exceptions=True)
        assert pending.cancelled()
        assert published == []

    asyncio.run(run())
