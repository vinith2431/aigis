from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context

from aegis.audit import chain


def test_separate_requests_use_separate_audit_files(tmp_path):
    path_a = tmp_path / "attempt_a.jsonl"
    path_b = tmp_path / "attempt_b.jsonl"

    token = chain.LOG_VAR.set(path_a)
    try:
        chain.log("request_a", "session_a")
    finally:
        chain.LOG_VAR.reset(token)

    token = chain.LOG_VAR.set(path_b)
    try:
        chain.log("request_b", "session_b")
    finally:
        chain.LOG_VAR.reset(token)

    assert chain.verify_chain(path_a)["valid"]
    assert chain.verify_chain(path_b)["valid"]

    assert "request_a" in path_a.read_text()
    assert "request_b" not in path_a.read_text()

    assert "request_b" in path_b.read_text()
    assert "request_a" not in path_b.read_text()


def test_concurrent_requests_keep_audit_logs_separate(tmp_path):
    path_a = tmp_path / "concurrent_a.jsonl"
    path_b = tmp_path / "concurrent_b.jsonl"

    def write_event(path, event, session):
        token = chain.LOG_VAR.set(path)
        try:
            for _ in range(10):
                chain.log(event, session)
        finally:
            chain.LOG_VAR.reset(token)

    def submit(path, event, session):
        context = copy_context()
        return context.run(write_event, path, event, session)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(submit, path_a, "event_a", "session_a"),
            executor.submit(submit, path_b, "event_b", "session_b"),
        ]
        for future in futures:
            future.result()

    assert chain.verify_chain(path_a)["valid"]
    assert chain.verify_chain(path_b)["valid"]

    assert path_a.read_text().count('"event":"event_a"') == 10
    assert path_a.read_text().count('"event":"event_b"') == 0

    assert path_b.read_text().count('"event":"event_b"') == 10
    assert path_b.read_text().count('"event":"event_a"') == 0


def test_default_audit_log_still_works(tmp_path, monkeypatch):
    default_path = tmp_path / "default.jsonl"
    monkeypatch.setattr(chain, "LOG", default_path)

    token = chain.LOG_VAR.set(None)
    try:
        chain.log("default_event", "default_session")
    finally:
        chain.LOG_VAR.reset(token)

    assert chain.verify_chain(default_path)["valid"]
    assert "default_event" in default_path.read_text()
