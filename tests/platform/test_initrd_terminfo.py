import pathlib
import subprocess
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[2] / 'nix/nixos-modules/ground-station/copy-initrd-terminfo.sh'


class InitrdTerminfoTests(unittest.TestCase):
    def check_layout(self, directory):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            source = root / 'source'
            for name in (directory + '/linux', 'v/vt100', 'v/vt102', 'v/vt220'):
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(('terminal:' + path.name).encode())
            subprocess.run(['bash', str(SCRIPT), str(source), str(root / 'out')], check=True)
            for name in ('l/linux', 'v/vt100', 'v/vt102', 'v/vt220'):
                path = root / 'out' / name
                self.assertFalse(path.is_symlink())
                self.assertEqual(path.read_bytes(), ('terminal:' + path.name).encode())

    def test_standard_linux_layout(self):
        self.check_layout('l')

    def test_mac_case_hack_layout(self):
        self.check_layout('l~nix~case~hack~1')

    def test_missing_console_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = subprocess.run(['bash', str(SCRIPT), temporary, temporary + '/out'], capture_output=True)
            self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
