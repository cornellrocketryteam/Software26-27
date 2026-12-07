import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.platform import flake_fetch as fetch
from tools.platform.runtime import PlatformError
SRC='/nix/store/'+'d'*32+'-source'
HASH='sha256-'+('A'*43)+'='
SELF='/nix/store/'+'s'*32+'-source'
def archive(*paths):return json.dumps({'path':SELF,'inputs':{f'in{i}':{'path':p,'inputs':{}} for i,p in enumerate(paths)}})

class FlakeFetch(unittest.TestCase):
    def fixture(self, directory):
        path=Path(directory)/'flake.lock'
        path.write_text(json.dumps({'version':7,'root':'root','nodes':{'root':{'inputs':{'dep':'dep'}},'dep':{'locked':{'type':'github','owner':'fixture','repo':'dep','rev':'a'*40,'narHash':HASH}}}}))
        self.path=path
        self.digest=hashlib.sha256(path.read_bytes()).hexdigest()
        return path

    def report(self, present=False, **extra):
        return {'lockSha256':self.digest,'assessment':'locked_sources_present' if present else 'missing_locked_sources',
                'inputs':[{'node':'dep','storePath':SRC}], 'missingPaths':[] if present else [SRC],
                'unverifiedPaths':[], 'unsupportedInputs':[], 'retained':False, 'pin':None, **extra}

    def test_preview_no_fetch_pin_or_state(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.fixture(d)
            with patch.object(fetch.flake_inputs,'execute',return_value=self.report()),patch.object(fetch,'run',side_effect=AssertionError('fetch')):
                result=fetch.execute(path,Path(d)/'state',pin=True)
            self.assertFalse(result['execute']);self.assertFalse(result['prepared']);self.assertIsNone(result['pin'])
            self.assertEqual(result['plannedSources'][0]['expectedHash'],HASH)
            self.assertFalse((Path(d)/'state').exists())

    def test_fetch_hash_verified_source_then_pin(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.fixture(d);calls=[]
            def run(args,**kwargs):
                calls.append(args);return archive(SRC)
            with patch.object(fetch.flake_inputs,'execute',side_effect=[self.report(),self.report(True),self.report(True,retained=True,pin={'root':'fixture'})]),patch.object(fetch,'run',side_effect=run):
                result=fetch.execute(path,Path(d)/'state',execute=True,pin=True)
            self.assertTrue(result['prepared']);self.assertTrue(result['retained'])
            self.assertFalse(result['offlineEvaluationValidated']);self.assertFalse(result['offlineBuildValidated'])
            command=calls[0]
            self.assertEqual(command[command.index('flake')+1],'archive')
            self.assertIn('--no-update-lock-file',command);self.assertEqual(command[-1],str(path.parent))
            self.assertEqual(command[command.index('max-jobs')+1],'0')
            self.assertEqual(result['fetchedPaths'],[SRC])

    def test_partial_failure_no_pin_or_false_success(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.fixture(d)
            with patch.object(fetch.flake_inputs,'execute',side_effect=[self.report(),self.report()]) as audit,patch.object(fetch,'run',side_effect=PlatformError('download failed')):
                result=fetch.execute(path,Path(d),execute=True,pin=True)
            self.assertFalse(result['prepared']);self.assertTrue(result['fetchFailed'])
            self.assertIsNone(result['pin']);self.assertEqual(audit.call_count,2)

    def test_archive_without_planned_source_refused(self):
        for output in [archive('/nix/store/'+'w'*32+'-source'),json.dumps({'path':SRC}),'[]','{"inputs":{"x":{}}}','not json']:
            with tempfile.TemporaryDirectory() as d:
                path=self.fixture(d)
                with patch.object(fetch.flake_inputs,'execute',side_effect=[self.report(),self.report(True)]),patch.object(fetch,'run',return_value=output):
                    result=fetch.execute(path,Path(d),execute=True)
                self.assertTrue(result['fetchFailed']);self.assertFalse(result['prepared'])

    def test_changed_lock_aborts_without_pin(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.fixture(d)
            def run(*args,**kwargs):
                path.write_text('{}');return archive(SRC)
            with patch.object(fetch.flake_inputs,'execute',return_value=self.report()) as audit,patch.object(fetch,'run',side_effect=run):
                with self.assertRaisesRegex(PlatformError,'changed'):fetch.execute(path,Path(d),execute=True,pin=True)
            self.assertEqual(audit.call_count,1)

    def test_unsupported_or_unverifiable_graph_rejected_before_fetch(self):
        for extra in [{'unsupportedInputs':['dep']},{'unverifiedPaths':[SRC]},{'assessment':'unverifiable'}]:
            with tempfile.TemporaryDirectory() as d:
                path=self.fixture(d)
                with patch.object(fetch.flake_inputs,'execute',return_value={**self.report(),**extra}),patch.object(fetch,'run',side_effect=AssertionError('fetch')):
                    with self.assertRaises(PlatformError):fetch.execute(path,Path(d),execute=True)

    def test_cli_preview_skips_unrelated_config_and_execute_failure_is_nonzero(self):
        from tools.platform import cli
        import contextlib, io
        with tempfile.TemporaryDirectory() as d, patch.object(cli,'state_directory',return_value=Path(d)), patch.object(cli,'load_config',side_effect=AssertionError('unrelated config')):
            with patch.object(fetch,'execute',return_value={'prepared':False}) as action, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(['flake-fetch']),0)
                self.assertFalse(action.call_args.kwargs['execute'])
                self.assertEqual(cli.main(['flake-fetch','--execute']),2)

    def test_present_sources_are_not_downloaded(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.fixture(d)
            with patch.object(fetch.flake_inputs,'execute',return_value=self.report(True)),patch.object(fetch,'run',side_effect=AssertionError('download')):
                result=fetch.execute(path,Path(d),execute=True)
            self.assertTrue(result['prepared']);self.assertFalse(result['fetchAttempted'])

    def test_changed_lock_before_pin_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            path=self.fixture(d)
            def audit(*args,**kwargs):
                if kwargs.get('pin'):
                    self.assertEqual(kwargs['expected_lock_sha256'],self.digest)
                    raise PlatformError('flake.lock changed since preparation')
                return self.report(True)
            with patch.object(fetch.flake_inputs,'execute',side_effect=audit),patch.object(fetch,'run',side_effect=AssertionError('download')):
                with self.assertRaisesRegex(PlatformError,'changed'):
                    fetch.execute(path,Path(d),execute=True,pin=True)

if __name__=='__main__':unittest.main()
