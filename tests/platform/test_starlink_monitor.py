import sys
from pathlib import Path
import threading
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'ground-station/network-devices'))
from starlink_monitor import Monitor

class StarlinkMonitor(unittest.TestCase):
    def setUp(self):
        self.now=0;self.raw={'dishGetStatus':{'popPingLatencyMs':0,'deviceInfo':{'id':'private','hardwareVersion':'fixture'}}}
        self.monitor=Monitor(lambda:self.raw,interval=10,clock=lambda:self.now)
    def test_pending_success_stale_and_no_identity_leak(self):
        self.assertEqual(self.monitor.snapshot()['state'],'pending')
        self.monitor.tick();value=self.monitor.snapshot()
        self.assertEqual(value['latencyMs'],0);self.assertNotIn('private',str(value))
        self.now=30;value=self.monitor.snapshot()
        self.assertEqual(value['state'],'stale');self.assertIsNone(value['latencyMs'])
    def test_failure_clears_readings_and_recovers(self):
        self.monitor.tick();self.raw={};self.monitor.tick()
        self.assertEqual(self.monitor.snapshot()['state'],'unavailable');self.assertIsNone(self.monitor.snapshot()['hardwareVersion'])
        self.raw={'dishGetStatus':{}};self.monitor.tick()
        self.assertEqual(self.monitor.snapshot()['state'],'terminal-snapshot')
        self.assertIsNone(self.monitor.snapshot()['latencyMs'])
    def test_snapshot_does_not_wait_on_fetch(self):
        entered=threading.Event();release=threading.Event()
        def fetch():entered.set();release.wait(2);return self.raw
        self.monitor.fetch=fetch;worker=threading.Thread(target=self.monitor.tick);worker.start()
        try:
            self.assertTrue(entered.wait(1));self.assertEqual(self.monitor.snapshot()['state'],'pending')
        finally:release.set();worker.join(2)
    def test_interval_bounds(self):
        for interval in [0,True,301]:
            with self.assertRaises(ValueError):Monitor(lambda:{},interval=interval)
    def test_http_is_cached_read_only_and_no_store(self):
        import http.client,json
        from http.server import ThreadingHTTPServer
        from starlink_monitor import handler_for
        self.monitor.tick();self.monitor.fetch=lambda:self.fail('HTTP must not query terminal')
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.monitor))
        thread=threading.Thread(target=server.serve_forever);thread.start()
        try:
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=2)
            conn.request('GET','/v1/starlink');response=conn.getresponse()
            self.assertEqual(response.status,200);self.assertEqual(response.getheader('Cache-Control'),'no-store')
            self.assertEqual(json.loads(response.read())['latencyMs'],0);conn.close()
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=2)
            conn.request('POST','/v1/starlink',body='{}');response=conn.getresponse()
            self.assertEqual(response.status,501);response.read();conn.close()
        finally:server.shutdown();thread.join(2);server.server_close()
if __name__=='__main__':unittest.main()
