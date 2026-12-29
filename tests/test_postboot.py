# SPDX-License-Identifier: ISC
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PostbootTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        temp = Path(cls.temp.name)
        usb = temp / 'usb.c'
        usb.write_bytes((ROOT / 'vendor/brcmfmac-usb.c').read_bytes())
        subprocess.run(['patch', '--batch', str(usb),
                        str(ROOT / 'patches/0003-brcmfmac-bcm43569-postboot-init.patch')],
                       check=True, capture_output=True)
        patched = usb.read_text()
        begin = patched.index('static bool brcmf_usb_postboot_defer_needed(')
        end = patched.index('\n#endif', begin)
        (temp / 'postboot_helpers.h').write_text(patched[begin:end])
        cls.binary = temp / 'postboot-test'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                        '-I', str(temp), str(ROOT / 'tests/postboot_harness.c'),
                        '-o', str(cls.binary)], check=True)
        cls.patched = patched

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_case(self, case):
        subprocess.run([str(self.binary), case], check=True, timeout=5)

    def test_only_target_while_module_initializes(self): self.run_case('identity')
    def test_success_disconnect_lifetime(self): self.run_case('success')
    def test_allocation_failure_disconnect_lifetime(self): self.run_case('alloc-fail')
    def test_attach_failure_disconnect_lifetime(self): self.run_case('attach-fail')
    def test_thread_start_failure_releases_references(self): self.run_case('spawn-fail')
    def test_going_module_is_not_pinned(self): self.run_case('module-going')

    def test_only_already_running_firmware_path_defers(self):
        start = self.patched.index('if (!brcmf_usb_dlneeded(devinfo)) {')
        stop = self.patched.index('\n\tbus->chip =', start)
        branch = self.patched[start:stop]
        self.assertIn('brcmf_usb_postboot_defer_needed(devinfo->usbdev)', branch)
        self.assertIn('return brcmf_usb_defer_postboot(devinfo)', branch)
        self.assertEqual(self.patched.count('return brcmf_usb_defer_postboot(devinfo)'), 1)


if __name__ == '__main__':
    unittest.main()
