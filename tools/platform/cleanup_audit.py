"""Bounded metadata-only artifact inventory. Never authorizes or performs removal."""
import os
from pathlib import Path
import stat
import time
from .offline_audit import STORE
from .runtime import PlatformError

PRIVATE = {'.ssh','.gnupg','.git','.config','.local','data','pgdata','state','cache-signing','volumes'}
PREFIXES = ('ground-station-','return-handoff-','fill-station-update-','ospi-update-','cross-build-check')
SUFFIXES = ('.tar','.tar.gz','.tgz','.zip','.bundle')


def candidate(name, mode):
    if name.startswith('.') or name in PRIVATE:
        return False
    if stat.S_ISLNK(mode) and name.startswith('result'):
        return True
    project = name.startswith(PREFIXES)
    return project and (stat.S_ISDIR(mode) or name.endswith(SUFFIXES))


class Budget:
    def __init__(self, count, seconds):
        self.limit=count;self.count=0;self.deadline=time.monotonic()+seconds;self.exhausted=False

    def take(self):
        if self.count >= self.limit or time.monotonic() >= self.deadline:
            self.exhausted=True
            return False
        self.count += 1
        return True


def measure(path, details, budget):
    logical=0;allocated=0;skipped=0;complete=True;seen=set()
    pending=[(path,details,0)]
    while pending:
        if time.monotonic() >= budget.deadline:
            budget.exhausted=True;complete=False;break
        item,info,depth=pending.pop()
        if stat.S_ISLNK(info.st_mode):
            continue
        if info.st_dev != details.st_dev:
            skipped+=1;complete=False
            continue
        if stat.S_ISREG(info.st_mode):
            identity=(info.st_dev,info.st_ino)
            if identity not in seen:
                logical+=info.st_size;allocated+=getattr(info,'st_blocks',0)*512;seen.add(identity)
        elif stat.S_ISDIR(info.st_mode):
            if depth >= 32:
                skipped+=1;complete=False
                continue
            try:
                with os.scandir(item) as entries:
                    for entry in entries:
                        if not budget.take():
                            complete=False;pending.clear();break
                        if entry.name.startswith('.') or entry.name in PRIVATE:
                            skipped+=1;complete=False
                            continue
                        try:child=entry.stat(follow_symlinks=False)
                        except OSError:
                            skipped+=1;complete=False;continue
                        pending.append((Path(entry.path),child,depth+1))
            except OSError:
                skipped+=1;complete=False
        else:
            skipped+=1;complete=False
    return {'logicalBytes':logical,'allocatedBytes':allocated,'sizeComplete':complete,
            'skippedEntries':skipped}


def execute(directories, *, keep=(), max_entries=30000, timeout_seconds=5):
    if not 1 <= len(directories) <= 8 or type(max_entries) is not int or not 1 <= max_entries <= 100000 or type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
        raise PlatformError('Expected 1..8 roots, 1..100000 entries and 1..30 seconds')
    roots=[]
    for value in directories:
        path=Path(os.path.abspath(value))
        if path.is_symlink():raise PlatformError('Scan roots must not be symlinks')
        path=path.resolve()
        blocked=('/', '/nix', '/etc', '/proc', '/sys', '/dev', '/run', '/var/lib', '/private/var/lib')
        if any(part in PRIVATE for part in path.parts) or any(str(path)==prefix or (prefix!='/' and str(path).startswith(prefix+'/')) for prefix in blocked):
            raise PlatformError('Refusing private/system scan root')
        if not path.is_dir():raise PlatformError('Expected existing explicit artifact directory')
        if path not in roots:roots.append(path)
    # Canonicalize parent aliases (not the final link itself), so a keep path
    # names the artifact/link rather than following it into the store.
    kept=[]
    for value in keep:
        path=Path(os.path.abspath(value))
        kept.append(path.parent.resolve()/path.name)
    if len(kept)>64:raise PlatformError('At most 64 explicit keep paths')
    budget=Budget(max_entries,timeout_seconds);artifacts=[];complete=True;emitted=set();unreadable=[]
    for root in roots:
        try:
            with os.scandir(root) as entries:
                for entry in entries:
                    if not budget.take():break
                    try:info=entry.stat(follow_symlinks=False)
                    except OSError:
                        complete=False;continue
                    if not candidate(entry.name,info.st_mode):continue
                    path=Path(entry.path)
                    if path in emitted:continue
                    emitted.add(path)
                    protected=any(value==path or path in value.parents or value in path.parents for value in kept)
                    kind='symlink' if stat.S_ISLNK(info.st_mode) else 'directory' if stat.S_ISDIR(info.st_mode) else 'archive'
                    target=None
                    if kind=='symlink':
                        try:
                            raw=os.readlink(path)
                            if STORE.fullmatch(raw):target=raw
                        except OSError:complete=False
                    sizing=measure(path,info,budget)
                    artifacts.append({'path':str(path),'kind':kind,'storeTarget':target,
                        'classification':'explicitly-kept' if protected else 'review-after-acceptance',
                        'removalApproved':False,**sizing})
        except OSError:
            complete=False;unreadable.append(str(root))
    return {'schemaVersion':1,'directories':[str(root) for root in roots],
            'artifacts':sorted(artifacts,key=lambda row:row['path']),
            'entriesInspected':budget.count,'complete':complete and not budget.exhausted,
            'unreadableRoots':unreadable,
            'allSizesComplete':all(row['sizeComplete'] for row in artifacts),
            'deletionAuthorized':False,'reclaimableBytes':None,
            'scope':'artifact metadata only; no content reads, store traversal, Nix/Docker calls, deletion or GC'}
