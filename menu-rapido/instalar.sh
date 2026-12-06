#!/usr/bin/env bash
# Instala o Menu rápido no Linux Mint (Cinnamon) e associa os atalhos
# Win+X (menu) e Win+R (Executar).
# Outros atalhos: ATALHO_MENU='<Primary><Alt>x' ATALHO_EXECUTAR='' ./instalar.sh
#   (um atalho vazio não é registado)
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin/menu-rapido"
ATALHO_MENU="${ATALHO_MENU-<Super>x}"
ATALHO_EXECUTAR="${ATALHO_EXECUTAR-<Super>r}"

echo "==> A instalar dependências (pode pedir a palavra-passe)..."
sudo apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-wnck-3.0

echo "==> A copiar o programa para $BIN"
install -Dm755 "$DIR/menu-rapido.py" "$BIN"

echo "==> A criar as entradas no menu"
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/menu-rapido.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Menu rápido
Comment=Menu de acesso rápido ao estilo Win+X
Exec=$BIN
Icon=start-here
Terminal=false
NoDisplay=true
Categories=Utility;
EOF
cat > "$HOME/.local/share/applications/menu-rapido-executar.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Executar
Comment=Abrir um programa, pasta, documento ou endereço (Win+R)
Exec=$BIN --executar
Icon=system-run
Terminal=false
Categories=Utility;
EOF

echo "==> A configurar os atalhos de teclado"
/usr/bin/python3 - "$BIN" "$ATALHO_MENU" "$ATALHO_EXECUTAR" <<'PYEOF'
import sys
from gi.repository import Gio

bin_path, atalho_menu, atalho_executar = sys.argv[1], sys.argv[2], sys.argv[3]
SCHEMA = "org.cinnamon.desktop.keybindings"
SCHEMA_CUSTOM = "org.cinnamon.desktop.keybindings.custom-keybinding"
BASE = "/org/cinnamon/desktop/keybindings/custom-keybindings/"

fonte = Gio.SettingsSchemaSource.get_default()
if fonte.lookup(SCHEMA, True) is None:
    print("   ! Não encontrei as definições do Cinnamon. Crie os atalhos manualmente em")
    print("     Teclado > Atalhos > Atalhos personalizados:")
    print(f"       {bin_path}              (Win+X)")
    print(f"       {bin_path} --executar   (Win+R)")
    sys.exit(0)

def normalizar(b):
    b = b.lower().replace("<primary>", "<control>").replace("<ctrl>", "<control>")
    partes = b.split(">")
    return "".join(sorted(p + ">" for p in partes[:-1])) + partes[-1]

def avisar_conflitos(atalho):
    alvo = normalizar(atalho)
    for nome in ("org.cinnamon.desktop.keybindings.wm", "org.cinnamon.desktop.keybindings.media-keys"):
        if fonte.lookup(nome, True) is None:
            continue
        s = Gio.Settings.new(nome)
        for chave in s.props.settings_schema.list_keys():
            v = s.get_value(chave)
            if v.get_type_string() == "as" and any(normalizar(x) == alvo for x in v.unpack()):
                print(f"   ! Aviso: {atalho} já é usado por '{chave}' ({nome}).")

geral = Gio.Settings.new(SCHEMA)
lista = list(geral.get_strv("custom-list"))

def registar(nome, comando, atalho):
    escolhido = None
    for k in lista:
        c = Gio.Settings.new_with_path(SCHEMA_CUSTOM, BASE + k + "/")
        if c.get_string("command") == comando:
            escolhido = k
            break
    if not atalho:
        return
    avisar_conflitos(atalho)
    if escolhido is None:
        i = 0
        while f"custom{i}" in lista:
            i += 1
        escolhido = f"custom{i}"
        lista.append(escolhido)
    c = Gio.Settings.new_with_path(SCHEMA_CUSTOM, BASE + escolhido + "/")
    c.set_string("name", nome)
    c.set_string("command", comando)
    c.set_strv("binding", [atalho])
    print(f"   {nome}: {atalho} ({escolhido})")

registar("Menu rápido (Win+X)", bin_path, atalho_menu)
registar("Executar (Win+R)", f"{bin_path} --executar", atalho_executar)
geral.set_strv("custom-list", lista)
Gio.Settings.sync()
PYEOF

echo
echo "Instalação concluída. Prima Win+X para abrir o menu ou Win+R para Executar."
echo "Se os atalhos não responderem logo, recarregue o Cinnamon com Ctrl+Alt+Esc."
