#!/usr/bin/env python3
"""Regresje dla poprawek bezpieczeństwa/destrukcyjnych zachowań."""
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
CORE = os.path.join(ROOT, "src", "core")
PY = os.path.join(ROOT, ".venv", "bin", "python")
if not os.path.exists(PY):
    PY = sys.executable

sys.path.insert(0, CORE)


class TestDashboardKillSafety(unittest.TestCase):
    def test_no_broad_openhmm_pgrep(self):
        src = open(os.path.join(ROOT, "dashboard"), encoding="utf-8").read()
        self.assertNotIn("pgrep -f 'core/app.py|openhmm.*dashboard'", src)
        self.assertNotIn("grep -qE 'openhmm|src.core.app|src/core/app|core/app.py'", src)

    def test_kills_only_repo_app_path(self):
        src = open(os.path.join(ROOT, "dashboard"), encoding="utf-8").read()
        self.assertIn('app_py="$ROOT/src/core/app.py"', src)
        self.assertIn('grep -Fq "$app_py"', src)

    def test_is_ours_recognizes_token_protected_instance(self):
        # When token is enabled, /api/hardware returns 401 JSON (not "machine").
        # Dashboard must still recognize its own protected instance.
        src = open(os.path.join(ROOT, "dashboard"), encoding="utf-8").read()
        self.assertIn('"unauthorized"', src)
        self.assertIn('X-OpenHMM-Token', src)


class TestEnsureEnvNoAutoSudo(unittest.TestCase):
    def test_no_automatic_sudo_install(self):
        src = open(os.path.join(ROOT, "_ensure_env.sh"), encoding="utf-8").read()
        for line in src.splitlines():
            stripped = line.lstrip()
            # Allow sudo only inside echo/instructional text, never as an executed command.
            if stripped.startswith("sudo "):
                self.fail(f"sudo command should not be executed automatically: {line}")
        self.assertIn("does not install system packages automatically", src)


class TestSecBridgeDirRestriction(unittest.TestCase):
    def test_env_override_outside_bundled_is_ignored(self):
        import importlib
        import sec_bridge
        with tempfile.TemporaryDirectory() as td:
            # Create a fake script with same name in attacker-controlled dir
            script = os.path.join(td, "preflight_check.sh")
            with open(script, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\necho PWNED\n")
            os.chmod(script, 0o755)
            old = os.environ.get("OPENHMM_SEC_DIR")
            try:
                os.environ["OPENHMM_SEC_DIR"] = td
                importlib.reload(sec_bridge)
                self.assertEqual(os.path.realpath(sec_bridge.SEC_DIR),
                                 os.path.realpath(sec_bridge._BUNDLED_SEC_DIR))
            finally:
                if old is None:
                    os.environ.pop("OPENHMM_SEC_DIR", None)
                else:
                    os.environ["OPENHMM_SEC_DIR"] = old
                importlib.reload(sec_bridge)


class TestAppRemoteBindGuard(unittest.TestCase):
    def test_refuses_non_local_host_without_opt_in(self):
        env = os.environ.copy()
        env["OPENHMM_HOST"] = "0.0.0.0"
        env["OPENHMM_PORT"] = "59999"
        env.pop("OPENHMM_ALLOW_REMOTE", None)
        env["PYTHONPATH"] = os.path.join(ROOT, "src")
        r = subprocess.run(
            [PY, "-c", "from core.app import serve; serve()"],
            cwd=ROOT, capture_output=True, text=True, env=env, timeout=20,
        )
        self.assertNotEqual(r.returncode, 0)
        out = r.stdout + r.stderr
        self.assertIn("Refusing to bind dashboard to non-local host", out)


class TestSetupEmulatorsSafeExtraction(unittest.TestCase):
    def _run_helper(self, kind, archive, dest):
        script = os.path.join(ROOT, "tools", "setup_emulators.sh")
        # Extract helper by sourcing and calling via bash -c is messy; test via python snippet mirroring behavior.
        # Instead, run the helper function through bash.
        cmd = f'source {script!s}; _safe_archive_check {kind} {archive!s} {dest!s}'
        return subprocess.run(["bash", "-c", cmd], cwd=ROOT, capture_output=True, text=True, timeout=30)

    def test_zip_slip_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            archive = os.path.join(td, "bad.zip")
            dest = os.path.join(td, "out")
            os.mkdir(dest)
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("../evil.txt", "pwned")
            r = self._run_helper("zip", archive, dest)
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(os.path.exists(os.path.join(td, "evil.txt")))

    def test_tar_slip_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            archive = os.path.join(td, "bad.tar.gz")
            dest = os.path.join(td, "out")
            os.mkdir(dest)
            with tarfile.open(archive, "w:gz") as t:
                info = tarfile.TarInfo(name="../evil.txt")
                data = b"pwned"
                info.size = len(data)
                t.addfile(info, io.BytesIO(data))
            r = self._run_helper("tar", archive, dest)
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(os.path.exists(os.path.join(td, "evil.txt")))

    def test_tar_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            archive = os.path.join(td, "bad.tar.gz")
            dest = os.path.join(td, "out")
            os.mkdir(dest)
            with tarfile.open(archive, "w:gz") as t:
                info = tarfile.TarInfo(name="link")
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                t.addfile(info)
            r = self._run_helper("tar", archive, dest)
            self.assertNotEqual(r.returncode, 0)


class TestInstallCleanupScope(unittest.TestCase):
    def test_excludes_git_and_venv(self):
        src = open(os.path.join(ROOT, "install.sh"), encoding="utf-8").read()
        self.assertIn('-path "$ROOT/.git"', src)
        self.assertIn('-path "$ROOT/.venv"', src)


class TestDashboardTokenAuth(unittest.TestCase):
    def test_remote_bind_requires_token(self):
        env = os.environ.copy()
        env["OPENHMM_HOST"] = "0.0.0.0"
        env["OPENHMM_PORT"] = "59998"
        env["OPENHMM_ALLOW_REMOTE"] = "1"
        env.pop("OPENHMM_TOKEN", None)
        env.pop("OPENHMM_TOKEN_FILE", None)
        env["XDG_CONFIG_HOME"] = os.path.join(ROOT, ".tmp-test-no-config")
        env["PYTHONPATH"] = os.path.join(ROOT, "src")
        r = subprocess.run(
            [PY, "-c", "from core.app import serve; serve()"],
            cwd=ROOT, capture_output=True, text=True, env=env, timeout=40,
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("OPENHMM_TOKEN", r.stdout + r.stderr)

    def test_token_required_when_configured(self):
        import socket, time, urllib.request, urllib.error
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = os.environ.copy()
        env["OPENHMM_HOST"] = "127.0.0.1"
        env["OPENHMM_PORT"] = str(port)
        env["OPENHMM_TOKEN"] = "test-secret-token"
        proc = subprocess.Popen(
            [PY, "app.py"],
            cwd=CORE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        try:
            base = f"http://127.0.0.1:{port}"
            up = False
            for _ in range(50):
                try:
                    urllib.request.urlopen(base + "/favicon.ico", timeout=1)
                    up = True
                    break
                except urllib.error.HTTPError as e:
                    if e.code in (401, 204):
                        up = True
                        break
                except Exception:
                    time.sleep(0.2)
            if not up:
                self.skipTest("server did not start")
            # No token -> 401
            try:
                urllib.request.urlopen(base + "/api/lang/en", timeout=5)
                self.fail("expected 401")
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 401)
            # Correct token -> 200
            req = urllib.request.Request(base + "/api/lang/en", headers={"X-OpenHMM-Token": "test-secret-token"})
            with urllib.request.urlopen(req, timeout=5) as r:
                self.assertEqual(r.status, 200)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


class TestTokenStoreFailClosed(unittest.TestCase):
    def test_explicit_token_file_missing_fails_closed(self):
        import token_store
        old = os.environ.get("OPENHMM_TOKEN_FILE")
        old_tok = os.environ.get("OPENHMM_TOKEN")
        try:
            os.environ.pop("OPENHMM_TOKEN", None)
            os.environ["OPENHMM_TOKEN_FILE"] = "/tmp/definitely-missing-openhmm-token-xyz"
            with self.assertRaises(ValueError):
                token_store.resolve_openhmm_token()
        finally:
            if old is None:
                os.environ.pop("OPENHMM_TOKEN_FILE", None)
            else:
                os.environ["OPENHMM_TOKEN_FILE"] = old
            if old_tok is None:
                os.environ.pop("OPENHMM_TOKEN", None)
            else:
                os.environ["OPENHMM_TOKEN"] = old_tok

    def test_explicit_token_file_empty_fails_closed(self):
        import token_store
        old = os.environ.get("OPENHMM_TOKEN_FILE")
        old_tok = os.environ.get("OPENHMM_TOKEN")
        try:
            with tempfile.NamedTemporaryFile("w", delete=False) as f:
                f.write("\n")
                p = f.name
            os.environ.pop("OPENHMM_TOKEN", None)
            os.environ["OPENHMM_TOKEN_FILE"] = p
            with self.assertRaises(ValueError):
                token_store.resolve_openhmm_token()
        finally:
            try:
                os.unlink(p)
            except Exception:
                pass
            if old is None:
                os.environ.pop("OPENHMM_TOKEN_FILE", None)
            else:
                os.environ["OPENHMM_TOKEN_FILE"] = old
            if old_tok is None:
                os.environ.pop("OPENHMM_TOKEN", None)
            else:
                os.environ["OPENHMM_TOKEN"] = old_tok


class TestHostHeaderHardening(unittest.TestCase):
    def test_non_local_host_rejected_in_default_mode(self):
        import app as appmod
        old = os.environ.pop("OPENHMM_ALLOW_REMOTE", None)
        try:
            client = appmod.app.test_client()
            r = client.get("/api/lang/en", headers={"Host": "evil.example"})
            self.assertEqual(r.status_code, 421)
        finally:
            if old is not None:
                os.environ["OPENHMM_ALLOW_REMOTE"] = old

    def test_localhost_host_allowed(self):
        import app as appmod
        old = os.environ.pop("OPENHMM_ALLOW_REMOTE", None)
        try:
            client = appmod.app.test_client()
            r = client.get("/api/lang/en", headers={"Host": "127.0.0.1:8080"})
            self.assertNotEqual(r.status_code, 421)
        finally:
            if old is not None:
                os.environ["OPENHMM_ALLOW_REMOTE"] = old


class TestSameOriginMutations(unittest.TestCase):
    def test_post_bad_origin_rejected(self):
        import app as appmod
        client = appmod.app.test_client()
        r = client.post("/api/can-i-run", json={"profile_id": "nope"}, headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status_code, 403)

    def test_post_bad_sec_fetch_site_rejected(self):
        import app as appmod
        client = appmod.app.test_client()
        r = client.post("/api/can-i-run", json={"profile_id": "nope"}, headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(r.status_code, 403)

    def test_post_same_origin_allowed_to_reach_handler(self):
        import app as appmod
        client = appmod.app.test_client()
        r = client.post("/api/can-i-run", json={"profile_id": "nope"}, headers={"Origin": "http://localhost"})
        # Should pass origin check (may be 401 if token is configured in this env, or 404 from handler).
        self.assertNotEqual(r.status_code, 403)
        self.assertIn(r.status_code, (401, 404))


if __name__ == "__main__":
    unittest.main()
