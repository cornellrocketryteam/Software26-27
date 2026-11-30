"""Optional local terminal collector. HTTP handlers read only cached state."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
from starlink_probe import command, parse, run_query

FIELDS=('hardwareVersion','softwareVersion','uptimeSeconds','latencyMs','pingDropFraction',
        'downloadBps','uploadBps','obstructionFraction','currentlyObstructed')

class Monitor:
    def __init__(self,fetch,interval=10,clock=time.monotonic):
        if type(interval) is not int or not 5<=interval<=300:raise ValueError('Expected 5..300 second interval')
        self.fetch=fetch;self.interval=interval;self.clock=clock
        self.lock=threading.Lock();self.checked=None;self.value={'state':'pending'}

    def tick(self):
        try:value=parse(self.fetch())
        except Exception:value={'state':'unavailable'}
        with self.lock:self.value=value;self.checked=self.clock()

    def snapshot(self):
        with self.lock:
            value=dict(self.value)
            age=None if self.checked is None else max(0,self.clock()-self.checked)
        if age is not None and age>self.interval+10:value={'state':'stale'}
        current=value['state']=='terminal-snapshot'
        return {'enabled':True,'readOnly':True,'deviceSampleTimeKnown':False,
                'ageSeconds':age,'state':value['state'],
                **{key:value.get(key) if current else None for key in FIELDS}}


def handler_for(monitor):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path!='/v1/starlink':self.send_error(404);return
            raw=json.dumps(monitor.snapshot(),allow_nan=False).encode()
            self.send_response(200);self.send_header('Content-Type','application/json')
            self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)))
            self.end_headers();self.wfile.write(raw)
        def log_message(self,*args):pass
    return Handler


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--address',required=True);parser.add_argument('--interval',type=int,default=10)
    parser.add_argument('--port',type=int,default=8769);args=parser.parse_args()
    request=command(args.address)
    monitor=Monitor(lambda:json.loads(run_query(request)),args.interval)
    stop=threading.Event()
    def collect():
        while not stop.is_set():monitor.tick();stop.wait(args.interval)
    server=ThreadingHTTPServer(('127.0.0.1',args.port),handler_for(monitor));server.daemon_threads=True
    threading.Thread(target=collect,name='starlink-terminal',daemon=True).start()
    try:server.serve_forever()
    finally:stop.set();server.server_close()

if __name__=='__main__':main()
