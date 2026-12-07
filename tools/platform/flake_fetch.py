"""Hash-verified locked source downloads through `nix flake archive`; no target evaluation or build."""
import hashlib
import json
from pathlib import Path
from . import flake_inputs, offline_audit
from .runtime import PlatformError

run = offline_audit.bounded_run


def archived_paths(tree):
    """Store paths of every input in `nix flake archive --json` output, excluding the flake itself."""
    paths = set()
    pending = list(tree.get('inputs', {}).values())
    while pending:
        node = pending.pop()
        paths.add(node['path'])
        pending.extend(node.get('inputs', {}).values())
    return paths


def execute(lock_file, state, *, execute=False, pin=False, timeout_seconds=600):
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 3600:
        raise PlatformError('Fetch budget must be 1..3600 seconds')
    lock_file = Path(lock_file).absolute()
    raw = flake_inputs.read_lock(lock_file)
    digest = hashlib.sha256(raw).hexdigest()
    initial = flake_inputs.execute(lock_file, state, expected_lock_sha256=digest)
    if initial['unsupportedInputs'] or initial['unverifiedPaths'] or initial['assessment'] not in ('locked_sources_present', 'missing_locked_sources'):
        raise PlatformError('Source fetch needs a supported, verifiable locked graph; inspect flake-inputs')
    data = json.loads(raw)
    planned = {}
    for record in initial['inputs']:
        if record['storePath'] in initial['missingPaths']:
            planned.setdefault(record['storePath'], {
                'node': record['node'], 'storePath': record['storePath'],
                'expectedHash': data['nodes'][record['node']]['locked']['narHash'],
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
              'scope': 'locked flake source preparation only; no evaluation, compilation, activation or global configuration change'}
    if not execute:
        return result
    if planned:
        result['fetchAttempted'] = True
        try:
            # Nix fetches each input from the origin its lock record names and refuses
            # any whose contents do not match the locked narHash. A stale lock fails
            # instead of being re-resolved, and nothing is built.
            output = run(['nix', '--extra-experimental-features', 'nix-command flakes',
                          'flake', 'archive', '--store', 'daemon', '--json',
                          '--no-update-lock-file', '--no-write-lock-file',
                          '--option', 'substituters', '', '--option', 'builders', '', '--option', 'max-jobs', '0',
                          '--option', 'flake-registry', '', '--option', 'connect-timeout', '5',
                          '--option', 'stalled-download-timeout', '15', str(lock_file.parent)],
                         timeout=timeout_seconds, output_limit=1024 * 1024)
            value = json.loads(output)
            if not isinstance(value, dict) or not set(planned) <= archived_paths(value):
                raise PlatformError('Unexpected archived source identity')
            result['fetchedPaths'] = sorted(planned)
        except (PlatformError, ValueError, UnicodeError, KeyError, TypeError, AttributeError):
            # Partial verified imports remain in the store. Do not expose Nix's
            # upstream diagnostic contents.
            result.update(fetchFailed=True, fetchFailure='download_or_identity_check_failed')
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
