import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'ground-station/network-devices'))
from omada_radio import RadioProfile,OBJECT
class RadioTests(unittest.TestCase):
 def test_explicit_scaled_fields_identity_and_unknown(self):
  oid='1.3.6.1.4.1.11863.9.99'
  profile=RadioProfile({'verified':True,'expectedObjectId':oid,'metrics':{'rssiDbm':{'oid':oid+'.1','scale':1},'associated':{'oid':oid+'.2','onValue':1,'offValue':2}}})
  self.assertEqual(profile.read({OBJECT:oid,oid+'.1':-55,oid+'.2':2},True)['rssiDbm'],-55)
  self.assertIs(profile.read({OBJECT:oid,oid+'.2':2},True)['associated'],False)
  self.assertTrue(all(v is None for v in profile.read({OBJECT:'wrong',oid+'.1':-55},True).values()))
  self.assertTrue(all(v is None for v in profile.read({OBJECT:oid,oid+'.1':-55},False).values()))
 def test_no_unverified_profile(self):
  with self.assertRaises(ValueError):RadioProfile({'verified':False})
if __name__=='__main__':unittest.main()
