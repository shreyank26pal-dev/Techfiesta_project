"""Database access. MongoDB through the PyMongo Async API when MONGO_URL is
set (plan section 9; motor is deprecated), otherwise an in-memory store with
the same methods, so the app and tests run with nothing installed.

Collections (plan section 10): course_versions, question_papers,
question_bank, plus factory_options for options waiting for their cards.
"""

from __future__ import annotations

import copy
from typing import Any, Optional, Protocol


class Store(Protocol):
    async def get(self, collection: str, doc_id: str) -> Optional[dict[str, Any]]: ...
    async def put(self, collection: str, doc: dict[str, Any]) -> None: ...
    async def find(self, collection: str, query: dict[str, Any]) -> list[dict[str, Any]]: ...
    async def ping(self) -> str: ...


class MemoryStore:
    def __init__(self) -> None:
        self._data: dict[str, dict[str, dict[str, Any]]] = {}

    async def get(self, collection, doc_id):
        doc = self._data.get(collection, {}).get(doc_id)
        return copy.deepcopy(doc) if doc else None

    async def put(self, collection, doc):
        self._data.setdefault(collection, {})[doc["_id"]] = copy.deepcopy(doc)

    async def find(self, collection, query):
        docs = self._data.get(collection, {}).values()
        return [copy.deepcopy(d) for d in docs if all(d.get(k) == v for k, v in query.items())]

    async def ping(self):
        return "memory"


class MongoStore:
    def __init__(self, url: str, db_name: str) -> None:
        from pymongo import AsyncMongoClient

        self._client = AsyncMongoClient(url, serverSelectionTimeoutMS=3000)
        self._db = self._client[db_name]

    async def get(self, collection, doc_id):
        return await self._db[collection].find_one({"_id": doc_id})

    async def put(self, collection, doc):
        await self._db[collection].replace_one({"_id": doc["_id"]}, doc, upsert=True)

    async def find(self, collection, query):
        return await self._db[collection].find(query).to_list(length=None)

    async def ping(self):
        await self._client.admin.command("ping")
        return "mongodb"


_store: Optional[Store] = None


def get_store() -> Store:
    global _store
    if _store is None:
        from app.core.settings import settings

        _store = MongoStore(settings.mongo_url, settings.mongo_db) if settings.mongo_url else MemoryStore()
    return _store


def set_store(store: Store) -> None:
    """Tests swap in a fresh MemoryStore."""
    global _store
    _store = store
