import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('starlink_probe',Path(__file__).resolve().parents[2]/'ground-station/network-devices/starlink_probe.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class StarlinkProbe(unittest.TestCase):
    def test_command_is_only_fixed_get_status(self):
        command=m.command('192.168.100.1')
        self.assertEqual(command[-2:],['192.168.100.1:9200','SpaceX.API.Device.Device/Handle'])
        self.assertEqual(json.loads(command[command.index('-d')+1]),{'getStatus':{}})
        self.assertIn('-max-time',command);self.assertIn('-max-msg-sz',command)
        for bad in ['8.8.8.8','127.0.0.1','hostname','192.168.100.1:9200','::1']:
            with self.assertRaises(ValueError):m.command(bad)

    def test_partial_zero_metrics_and_redaction(self):
        result=m.parse({'dishGetStatus':{'deviceInfo':{'id':'private-id','hardwareVersion':'fixture','softwareVersion':'v1'},'deviceState':{'uptimeS':'0'},'popPingLatencyMs':0,'popPingDropRate':0,'downlinkThroughputBps':12,'obstructionStats':{'fractionObstructed':0,'currentlyObstructed':False},'location':{'latitude':42}}})
        self.assertEqual(result['uptimeSeconds'],0);self.assertEqual(result['latencyMs'],0)
        self.assertIsNone(result['uploadBps']);self.assertEqual(result['obstructionFraction'],0)
        self.assertNotIn('private-id',json.dumps(result));self.assertNotIn('latitude',json.dumps(result))
        self.assertFalse(result['deviceSampleTimeKnown'])

    def test_invalid_numbers_are_unknown(self):
        result=m.parse({'dishGetStatus':{'popPingDropRate':2,'popPingLatencyMs':True,'uplinkThroughputBps':float('nan'),'deviceState':{'uptimeS':'-1'}}})
        for key in ['pingDropFraction','latencyMs','uploadBps','uptimeSeconds']:self.assertIsNone(result[key])
        for value in [None,{}, {'dishGetStatus':[]}, {'dishGetStatus':{},'status':{'code':7}}]:
            with self.assertRaises(ValueError):m.parse(value)

    def test_preview_never_runs_grpcurl(self):
        import contextlib,io
        out=io.StringIO()
        with patch.object(m,'run_query',side_effect=AssertionError('query')),contextlib.redirect_stdout(out):m.main([])
        self.assertFalse(json.loads(out.getvalue())['execute'])

    def test_subprocess_output_and_deadline_limits(self):
        with self.assertRaises(m.ProbeError):m.run_query([sys.executable,'-c','print("x"*20000)'],timeout=2,limit=100)
        with self.assertRaises(m.ProbeError):m.run_query([sys.executable,'-c','import time;time.sleep(2)'],timeout=0.1)
        self.assertEqual(m.run_query([sys.executable,'-c','print("ok")'],timeout=2).strip(),'ok')

    def test_proxy_environment_is_not_used_by_local_probe(self):
        with patch.dict(m.os.environ,{'HTTP_PROXY':'http://remote.invalid','grpc_proxy':'http://remote.invalid'}):
            value=json.loads(m.run_query([sys.executable,'-c','import os,json;print(json.dumps({k:v for k,v in os.environ.items() if "proxy" in k.lower()}))'],timeout=2))
        self.assertNotIn('HTTP_PROXY',value);self.assertNotIn('grpc_proxy',value)
        self.assertEqual(value['NO_PROXY'],'*')

    def test_execute_filters_response_and_hides_failure_diagnostics(self):
        import contextlib,io
        out=io.StringIO()
        with patch.object(m,'run_query',return_value=json.dumps({'dishGetStatus':{'deviceInfo':{'id':'secret-id'},'popPingLatencyMs':12}})),contextlib.redirect_stdout(out):
            m.main(['--execute'])
        self.assertEqual(json.loads(out.getvalue())['latencyMs'],12)
        self.assertNotIn('secret-id',out.getvalue())
        error=io.StringIO()
        with patch.object(m,'run_query',side_effect=m.ProbeError('secret diagnostic')),contextlib.redirect_stderr(error),self.assertRaises(SystemExit):
            m.main(['--execute'])
        self.assertNotIn('secret diagnostic',error.getvalue())

if __name__=='__main__':unittest.main()
