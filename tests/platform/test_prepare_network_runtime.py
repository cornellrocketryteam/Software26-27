import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/prepare-network-runtime.py"

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        spec=importlib.util.spec_from_file_location("prepare_network_runtime",SCRIPT)
        self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.source=self.root/"community.json";self.destination=self.root/"credentials.json"
        self.source.write_text(json.dumps({"community":"fixture-community"}));self.source.chmod(0o600)

    def test_creates_only_bridge_credentials_and_operator_token(self):
        result=self.module.prepare(self.source,self.destination)
        data=json.loads(self.destination.read_text())
        self.assertEqual(set(data["devices"]),{"ground-bridge","fill-bridge"})
        self.assertGreaterEqual(len(data["operatorToken"]),24)
        self.assertEqual(self.destination.stat().st_mode & 0o777,0o600)
        self.assertNotIn("fixture-community",json.dumps(result))
        self.assertNotIn(data["operatorToken"],json.dumps(result))

    def test_merge_preserves_existing_token_and_other_credentials(self):
        old={"operatorToken":"existing-token-which-is-long-enough","devices":{"camera":{"password":"retained"}}}
        self.destination.write_text(json.dumps(old));self.destination.chmod(0o600)
        self.module.prepare(self.source,self.destination);first=self.destination.read_bytes()
        self.module.prepare(self.source,self.destination)
        self.assertEqual(first,self.destination.read_bytes())
        data=json.loads(first);self.assertEqual(data["operatorToken"],old["operatorToken"])
        self.assertEqual(data["devices"]["camera"],old["devices"]["camera"])

    def test_bad_existing_document_is_preserved(self):
        self.destination.write_text("invalid-json");self.destination.chmod(0o600)
        with self.assertRaises(ValueError):self.module.prepare(self.source,self.destination)
        self.assertEqual(self.destination.read_text(),"invalid-json")

    def test_symlink_input_is_rejected(self):
        link=self.root/"link";link.symlink_to(self.source)
        with self.assertRaises(ValueError):self.module.prepare(link,self.destination)
        self.assertFalse(self.destination.exists())

if __name__=="__main__":unittest.main()
