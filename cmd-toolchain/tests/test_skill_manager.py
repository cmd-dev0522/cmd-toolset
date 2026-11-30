from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from cmd_toolchain import skill_manager as m

class SkillManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name)
        self.rows=[("100644","blob","a","skills/sample/SKILL.md"),
                   ("100755","blob","b","skills/sample/scripts/check.sh")]
        self.blobs={"a":b"# Sample\n","b":b"echo not executed\n"}
        self.row={"name":"sample","repository":"example/sample"}
    def fake_git(self,repo,*args):
        if args[:2]==("cat-file","-s"):return str(len(self.blobs[args[2]])).encode()
        if args[:2]==("cat-file","blob"):return self.blobs[args[2]]
        raise AssertionError(args)
    def stage(self):
        with patch.object(m,"git",side_effect=self.fake_git):
            return m.store_stage(self.home,"a"*40,self.rows,self.row,"skills/sample",self.home)
    def test_catalog_has_14_pinned_sources(self):
        self.assertEqual(len(m.catalog()),14)
        self.assertTrue(all(m.SHA.fullmatch(x["commit"]) for x in m.catalog().values()))
    def test_discover(self):
        self.assertEqual(m.skill_paths(self.rows),["skills/sample"])
    def test_stage_install_and_no_overwrite(self):
        s=self.stage()
        self.assertFalse(s["activated"])
        r=m.install_stage(self.home,s["stage_id"],"agents","sample")
        dest=Path(r["installed"])
        self.assertEqual((dest/"SKILL.md").read_bytes(),self.blobs["a"])
        self.assertFalse((dest/"scripts/check.sh").stat().st_mode & 0o111)
        with self.assertRaises(FileExistsError):
            m.install_stage(self.home,s["stage_id"],"agents","sample")
    def test_tamper(self):
        s=self.stage()
        (Path(s["path"])/"content/SKILL.md").write_text("changed")
        with self.assertRaises(ValueError):
            m.install_stage(self.home,s["stage_id"],"codex","sample")
    def test_symlink_tree(self):
        self.rows.append(("120000","blob","x","skills/sample/link"))
        with self.assertRaises(ValueError): self.stage()
    def test_traversal(self):
        self.rows.append(("100644","blob","a","skills/sample/../../oops"))
        with self.assertRaises(ValueError): self.stage()
    def test_symlink_agent(self):
        s=self.stage()
        other=self.home/"other";other.mkdir()
        (self.home/".claude").symlink_to(other)
        with self.assertRaises(ValueError):
            m.install_stage(self.home,s["stage_id"],"claude","sample")
        self.assertEqual(list(other.iterdir()),[])
