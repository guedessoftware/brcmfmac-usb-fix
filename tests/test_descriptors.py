# SPDX-License-Identifier: ISC
import ctypes
import importlib.util
from pathlib import Path
import random
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('analyzer', ROOT / 'scripts/analyze-usb.py')
analyzer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyzer)
CACHED = bytes.fromhex((ROOT / 'tests/fixtures/0a5c-0bdc-super-cached.hex').read_text())
EP0 = bytes.fromhex((ROOT / 'tests/fixtures/0a5c-0bdc-super-ep0.hex').read_text())


def synthetic_full():
    # SYNTHETIC: endpoint 0x03 is deliberately different from captured TX 0x02.
    # Used only to test the validator. Never provided to a real USB device.
    return CACHED[18:] + bytes.fromhex('06 30 00 00 00 00 07 05 03 02 00 04 00 06 30 00 00 00 00')


class DescriptorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        temp = Path(cls.temp.name)
        config = temp / 'config.c'
        config.write_bytes((ROOT / 'vendor/usb-core-config.c').read_bytes())
        subprocess.run(['patch', '--batch', str(config), str(ROOT / 'patches/0001-usb-core-bcm43569-short-config.patch')],
                       check=True, capture_output=True)
        patched = config.read_text()
        helper = re.search(r'static unsigned int usb_bcm43569_config_length\(.*?\n\}',
                           patched, re.S).group()
        # Compile the ACTUAL helper from the applied kernel patch, and the
        # ACTUAL response validator used by the diagnostic module.
        source = r'''
#include <stdint.h>
#include <string.h>
#define USB_DT_CONFIG 2
#define USB_DT_CONFIG_SIZE 9
#define USB_SPEED_SUPER 5
#define le16_to_cpu(x) (x)
struct usb_device_descriptor { uint16_t idVendor, idProduct, bcdDevice; unsigned char bNumConfigurations; };
struct usb_device { struct usb_device_descriptor descriptor; unsigned int speed; };
struct __attribute__((packed)) usb_config_descriptor {
    unsigned char bLength, bDescriptorType; uint16_t wTotalLength;
    unsigned char bNumInterfaces, bConfigurationValue, iConfiguration, bmAttributes, bMaxPower;
};
''' + helper + r'''
#include "bcm43569_desc.h"
unsigned int read_length(unsigned int vendor, unsigned int product,
    unsigned int rev, unsigned int speed, unsigned int ncfg, unsigned int cfgno,
    int received, unsigned int length, const unsigned char *header) {
    struct usb_device dev = {{vendor, product, rev, ncfg}, speed};
    return usb_bcm43569_config_length(&dev, cfgno,
        (const struct usb_config_descriptor *)header, received, length);
}
int complete(const unsigned char *data, unsigned int length) {
    return bcm43569_complete_response(data, length);
}
'''
        (temp / 'harness.c').write_text(source)
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-fPIC', '-shared',
                        '-I', str(ROOT / 'module'), str(temp / 'harness.c'), '-o', str(temp / 'harness.so')], check=True)
        cls.lib = ctypes.CDLL(str(temp / 'harness.so'))
        cls.lib.read_length.argtypes = [ctypes.c_uint] * 6 + [ctypes.c_int, ctypes.c_uint, ctypes.c_char_p]
        cls.lib.read_length.restype = ctypes.c_uint
        cls.lib.complete.argtypes = [ctypes.c_char_p, ctypes.c_uint]
        cls.lib.complete.restype = ctypes.c_int

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def request(self, **overrides):
        fields = dict(vendor=0x0a5c, product=0x0bdc, rev=1, speed=5,
                      ncfg=1, cfgno=0, received=9, length=39, header=CACHED[18:27])
        fields.update(overrides)
        return self.lib.read_length(*fields.values())

    def test_real_capture_is_truncated(self):
        report = analyzer.analyze(CACHED)
        self.assertEqual((report['advertised_length'], report['received_length']), (39, 38))

    def test_real_endpoints(self):
        report = analyzer.analyze(CACHED)
        self.assertFalse(report['has_bulk_out'])
        intf = report['interfaces'][0]
        self.assertEqual(intf['announced_endpoints'], 3)
        self.assertEqual([ep['address'] for ep in intf['endpoints']], ['0x81', '0x82'])
        self.assertFalse(intf['endpoints'][1]['ss_companion'])

    def test_observed_identity_requests_57(self):
        self.assertEqual(self.request(), 57)

    def test_other_devices_untouched(self):
        for field, values in dict(vendor=[0, 0x04b4, 0xffff], product=[0xbd27, 0x1234],
                                  rev=[0, 2, 0xffff], speed=[0, 1, 2, 3, 4, 6],
                                  ncfg=[0, 2], cfgno=[1, 2]).items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertEqual(self.request(**{field: value}), 39)

    def test_header_mutations_untouched(self):
        for offset in range(9):
            mutated = bytearray(CACHED[18:27])
            mutated[offset] ^= 1
            self.assertEqual(self.request(header=bytes(mutated)), 39)

    def test_short_header_guard(self):
        for received in range(-2, 9):
            self.assertEqual(self.request(received=received, header=b''), 39)

    def test_other_lengths_untouched(self):
        for length in [9, 38, 40, 57, 255, 65535]:
            self.assertEqual(self.request(length=length), length)

    def test_complete_synthetic_response(self):
        full = synthetic_full()
        self.assertEqual(len(full), 57)
        self.assertEqual(self.lib.complete(full, len(full)), 1)
        self.assertTrue(analyzer.analyze(full)['has_bulk_out'])

    def test_complete_real_ep0_response(self):
        self.assertEqual(len(EP0), 57)
        self.assertEqual(int.from_bytes(EP0[2:4], 'little'), 39)
        self.assertEqual(self.lib.complete(EP0, len(EP0)), 1)
        report = analyzer.analyze(EP0)
        self.assertEqual(report['errors'], [])
        self.assertEqual([ep['address'] for ep in report['interfaces'][0]['endpoints']],
                         ['0x81', '0x82', '0x02'])
        self.assertTrue(all(ep['ss_companion'] for ep in report['interfaces'][0]['endpoints']))

    def test_real_control_read_consistency(self):
        import json
        capture = ROOT / 'evidence/ep0-20261228-145916'
        metadata = json.loads((capture / 'metadata.json').read_text())
        self.assertEqual([(read['requested'], read['returned']) for read in metadata['control_reads']],
                         [(9, 9), (39, 39), (57, 57), (255, 57)])
        self.assertEqual((capture / 'config-57.bin').read_bytes(), EP0)
        self.assertEqual((capture / 'config-255.bin').read_bytes(), EP0)
        self.assertEqual((capture / 'config-39.bin').read_bytes(), EP0[:39])
        self.assertEqual((capture / 'config-9.bin').read_bytes(), EP0[:9])
        self.assertEqual(CACHED, (capture / 'cached.bin').read_bytes())

    def test_real_capture_removes_one_incomplete_companion_byte(self):
        self.assertEqual(EP0[38], 6)
        self.assertEqual(EP0[:38], CACHED[18:])
        self.assertEqual(self.lib.complete(EP0[:39], 39), 0)
        self.assertEqual(self.lib.complete(EP0[:self.request()], self.request()), 1)

    def test_every_real_prefix_rejected_until_complete(self):
        for size in range(57):
            self.assertEqual(self.lib.complete(EP0[:size], size), 0)

    def test_all_truncated_responses_rejected(self):
        full = synthetic_full()
        for size in range(57):
            self.assertEqual(self.lib.complete(full[:size], size), 0)
        self.assertEqual(self.lib.complete(full + b'\0', 58), 0)

    def test_prefix_mutations_rejected(self):
        for offset in range(39):
            full = bytearray(synthetic_full())
            full[offset] ^= 1
            self.assertEqual(self.lib.complete(bytes(full), len(full)), 0)

    def test_do_not_guess_tx_address(self):
        for addr in range(1, 16):
            full = bytearray(synthetic_full())
            full[46] = addr
            self.assertEqual(self.lib.complete(bytes(full), len(full)), 1)

    def test_malformed_tail_rejected(self):
        for offset, value in [(39, 0), (40, 16), (41, 17), (42, 17),
                              (44, 0), (45, 0), (46, 0), (46, 0x82),
                              (46, 0x13), (47, 1), (48, 64), (51, 0), (52, 0)]:
            full = bytearray(synthetic_full())
            full[offset] = value
            self.assertEqual(self.lib.complete(bytes(full), len(full)), 0)

    def test_deterministic_malformed_input(self):
        rng = random.Random(43569)
        for _ in range(2000):
            data = rng.randbytes(rng.randrange(0, 128))
            self.assertEqual(self.lib.complete(data, len(data)), 0)

    def test_parser_malformed_lengths(self):
        header = CACHED[18:27]
        for tail in [b'\0\x05', b'\x07\x05\x01', b'\x01\x04', b'\x09']:
            self.assertTrue(analyzer.analyze(header + tail)['errors'])


if __name__ == '__main__':
    unittest.main()
