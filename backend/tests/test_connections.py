
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.conversation.context import Business
from app.api import transfer

ORIGIN = {"origin":"http://localhost:3000"}


def test_business_selection_and_replay():
    with TestClient(create_app()) as c:
        sid=c.post("/api/v1/sessions").json()["session_id"]
        async def publish(phone):
            async with c.app.state.sessions.turn(sid) as session:
                row=Business(business_id="test:1",name="Fictional studio",phone=phone,
                             field_sources={"phone":["https://example.org/fixture"]})
                session.context.publish([row])
                return str(session.context.snapshot_id)
        url=f"/api/v1/sessions/{sid}/connections"
        args={"method":"copy","business_id":"test:1","snapshot":c.portal.call(publish,"911")}
        assert c.post(url,json=args).status_code==422
        args["snapshot"]=c.portal.call(publish,"+12025550123")
        assert c.post(url,json={**args,"phone":"+12025550124"}).status_code==422
        assert c.post(url,json={**args,"business_id":"fake"}).status_code==422
        def prepare():
            return c.post(url,json=args).json()["ticket"]
        body={"ticket":prepare(),"confirm":False}
        assert c.post(url+"/confirm",json=body).status_code==422
        body["confirm"]=True
        assert c.post(url+"/confirm",json=body).json()["phone"]=="+12025550123"
        assert c.post(url+"/confirm",json=body).status_code==409
        body["ticket"]=prepare()
        c.portal.call(publish,"+12025550124")
        assert c.post(url+"/confirm",json=body).status_code==409
        c.delete("/api/v1/sessions/"+sid)


def test_private_receiver_and_rejection():
    from starlette.websockets import WebSocketDisconnect
    with TestClient(create_app()) as c:
        assert c.post("/api/v1/transfers",json={"confirm":False}).status_code==422
        keys=c.post("/api/v1/transfers",json={"confirm":True}).json()
        def join(ws,role,key):
            ws.send_json({"role":role,"key":key,"room":keys["room"]})
            return ws.receive_json()["type"]
        with c.websocket_connect("/ws/transfer",headers=ORIGIN) as bad:
            with pytest.raises(WebSocketDisconnect):
                join(bad,"receiver",keys["caller"])
        with c.websocket_connect("/ws/transfer",headers=ORIGIN) as caller:
            assert join(caller,"caller",keys["caller"])=="waiting"
            with c.websocket_connect("/ws/transfer",headers=ORIGIN) as duplicate:
                assert join(duplicate,"caller",keys["caller"])=="busy"
            with c.websocket_connect("/ws/transfer",headers=ORIGIN) as receiver:
                assert join(receiver,"receiver",keys["receiver"])=="waiting"
                assert receiver.receive_json()["type"]=="incoming"
                receiver.send_json({"type":"reject"})
                assert caller.receive_json()["type"]=="rejected"
        assert not c.app.state.transfers


def test_unanswered_transfer_expires(monkeypatch):
    monkeypatch.setattr(transfer,"INVITE_SECONDS",0.3)
    with TestClient(create_app()) as c:
        keys=c.post("/api/v1/transfers",json={"confirm":True}).json()
        with c.websocket_connect("/ws/transfer",headers=ORIGIN) as ws:
            ws.send_json({"room":keys["room"],"role":"caller","key":keys["caller"]})
            assert ws.receive_json()["type"]=="waiting"
            assert ws.receive_json()["type"]=="timeout"
        assert not c.app.state.transfers
