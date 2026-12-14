import tempfile
import unittest
import subprocess
import json
from pathlib import Path
from handoff import snapshot, render

class TestHandoff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git('init'); self.git('config','user.name','Test'); self.git('config','user.email','test@example.invalid')
        self.file = self.root/'example.txt'
        self.file.write_text('initial'); self.git('add','example.txt'); self.git('commit','-m','initial')
    def git(self,*args):
        subprocess.run(['git','-C',str(self.root),*args],check=True,capture_output=True)
    def test_clean(self):
        self.assertEqual(snapshot(self.root)['tracked_changes'],0)
    def test_redaction(self):
        self.file.write_text('changed'); (self.root/'secret.txt').write_text('private')
        result=snapshot(self.root)
        self.assertEqual(result['status_codes'],[' M'])
        for key in ['paths','branch','commit','recent_commits']:
            self.assertNotIn(key,result)
        self.assertNotIn('example.txt',str(result))
    def test_identifiers(self):
        self.file.write_text('changed')
        result=snapshot(self.root,True)
        self.assertEqual(result['paths'],['example.txt'])
        self.assertIn(len(result['commit']),(40,64))
    def test_invalid_repo(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError): snapshot(d)
    def test_formats(self):
        report=snapshot(self.root)
        self.assertEqual(json.loads(render(report)),report)
        self.assertIn('下一步',render(report,'markdown','zh-TW'))
        self.assertIn('Next steps',render(report,'markdown','en'))
    def test_no_overwrite(self):
        output=self.root/'report.json'; output.write_text('keep')
        script=Path(__file__).resolve().parents[1]/'handoff.py'
        import sys
        result=subprocess.run([sys.executable,str(script),str(self.root),'-o',str(output)],capture_output=True)
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(output.read_text(),'keep')
