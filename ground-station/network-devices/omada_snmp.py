"""Manual inventory-bound SNMPv2c GET probe. No SET, walks or power operations."""
import argparse
import hmac
import json
import os
from pathlib import Path
import secrets
import socket
import stat
import time
from inspect_omada import targets

SYSTEM={'description':'1.3.6.1.2.1.1.1.0','objectId':'1.3.6.1.2.1.1.2.0',
        'uptimeTicks':'1.3.6.1.2.1.1.3.0','interfaceCount':'1.3.6.1.2.1.2.1.0'}
INTERFACE={'description':'1.3.6.1.2.1.2.2.1.2','operStatus':'1.3.6.1.2.1.2.2.1.8',
           'highSpeedMbps':'1.3.6.1.2.1.31.1.1.1.15'}

class ProbeError(Exception):pass


def tlv(tag,payload):
    size=len(payload)
    length=bytes([size]) if size<128 else bytes([0x80+((size.bit_length()+7)//8)])+size.to_bytes((size.bit_length()+7)//8,'big')
    return bytes([tag])+length+payload


def integer(value):
    if type(value) is not int or not 0<=value<2**31:raise ProbeError('Invalid request integer')
    raw=value.to_bytes(max(1,(value.bit_length()+7)//8),'big')
    if raw[0]&128:raw=b'\0'+raw
    return tlv(2,raw)


def oid_bytes(oid):
    parts=[int(part) for part in oid.split('.')]
    if len(parts)<2 or parts[0] not in (0,1,2) or (parts[0]<2 and parts[1]>39):raise ProbeError('Invalid OID')
    output=bytearray()
    for value in [parts[0]*40+parts[1],*parts[2:]]:
        if not 0<=value<=2**32+79:raise ProbeError('Invalid OID arc')
        octets=[value&127];value>>=7
        while value:octets.insert(0,128|(value&127));value>>=7
        output.extend(octets)
    return bytes(output)


def decode_oid(raw):
    if not raw or len(raw)>256:raise ProbeError('Invalid OID encoding')
    arcs=[];value=0
    for byte in raw:
        value=(value<<7)|(byte&127)
        if value>2**32+79:raise ProbeError('Oversized OID arc')
        if not byte&128:arcs.append(value);value=0
    if raw[-1]&128 or not arcs or len(arcs)>64:raise ProbeError('Incomplete OID')
    first=arcs.pop(0);a=0 if first<40 else 1 if first<80 else 2
    return '.'.join(str(x) for x in [a,first-a*40,*arcs])


def fields(raw):
    output=[];offset=0
    while offset<len(raw):
        if offset+2>len(raw):raise ProbeError('Truncated BER')
        tag=raw[offset];length=raw[offset+1];offset+=2
        if length&128:
            count=length&127
            if not 1<=count<=4 or offset+count>len(raw):raise ProbeError('Invalid BER length')
            length=int.from_bytes(raw[offset:offset+count],'big');offset+=count
        if offset+length>len(raw):raise ProbeError('Truncated BER value')
        output.append((tag,raw[offset:offset+length]));offset+=length
        if len(output)>64:raise ProbeError('Too many BER fields')
    return output


def sequence(raw,tag,expected=None):
    result=fields(raw)
    if len(result)!=1 or result[0][0]!=tag:raise ProbeError('Unexpected BER container')
    values=fields(result[0][1])
    if expected is not None and len(values)!=expected:raise ProbeError('Unexpected BER field count')
    return values


def numeric(field):
    tag,raw=field
    if tag not in (2,0x41,0x42,0x43,0x46) or not 1<=len(raw)<=9:raise ProbeError('Unexpected numeric value')
    return int.from_bytes(raw,'big',signed=tag==2)


def request_oids(indexes,poe_indexes=()):
    if not isinstance(indexes,list) or len(indexes)>8 or any(type(n) is not int or not 1<=n<=65535 for n in indexes) or len(set(indexes))!=len(indexes):
        raise ProbeError('Expected up to eight unique explicit interface indexes')
    if not isinstance(poe_indexes,(list,tuple)) or len(poe_indexes)>4 or any(not isinstance(pair,(list,tuple)) or len(pair)!=2 or any(type(n) is not int or not 1<=n<=65535 for n in pair) for pair in poe_indexes):raise ProbeError('Invalid explicit PSE indexes')
    if len(set(tuple(pair) for pair in poe_indexes))!=len(poe_indexes):raise ProbeError('Duplicate PSE indexes')
    return list(SYSTEM.values())+[oid+'.'+str(index) for index in indexes for oid in INTERFACE.values()]+[
        '1.3.6.1.2.1.105.1.1.1.'+column+'.'+str(group)+'.'+str(index) for group,index in poe_indexes for column in ('3','6')]


def encode_request(community,request_id,oids):
    rows=b''.join(tlv(0x30,tlv(6,oid_bytes(oid))+tlv(5,b'')) for oid in oids)
    pdu=tlv(0xa0,integer(request_id)+integer(0)+integer(0)+tlv(0x30,rows))
    packet=tlv(0x30,integer(1)+tlv(4,community)+pdu)
    if len(packet)>1400:raise ProbeError('SNMP request exceeds packet limit')
    return packet


def decode_response(packet,community,request_id,oids):
    if len(packet)>16384:raise ProbeError('SNMP response exceeds packet limit')
    version,returned,pdu=sequence(packet,0x30,3)
    if version[0]!=2 or numeric(version)!=1 or returned[0]!=4 or not hmac.compare_digest(returned[1],community) or pdu[0]!=0xa2:
        raise ProbeError('SNMP response mismatch')
    values=fields(pdu[1])
    if len(values)!=4 or any(field[0]!=2 for field in values[:3]) or numeric(values[0])!=request_id or numeric(values[1])!=0 or numeric(values[2])!=0 or values[3][0]!=0x30:
        raise ProbeError('SNMP request rejected or mismatched')
    rows=fields(values[3][1])
    if len(rows)!=len(oids):raise ProbeError('Incomplete SNMP response')
    result={}
    for row,expected in zip(rows,oids):
        if row[0]!=0x30:raise ProbeError('Invalid variable binding')
        pair=fields(row[1])
        if len(pair)!=2 or pair[0][0]!=6 or decode_oid(pair[0][1])!=expected:raise ProbeError('Unexpected response OID')
        tag,raw=pair[1]
        if tag in (0x80,0x81,0x82,5):value=None
        elif tag in (2,0x41,0x42,0x43,0x46):value=numeric(pair[1])
        elif tag==6:value=decode_oid(raw)
        elif tag==4:
            text=raw.decode('utf-8',errors='replace')
            value=text if 0<len(text)<=256 and text.isprintable() else None
        else:value=None
        result[expected]=value
    return result


def read_community(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode&0o077:raise ProbeError('Expected owner-only credential file')
        raw=stream.read(4097)
    if len(raw)>4096:raise ProbeError('Credential file too large')
    value=json.loads(raw)
    if not isinstance(value,dict) or set(value)!={'community'} or not isinstance(value['community'],str):raise ProbeError('Invalid community configuration')
    community=value['community'].encode('utf-8')
    if not 1<=len(community)<=128:raise ProbeError('Invalid community length')
    return community


def query(address,community,oids):
    request_id=secrets.randbelow(2**31-1)+1
    packet=encode_request(community,request_id,oids)
    # The public entry point selects address only from the validated inventory.
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as peer:
        peer.settimeout(2);peer.connect((address,161));peer.send(packet)
        response=peer.recv(16385)
    return decode_response(response,community,request_id,oids)


def set_poe_admin(address,community,group,index,on):
    """One fixed POWER-ETHERNET-MIB SET. Never retries; caller must read back."""
    if any(type(v) is not int or not 1<=v<=65535 for v in (group,index)) or type(on) is not bool:
        raise ProbeError('Invalid PoE index/state')
    oid='1.3.6.1.2.1.105.1.1.1.3.'+str(group)+'.'+str(index)
    request_id=secrets.randbelow(2**31-1)+1
    row=tlv(0x30,tlv(6,oid_bytes(oid))+integer(1 if on else 2))
    pdu=tlv(0xa3,integer(request_id)+integer(0)+integer(0)+tlv(0x30,row))
    packet=tlv(0x30,integer(1)+tlv(4,community)+pdu)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as peer:
        peer.settimeout(2);peer.connect((address,161));peer.send(packet);response=peer.recv(16385)
    values=decode_response(response,community,request_id,[oid])
    if values.get(oid)!=(1 if on else 2):raise ProbeError('Unexpected SET acknowledgement')


def report(device,indexes,values):
    def number(oid,maximum=2**32-1):
        value=values.get(oid)
        return value if type(value) is int and 0<=value<=maximum else None
    def text(oid):
        value=values.get(oid)
        return value if isinstance(value,str) else None
    ticks=number(SYSTEM['uptimeTicks'])
    interfaces=[]
    for index in indexes:
        status=number(INTERFACE['operStatus']+'.'+str(index),7)
        interfaces.append({'ifIndex':index,'description':text(INTERFACE['description']+'.'+str(index)),
            'operStatus':status if status in range(1,8) else None,
            'highSpeedMbps':number(INTERFACE['highSpeedMbps']+'.'+str(index))})
    return {'device':device['id'],'address':device['address'],'protocol':'snmp-v2c-get','readOnly':True,
            'identityAuthenticated':False,'receivedUnixMs':int(time.time()*1000),
            'description':text(SYSTEM['description']),'objectId':text(SYSTEM['objectId']),
            'managementUptimeSeconds':None if ticks is None else ticks/100,
            'interfaceCount':number(SYSTEM['interfaceCount'],65535),'interfaces':interfaces,
            'physicalPortMappingVerified':False,'powerWritesEnabled':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory',type=Path,default=Path(__file__).with_name('inventory.json'))
    parser.add_argument('--device',required=True);parser.add_argument('--interface-index',action='append',type=int,default=[])
    parser.add_argument('--poe-index',action='append',default=[],help='explicit read-only PSE group/index, not a physical-port claim')
    parser.add_argument('--credentials-file',type=Path);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    try:
        matches=[d for d in targets(json.loads(args.inventory.read_text())) if d['id']==args.device]
        if len(matches)!=1:raise ProbeError('Expected recorded Omada device')
        device=matches[0];poe_indexes=[tuple(int(v) for v in item.split('/')) for item in args.poe_index];oids=request_oids(args.interface_index,poe_indexes)
        if not args.execute:
            print(json.dumps({'execute':False,'device':device['id'],'address':device['address'],'port':161,'readOnly':True,'oids':oids}));return
        if args.credentials_file is None:raise ProbeError('Runtime credential file required')
        community=read_community(args.credentials_file)
        values=query(device['address'],community,oids);output=report(device,args.interface_index,values)
        if poe_indexes:
            output['poeCandidates']=[]
            for group,index in poe_indexes:
                suffix='.'+str(group)+'.'+str(index);admin=values.get('1.3.6.1.2.1.105.1.1.1.3'+suffix);detect=values.get('1.3.6.1.2.1.105.1.1.1.6'+suffix)
                output['poeCandidates'].append({'group':group,'index':index,'adminEnabled':admin==1 if type(admin) is int and admin in (1,2) else None,'detectionStatus':detect if type(detect) is int and detect in range(1,7) else None})
        print(json.dumps(output))
    except (ProbeError,OSError,ValueError):
        parser.exit(1,'Omada SNMP read failed. Check recorded device, supported firmware, enabled read-only SNMP and private credential file.\n')

if __name__=='__main__':main()
