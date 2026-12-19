"""Offline tests for the download, resume and integrity checks. No model files needed."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import models


class ModelChecks(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.p=self.root/"qwen4-nvfp4"/"test.safetensors"
        self.p.parent.mkdir()
        self.m=dict(size=4,sha256=hashlib.sha256(b"1234").hexdigest(),
                    source=dict(repo="model",commit="test",path="test.safetensors"))

    def test_manifest(self):
        self.assertEqual(len(models.entries(which="nvidia")),10)
        self.assertEqual(len(models.entries(True)),2)
        self.assertEqual(sum(m["size"] for m in models.entries(which="nvidia").values()),48437806230)

    def test_dual(self):
        a=models.entries(which="nvidia")
        b=models.entries(which="lelabs")
        self.assertEqual(len(b),17)
        self.assertEqual(sum(m["size"] for m in b.values()),48437772423)
        self.assertEqual(len(a.keys() & b.keys()),3)
        self.assertEqual(sum(k.suffix==".safetensors" and k.parent.name=="qwen4-lelabs" for k in b),11)
        with self.assertRaises(ValueError): models.entries(which="bad")

    def test_checks(self):
        self.p.write_bytes(b"123")
        with self.assertRaises(ValueError):
            models.validate(self.p,self.m,False)
        self.p.write_bytes(b"abc4")
        models.validate(self.p,self.m,False)
        with self.assertRaises(ValueError):
            models.validate(self.p,self.m,True)
        files={self.p.relative_to(self.root):self.m}
        models.check_layout(self.root,files)
        (self.p.parent/"other.safetensors").touch()
        with self.assertRaises(ValueError):
            models.check_layout(self.root,files)

    def test_resume(self):
        tmp=self.p.with_name(self.p.name+".part")
        tmp.write_bytes(b"12")
        def transport(cmd):
            self.assertIn("-C",cmd)
            with tmp.open("ab") as f:f.write(b"34")
            return models.subprocess.CompletedProcess(cmd,0)
        with patch.dict(models.os.environ,HF_ENDPOINT="https://example.org"),patch.object(models.subprocess,"run",transport):
            models.fetch(self.root,[(self.p,self.m)])
        self.assertFalse(tmp.exists())
        models.validate(self.p,self.m,True)

    def test_low_disk_space(self):
        with patch.dict(models.os.environ,HF_ENDPOINT="https://example.org"),patch.object(models.shutil,"disk_usage") as disk:
            disk.return_value.free=1
            with self.assertRaisesRegex(ValueError,"Insufficient"):
                models.fetch(self.root,[(self.p,self.m)])


if __name__ == "__main__":
    unittest.main()
