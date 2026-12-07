#!/usr/bin/env bash
# Repõe o comportamento original das teclas F do teclado HP 720.
set -euo pipefail

REGRA="/etc/udev/hwdb.d/90-hp-720-fkeys.hwdb"
ANTIGA="/etc/udev/hwdb.d/90-hp-655-fkeys.hwdb"   # nome usado numa versão anterior

if [ -f "$REGRA" ] || [ -f "$ANTIGA" ]; then
    sudo rm -f "$REGRA" "$ANTIGA"
    sudo systemd-hwdb update
    sudo udevadm trigger --subsystem-match=input --action=change
fi
echo "Inversão da tecla Fn removida."
