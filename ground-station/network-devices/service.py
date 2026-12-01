"""Local network-device API. No device discovery, automatic writes or Omada guesses."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import threading
import stat
import time
from urllib.parse import urlsplit
from shelly import ShellyDevice, UnknownOutcome
from wan import WanMonitor, disabled_status
from omada_monitor import OmadaMonitor
from omada_poe import PoeBusy,allowed_target

ID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')


class DeviceBusy(Exception):
    """No request dispatched: do not queue delayed power actions."""


class DeviceRegistry:
    def __init__(self, inventory, *, credentials=None, adapter_factory=None, omada_factory=None, clock=time.monotonic):
        if not isinstance(inventory,dict) or inventory.get('schemaVersion')!=1 or not isinstance(inventory.get('devices'),list):
            raise ValueError('Invalid inventory schema')
        self.clock=clock;self.devices={};self.adapters={};self.cached={};self.locks={}
        credentials=credentials or {}
        if not isinstance(credentials,dict):raise ValueError('Invalid credentials document')
        factory=adapter_factory or (lambda device,auth:ShellyDevice(device,**auth))
        for device in inventory['devices']:
            if not isinstance(device,dict) or not isinstance(device.get('id'),str) or not ID.fullmatch(device['id']):
                raise ValueError('Invalid device ID')
            name=device['id']
            if name in self.devices:raise ValueError('Duplicate device ID')
            if device.get('kind') not in ('shelly','omada-switch','omada-bridge'):raise ValueError('Unsupported device kind')
            if device['kind']=='shelly' and type(device.get('enabled',False)) is not bool:raise ValueError('Invalid enabled flag')
            if device['kind']=='shelly' and type(device.get('powerControlEnabled',False)) is not bool:raise ValueError('Invalid power control flag')
            if device['kind']=='shelly' and type(device.get('connectivityCritical',False)) is not bool:raise ValueError('Invalid connectivity-critical flag')
            self.devices[name]=device;self.locks[name]=threading.Lock()
            if device['kind']=='shelly' and device.get('enabled') is True:
                auth=credentials.get(name,{})
                if not isinstance(auth,dict) or set(auth)-{'username','password'}:raise ValueError('Invalid device credential fields')
                if any(not isinstance(v,str) for v in auth.values()):raise ValueError('Invalid credential value')
                self.adapters[name]=factory(device,auth)
            elif device['kind'] in ('omada-switch','omada-bridge'):
                if type(device.get('adapterEnabled',False)) is not bool:raise ValueError('Invalid adapter enabled flag')
                if device.get('adapterEnabled') is True:
                    self.adapters[name]=(omada_factory or (lambda d,a:OmadaMonitor(d,a,clock=clock)))(device,credentials.get(name,{}))

    def can_write(self,name):
        device=self.devices[name]
        load=device.get('connectedLoad')
        protected=device.get('connectivityCritical') is True or device.get('connectedDevice') in ('ground-bridge','fill-bridge')
        return device['kind']=='shelly' and not protected and name in self.adapters and device.get('powerControlEnabled') is True and isinstance(load,str) and bool(load.strip())

    def _public(self,name,status):
        device=self.devices[name]
        result={k:device[k] for k in ('id','kind','model','address','connectedLoad') if k in device}
        if device['kind']=='omada-switch':
            result['ports']=[{**port,'powerControlEnabled':False} for port in device.get('ports',[])]
        result.update(status)
        result['canSetOutput']=self.can_write(name)
        return result

    def read(self,name):
        if name not in self.devices:raise KeyError(name)
        if name not in self.adapters:
            state='not_configured' if self.devices[name]['kind']=='shelly' else 'inspection_pending'
            return self._public(name,{'state':state,'output':None,'metrics':{},'stale':True,'lastSuccessUnixMs':None})
        if self.devices[name]['kind']!='shelly':
            return self._public(name,self.adapters[name].status())
        with self.locks[name]:
            now=self.clock();cached=self.cached.get(name)
            if cached is None or now-cached['checked']>=2:
                last=cached['status'].get('lastSuccessUnixMs') if cached else None
                try:
                    status={**self.adapters[name].status(),'stale':False,'lastSuccessUnixMs':int(time.time()*1000)}
                except Exception:
                    status={'state':'unavailable','output':None,'metrics':{},'stale':True,'lastSuccessUnixMs':last}
                self.cached[name]={'checked':now,'status':status}
            return self._public(name,self.cached[name]['status'])

    def snapshot(self):
        return {'schemaVersion':1,'devices':[self.read(name) for name in self.devices]}

    def set_output(self,name,on):
        if name not in self.devices:raise KeyError(name)
        if not self.can_write(name) or type(on) is not bool:raise ValueError('Device power control unavailable')
        if not self.locks[name].acquire(blocking=False):raise DeviceBusy()
        try:
            try:
                result=self.adapters[name].set_output(on)
            except UnknownOutcome:
                self.cached[name]={'checked':self.clock(),'status':{'state':'unknown','output':None,'metrics':{},'stale':True,'lastSuccessUnixMs':None}}
                raise
            self.cached[name]={'checked':self.clock(),'status':{**result['observed'],'stale':False,'lastSuccessUnixMs':int(time.time()*1000)}}
            return result
        finally:self.locks[name].release()

    def set_port_power(self,name,port,on,binding):
        if name not in self.devices:raise KeyError(name)
        device=self.devices[name]
        if not allowed_target(device,port):
            raise ValueError('Only explicitly mapped camera or board-splitter ports can be controlled')
        adapter=self.adapters.get(name)
        if self.devices[name]['kind']!='omada-switch' or adapter is None or not hasattr(adapter,'set_port_power'):raise ValueError('PoE control unavailable')
        return adapter.set_port_power(port,on,binding)


class OperatorAuthorization:
    def __init__(self,token,pin=None,*,clock=time.monotonic):
        self.token=token;self.pin=pin;self.clock=clock;self.failures=[];self.lock=threading.Lock()

    def check(self,header):
        with self.lock:
            now=self.clock();self.failures=[t for t in self.failures if now-t<60]
            if len(self.failures)>=5:return 429
            supplied=header.encode('utf-8')
            valid=bool(self.token) and hmac.compare_digest(supplied,('Bearer '+self.token).encode('utf-8'))
            if self.token and self.pin:
                valid=hmac.compare_digest(supplied,('Bearer '+self.pin).encode('utf-8')) or valid
            if valid:return 200
            self.failures.append(now);return 403


def handler_for(registry, *, operator_token=None, operator_pin=None, wan_monitor=None):
    authorization=OperatorAuthorization(operator_token,operator_pin)
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup();self.connection.settimeout(5)

        def log_message(self,*args):
            pass  # Never log request headers or device responses/credentials.

        def reply(self,status,body):
            raw=json.dumps(body,allow_nan=False).encode()
            self.send_response(status);self.send_header('Content-Type','application/json')
            self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)))
            self.end_headers();self.wfile.write(raw)

        def do_GET(self):
            parts=urlsplit(self.path)
            if parts.query:return self.reply(400,{'error':'Queries are not supported'})
            if parts.path=='/v1/wan':return self.reply(200,wan_monitor.snapshot() if wan_monitor else disabled_status())
            if parts.path=='/v1/devices':return self.reply(200,{**registry.snapshot(),'powerWritesConfigured':bool(operator_token),'operatorAuthorizationRequired':True,'operatorPinConfigured':bool(operator_pin)})
            match=re.fullmatch(r'/v1/devices/([A-Za-z0-9_-]+)',parts.path)
            if match:
                try:return self.reply(200,registry.read(match[1]))
                except KeyError:pass
            self.reply(404,{'error':'Unknown endpoint or device'})

        def do_POST(self):
            # No CORS support: browsers cannot send cross-origin bearer requests.
            status=authorization.check(self.headers.get('Authorization',''))
            if status==429:return self.reply(429,{'error':'Too many failed unlock attempts; wait one minute'})
            if status!=200:return self.reply(403,{'error':'Operator authorization required'})
            parts=urlsplit(self.path)
            if parts.path=='/v1/operator/unlock' and not parts.query:
                if self.headers.get_content_type()!='application/json':return self.reply(415,{'error':'JSON required'})
                try:
                    length=int(self.headers.get('Content-Length','0'))
                    if not 1<=length<=64 or json.loads(self.rfile.read(length))!={}:raise ValueError()
                except (ValueError,TimeoutError):return self.reply(400,{'error':'Expected empty unlock object'})
                return self.reply(200,{'authorized':True})
            match=re.fullmatch(r'/v1/devices/([A-Za-z0-9_-]+)/output',parts.path)
            poe=re.fullmatch(r'/v1/devices/([A-Za-z0-9_-]+)/ports/([1-5])/power',parts.path)
            if not (match or poe) or parts.query:return self.reply(404,{'error':'Unknown endpoint'})
            if self.headers.get_content_type()!='application/json':return self.reply(415,{'error':'JSON required'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=4096:return self.reply(413,{'error':'Invalid request size'})
                body=json.loads(self.rfile.read(length))
                expected={'on','binding'} if poe else {'on'}
                if not isinstance(body,dict) or set(body)!=expected or type(body['on']) is not bool:
                    return self.reply(400,{'error':'Explicit boolean on required'})
                if poe:
                    if not isinstance(body['binding'],str) or not re.fullmatch('[0-9a-f]{64}',body['binding']):return self.reply(400,{'error':'Explicit mapping binding required'})
                    result=registry.set_port_power(poe[1],int(poe[2]),body['on'],body['binding'])
                else:result=registry.set_output(match[1],body['on'])
            except (DeviceBusy,PoeBusy):return self.reply(409,{'error':'Device busy; no power request dispatched'})
            except KeyError:return self.reply(404,{'error':'Unknown device'})
            except UnknownOutcome:return self.reply(503,{'error':'Power outcome unknown; read state before another request','outcome':'unknown'})
            except (ValueError,TimeoutError):return self.reply(400,{'error':'Invalid request or unavailable control'})
            self.reply(200,result)
    return Handler


def credential_file_allowed(info,file,*,euid,credential_directory):
    if not stat.S_ISREG(info.st_mode):return False
    mode=stat.S_IMODE(info.st_mode)
    if info.st_uid==euid and not mode&0o077:return True
    # systemd credentials may be root-owned and service-readable through an ACL.
    return (info.st_uid==0 and mode in (0o400,0o440)
            and credential_directory is not None
            and credential_directory.parts[:3]==('/','run','credentials')
            and len(credential_directory.parts)==4
            and file.parent==credential_directory and file.name in ('devices','operator-pin'))


def read_private_json(path):
    file=Path(path)
    if str(file.resolve()).startswith('/nix/store/'):
        raise ValueError('Credentials must be private runtime files outside the Nix store')
    fd=os.open(file,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(stream.fileno())
        directory=os.environ.get('CREDENTIALS_DIRECTORY')
        if not credential_file_allowed(info,file.resolve(),euid=os.geteuid(),
                credential_directory=Path(directory).resolve() if directory else None):
            raise ValueError('Expected private runtime or systemd credential file')
        raw=stream.read(16385)
    if len(raw)>16384:raise ValueError('Credentials file exceeds size limit')
    return json.loads(raw)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory',type=Path,default=Path(__file__).with_name('inventory.json'))
    parser.add_argument('--credentials-file',type=Path)
    parser.add_argument('--operator-pin-file',type=Path,help='optional separate private six-digit PIN document')
    parser.add_argument('--wan-config',type=Path,help='optional public TCP-probe configuration; absent disables WAN probes')
    parser.add_argument('--port',type=int,default=8767)
    parser.add_argument('--check-config',action='store_true')
    args=parser.parse_args(argv)
    try:
        credentials=read_private_json(args.credentials_file) if args.credentials_file else {}
        if not isinstance(credentials,dict) or set(credentials)-{'devices','operatorToken'}:raise ValueError('Invalid credentials document')
        token=credentials.get('operatorToken')
        if token is not None and (not isinstance(token,str) or not token.isascii() or len(token)<24):raise ValueError('Invalid operator token')
        pin=None
        if args.operator_pin_file:
            pin_document=read_private_json(args.operator_pin_file)
            if not isinstance(pin_document,dict) or set(pin_document)!={'pin'} or not isinstance(pin_document['pin'],str) or not re.fullmatch('[0-9]{6}',pin_document['pin']):raise ValueError('Invalid operator PIN document')
            pin=pin_document['pin']
        registry=DeviceRegistry(json.loads(args.inventory.read_text()),credentials=credentials.get('devices',{}))
        monitor=WanMonitor(json.loads(args.wan_config.read_text())) if args.wan_config else None
    except (ValueError,OSError):
        parser.exit(1,'Invalid network-device configuration; check inventory and runtime credential file\n')
    if args.check_config:
        print(json.dumps({'valid':True,'deviceIds':list(registry.devices),'powerWritesEnabled':bool(token),'wanEnabled':monitor is not None,'operatorPinConfigured':pin is not None,
                          'omadaSnmpDeviceIds':[name for name in registry.adapters if registry.devices[name]['kind']!='shelly']}));return 0
    server=ThreadingHTTPServer(('127.0.0.1',args.port),handler_for(registry,operator_token=token,operator_pin=pin,wan_monitor=monitor))
    server.daemon_threads=True
    try:
        if monitor:monitor.start()
        for name,adapter in registry.adapters.items():
            if registry.devices[name]['kind']!='shelly':adapter.start()
        server.serve_forever()
    finally:
        if monitor:monitor.stop()
        for name,adapter in registry.adapters.items():
            if registry.devices[name]['kind']!='shelly':adapter.stop()
        server.server_close()
    return 0


if __name__=='__main__':raise SystemExit(main())
