#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Menu rápido — menu de acesso rápido ao estilo do Win+X do Windows,
para Linux Mint (Cinnamon, X11).

Uso:
  menu-rapido            abre o menu (se já estiver aberto, fecha-o)
  menu-rapido --executar abre só a janela «Executar»
  menu-rapido --help     mostra esta ajuda

Teclado: setas para navegar, Enter para abrir, a letra sublinhada abre
diretamente a entrada, Esc fecha (ou volta atrás no submenu).
"""

import fcntl
import os
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path

RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/menu-rapido-{os.getuid()}")
PID_FILE = RUNTIME_DIR / "menu-rapido.pid"
LOCK_FILE = RUNTIME_DIR / "menu-rapido.lock"
DEVNULL = subprocess.DEVNULL


# --------------------------------------------------------------------------
# Utilitários
# --------------------------------------------------------------------------

def existe(programa):
    return shutil.which(programa) is not None


def lancar(cmd, shell=False):
    try:
        subprocess.Popen(cmd, shell=shell, stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL,
                         start_new_session=True)
        return True
    except OSError:
        return False


def primeiro(*opcoes):
    """Devolve o primeiro comando cujo programa está instalado (ou None)."""
    for cmd in opcoes:
        if cmd and existe(cmd[0]):
            return cmd
    return None


def no_terminal(*args):
    """Comando para correr args num terminal (ou só abrir um terminal)."""
    if existe("gnome-terminal"):
        return ["gnome-terminal"] + (["--"] + list(args) if args else [])
    for t in ("x-terminal-emulator", "mate-terminal", "xfce4-terminal", "konsole", "xterm"):
        if existe(t):
            return [t] + (["-e", " ".join(shlex.quote(a) for a in args)] if args else [])
    return None


def fechar_instancia_aberta():
    """Se o menu já estiver aberto, fecha-o (Win+X outra vez). Devolve True nesse caso."""
    try:
        pid = int(PID_FILE.read_text().strip())
        if b"menu-rapido" not in Path(f"/proc/{pid}/cmdline").read_bytes():
            raise ProcessLookupError
        os.kill(pid, signal.SIGUSR1)
        return True
    except (OSError, ValueError):
        return False


_bloqueio = None


def obter_bloqueio():
    global _bloqueio
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return False
    _bloqueio = fd
    PID_FILE.write_text(str(os.getpid()))
    return True


def libertar():
    try:
        PID_FILE.unlink()
    except OSError:
        pass


# --------------------------------------------------------------------------
# Entradas do menu
# --------------------------------------------------------------------------
# Cada entrada: (rótulo com _ antes da letra de atalho, ícone, ação, dica)
# A ação é uma lista (comando), "executar", "desktop" ou "energia" (submenu).
# Entradas cujo programa não está instalado não aparecem. None = separador.

def entradas_principais():
    return [
        ("_Aplicações instaladas", "view-app-grid-symbolic",
         primeiro(["mintinstall"], ["gnome-software"]), "Gestor de Software"),
        ("Opções de _energia", "battery-good-symbolic",
         primeiro(["cinnamon-settings", "power"]), "Definições de energia"),
        ("Registos do si_stema", "document-open-recent-symbolic",
         primeiro(["gnome-logs"]) or no_terminal("journalctl", "-b", "-e"),
         "Equivalente ao Visualizador de Eventos"),
        ("_Informação do sistema", "computer-symbolic",
         primeiro(["cinnamon-settings", "info"]), "Hardware e versão do sistema"),
        ("Gestor de _controladores", "application-x-addon-symbolic",
         primeiro(["mintdrivers"]), "Equivalente ao Gestor de Dispositivos"),
        ("_Ligações de rede", "network-wired-symbolic",
         primeiro(["cinnamon-settings", "network"], ["nm-connection-editor"]), "Definições de rede"),
        ("_Gestão de discos", "drive-harddisk-symbolic",
         primeiro(["gnome-disks"]), "Discos, partições e formatação"),
        None,
        ("Ter_minal", "utilities-terminal-symbolic", no_terminal(), "Abrir um terminal"),
        ("Terminal (A_dministrador)", "security-high-symbolic",
         no_terminal("sudo", "-i"), "Terminal com permissões de administrador (pede a palavra-passe)"),
        None,
        ("Gestor de _tarefas", "view-list-symbolic",
         primeiro(["gnome-system-monitor"], ["mate-system-monitor"], ["xfce4-taskmanager"]),
         "Monitor do Sistema: processos e recursos"),
        ("Defi_nições", "emblem-system-symbolic",
         primeiro(["cinnamon-settings"]), "Definições do Sistema"),
        ("Gestor de _ficheiros", "folder-symbolic",
         primeiro(["nemo", str(Path.home())], ["xdg-open", str(Path.home())]), "Abrir a pasta pessoal"),
        ("Executa_r", "system-run-symbolic", "executar", "Abrir um programa, pasta, documento ou endereço"),
        None,
        ("Encerrar o_u terminar sessão", "system-shutdown-symbolic", "energia", None),
        ("Ambiente de trabal_ho", "user-desktop-symbolic", "desktop", "Mostrar o ambiente de trabalho"),
    ]


def pedir_ao_gestor_de_sessao(metodo, alternativa):
    """Pede ao gestor de sessão do Cinnamon para reiniciar/encerrar sem mostrar
    o diálogo de confirmação (métodos RequestReboot / RequestShutdown). As
    aplicações são fechadas de forma ordenada, como depois do diálogo. Se o
    gestor de sessão não responder, usa o systemctl."""
    chamada = ("gdbus call --session --dest org.gnome.SessionManager "
               "--object-path /org/gnome/SessionManager "
               f"--method org.gnome.SessionManager.{metodo}")
    return ["sh", "-c", f"{chamada} >/dev/null 2>&1 || systemctl {alternativa}"]


def entradas_energia():
    return [
        ("_Bloquear o ecrã", "system-lock-screen-symbolic",
         primeiro(["cinnamon-screensaver-command", "--lock"], ["xdg-screensaver", "lock"]), None),
        ("_Terminar sessão", "system-log-out-symbolic",
         primeiro(["cinnamon-session-quit", "--logout", "--no-prompt"]), None),
        ("_Suspender", "weather-clear-night-symbolic", primeiro(["systemctl", "suspend"]), None),
        ("_Reiniciar", "system-reboot-symbolic", pedir_ao_gestor_de_sessao("RequestReboot", "reboot"), None),
        ("_Encerrar", "system-shutdown-symbolic", pedir_ao_gestor_de_sessao("RequestShutdown", "poweroff"), None),
    ]


def filtrar(entradas):
    """Remove entradas sem programa e separadores repetidos/nas pontas."""
    res = []
    for e in entradas:
        if e is None:
            if res and res[-1] is not None:
                res.append(None)
        elif e[2]:
            res.append(e)
    while res and res[-1] is None:
        res.pop()
    return res


def letra_e_markup(rotulo):
    """'Opções de _energia' -> ('e', 'Opções de <u>e</u>nergia')."""
    from gi.repository import GLib
    i = rotulo.find("_")
    if i < 0 or i + 1 >= len(rotulo):
        return None, GLib.markup_escape_text(rotulo)
    antes, letra, depois = rotulo[:i], rotulo[i + 1], rotulo[i + 2:]
    e = GLib.markup_escape_text
    return letra.lower(), f"{e(antes)}<u>{e(letra)}</u>{e(depois)}"


# --------------------------------------------------------------------------
# Interface (GTK 3)
# --------------------------------------------------------------------------

Gtk = Gdk = GLib = Wnck = None


def carregar_gi():
    global Gtk, Gdk, GLib, Wnck
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gtk as _Gtk, Gdk as _Gdk, GLib as _GLib
    Gtk, Gdk, GLib = _Gtk, _Gdk, _GLib
    try:
        gi.require_version("Wnck", "3.0")
        from gi.repository import Wnck as _Wnck
        Wnck = _Wnck
    except (ValueError, ImportError):
        Wnck = None


CSS = b"""
.menu-rapido {
    background-color: rgba(28, 28, 30, 0.97);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 8px;
    padding: 6px;
}
.menu-rapido button {
    color: #e6e6e6;
    background-image: none;
    background-color: transparent;
    border: none;
    border-radius: 5px;
    box-shadow: none;
    text-shadow: none;
    -gtk-icon-shadow: none;
    padding: 5px 10px;
    min-height: 0;
}
.menu-rapido button label,
.menu-rapido button image { color: #e6e6e6; }
.menu-rapido button.selecionado { background-color: #2f7fd6; }
.menu-rapido button.selecionado label,
.menu-rapido button.selecionado image { color: #ffffff; }
.menu-rapido separator {
    background-color: rgba(255, 255, 255, 0.14);
    min-height: 1px;
    margin: 4px 6px;
}
"""


def aplicar_css():
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


class Menu:
    """Menu principal e submenu «Encerrar ou terminar sessão», que abre ao lado."""

    LARGURA = 280

    def __init__(self, app):
        self.app = app
        self.fechado = False
        self.tentativas = 0
        self.itens = {}            # página -> lista de entradas
        self.pagina = "principal"  # página com o teclado
        self.indice = {"principal": None, "energia": None}
        self.item_energia = None

        self.win = self._janela()
        self.win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.win.connect("button-press-event", self.on_clique_fora)
        self.win.connect("key-press-event", self.on_tecla)
        self.win.add(self._pagina("principal", filtrar(entradas_principais())))

        self.sub = self._janela()
        self.sub.add(self._pagina("energia", filtrar(entradas_energia())))
        self.sub_visivel = False
        self.selecionar(self.itens["principal"][0])

    def _janela(self):
        w = Gtk.Window(type=Gtk.WindowType.POPUP)
        w.set_app_paintable(True)
        ecra = w.get_screen()
        visual = ecra.get_rgba_visual()
        if visual is not None and ecra.is_composited():
            w.set_visual(visual)
        w.connect("draw", self._limpar_fundo)
        return w

    @staticmethod
    def _limpar_fundo(_w, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    def _pagina(self, nome, entradas):
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        caixa.get_style_context().add_class("menu-rapido")
        caixa.set_size_request(self.LARGURA if nome == "principal" else 200, -1)
        itens = []
        for e in entradas:
            if e is None:
                caixa.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)
                continue
            rotulo, icone, acao, dica = e
            letra, markup = letra_e_markup(rotulo)
            b = Gtk.Button()
            b.set_relief(Gtk.ReliefStyle.NONE)
            b.set_can_focus(False)
            linha = Gtk.Box(spacing=10)
            linha.pack_start(Gtk.Image.new_from_icon_name(icone, Gtk.IconSize.MENU), False, False, 0)
            lab = Gtk.Label(xalign=0)
            lab.set_markup(markup)
            linha.pack_start(lab, True, True, 0)
            if acao == "energia":
                linha.pack_end(Gtk.Image.new_from_icon_name("go-next-symbolic", Gtk.IconSize.MENU),
                               False, False, 0)
            b.add(linha)
            if dica:
                b.set_tooltip_text(dica)
            item = {"botao": b, "acao": acao, "letra": letra, "pagina": nome}
            if acao == "energia":
                self.item_energia = item
            b.connect("clicked", lambda _b, it=item: self.ativar(it))
            b.connect("enter-notify-event", lambda _b, _e, it=item: self.on_passar(it))
            caixa.pack_start(b, False, False, 0)
            itens.append(item)
        self.itens[nome] = itens
        return caixa

    # ---- seleção --------------------------------------------------------

    def selecionar(self, item):
        pag = item["pagina"]
        for it in self.itens[pag]:
            it["botao"].get_style_context().remove_class("selecionado")
        item["botao"].get_style_context().add_class("selecionado")
        self.indice[pag] = self.itens[pag].index(item)
        self.pagina = pag
        return False

    def on_passar(self, item):
        """Rato por cima de uma entrada (no Windows, o submenu abre ao passar)."""
        self.selecionar(item)
        if item["pagina"] == "principal":
            if item["acao"] == "energia":
                self.abrir_submenu(selecionar=False)
                self.pagina = "principal"
            else:
                self.fechar_submenu()
        return False

    def mover(self, passo):
        itens = self.itens[self.pagina]
        if not itens:
            return
        i = self.indice[self.pagina]
        i = 0 if i is None else (i + passo) % len(itens)
        self.selecionar(itens[i])
        if self.pagina == "principal" and itens[i]["acao"] != "energia":
            self.fechar_submenu()

    # ---- submenu ---------------------------------------------------------

    def abrir_submenu(self, selecionar=True):
        if not self.item_energia or not self.itens["energia"]:
            return
        if not self.sub_visivel:
            b = self.item_energia["botao"]
            _, by = b.translate_coordinates(self.win, 0, 0)
            wx, wy = self.pos
            ww = self.win.get_allocated_width()
            self.sub.get_child().show_all()
            _, nat = self.sub.get_preferred_size()
            area = self.area
            x = wx + ww + 2
            if x + nat.width > area.x + area.width:  # sem espaço à direita: abre à esquerda
                x = wx - nat.width - 2
            y = wy + by - 6
            y = max(area.y, min(y, area.y + area.height - nat.height))
            self.sub.move(x, y)
            self.sub.show_all()
            self.sub_visivel = True
        if selecionar:
            self.selecionar(self.itens["energia"][0])

    def fechar_submenu(self):
        if self.sub_visivel:
            self.sub.hide()
            self.sub_visivel = False
        if self.pagina == "energia":
            self.pagina = "principal"

    # ---- ativação --------------------------------------------------------

    def ativar(self, item):
        acao = item["acao"]
        if acao == "energia":
            self.abrir_submenu()
        elif acao == "executar":
            self.fechar()
            self.app.abrir_executar()
        elif acao == "desktop":
            self.fechar()
            mostrar_ambiente_de_trabalho()
            GLib.timeout_add(150, Gtk.main_quit)
        else:
            self.fechar()
            lancar(acao)
            Gtk.main_quit()

    # ---- eventos ---------------------------------------------------------

    def on_tecla(self, _w, ev):
        k = ev.keyval
        no_sub = self.pagina == "energia"
        if k == Gdk.KEY_Escape or (k == Gdk.KEY_Left and no_sub):
            if no_sub or self.sub_visivel:
                self.fechar_submenu()
                self.selecionar(self.item_energia)
            else:
                self.cancelar()
        elif k in (Gdk.KEY_Down, Gdk.KEY_Tab):
            self.mover(+1)
        elif k in (Gdk.KEY_Up, Gdk.KEY_ISO_Left_Tab):
            self.mover(-1)
        elif k == Gdk.KEY_Home:
            self.selecionar(self.itens[self.pagina][0])
        elif k == Gdk.KEY_End:
            self.selecionar(self.itens[self.pagina][-1])
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space, Gdk.KEY_Right):
            i = self.indice[self.pagina]
            if i is not None:
                item = self.itens[self.pagina][i]
                if k != Gdk.KEY_Right or item["acao"] == "energia":
                    self.ativar(item)
        else:
            u = Gdk.keyval_to_unicode(Gdk.keyval_to_lower(k))
            if u:
                letra = chr(u).lower()
                for item in self.itens[self.pagina]:
                    if item["letra"] == letra:
                        self.selecionar(item)
                        self.ativar(item)
                        break
        return True

    def on_clique_fora(self, w, ev):
        a = w.get_allocation()
        if not (0 <= ev.x < a.width and 0 <= ev.y < a.height):
            self.cancelar()
            return True
        return False

    # ---- mostrar / fechar ------------------------------------------------

    def mostrar(self):
        """Canto inferior esquerdo do ecrã principal, por cima do painel
        (ou canto superior esquerdo, se o painel estiver em cima)."""
        d = Gdk.Display.get_default()
        mon = d.get_primary_monitor() or d.get_monitor(0)
        geo, self.area = mon.get_geometry(), mon.get_workarea()
        area = self.area
        self.win.get_child().show_all()
        _, nat = self.win.get_preferred_size()
        margem = 4
        x = area.x + margem
        painel_em_cima = area.y > geo.y and (area.y + area.height) >= (geo.y + geo.height)
        y = area.y + margem if painel_em_cima else area.y + area.height - nat.height - margem
        self.pos = (x, max(area.y, y))
        self.win.move(*self.pos)
        self.win.show_all()
        GLib.timeout_add(20, self.agarrar)

    def agarrar(self):
        """Agarra teclado e rato: necessário para receber teclas e detetar
        cliques fora do menu."""
        if self.fechado:
            return False
        seat = Gdk.Display.get_default().get_default_seat()
        estado = seat.grab(self.win.get_window(), Gdk.SeatCapabilities.ALL, True,
                           None, None, None, None)
        if estado == Gdk.GrabStatus.SUCCESS:
            return False
        self.tentativas += 1
        return self.tentativas < 50

    def fechar(self):
        if self.fechado:
            return
        self.fechado = True
        Gdk.Display.get_default().get_default_seat().ungrab()
        self.sub.destroy()
        self.win.destroy()
        Gdk.Display.get_default().flush()

    def cancelar(self):
        self.fechar()
        Gtk.main_quit()


def mostrar_ambiente_de_trabalho():
    if Wnck is not None:
        ecra = Wnck.Screen.get_default()
        ecra.force_update()
        ecra.toggle_showing_desktop(not ecra.get_showing_desktop())
    elif existe("xdotool"):
        lancar(["xdotool", "key", "super+d"])


class Executar:
    """Janela «Executar», como o Win+R do Windows."""

    def __init__(self):
        self.win = Gtk.Window(title="Executar")
        self.win.set_icon_name("system-run")
        self.win.set_resizable(False)
        self.win.set_position(Gtk.WindowPosition.CENTER)
        self.win.set_keep_above(True)
        self.win.set_border_width(14)
        self.win.connect("destroy", lambda *_: Gtk.main_quit())
        self.win.connect("key-press-event", self.on_tecla)

        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        topo = Gtk.Box(spacing=12)
        topo.pack_start(Gtk.Image.new_from_icon_name("system-run", Gtk.IconSize.DIALOG), False, False, 0)
        explica = Gtk.Label(xalign=0, wrap=True, max_width_chars=48)
        explica.set_text("Escreva o nome de um programa, pasta, documento ou endereço de "
                         "Internet, e o sistema abri-lo-á.")
        topo.pack_start(explica, True, True, 0)
        caixa.pack_start(topo, False, False, 0)

        linha = Gtk.Box(spacing=8)
        linha.pack_start(Gtk.Label(label="Abrir:"), False, False, 0)
        self.entrada = Gtk.Entry()
        self.entrada.set_width_chars(40)
        self.entrada.set_activates_default(True)
        self.entrada.connect("changed", lambda *_: self.erro.set_text(""))
        linha.pack_start(self.entrada, True, True, 0)
        caixa.pack_start(linha, False, False, 0)

        self.erro = Gtk.Label(xalign=0)
        self.erro.get_style_context().add_class("error")
        caixa.pack_start(self.erro, False, False, 0)

        botoes = Gtk.Box(spacing=8)
        cancelar = Gtk.Button(label="Cancelar")
        cancelar.connect("clicked", lambda *_: self.win.destroy())
        ok = Gtk.Button(label="OK")
        ok.set_can_default(True)
        ok.get_style_context().add_class("suggested-action")
        ok.connect("clicked", self.correr)
        botoes.pack_end(ok, False, False, 0)
        botoes.pack_end(cancelar, False, False, 0)
        caixa.pack_start(botoes, False, False, 0)

        self.win.add(caixa)
        self.win.set_default(ok)

    def mostrar(self):
        self.win.show_all()
        self.win.present()
        self.entrada.grab_focus()

    def on_tecla(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.win.destroy()
            return True
        return False

    def correr(self, *_):
        texto = self.entrada.get_text().strip()
        if not texto:
            return
        caminho = Path(os.path.expanduser(texto))
        if "://" in texto or texto.startswith("www.") or (caminho.is_absolute() and caminho.exists()) \
                or texto.startswith("~"):
            if texto.startswith("www."):
                texto = "https://" + texto
            alvo = texto if "://" in texto else str(caminho)
            if "://" not in texto and not caminho.exists():
                self.erro.set_text(f"Não foi encontrado: {texto}")
                return
            ok = lancar(["xdg-open", alvo])
        else:
            try:
                programa = shlex.split(texto)[0]
            except ValueError:
                programa = texto.split()[0]
            if not existe(os.path.expanduser(programa)):
                self.erro.set_text(f"Não foi encontrado o programa «{programa}».")
                return
            ok = lancar(texto, shell=True)
        if ok:
            self.win.destroy()
        else:
            self.erro.set_text("Não foi possível executar.")


class App:
    def __init__(self):
        self.menu = None

    def abrir_menu(self):
        self.menu = Menu(self)
        self.menu.mostrar()

    def abrir_executar(self):
        # A janela Executar é independente: liberta o bloqueio para que um
        # novo Win+X abra o menu normalmente enquanto ela está aberta.
        global _bloqueio
        self.menu = None
        libertar()
        if _bloqueio is not None:
            os.close(_bloqueio)
            _bloqueio = None
        Executar().mostrar()

    def on_sinal(self):
        if self.menu is not None and not self.menu.fechado:
            self.menu.cancelar()
        return True


def main():
    args = sys.argv[1:]
    if args[:1] in (["-h"], ["--help"]):
        print(__doc__.strip())
        return 0
    if not args and fechar_instancia_aberta():
        return 0  # Win+X outra vez fecha o menu
    if os.environ.get("XDG_SESSION_TYPE") == "wayland":
        print("Menu rápido: a sessão Wayland não é suportada; use a sessão Cinnamon (X11).",
              file=sys.stderr)
        return 1
    if not os.environ.get("DISPLAY"):
        print("Menu rápido: não há DISPLAY (é preciso uma sessão gráfica).", file=sys.stderr)
        return 1
    if not obter_bloqueio():
        return 0
    try:
        carregar_gi()
        aplicar_css()
        app = App()
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, app.on_sinal)
        if args[:1] == ["--executar"]:
            app.abrir_executar()
        else:
            app.abrir_menu()
        Gtk.main()
    finally:
        libertar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
