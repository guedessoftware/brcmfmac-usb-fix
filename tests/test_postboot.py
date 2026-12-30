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


class ProbeCleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        temp = Path(cls.temp.name)
        cls.binaries = {}
        patches = {
            'v2': ROOT / 'patches/0003-brcmfmac-bcm43569-postboot-init.patch',
            'v1': ROOT / 'patches/hardware-tested/0003-v1-brcmfmac-postboot.patch',
        }
        for version, patch in patches.items():
            folder = temp / version
            folder.mkdir()
            usb = folder / 'usb.c'
            usb.write_bytes((ROOT / 'vendor/brcmfmac-usb.c').read_bytes())
            subprocess.run(['patch', '--batch', str(usb), str(patch)],
                           check=True, capture_output=True)
            source = usb.read_text()
            start = source.index('#if IS_MODULE(CONFIG_BRCMFMAC)\nstatic bool brcmf_usb_postboot_defer_needed')
            end = source.index('\n}\n', source.index('static int brcmf_usb_probe_cb(', start)) + 3
            (folder / 'postboot_probe.h').write_text(source[start:end])
            for config in ([1, 0] if version == 'v2' else [1]):
                binary = folder / f'probe-module-{config}'
                subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                                f'-DTEST_MODULE={config}', '-I', str(folder),
                                str(ROOT / 'tests/postboot_probe_harness.c'), '-o', str(binary)],
                               check=True)
                cls.binaries[(version, config)] = binary

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_case(self, case, module=1):
        subprocess.run([str(self.binaries[('v2', module)]), case], check=True, timeout=5)

    def test_thread_creation_failure_cleans_caller_resources(self): self.run_case('spawn-fail')
    def test_module_pin_failure_cleans_caller_resources(self): self.run_case('pin-fail')
    def test_deferred_success_retains_resources_until_worker_finishes(self): self.run_case('defer-success')
    def test_live_module_stays_synchronous(self): self.run_case('live-sync')
    def test_other_device_stays_synchronous(self): self.run_case('other-sync')
    def test_download_path_stays_asynchronous(self): self.run_case('cold')
    def test_download_request_error_uses_cleanup(self): self.run_case('cold-fail')
    def test_synchronous_alloc_error_uses_cleanup(self): self.run_case('sync-alloc-fail')
    def test_synchronous_attach_error_uses_cleanup(self): self.run_case('sync-attach-fail')
    def test_builtin_warm_path_stays_synchronous(self): self.run_case('builtin-sync', module=0)
    def test_builtin_download_path_stays_asynchronous(self): self.run_case('cold', module=0)

    def test_original_v1_caller_leak_is_detected(self):
        for case in ('spawn-fail', 'pin-fail'):
            with self.subTest(case=case):
                result = subprocess.run([str(self.binaries[('v1', 1)]), case],
                                        capture_output=True, text=True, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('usb_resources == 0 && bus_resources == 0', result.stderr)


if __name__ == '__main__':
    unittest.main()
