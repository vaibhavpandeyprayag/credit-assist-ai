"""MongoDB Atlas. The only collections: policy_chunks, sessions, files (+ GridFS bucket "files"), applications,
users, llm_calls, api_requests, app_logs, eval_runs."""
from functools import lru_cache

from gridfs import GridFSBucket
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.config import settings

POLICY_CHUNKS = "policy_chunks"
SESSIONS = "sessions"
FILES = "files"
APPLICATIONS = "applications"
USERS = "users"
LLM_CALLS = "llm_calls"  # one record per LLM call attempt (app/observability)
API_REQUESTS = "api_requests"  # one record per API request (app/observability/traffic.py)
APP_LOGS = "app_logs"  # application logs, INFO and above (app/observability/logs.py)
EVAL_RUNS = "eval_runs"  # one record per run of one eval (app/observability/evals.py)


@lru_cache
def _client() -> MongoClient:
    return MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=8000, tz_aware=True)


def get_db() -> Database:
    return _client()[settings.mongodb_dbname]


def collection(name: str) -> Collection:
    if name not in (POLICY_CHUNKS, SESSIONS, FILES, APPLICATIONS, USERS, LLM_CALLS, API_REQUESTS, APP_LOGS,
                    EVAL_RUNS):
        raise ValueError(f"Collection {name!r} is not part of the data model.")
    return get_db()[name]


def gridfs() -> GridFSBucket:
    return GridFSBucket(get_db(), bucket_name=FILES)  # files.files / files.chunks hold the bytes
