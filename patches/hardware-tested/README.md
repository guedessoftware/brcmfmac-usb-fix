# Hardware-tested WCC candidate v1

`0003-v1-brcmfmac-postboot.patch` is the unchanged patch used for module package
0.2.0 and srcversion `22040D130FD68DE79F7EBEC`. It initialized Wi-Fi after module
reload and after the reboot recorded in `evidence/boot-auto-20261229/`.

It has a known probe-resource leak if module pinning or kthread creation fails.
The current patch under `patches/0003-*` fixes that caller error path. Keeping
this historical copy makes the exact tested version reproducible and lets the
regression tests demonstrate that they detect the original leak.

`scripts/build-postboot-module.sh --tested` reproduces v1 / package 0.2.0.
`scripts/build-postboot-module.sh --candidate` builds v2 / package 0.2.1 in a
separate directory. Building either version does not install or load it.
