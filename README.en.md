# Broadcom BCM43569 USB investigation and experimental fixes

[![Offline tests](https://github.com/guedessoftware/brcmfmac-usb-fix/actions/workflows/tests.yml/badge.svg)](https://github.com/guedessoftware/brcmfmac-usb-fix/actions/workflows/tests.yml)

Hardware-tested investigation of a BCM43569/2 USB Wi-Fi adapter on Garuda
Linux. The original kernel was `7.2.11-zen1-1-zen`; the isolated test kernel is
`7.2.11-zen1-bcm43569-test1`. [Documentação em português](README.md).

**Status for the recorded v1 module:** USB enumeration, module reload, automatic initialization after one
reboot, NetworkManager connection, IPv4 and TX/RX traffic have been observed on
one adapter. This is an experimental project with known review items, not an
upstream-approved patch series or a generally validated replacement kernel.

## Two separate problems

| Component | Observed problem | Local candidate |
|---|---|---|
| USB core, `drivers/usb/core/config.c` | Runtime device advertises configuration length 39, but its complete SuperSpeed configuration has 57 bytes; the ordinary read misses Bulk OUT | Request 57 bytes only for the captured device identity, revision, speed and exact header |
| brcmfmac, `drivers/net/wireless/broadcom/brcm80211/brcmfmac/usb.c` | Warm-runtime attach may synchronously request WCC while the parent module is still initializing | Defer this narrow runtime path to an ordinary kthread with module/device references |

The adapter changes from bootloader ID `0a5c:bd27` to runtime ID `0a5c:0bdc`,
revision `0001`. The complete configuration contains interrupt IN `0x81`,
Bulk IN `0x82` and Bulk OUT `0x02`, all with SuperSpeed companions.
Real EP0 reads requesting 57 and 255 bytes returned the same 57-byte response.
The project does not fabricate descriptors or redistribute firmware.

Patch 0001 contains the USB correction. Patch 0002 is optional diagnostic text
and does not fix enumeration. Patch 0003 is the WCC initialization candidate.
The USB core is built-in on this host, so patch 0001 required a separate test
kernel; the WCC change was built as an isolated brcmfmac module override.

## Evidence and tests

- `evidence/ep0-20261228-145916/`: original read-only EP0 capture.
- `evidence/boot-test1-20261229/`: successful USB enumeration and original WCC failure.
- `evidence/live-wifi-20261229/`: connection after corrected module reload.
- `evidence/boot-auto-20261229/`: automatic initialization after reboot; firmware
  initialized about 4.15 seconds after boot and NetworkManager connected.
- `evidence/upstream-review-20261229.json`: source-only comparison with mainline
  commit `ec4bfec84a86f7dc056c3d44d7bf27e394e2c2d7`; both patches apply without fuzz.

Run the offline suite with Python 3.9+, a C compiler, make and patch:

```sh
make test
```

The 47 tests compile helpers extracted from the actual applied patches and
exercise real descriptor captures, scoping, truncated/malformed responses,
thread reference lifetime, sysfs driver attribution and generated GRUB menus.
Offline tests are not a substitute for hardware regression testing.

## Open review items

The v2 WCC candidate now routes deferred-start failure through the caller's
existing cleanup path. A compiled harness of the actual probe callback checks
bus/USB cleanup and detects the historical v1 leak. The separate 0.2.1 module
build passed; its hardware validation remains pending. The installed 0.2.0
module and its reboot evidence remain unchanged. See [WCC-V2.md](docs/WCC-V2.md).
Disconnect/unload concurrency, shared runtime-ID scoping and the final upstream
design still require review. The previous hardware-tested patch is archived
under `patches/hardware-tested/`; use `build-postboot-module.sh --candidate`
to build v2 separately, or `--tested` to reproduce v1.

Cold boot with adapter power loss, repeated reboot, suspend/resume, sustained
throughput, USB 2, other adapters and built-in brcmfmac have not all been tested.
Firmware messages about absent optional clm_blob/txcap_blob and the external
module taint are retained in the boot evidence. Available channels and other
wireless features have not been comprehensively validated.

## Contributing and upstream

See [CONTRIBUTING.md](CONTRIBUTING.md), the local RFC drafts under
`docs/upstream/` and the [upstream assessment](docs/UPSTREAM.md).
No patches or reports have been sent to the kernel mailing lists yet.
USB and wireless maintainers review their respective changes separately.

Local cover letter and two RFC patch drafts are in `docs/upstream/rfc-v2/`,
with author placeholders and no DCO sign-off. They have not been sent.

The build/install scripts target this exact Garuda test setup. They do not
provide a portable DKMS fix for arbitrary kernels. Full kernels, compiled
modules, downloaded sources and private local captures are excluded from Git.
See [validation and rollback](docs/POSTBOOT.md) and
[GRUB preference and reversal](docs/BOOT-DEFAULT.md) before installing anything.

Original per-file licenses are preserved: GPL-2.0-only for USB core, ISC for
brcmfmac and newly written project tools. See [LICENSE.md](LICENSE.md).
