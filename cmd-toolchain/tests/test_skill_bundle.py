import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from cmd_toolchain import skill_bundle as b, skill_manager as m

class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name)
        self.row={"source":"sample","path":"skills/sample","name":"sample"}
        self.source={"name":"sample","repository":"example/sample","commit":"a"*40}
        self.rows=[("100644","blob","a","skills/sample/SKILL.md"),
                   ("100644","blob","b","LICENSE"),
                   ("100644","blob","c","skills/other/LICENSE")]
        self.blobs={"a":b"---\nname: sample\n---\n# Sample\n","b":b"MIT License\n","c":b"Other license"}
    def fake_git(self,repo,*args):
        if args[:2]==("cat-file","-s"):return str(len(self.blobs[args[2]])).encode()
        if args[:2]==("cat-file","blob"):return self.blobs[args[2]]
        raise AssertionError(args)
    def stage(self):
        with patch.object(m,"git",side_effect=self.fake_git):
            m.store_stage(self.home,self.source["commit"],self.rows,self.source,self.row["path"],self.home)
            stage=b.check_stage(self.home,self.row,self.source)
            b.prepare_notices(self.home,self.rows,stage,self.row,self.source)
        return stage
    def test_bundle_has_unique_names(self):
        rows=b.bundle()
        self.assertEqual(len(rows),40)
        self.assertEqual(len({x["name"] for x in rows}),40)
    def test_notices_ancestor_only(self):
        stage=self.stage()
        self.assertEqual(b.notice_status(stage)["files"],["LICENSE"])
    def test_activation_provenance_and_modified_detection(self):
        self.stage()
        with patch.object(m,"catalog",return_value={"sample":self.source}),patch.object(b,"bundle",return_value=[self.row]):
            r=b.activate(self.home,"agents",{"sample"},True)
            self.assertEqual(r[0]["status"],"installed")
            self.assertTrue(b.status(self.home,"agents")[0]["installed"])
            self.assertEqual(b.activate(self.home,"agents",{"sample"},True)[0]["status"],"already-verified")
            dest=Path(r[0]["path"])
            self.assertEqual((dest/b.NOTICE_DIR/"LICENSE").read_bytes(),self.blobs["b"])
            (dest/"SKILL.md").write_text("changed")
            self.assertFalse(b.status(self.home,"agents")[0]["installed"])
            self.assertEqual(b.activate(self.home,"agents",{"sample"},True)[0]["status"],"deferred")
    def test_notice_tamper(self):
        stage=self.stage()
        (stage/"notices/LICENSE").write_text("changed")
        with self.assertRaises(ValueError): b.notice_status(stage)
    def test_documentation_only_defers_code(self):
        self.rows.append(("100644","blob","c","skills/sample/helper.py"))
        self.stage()
        with patch.object(m,"catalog",return_value={"sample":self.source}),patch.object(b,"bundle",return_value=[self.row]):
            self.assertEqual(b.activate(self.home,"agents",{"sample"},True)[0]["status"],"deferred")
            self.assertFalse((self.home/".agents/skills/sample").exists())

    def test_alias_is_deterministic_and_verified(self):
        stage=self.stage()
        row=dict(self.row,name="sample-tracking",alias_from="sample")
        with patch.object(m,"catalog",return_value={"sample":self.source}),patch.object(b,"bundle",return_value=[row]):
            r=b.activate(self.home,"agents",{"sample-tracking"},False)
            self.assertEqual(r[0]["status"],"installed")
            self.assertIn("name: sample-tracking", (Path(r[0]["path"])/"SKILL.md").read_text())
            self.assertIn("name: sample", (stage/"content/SKILL.md").read_text())
            self.assertTrue(b.status(self.home,"agents")[0]["installed"])

    def test_alias_adapts_agent_metadata(self):
        stage=self.stage()
        content=stage/"content"
        (content/"agents").mkdir()
        (content/"agents/openai.yaml").write_text('interface:\n  display_name: "Handoff"\n  default_prompt: "Use $sample to continue"\n')
        row=dict(self.row,name="sample-tracking",alias_from="sample")
        files=b.adapted_files(content,row)
        self.assertIn(b"$sample-tracking",files["agents/openai.yaml"])
        self.assertIn(b'Handoff Tracking',files["agents/openai.yaml"])
        self.assertIn(b'$sample to', (content/"agents/openai.yaml").read_bytes())
