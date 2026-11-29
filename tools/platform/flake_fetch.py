"""Explicit hash-verified GitHub source downloads; no target evaluation or build."""
import hashlib
import json
from pathlib import Path
import re
import time
from . import flake_inputs, offline_audit
from .runtime import PlatformError

run = offline_audit.bounded_run


def execute(lock_file, state, *, execute=False, pin=False, timeout_seconds=600):
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 3600:
        raise PlatformError('Fetch budget must be 1..3600 seconds')
    lock_file = Path(lock_file).absolute()
    raw = flake_inputs.read_lock(lock_file)
    digest = hashlib.sha256(raw).hexdigest()
    initial = flake_inputs.execute(lock_file, state, expected_lock_sha256=digest)
    if initial['unsupportedInputs'] or initial['unverifiedPaths'] or initial['assessment'] not in ('locked_sources_present', 'missing_locked_sources'):
        raise PlatformError('Source fetch needs a supported, verifiable locked GitHub graph; inspect flake-inputs')
    data = json.loads(raw)
    planned = {}
    component = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z')
    allowed = {'type', 'owner', 'repo', 'rev', 'narHash', 'lastModified', 'host', 'name'}
    # Validate every source before any download, even already-present inputs.
    for record in initial['inputs']:
        locked = data['nodes'][record['node']]['locked']
        if set(locked) - allowed or locked.get('host', 'github.com') != 'github.com':
            raise PlatformError('Only ordinary public github.com lock records are supported for fetching')
        if any(not isinstance(locked.get(key), str) or not component.fullmatch(locked[key]) for key in ('owner', 'repo')):
            raise PlatformError('Invalid GitHub owner/repository in lock record')
        if record['storePath'] in initial['missingPaths']:
            planned.setdefault(record['storePath'], {
                'node': record['node'], 'storePath': record['storePath'], 'expectedHash': locked['narHash'],
                'url': f'https://api.github.com/repos/{locked["owner"]}/{locked["repo"]}/tarball/{locked["rev"]}',
            })
    def unchanged():
        if flake_inputs.read_lock(lock_file) != raw:
            raise PlatformError('flake.lock changed during source preparation; retry the exact source revision')
    unchanged()
    result = {'schemaVersion': 1, 'execute': execute, 'lockSha256': digest,
              'plannedSources': list(planned.values()), 'fetchAttempted': False, 'fetchFailed': False,
              'fetchedPaths': [], 'remainingMissingPaths': initial['missingPaths'],
              'assessment': initial['assessment'], 'prepared': False, 'retained': False, 'pin': None,
              'offlineEvaluationValidated': False, 'offlineBuildValidated': False,
              'scope': 'locked GitHub source preparation only; no evaluation, compilation, activation or global configuration change'}
    if not execute:
        return result
    deadline = time.monotonic() + timeout_seconds
    for source in planned.values():
        unchanged()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            result.update(fetchFailed=True, fetchFailure='fetch_budget_exhausted')
            break
        result['fetchAttempted'] = True
        try:
            output = run(['nix', '--extra-experimental-features', 'nix-command',
                          'store', 'prefetch-file', '--store', 'daemon', '--json', '--unpack',
                          '--name', 'source', '--hash-type', 'sha256', '--expected-hash', source['expectedHash'],
                          '--option', 'substituters', '', '--option', 'builders', '', '--option', 'max-jobs', '0',
                          '--option', 'flake-registry', '', '--option', 'connect-timeout', '5',
                          '--option', 'stalled-download-timeout', '15', source['url']],
                         timeout=remaining, output_limit=65536)
            value = json.loads(output)
            if not isinstance(value, dict) or value.get('hash') != source['expectedHash'] or value.get('storePath') != source['storePath']:
                raise PlatformError('Unexpected fetched source identity')
            result['fetchedPaths'].append(source['storePath'])
        except (PlatformError, ValueError, UnicodeError):
            # Partial verified imports remain in the store. Do not expose Nix's
            # upstream diagnostic contents or silently fall back to another origin.
            result.update(fetchFailed=True, fetchFailure='download_or_identity_check_failed')
            break
        unchanged()
    unchanged()
    final = flake_inputs.execute(lock_file, state, expected_lock_sha256=digest)
    result.update(remainingMissingPaths=final['missingPaths'], unverifiedPaths=final['unverifiedPaths'], assessment=final['assessment'])
    result['prepared'] = not result['fetchFailed'] and final['assessment'] == 'locked_sources_present'
    if result['prepared'] and pin:
        retained = flake_inputs.execute(lock_file, state, pin=True, expected_lock_sha256=digest)
        result.update(retained=retained['retained'], pin=retained['pin'])
        if not retained['retained']:
            result['prepared'] = False
            result.update(assessment=retained['assessment'], remainingMissingPaths=retained['missingPaths'], unverifiedPaths=retained['unverifiedPaths'])
    unchanged()
    return result
