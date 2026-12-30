import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.api.routes import health_check
from backend.database.db import Base


class ReadinessTests(unittest.TestCase):
    def test_requires_application_schema(self):
        engine = create_engine("sqlite://")
        with Session(engine) as db:
            with self.assertRaises(HTTPException) as error:
                health_check(db)
            self.assertEqual(error.exception.status_code, 503)
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            self.assertEqual(health_check(db)["database"], "connected")
        engine.dispose()
