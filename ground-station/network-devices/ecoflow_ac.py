"""Fixed RIVER 2 Pro AC-bank command candidate. No DC/USB/main-power commands."""
import argparse
import hashlib
import hmac
import json
import re
import secrets
import time
import urllib.request
from ecoflow_probe import HOSTS,LIMIT,NoRedirect,ProbeError,metrics,read_credentials,request

class UnknownAcOutcome(Exception):pass


def ac_request(region,credentials,serial,on,nonce,timestamp):
    if region not in HOSTS or not isinstance(serial,str) or not re.fullmatch(r'[A-Za-z0-9]{1,64}',serial) or type(on) is not bool:
        raise ValueError('Invalid AC-only request')
    params={'enabled':int(on),'out_voltage':-1,'out_freq':255,'xboost':255}
    body={'sn':serial,'id':nonce,'version':'1.0','moduleType':5,'operateType':'acOutCfg','params':params}
    flat={'sn':serial,'id':nonce,'version':'1.0','moduleType':5,'operateType':'acOutCfg',**{'params.'+key:value for key,value in params.items()}}
    signed='&'.join(key+'='+str(flat[key]) for key in sorted(flat))
    signed+=f'&accessKey={credentials["accessKey"]}&nonce={nonce}&timestamp={timestamp}'
    signature=hmac.new(credentials['secretKey'].encode(),signed.encode(),hashlib.sha256).hexdigest()
    return urllib.request.Request('https://'+HOSTS[region]+'/iot-open/sign/device/quota',
        data=json.dumps(body,separators=(',',':')).encode(),method='PUT',
        headers={'Content-Type':'application/json','accessKey':credentials['accessKey'],
                 'nonce':str(nonce),'timestamp':str(timestamp),'sign':signature})


def put_ac(region,credentials,serial,on):
    req=ac_request(region,credentials,serial,on,secrets.randbelow(900000)+100000,int(time.time()*1000))
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=5) as response:raw=response.read(LIMIT+1)
    if len(raw)>LIMIT:raise UnknownAcOutcome('Response limit exceeded')
    value=json.loads(raw)
    if not isinstance(value,dict) or str(value.get('code'))!='0':raise UnknownAcOutcome('Cloud acknowledgement rejected')


def execute_ac(region,credentials,serial,on,*,fetch=request,put=put_ac):
    if region not in HOSTS or type(on) is not bool or not isinstance(serial,str) or not re.fullmatch(r'[A-Za-z0-9]{1,64}',serial):raise ValueError('Invalid AC request')
    try:
        devices=fetch(region,credentials,'list',{})
        matches=[d for d in devices if isinstance(d,dict) and d.get('sn')==serial] if isinstance(devices,list) else []
        if len(matches)!=1:raise ValueError('Device not uniquely enrolled')
        device=matches[0];name=device.get('productName')
        if not isinstance(name,str) or re.sub('[^A-Z0-9]','',name.upper())!='RIVER2PRO' or type(device.get('online')) not in (int,str) or str(device['online'])!='1':raise ValueError('Enrolled model/online state unavailable')
        before=metrics(fetch(region,credentials,'quota/all',{'sn':serial}))
        if type(before['acOutputEnabled']) is not bool:raise ValueError('AC state unavailable')
    except Exception:raise ValueError('AC preflight failed; no PUT dispatched') from None
    dispatched=before['acOutputEnabled']!=on
    if dispatched:
        try:
            put(region,credentials,serial,on)
            after=metrics(fetch(region,credentials,'quota/all',{'sn':serial}))
            if type(after['acOutputEnabled']) is not bool:raise ValueError('AC read-back missing')
        except Exception:raise UnknownAcOutcome('AC outcome unknown; no retry') from None
    else:after=before
    return {'requestedOn':on,'reportedEnabled':after['acOutputEnabled'],'confirmed':after['acOutputEnabled']==on,
            'dispatched':dispatched,'observed':{'state':'cloud-snapshot',**after},
            'meaning':'cloud-reported AC-bank state, not individual socket power delivery'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--region',choices=HOSTS,required=True);parser.add_argument('--serial',required=True)
    parser.add_argument('--on',choices=('true','false'),required=True);parser.add_argument('--credentials-file')
    parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    if not args.execute:
        print(json.dumps({'execute':False,'bank':'ac','requestedOn':args.on=='true','allAcSocketsTogether':True}));return
    if not args.credentials_file:parser.error('Private credentials required')
    try:
        result=execute_ac(args.region,read_credentials(args.credentials_file),args.serial,args.on=='true')
        print(json.dumps({'outcome':'readback','result':result}))
    except UnknownAcOutcome:
        print(json.dumps({'outcome':'unknown'}))
    except (ProbeError,OSError,ValueError):
        print(json.dumps({'outcome':'not_dispatched'}))

if __name__=='__main__':main()
