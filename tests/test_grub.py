# SPDX-License-Identifier: ISC
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('verify_grub', ROOT / 'scripts/verify-grub-default.py')
grub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grub)

MENU = '''set default="0"
menuentry 'Garuda Linux' $menuentry_id_option 'gnulinux-simple-test' {
  linux /@/boot/vmlinuz-linux-zen-bcm43569-test root=UUID=synthetic rw
  initrd /@/boot/amd-ucode.img /@/boot/initramfs-linux-zen-bcm43569-test.img
}
submenu 'Advanced options' {
  menuentry 'Garuda stock kernel' {
    linux /@/boot/vmlinuz-linux-zen root=UUID=synthetic rw
    initrd /@/boot/initramfs-linux-zen.img
  }
}
'''


class GrubPreferenceTests(unittest.TestCase):
    def verify(self, menu):
        return grub.verify(menu, 'vmlinuz-linux-zen-bcm43569-test',
                           'initramfs-linux-zen-bcm43569-test.img', 'vmlinuz-linux-zen')

    def test_btrfs_paths_and_stock_alternative(self):
        self.verify(MENU)

    def test_wrong_first_kernel_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'requested kernel'):
            self.verify(MENU.replace('linux /@/boot/vmlinuz-linux-zen-bcm43569-test',
                                     'linux /@/boot/vmlinuz-linux-zen'))

    def test_missing_matching_initrd_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'initramfs'):
            self.verify(MENU.replace('/@/boot/initramfs-linux-zen-bcm43569-test.img',
                                     '/@/boot/initramfs-linux-zen.img'))

    def test_missing_stock_alternative_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Alternative kernel'):
            self.verify(MENU.replace('linux /@/boot/vmlinuz-linux-zen root=',
                                     'linux /@/boot/vmlinuz-something-else root='))

    def test_saved_or_nonzero_default_is_rejected(self):
        for value in ('saved', '${saved_entry}', '1'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'entry 0'):
                self.verify(MENU.replace('set default="0"', f'set default="{value}"'))

    def test_first_submenu_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'direct kernel entry'):
            self.verify(MENU.replace("menuentry 'Garuda Linux'", "submenu 'Garuda Linux'", 1))
