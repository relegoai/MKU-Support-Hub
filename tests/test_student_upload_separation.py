def test_student_uploads_not_auto_ingested(client, monkeypatch, tmp_path):
    # Ensure that ingest_upload_to_mku_knowledge is NOT called during student upload
    called = {"count": 0}

    def fake_ingest(*args, **kwargs):
        called["count"] += 1

    monkeypatch.setattr("mku_agents.tools.shared_tools.ingest_upload_to_mku_knowledge", fake_ingest)

    # Monkeypatch pdf upload dependencies to avoid heavy work
    monkeypatch.setattr("api.routers.pdf.PDF_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr("api.routers.pdf.is_rate_limited", lambda *a, **k: (False, None))
    monkeypatch.setattr("api.routers.pdf.extract_text_from_pdf", lambda p: "ok")
    monkeypatch.setattr("api.routers.pdf.store_pdf_chunks", lambda **k: 0)
    monkeypatch.setattr("api.routers.pdf.create_knowledge_upload_record", lambda **k: 999)
    monkeypatch.setattr("api.routers.pdf.update_knowledge_upload_status", lambda *a, **k: None)
    monkeypatch.setattr("api.routers.pdf.save_chat_message", lambda *a, **k: None)
    monkeypatch.setattr("api.routers.pdf.record_usage_event", lambda *a, **k: None)

    response = client.post(
        "/pdf/upload",
        params={"session_id": "session-test"},
        headers={"X-API-Key": "test-key"},
        files={"file": ("test.pdf", b"%PDF-1.4 dummy", "application/pdf")},
    )

    assert response.status_code == 200
    # ingest should not have been called
    assert called["count"] == 0
