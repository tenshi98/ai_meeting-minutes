"""Pruebas de integración del generador de minutas."""
import pytest
from fastapi.testclient import TestClient

from server.application import app
from server.dependencies import get_meeting_minutes_service, get_ollama_client
from server.services.ollama import OllamaRequestError


class FakeOllamaClient:
    """Doble del cliente de Ollama con respuesta o error configurables."""

    def __init__(self, reply: str = "texto simulado", error: Exception | None = None) -> None:
        self._reply = reply
        self._error = error

    def generate(self, prompt: str, fallback: str) -> str:
        if self._error is not None:
            raise self._error
        return self._reply


class FakeMeetingMinutesService:
    """Doble del servicio de minutas para probar el endpoint de audio."""

    def transcribe_audio(self, audio_bytes: bytes, filename: str) -> str:
        return "transcripción simulada"

    def generate(self, transcript: str) -> str:
        return "minutas simuladas"


@pytest.fixture(autouse=True)
def _clear_dependency_overrides():
    yield
    app.dependency_overrides.clear()


def build_client(ollama: FakeOllamaClient) -> TestClient:
    app.dependency_overrides[get_ollama_client] = lambda: ollama
    return TestClient(app)


def test_homepage_returns_html() -> None:
    with build_client(FakeOllamaClient()) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_static_assets_are_served() -> None:
    with build_client(FakeOllamaClient()) as client:
        assert client.get("/static/style.css").status_code == 200
        assert client.get("/static/script.js").status_code == 200


def test_minutes_return_generated_text() -> None:
    with build_client(FakeOllamaClient()) as client:
        response = client.post(
            "/meeting_minutes/",
            data={"transcript": "John: Q4 sales increased by 15%."},
        )
    assert response.status_code == 200
    assert response.json() == {"minutes": "texto simulado"}


def test_minutes_handle_ollama_failure() -> None:
    error = OllamaRequestError("conexión rechazada")
    with build_client(FakeOllamaClient(error=error)) as client:
        response = client.post(
            "/meeting_minutes/",
            data={"transcript": "John: Q4 sales increased by 15%."},
        )
    assert response.status_code == 500
    assert "Request to Ollama failed" in response.json()["detail"]


def test_minutes_require_transcript() -> None:
    with build_client(FakeOllamaClient()) as client:
        response = client.post("/meeting_minutes/", data={})
    assert response.status_code == 422


def test_audio_endpoint_transcribes_and_summarizes() -> None:
    app.dependency_overrides[get_meeting_minutes_service] = lambda: FakeMeetingMinutesService()
    with TestClient(app) as client:
        response = client.post(
            "/meeting_minutes/audio/",
            files={"file": ("meeting.wav", b"fake audio", "audio/wav")},
        )
    assert response.status_code == 200
    assert response.json() == {
        "transcript": "transcripción simulada",
        "minutes": "minutas simuladas",
    }


def test_audio_endpoint_rejects_unsupported_format() -> None:
    app.dependency_overrides[get_meeting_minutes_service] = lambda: FakeMeetingMinutesService()
    with TestClient(app) as client:
        response = client.post(
            "/meeting_minutes/audio/",
            files={"file": ("meeting.txt", b"not audio", "text/plain")},
        )
    assert response.status_code == 400
