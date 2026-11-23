"""MongoDB Atlas. The only collections: policy_chunks, analysis_policy_chunks, sessions, files (+ GridFS bucket
"files"), applications, users."""
from functools import lru_cache

from gridfs import GridFSBucket
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.config import settings

POLICY_CHUNKS = "policy_chunks"
ANALYSIS_CHUNKS = "analysis_policy_chunks"  # the underwriter analysis guides (AnalysisPolicyDocs)
SESSIONS = "sessions"
FILES = "files"
APPLICATIONS = "applications"
USERS = "users"


@lru_cache
def _client() -> MongoClient:
    return MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=8000, tz_aware=True)


def get_db() -> Database:
    return _client()[settings.mongodb_dbname]


def collection(name: str) -> Collection:
    if name not in (POLICY_CHUNKS, ANALYSIS_CHUNKS, SESSIONS, FILES, APPLICATIONS, USERS):
        raise ValueError(f"Collection {name!r} is not part of the data model.")
    return get_db()[name]


def gridfs() -> GridFSBucket:
    return GridFSBucket(get_db(), bucket_name=FILES)  # files.files / files.chunks hold the bytes
