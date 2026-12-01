#!/usr/bin/env python3
"""Set a private operator PIN without modifying the legacy token document."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import stat
import tempfile


def write_pin(pin,confirmation,destination):
    if not isinstance(pin,str) or not re.fullmatch(r"[0-9]{6}",pin) or pin!=confirmation:
        raise ValueError("Enter the same six-digit PIN twice")
    if os.path.lexists(destination):
        info=destination.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode&0o077:
            raise ValueError("Existing PIN file must be owner-only and owned by this user")
    destination.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,name=tempfile.mkstemp(prefix=".operator-pin-",dir=destination.parent)
    try:
        with os.fdopen(fd,"w") as stream:
            json.dump({"pin":pin},stream);stream.write("\n");stream.flush();os.fsync(stream.fileno())
        os.replace(name,destination)
    finally:
        if os.path.exists(name):os.unlink(name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination",type=Path,default=Path("/var/lib/ground-station/network-devices/operator-pin.json"))
    args=parser.parse_args()
    try:
        write_pin(getpass.getpass("New six-digit operator PIN: "),getpass.getpass("Repeat PIN: "),args.destination)
    except (ValueError,OSError,EOFError):
        parser.exit(1,"PIN not configured; check matching digits, file ownership and permissions.\n")
    print("PIN configured. Legacy token unchanged. No service restarted or power command sent.")

if __name__=="__main__":main()
