"""Read-only explicit vendor-MIB profiles; never guesses EAP radio OIDs."""
import math
import re
OBJECT='1.3.6.1.2.1.1.2.0'
RANGES={'rssiDbm':(-120,0),'snrDb':(0,100),'rxRateMbps':(0,10000),'txRateMbps':(0,10000)}
OID=re.compile(r'1\.3\.6\.1\.4\.1\.11863(?:\.[0-9]{1,10}){1,24}\Z')

class RadioProfile:
 def __init__(self,cfg):
  if not isinstance(cfg,dict) or set(cfg)!={'verified','expectedObjectId','metrics'} or cfg['verified'] is not True or not isinstance(cfg['expectedObjectId'],str) or not OID.fullmatch(cfg['expectedObjectId']):raise ValueError('Verified TP-Link radio profile required')
  metrics=cfg['metrics']
  if not isinstance(metrics,dict) or not 1<=len(metrics)<=5 or set(metrics)-set(RANGES)-{'associated'}:raise ValueError('Invalid radio metric selection')
  self.expected=cfg['expectedObjectId'];self.metrics={}
  for name,spec in metrics.items():
   allowed={'oid','onValue','offValue'} if name=='associated' else {'oid','scale'}
   if not isinstance(spec,dict) or set(spec)!=allowed or not isinstance(spec['oid'],str) or not OID.fullmatch(spec['oid']):raise ValueError('Explicit TP-Link metric OID/scaling required')
   if name=='associated':
    if any(type(spec[k]) is not int for k in ('onValue','offValue')) or spec['onValue']==spec['offValue']:raise ValueError('Invalid association enumeration')
   elif type(spec['scale']) not in (int,float) or not math.isfinite(spec['scale']) or not 1e-6<=spec['scale']<=10000:raise ValueError('Invalid metric scale')
   self.metrics[name]=dict(spec)
  self.oids=[OBJECT]+[spec['oid'] for spec in self.metrics.values()]

 def read(self,values,current):
  active=current and values.get(OBJECT)==self.expected
  result={key:None for key in (*RANGES,'associated')}
  for name,spec in self.metrics.items():
   value=values.get(spec['oid'])
   if not active or type(value) not in (int,float) or not math.isfinite(value):continue
   if name=='associated':
    if value in (spec['onValue'],spec['offValue']):result[name]=value==spec['onValue']
   else:
    value*=spec['scale'];low,high=RANGES[name]
    if math.isfinite(value) and low<=value<=high:result[name]=value
  return result
