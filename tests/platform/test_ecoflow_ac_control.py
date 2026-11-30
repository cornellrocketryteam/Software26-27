import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'ground-station/network-devices'))
from ecoflow_monitor import Monitor
from ecoflow_ac_control import AcController,AcBusy
from ecoflow_ac import UnknownAcOutcome
CFG={'capabilityVerified':True,'connectedLoad':'FillStation0–3','excludesNetworkInfrastructure':True}
class AcControlTests(unittest.TestCase):
 def fixture(self,worker):
  monitor=Monitor(lambda:{'state':'cloud-snapshot','acOutputEnabled':True})
  monitor.tick();self.monitor=monitor
  return AcController(monitor,'us','ABC',CFG,worker)
 def test_policy_and_fresh_readback(self):
  reply={'outcome':'readback','result':{'requestedOn':False,'reportedEnabled':False,'confirmed':True,'dispatched':True,'observed':{'state':'cloud-snapshot','acOutputEnabled':False}}}
  control=self.fixture(lambda on:reply)
  self.assertTrue(control.capabilities()['ready']);self.assertTrue(control.change(False,control.binding)['confirmed'])
  self.assertIs(self.monitor.snapshot()['acOutputEnabled'],False)
 def test_unknown_invalidates_without_retry(self):
  calls=[]
  control=self.fixture(lambda on:calls.append(on) or {'outcome':'unknown'})
  with self.assertRaises(UnknownAcOutcome):control.change(False,control.binding)
  self.assertEqual(calls,[False]);self.assertFalse(control.capabilities()['ready'])
 def test_binding_busy_and_network_exclusion(self):
  control=self.fixture(lambda on:self.fail('write'))
  with self.assertRaises(ValueError):control.change(False,'bad')
  self.monitor.operation.acquire()
  try:
   with self.assertRaises(AcBusy):control.change(False,control.binding)
  finally:self.monitor.operation.release()
  with self.assertRaises(ValueError):AcController(self.monitor,'us','ABC',{**CFG,'excludesNetworkInfrastructure':False},lambda on:None)
 def test_http_ac_only_token_binding_and_unknown(self):
  import http.client,json,threading
  from http.server import ThreadingHTTPServer
  from ecoflow_monitor import handler_for
  calls=[];control=self.fixture(lambda on:calls.append(on) or {'outcome':'unknown'})
  token='fixture-operator-token-at-least-24'
  server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.monitor,control,token))
  thread=threading.Thread(target=server.serve_forever);thread.start()
  def post(path,body,auth=True):
   conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=2)
   headers={'Content-Type':'application/json'}
   if auth:headers['Authorization']='Bearer '+token
   conn.request('POST',path,json.dumps(body),headers);response=conn.getresponse();code=response.status;response.read();conn.close();return code
  try:
   body={'on':False,'binding':control.binding}
   self.assertEqual(post('/v1/ac',body,False),403)
   self.assertEqual(post('/v1/usb-c',body),404)
   self.assertEqual(post('/v1/ac',{**body,'bank':'dc'}),400)
   self.assertEqual(post('/v1/ac',{**body,'binding':'b'*64}),400)
   self.assertEqual(calls,[])
   self.assertEqual(post('/v1/ac',body),503);self.assertEqual(calls,[False]);self.assertFalse(control.capabilities()['ready'])
  finally:server.shutdown();thread.join(2);server.server_close()
if __name__=='__main__':unittest.main()
