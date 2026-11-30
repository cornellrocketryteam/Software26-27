"""Isolated optional EcoFlow collector; HTTP reads only cached sanitized state."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import hmac
import re
from pathlib import Path
import subprocess
import sys
import threading
import time
from ecoflow_probe import METRIC_LIMITS, FLAGS, read_credentials
from ecoflow_ac_control import AcController,AcBusy,worker_for
from ecoflow_ac import UnknownAcOutcome

FIELDS = (*METRIC_LIMITS, *FLAGS)


class Monitor:
    def __init__(self, fetch, interval=30, clock=time.monotonic):
        if type(interval) is not int or not 30 <= interval <= 300:
            raise ValueError('Expected 30..300 second interval')
        self.fetch, self.interval, self.clock = fetch, interval, clock
        self.lock = threading.Lock()
        self.operation = threading.Lock()
        self.checked = None
        self.value = {'state': 'pending'}

    def tick(self):
        if not self.operation.acquire(blocking=False):return
        try:
            try:value=self.fetch()
            except Exception:value=None
            self.record(value)
        finally:self.operation.release()

    def record(self,value):
        try:
            if not isinstance(value, dict) or value.get('state') not in ('cloud-snapshot', 'cloud-reports-offline'):
                raise ValueError('Invalid snapshot')
            if value['state'] == 'cloud-snapshot':
                for key in FIELDS:
                    metric = value.get(key)
                    if key in FLAGS:
                        if metric is not None and type(metric) is not bool:raise ValueError('Invalid output flag')
                        continue
                    maximum = METRIC_LIMITS[key]
                    if metric is not None and (type(metric) not in (int, float) or not math.isfinite(metric) or not 0 <= metric <= maximum):
                        raise ValueError('Invalid metric')
            value = {'state': value['state'], **{key: value.get(key) if value['state'] == 'cloud-snapshot' else None for key in FIELDS}}
        except Exception:
            value = {'state': 'unavailable'}
        with self.lock:
            self.value, self.checked = value, self.clock()

    def snapshot(self):
        with self.lock:
            value = dict(self.value)
            age = None if self.checked is None else max(0, self.clock() - self.checked)
        if age is not None and age > self.interval + 25:
            value = {'state': 'stale'}
        return {'enabled': True, 'readOnly': True, 'deviceSampleTimeKnown': False,
                'ageSeconds': age, 'state': value['state'],
                **{key: value.get(key) if value['state'] == 'cloud-snapshot' else None for key in FIELDS}}


def handler_for(monitor,controller=None,operator_token=None):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != '/v1/ecoflow':
                self.send_error(404)
                return
            value=monitor.snapshot()
            if controller:value['acControl']=controller.capabilities()
            raw = json.dumps(value, allow_nan=False).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            supplied=self.headers.get('Authorization','')
            if controller is None or not operator_token or not hmac.compare_digest(supplied.encode(),('Bearer '+operator_token).encode()):
                self.send_error(403);return
            if self.path!='/v1/ac':self.send_error(404);return
            try:
                self.connection.settimeout(5)
                length=int(self.headers.get('Content-Length','0'))
                if self.headers.get_content_type()!='application/json' or not 1<=length<=4096:raise ValueError()
                value=json.loads(self.rfile.read(length))
                if not isinstance(value,dict) or set(value)!={'on','binding'} or type(value['on']) is not bool or not isinstance(value['binding'],str) or not re.fullmatch('[0-9a-f]{64}',value['binding']):raise ValueError()
                result=controller.change(value['on'],value['binding']);code=200
            except AcBusy:result={'error':'Busy; no command dispatched'};code=409
            except UnknownAcOutcome:result={'outcome':'unknown','error':'No retry; inspect fresh state'};code=503
            except (ValueError,OSError):result={'error':'Invalid request or AC preflight failed; no PUT dispatched'};code=400
            raw=json.dumps(result).encode();self.send_response(code);self.send_header('Content-Type','application/json')
            self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)))
            self.end_headers();self.wfile.write(raw)

        def log_message(self, *args):
            pass
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--region', choices=('us', 'eu'), required=True)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--credentials-file', required=True)
    parser.add_argument('--interval', type=int, default=30)
    parser.add_argument('--port', type=int, default=8768)
    parser.add_argument('--ac-control-config',type=Path)
    args = parser.parse_args()
    command = [sys.executable, str(Path(__file__).with_name('ecoflow_probe.py')),
               '--region', args.region, '--serial', args.serial,
               '--credentials-file', args.credentials_file, '--execute']
    def fetch():
        # Hard deadline includes DNS and a slow HTTP peer. No cloud response/error logging.
        result = subprocess.run(command, check=True, capture_output=True, timeout=20)
        return json.loads(result.stdout)
    monitor = Monitor(fetch, args.interval)
    controller=None;token=None
    if args.ac_control_config:
        credentials=read_credentials(args.credentials_file);token=credentials.get('operatorToken')
        if not isinstance(token,str) or not 24<=len(token)<=512 or not token.isascii() or not token.isprintable():parser.error('Private operator token required for AC control')
        controller=AcController(monitor,args.region,args.serial,json.loads(args.ac_control_config.read_text()),worker_for(args.region,args.serial,args.credentials_file))
    stop = threading.Event()
    def collect():
        while not stop.is_set():
            monitor.tick()
            stop.wait(args.interval)
    threading.Thread(target=collect, name='ecoflow-cloud', daemon=True).start()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), handler_for(monitor,controller,token))
    server.daemon_threads = True
    try:
        server.serve_forever()
    finally:
        stop.set()
        server.server_close()


if __name__ == '__main__':
    main()
