"""Markdown's encoded local links and mail addresses are valid references."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess
import sys
import unittest
class DocsLinks(unittest.TestCase):
    def test_encoded_relative_and_mailto(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"scripts").mkdir()
            (root/"docs").mkdir()
            script=root/"scripts"/"check_docs.py"
            shutil.copyfile(Path(__file__).resolve().parents[1]/"scripts"/"check_docs.py",script)
            (root/"docs"/"space file.md").write_text("ok")
            readme=root/"README.md"
            readme.write_text("[doc](docs/space%20file.md) and [contact](mailto:team@example.org)\n")
            result=subprocess.run([sys.executable,str(script)],capture_output=True,text=True,timeout=3)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            readme.write_text("[doc](docs/missing%20file.md)")
            result=subprocess.run([sys.executable,str(script)],capture_output=True,text=True,timeout=3)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("broken link",result.stderr)
