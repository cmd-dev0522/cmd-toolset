"""Mocked tests for repository bootstrap commands. No host changes."""
# -*- coding: utf-8 -*-
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cmd_toolchain import repository_runtime as runtime


class RepoBootstrapSafetyTests(unittest.TestCase):
    def test_chaotic_uses_official_key_and_signed_packages(self):
        calls=[]
        def run(argv, **kw):
            calls.append((list(argv),kw))
            if argv[1:3]==["pacman-key","--finger"]:
                return SimpleNamespace(stdout="pub rsa / " + runtime.CHAOTIC_ID)
            return SimpleNamespace(returncode=0,stdout="")
        with (tempfile.TemporaryDirectory() as td,
              patch.object(runtime,"sections",return_value=set()),
              patch.object(Path,"is_file",return_value=True),
              patch.object(runtime,"_backup_conf",return_value="/backup/conf")):
            b=runtime._add_chaotic(run,Path(td)/"pacman.conf")
        self.assertEqual(b,"/backup/conf")
        keys=[c[0] for c in calls]
        self.assertIn(["sudo","pacman-key","--recv-key",runtime.CHAOTIC_ID,
                       "--keyserver","keyserver.ubuntu.com"],keys)
        self.assertIn(["sudo","pacman","-U",runtime.CHAOTIC_KEYRING],keys)
        self.assertIn(["sudo","pacman","-U",runtime.CHAOTIC_MIRRORS],keys)
        self.assertEqual(keys[-1][:3],["sudo","tee","-a"])
        self.assertIn("[chaotic-aur]",calls[-1][1]["input"])

    def test_key_mismatch_aborts_before_trusting(self):
        calls=[]
        def run(argv,**kw):
            calls.append(argv)
            return SimpleNamespace(stdout="wrong key!",returncode=0)
        with (patch.object(runtime,"sections",return_value=set()),
              patch.object(Path,"is_file",return_value=True)):
            with self.assertRaisesRegex(RuntimeError,"fingerprint"):
                runtime._add_chaotic(run,Path("/etc/pacman.conf"))
        self.assertEqual(len(calls),2)
        self.assertNotIn(["sudo","pacman-key","--lsign-key",runtime.CHAOTIC_ID],calls)

    def test_garuda_is_inserted_search_only_after_arch(self):
        with tempfile.TemporaryDirectory() as td:
            conf=Path(td)/"pacman.conf"
            conf.write_text("[core]\nServer = official\n[extra]\nServer = official\n"
                            "[chaotic-aur]\nInclude = /etc/pacman.d/chaotic-mirrorlist\n")
            outputs={}
            def run(argv,**kw):
                if argv[1]=="install":
                    outputs["updated"]=Path(argv[-2]).read_text()
                return SimpleNamespace(returncode=0)
            with (patch.object(runtime,"sections",return_value={"core","extra","chaotic-aur"}),
                  patch.object(Path,"is_file",return_value=True),
                  patch.object(runtime,"_backup_conf",return_value="/backup/conf")):
                runtime._add_garuda(run,conf)
            text=outputs["updated"]
            self.assertLess(text.index("[extra]"),text.index("[garuda]"))
            self.assertLess(text.index("[garuda]"),text.index("[chaotic-aur]"))
            self.assertIn("Usage = Sync Search",text)

    def test_verified_athena_fetched_before_any_write(self):
        p={"enabled":True,"actions":[{"id":"athena_blackarch"}],
           "native_packages":[],"deferred":{},
           "requires_full_upgrade":True}
        events=[]
        with (patch.object(runtime,"prepare_bootstrap",side_effect=lambda needed:
                            events.append("verify") or {"athena":b"x","blackarch":b"x"}),
              patch.object(runtime,"install_repositories",side_effect=lambda **kw:
                           events.append("apply") or {"added":["athena","blackarch"],
                                                       "backup":"/backup/pacman.conf"}),
              patch.object(runtime,"sections",return_value=set())):
            out=runtime.apply_actions(p,conf=Path("/tmp/pacman.conf"))
        self.assertEqual(events,["verify","apply"])
        self.assertEqual(out["backups"],["/backup/pacman.conf"])

    def test_post_packages_only_selected_actions(self):
        events=[]
        def run(argv,**kw):
            events.append(argv)
        p={"enabled":True,"actions":[{"id":"flathub"},{"id":"nix_daemon"}]}
        out=runtime.apply_post_packages(p,run=run)
        self.assertEqual(out,["flathub","nix_daemon"])
        self.assertEqual(events[0][:4],["flatpak","remote-add","--user","--if-not-exists"])
        self.assertEqual(events[1],["sudo","systemctl","enable","--now","nix-daemon.socket"])


if __name__=="__main__":
    unittest.main()
