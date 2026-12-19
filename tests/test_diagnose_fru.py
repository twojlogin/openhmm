import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from core.app import app, OPENHMM_TOKEN  # noqa: E402


def _auth_headers():
    if OPENHMM_TOKEN:
        return {"X-OpenHMM-Token": OPENHMM_TOKEN}
    return {}


class TestDiagnoseAndFru(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_diagnose_endpoint_shape(self):
        r = self.client.get("/api/diagnose", headers=_auth_headers())
        self.assertEqual(r.status_code, 200)
        j = r.get_json()
        self.assertIsInstance(j, dict)
        self.assertIn(j.get("overall"), ("ok", "warn", "crit", "unknown"))
        self.assertIsInstance(j.get("checks"), dict)
        for key in ("cpu", "ram", "disk", "gpu", "temp", "fan", "battery"):
            self.assertIn(key, j["checks"])
            self.assertIn("status", j["checks"][key])
            self.assertIn("detail", j["checks"][key])
        self.assertIsInstance(j.get("notes"), list)
        self.assertIn("machine", j)
        self.assertIn("cpu", j)

    def test_fru_known_model(self):
        r = self.client.get("/api/fru/ThinkPad%20T440p?lang=en", headers=_auth_headers())
        self.assertEqual(r.status_code, 200)
        j = r.get_json()
        self.assertIsInstance(j, dict)
        self.assertNotEqual(j.get("fallback"), True)
        self.assertIn("parts", j)
        self.assertIsInstance(j["parts"], dict)
        self.assertGreater(len(j["parts"]), 0)

    def test_fru_unknown_model_fallback_contract(self):
        r = self.client.get("/api/fru/ThinkPad%20X999%20Ultra?lang=en", headers=_auth_headers())
        # Unknown model is honest: not found in local DB, but returns useful fallback (no fake FRU numbers).
        self.assertEqual(r.status_code, 404)
        j = r.get_json()
        self.assertIsInstance(j, dict)
        self.assertTrue(j.get("fallback"))
        self.assertEqual(j.get("status"), "unknown_model")
        # Backward-compat fields (kept so older clients/scripts don't break)
        self.assertEqual(j.get("error"), "model not in db")
        self.assertIsInstance(j.get("models"), list)
        # Useful payload
        self.assertIsInstance(j.get("note"), str)
        self.assertTrue(j.get("note"))
        self.assertIsInstance(j.get("support_search"), str)
        self.assertIn("lenovo.com", j.get("support_search", "").lower())
        self.assertIsInstance(j.get("parts"), dict)
        self.assertGreater(len(j["parts"]), 0)
        # No fake FRU numbers
        for part in j["parts"].values():
            self.assertIn("fru", part)
            self.assertNotRegex(str(part.get("fru", "")), r"^[0-9A-Z]{7}$")
            self.assertTrue(part.get("desc") or part.get("desc_en"))


if __name__ == "__main__":
    unittest.main()
