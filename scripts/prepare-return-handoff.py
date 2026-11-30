#!/usr/bin/env python3
"""Prepare a verified committed-source bundle; never build or deploy a system."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

BRANCH='kaleb_branch'
GUIDE='docs/operations/combined-return-handoff.md'


def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.PIPE)


def prepare(repository,output):
    root=repository.resolve()
    if git(root,'branch','--show-current').decode().strip()!=BRANCH:
        raise ValueError('Run from kaleb_branch; no branch switching is performed')
    revision=git(root,'rev-parse','HEAD').decode().strip()
    guide=git(root,'show',revision+':'+GUIDE)
    if not output.parent.is_dir():
        raise ValueError('Output parent directory must already exist')
    # Reserve the destination exclusively; never replace an earlier handoff.
    output.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='crt-handoff-') as temporary:
            stage=Path(temporary)
            # A disposable bare repository supplies the expected branch name at
            # the captured revision without modifying refs in the source tree.
            subprocess.run(['git','clone','--bare','--no-hardlinks','--single-branch','--branch',BRANCH,str(root),str(stage/'source.git')],check=True,capture_output=True)
            bare=stage/'source.git'
            git(bare,'update-ref','refs/heads/'+BRANCH,revision)
            git(bare,'bundle','create',str(output/'source.bundle'),'refs/heads/'+BRANCH)
            git(bare,'bundle','verify',str(output/'source.bundle'))
            subprocess.run(['git','clone','--quiet','--branch',BRANCH,str(output/'source.bundle'),str(stage/'verify')],check=True,capture_output=True)
            if git(stage/'verify','rev-parse','HEAD').decode().strip()!=revision:
                raise ValueError('Bundle clone revision mismatch')
        (output/'SOURCE_REVISION').write_text(revision+'\n')
        (output/'TESTING.md').write_bytes(guide)
        rows=[]
        for name in ('source.bundle','SOURCE_REVISION','TESTING.md'):
            with (output/name).open('rb') as source:
                digest=hashlib.file_digest(source,'sha256').hexdigest()
            rows.append(digest+'  '+name+'\n')
        (output/'SHA256SUMS').write_text(''.join(rows))
    except BaseException:
        shutil.rmtree(output)
        raise
    return revision


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output',type=Path,required=True,help='New directory; parent must exist')
    args=parser.parse_args()
    try:
        revision=prepare(args.repository,args.output.absolute())
    except (ValueError,OSError,subprocess.CalledProcessError) as error:
        parser.exit(1,'Handoff not prepared: '+str(error)+'\n')
    print(f'Verified committed-source handoff: {args.output}\nRevision: {revision}\nNo images, offline inputs, or uncommitted files included. Git history is included.')

if __name__=='__main__':main()
