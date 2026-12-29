#!/usr/bin/env python3
# SPDX-License-Identifier: ISC
"""Read-only validation of enumeration after booting the separate test kernel."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('analyze_usb', ROOT / 'scripts/analyze-usb.py')
analyzer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyzer)


def driver_module_for_net(net):
    """Resolve USB device parents as well as directly bound interface parents."""
    device = (net / 'device').resolve()
    module = device / 'driver/module'
    if module.exists():
        return module.resolve().name
    # brcmfmac USB registers its netdev under the whole USB device; the
    # driver/module link belongs to a child USB interface instead. Only accept
    # an unambiguous module on that same device, never a neighbouring adapter.
    if (device / 'idVendor').is_file() and (device / 'idProduct').is_file():
        modules = {link.resolve().name
                   for interface in device.glob(f'{device.name}:*')
                   if (link := interface / 'driver/module').exists()}
        if len(modules) == 1:
            return modules.pop()
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'evidence' /
                        time.strftime('local-live-%Y%m%d-%H%M%S'))
    parser.add_argument('--has-brcmfmac-interface', action='store_true',
                        help='Exit 0 if any brcmfmac netdev exists; no evidence is written')
    args = parser.parse_args()
    if args.has_brcmfmac_interface:
        return 0 if any(driver_module_for_net(net) == 'brcmfmac'
                        for net in Path('/sys/class/net').iterdir()) else 1
    expected = '7.2.11-zen1-bcm43569-test1'
    if os.uname().release != expected:
        parser.exit(2, f'Run after booting {expected}; current kernel is {os.uname().release}\n')
    devices = []
    for dev in Path('/sys/bus/usb/devices').iterdir():
        try:
            if ((dev / 'idVendor').read_text().strip(),
                (dev / 'idProduct').read_text().strip()) == ('0a5c', '0bdc'):
                devices.append(dev)
        except FileNotFoundError:
            continue
    if len(devices) != 1:
        parser.exit(1, 'Need exactly one operational 0a5c:0bdc device\n')
    dev = devices[0]
    args.out.mkdir(parents=True, exist_ok=False)
    raw = (dev / 'descriptors').read_bytes()
    (args.out / 'cached.bin').write_bytes(raw)
    report = analyzer.analyze(raw)
    endpoints = [ep for interface in report['interfaces'] for ep in interface['endpoints']]
    enumeration_ok = (report['received_length'] == 57 and not report['errors'] and
                      len(endpoints) == 3 and all(ep['ss_companion'] for ep in endpoints) and
                      [(ep['address'], ep['direction'], ep['type']) for ep in endpoints] ==
                      [('0x81', 'in', 3), ('0x82', 'in', 2), ('0x02', 'out', 2)])
    interfaces = []
    for net in Path('/sys/class/net').iterdir():
        path = net / 'device'
        if not path.exists() or not path.resolve().is_relative_to(dev.resolve()):
            continue
        entry = {'name': net.name, 'operstate': (net / 'operstate').read_text().strip()}
        entry['driver_module'] = driver_module_for_net(net)
        try:
            entry['carrier'] = int((net / 'carrier').read_text())
        except OSError:
            entry['carrier'] = None
        entry['statistics'] = {key: int((net / 'statistics' / key).read_text()) for key in
                               ('tx_packets', 'rx_packets', 'tx_errors', 'rx_errors')}
        try:
            addresses = json.loads(subprocess.check_output(
                ['ip', '-j', 'address', 'show', 'dev', net.name], text=True))
            entry['has_global_ipv4'] = any(addr.get('family') == 'inet' and
                                          addr.get('scope') == 'global'
                                          for item in addresses for addr in item.get('addr_info', []))
        except (OSError, subprocess.CalledProcessError, ValueError):
            entry['has_global_ipv4'] = None
        interfaces.append(entry)
    report.update(kernel=expected, usb_port=dev.name, enumeration_ok=enumeration_ok,
                  network_interfaces=interfaces,
                  throughput_test='not executed', suspend_resume_test='not executed')
    radio_ready = any(i['driver_module'] == 'brcmfmac' for i in interfaces)
    def module_value(name, field):
        path = Path('/sys/module') / name / field
        return path.read_text().strip() if path.is_file() else None
    report['radio_initialized'] = radio_ready
    report['initialization_status'] = ('network-interface-ready' if enumeration_ok and radio_ready
                                       else 'usb-ready-driver-incomplete' if enumeration_ok
                                       else 'usb-enumeration-incomplete')
    report['driver_diagnostics'] = {
        'brcmfmac_state': module_value('brcmfmac', 'initstate'),
        'wcc_state': module_value('brcmfmac_wcc', 'initstate'),
        'loaded_srcversion': module_value('brcmfmac', 'srcversion'),
    }
    try:
        previous_errors = subprocess.check_output([
            'journalctl', '-k', '-b', '--no-pager', '-o', 'cat', '-n', '8',
            '-g', 'brcmf_fwvid_request_module|brcmf_fwvid_attach failed'], text=True,
            stderr=subprocess.DEVNULL).splitlines()
        report['driver_diagnostics']['boot_vendor_load_errors'] = [
            line for line in previous_errors if 'brcmf_' in line]
    except (OSError, subprocess.CalledProcessError):
        report['driver_diagnostics']['boot_vendor_load_errors'] = None
    (args.out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    print(f'Evidence: {args.out}')
    if enumeration_ok and not radio_ready:
        print('USB corrigido, mas o brcmfmac ainda não criou a interface Wi-Fi. Veja driver_diagnostics.')
    return 0 if enumeration_ok and radio_ready else 1


if __name__ == '__main__':
    raise SystemExit(main())
