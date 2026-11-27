"""
app/websocket/speech_handler.py — WebSocket bridge between browser and Gemini Live

Protocol (JSON messages from browser → server):
  {"type": "start"}           — open Gemini session
  {"type": "stop"}            — close Gemini session, optionally save transcript
  {"type": "save", "transcript": "...", "language": "..."}  — explicit save

Binary frames from browser → raw 16-bit PCM audio chunks (16kHz, mono)

Protocol (JSON messages server → browser):
  {"type": "connected"}
  {"type": "interim", "text": "..."}
  {"type": "final", "text": "...", "language": "..."}
  {"type": "saved", "id": 123}
  {"type": "error", "message": "..."}
  {"type": "stopped"}
"""
import json
import logging
from typing import Optional

from fastapi import WebSocket, WebSocketDisconnect

from app.services.gemini_service import GeminiLiveSession
from app.crud.transcription import create_transcription
from app.schemas.transcription import TranscriptionCreate
from app.database import SessionLocal

logger = logging.getLogger(__name__)


async def handle_speech_websocket(websocket: WebSocket) -> None:
    """Main WebSocket handler: one browser connection = one Gemini Live session."""
    await websocket.accept()
    logger.info("WebSocket connection established.")

    gemini: Optional[GeminiLiveSession] = None
    final_texts: list[str] = []
    detected_language: Optional[str] = "English"

    # Send connected ack
    await _send_json(websocket, {"type": "connected"})

    # -------------------------------------------------------------------
    # Transcript callback — called by GeminiLiveSession on each event
    # -------------------------------------------------------------------
    async def on_transcript(text: str, is_final: bool, language: Optional[str]) -> None:
        nonlocal detected_language
        if is_final:
            final_texts.append(text)
            if language:
                detected_language = language
            await _send_json(websocket, {"type": "final", "text": text, "language": language or "Unknown"})
        else:
            await _send_json(websocket, {"type": "interim", "text": text})

    # -------------------------------------------------------------------
    # Main receive loop
    # -------------------------------------------------------------------
    try:
        while True:
            message = await websocket.receive()

            # --- Binary frame: PCM audio chunk ---
            if "bytes" in message and message["bytes"]:
                if gemini:
                    await gemini.send_audio(message["bytes"])
                continue

            # --- Text frame: JSON control message ---
            if "text" in message and message["text"]:
                try:
                    data = json.loads(message["text"])
                except json.JSONDecodeError:
                    await _send_json(websocket, {"type": "error", "message": "Invalid JSON control message."})
                    continue

                msg_type = data.get("type", "")

                if msg_type == "start":
                    # Open a new Gemini session
                    if gemini:
                        await gemini.stop()
                    final_texts.clear()
                    detected_language = "English"
                    gemini = GeminiLiveSession(on_transcript)
                    try:
                        await gemini.start()
                        await _send_json(websocket, {"type": "started"})
                    except Exception as exc:
                        logger.error(f"Failed to start Gemini session: {exc}")
                        await _send_json(websocket, {"type": "error", "message": f"Gemini API error: {exc}"})
                        gemini = None

                elif msg_type == "stop":
                    # Stop streaming and optionally auto-save
                    if gemini:
                        await gemini.stop()
                        gemini = None

                    combined = " ".join(final_texts).strip()
                    saved_id = None

                    if combined:
                        saved_id = await _save_to_db(combined, detected_language)

                    await _send_json(websocket, {
                        "type": "stopped",
                        "saved_id": saved_id,
                        "transcript": combined,
                        "language": detected_language,
                    })

                elif msg_type == "save":
                    # Explicit save request from frontend
                    transcript_text = data.get("transcript", "").strip()
                    language = data.get("language", detected_language)
                    if transcript_text:
                        saved_id = await _save_to_db(transcript_text, language)
                        await _send_json(websocket, {"type": "saved", "id": saved_id})
                    else:
                        await _send_json(websocket, {"type": "error", "message": "No transcript to save."})

                elif msg_type == "ping":
                    await _send_json(websocket, {"type": "pong"})

                else:
                    await _send_json(websocket, {"type": "error", "message": f"Unknown message type: {msg_type}"})

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected.")
    except Exception as exc:
        logger.error(f"WebSocket error: {exc}")
        try:
            await _send_json(websocket, {"type": "error", "message": str(exc)})
        except Exception:
            pass
    finally:
        if gemini:
            await gemini.stop()
        logger.info("WebSocket handler cleaned up.")


async def _send_json(websocket: WebSocket, data: dict) -> None:
    """Send a JSON message; silently swallow send errors (client may have disconnected)."""
    try:
        await websocket.send_text(json.dumps(data))
    except Exception:
        pass


async def _save_to_db(transcript: str, language: Optional[str]) -> Optional[int]:
    """Save a transcription to the database and return the new record ID."""
    db = SessionLocal()
    try:
        obj = create_transcription(db, TranscriptionCreate(transcript=transcript, language=language))
        return obj.id
    except Exception as exc:
        logger.error(f"Failed to save transcription to DB: {exc}")
        return None
    finally:
        db.close()
