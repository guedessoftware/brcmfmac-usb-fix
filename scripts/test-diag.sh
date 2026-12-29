#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
ko="$root/build/diag/brcmfmac_usb_diag.ko"
[[ $EUID -eq 0 ]] || { echo 'Run on the host with sudo.' >&2; exit 1; }
[[ $(modinfo -F vermagic "$ko") == "$(uname -r) "* ]] || {
    echo 'Wrong module kernel version' >&2; exit 1;
}
[[ ! -d /sys/module/brcmfmac_usb_diag ]] || {
    echo 'Diagnostic module is already loaded; refusing to take ownership.' >&2; exit 1;
}
found=0
for dev in /sys/bus/usb/devices/*; do
    [[ -f "$dev/idVendor" && -f "$dev/idProduct" ]] || continue
    [[ $(cat "$dev/idVendor") == 0a5c && $(cat "$dev/idProduct") == 0bdc ]] || continue
    found=1
    for intf in "$dev":*; do
        [[ ! -L "$intf/driver" ]] || {
            echo 'Target already has a bound driver; no detachment performed.' >&2; exit 1;
        }
    done
done
[[ $found -eq 1 ]] || { echo 'Operational 0a5c:0bdc is not present.' >&2; exit 1; }
since=$(date --iso-8601=seconds)
# Stock brcmfmac remains loaded. This diagnostic always leaves the interface
# unbound and never changes firmware, configuration, driver_override or files.
trap 'modprobe -r brcmfmac_usb_diag' EXIT
insmod "$ko"
journalctl -k --since "$since" --no-pager -g 'BCM43569|brcmfmac_usb_diag'
