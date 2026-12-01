import importlib.util
import json
from pathlib import Path
import sys
import unittest

DIRECTORY=Path(__file__).resolve().parents[2]/'ground-station/network-devices'
sys.path.insert(0,str(DIRECTORY))

class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec=importlib.util.spec_from_file_location('crt_network_service',DIRECTORY/'service.py')
        cls.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(cls.module)

    def test_operator_pin_authentication_rate_limits_and_keeps_master_token(self):
        now=[0.0]
        auth=self.module.OperatorAuthorization('master-token-at-least-24-characters','123456',clock=lambda:now[0])
        self.assertEqual(auth.check('Bearer 123456'),200)
        self.assertEqual(auth.check('Bearer master-token-at-least-24-characters'),200)
        for _ in range(5):self.assertEqual(auth.check('Bearer wrong'),403)
        self.assertEqual(auth.check('Bearer 123456'),429)
        now[0]=61
        self.assertEqual(auth.check('Bearer 123456'),200)
        self.assertEqual(self.module.OperatorAuthorization(None,'123456').check('Bearer 123456'),403)

    def test_operator_unlock_validates_without_device_dispatch(self):
        import threading,urllib.request,urllib.error
        from http.server import ThreadingHTTPServer
        registry=self.fixture()
        server=ThreadingHTTPServer(('127.0.0.1',0),self.module.handler_for(registry,operator_token='master-token-at-least-24-characters',operator_pin='123456'))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            for code,status in [('wrong',403),('123456',200)]:
                req=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+'/v1/operator/unlock',data=b'{}',headers={'Content-Type':'application/json','Authorization':'Bearer '+code})
                try:response=urllib.request.urlopen(req,timeout=3)
                except urllib.error.HTTPError as error:response=error
                with response:
                    self.assertEqual(response.status,status)
                    if status==200:self.assertEqual(json.loads(response.read()),{'authorized':True})
            self.assertEqual(self.calls,[])
            req=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+'/v1/devices/plug/output',data=b'{"on":true}',headers={'Content-Type':'application/json','Authorization':'Bearer 123456'})
            with urllib.request.urlopen(req,timeout=3) as response:
                self.assertEqual(response.status,200);self.assertTrue(json.loads(response.read())['confirmed'])
            self.assertEqual(self.calls,[('write',True)])
        finally:server.shutdown();server.server_close();thread.join()

    def fixture(self):
        self.calls=[];self.now=0
        parent=self
        class Adapter:
            fail=False
            def status(self):
                parent.calls.append('read')
                if self.fail:raise TimeoutError()
                return {'state':'available','output':False,'metrics':{'powerW':0}}
            def set_output(self,on):
                parent.calls.append(('write',on))
                if self.fail:raise parent.module.UnknownOutcome('fixture')
                return {'requestedOutput':on,'confirmed':True,'observed':{'state':'available','output':on,'metrics':{}}}
        self.adapter=Adapter()
        inventory={'schemaVersion':1,'devices':[{'id':'plug','kind':'shelly','model':'fixture','enabled':True,'address':'192.168.1.120','componentId':0,'powerControlEnabled':True,'connectedLoad':'Fixture lamp'}]}
        return self.module.DeviceRegistry(inventory,adapter_factory=lambda d,c:self.adapter,clock=lambda:self.now)

    def test_current_inventory_enrolls_only_identified_heaters(self):
        inventory=json.loads((DIRECTORY/'inventory.json').read_text())
        created=[]
        def fixture(device,auth):
            created.append((device['address'],device['connectedLoad']))
            return object()
        registry=self.module.DeviceRegistry(inventory,adapter_factory=fixture)
        self.assertEqual(created,[('192.168.1.111','heater0'),('192.168.1.113','heater1'),('192.168.1.114','heater2')])
        self.assertEqual(len(registry.devices),8)
        self.assertTrue(all(registry.can_write('shelly-plug-'+str(i)) for i in (1,2,3)))
        switch=registry.devices['fill-poe-2']
        ap=next(p for p in switch['ports'] if p['port']==2)
        self.assertTrue(ap['connectivityCritical'])
        self.assertFalse(self.module.allowed_target(switch,2))
        self.assertTrue(all(not d.get('adapterEnabled',False) for d in inventory['devices'] if d['kind']!='shelly'))

    def test_omada_cached_status_cannot_enable_power_or_invent_freshness(self):
        from unittest.mock import Mock
        device={'id':'switch','kind':'omada-switch','model':'fixture','address':'192.168.1.107',
                'adapterEnabled':True,'snmp':{'version':'2c'},'powerControlEnabled':True,'connectedLoad':'Never enable'}
        adapter=Mock();adapter.status.return_value={'state':'available','output':None,'metrics':{},'stale':True,'lastSuccessUnixMs':1}
        registry=self.module.DeviceRegistry({'schemaVersion':1,'devices':[device]},credentials={'switch':{'community':'fixture'}},omada_factory=lambda d,c:adapter)
        row=registry.read('switch');self.assertTrue(row['stale']);self.assertEqual(row['lastSuccessUnixMs'],1)
        self.assertFalse(row['canSetOutput'])
        with self.assertRaises(ValueError):registry.set_output('switch',True)
        adapter.set_output.assert_not_called()

    def test_camera_poe_api_requires_token_and_binding_and_never_replays_unknown(self):
        from unittest.mock import Mock
        device={'id':'fill-poe-1','kind':'omada-switch','model':'fixture','address':'192.168.1.107','adapterEnabled':True,
                'ports':[{'port':1,'connectedDevice':'fillcam0','poeCapable':True,'connectivityCritical':False}]}
        adapter=Mock();adapter.status.return_value={'state':'available','output':None,'metrics':{},'stale':False,'lastSuccessUnixMs':1}
        adapter.set_port_power.return_value={'port':1,'requestedOn':False,'confirmed':True,'adminEnabled':False,'dispatched':True}
        registry=self.module.DeviceRegistry({'schemaVersion':1,'devices':[device]},omada_factory=lambda d,c:adapter)
        path='/v1/devices/fill-poe-1/ports/1/power';token='fixture-operator-token-at-least-24';body={'on':False,'binding':'a'*64}
        status,_,_=self.http_request(registry,token=token,method='POST',path=path,body=body)
        self.assertEqual(status,403);adapter.set_port_power.assert_not_called()
        status,_,_=self.http_request(registry,token=token,supplied=token,method='POST',path=path,body={'on':False})
        self.assertEqual(status,400);adapter.set_port_power.assert_not_called()
        status,reply,_=self.http_request(registry,token=token,supplied=token,method='POST',path=path,body=body)
        self.assertEqual(status,200);self.assertTrue(reply['confirmed'])
        adapter.set_port_power.assert_called_once_with(1,False,'a'*64)
        adapter.set_port_power.reset_mock();adapter.set_port_power.side_effect=self.module.UnknownOutcome('fixture')
        status,reply,_=self.http_request(registry,token=token,supplied=token,method='POST',path=path,body=body)
        self.assertEqual(status,503);self.assertEqual(reply['outcome'],'unknown');self.assertEqual(adapter.set_port_power.call_count,1)

    def test_board_poe_route_requires_confirmed_splitter_and_still_blocks_bridges(self):
        from unittest.mock import Mock
        device={'id':'fill-poe-2','kind':'omada-switch','model':'fixture','address':'192.168.1.108','adapterEnabled':True,
                'ports':[{'port':1,'connectedDevice':'fill-station','poeCapable':True,'connectivityCritical':True,'poeSplitterCompatible':True,'powerCyclePlanned':True}]}
        adapter=Mock();adapter.set_port_power.return_value={'port':1,'requestedOn':True,'confirmed':True,'adminEnabled':True,'dispatched':True}
        registry=self.module.DeviceRegistry({'schemaVersion':1,'devices':[device]},omada_factory=lambda d,c:adapter)
        token='fixture-operator-token-at-least-24';path='/v1/devices/fill-poe-2/ports/1/power'
        status,_,_=self.http_request(registry,token=token,supplied=token,method='POST',path=path,body={'on':True,'binding':'a'*64})
        self.assertEqual(status,200);adapter.set_port_power.assert_called_once_with(1,True,'a'*64)
        adapter.set_port_power.reset_mock()
        for target in ('ground-bridge','fill-bridge'):
            device['ports'][0]['connectedDevice']=target
            with self.assertRaises(ValueError):registry.set_port_power('fill-poe-2',1,False,'a'*64)
        adapter.set_port_power.assert_not_called()

    def test_systemd_root_owned_read_only_credential_permissions(self):
        import stat
        from types import SimpleNamespace
        check=self.module.credential_file_allowed
        directory=Path('/run/credentials/ground-network-devices.service')
        for mode in (0o400,0o440):
            info=SimpleNamespace(st_mode=stat.S_IFREG|mode,st_uid=0)
            self.assertTrue(check(info,directory/'devices',euid=61816,credential_directory=directory))
            self.assertTrue(check(info,directory/'operator-pin',euid=61816,credential_directory=directory))
            self.assertFalse(check(info,directory/'other-file',euid=61816,credential_directory=directory))
            self.assertFalse(check(info,directory/'devices',euid=61816,credential_directory=None))
            self.assertFalse(check(info,Path('/tmp/devices'),euid=61816,credential_directory=Path('/tmp')))
            self.assertFalse(check(info,directory/'devices',euid=61816,credential_directory=Path('/run/credentials/other.service')))
        for mode in (0o444,0o640,0o460):
            info=SimpleNamespace(st_mode=stat.S_IFREG|mode,st_uid=0)
            self.assertFalse(check(info,directory/'devices',euid=61816,credential_directory=directory))
        info=SimpleNamespace(st_mode=stat.S_IFREG|0o440,st_uid=1000)
        self.assertFalse(check(info,directory/'devices',euid=61816,credential_directory=directory))

    def test_runtime_credentials_reject_symlinks_and_fifo(self):
        import os,tempfile
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'credentials';path.write_text('{"devices":{}}');path.chmod(0o600)
            self.assertEqual(self.module.read_private_json(path),{'devices':{}})
            path.chmod(0o644)
            with self.assertRaises(ValueError):self.module.read_private_json(path)
            path.chmod(0o600);link=Path(d)/'link';link.symlink_to(path)
            with self.assertRaises((ValueError,OSError)):self.module.read_private_json(link)
            fifo=Path(d)/'fifo';os.mkfifo(fifo,0o600)
            # Existing readers can block on special files; run only after the
            # symlink assertion establishes the descriptor-based implementation.
            with self.assertRaises(ValueError):self.module.read_private_json(fifo)

    def test_writes_require_explicit_opt_in_and_load_mapping(self):
        registry=self.fixture()
        registry.devices['plug'].pop('powerControlEnabled')
        registry.devices['plug'].pop('connectedLoad')
        self.assertFalse(registry.read('plug')['canSetOutput'])
        with self.assertRaises(ValueError):registry.set_output('plug',True)
        registry.devices['plug']['powerControlEnabled']=True
        with self.assertRaises(ValueError):registry.set_output('plug',True)
        registry.devices['plug']['connectedLoad']='Fixture lamp'
        self.assertTrue(registry.read('plug')['canSetOutput'])

    def test_bridge_or_critical_plug_cannot_toggle(self):
        registry=self.fixture()
        for protected in ({'connectivityCritical':True},{'connectedDevice':'ground-bridge'},{'connectedDevice':'fill-bridge'}):
            registry.devices['plug'].pop('connectivityCritical',None);registry.devices['plug'].pop('connectedDevice',None)
            registry.devices['plug'].update(protected)
            self.assertFalse(registry.read('plug')['canSetOutput'])
            with self.assertRaises(ValueError):registry.set_output('plug',False)

    def test_busy_device_rejects_write_without_waiting_or_dispatch(self):
        registry=self.fixture();registry.locks['plug'].acquire()
        try:
            with self.assertRaises(self.module.DeviceBusy):registry.set_output('plug',True)
            token='fixture-operator-secret-token'
            status,body,_=self.http_request(registry,token=token,supplied=token,
                method='POST',path='/v1/devices/plug/output',body={'on':True})
            self.assertEqual(status,409)
            self.assertIn('no power request dispatched',body['error'])
        finally:registry.locks['plug'].release()
        self.assertNotIn(('write',True),self.calls)

    def test_status_cache_and_expiry(self):
        registry=self.fixture()
        self.assertEqual(registry.read('plug')['output'],False)
        registry.read('plug');self.assertEqual(self.calls,['read'])
        self.now=3;registry.read('plug');self.assertEqual(self.calls,['read','read'])

    def test_read_failure_marks_unknown_instead_of_off(self):
        registry=self.fixture();registry.read('plug');self.adapter.fail=True;self.now=3
        row=registry.read('plug');self.assertIsNone(row['output']);self.assertTrue(row['stale'])
        self.assertEqual(row['state'],'unavailable')

    def test_explicit_write_updates_observed_cache(self):
        registry=self.fixture();r=registry.set_output('plug',True)
        self.assertTrue(r['confirmed']);self.assertEqual(registry.read('plug')['output'],True)
        self.assertEqual(self.calls,[('write',True)])

    def test_unknown_write_is_not_retried_or_reported_as_off(self):
        registry=self.fixture();self.adapter.fail=True
        with self.assertRaises(self.module.UnknownOutcome):registry.set_output('plug',True)
        self.assertEqual(self.calls,[('write',True)])
        self.assertIsNone(registry.read('plug')['output'])

    def test_disabled_or_omada_write_rejected(self):
        inventory=json.loads((DIRECTORY/'inventory.json').read_text())
        for device in inventory['devices']:
            if device['kind']=='shelly':device['enabled']=False
        registry=self.module.DeviceRegistry(inventory)
        for name in ['shelly-plug-1','fill-poe-1']:
            with self.assertRaises(ValueError):registry.set_output(name,True)

    def test_duplicate_ids_rejected(self):
        value={'id':'duplicate','kind':'shelly','enabled':False,'address':None}
        with self.assertRaises(ValueError):self.module.DeviceRegistry({'schemaVersion':1,'devices':[value,value]})

    def http_request(self, registry, *, token=None, supplied=None, body=None, method='GET', path='/v1/devices', monitor=None):
        import threading,urllib.request,urllib.error
        from http.server import ThreadingHTTPServer
        server=ThreadingHTTPServer(('127.0.0.1',0),self.module.handler_for(registry,operator_token=token,wan_monitor=monitor))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            headers={'Content-Type':'application/json'}
            if supplied is not None:headers['Authorization']='Bearer '+supplied
            request=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+path,
                data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
            try:response=urllib.request.urlopen(request,timeout=3)
            except urllib.error.HTTPError as error:response=error
            with response:return response.status,json.loads(response.read()),dict(response.headers)
        finally:server.shutdown();server.server_close();thread.join()

    def test_wan_endpoint_is_cached_and_default_disabled(self):
        registry=self.fixture()
        status,body,_=self.http_request(registry,path='/v1/wan')
        self.assertEqual(status,200);self.assertEqual(body['state'],'disabled')
        class Monitor:
            def snapshot(self):return {'enabled':True,'state':'pending'}
        status,body,_=self.http_request(registry,path='/v1/wan',monitor=Monitor())
        self.assertEqual(body['state'],'pending');self.assertEqual(self.calls,[])

    def test_http_get_exposes_no_credentials_and_is_not_cached(self):
        registry=self.fixture()
        status,body,headers=self.http_request(registry,token='fixture-operator-secret-token')
        self.assertEqual(status,200);self.assertEqual(body['devices'][0]['output'],False)
        self.assertNotIn('fixture-operator-secret-token',json.dumps(body))
        self.assertEqual(headers['Cache-Control'],'no-store')
        self.assertNotIn('Access-Control-Allow-Origin',headers)

    def test_http_rejects_missing_wrong_or_non_ascii_authorization_without_write(self):
        registry=self.fixture()
        for supplied in [None,'wrong','invalid-ÿ']:
            status,_,_=self.http_request(registry,token='fixture-operator-secret-token',supplied=supplied,
                                        method='POST',path='/v1/devices/plug/output',body={'on':True})
            self.assertEqual(status,403)
        self.assertEqual(self.calls,[])

    def test_http_authenticated_write_and_unknown_outcome(self):
        registry=self.fixture();token='fixture-operator-secret-token'
        status,body,_=self.http_request(registry,token=token,supplied=token,
            method='POST',path='/v1/devices/plug/output',body={'on':True})
        self.assertEqual(status,200);self.assertTrue(body['confirmed'])
        self.adapter.fail=True
        status,body,_=self.http_request(registry,token=token,supplied=token,
            method='POST',path='/v1/devices/plug/output',body={'on':False})
        self.assertEqual(status,503);self.assertEqual(body['outcome'],'unknown')
        self.assertEqual(self.calls,[('write',True),('write',False)])

    def test_http_without_configured_token_has_no_power_writes(self):
        registry=self.fixture()
        status,_,_=self.http_request(registry,supplied='anything',method='POST',path='/v1/devices/plug/output',body={'on':True})
        self.assertEqual(status,403);self.assertEqual(self.calls,[])

if __name__=='__main__':unittest.main()
