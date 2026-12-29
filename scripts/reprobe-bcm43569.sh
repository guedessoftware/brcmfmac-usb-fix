#!/usr/bin/env bash
# SPDX-License-Identifier: ISC
# Retry only the unbound operational adapter after its WCC plugin is live.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
[[ $EUID -eq 0 ]] || { echo 'Execute no terminal: sudo bash scripts/reprobe-bcm43569.sh' >&2; exit 1; }
[[ $(uname -r) == 7.2.11-zen1-bcm43569-test1 ]] || {
    echo 'Este teste requer o kernel separado bcm43569-test1.' >&2; exit 1;
}
device=/sys/bus/usb/devices/2-3
interface=/sys/bus/usb/devices/2-3:1.0
[[ -d "$interface" && $(cat "$device/idVendor") == 0a5c &&
   $(cat "$device/idProduct") == 0bdc && $(cat "$device/bcdDevice") == 0001 ]] || {
    echo 'O adaptador esperado 0a5c:0bdc rev 0001 não está em 2-3.' >&2; exit 1;
}
if [[ -L "$interface/driver" ]]; then
    [[ $(basename "$(readlink -f "$interface/driver")") == brcmfmac ]] || {
        echo 'Outra interface de driver está associada; operação interrompida.' >&2; exit 1;
    }
else
    [[ -f /sys/module/brcmfmac/initstate &&
       $(cat /sys/module/brcmfmac/initstate) == live ]] || {
        echo 'O brcmfmac ainda não terminou a inicialização.' >&2; exit 1;
    }
    modprobe brcmfmac_wcc
    [[ $(cat /sys/module/brcmfmac_wcc/initstate) == live ]]
    printf '%s' '2-3:1.0' > /sys/bus/usb/drivers/brcmfmac/bind
fi
python3 "$root/scripts/check-live.py"
