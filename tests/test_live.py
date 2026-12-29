# SPDX-License-Identifier: ISC
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('check_live', ROOT / 'scripts/check-live.py')
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)


class LiveDriverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.device = self.root / 'usb2/2-3'
        self.device.mkdir(parents=True)
        (self.device / 'idVendor').write_text('0a5c\n')
        (self.device / 'idProduct').write_text('0bdc\n')
        self.net = self.root / 'class/net/wlan0'
        self.net.mkdir(parents=True)

    def bind(self, device, module):
        target = self.root / 'module' / module
        target.mkdir(parents=True, exist_ok=True)
        driver = device / 'driver'
        driver.mkdir(parents=True)
        (driver / 'module').symlink_to(target)

    def test_usb_device_parent_resolves_child_interface_driver(self):
        (self.net / 'device').symlink_to(self.device)
        self.bind(self.device / '2-3:1.0', 'brcmfmac')
        self.assertEqual(live.driver_module_for_net(self.net), 'brcmfmac')

    def test_direct_interface_parent(self):
        interface = self.device / '2-3:1.0'
        self.bind(interface, 'brcmfmac')
        (self.net / 'device').symlink_to(interface)
        self.assertEqual(live.driver_module_for_net(self.net), 'brcmfmac')

    def test_neighbouring_adapter_is_not_used(self):
        (self.net / 'device').symlink_to(self.device)
        self.bind(self.device.parent / '2-4/2-4:1.0', 'brcmfmac')
        self.assertIsNone(live.driver_module_for_net(self.net))

    def test_ambiguous_composite_device_is_not_guessed(self):
        (self.net / 'device').symlink_to(self.device)
        self.bind(self.device / '2-3:1.0', 'brcmfmac')
        self.bind(self.device / '2-3:1.1', 'another_driver')
        self.assertIsNone(live.driver_module_for_net(self.net))

    def test_unbound_or_removed_device(self):
        (self.net / 'device').symlink_to(self.device)
        self.assertIsNone(live.driver_module_for_net(self.net))
        (self.net / 'device').unlink()
        self.assertIsNone(live.driver_module_for_net(self.net))
