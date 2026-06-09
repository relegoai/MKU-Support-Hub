from typing import Any


def make_fake_runner(
    monkeypatch,
    *,
    final_output: str = "ok",
    str_value: str = "ok",
    raise_exc: Exception | None = None,
):
    """Helper to patch api.routers.chat.Runner for tests."""

    class FakeResult:
        def __init__(self):
            self.final_output = final_output

        def __str__(self):
            return str_value

    class FakeStreamResult(FakeResult):
        run_loop_exception = None

        async def stream_events(self):
            if False:
                yield None
            return

    class FakeRunner:
        @staticmethod
        async def run(agent: Any, message: Any):
            if raise_exc:
                raise raise_exc
            return FakeResult()

        @staticmethod
        def run_streamed(agent: Any, message: Any):
            if raise_exc:
                raise raise_exc
            return FakeStreamResult()

    monkeypatch.setattr("api.routers.chat.Runner", FakeRunner)
    monkeypatch.setattr(
        "api.routers.chat.is_rate_limited",
        lambda *args, **kwargs: (False, None),
    )
    monkeypatch.setattr(
        "api.routers.chat.get_chat_history",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(
        "api.routers.chat.should_escalate",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "api.routers.chat.save_chat_message",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "api.routers.chat.record_usage_event",
        lambda *args, **kwargs: None,
    )


def test_web_chat_success(client, monkeypatch):
    make_fake_runner(monkeypatch, final_output="Hello student", str_value="ok")

    resp = client.post(
        "/chat/",
        json={"session_id": "s1", "message": "Hi"},
        headers={"X-API-Key": "test-key"},
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["session_id"] == "s1"
    assert data["response"] == "Hello student"
    assert data["escalated"] is False


def test_web_chat_escalated_flag(client, monkeypatch):
    # Fake result string contains the escalate_tool marker
    make_fake_runner(
        monkeypatch,
        final_output="Please escalate",
        str_value="... escalate_tool ...",
    )

    resp = client.post(
        "/chat/",
        json={"session_id": "s2", "message": "Escalate please"},
        headers={"X-API-Key": "test-key"},
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["escalated"] is True
    assert "Please escalate" in data["response"]


def test_web_chat_guardrail_blocks(monkeypatch, client):
    # Runner raises an exception containing 'guardrail' which should map to 400
    make_fake_runner(
        monkeypatch,
        raise_exc=Exception("Guardrail tripwire triggered"),
    )

    resp = client.post(
        "/chat/",
        json={"session_id": "s3", "message": "This should trip"},
        headers={"X-API-Key": "test-key"},
    )

    assert resp.status_code == 400
    assert resp.json().get("detail") == (
        "Message blocked by security guardrails."
    )


def test_web_chat_rejects_pdf_path_traversal(client, monkeypatch):
    make_fake_runner(monkeypatch, final_output="Text only", str_value="ok")

    extracted_paths: list[str] = []

    def fake_extract_pdf_pages(file_path: str):
        extracted_paths.append(file_path)
        return [(1, "SHOULD NOT APPEAR")]

    monkeypatch.setattr(
        "api.routers.chat.extract_pdf_pages",
        fake_extract_pdf_pages,
    )

    resp = client.post(
        "/chat/",
        json={
            "session_id": "s4",
            "message": "Read this PDF",
            "pdf_filename": "../../../etc/passwd",
        },
        headers={"X-API-Key": "test-key"},
    )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["response"] == "Text only"
    assert extracted_paths == []
