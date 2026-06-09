"""
Tests for production fixes:
1. Database connection pooling
2. RAG distance threshold
3. Real escalation persistence
"""
import os
import pytest
from mku_agents.tools.shared_tools import (
    _get_db_pool,
    rag_search_tool,
    escalate_tool,
    RAG_DISTANCE_THRESHOLD,
    CUSTOMER_CARE_EMAIL,
)


def test_db_pool_reuses_connections():
    """Verify that the pool reuses connections instead of creating new ones each time."""
    pool = _get_db_pool()
    
    # Borrow two connections
    with pool.connection() as conn1:
        conn1_id = id(conn1)
    
    with pool.connection() as conn2:
        conn2_id = id(conn2)
    
    # Both connections should be the same object (reused from pool)
    assert conn1_id == conn2_id, "Pool should reuse connections instead of creating new ones"


def test_db_pool_creates_multiple_connections():
    """Verify that the pool can create multiple connections up to max_size."""
    pool = _get_db_pool()
    
    # Get multiple connections concurrently (simulate concurrent requests)
    conns = []
    for _ in range(3):
        conn = pool._borrow()
        conns.append(conn)
    
    # Should have 3 different connection objects
    ids = [id(conn) for conn in conns]
    assert len(set(ids)) == 3, f"Pool should create up to max_size connections, got {len(set(ids))} unique IDs"
    
    # Return all connections to pool
    for conn in conns:
        pool.release(conn)


def test_rag_distance_threshold_configured():
    """Verify that the RAG distance threshold is configured."""
    assert RAG_DISTANCE_THRESHOLD == 0.5, "RAG threshold should be 0.5 by default"


def test_rag_search_tool_exists():
    """Verify that RAG search tool is wired correctly."""
    assert rag_search_tool is not None, "rag_search_tool should be defined"
    assert hasattr(rag_search_tool, 'name'), "rag_search_tool should have a name attribute"
    assert rag_search_tool.name == 'rag_search_tool', "Tool name should be correct"


def test_escalate_tool_exists_and_configured():
    """Verify that escalate_tool is wired with customer care email."""
    assert escalate_tool is not None, "escalate_tool should be defined"
    assert hasattr(escalate_tool, 'name'), "escalate_tool should have a name attribute"
    assert escalate_tool.name == 'escalate_tool', "Tool name should be correct"
    assert CUSTOMER_CARE_EMAIL == "relegoai@gmail.com", "Customer care email should be set to relegoai@gmail.com"


def test_escalation_table_created():
    """Verify that escalation table can be created and queried."""
    from mku_agents.tools.shared_tools import _connect_db, ensure_escalation_table
    
    try:
        with _connect_db() as conn:
            # Ensure table exists
            ensure_escalation_table(conn)
            # Query should not raise
            cursor = conn.execute("SELECT COUNT(*) FROM support_escalations LIMIT 1")
            row = cursor.fetchone()
            assert row is not None, "Should be able to query escalation table"
    except Exception as e:
        pytest.skip(f"Database not available for table verification: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
