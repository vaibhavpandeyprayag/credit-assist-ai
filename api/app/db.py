from pymongo import MongoClient
from pymongo.database import Database

from app.config import settings

_client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)


def get_db() -> Database:
    return _client[settings.mongodb_dbname]
