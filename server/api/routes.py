"""Rutas HTTP del generador de minutas.

Expone la página de inicio, la generación de minutas a partir de texto y la
transcripción opcional de audio. La lógica se delega en
:class:`server.services.meeting_minutes.MeetingMinutesService`.
"""
import logging
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from server.config import get_settings
from server.dependencies import MeetingMinutesServiceDep, SettingsDep
from server.schemas.responses import AudioMinutesResponse, MeetingMinutesResponse
from server.services.meeting_minutes import TranscriptionError
from server.services.ollama import OllamaRequestError, OllamaResponseError

logger = logging.getLogger(__name__)

router = APIRouter()
"""Enrutador con los endpoints públicos del servicio."""

ALLOWED_AUDIO_SUFFIXES = {".wav", ".aiff", ".aif", ".flac"}
"""Formatos que SpeechRecognition puede leer sin conversores externos."""


@router.get("/", response_class=FileResponse, summary="Sirve la interfaz web")
def serve_homepage() -> FileResponse:
    """Devuelve el archivo ``static/index.html``."""
    settings = get_settings()
    return FileResponse(settings.static_dir / "index.html")


def _generate_minutes(service: MeetingMinutesServiceDep, transcript: str) -> str:
    """Genera minutas y traduce los errores de Ollama a HTTP 500."""
    try:
        return service.generate(transcript)
    except OllamaRequestError as exc:
        logger.error("Fallo al contactar con Ollama: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=f"Request to Ollama failed: {exc}",
        ) from exc
    except OllamaResponseError as exc:
        logger.error("Respuesta inválida de Ollama: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post(
    "/meeting_minutes/",
    response_model=MeetingMinutesResponse,
    summary="Genera minutas a partir de una transcripción",
)
def generate_minutes(
    service: MeetingMinutesServiceDep,
    transcript: Annotated[str, Form(description="Transcripción de la reunión.")],
) -> MeetingMinutesResponse:
    """Genera minutas estructuradas a partir de una transcripción."""
    return MeetingMinutesResponse(minutes=_generate_minutes(service, transcript))


@router.post(
    "/meeting_minutes/audio/",
    response_model=AudioMinutesResponse,
    summary="Transcribe un audio y genera minutas",
)
async def generate_minutes_from_audio(
    service: MeetingMinutesServiceDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File(description="Audio de la reunión (WAV, AIFF o FLAC).")],
) -> AudioMinutesResponse:
    """Transcribe el audio y genera las minutas en una sola petición.

    :raises fastapi.HTTPException: ``400`` si el formato no es compatible;
        ``413`` si el archivo supera el límite; ``500`` si falla la
        transcripción o la comunicación con Ollama.
    """
    suffix = "." + (file.filename or "").rsplit(".", 1)[-1].lower()
    if suffix not in ALLOWED_AUDIO_SUFFIXES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio format. Use WAV, AIFF or FLAC.",
        )

    audio_bytes = await file.read()
    limit = settings.max_audio_mb * 1024 * 1024
    if len(audio_bytes) > limit:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file exceeds the {settings.max_audio_mb} MB limit.",
        )

    try:
        transcript = service.transcribe_audio(audio_bytes, file.filename or "audio.wav")
    except TranscriptionError as exc:
        logger.error("Fallo al transcribir el audio: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return AudioMinutesResponse(
        transcript=transcript,
        minutes=_generate_minutes(service, transcript),
    )
