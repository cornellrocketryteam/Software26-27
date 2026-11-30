"""Exercise source handoffs using disposable real Git repositories."""
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT=Path(__file__).resolve().parents[2]/'scripts/prepare-return-handoff.py'

class HandoffTests(unittest.TestCase):
    def git(self,root,*args):
        return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()

    def fixture(self,root):
        self.git(root,'init','-b','kaleb_branch')
        self.git(root,'config','user.email','fixture@example.invalid')
        self.git(root,'config','user.name','Fixture')
        guide=root/'docs/operations/combined-return-handoff.md'
        guide.parent.mkdir(parents=True);guide.write_text('Committed guide\n')
        (root/'flake.lock').write_text('{}\n')
        self.git(root,'add','.');self.git(root,'commit','-m','fixture')
        return self.git(root,'rev-parse','HEAD')

    def run_tool(self,root,out,*args):
        return subprocess.run(['python3',str(SCRIPT),'--repository',str(root),'--output',str(out),*args],text=True,capture_output=True)

    def test_committed_source_only_and_standalone_clone(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'repo';root.mkdir();rev=self.fixture(root)
            (root/'docs/operations/combined-return-handoff.md').write_text('Dirty guide\n')
            (root/'private-secret').write_text('not for transfer')
            out=Path(d)/'handoff';r=self.run_tool(root,out)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual((out/'SOURCE_REVISION').read_text().strip(),rev)
            self.assertEqual((out/'TESTING.md').read_text(),'Committed guide\n')
            self.assertEqual(set(p.name for p in out.iterdir()),{'source.bundle','SOURCE_REVISION','TESTING.md','SHA256SUMS'})
            for line in (out/'SHA256SUMS').read_text().splitlines():
                digest,name=line.split('  ')
                self.assertEqual(hashlib.sha256((out/name).read_bytes()).hexdigest(),digest)
            clone=Path(d)/'clone'
            subprocess.run(['git','clone','--branch','kaleb_branch',str(out/'source.bundle'),str(clone)],check=True,capture_output=True)
            self.assertEqual(self.git(clone,'rev-parse','HEAD'),rev)
            self.assertFalse((clone/'private-secret').exists())
            self.assertEqual(self.git(root,'branch','--show-current'),'kaleb_branch')

    def test_existing_destination_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'repo';root.mkdir();self.fixture(root)
            out=Path(d)/'handoff';out.mkdir();(out/'keep').write_text('keep')
            r=self.run_tool(root,out)
            self.assertNotEqual(r.returncode,0)
            self.assertEqual((out/'keep').read_text(),'keep')
            self.assertEqual(len(list(out.iterdir())),1)

    def test_wrong_branch_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'repo';root.mkdir();self.fixture(root)
            self.git(root,'switch','-c','other')
            out=Path(d)/'handoff';r=self.run_tool(root,out)
            self.assertNotEqual(r.returncode,0)
            self.assertFalse(out.exists())

    def test_failed_bundle_preparation_removes_partial_directory(self):
        spec=importlib.util.spec_from_file_location('return_handoff',SCRIPT)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'repo';root.mkdir();self.fixture(root)
            out=Path(d)/'handoff'
            with patch.object(module.subprocess,'run',side_effect=OSError('fixture clone failure')):
                # Capture the initial read-only Git calls before injecting the
                # clone failure, since check_output also delegates to run.
                responses=[b'kaleb_branch\n',b'a'*40+b'\n',b'guide\n']
                with patch.object(module,'git',side_effect=responses):
                    with self.assertRaises(OSError):module.prepare(root,out)
            self.assertFalse(out.exists())

if __name__=='__main__':unittest.main()
