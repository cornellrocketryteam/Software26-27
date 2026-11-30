"""Explicit read-only local Starlink status probe. No terminal controls."""
import argparse
import ipaddress
import json
import math
import os
import selectors
import signal
import subprocess
import time

NETWORKS = tuple(ipaddress.ip_network(value) for value in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))


class ProbeError(Exception):
    pass


def command(address):
    try:
        parsed = ipaddress.IPv4Address(address)
    except (ValueError, TypeError):
        raise ValueError('Expected private IPv4 terminal address') from None
    if not any(parsed in network for network in NETWORKS):
        raise ValueError('Expected RFC1918 terminal address')
    return ['grpcurl', '-plaintext', '-connect-timeout', '3', '-max-time', '5',
            '-max-msg-sz', '262144', '-d', '{"getStatus":{}}',
            str(parsed) + ':9200', 'SpaceX.API.Device.Device/Handle']


def run_query(argv, *, timeout=8, limit=1024*1024):
    env = {key:value for key,value in os.environ.items() if key.lower() not in ('http_proxy','https_proxy','all_proxy','grpc_proxy','no_proxy')}
    env.update(NO_PROXY='*', no_proxy='*')
    try:
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, start_new_session=True, env=env)
    except OSError:
        raise ProbeError('grpcurl is unavailable') from None
    deadline = time.monotonic() + timeout
    output = bytearray(); error_size = 0; settled = False
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ, 'out')
            selector.register(child.stderr, selectors.EVENT_READ, 'err')
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ProbeError('Terminal read deadline exceeded')
                for key,_ in selector.select(min(remaining,0.1)):
                    chunk = os.read(key.fd,65536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    if key.data == 'out':
                        output.extend(chunk)
                        if len(output) > limit:
                            raise ProbeError('Terminal response exceeds limit')
                    else:
                        error_size += len(chunk)
                        if error_size > 65536:
                            raise ProbeError('Terminal diagnostic output exceeds limit')
            try:
                code = child.wait(timeout=max(0.001, deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                raise ProbeError('Terminal read deadline exceeded') from None
        settled = True
        if code:
            raise ProbeError('Terminal read failed; verify route, firmware and gRPC reflection support')
        try:
            return output.decode('utf-8')
        except UnicodeError:
            raise ProbeError('Invalid terminal response encoding') from None
    finally:
        if not settled:
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
        child.wait()
        child.stdout.close();child.stderr.close()


def parse(raw):
    if not isinstance(raw,dict) or not isinstance(raw.get('dishGetStatus'),dict):
        raise ValueError('Expected dishGetStatus response')
    if 'status' in raw:
        status = raw['status']
        if not isinstance(status,dict) or ('code' in status and (type(status['code']) is not int or status['code'] != 0)):
            raise ValueError('Terminal rejected status query')
    value = raw['dishGetStatus']
    def number(container,key,maximum=1e12):
        x = container.get(key) if isinstance(container,dict) else None
        return x if type(x) in (int,float) and math.isfinite(x) and 0 <= x <= maximum else None
    def text(container,key):
        x = container.get(key) if isinstance(container,dict) else None
        return x if isinstance(x,str) and 0 < len(x) <= 160 and x.isprintable() else None
    state = value.get('deviceState',{})
    uptime = state.get('uptimeS') if isinstance(state,dict) else None
    if isinstance(uptime,str) and uptime.isascii() and uptime.isdigit() and len(uptime) <= 19:
        uptime = int(uptime)
    if type(uptime) is not int or not 0 <= uptime <= 2**63-1:
        uptime = None
    obstruction = value.get('obstructionStats',{})
    obstructed = obstruction.get('currentlyObstructed') if isinstance(obstruction,dict) else None
    return {'state':'terminal-snapshot','readOnly':True,'deviceSampleTimeKnown':False,
            'receivedUnixMs':int(time.time()*1000),
            'hardwareVersion':text(value.get('deviceInfo'),'hardwareVersion'),
            'softwareVersion':text(value.get('deviceInfo'),'softwareVersion'),
            'uptimeSeconds':uptime,'latencyMs':number(value,'popPingLatencyMs',1e6),
            'pingDropFraction':number(value,'popPingDropRate',1),
            'downloadBps':number(value,'downlinkThroughputBps'), 'uploadBps':number(value,'uplinkThroughputBps'),
            'obstructionFraction':number(obstruction,'fractionObstructed',1),
            'currentlyObstructed':obstructed if type(obstructed) is bool else None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--address',default='192.168.100.1')
    parser.add_argument('--execute',action='store_true')
    args = parser.parse_args(argv)
    try:
        request = command(args.address)
        if not args.execute:
            print(json.dumps({'execute':False,'readOnly':True,'command':request}))
            return
        print(json.dumps(parse(json.loads(run_query(request))),allow_nan=False))
    except (ProbeError,ValueError):
        parser.exit(1,'Starlink status read failed. Verify the private terminal route, grpcurl and firmware/reflection support.\n')


if __name__ == '__main__':
    main()
