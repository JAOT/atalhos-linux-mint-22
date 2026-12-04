#!/usr/bin/env bash
# Remove a Captura e o respetivo atalho (as capturas já feitas não são apagadas).
set -euo pipefail

BIN="$HOME/.local/bin/captura"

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
    if c.get_string("command") == bin_path:
        for chave in ("name", "command", "binding"):
            c.reset(chave)
        lista.remove(k)
geral.set_strv("custom-list", lista)
Gio.Settings.sync()
PYEOF

rm -f "$BIN" "$HOME/.local/share/applications/captura.desktop"
rm -rf "$HOME/.cache/captura"
echo "Captura removida. (A configuração em ~/.config/captura foi mantida.)"
