import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.platform import input_transfer as transfer
from tools.platform.runtime import PlatformError
DRV='/nix/store/'+'a'*32+'-fixture.drv'
SRC='/nix/store/'+'b'*32+'-source'
KEY='fixture:'+'A'*43+'='

def audit(ok=True):
    return {'assessment':'static_inputs_present' if ok else 'missing_static_inputs','derivation':DRV,
            'inventory':{'sources':[SRC],'derivations':[DRV],'fixedOutputs':[],'unresolvedOutputs':[]},
            'missingPaths':[] if ok else [SRC],'unverifiedPaths':[]}

class InputTransfer(unittest.TestCase):
    def manifest(self,d):
        bundle=Path(d)/'bundle';bundle.mkdir();(bundle/'cache').mkdir()
        value={'schemaVersion':1,'kind':'crt-static-input-transfer','derivation':DRV,'roots':[DRV,SRC]}
        raw=json.dumps(value).encode();(bundle/'manifest.json').write_bytes(raw)
        for path in (DRV,SRC):
            (bundle/'cache'/(Path(path).name[:32]+'.narinfo')).write_text('StorePath: '+path+'\nURL: nar/fixture.nar\nReferences: \n')
        return bundle,hashlib.sha256(raw).hexdigest()

    def test_export_preview_no_writes_or_copy(self):
        with tempfile.TemporaryDirectory() as d,patch.object(transfer.offline_audit,'execute',return_value=audit()),patch.object(transfer,'run',side_effect=AssertionError('copy')):
            bundle=Path(d)/'bundle'
            result=transfer.export_inputs(DRV,bundle)
            self.assertFalse(bundle.exists());self.assertFalse(result['exported'])

    def test_export_refuses_incomplete_or_existing_destination(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(transfer.offline_audit,'execute',return_value=audit(False)):
                with self.assertRaises(PlatformError):transfer.export_inputs(DRV,Path(d)/'bundle',execute=True)
            with patch.object(transfer.offline_audit,'execute',return_value=audit()):
                with self.assertRaises(PlatformError):transfer.export_inputs(DRV,Path(d),execute=True)

    def test_export_publishes_manifest_only_after_copy(self):
        with tempfile.TemporaryDirectory() as d,patch.object(transfer.offline_audit,'execute',return_value=audit()):
            bundle=Path(d)/'bundle'
            def run(args,**kw):
                self.assertFalse((bundle/'manifest.json').exists());self.assertIn('--offline',args);self.assertIn('--to',args)
                return ''
            with patch.object(transfer,'run',side_effect=run):result=transfer.export_inputs(DRV,bundle,execute=True)
            self.assertTrue(result['exported']);self.assertEqual(hashlib.sha256((bundle/'manifest.json').read_bytes()).hexdigest(),result['manifestSha256'])

    def test_failed_export_has_no_completion_manifest(self):
        with tempfile.TemporaryDirectory() as d,patch.object(transfer.offline_audit,'execute',return_value=audit()),patch.object(transfer,'run',side_effect=PlatformError('copy failed')):
            bundle=Path(d)/'bundle'
            with self.assertRaises(PlatformError):transfer.export_inputs(DRV,bundle,execute=True)
            self.assertFalse((bundle/'manifest.json').exists())

    def test_import_preview_and_manifest_mismatch_never_copy(self):
        with tempfile.TemporaryDirectory() as d:
            bundle,digest=self.manifest(d)
            with patch.object(transfer,'run',side_effect=AssertionError('copy')):
                self.assertFalse(transfer.import_inputs(Path(d)/'state',bundle,digest,[])['prepared'])
                with self.assertRaises(PlatformError):transfer.import_inputs(Path(d),bundle,'0'*64,[KEY],execute=True)

    def test_import_requires_keys_and_reaudits_before_pin(self):
        with tempfile.TemporaryDirectory() as d:
            bundle,digest=self.manifest(d)
            with self.assertRaises(PlatformError):transfer.import_inputs(Path(d),bundle,digest,[],execute=True)
            with patch.object(transfer,'run',return_value='') as copy,patch.object(transfer.offline_audit,'execute',return_value=audit()),patch.object(transfer.offline_pins,'execute',return_value={'retained':True}) as pin:
                result=transfer.import_inputs(Path(d),bundle,digest,[KEY],execute=True,pin=True)
            self.assertTrue(result['prepared']);self.assertFalse(result['offlineBuildValidated']);pin.assert_called_once()
            args=copy.call_args.args[0];self.assertIn('--offline',args)
            self.assertEqual(args[args.index('require-sigs')+1],'true');self.assertNotIn('--no-check-sigs',args)

    def test_partial_import_never_pins(self):
        with tempfile.TemporaryDirectory() as d:
            bundle,digest=self.manifest(d)
            with patch.object(transfer,'run',side_effect=PlatformError('partial')),patch.object(transfer.offline_audit,'execute',return_value=audit(False)),patch.object(transfer.offline_pins,'execute',side_effect=AssertionError('pin')):
                result=transfer.import_inputs(Path(d),bundle,digest,[KEY],execute=True,pin=True)
            self.assertFalse(result['prepared']);self.assertTrue(result['copyFailed'])

    def test_symlink_manifest_refused(self):
        with tempfile.TemporaryDirectory() as d:
            bundle,digest=self.manifest(d);target=Path(d)/'manifest';(bundle/'manifest.json').rename(target);(bundle/'manifest.json').symlink_to(target)
            with self.assertRaises(PlatformError):transfer.import_inputs(Path(d),bundle,digest,[KEY],execute=True)

    def test_manifest_cannot_select_paths_outside_store(self):
        with tempfile.TemporaryDirectory() as d:
            bundle,_=self.manifest(d)
            value=json.loads((bundle/'manifest.json').read_text());value['roots']=[DRV,'/tmp/other']
            raw=json.dumps(value).encode();(bundle/'manifest.json').write_bytes(raw)
            with self.assertRaises(PlatformError):transfer.import_inputs(Path(d),bundle,hashlib.sha256(raw).hexdigest(),[])

    def test_remote_cache_payload_url_is_never_dispatched(self):
        with tempfile.TemporaryDirectory() as d:
            bundle,digest=self.manifest(d)
            (bundle/'cache'/(Path(DRV).name[:32]+'.narinfo')).write_text('StorePath: '+DRV+'\nURL: https://remote.invalid/payload\nReferences: \n')
            with patch.object(transfer,'run',side_effect=AssertionError('copy')),patch.object(transfer.offline_audit,'execute',return_value=audit()):
                result=transfer.import_inputs(Path(d),bundle,digest,[KEY],execute=True)
            self.assertTrue(result['copyFailed']);self.assertFalse(result['prepared'])

    def test_successful_copy_with_different_graph_cannot_pin(self):
        with tempfile.TemporaryDirectory() as d:
            bundle,digest=self.manifest(d);report=audit()
            report['inventory']['sources'].append('/nix/store/'+'c'*32+'-extra')
            with patch.object(transfer,'run',return_value=''),patch.object(transfer.offline_audit,'execute',return_value=report),patch.object(transfer.offline_pins,'execute',side_effect=AssertionError('pin')):
                result=transfer.import_inputs(Path(d),bundle,digest,[KEY],execute=True,pin=True)
            self.assertFalse(result['prepared']);self.assertFalse(result['inventoryMatchesManifest'])

    def test_special_manifest_is_refused_without_blocking(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            bundle,digest=self.manifest(d);(bundle/'manifest.json').unlink();os.mkfifo(bundle/'manifest.json',0o600)
            with self.assertRaises(PlatformError):transfer.import_inputs(Path(d),bundle,digest,[])

    def test_cli_is_preview_and_import_failure_is_nonzero(self):
        from tools.platform import cli
        import contextlib,io
        with tempfile.TemporaryDirectory() as d,patch.object(cli,'state_directory',return_value=Path(d)),patch.object(cli,'load_config',side_effect=AssertionError('unrelated config')),contextlib.redirect_stdout(io.StringIO()):
            with patch.object(transfer,'export_inputs',return_value={'exported':False}) as action:
                self.assertEqual(cli.main(['inputs-export','--drv',DRV,'--directory',d]),0)
                self.assertFalse(action.call_args.kwargs['execute'])
            with patch.object(transfer,'import_inputs',return_value={'prepared':False}):
                self.assertEqual(cli.main(['inputs-import','--directory',d,'--manifest-sha256','0'*64]),0)
                self.assertEqual(cli.main(['inputs-import','--directory',d,'--manifest-sha256','0'*64,'--execute']),2)

if __name__=='__main__':unittest.main()
