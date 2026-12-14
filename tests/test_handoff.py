import tempfile
import unittest
import subprocess
from pathlib import Path
from handoff import snapshot

class TestHandoff(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                subprocess.run(['git','-C',d,*args],check=True,capture_output=True)
            git('init'); git('config','user.name','Test'); git('config','user.email','test@example.invalid')
            f=Path(d)/'example.txt'; f.write_text('initial'); git('add','example.txt'); git('commit','-m','initial')
            self.assertEqual(snapshot(d)['status'], [])
            f.write_text('changed'); (Path(d)/'secret.txt').write_text('private')
            result=snapshot(d)
            self.assertEqual(result['status'], [' M example.txt'])
            self.assertEqual(len(result['commit']),40)
            self.assertNotIn('private',str(result))
    def test_invalid_repo(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError): snapshot(d)
