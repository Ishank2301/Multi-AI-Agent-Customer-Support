"""Offline generation fixtures plus SQL and FAISS integration tests."""
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.agents.llm_client import LLMClient, ReplyUnavailable
from backend.config import settings
from backend.database.db import Base, ChatSession, Message, User, get_db
from backend.api import routes
from backend.api.auth import get_current_user
from backend.rag.document_processor import split_text
from backend.rag.retriever import FAISSRetriever
from fastapi import FastAPI


class GenerationTests(unittest.IsolatedAsyncioTestCase):
    async def test_masked_transient_only(self):
        client = LLMClient()
        client._config = {"model": "fixture"}
        error = RuntimeError("provider secret")
        create = AsyncMock(side_effect=error)
        client._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        for status, calls in [(401, 1), (429, 2), (503, 2)]:
            error.status_code = status
            create.reset_mock()
            with self.assertLogs("backend.agents.llm_client", level="WARNING") as logged:
                with self.assertRaises(ReplyUnavailable) as caught:
                    await client.chat([])
            self.assertNotIn("provider secret", str(caught.exception) + repr(logged.output))
            self.assertEqual(create.await_count, calls)


class IndexTests(unittest.TestCase):
    def test_real_index_manifest_and_sources(self):
        self.assertEqual(split_text("abc", 5, 2), ["abc"])
        with self.assertRaises(ValueError):
            split_text("abc", 2, 2)
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            path = data / "refund.txt"
            path.write_text("Thirty days.", encoding="utf8")
            fixture = SimpleNamespace(
                embed_texts=lambda texts: np.ones((len(texts), 2), dtype="float32"),
                embed_query=lambda q: np.ones((1, 2), dtype="float32"),
            )
            with patch.multiple(settings, KNOWLEDGE_BASE_DIR=data, VECTOR_STORE_PATH=data), patch(
                "backend.rag.retriever.get_embedding_manager", return_value=fixture
            ):
                self.assertEqual(FAISSRetriever().build_index()["status"], "built")
                index = FAISSRetriever()
                self.assertEqual(index.build_index()["status"], "reloaded")
                hit = index.retrieve("return")[0]
                self.assertEqual((hit.source, hit.chunk_id, hit.text), ("refund", 0, path.read_text()))
                with patch.object(settings, "EMBEDDING_MODEL", "new-model"):
                    self.assertFalse(index.is_ready)
                with patch.object(settings, "CHUNK_SIZE", 100):
                    self.assertFalse(index.is_ready)
                path.write_text("Seven days.", encoding="utf8")
                self.assertEqual(index.retrieve("return"), [])
                (data / "manifest.json").unlink()
                self.assertFalse(index.is_ready)


class SupportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        url = os.getenv("TECHMART_TEST_DATABASE_URL") or "sqlite:///" + str(Path(cls.tmp.name) / "test.db")
        cls.engine = create_engine(url)
        Base.metadata.create_all(cls.engine)
        cls.factory = sessionmaker(cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()
        cls.tmp.cleanup()

    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(routes.router)
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        with self.factory() as db:
            self.owner, self.other = [
                User(name="Test", email=f"{uuid.uuid4()}@example.org", password_hash="unused")
                for _ in range(2)
            ]
            db.add_all([self.owner, self.other])
            db.commit()

        def connection():
            with self.factory() as db:
                yield db

        self.app.dependency_overrides[get_db] = connection
        self.app.dependency_overrides[get_current_user] = lambda: self.owner

    def test_archived_session_access(self):
        a, b = [self.client.post("/sessions").json()["id"] for _ in range(2)]
        self.app.dependency_overrides[get_current_user] = lambda: self.other
        self.assertEqual(self.client.post(f"/sessions/{a}/archive").status_code, 404)
        self.assertEqual(self.client.get(f"/sessions/{a}/history").status_code, 404)
        self.app.dependency_overrides[get_current_user] = lambda: self.owner
        self.assertEqual(self.client.post(f"/sessions/{a}/archive").status_code, 200)
        self.assertEqual(self.client.post("/sessions/archive-all").status_code, 200)
        with self.factory() as db:
            for session in [a, b]:
                self.assertFalse(db.get(ChatSession, session).is_active)
                self.assertEqual(self.client.get(f"/sessions/{session}/history").status_code, 404)
                self.assertEqual(self.client.post("/chat", json={"session_id": session, "message":"Hello"}).status_code, 404)
                self.assertEqual(self.client.post("/tickets/create", params={"session_id":session,"subject":"a"}).status_code, 404)
        self.assertEqual(self.client.get("/sessions").json(), [])

    def test_shared_limit(self):
        for expected in (True, True, False):
            with self.factory() as db:
                self.assertEqual(routes.check_rate_limit(db, self.owner.id, 2), expected)

    def test_failed_turn_retry(self):
        from backend.agents.llm_client import get_llm_client
        model = get_llm_client()
        with patch.object(model, "_config", {"api_key": ""}), patch.object(model, "_client", None):
            payload = {"message": "Return policy"}
            with patch.object(settings, "RAG_ENABLED", False):
                result = self.client.post("/chat", json=payload)
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json()["detail"]["code"], "model_unavailable")
            session = payload["session_id"] = result.json()["detail"]["session_id"]
            with patch.object(settings, "RAG_ENABLED", True):
                result = self.client.post("/chat", json=payload)
            self.assertEqual(result.json()["detail"]["code"], "evidence_unavailable")
            with self.factory() as db:
                self.assertEqual(db.query(Message).filter_by(session_id=session).count(), 0)
            with patch.object(settings, "RAG_ENABLED", False), patch.object(model, "chat", AsyncMock(return_value="Answer")):
                result = self.client.post("/chat", json=payload)
            self.assertEqual(result.json()["response"], "Answer")
            self.assertEqual(len(self.client.get(f"/sessions/{session}/history").json()["messages"]), 2)
