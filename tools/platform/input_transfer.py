"""Portable static-input file caches. No build, activation, GC or global trust changes."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
from . import client_cache, offline_audit, offline_pins
from .runtime import PlatformError, atomic_json

run = offline_audit.bounded_run


def roots_for(audit):
    inventory = audit['inventory']
    if audit['assessment'] != 'static_inputs_present' or inventory['unresolvedOutputs']:
        raise PlatformError('Portable export needs a complete passing offline-audit')
    roots = sorted(set(inventory['sources'] + inventory['derivations'] + inventory['fixedOutputs']))
    if not 1 <= len(roots) <= 4096:
        raise PlatformError('Portable transfer needs 1..4096 audited roots')
    return [offline_audit.store_path(path) for path in roots]


def directory(path):
    path = Path(path).absolute()
    if path.is_symlink():
        raise PlatformError('Transfer directory must not be a symlink')
    path = path.resolve()
    if str(path).startswith('/nix/store/') or path == Path('/nix/store'):
        raise PlatformError('Transfer directory must be outside the Nix store and not a symlink')
    return path


def budget(seconds):
    if type(seconds) is not int or not 1 <= seconds <= 3600:
        raise PlatformError('Copy budget must be 1..3600 seconds')
    return time.monotonic() + seconds


def copy_roots(roots, cache, *, importing, keys, timeout_seconds):
    deadline = budget(timeout_seconds)
    if importing:
        validate_local_cache(cache, roots, deadline)
    base = ['nix', '--extra-experimental-features', 'nix-command', 'copy', '--offline',
            '--from' if importing else '--to', cache.as_uri(),
            '--to' if importing else '--from', 'daemon',
            '--option', 'substituters', '', '--option', 'builders', '', '--option', 'max-jobs', '0',
            '--option', 'require-sigs', 'true']
    if importing:
        base += ['--option', 'trusted-public-keys', ' '.join(keys), '--option', 'extra-trusted-public-keys', '']
    for offset in range(0, len(roots), 32):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise PlatformError('Portable copy budget exhausted')
        run([*base, *roots[offset:offset + 32]], timeout=remaining, output_limit=65536)


def validate_local_cache(cache, roots, deadline):
    """Refuse remote/escaping payload URLs throughout the referenced closure.

    Media must remain unchanged while importing. Nix still verifies signatures
    and NAR hashes; this check is not an authenticity check or a media lock.
    """
    pending = list(roots); seen = set(); total = 0
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        if len(seen) > 20000 or time.monotonic() >= deadline:
            raise PlatformError('Local cache metadata inspection limit exceeded')
        info = cache / (Path(path).name[:32] + '.narinfo')
        try:
            fd = os.open(info, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as stream:
                details = os.fstat(stream.fileno())
                if not stat.S_ISREG(details.st_mode) or details.st_size > 32768:
                    raise PlatformError('Expected bounded regular local narinfo')
                raw = stream.read(32769)
            total += len(raw)
            if len(raw) > 32768 or total > 32 * 1024 * 1024:
                raise PlatformError('Local cache metadata exceeds limit')
            fields = {}
            for line in raw.decode('utf-8').splitlines():
                key, separator, value = line.partition(':')
                if not separator or (key in fields and key != 'Sig'):
                    raise PlatformError('Invalid local narinfo')
                fields[key] = value.strip()
            if fields.get('StorePath') != path or not re.fullmatch(r'nar/[A-Za-z0-9+._=-]+', fields.get('URL', '')):
                raise PlatformError('Local cache must use relative local NAR payload URLs')
            if 'References' not in fields:
                raise PlatformError('Missing local cache references')
            pending.extend(offline_audit.store_path(value) for value in fields['References'].split())
        except (OSError, UnicodeError) as error:
            raise PlatformError('Cannot inspect local cache metadata') from error


def export_inputs(drv, bundle, *, execute=False, timeout_seconds=600):
    budget(timeout_seconds)
    bundle = directory(bundle)
    if os.path.lexists(bundle):
        raise PlatformError('Export requires a new destination directory; existing data is never overwritten')
    roots = roots_for(offline_audit.execute(drv))
    if drv not in roots:
        raise PlatformError('Audited roots do not contain the selected derivation')
    result = {'schemaVersion': 1, 'execute': execute, 'exported': False, 'bundleDirectory': str(bundle),
              'derivation': drv, 'rootCount': len(roots), 'manifestSha256': None,
              'offlineEvaluationValidated': False, 'offlineBuildValidated': False}
    if not execute:
        return result
    bundle.mkdir(mode=0o700)
    cache = bundle / 'cache'
    cache.mkdir(mode=0o700)
    copy_roots(roots, cache, importing=False, keys=[], timeout_seconds=timeout_seconds)
    if roots_for(offline_audit.execute(drv)) != roots:
        raise PlatformError('Static input inventory changed during export; no completion manifest written')
    manifest = {'schemaVersion': 1, 'kind': 'crt-static-input-transfer', 'derivation': drv, 'roots': roots}
    atomic_json(bundle / 'manifest.json', manifest)
    digest = hashlib.sha256((bundle / 'manifest.json').read_bytes()).hexdigest()
    result.update(exported=True, manifestSha256=digest)
    return result


def read_manifest(bundle, expected_digest):
    if not isinstance(expected_digest, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_digest):
        raise PlatformError('Expected independently recorded lowercase SHA256 manifest digest')
    if not bundle.is_dir() or (bundle / 'cache').is_symlink() or not (bundle / 'cache').is_dir():
        raise PlatformError('Expected bundle directory with a local cache directory')
    try:
        fd = os.open(bundle / 'manifest.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            details = os.fstat(stream.fileno())
            if not stat.S_ISREG(details.st_mode) or details.st_size > 1024 * 1024:
                raise PlatformError('Manifest must be a bounded regular file')
            raw = stream.read(1024 * 1024 + 1)
    except OSError as error:
        raise PlatformError('Cannot read regular transfer manifest') from error
    if len(raw) > 1024 * 1024 or hashlib.sha256(raw).hexdigest() != expected_digest:
        raise PlatformError('Transfer manifest digest mismatch')
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise PlatformError('Invalid transfer manifest JSON') from error
    if not isinstance(value, dict) or set(value) != {'schemaVersion', 'kind', 'derivation', 'roots'} or type(value['schemaVersion']) is not int or value['schemaVersion'] != 1 or value['kind'] != 'crt-static-input-transfer':
        raise PlatformError('Unsupported transfer manifest')
    drv = value['derivation']; roots = value['roots']
    if not isinstance(drv, str) or not offline_audit.STORE.fullmatch(drv) or not drv.endswith('.drv'):
        raise PlatformError('Invalid transfer derivation')
    if not isinstance(roots, list) or not 1 <= len(roots) <= 4096 or any(not isinstance(path, str) or not offline_audit.STORE.fullmatch(path) for path in roots):
        raise PlatformError('Invalid transfer roots')
    if roots != sorted(set(roots)) or drv not in roots:
        raise PlatformError('Transfer roots must be unique, sorted and include the derivation')
    return value


def import_inputs(state, bundle, manifest_sha256, public_keys, *, execute=False, pin=False, timeout_seconds=600):
    budget(timeout_seconds)
    bundle = directory(bundle)
    manifest = read_manifest(bundle, manifest_sha256)
    if not isinstance(public_keys, list) or len(public_keys) > 16:
        raise PlatformError('Expected at most 16 explicit cache public keys')
    for key in public_keys:
        client_cache.block({'url': 'https://portable.invalid', 'publicKey': key})
    result = {'schemaVersion': 1, 'execute': execute, 'prepared': False, 'copyFailed': False,
              'derivation': manifest['derivation'], 'rootCount': len(manifest['roots']),
              'manifestSha256': manifest_sha256, 'pin': None, 'retained': False,
              'offlineEvaluationValidated': False, 'offlineBuildValidated': False}
    if not execute:
        return result
    if not public_keys:
        raise PlatformError('Import execution requires explicit trusted cache public keys')
    try:
        copy_roots(manifest['roots'], bundle / 'cache', importing=True, keys=public_keys, timeout_seconds=timeout_seconds)
    except PlatformError:
        result.update(copyFailed=True, copyFailure='local_cache_copy_did_not_complete')
    # The file-cache origin is only a transport. Local graph verification is
    # still required, even when a copy reports success or all paths existed.
    try:
        final = offline_audit.execute(manifest['derivation'])
        result.update(assessment=final['assessment'], missingPaths=final['missingPaths'], unverifiedPaths=final['unverifiedPaths'])
        same = roots_for(final) == manifest['roots']
    except PlatformError:
        result.setdefault('assessment','incomplete_or_unverifiable_graph')
        same = False
    result['inventoryMatchesManifest'] = same
    result['prepared'] = not result['copyFailed'] and same
    if result['prepared'] and pin:
        result['pin'] = offline_pins.execute(Path(state), manifest['derivation'])
        result['retained'] = result['pin'].get('retained') is True
        result['prepared'] = result['retained']
    return result
