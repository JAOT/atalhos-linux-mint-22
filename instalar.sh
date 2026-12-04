#!/usr/bin/env bash
# Instala a Captura no Linux Mint (Cinnamon) e associa o atalho Shift+Win+S.
# Uso: ./instalar.sh            (atalho predefinido: Shift+Win+S)
#      ATALHO='<Primary><Shift>s' ./instalar.sh   (outro atalho)
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin/captura"
DESKTOP="$HOME/.local/share/applications/captura.desktop"
ATALHO="${ATALHO:-<Shift><Super>s}"

echo "==> A instalar dependências (pode pedir a palavra-passe)..."
sudo apt-get install -y \
    ffmpeg xclip libnotify-bin pulseaudio-utils \
    python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-wnck-3.0 gir1.2-xapp-1.0

echo "==> A copiar o programa para $BIN"
install -Dm755 "$DIR/captura.py" "$BIN"

echo "==> A criar a entrada no menu"
mkdir -p "$(dirname "$DESKTOP")"
cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=Captura de ecrã
Comment=Fotografar ou gravar parte do ecrã, um ecrã ou todos (Shift+Win+S)
Exec=$BIN
Icon=applets-screenshooter
Terminal=false
Categories=Utility;Graphics;AudioVideo;
Keywords=screenshot;captura;gravar;vídeo;ecrã;
EOF

echo "==> A configurar o atalho de teclado ($ATALHO)"
/usr/bin/python3 - "$BIN" "$ATALHO" <<'PYEOF'
import sys
import gi
from gi.repository import Gio

bin_path, atalho = sys.argv[1], sys.argv[2]
SCHEMA = "org.cinnamon.desktop.keybindings"
SCHEMA_CUSTOM = "org.cinnamon.desktop.keybindings.custom-keybinding"
BASE = "/org/cinnamon/desktop/keybindings/custom-keybindings/"

fonte = Gio.SettingsSchemaSource.get_default()
if fonte.lookup(SCHEMA, True) is None:
    print("   ! Não encontrei as definições do Cinnamon. Crie o atalho manualmente em")
    print(f"     Teclado > Atalhos > Atalhos personalizados, com o comando: {bin_path}")
    sys.exit(0)

def normalizar(b):
    b = b.lower().replace("<primary>", "<control>").replace("<ctrl>", "<control>")
    mods = sorted(p + ">" for p in b.split(">")[:-1])
    return "".join(mods) + b.split(">")[-1]

alvo_norm = normalizar(atalho)

# Avisar de conflitos com atalhos do sistema
for nome in ("org.cinnamon.desktop.keybindings.wm", "org.cinnamon.desktop.keybindings.media-keys"):
    if fonte.lookup(nome, True) is None:
        continue
    s = Gio.Settings.new(nome)
    for chave in s.props.settings_schema.list_keys():
        v = s.get_value(chave)
        if v.get_type_string() == "as" and any(normalizar(x) == alvo_norm for x in v.unpack()):
            print(f"   ! Aviso: o atalho já é usado por '{chave}' ({nome}).")
            print("     Altere-o em Definições do Sistema > Teclado > Atalhos.")

geral = Gio.Settings.new(SCHEMA)
lista = list(geral.get_strv("custom-list"))
escolhido = None
for k in lista:
    c = Gio.Settings.new_with_path(SCHEMA_CUSTOM, BASE + k + "/")
    if c.get_string("command") == bin_path:
        escolhido = k
        break
if escolhido is None:
    i = 0
    while f"custom{i}" in lista:
        i += 1
    escolhido = f"custom{i}"

c = Gio.Settings.new_with_path(SCHEMA_CUSTOM, BASE + escolhido + "/")
c.set_string("name", "Captura de ecrã")
c.set_string("command", bin_path)
c.set_strv("binding", [atalho])
if escolhido not in lista:
    lista.append(escolhido)
geral.set_strv("custom-list", lista)
Gio.Settings.sync()
print(f"   Atalho registado ({escolhido}).")
PYEOF

if [ "${XDG_SESSION_TYPE:-x11}" = "wayland" ]; then
    echo
    echo "AVISO: está numa sessão Wayland. A Captura precisa da sessão Cinnamon normal (X11)."
fi

echo
echo "Instalação concluída. Prima Shift+Win+S para experimentar."
