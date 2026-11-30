"""Explicit AC-group policy and bounded worker. Device/API capability is opt-in."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from ecoflow_ac import UnknownAcOutcome

class AcBusy(Exception):pass

class AcController:
    def __init__(self,monitor,region,serial,config,worker):
        if not isinstance(config,dict) or set(config)!={'capabilityVerified','connectedLoad','excludesNetworkInfrastructure'} or config['capabilityVerified'] is not True or config['excludesNetworkInfrastructure'] is not True:
            raise ValueError('Explicit verified AC capability and network exclusion required')
        label=config['connectedLoad']
        if not isinstance(label,str) or not label.strip() or len(label)>160 or not label.isprintable():raise ValueError('Explicit connected load required')
        self.monitor=monitor;self.worker=worker;self.label=label
        self.binding=hashlib.sha256(json.dumps({'region':region,'serial':serial,'load':label,'profile':'river2pro-ac-bank-v1'},sort_keys=True).encode()).hexdigest()

    def capabilities(self):
        sample=self.monitor.snapshot()
        ready=sample['state']=='cloud-snapshot' and type(sample.get('acOutputEnabled')) is bool and not self.monitor.operation.locked()
        return {'configured':True,'ready':ready,'connectedLoad':self.label,'binding':self.binding,'bank':'ac','allAcSocketsTogether':True}

    def change(self,on,binding):
        if type(on) is not bool or binding!=self.binding:raise ValueError('AC load/profile binding changed')
        if not self.monitor.operation.acquire(blocking=False):raise AcBusy()
        try:
            sample=self.monitor.snapshot()
            if sample['state']!='cloud-snapshot' or type(sample.get('acOutputEnabled')) is not bool:raise ValueError('Fresh reported AC state required')
            self.monitor.record(None)
            try:result=self.worker(on)
            except Exception:raise UnknownAcOutcome('AC outcome unknown; no retry') from None
            if not isinstance(result,dict):raise UnknownAcOutcome('Invalid AC worker outcome')
            if result.get('outcome')=='not_dispatched':raise ValueError('AC preflight failed; no command dispatched')
            if result.get('outcome')!='readback':raise UnknownAcOutcome('AC outcome unknown; no retry')
            reply=result.get('result')
            if not isinstance(reply,dict) or reply.get('requestedOn') is not on or type(reply.get('reportedEnabled')) is not bool or type(reply.get('confirmed')) is not bool or type(reply.get('dispatched')) is not bool:
                raise UnknownAcOutcome('Invalid AC readback')
            self.monitor.record(reply.get('observed'))
            observed=self.monitor.snapshot()
            if observed['state']!='cloud-snapshot' or observed.get('acOutputEnabled') is not reply['reportedEnabled'] or (reply['confirmed'] and reply['reportedEnabled'] is not on):
                self.monitor.record(None);raise UnknownAcOutcome('Inconsistent AC readback')
            return {key:reply[key] for key in ('requestedOn','reportedEnabled','confirmed','dispatched')}
        finally:self.monitor.operation.release()


def worker_for(region,serial,credentials_file):
    def run(on):
        command=[sys.executable,str(Path(__file__).with_name('ecoflow_ac.py')),'--region',region,'--serial',serial,
                 '--credentials-file',str(credentials_file),'--on','true' if on else 'false','--execute']
        # The trusted worker emits only bounded filtered scalar metrics, never raw
        # vendor responses. API deadlines cover normal reads; this also caps DNS.
        result=subprocess.run(command,check=True,capture_output=True,timeout=30)
        if len(result.stdout)>16384:raise UnknownAcOutcome('Worker output limit')
        return json.loads(result.stdout)
    return run
