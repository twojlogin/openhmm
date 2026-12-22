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



class TestMyMachineProfile(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self._old_xdg = os.environ.get("XDG_CONFIG_HOME")

    def tearDown(self):
        if self._old_xdg is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self._old_xdg

    def test_my_machine_profile_shape(self):
        r = self.client.get("/api/my-machine-profile", headers=_auth_headers())
        self.assertEqual(r.status_code, 200)
        j = r.get_json()
        for k in ("model", "product_code", "support_search", "parts_lookup", "parts"):
            self.assertIn(k, j)
        self.assertIn("lenovo.com", j["support_search"].lower())
        self.assertIsInstance(j["parts"], dict)

    def test_save_local_fru_and_merge(self):
        import tempfile, json as _json
        with tempfile.TemporaryDirectory() as td:
            os.environ["XDG_CONFIG_HOME"] = td
            # save template
            r = self.client.post("/api/fru-local/save", headers={**_auth_headers(), "Content-Type":"application/json"}, json={})
            self.assertEqual(r.status_code, 200)
            j = r.get_json()
            self.assertTrue(j.get("ok"))
            saved = os.path.join(td, "openhmm", "fru_local.json")
            self.assertTrue(os.path.exists(saved))
            data = _json.loads(open(saved, encoding="utf-8").read())
            self.assertIsInstance(data, dict)
            self.assertGreater(len(data), 0)

            # merge is visible via FRU endpoint for saved model
            import urllib.parse
            model = j.get("model")
            r2 = self.client.get(f"/api/fru/{urllib.parse.quote(model, safe='')}?lang=en", headers=_auth_headers())
            self.assertEqual(r2.status_code, 200)
            j2 = r2.get_json()
            # saved entry should be returned (not unknown fallback)
            self.assertNotEqual(j2.get("status"), "unknown_model")




def test_find_fru_entry_exact_and_case_insensitive():
    from core import fru_store
    db = {"ThinkPad T480": {"parts": {"battery": {"fru": "01AV427"}}}}
    assert fru_store.find_fru_entry(db, "ThinkPad T480")["parts"]["battery"]["fru"] == "01AV427"
    assert fru_store.find_fru_entry(db, "thinkpad t480")["parts"]["battery"]["fru"] == "01AV427"


def test_find_fru_entry_mtm_machine_match():
    from core import fru_store
    db = {"20L6": {"parts": {"battery": {"fru": "SB10K97586"}}}}
    mi = {"product_code": "20L6", "model": "ThinkPad T480", "product_version": "ThinkPad T480"}
    assert fru_store.find_fru_entry(db, "ThinkPad T480", machine_info=mi)["parts"]["battery"]["fru"] == "SB10K97586"


def test_find_fru_entry_prefix_and_unknown():
    from core import fru_store
    db = {"T480": {"parts": {"fan": {"fru": "01YR202"}}}}
    assert fru_store.find_fru_entry(db, "T480s", machine_info={})["parts"]["fan"]["fru"] == "01YR202"
    assert fru_store.find_fru_entry(db, "Totally Unknown XYZ", machine_info={}) is None


if __name__ == "__main__":
    unittest.main()
