#!/usr/bin/env bash
# Remove o Menu rápido e os respetivos atalhos.
set -euo pipefail

BIN="$HOME/.local/bin/menu-rapido"

/usr/bin/python3 - "$BIN" <<'PYEOF'
import sys
from gi.repository import Gio

bin_path = sys.argv[1]
SCHEMA = "org.cinnamon.desktop.keybindings"
if Gio.SettingsSchemaSource.get_default().lookup(SCHEMA, True) is None:
    sys.exit(0)
BASE = "/org/cinnamon/desktop/keybindings/custom-keybindings/"
geral = Gio.Settings.new(SCHEMA)
lista = list(geral.get_strv("custom-list"))
for k in list(lista):
    c = Gio.Settings.new_with_path("org.cinnamon.desktop.keybindings.custom-keybinding", BASE + k + "/")
    if c.get_string("command") in (bin_path, f"{bin_path} --executar"):
        for chave in ("name", "command", "binding"):
            c.reset(chave)
        lista.remove(k)
geral.set_strv("custom-list", lista)
Gio.Settings.sync()
PYEOF

rm -f "$BIN" "$HOME/.local/share/applications/menu-rapido.desktop" \
      "$HOME/.local/share/applications/menu-rapido-executar.desktop"
echo "Menu rápido removido."
