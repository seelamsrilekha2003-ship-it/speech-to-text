"""
tests/test_transcriptions.py — CRUD API endpoint tests
"""
import pytest


# ============================================================
# Health check
# ============================================================
def test_health_check(client):
    """GET /api/health should return 200 with status ok."""
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert "database" in data


# ============================================================
# Create
# ============================================================
def test_create_transcription(client):
    """POST /api/transcriptions — creates and returns record."""
    payload = {"transcript": "Hello world", "language": "English"}
    res = client.post("/api/transcriptions", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["id"] > 0
    assert data["transcript"] == "Hello world"
    assert data["language"] == "English"
    assert "created_at" in data
    assert "updated_at" in data


def test_create_transcription_no_language(client):
    """POST /api/transcriptions — language is optional."""
    payload = {"transcript": "Namaste"}
    res = client.post("/api/transcriptions", json=payload)
    assert res.status_code == 201
    assert res.json()["language"] is None


def test_create_transcription_empty_text(client):
    """POST /api/transcriptions — empty transcript should fail with 422."""
    payload = {"transcript": "   "}
    res = client.post("/api/transcriptions", json=payload)
    assert res.status_code == 422


def test_create_transcription_missing_field(client):
    """POST /api/transcriptions — missing transcript should fail."""
    res = client.post("/api/transcriptions", json={})
    assert res.status_code == 422


# ============================================================
# Read all
# ============================================================
def test_get_transcriptions_empty(client):
    """GET /api/transcriptions — returns empty list when no records."""
    res = client.get("/api/transcriptions")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 0
    assert data["items"] == []
    assert data["page"] == 1


def test_get_transcriptions_with_data(client):
    """GET /api/transcriptions — returns all records."""
    client.post("/api/transcriptions", json={"transcript": "First", "language": "English"})
    client.post("/api/transcriptions", json={"transcript": "Second", "language": "Hindi"})

    res = client.get("/api/transcriptions")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2


def test_get_transcriptions_pagination(client):
    """GET /api/transcriptions — pagination works."""
    for i in range(5):
        client.post("/api/transcriptions", json={"transcript": f"Item {i}"})

    res = client.get("/api/transcriptions?page=1&limit=2")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 5
    assert len(data["items"]) == 2
    assert data["pages"] == 3


def test_get_transcriptions_search(client):
    """GET /api/transcriptions — search filters results."""
    client.post("/api/transcriptions", json={"transcript": "Hello world", "language": "English"})
    client.post("/api/transcriptions", json={"transcript": "Namaste duniya", "language": "Hindi"})

    # Search by text
    res = client.get("/api/transcriptions?search=hello")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    assert "Hello" in data["items"][0]["transcript"]

    # Search by language
    res2 = client.get("/api/transcriptions?search=Hindi")
    assert res2.status_code == 200
    assert res2.json()["total"] == 1


# ============================================================
# Read one
# ============================================================
def test_get_transcription_by_id(client):
    """GET /api/transcriptions/{id} — returns specific record."""
    created = client.post("/api/transcriptions", json={"transcript": "Specific record", "language": "Telugu"}).json()
    res = client.get(f"/api/transcriptions/{created['id']}")
    assert res.status_code == 200
    assert res.json()["transcript"] == "Specific record"


def test_get_transcription_not_found(client):
    """GET /api/transcriptions/{id} — 404 for non-existent record."""
    res = client.get("/api/transcriptions/99999")
    assert res.status_code == 404
    assert "not found" in res.json()["error"].lower()


# ============================================================
# Update
# ============================================================
def test_update_transcription(client):
    """PUT /api/transcriptions/{id} — updates transcript and language."""
    created = client.post("/api/transcriptions", json={"transcript": "Original text", "language": "English"}).json()

    res = client.put(
        f"/api/transcriptions/{created['id']}",
        json={"transcript": "Updated text", "language": "Hinglish"}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["transcript"] == "Updated text"
    assert data["language"] == "Hinglish"


def test_update_transcription_partial(client):
    """PUT /api/transcriptions/{id} — partial update (only language)."""
    created = client.post("/api/transcriptions", json={"transcript": "Keep this text", "language": "English"}).json()

    res = client.put(
        f"/api/transcriptions/{created['id']}",
        json={"language": "Tenglish"}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["transcript"] == "Keep this text"
    assert data["language"] == "Tenglish"


def test_update_transcription_not_found(client):
    """PUT /api/transcriptions/{id} — 404 for non-existent record."""
    res = client.put("/api/transcriptions/99999", json={"transcript": "No record"})
    assert res.status_code == 404


def test_update_transcription_empty_text(client):
    """PUT /api/transcriptions/{id} — empty transcript rejected."""
    created = client.post("/api/transcriptions", json={"transcript": "Valid text"}).json()
    res = client.put(f"/api/transcriptions/{created['id']}", json={"transcript": "   "})
    assert res.status_code == 422


# ============================================================
# Delete
# ============================================================
def test_delete_transcription(client):
    """DELETE /api/transcriptions/{id} — deletes record, 204 response."""
    created = client.post("/api/transcriptions", json={"transcript": "To be deleted"}).json()

    res = client.delete(f"/api/transcriptions/{created['id']}")
    assert res.status_code == 204

    # Verify it's gone
    get_res = client.get(f"/api/transcriptions/{created['id']}")
    assert get_res.status_code == 404


def test_delete_transcription_not_found(client):
    """DELETE /api/transcriptions/{id} — 404 for non-existent record."""
    res = client.delete("/api/transcriptions/99999")
    assert res.status_code == 404


# ============================================================
# Full lifecycle
# ============================================================
def test_full_crud_lifecycle(client):
    """Test Create → Read → Update → Delete in sequence."""
    # Create
    created = client.post("/api/transcriptions", json={
        "transcript": "Aaj ka mausam bahut accha hai",
        "language": "Hinglish"
    }).json()
    assert created["id"] > 0

    # Read
    read = client.get(f"/api/transcriptions/{created['id']}").json()
    assert read["transcript"] == created["transcript"]

    # Update
    updated = client.put(f"/api/transcriptions/{created['id']}", json={
        "transcript": "Aaj ka mausam bahut accha hai (edited)",
        "language": "Hindi"
    }).json()
    assert updated["transcript"].endswith("(edited)")
    assert updated["language"] == "Hindi"

    # Delete
    del_res = client.delete(f"/api/transcriptions/{created['id']}")
    assert del_res.status_code == 204

    # Verify gone
    gone = client.get(f"/api/transcriptions/{created['id']}")
    assert gone.status_code == 404
