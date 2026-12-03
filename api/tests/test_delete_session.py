"""Deleting a conversation's uploaded files (services.files.delete_for_session), on in-memory fakes."""
from gridfs.errors import NoFile

from app.services import files


class FakeFiles:
    def __init__(self, docs):
        self.docs = {d["_id"]: d for d in docs}

    def find(self, query, _projection=None):
        return [d for d in list(self.docs.values()) if d["session_id"] == query["session_id"]]

    def delete_one(self, query):
        self.docs.pop(query["_id"], None)


class FakeBucket:
    def __init__(self, ids):
        self.ids = set(ids)

    def delete(self, gridfs_id):
        if gridfs_id not in self.ids:
            raise NoFile(gridfs_id)
        self.ids.remove(gridfs_id)


def test_deletes_only_that_sessions_files(monkeypatch):
    col = FakeFiles([
        {"_id": "f1", "session_id": "s1", "gridfs_id": "g1"},
        {"_id": "f2", "session_id": "s1", "gridfs_id": "g2"},
        {"_id": "f3", "session_id": "s2", "gridfs_id": "g3"},
    ])
    bucket = FakeBucket({"g1", "g2", "g3"})
    monkeypatch.setattr(files, "collection", lambda _name: col)
    monkeypatch.setattr(files, "gridfs", lambda: bucket)

    assert files.delete_for_session("s1") == 2
    assert set(col.docs) == {"f3"}
    assert bucket.ids == {"g3"}


def test_metadata_removed_when_bytes_already_gone(monkeypatch):
    col = FakeFiles([{"_id": "f1", "session_id": "s1", "gridfs_id": "missing"}])
    monkeypatch.setattr(files, "collection", lambda _name: col)
    monkeypatch.setattr(files, "gridfs", lambda: FakeBucket(set()))

    assert files.delete_for_session("s1") == 1
    assert col.docs == {}
