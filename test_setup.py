import os
import unittest
from unittest.mock import patch

from backend import config
from setup import step3_create_admin


class BootstrapTests(unittest.TestCase):
    def test_configured_or_ephemeral_key(self):
        value = os.environ.get("SECRET_KEY", "").strip()
        if value:
            self.assertEqual(config.settings.SECRET_KEY, value)
        else:
            self.assertGreaterEqual(len(config.settings.SECRET_KEY), 32)

    def test_setup_omits_admin_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(step3_create_admin())

    def test_incomplete_or_short_admin_credentials(self):
        for pwd in ["", "too short", "a" * 73]:
            with patch.dict(os.environ, {"BOOTSTRAP_ADMIN_EMAIL": "sample@example.org",
                                         "BOOTSTRAP_ADMIN_PASSWORD": pwd}, clear=True):
                with self.assertRaises(ValueError):
                    step3_create_admin()
