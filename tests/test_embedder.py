import json
from types import SimpleNamespace

import pipeline.embedder as embedder


class FakeConn:
    def __init__(self):
        self.calls = []

    def execute(self, query, params):
        self.calls.append((query, params))


def test_embed_curated_qa_inserts(tmp_path, monkeypatch):
    # Ensure we don't call the OpenAI API
    monkeypatch.setattr(embedder, "get_embedding", lambda text: [0.0, 0.0, 0.0])

    # Ensure curated_qa path exists and has at least one JSON file for the test
    qa_dir = tmp_path / "curated_qa"
    qa_dir.mkdir(parents=True)
    sample = {"question": "How to register?", "answer": "Use the portal.", "category": "exam"}
    sample_file = qa_dir / "sample.json"
    sample_file.write_text(json.dumps(sample))

    # Patch the path used by embed_curated_qa to our temp folder
    monkeypatch.setattr(embedder, "__file__", str(embedder.__file__))
    monkeypatch.setattr("os.path.exists", lambda p: True if str(p).endswith("curated_qa") or str(p).endswith("sample.json") else False)
    monkeypatch.setattr("os.listdir", lambda p: ["sample.json"]) 
    monkeypatch.setattr("builtins.open", lambda f, mode='r': sample_file.open(mode) if str(f).endswith("sample.json") else open(f, mode))

    conn = FakeConn()
    embedder.embed_curated_qa(conn)

    assert len(conn.calls) >= 1
    query, params = conn.calls[0]
    assert "INSERT INTO mku_knowledge" in query
    assert isinstance(params[0], str)
    # metadata should be JSON string
    assert isinstance(params[2], str)
    meta = json.loads(params[2])
    assert meta.get("type") == "curated_qa"
