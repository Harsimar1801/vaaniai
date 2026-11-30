import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.config.settings import Settings
from app.main import create_app

@pytest.mark.parametrize("enabled,mode,expected", [
    (True,"host_dictation","host_dictation"), (False,"host_dictation","disabled"), (True,"disabled","disabled")])
def test_independent_host_mode(enabled, mode, expected):
    settings=Settings(postgres_password="test",wispr_enabled=enabled,wispr_integration_mode=mode,groq_api_key="")
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/input-options").json()=={"wispr_mode":expected,"stt_provider":"groq"}

def test_unsupported_server_mode():
    with pytest.raises(ValidationError):
        Settings(postgres_password="test",stt_provider="wispr")
