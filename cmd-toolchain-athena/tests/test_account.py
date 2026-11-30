"""No-credential first-login validation (never alters real system accounts)."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
ACCOUNT = runpy.run_path(str(ROOT / "user/athena-account"))


class TestFirstLogin(unittest.TestCase):
    def test_valid_usernames(self):
        validate = ACCOUNT["validate_name"]
        for value in ("athena", "builder", "agent01", "my_user"):
            self.assertEqual(validate(value), value)
        for value in ("root", "nobody", "x", "0test", "BadName", "../etc", "a" * 40):
            with self.assertRaises(ValueError):
                validate(value)

    def test_identity_is_private(self):
        method = ACCOUNT["identity"]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "identity.json"
            method.__globals__["STATE"] = path
            self.assertIsNone(method())
            path.write_text(json.dumps({
                "username": "builder", "uid": 1000,
                "password_hash": "$placeholder$",
            }))
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                method()
            path.chmod(0o600)
            self.assertEqual(method()["username"], "builder")

    def test_invalid_password_never_renames_linux_user(self):
        configure = ACCOUNT["configure"]
        rename = Mock(side_effect=AssertionError("Must not rename user"))
        with patch.dict(configure.__globals__, {
            "require_root": lambda: None,
            "identity": lambda: None,
            "rename_user": rename,
        }):
            with self.assertRaises(ValueError):
                configure("builder", "short")
        rename.assert_not_called()

    def test_tool_paths_are_explicit(self):
        values = ACCOUNT["TOOL_LINKS"]
        self.assertEqual(values[".config/atuin"], "/persist/atuin/config")
        self.assertEqual(values[".pixi"], "/persist/pixi/home")
        self.assertEqual(values[".config/mise"], "/persist/mise/config")
        self.assertEqual(values[".config/nix"], "/persist/nix-user/config")


if __name__ == "__main__":
    unittest.main()
