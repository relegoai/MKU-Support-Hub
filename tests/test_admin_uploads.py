import pytest



def test_global_kb_refresh_uses_only_admin_uploads(monkeypatch):
    from mku_agents.tools.shared_tools import refresh_global_knowledge_from_admin_uploads

    inserted = []

    class FakeCursor:
        def __init__(self, rows):
            self._rows = rows

        def fetchone(self):
            return self._rows[0] if self._rows else None

        def fetchall(self):
            return self._rows

    class FakeConn:
        def __init__(self):
            self.executed = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            self.executed.append((sql.strip(), params))
            if "FROM knowledge_uploads" in sql:
                return FakeCursor([
                    (101, "admin-1.pdf", "Admin One"),
                ])
            if "FROM pdf_chunks" in sql:
                return FakeCursor([
                    (1, 0, "Admin content chunk", [0.1, 0.2, 0.3]),
                ])
            if sql.strip().startswith("INSERT INTO mku_knowledge"):
                inserted.append(params)
                return FakeCursor([])
            return FakeCursor([])

        def commit(self):
            pass

    monkeypatch.setattr("mku_agents.tools.shared_tools._connect_db", lambda: FakeConn())
    monkeypatch.setattr("mku_agents.tools.shared_tools.ensure_knowledge_uploads_table", lambda conn: None)
    monkeypatch.setattr("mku_agents.tools.shared_tools.ensure_pdf_chunk_tables", lambda conn: None)
    monkeypatch.setattr("mku_agents.tools.shared_tools.update_knowledge_upload_status", lambda *a, **k: None)
    monkeypatch.setattr("mku_agents.tools.shared_tools.log_audit_action", lambda *a, **k: None)

    result = refresh_global_knowledge_from_admin_uploads(trigger_upload_id=101, admin_user_id="admin")

    assert result["kb_source"] == "admin_uploads"
    assert result["inserted"] == 1
    assert len(inserted) == 1
    assert inserted[0][0] == "Admin content chunk"


def test_admin_approve_and_reject(client, monkeypatch):
    # Mock shared_tools functions
    monkeypatch.setattr("api.routers.admin.update_knowledge_upload_status", lambda *args, **kwargs: None)
    monkeypatch.setattr("api.routers.admin.log_audit_action", lambda *args, **kwargs: None)
    monkeypatch.setattr("api.routers.admin.ingest_upload_to_mku_knowledge", lambda *args, **kwargs: {"inserted": 1})

    resp = client.post("/admin/uploads/1/approve", headers={"X-API-Key": "test-key"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"

    resp = client.post("/admin/uploads/2/reject", json={"reason": "bad content"}, headers={"X-API-Key": "test-key"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_admin_list_uploads(client, monkeypatch):
    fake_rows = [(1, "a.pdf", "completed", "2026-01-01"), (2, "b.pdf", "failed", "2026-01-02")]

    class FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def execute(self, sql, params=None):
            return self

        def fetchall(self):
            return fake_rows

    monkeypatch.setattr("mku_agents.tools.shared_tools._connect_db", lambda: FakeConn())
    monkeypatch.setattr("mku_agents.tools.shared_tools.ensure_knowledge_uploads_table", lambda conn: None)

    resp = client.get("/admin/uploads", headers={"X-API-Key": "test-key"})
    assert resp.status_code == 200
    assert len(resp.json()["uploads"]) == 2
