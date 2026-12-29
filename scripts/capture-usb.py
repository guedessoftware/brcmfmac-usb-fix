#!/usr/bin/env python3
# SPDX-License-Identifier: ISC
"""Capture cached descriptors and optional read-only EP0 GET_DESCRIPTOR replies."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import sys
import time


class Control(ctypes.Structure):
    _fields_ = [('request_type', ctypes.c_uint8), ('request', ctypes.c_uint8),
                ('value', ctypes.c_uint16), ('index', ctypes.c_uint16),
                ('length', ctypes.c_uint16), ('timeout', ctypes.c_uint),
                ('data', ctypes.c_void_p)]


def get_descriptor(fd, dtype, length):
    buf = ctypes.create_string_buffer(length)
    ctrl = Control(0x80, 6, dtype << 8, 0, length, 3000,
                   ctypes.cast(buf, ctypes.c_void_p))
    request = (3 << 30) | (ctypes.sizeof(Control) << 16) | (ord('U') << 8)
    libc = ctypes.CDLL(None, use_errno=True)
    libc.ioctl.argtypes = (ctypes.c_int, ctypes.c_ulong, ctypes.c_void_p)
    libc.ioctl.restype = ctypes.c_int
    ret = libc.ioctl(fd, request, ctypes.byref(ctrl))
    if ret < 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))
    if ret > length:
        raise RuntimeError('USBDEVFS returned more bytes than requested')
    return buf.raw[:ret]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', help='sysfs port name, for example 2-3')
    parser.add_argument('--control', action='store_true',
                        help='also read EP0 on the host (usually requires sudo)')
    parser.add_argument('--out', type=Path, default=Path('evidence') /
                        time.strftime('local-%Y%m%d-%H%M%S'))
    args = parser.parse_args()
    base = Path('/sys/bus/usb/devices')
    candidates = []
    for dev in base.iterdir():
        if args.device and dev.name != args.device:
            continue
        if not re.fullmatch(r'\d+-\d+(?:\.\d+)*', dev.name):
            continue
        try:
            if ((dev / 'idVendor').read_text().strip(),
                (dev / 'idProduct').read_text().strip()) == ('0a5c', '0bdc'):
                candidates.append(dev)
        except FileNotFoundError:
            continue
    if len(candidates) != 1:
        parser.error('Need exactly one operational 0a5c:0bdc; use --device to select it')
    dev = candidates[0]
    args.out.mkdir(parents=True, exist_ok=False)
    cached = (dev / 'descriptors').read_bytes()
    (args.out / 'cached.bin').write_bytes(cached)
    (args.out / 'cached.hex').write_text(cached.hex(' ') + '\n')
    metadata = {'kernel': os.uname().release, 'sysfs_device': dev.name,
                'cached_bytes': len(cached), 'control_reads': []}
    for field in ('idVendor', 'idProduct', 'bcdDevice', 'speed', 'busnum', 'devnum'):
        metadata[field] = (dev / field).read_text().strip()
    try:
        if args.control:
            node = f"/dev/bus/usb/{int(metadata['busnum']):03d}/{int(metadata['devnum']):03d}"
            fd = os.open(node, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
            try:
                identity = get_descriptor(fd, 1, 18)
                if len(identity) != 18 or identity[8:12] != bytes.fromhex('5c0adc0b'):
                    raise RuntimeError('Device changed identity; refusing further reads')
                for length in (9, 39, 57, 255):
                    reply = get_descriptor(fd, 2, length)
                    (args.out / f'config-{length}.bin').write_bytes(reply)
                    (args.out / f'config-{length}.hex').write_text(reply.hex(' ') + '\n')
                    metadata['control_reads'].append({'requested': length,
                                                       'returned': len(reply)})
            finally:
                os.close(fd)
    except (OSError, RuntimeError) as error:
        metadata['error'] = str(error)
        print(f'Control capture failed: {error}', file=sys.stderr)
        return 1
    finally:
        (args.out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
        print(args.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
