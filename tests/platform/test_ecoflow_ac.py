import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'ground-station/network-devices'))
from ecoflow_ac import ac_request,execute_ac,UnknownAcOutcome

class EcoflowAcTests(unittest.TestCase):
 def fixture(self):
  self.on=True;self.writes=[];self.fail=False
  def fetch(region,credentials,endpoint,params):
   if endpoint=='list':return [{'sn':'ABC','online':1,'productName':'RIVER 2 Pro'}]
   return {'state':'cloud-snapshot','acOutputEnabled':self.on} if endpoint=='unused' else {'mppt.cfgAcEnabled':int(self.on)}
  def put(region,credentials,serial,on):
   self.writes.append(on)
   if self.fail:raise TimeoutError()
   self.on=on
  self.fetch=fetch;self.put=put
 def test_fixed_ac_envelope_and_signature(self):
  request=ac_request('us',{'accessKey':'access','secretKey':'secret'},'ABC',False,123,456)
  import json,hmac,hashlib
  body=json.loads(request.data)
  self.assertEqual(request.get_method(),'PUT');self.assertEqual(body,{'sn':'ABC','id':123,'version':'1.0','moduleType':5,'operateType':'acOutCfg','params':{'enabled':0,'out_voltage':-1,'out_freq':255,'xboost':255}})
  payload='id=123&moduleType=5&operateType=acOutCfg&params.enabled=0&params.out_freq=255&params.out_voltage=-1&params.xboost=255&sn=ABC&version=1.0&accessKey=access&nonce=123&timestamp=456'
  self.assertEqual(request.get_header('Sign'),hmac.new(b'secret',payload.encode(),hashlib.sha256).hexdigest())
 def test_preflight_set_once_and_readback(self):
  self.fixture();result=execute_ac('us',{},'ABC',False,fetch=self.fetch,put=self.put)
  self.assertEqual(self.writes,[False]);self.assertTrue(result['confirmed']);self.assertFalse(result['reportedEnabled'])
 def test_same_state_never_writes(self):
  self.fixture();result=execute_ac('us',{},'ABC',True,fetch=self.fetch,put=self.put)
  self.assertFalse(result['dispatched']);self.assertEqual(self.writes,[])
 def test_bad_model_offline_or_missing_flag_refused(self):
  self.fixture()
  for response in [[],[{'sn':'ABC','online':0,'productName':'RIVER 2 Pro'}],[{'sn':'ABC','online':1,'productName':'DELTA'}]]:
   with self.assertRaises(ValueError):execute_ac('us',{},'ABC',False,fetch=lambda *args:response,put=self.put)
  self.assertEqual(self.writes,[])
 def test_uncertain_set_no_retry(self):
  self.fixture();self.fail=True
  with self.assertRaises(UnknownAcOutcome):execute_ac('us',{},'ABC',False,fetch=self.fetch,put=self.put)
  self.assertEqual(self.writes,[False])
if __name__=='__main__':unittest.main()
