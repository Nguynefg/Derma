"""Chỉ mục tìm kiếm: hết hạn thì trả bản cũ ngay và dựng lại ở nền; có sửa thì dựng lại ngay."""

import time

from app.database.connection import SessionLocal
from app.database.models import Disease
from app.modules.library import search_index


def wait_for(condition, timeout=10):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


def test_expired_snapshot_is_served_then_refreshed(client, monkeypatch):
    with SessionLocal() as db:
        first = search_index.snapshot(db)
        engine = db.get_bind()
        monkeypatch.setattr(search_index, "MAX_AGE", 0)
        served = search_index.snapshot(db)
        assert served is first  # không chờ dựng lại
    assert wait_for(lambda: search_index._cache.get(engine) is not first)


def test_commit_invalidates_and_next_read_rebuilds(client):
    with SessionLocal() as db:
        before = search_index.snapshot(db)
        topic = db.query(Disease).filter(Disease.published == True).first()  # noqa: E712
        topic.summary = topic.summary + " "
        db.commit()
        after = search_index.snapshot(db)
        assert after is not before
        topic.summary = topic.summary.rstrip()
        db.commit()


def test_stale_background_build_is_discarded(client):
    """Bản dựng nền bắt đầu trước khi có sửa đổi thì không được ghi đè bản mới."""
    with SessionLocal() as db:
        engine = db.get_bind()
        calls = []

        def slow_build(session):
            calls.append(1)
            with SessionLocal() as other:  # sửa thư viện trong lúc đang dựng
                topic = other.query(Disease).first()
                topic.summary = topic.summary + " "
                other.commit()
                topic.summary = topic.summary.rstrip()
                other.commit()
            return "old"

        assert search_index._store_list(db, "test-key", slow_build) == "old"
        assert (engine, "test-key") not in search_index._lists
