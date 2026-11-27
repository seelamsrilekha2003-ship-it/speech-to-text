"""
app/services/gemini_service.py — Gemini Live API session manager

Manages a bidirectional WebSocket session with the Gemini Live API.
Sends raw 16-bit PCM audio (16kHz, mono) and receives interim + final
input transcription events.
"""
import asyncio
import logging
from typing import AsyncIterator, Optional, Callable, Awaitable

from google import genai
from google.genai import types

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Gemini Live model and config constants
# ---------------------------------------------------------------------------
LIVE_MODEL = "gemini-3.5-transcribe-live"

LIVE_CONFIG = types.LiveConnectConfig(
    response_modalities=["TEXT"],
    # Enable input audio transcription (interim + final)
    input_audio_transcription=types.AudioTranscriptionConfig(),
    # System instruction for multilingual support hint
    system_instruction=types.Content(
        parts=[
            types.Part(
                text=(
                    "You are a multilingual transcription assistant. "
                    "Accurately transcribe all audio including English, Hindi, Telugu, "
                    "Hinglish (Hindi+English), and Tenglish (Telugu+English) mixed speech. "
                    "Preserve the original language of each word as spoken."
                )
            )
        ]
    ),
)


# ---------------------------------------------------------------------------
# Type alias for event callback
# ---------------------------------------------------------------------------
TranscriptCallback = Callable[[str, bool, Optional[str]], Awaitable[None]]
# (text, is_final, language)


# ---------------------------------------------------------------------------
# GeminiLiveSession
# ---------------------------------------------------------------------------
class GeminiLiveSession:
    """
    Manages one Gemini Live API session per WebSocket connection.

    Usage:
        session = GeminiLiveSession(on_transcript_cb)
        await session.start()
        await session.send_audio(pcm_bytes)
        await session.stop()
    """

    def __init__(self, on_transcript: TranscriptCallback):
        self._on_transcript = on_transcript
        self._client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options={"api_version": "v1beta"},
        )
        self._session = None
        self._recv_task: Optional[asyncio.Task] = None
        self._running = False
        self._detected_language: Optional[str] = None

    async def start(self) -> None:
        """Open a Gemini Live session and start the receiver loop."""
        logger.info("Opening Gemini Live session...")
        self._cm = self._client.aio.live.connect(model=LIVE_MODEL, config=LIVE_CONFIG)
        self._session = await self._cm.__aenter__()
        self._running = True
        self._recv_task = asyncio.create_task(self._receive_loop())
        logger.info("Gemini Live session opened.")

    async def send_audio(self, pcm_bytes: bytes) -> None:
        """Stream a chunk of raw 16kHz PCM audio to Gemini."""
        if not self._session or not self._running:
            return
        try:
            await self._session.send_realtime_input(
                audio=types.Blob(data=pcm_bytes, mime_type="audio/pcm;rate=16000")
            )
        except Exception as exc:
            logger.error(f"Error sending audio to Gemini: {exc}")

    async def stop(self) -> None:
        """Signal end of stream and close the Gemini session."""
        self._running = False
        if self._session:
            try:
                await self._session.send_realtime_input(audio_stream_end=True)
            except Exception:
                pass
        if self._recv_task:
            self._recv_task.cancel()
            try:
                await self._recv_task
            except asyncio.CancelledError:
                pass
        if self._cm:
            try:
                await self._cm.__aexit__(None, None, None)
            except Exception:
                pass
        self._session = None
        logger.info("Gemini Live session closed.")

    async def _receive_loop(self) -> None:
        """Background task: receive and dispatch transcription events."""
        try:
            async for response in self._session.receive():
                if not self._running:
                    break

                server_content = response.server_content
                if not server_content:
                    continue

                # --- Interim (partial) transcription ---
                if server_content.interim_input_transcription:
                    interim_text = server_content.interim_input_transcription.text
                    if interim_text:
                        await self._on_transcript(interim_text, False, self._detected_language)

                # --- Final transcription ---
                if server_content.input_transcription:
                    final_text = server_content.input_transcription.text
                    if final_text:
                        # Try to extract language hint from text heuristics or model metadata
                        lang = self._infer_language(final_text)
                        self._detected_language = lang
                        await self._on_transcript(final_text, True, lang)

        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error(f"Gemini receive loop error: {exc}")
            if self._running:
                # Notify caller about error via empty final event
                await self._on_transcript(f"[ERROR: {exc}]", True, None)

    @staticmethod
    def _infer_language(text: str) -> str:
        """
        Heuristically infer language from character sets.
        Returns a human-readable language label.
        """
        has_devanagari = any("\u0900" <= c <= "\u097F" for c in text)
        has_telugu = any("\u0C00" <= c <= "\u0C7F" for c in text)
        has_latin = any("a" <= c.lower() <= "z" for c in text)

        if has_devanagari and has_latin:
            return "Hinglish"
        if has_devanagari:
            return "Hindi"
        if has_telugu and has_latin:
            return "Tenglish"
        if has_telugu:
            return "Telugu"
        return "English"
