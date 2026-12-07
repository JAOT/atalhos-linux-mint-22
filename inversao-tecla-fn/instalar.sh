#!/usr/bin/env bash
# Inverte a função da tecla Fn no teclado HP 720 (9T5A9AA): F1-F6 e F11
# passam a dar as teclas F sem Fn, e as funções multimédia com Fn.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REGRA="/etc/udev/hwdb.d/90-hp-720-fkeys.hwdb"
ANTIGA="/etc/udev/hwdb.d/90-hp-655-fkeys.hwdb"   # nome usado numa versão anterior

echo "==> A instalar a regra em $REGRA (pode pedir a palavra-passe)..."
sudo rm -f "$ANTIGA"
sudo install -Dm644 "$DIR/90-hp-720-fkeys.hwdb" "$REGRA"

echo "==> A aplicar a regra"
sudo systemd-hwdb update
sudo udevadm trigger --subsystem-match=input --action=change

echo
echo "Instalação concluída. F1-F6 e F11 dão agora as teclas F sem carregar em Fn."
