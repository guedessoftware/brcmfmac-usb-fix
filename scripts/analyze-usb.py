#!/usr/bin/env python3
# SPDX-License-Identifier: ISC
"""Explain cached or raw configuration descriptors without inventing endpoints."""
import argparse
import json
from pathlib import Path


def analyze(data):
    if len(data) >= 18 and data[:2] == b'\x12\x01':
        data = data[18:]
    if len(data) < 9 or data[:2] != b'\x09\x02':
        raise ValueError('Missing complete configuration header')
    report = {'advertised_length': int.from_bytes(data[2:4], 'little'),
              'received_length': len(data), 'interfaces': [], 'errors': []}
    interface = None
    previous_ep = None
    off = 9
    while off < len(data):
        if off + 2 > len(data) or data[off] < 2 or off + data[off] > len(data):
            report['errors'].append(f'Truncated or invalid descriptor at {off}')
            break
        desc = data[off:off + data[off]]
        dtype = desc[1]
        if dtype == 4:
            if len(desc) < 9:
                report['errors'].append(f'Short interface at {off}')
                break
            interface = {'number': desc[2], 'alt': desc[3], 'announced_endpoints': desc[4],
                         'endpoints': []}
            report['interfaces'].append(interface)
            previous_ep = None
        elif dtype == 5:
            if len(desc) < 7 or interface is None:
                report['errors'].append(f'Invalid endpoint at {off}')
                break
            previous_ep = {'address': f'0x{desc[2]:02x}', 'type': desc[3] & 3,
                           'direction': 'in' if desc[2] & 0x80 else 'out',
                           'max_packet': int.from_bytes(desc[4:6], 'little'),
                           'ss_companion': False}
            interface['endpoints'].append(previous_ep)
        elif dtype == 0x30:
            if len(desc) != 6 or previous_ep is None:
                report['errors'].append(f'Invalid companion at {off}')
                break
            previous_ep['ss_companion'] = True
            previous_ep = None
        else:
            previous_ep = None
        off += len(desc)
    for interface in report['interfaces']:
        if len(interface['endpoints']) != interface['announced_endpoints']:
            report['errors'].append('Endpoint count differs from bNumEndpoints')
    report['has_bulk_out'] = any(ep['type'] == 2 and ep['direction'] == 'out'
                                 for intf in report['interfaces'] for ep in intf['endpoints'])
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    args = parser.parse_args()
    data = args.file.read_bytes()
    if args.file.suffix == '.hex':
        data = bytes.fromhex(data.decode())
    print(json.dumps(analyze(data), indent=2))
