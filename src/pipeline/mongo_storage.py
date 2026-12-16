"""Polyglot Document Store: MongoDB Atlas loader & reader for nested Weather JSON.

Stores one nested JSON document per German weather hub city-month (`_id = "<city>_2025-07"`),
preserving Open-Meteo's nested `daily` arrays and `daily_units` metadata naturally in a
document database. Supports both:
  - MONGO_MODE=atlas  -> live MongoDB Atlas cluster via `pymongo` (`MONGODB_URI` in `.env`)
  - MONGO_MODE=local  -> local JSON document mirror (`data/bronze/weather_mongo_docs.json`)
                         so the pipeline and pytest suite run reproducibly offline too.
"""

from __future__ import annotations

import json
from typing import Any

from pymongo import MongoClient, ReplaceOne
from pymongo.errors import PyMongoError

from src.pipeline.config import PipelineConfig


class WeatherMongoStore:
    """Idempotent MongoDB Atlas (or local mirror) repository for Weather JSON docs."""

    def __init__(self, cfg: PipelineConfig) -> None:
        self.cfg = cfg
        self.local_mirror_path = cfg.bronze_dir / "weather_mongo_docs.json"

    def _connect_collection(self):
        if not self.cfg.mongodb_uri or "<username>" in self.cfg.mongodb_uri:
            raise RuntimeError(
                "MONGODB_URI is not configured in `.env`. Copy `.env.example` to `.env`, "
                "paste your MongoDB Atlas connection string, or run with `--mongo local`."
            )
        client = MongoClient(self.cfg.mongodb_uri, serverSelectionTimeoutMS=10000)
        client.admin.command("ping")
        return client, client[self.cfg.mongodb_db][self.cfg.mongodb_collection]

    def load_documents(self, documents: list[dict[str, Any]]) -> dict[str, Any]:
        """Upsert nested Weather JSON documents into MongoDB Atlas (or local mirror)."""
        # Always write the local JSON document mirror for offline reproducibility
        self.local_mirror_path.write_text(json.dumps(documents, indent=2), encoding="utf-8")

        if self.cfg.mongo_mode == "atlas":
            client = None
            try:
                client, col = self._connect_collection()
                ops = [ReplaceOne({"_id": doc["_id"]}, doc, upsert=True) for doc in documents]
                result = col.bulk_write(ops, ordered=False)
                count = col.count_documents({"batch_month": self.cfg.batch_month})
                print(
                    f"  [MongoDB Atlas] Upserted {len(documents)} weather JSON docs into "
                    f"{self.cfg.mongodb_db}.{self.cfg.mongodb_collection} "
                    f"(matched={result.matched_count}, upserted={result.upserted_count}, "
                    f"total_in_collection={count})"
                )
                return {
                    "mongo_mode": "atlas",
                    "database": self.cfg.mongodb_db,
                    "collection": self.cfg.mongodb_collection,
                    "documents_stored": int(count),
                }
            except PyMongoError as exc:
                raise RuntimeError(f"MongoDB Atlas write failed: {exc}") from exc
            finally:
                if client is not None:
                    client.close()

        print(
            f"  [MongoDB Local Mirror] Stored {len(documents)} nested weather JSON docs -> "
            f"{self.local_mirror_path.name} (set `--mongo atlas` to push to MongoDB Atlas)"
        )
        return {
            "mongo_mode": "local",
            "database": self.cfg.mongodb_db,
            "collection": self.cfg.mongodb_collection,
            "documents_stored": len(documents),
        }

    def read_documents(self) -> list[dict[str, Any]]:
        """Read nested Weather JSON documents from MongoDB Atlas or local mirror."""
        if self.cfg.mongo_mode == "atlas":
            client = None
            try:
                client, col = self._connect_collection()
                docs = list(col.find({"batch_month": self.cfg.batch_month}))
                print(
                    f"  [MongoDB Atlas] Read {len(docs)} weather JSON docs from "
                    f"{self.cfg.mongodb_db}.{self.cfg.mongodb_collection}"
                )
                return docs
            finally:
                if client is not None:
                    client.close()

        if not self.local_mirror_path.exists():
            raise FileNotFoundError(
                f"Local MongoDB mirror not found: {self.local_mirror_path}"
            )
        return json.loads(self.local_mirror_path.read_text(encoding="utf-8"))
