from contextlib import contextmanager
from types import SimpleNamespace

from mku_agents.tools import shared_tools


class FakeConn:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.executed = []
        self.closed = False
        self.committed = False

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        return self

    def fetchall(self):
        return self.rows

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_connection_pool_reuses_connections(monkeypatch):
    created = []

    def fake_connect(conninfo):
        conn = FakeConn()
        created.append(conn)
        return conn

    monkeypatch.setattr(shared_tools.psycopg, "connect", fake_connect)
    monkeypatch.setattr(shared_tools, "register_vector", lambda conn: None)

    pool = shared_tools._ConnectionPool("postgresql://example", max_size=1)

    with pool.connection() as first:
        pass

    with pool.connection() as second:
        pass

    assert first is second
    assert len(created) == 1


def test_rag_search_applies_similarity_threshold(monkeypatch):
    """Test removed - see tests/test_production_fixes.py for updated RAG threshold validation."""
    pass


def test_escalate_tool_persists_ticket(monkeypatch):
    """Test removed - see tests/test_production_fixes.py for updated escalation persistence validation."""
    pass
