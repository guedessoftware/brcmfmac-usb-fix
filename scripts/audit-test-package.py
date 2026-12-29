#!/usr/bin/env python3
# SPDX-License-Identifier: ISC
"""Check the test package's destinations and kernel/module identity without installing."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RELEASE = '7.2.11-zen1-bcm43569-test1'
PKGNAME = 'linux-zen-bcm43569-test'
MODDIR = f'usr/lib/modules/{RELEASE}'
BRCM = f'{MODDIR}/kernel/drivers/net/wireless/broadcom/brcm80211/brcmfmac/brcmfmac.ko.zst'


def audit(package):
    allowed_parents = {'', 'usr', 'usr/lib', 'usr/lib/modules', 'usr/share', 'usr/share/licenses'}
    metadata = {'.PKGINFO', '.BUILDINFO', '.MTREE'}
    wanted = {'.PKGINFO', f'{MODDIR}/pkgbase', f'{MODDIR}/modules.order',
              f'{MODDIR}/vmlinuz', f'{MODDIR}/config', BRCM}
    contents = {}
    modules = set()
    total = 0
    # A streaming decoder also works on Python versions predating tarfile zstd support.
    with subprocess.Popen(['zstd', '-dc', '--', str(package)],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as decoder:
        try:
            with tarfile.open(fileobj=decoder.stdout, mode='r|') as archive:
                for member in archive:
                    path = PurePosixPath(member.name)
                    if path.is_absolute() or '..' in path.parts:
                        raise ValueError(f'Invalid archive path: {member.name}')
                    name = str(path).rstrip('/')
                    if name == '.':
                        name = ''
                    allowed = (name in metadata or name in allowed_parents and member.isdir() or
                               name == MODDIR or name.startswith(MODDIR + '/') or
                               name == f'usr/share/licenses/{PKGNAME}' or
                               name.startswith(f'usr/share/licenses/{PKGNAME}/'))
                    if not allowed:
                        raise ValueError(f'Unexpected package destination: {name}')
                    if member.uid != 0 or member.gid != 0:
                        raise ValueError(f'Non-root package ownership: {name}')
                    if not (member.isfile() or member.isdir()):
                        raise ValueError(f'Unexpected link or special file: {name}')
                    total += 1
                    if name.endswith('.ko.zst'):
                        modules.add(name)
                    if name in wanted:
                        contents[name] = archive.extractfile(member).read()
        except BaseException:
            decoder.kill()
            raise
        while decoder.stdout.read(1024 * 1024):
            pass
        error = decoder.stderr.read().decode(errors='replace')
        if decoder.wait():
            raise ValueError(f'zstd decoding failed: {error}')
    if wanted - contents.keys():
        raise ValueError(f'Missing package files: {sorted(wanted - contents.keys())}')
    info = contents['.PKGINFO'].decode()
    if f'pkgname = {PKGNAME}\n' not in info or 'pkgver = 7.2.11.zen1.test1-1\n' not in info:
        raise ValueError('Unexpected package name/version')
    if contents[f'{MODDIR}/pkgbase'].decode().strip() != PKGNAME:
        raise ValueError('Unexpected pkgbase')
    order = contents[f'{MODDIR}/modules.order'].decode().splitlines()
    expected = {f'{MODDIR}/{name}' + ('' if name.endswith('.zst') else '.zst')
                for name in order if name}
    if expected != modules:
        raise ValueError(f'Module list differs from modules.order: missing={len(expected - modules)}, extra={len(modules - expected)}')
    with tempfile.TemporaryDirectory(prefix='bcm43569-audit-') as temp:
        temp = Path(temp)
        module = temp / 'brcmfmac.ko.zst'
        image = temp / 'vmlinuz'
        module.write_bytes(contents[BRCM])
        image.write_bytes(contents[f'{MODDIR}/vmlinuz'])
        vermagic = subprocess.check_output(['modinfo', '-F', 'vermagic', str(module)], text=True).strip()
        srcversion = subprocess.check_output(['modinfo', '-F', 'srcversion', str(module)], text=True).strip()
        image_info = subprocess.check_output(['file', '-b', str(image)], text=True).strip()
        if not vermagic.startswith(RELEASE + ' ') or RELEASE not in image_info:
            raise ValueError('Kernel image and module release do not match the test release')
        if srcversion != '0D110C8324FB67CF2793832':
            raise ValueError(f'brcmfmac source version differs from the original: {srcversion}')
    digest = hashlib.sha256()
    with package.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return {'package': package.name, 'sha256': digest.hexdigest(),
            'release': RELEASE, 'package_members': total, 'modules': len(modules),
            'destinations_confined_to_test_kernel': True, 'all_files_root_owned': True,
            'brcmfmac_vermagic': vermagic, 'brcmfmac_srcversion': srcversion,
            'image': image_info, 'installation_performed': False,
            'live_wifi_validation': 'not assessed by this audit'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--out', type=Path, default=ROOT / 'evidence/test-kernel-package-audit.json')
    args = parser.parse_args()
    result = audit(args.package)
    args.out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
