"""Opt-in cached SNMP reads. No port mapping assumptions or power operations."""
import threading
import time
from inspect_omada import targets
from omada_snmp import query as snmp_query, report, request_oids, encode_request, ProbeError
from omada_poe import PoeAccess,PoeBusy
from omada_radio import RadioProfile

class OmadaMonitor:
    def __init__(self,device,auth,*,query=snmp_query,clock=time.monotonic):
        try:
            selected=targets({'schemaVersion':1,'devices':[device]})
            cfg=device.get('snmp')
            if len(selected)!=1 or not isinstance(cfg,dict) or set(cfg)-{'version','interfaceIndexes','intervalSeconds','poe','radio'} or cfg.get('version')!='2c':raise ValueError('Explicit SNMPv2c configuration required')
            self.indexes=cfg.get('interfaceIndexes',[]);self.oids=request_oids(self.indexes)
            self.interval=cfg.get('intervalSeconds',10)
            if type(self.interval) is not int or not 5<=self.interval<=300:raise ValueError('Invalid SNMP interval')
            if not isinstance(auth,dict) or set(auth)-{'community','writeCommunity'} or not isinstance(auth.get('community'),str):raise ValueError('Expected SNMP community credential')
            self.community=auth['community'].encode('utf-8')
            if not 1<=len(self.community)<=128:raise ValueError('Invalid community')
        except ProbeError as error:raise ValueError('Invalid SNMP configuration') from error
        self.device=selected[0];self.query=query;self.clock=clock
        self.poe=PoeAccess(device,auth,query=query) if 'poe' in cfg else None
        if 'writeCommunity' in auth and self.poe is None:raise ValueError('Write credential requires explicit PoE profile')
        self.radio=RadioProfile(cfg['radio']) if 'radio' in cfg else None
        if self.radio and device['kind']!='omada-bridge':raise ValueError('Radio profile requires bridge')
        self.oids=list(dict.fromkeys(self.oids+(self.poe.oids if self.poe else [])+(self.radio.oids if self.radio else [])))
        try:encode_request(self.community,1,self.oids)
        except ProbeError as error:raise ValueError('SNMP profile exceeds request bounds') from error
        self.operation=threading.Lock();self.raw={}
        self.lock=threading.Lock();self.value=None;self.checked=None;self.last_success=None
        self.stop_event=threading.Event();self.thread=None

    def tick(self):
        if not self.operation.acquire(blocking=False):return
        try:
            self._tick()
        finally:self.operation.release()

    def _tick(self):
        try:
            raw=self.query(self.device['address'],self.community,self.oids)
            value=report(self.device,self.indexes,raw)
            value.pop('receivedUnixMs',None)
        except Exception:value=None;raw={}
        with self.lock:
            self.value=value;self.raw=raw;self.checked=self.clock()
            if value is not None:self.last_success=int(time.time()*1000)

    def status(self):
        with self.lock:
            value=self.value;checked=self.checked;last=self.last_success;raw=self.raw
        stale=value is None or checked is None or self.clock()-checked>self.interval+5
        info=dict(value) if value is not None and not stale else report(self.device,self.indexes,{})
        info.pop('receivedUnixMs',None)
        info['sampleState']='pending' if checked is None else 'unavailable' if value is None else 'stale' if stale else 'current'
        metrics={key:info[key] for key in ('managementUptimeSeconds','interfaceCount') if info.get(key) is not None and not stale}
        result={'state':'unknown' if checked is None else 'unavailable' if value is None else 'available',
                'output':None,'metrics':metrics,'snmp':info,'stale':stale,'lastSuccessUnixMs':last}
        if self.poe:result['poePorts']=self.poe.rows(raw,not stale and not self.operation.locked())
        if self.radio:result['radio']=self.radio.read(raw,not stale)
        return result

    def set_port_power(self,port,on,binding):
        if self.poe is None or binding!=self.poe.binding:raise ValueError('PoE mapping changed/unavailable')
        if type(port) is not int or port not in self.poe.mappings or type(on) is not bool or not self.poe.allowed(port):raise ValueError('Camera PoE control unavailable')
        if not self.operation.acquire(blocking=False):raise PoeBusy()
        try:
            with self.lock:
                if self.value is None or self.checked is None or self.clock()-self.checked>self.interval+5:raise ValueError('Fresh PoE read required')
                self.value=None;self.raw={}
            reply,raw=self.poe.change(port,on,self.oids)
            value=report(self.device,self.indexes,raw);value.pop('receivedUnixMs',None)
            with self.lock:self.value=value;self.raw=raw;self.checked=self.clock();self.last_success=int(time.time()*1000)
            return reply
        finally:self.operation.release()

    def start(self):
        if self.thread is not None:raise RuntimeError('SNMP monitor already started')
        def collect():
            while not self.stop_event.is_set():self.tick();self.stop_event.wait(self.interval)
        self.thread=threading.Thread(target=collect,name='snmp-'+self.device['id'],daemon=True);self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:self.thread.join(timeout=2.5)
