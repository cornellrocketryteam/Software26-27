import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.platform import cleanup_audit as cleanup
from tools.platform.runtime import PlatformError

class CleanupAudit(unittest.TestCase):
    def test_only_project_artifacts_and_no_file_content_reads(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);archive=root/'ground-station-old.tar.gz';archive.write_bytes(b'abc')
            (root/'unrelated.tar.gz').write_bytes(b'keep');(root/'.ssh').mkdir()
            with patch.object(Path,'read_bytes',side_effect=AssertionError('content read')):
                result=cleanup.execute([root])
            self.assertEqual([Path(x['path']).name for x in result['artifacts']],['ground-station-old.tar.gz'])
            self.assertEqual(archive.stat().st_size,3)
            self.assertFalse(result['deletionAuthorized']);self.assertEqual(result['artifacts'][0]['logicalBytes'],3)

    def test_keep_descendant_protects_whole_artifact_directory(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);bundle=root/'ground-station-update';bundle.mkdir();(bundle/'result').symlink_to('/nix/store/'+'a'*32+'-system')
            result=cleanup.execute([root],keep=[bundle/'result'])
            self.assertEqual(result['artifacts'][0]['classification'],'explicitly-kept')

    def test_symlinks_not_followed_and_external_targets_not_disclosed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'result-old').symlink_to('/private/secret/path')
            result=cleanup.execute([root]);row=result['artifacts'][0]
            self.assertEqual(row['kind'],'symlink');self.assertIsNone(row['storeTarget'])
            self.assertFalse(row['removalApproved']);self.assertEqual(row['allocatedBytes'],0)

    def test_data_and_private_subdirectories_not_scanned(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);bundle=root/'ground-station-old';bundle.mkdir()
            (bundle/'data').mkdir();(bundle/'data'/'database').write_bytes(b'x'*100)
            (bundle/'public.txt').write_bytes(b'ok')
            row=cleanup.execute([root])['artifacts'][0]
            self.assertEqual(row['logicalBytes'],2);self.assertFalse(row['sizeComplete'])
            self.assertGreater(row['skippedEntries'],0)

    def test_scan_limit_reports_partial_not_complete_size(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for n in range(10):(root/f'ground-station-{n}.tar').write_bytes(b'x')
            result=cleanup.execute([root],max_entries=2)
            self.assertFalse(result['complete']);self.assertLessEqual(result['entriesInspected'],2)

    def test_dangerous_or_symlink_scan_root_refused(self):
        for root in [Path('/'),Path('/nix/store'),Path('/etc')]:
            with self.assertRaises(PlatformError):cleanup.execute([root])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'link').symlink_to(root,target_is_directory=True)
            with self.assertRaises(PlatformError):cleanup.execute([root/'link'])

    def test_cli_does_not_load_config_or_invoke_cleanup(self):
        from tools.platform import cli
        import contextlib,io
        with tempfile.TemporaryDirectory() as d,patch.object(cli,'load_config',side_effect=AssertionError('config')),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(['cleanup-audit','--directory',d]),0)

    def test_hardlinks_count_once_and_special_files_are_partial(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);bundle=root/'ground-station-update';bundle.mkdir()
            (bundle/'one').write_bytes(b'abc');os.link(bundle/'one',bundle/'two')
            os.mkfifo(bundle/'pipe',0o600)
            row=cleanup.execute([root])['artifacts'][0]
            self.assertEqual(row['logicalBytes'],3);self.assertFalse(row['sizeComplete'])

    def test_store_link_is_identified_without_store_access(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);target='/nix/store/'+'a'*32+'-recovery'
            (root/'result-recovery').symlink_to(target)
            row=cleanup.execute([root],keep=[root])['artifacts'][0]
            self.assertEqual(row['storeTarget'],target)
            self.assertEqual(row['classification'],'explicitly-kept')

if __name__=='__main__':unittest.main()
