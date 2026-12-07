#!/usr/bin/env bash
# Repõe o comportamento original das teclas F do teclado HP 655.
set -euo pipefail

REGRA="/etc/udev/hwdb.d/90-hp-655-fkeys.hwdb"

if [ -f "$REGRA" ]; then
    sudo rm -f "$REGRA"
    sudo systemd-hwdb update
    sudo udevadm trigger --subsystem-match=input --action=change
fi
echo "Inversão da tecla Fn removida."
