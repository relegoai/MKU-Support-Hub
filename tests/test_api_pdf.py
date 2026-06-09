from pathlib import Path


def test_analyze_pdf_rejects_path_traversal(client, monkeypatch, tmp_path):
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()
    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("top secret", encoding="utf-8")

    monkeypatch.setattr("api.routers.pdf.PDF_STORAGE_DIR", str(pdf_dir))

    def fake_analyze_pdf_with_agent(*args, **kwargs):
        raise AssertionError("analyze_pdf_with_agent should not be called")

    monkeypatch.setattr(
        "api.routers.pdf.analyze_pdf_with_agent",
        fake_analyze_pdf_with_agent,
    )

    resp = client.post(
        "/pdf/analyze",
        params={
            "session_id": "session-1",
            "filename": "../secret.txt",
        },
        headers={"X-API-Key": "test-key"},
    )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "PDF not found"


def test_upload_pdf_strips_path_components(client, monkeypatch, tmp_path):
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()

    monkeypatch.setattr("api.routers.pdf.PDF_STORAGE_DIR", str(pdf_dir))
    monkeypatch.setattr(
        "api.routers.pdf.is_rate_limited",
        lambda *args, **kwargs: (False, None),
    )
    monkeypatch.setattr(
        "api.routers.pdf.extract_text_from_pdf",
        lambda path: "Readable PDF content",
    )
    monkeypatch.setattr("api.routers.pdf.store_pdf_chunks", lambda **kwargs: 0)
    monkeypatch.setattr(
        "api.routers.pdf.create_knowledge_upload_record",
        lambda **kwargs: 123,
    )
    monkeypatch.setattr(
        "api.routers.pdf.update_knowledge_upload_status",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "api.routers.pdf.save_chat_message",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "api.routers.pdf.record_usage_event",
        lambda *args, **kwargs: None,
    )

    response = client.post(
        "/pdf/upload",
        params={"session_id": "session-2"},
        headers={"X-API-Key": "test-key"},
        files={
            "file": (
                "../../escape.pdf",
                b"dummy pdf bytes",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["upload_id"] == 123
    assert data["status"] == "completed"
    assert data["filename"].endswith("_escape.pdf")
    assert data["original_filename"] == "escape.pdf"
    assert len(data["content_hash"]) == 64
    assert "/" not in data["filename"]
    assert ".." not in data["filename"]
    assert Path(pdf_dir, data["filename"]).exists()


def test_upload_pdf_rejects_unreadable_content(client, monkeypatch, tmp_path):
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()

    monkeypatch.setattr("api.routers.pdf.PDF_STORAGE_DIR", str(pdf_dir))
    monkeypatch.setattr(
        "api.routers.pdf.create_knowledge_upload_record",
        lambda **kwargs: 456,
    )
    recorded_statuses = []

    def fake_update_status(upload_id, status, error_message=None):
        recorded_statuses.append((upload_id, status, error_message))

    monkeypatch.setattr(
        "api.routers.pdf.update_knowledge_upload_status",
        fake_update_status,
    )
    monkeypatch.setattr(
        "api.routers.pdf.extract_text_from_pdf",
        lambda path: "",
    )
    monkeypatch.setattr(
        "api.routers.pdf.store_pdf_chunks",
        lambda **kwargs: 0,
    )
    monkeypatch.setattr(
        "api.routers.pdf.save_chat_message",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "api.routers.pdf.record_usage_event",
        lambda *args, **kwargs: None,
    )

    response = client.post(
        "/pdf/upload",
        params={"session_id": "session-3"},
        headers={"X-API-Key": "test-key"},
        files={
            "file": (
                "notes.pdf",
                b"%PDF-1.4 dummy pdf bytes",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Uploaded PDF does not contain readable text."
    assert recorded_statuses == [
        (456, "failed", "Uploaded PDF does not contain readable text.")
    ]
    assert not any(pdf_dir.iterdir())


def test_delete_session_pdfs_escapes_glob_wildcards(client, monkeypatch, tmp_path):
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()

    file_a = pdf_dir / "session-a_1_doc.pdf"
    file_b = pdf_dir / "session-b_1_doc.pdf"
    file_a.write_bytes(b"a")
    file_b.write_bytes(b"b")

    monkeypatch.setattr("api.routers.pdf.PDF_STORAGE_DIR", str(pdf_dir))

    response = client.delete(
        "/pdf/session-%2A/all",
        headers={"X-API-Key": "test-key"},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["deleted_count"] == 0
    assert file_a.exists()
    assert file_b.exists()


def test_verify_upload_endpoint_runs_checks(client, monkeypatch, tmp_path):
    # Prepare db and session
    monkeypatch.setattr("api.routers.pdf.verify_upload_quality", lambda upload_id, session_id: {"upload_id": upload_id, "passed": True, "checks": []})

    # Call the endpoint function directly (async) to avoid depending on TestClient route registration
    import asyncio
    from api.routers.pdf import verify_upload

    result = asyncio.run(verify_upload(upload_id=999, session_id="session-x", api_key="test-key"))
    assert result["upload_id"] == 999
    assert result["passed"] is True
