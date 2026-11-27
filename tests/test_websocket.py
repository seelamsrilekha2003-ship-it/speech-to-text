"""
tests/test_websocket.py — WebSocket endpoint tests with Gemini mocked
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ============================================================
# WebSocket connection
# ============================================================
def test_websocket_connects(client):
    """WebSocket /ws/transcribe — connects and receives 'connected' event."""
    with client.websocket_connect("/ws/transcribe") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "connected"


def test_websocket_ping_pong(client):
    """WebSocket — ping/pong heartbeat works."""
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()  # connected ack
        ws.send_json({"type": "ping"})
        msg = ws.receive_json()
        assert msg["type"] == "pong"


def test_websocket_unknown_message_type(client):
    """WebSocket — unknown message type returns error."""
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()  # connected
        ws.send_json({"type": "unknown_command"})
        msg = ws.receive_json()
        assert msg["type"] == "error"
        assert "unknown" in msg["message"].lower()


def test_websocket_invalid_json(client):
    """WebSocket — invalid JSON text returns error."""
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()  # connected
        ws.send_text("not_valid_json!!!")
        msg = ws.receive_json()
        assert msg["type"] == "error"


def test_websocket_save_empty_transcript(client):
    """WebSocket — save with empty transcript returns error."""
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()  # connected
        ws.send_json({"type": "save", "transcript": "   ", "language": "English"})
        msg = ws.receive_json()
        assert msg["type"] == "error"


# ============================================================
# Start/Stop flow (mocking Gemini)
# ============================================================
def test_websocket_start_stop_mocked(client):
    """
    WebSocket start → stop flow with Gemini Live mocked.
    Verifies that:
      - 'started' event is emitted after start
      - 'stopped' event is emitted after stop
    """
    mock_session = AsyncMock()
    mock_session.send_realtime_input = AsyncMock()
    mock_session.receive = MagicMock(side_effect=lambda: aiter([]))  # async iterator

    mock_cm = AsyncMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
    mock_cm.__aexit__ = AsyncMock(return_value=None)

    mock_client = MagicMock()
    mock_client.aio.live.connect = MagicMock(return_value=mock_cm)

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        with client.websocket_connect("/ws/transcribe") as ws:
            ws.receive_json()  # connected

            ws.send_json({"type": "start"})
            started = ws.receive_json()
            assert started["type"] == "started"

            ws.send_json({"type": "stop"})
            stopped = ws.receive_json()
            assert stopped["type"] == "stopped"


def test_websocket_save_via_explicit_save(client):
    """
    WebSocket explicit save — creates DB record and returns saved event.
    """
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()  # connected
        ws.send_json({
            "type": "save",
            "transcript": "Test transcript from websocket",
            "language": "English"
        })
        msg = ws.receive_json()
        assert msg["type"] == "saved"
        assert msg["id"] is not None and msg["id"] > 0


# ============================================================
# Helper: async iterator from list
# ============================================================
async def aiter(items):
    for item in items:
        yield item
