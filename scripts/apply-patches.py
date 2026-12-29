#!/usr/bin/env python3
# SPDX-License-Identifier: ISC
"""Apply the repository patches to isolated build copies, using patch itself."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    build = Path(sys.argv[1]).resolve()
    for patch, dest in [
        ('0001-usb-core-bcm43569-short-config.patch', build / 'core/config.c'),
        ('0002-brcmfmac-bcm43569-diagnostic.patch', build / 'brcm80211/brcmfmac/usb.c'),
    ]:
        subprocess.run(['patch', '--batch', '--forward', str(dest),
                        str(ROOT / 'patches' / patch)], check=True)
