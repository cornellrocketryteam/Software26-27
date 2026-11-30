"""Explicit standard-MIB camera and board-splitter PoE capability."""
import hashlib
import json
import re
from omada_snmp import query as snmp_query,set_poe_admin
from shelly import UnknownOutcome
OBJECT='1.3.6.1.2.1.1.2.0'
ADMIN='1.3.6.1.2.1.105.1.1.1.3'
DETECTION='1.3.6.1.2.1.105.1.1.1.6'

class PoeBusy(Exception):pass

def allowed_target(device,port):
 if type(port) is not int:return False
 item=next((p for p in device.get('ports',[]) if p.get('port')==port),{})
 camera=(device.get('id')=='fill-poe-1' and device.get('address')=='192.168.1.107' and port in (1,2,3)
  and item.get('connectedDevice')=='fillcam'+str(port-1) and item.get('connectivityCritical') is False)
 board=(device.get('id')=='fill-poe-2' and device.get('address')=='192.168.1.108' and port==1
  and item.get('connectedDevice')=='fill-station' and item.get('connectivityCritical') is True
  and item.get('poeSplitterCompatible') is True and item.get('powerCyclePlanned') is True)
 return device.get('kind')=='omada-switch' and item.get('poeCapable') is True and (camera or board)

class PoeAccess:
 def __init__(self,device,auth,*,query=snmp_query,write=set_poe_admin):
  cfg=device['snmp']['poe']
  if device.get('kind')!='omada-switch' or not isinstance(cfg,dict) or set(cfg)!={'verified','expectedObjectId','ports'} or cfg['verified'] is not True or not isinstance(cfg['expectedObjectId'],str) or not re.fullmatch(r'1\.3\.6\.1\.4\.1\.[0-9.]{1,180}',cfg['expectedObjectId']):raise ValueError('Verified PoE profile and expected reported object ID required')
  ports=cfg['ports']
  if not isinstance(ports,list) or not 1<=len(ports)<=4:raise ValueError('Expected explicit PoE mappings')
  self.device=device;self.expected=cfg['expectedObjectId'];self.query=query;self.write=write
  self.read_community=auth['community'].encode();secret=auth.get('writeCommunity')
  if secret is not None and (not isinstance(secret,str) or not 1<=len(secret.encode())<=128):raise ValueError('Invalid write community')
  self.write_community=None if secret is None else secret.encode()
  self.mappings={};self.wiring={};indexes=set()
  wiring=device.get('ports',[])
  if not isinstance(wiring,list):raise ValueError('Expected recorded port wiring')
  for item in wiring:
   if not isinstance(item,dict):raise ValueError('Invalid recorded wiring')
   port=item.get('port')
   if type(port) is not int or not 1<=port<=5 or port in self.wiring:raise ValueError('Invalid/duplicate wiring port')
   self.wiring[port]=item
  for item in ports:
   if not isinstance(item,dict) or set(item)!={'port','group','index','mappingVerified'} or type(item['port']) is not int or not 1<=item['port']<=4 or item['port'] in self.mappings or item['mappingVerified'] is not True:raise ValueError('Invalid verified physical/PSE mapping')
   if any(type(item[k]) is not int or not 1<=item[k]<=65535 for k in ('group','index')):raise ValueError('Invalid PSE index')
   pair=(item['group'],item['index'])
   if pair in indexes or item['port'] not in self.wiring or self.wiring[item['port']].get('poeCapable') is not True:raise ValueError('Duplicate/unknown PoE mapping')
   indexes.add(pair);self.mappings[item['port']]=dict(item)
  binding={'device':device['id'],'address':device['address'],'expectedObjectId':self.expected,'mappings':ports,'wiring':device.get('ports',[])}
  self.binding=hashlib.sha256(json.dumps(binding,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  self.oids=[OBJECT]+[self.oid(base,item) for item in self.mappings.values() for base in (ADMIN,DETECTION)]

 @staticmethod
 def oid(base,item):return base+'.'+str(item['group'])+'.'+str(item['index'])

 def allowed(self,port):
  item=self.wiring.get(port,{})
  return allowed_target(self.device,port) and item.get('powerControlEnabled') is True and self.write_community is not None

 def rows(self,values,current):
  matched=values.get(OBJECT)==self.expected;result=[]
  for port,item in self.mappings.items():
   admin=values.get(self.oid(ADMIN,item));detect=values.get(self.oid(DETECTION,item))
   enabled=(admin==1) if current and matched and type(admin) is int and admin in (1,2) else None
   detection=detect if current and matched and type(detect) is int and detect in range(1,7) else None
   result.append({'port':port,'group':item['group'],'index':item['index'],'adminEnabled':enabled,
      'detectionStatus':detection,'canSetPower':enabled is not None and detection is not None and self.allowed(port),
      'binding':self.binding,'connectedDevice':self.wiring[port].get('connectedDevice')})
  return result

 def change(self,port,on,read_oids):
  if type(port) is not int or port not in self.mappings or type(on) is not bool or not self.allowed(port):raise ValueError('Mapped load power control unavailable')
  try:before=self.query(self.device['address'],self.read_community,read_oids)
  except Exception:raise ValueError('PoE preflight unavailable; no SET dispatched') from None
  row=next(r for r in self.rows(before,True) if r['port']==port)
  if not row['canSetPower']:raise ValueError('Reported identity or PoE capability mismatch')
  dispatched=False
  if row['adminEnabled']!=on:
   dispatched=True
   try:
    item=self.mappings[port];self.write(self.device['address'],self.write_community,item['group'],item['index'],on)
    after=self.query(self.device['address'],self.read_community,read_oids)
    row=next(r for r in self.rows(after,True) if r['port']==port)
    if row['adminEnabled'] is None:raise ValueError('Read-back unavailable')
   except Exception:raise UnknownOutcome('PoE outcome unknown; no retry') from None
  else:after=before
  return {'port':port,'requestedOn':on,'confirmed':row['adminEnabled']==on,'adminEnabled':row['adminEnabled'],
          'detectionStatus':row['detectionStatus'],'dispatched':dispatched,'meaning':'administrative state, not camera health'},after
