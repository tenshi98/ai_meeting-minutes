"""Modelos de respuesta del generador de minutas."""
from pydantic import BaseModel, Field


class MeetingMinutesResponse(BaseModel):
    """Minutas generadas a partir de un texto."""

    minutes: str = Field(..., description="Minutas estructuradas generadas por Ollama.")


class AudioMinutesResponse(BaseModel):
    """Transcripción y minutas generadas a partir de un audio."""

    transcript: str = Field(..., description="Transcripción del audio.")
    minutes: str = Field(..., description="Minutas estructuradas generadas por Ollama.")
