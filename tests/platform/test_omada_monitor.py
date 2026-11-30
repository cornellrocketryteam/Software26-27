import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'ground-station/network-devices'))
from omada_monitor import OmadaMonitor
DEVICE={'id':'fixture','kind':'omada-switch','address':'192.168.1.107','snmp':{'version':'2c','interfaceIndexes':[1],'intervalSeconds':10}}
class OmadaMonitorTests(unittest.TestCase):
 def setUp(self):
  self.now=0;self.fail=False;self.calls=0
  def query(*args):
   self.calls+=1
   if self.fail:raise TimeoutError()
   return {'1.3.6.1.2.1.1.3.0':0,'1.3.6.1.2.1.2.2.1.8.1':1}
  self.monitor=OmadaMonitor(DEVICE,{'community':'fixture'},query=query,clock=lambda:self.now)
 def test_cached_status_pending_success_stale(self):
  self.assertTrue(self.monitor.status()['stale']);self.assertEqual(self.calls,0)
  self.monitor.tick();self.assertEqual(self.monitor.status()['metrics']['managementUptimeSeconds'],0)
  self.assertEqual(self.monitor.status()['snmp']['interfaces'][0]['operStatus'],1)
  self.now=20;self.assertTrue(self.monitor.status()['stale']);self.assertEqual(self.monitor.status()['metrics'],{})
  self.assertIsNone(self.monitor.status()['snmp']['interfaces'][0]['operStatus'])
  self.assertEqual(self.calls,1)
 def test_failure_clears_values_and_recovery(self):
  self.monitor.tick();last=self.monitor.status()['lastSuccessUnixMs'];self.fail=True;self.monitor.tick()
  value=self.monitor.status();self.assertEqual(value['state'],'unavailable');self.assertEqual(value['metrics'],{})
  self.assertEqual(value['lastSuccessUnixMs'],last)
  self.fail=False;self.monitor.tick();self.assertFalse(self.monitor.status()['stale'])
 def test_runtime_configuration_invalid_before_network(self):
  for auth in [{},{'community':''},{'password':'bad'}]:
   with self.assertRaises(ValueError):OmadaMonitor(DEVICE,auth)
  for cfg in [{'version':'3'},{'version':'2c','interfaceIndexes':[0]},{'version':'2c','intervalSeconds':1}]:
   with self.assertRaises(ValueError):OmadaMonitor({**DEVICE,'snmp':cfg},{'community':'fixture'})
 def test_slow_query_does_not_block_status(self):
  import threading
  entered=threading.Event();release=threading.Event()
  def query(*args):entered.set();release.wait(2);return {}
  self.monitor.query=query;worker=threading.Thread(target=self.monitor.tick);worker.start()
  try:
   self.assertTrue(entered.wait(1));self.assertTrue(self.monitor.status()['stale'])
  finally:release.set();worker.join(2)
 def test_check_config_never_starts_polling(self):
  import contextlib,io,json,tempfile
  from unittest.mock import patch
  import service
  with tempfile.TemporaryDirectory() as d:
   inventory=Path(d)/'inventory.json';inventory.write_text(json.dumps({'schemaVersion':1,'devices':[{**DEVICE,'adapterEnabled':True}]}))
   credentials=Path(d)/'credentials.json';credentials.write_text(json.dumps({'devices':{'fixture':{'community':'fixture'}}}));credentials.chmod(0o600)
   output=io.StringIO()
   with patch.object(OmadaMonitor,'start',side_effect=AssertionError('polling')),contextlib.redirect_stdout(output):
    self.assertEqual(service.main(['--inventory',str(inventory),'--credentials-file',str(credentials),'--check-config']),0)
   self.assertEqual(json.loads(output.getvalue())['omadaSnmpDeviceIds'],['fixture'])
if __name__=='__main__':unittest.main()
