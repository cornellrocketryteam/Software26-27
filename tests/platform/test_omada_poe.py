import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'ground-station/network-devices'))
from omada_poe import PoeAccess,ADMIN,DETECTION,OBJECT
from shelly import UnknownOutcome
DEVICE={'id':'fill-poe-1','kind':'omada-switch','address':'192.168.1.107','ports':[{'port':1,'connectedDevice':'fillcam0','poeCapable':True,'connectivityCritical':False,'powerControlEnabled':True}],
 'snmp':{'poe':{'verified':True,'expectedObjectId':'1.3.6.1.4.1.11863.1','ports':[{'port':1,'group':1,'index':3,'mappingVerified':True}]}}}
class PoeTests(unittest.TestCase):
 def fixture(self):
  self.on=True;self.fail=False;self.writes=[]
  def query(*args):return {OBJECT:'1.3.6.1.4.1.11863.1',ADMIN+'.1.3':1 if self.on else 2,DETECTION+'.1.3':3 if self.on else 1}
  def write(address,community,group,index,on):
   self.writes.append((group,index,on))
   if self.fail:raise TimeoutError()
   self.on=on
  self.query=query
  return PoeAccess(DEVICE,{'community':'read','writeCommunity':'write'},query=query,write=write)
 def test_readback_and_exact_set_once(self):
  access=self.fixture();reply,values=access.change(1,False,access.oids)
  self.assertEqual(self.writes,[(1,3,False)]);self.assertTrue(reply['confirmed']);self.assertFalse(reply['adminEnabled'])
 def test_unknown_write_never_retried(self):
  access=self.fixture();self.fail=True
  with self.assertRaises(UnknownOutcome):access.change(1,False,access.oids)
  self.assertEqual(len(self.writes),1)
 def test_identity_or_unsupported_oid_blocks_before_set(self):
  access=self.fixture()
  for value in [{},{OBJECT:'wrong',ADMIN+'.1.3':1}]:
   access.query=lambda *args:value
   with self.assertRaises(ValueError):access.change(1,False,access.oids)
  self.assertEqual(self.writes,[])
 def test_no_write_for_same_state_or_protected_port(self):
  access=self.fixture();reply,_=access.change(1,True,access.oids);self.assertFalse(reply['dispatched'])
  for port in [2,4,5]:
   with self.assertRaises(ValueError):access.change(port,False,access.oids)
  self.assertEqual(self.writes,[])
 def test_read_only_credentials_disable_writes(self):
  self.fixture();access=PoeAccess(DEVICE,{'community':'read'},query=self.query)
  self.assertFalse(access.rows(self.query(),True)[0]['canSetPower'])
 def test_duplicate_pse_mapping_refused(self):
  import copy
  value=copy.deepcopy(DEVICE);value['snmp']['poe']['ports'].append({'port':2,'group':1,'index':3,'mappingVerified':True})
  with self.assertRaises(ValueError):PoeAccess(value,{'community':'read'})
if __name__=='__main__':unittest.main()
