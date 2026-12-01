import importlib.util,json,tempfile,unittest
from pathlib import Path
SCRIPT=Path(__file__).resolve().parents[2]/"scripts/set-network-pin.py"
spec=importlib.util.spec_from_file_location("set_pin",SCRIPT);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class PinFileTests(unittest.TestCase):
 def test_private_separate_file_and_invalid_confirmation(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);legacy=root/"credentials.json";legacy.write_text('{"operatorToken":"unchanged"}')
   target=root/"operator-pin.json"
   with self.assertRaises(ValueError):module.write_pin("123456","654321",target)
   self.assertFalse(target.exists())
   module.write_pin("123456","123456",target)
   self.assertEqual(json.loads(target.read_text()),{"pin":"123456"});self.assertEqual(target.stat().st_mode&0o777,0o600)
   self.assertEqual(legacy.read_text(),'{"operatorToken":"unchanged"}')
   link=root/"link";link.symlink_to(target)
   with self.assertRaises(ValueError):module.write_pin("654321","654321",link)
if __name__=="__main__":unittest.main()
