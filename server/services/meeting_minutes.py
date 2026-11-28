"""Lógica de dominio: minutas de reunión y transcripción de audio."""
import tempfile
from pathlib import Path

from server.services.ollama import OllamaClient


class TranscriptionError(Exception):
    """No se pudo transcribir el audio."""


class MeetingMinutesService:
    """Servicio que resume transcripciones y transcribe audio opcionalmente."""

    FALLBACK = "No summary generated."

    def __init__(self, client: OllamaClient) -> None:
        """Guarda el cliente de Ollama inyectado.

        :param client: Cliente configurado para el modelo local.
        :type client: server.services.ollama.OllamaClient
        """
        self._client = client

    def generate(self, transcript: str) -> str:
        """Genera minutas estructuradas a partir de una transcripción.

        :param transcript: Texto de la reunión.
        :type transcript: str
        :returns: Minutas generadas por el modelo.
        :rtype: str
        """
        full_prompt = (
            "Summarize the following meeting transcript into structured meeting minutes:\n\n"
            f"{transcript}\n\n"
            "Extract key discussions, decisions made, and action items."
        )
        return self._client.generate(full_prompt, self.FALLBACK)

    def transcribe_audio(self, audio_bytes: bytes, filename: str) -> str:
        """Transcribe un archivo de audio con SpeechRecognition.

        :param audio_bytes: Contenido binario del audio.
        :type audio_bytes: bytes
        :param filename: Nombre original del archivo (para conservar el formato).
        :type filename: str
        :returns: Texto transcrito.
        :rtype: str
        :raises TranscriptionError: Si falta la dependencia, el audio no se
            entiende o el servicio de reconocimiento falla.
        """
        try:
            import speech_recognition as sr
        except ImportError as exc:
            raise TranscriptionError(
                "SpeechRecognition no está instalado. Ejecuta: "
                "pip install -r requirements-optional.txt"
            ) from exc

        suffix = Path(filename).suffix or ".wav"
        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp_file:
                temp_file.write(audio_bytes)
                temp_path = Path(temp_file.name)

            recognizer = sr.Recognizer()
            with sr.AudioFile(str(temp_path)) as source:
                audio = recognizer.record(source)

            return recognizer.recognize_google(audio)
        except sr.UnknownValueError as exc:
            raise TranscriptionError("No se pudo entender el audio.") from exc
        except sr.RequestError as exc:
            raise TranscriptionError(
                f"Error del servicio de transcripción: {exc}"
            ) from exc
        except Exception as exc:
            raise TranscriptionError(f"No se pudo procesar el audio: {exc}") from exc
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
