#!/usr/bin/env python3
"""Merge verified bridge read credentials into a private local runtime file."""
import argparse
import json
import os
from pathlib import Path
import secrets
import stat
import tempfile


def read_private(path, *, owned=False):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError('Expected owner-only regular JSON file')
        if owned and info.st_uid != os.geteuid():
            raise ValueError('Existing credentials have a different owner')
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError('Credential document exceeds size limit')
    return json.loads(raw)


def prepare(source, destination):
    try:
        community = read_private(source)
        if not isinstance(community, dict) or set(community) != {'community'}:
            raise ValueError('Expected community document')
        value = community['community']
        if not isinstance(value, str) or not 1 <= len(value.encode('utf-8')) <= 128:
            raise ValueError('Invalid community')
        document = read_private(destination, owned=True) if os.path.lexists(destination) else {}
        if not isinstance(document, dict) or set(document) - {'devices', 'operatorToken'}:
            raise ValueError('Invalid existing runtime document')
        devices = document.setdefault('devices', {})
        if not isinstance(devices, dict) or any(not isinstance(v, dict) for v in devices.values()):
            raise ValueError('Invalid device credentials')
        token_created = 'operatorToken' not in document
        if token_created:
            document['operatorToken'] = secrets.token_urlsafe(32)
        token = document['operatorToken']
        if not isinstance(token, str) or not token.isascii() or len(token) < 24:
            raise ValueError('Invalid existing operator token')
        for name in ('ground-bridge', 'fill-bridge'):
            previous = devices.get(name, {})
            if set(previous) - {'community', 'writeCommunity'}:
                raise ValueError('Unexpected bridge credential fields')
            devices[name] = {**previous, 'community': value}
        encoded = (json.dumps(document, indent=2) + '\n').encode()
        if len(encoded) > 16384:
            raise ValueError('Merged credentials exceed service size limit')
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, name = tempfile.mkstemp(prefix='.network-credentials-', dir=destination.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, destination)
        finally:
            if os.path.exists(name):
                os.unlink(name)
    except OSError as error:
        raise ValueError('Cannot safely read or write runtime credentials') from error
    return {'prepared': True, 'bridgeIds': ['ground-bridge', 'fill-bridge'],
            'operatorTokenCreated': token_created, 'secretsPrinted': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--community-file', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.community_file, args.destination)))
    except ValueError:
        parser.exit(1, 'Runtime credentials unchanged or not prepared; check private JSON files and ownership.\n')


if __name__ == '__main__':
    main()
