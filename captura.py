#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
Captura — capturas e gravações de ecrã para Linux Mint (Cinnamon, X11),
ao estilo do Shift+Win+S do Windows.

Uso:
  captura                 abre a seleção (se estiver a gravar, pára a gravação)
  captura --parar         pára a gravação em curso
  captura --ecra-inteiro  fotografa todos os ecrãs sem abrir a seleção
  captura --help          mostra esta ajuda

Imagens: PNG em ~/Imagens/<subpasta>, copiadas para a área de transferência.
Vídeos:  MP4 (H.264 + AAC) em ~/Vídeos/<subpasta>.
Configuração: ~/.config/captura/config.json
"""

import fcntl
import html
import json
import math
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

APP_NOME = "Captura"
RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/captura-{os.getuid()}")
PID_FILE = RUNTIME_DIR / "captura-gravacao.pid"
LOCK_FILE = RUNTIME_DIR / "captura.lock"
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "captura"
CONFIG_FILE = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "captura" / "config.json"

PREDEFINICOES = {
    "modo": "foto",            # foto | video
    "regiao": "retangulo",     # retangulo | janela | ecra | todos
    "audio": "ambos",          # ambos | sistema | microfone | nenhum
    "subpasta": "Capturas de ecrã",  # "" = gravar diretamente em Imagens/Vídeos
    "copiar_imagem": True,
    "fps": 30,
    "crf": 23,                 # qualidade H.264 (menor = melhor/maior)
    "preset": "veryfast",      # ultrafast ... medium
    "mostrar_cursor": True,
    "bitrate_audio": "192k",
    "contagem": 3,             # segundos de contagem antes de gravar vídeo (0 = sem)
    "contagem_foto": 0,        # segundos de contagem antes de tirar a foto (0 = sem)
}
OPCOES_CONTAGEM = (0, 3, 5, 10)
VALORES = {
    "modo": ("foto", "video"),
    "regiao": ("retangulo", "janela", "ecra", "todos"),
    "audio": ("ambos", "sistema", "microfone", "nenhum"),
}

DEVNULL = subprocess.DEVNULL


# --------------------------------------------------------------------------
# Utilitários sem GTK (usados também pelo processo de notificação)
# --------------------------------------------------------------------------

def correr(cmd, timeout=5):
    """Corre um comando e devolve o stdout (sem espaços) ou None."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def lancar(cmd):
    """Lança um processo independente (não fica preso a este)."""
    try:
        subprocess.Popen(cmd, stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL,
                         start_new_session=True)
        return True
    except OSError:
        return False


def notificar(titulo, corpo, ficheiro="", miniatura=""):
    """Mostra uma notificação num processo à parte, que espera pelo clique."""
    lancar([sys.executable, os.path.abspath(__file__), "--notificar",
            titulo, corpo, str(ficheiro or ""), str(miniatura or "")])


def modo_notificar(titulo, corpo, ficheiro, miniatura):
    cmd = ["notify-send", "--app-name", APP_NOME,
           "--icon", miniatura or ("dialog-error" if not ficheiro else "camera-photo")]
    if miniatura:
        cmd += ["--hint", f"string:image-path:{miniatura}"]
    if ficheiro:
        cmd += ["--action", "default=Abrir", "--action", "pasta=Mostrar na pasta"]
    cmd += [titulo, html.escape(corpo, quote=False)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    except (OSError, subprocess.TimeoutExpired):
        return
    palavras = r.stdout.split()
    acao = palavras[-1] if palavras else ""
    if acao == "default":
        lancar(["xdg-open", ficheiro])
    elif acao == "pasta":
        mostrar_na_pasta(ficheiro)


def mostrar_na_pasta(ficheiro):
    uri = Path(ficheiro).as_uri()
    ok = correr(["gdbus", "call", "--session",
                 "--dest", "org.freedesktop.FileManager1",
                 "--object-path", "/org/freedesktop/FileManager1",
                 "--method", "org.freedesktop.FileManager1.ShowItems",
                 f"['{uri}']", ""]) is not None
    if not ok:
        lancar(["xdg-open", str(Path(ficheiro).parent)])


def carregar_cfg():
    cfg = dict(PREDEFINICOES)
    try:
        cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    for chave, validos in VALORES.items():
        if cfg.get(chave) not in validos:
            cfg[chave] = PREDEFINICOES[chave]
    for chave in ("contagem", "contagem_foto"):
        try:
            cfg[chave] = max(0, min(60, int(cfg.get(chave, PREDEFINICOES[chave]))))
        except (TypeError, ValueError):
            cfg[chave] = PREDEFINICOES[chave]
    return cfg


def guardar_cfg(cfg):
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def parar_gravacao_em_curso():
    """Se houver uma gravação a decorrer, pede-lhe para parar. Devolve True nesse caso."""
    try:
        pid = int(PID_FILE.read_text().strip())
        if b"captura" not in Path(f"/proc/{pid}/cmdline").read_bytes():
            raise ProcessLookupError
        os.kill(pid, signal.SIGUSR1)
        return True
    except (OSError, ValueError):
        try:
            PID_FILE.unlink()
        except OSError:
            pass
        return False


_bloqueio = None


def obter_bloqueio():
    """Garante que só existe uma seleção/gravação aberta de cada vez."""
    global _bloqueio
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return False
    _bloqueio = fd
    return True


def novo_ficheiro(pasta, prefixo, ext):
    base = f"{prefixo} {time.strftime('%Y-%m-%d %H-%M-%S')}"
    caminho = pasta / f"{base}.{ext}"
    n = 2
    while caminho.exists():
        caminho = pasta / f"{base} ({n}).{ext}"
        n += 1
    return caminho


def copiar_imagem(caminho):
    if not shutil.which("xclip"):
        return False
    try:
        # O xclip fica em segundo plano a servir a imagem até outra cópia.
        subprocess.run(["xclip", "-selection", "clipboard", "-t", "image/png", "-i", str(caminho)],
                       stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL,
                       timeout=5, start_new_session=True)
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False


def limpar_cache():
    pasta = CACHE_DIR / "miniaturas"
    limite = time.time() - 7 * 86400
    try:
        for f in pasta.iterdir():
            if f.stat().st_mtime < limite:
                f.unlink()
    except OSError:
        pass


def formatar_duracao(seg):
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fontes_audio(modo):
    """Devolve (lista de fontes PulseAudio/PipeWire, avisos)."""
    if modo == "nenhum":
        return [], []
    if not shutil.which("pactl"):
        return [], ["Gravado sem som: falta o pactl (sudo apt install pulseaudio-utils)."]
    listagem = correr(["pactl", "list", "short", "sources"]) or ""
    existentes = {l.split("\t")[1] for l in listagem.splitlines() if l.count("\t") >= 1}
    fontes, avisos = [], []
    if modo in ("ambos", "sistema"):
        sink = correr(["pactl", "get-default-sink"])
        monitor = f"{sink}.monitor" if sink else None
        if monitor and monitor in existentes:
            fontes.append(monitor)
        else:
            avisos.append("Não foi encontrada a saída de som do sistema.")
    if modo in ("ambos", "microfone"):
        fonte = correr(["pactl", "get-default-source"])
        if fonte and not fonte.endswith(".monitor") and fonte in existentes:
            fontes.append(fonte)
        else:
            avisos.append("Não foi encontrado nenhum microfone.")
    return fontes, avisos


def comando_ffmpeg(cfg, r, fontes, destino):
    """Comando de gravação.

    Notas de sincronização (medidas em testes):
      * as entradas de áudio abrem primeiro e o ecrã por último;
      * -copyts mantém o relógio real de todas as entradas, por isso som e
        imagem ficam alinhados mesmo que uma fonte demore a abrir;
      * cada fonte de áudio fica numa pista própria e a mistura é feita no
        fim (misturar em tempo real atrasa o arranque e pode bloquear).
    """
    display = os.environ.get("DISPLAY", ":0")
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "warning", "-y", "-copyts"]
    for f in fontes:
        cmd += ["-thread_queue_size", "1024", "-f", "pulse", "-i", f]
    cmd += ["-thread_queue_size", "1024",
            "-f", "x11grab", "-framerate", str(cfg["fps"]),
            "-video_size", f"{r.w}x{r.h}",
            "-draw_mouse", "1" if cfg["mostrar_cursor"] else "0",
            "-i", f"{display}+{r.x},{r.y}"]
    cmd += ["-map", f"{len(fontes)}:v"]
    for i in range(len(fontes)):
        cmd += ["-map", f"{i}:a"]
    cmd += ["-c:v", "libx264", "-preset", str(cfg["preset"]), "-crf", str(cfg["crf"]),
            "-pix_fmt", "yuv420p"]
    if fontes:
        cmd += ["-c:a", "aac", "-b:a", str(cfg["bitrate_audio"])]
    cmd.append(str(destino))
    return cmd


def comando_mp4(cfg, origem, destino, n_pistas):
    """Converte a gravação (MKV) no MP4 final, misturando as pistas de áudio."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(origem)]
    if n_pistas >= 2:
        entradas = "".join(f"[0:a:{i}]" for i in range(n_pistas))
        cmd += ["-filter_complex",
                f"{entradas}amix=inputs={n_pistas}:duration=longest:dropout_transition=0:normalize=0[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                "-c:a", "aac", "-b:a", str(cfg["bitrate_audio"])]
    else:
        cmd += ["-map", "0", "-c", "copy"]
    cmd += ["-movflags", "+faststart", str(destino)]
    return cmd


class Ret:
    """Retângulo em píxeis reais do ecrã."""
    __slots__ = ("x", "y", "w", "h")

    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = int(x), int(y), int(w), int(h)

    @staticmethod
    def de_pontos(x1, y1, x2, y2):
        return Ret(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))

    def contem(self, px, py):
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h

    def intersecao(self, o):
        x1, y1 = max(self.x, o.x), max(self.y, o.y)
        x2, y2 = min(self.x + self.w, o.x + o.w), min(self.y + self.h, o.y + o.h)
        return Ret(x1, y1, x2 - x1, y2 - y1) if x2 > x1 and y2 > y1 else None

    @staticmethod
    def uniao(rets):
        rets = [r for r in rets if r]
        if not rets:
            return None
        x1 = min(r.x for r in rets)
        y1 = min(r.y for r in rets)
        x2 = max(r.x + r.w for r in rets)
        y2 = max(r.y + r.h for r in rets)
        return Ret(x1, y1, x2 - x1, y2 - y1)

    def __eq__(self, o):
        return isinstance(o, Ret) and (self.x, self.y, self.w, self.h) == (o.x, o.y, o.w, o.h)

    __hash__ = None

    def __repr__(self):
        return f"Ret({self.x}, {self.y}, {self.w}, {self.h})"


# --------------------------------------------------------------------------
# Parte gráfica (GTK 3)
# --------------------------------------------------------------------------

Gtk = Gdk = GdkPixbuf = GLib = cairo = Wnck = XApp = None


def carregar_gi():
    global Gtk, Gdk, GdkPixbuf, GLib, cairo, Wnck, XApp
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import Gtk as _Gtk, Gdk as _Gdk, GdkPixbuf as _Pb, GLib as _GLib
    import cairo as _cairo
    Gtk, Gdk, GdkPixbuf, GLib, cairo = _Gtk, _Gdk, _Pb, _GLib, _cairo
    try:
        gi.require_version("Wnck", "3.0")
        from gi.repository import Wnck as _Wnck
        Wnck = _Wnck
    except (ValueError, ImportError):
        Wnck = None
    try:
        gi.require_version("XApp", "1.0")
        from gi.repository import XApp as _XApp
        XApp = _XApp
    except (ValueError, ImportError):
        XApp = None


CSS = b"""
.captura-barra {
    background-color: rgba(28, 28, 30, 0.95);
    border-radius: 12px;
    padding: 10px 12px;
    border: 1px solid rgba(255, 255, 255, 0.14);
}
.captura-barra .captura-texto { color: #ececec; }
.captura-barra .captura-dica { color: #c8c8c8; font-size: smaller; }

/* Botoes com cores proprias, independentes do tema */
.captura-barra button {
    color: #e6e6e6;
    background-image: none;
    background-color: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.16);
    box-shadow: none;
    text-shadow: none;
    -gtk-icon-shadow: none;
}
.captura-barra button label,
.captura-barra button image { color: #e6e6e6; }
.captura-barra button:hover { background-color: rgba(255, 255, 255, 0.18); }
.captura-barra button:checked {
    background-color: #2f7fd6;
    border-color: #4a98ec;
}
.captura-barra button:checked label,
.captura-barra button:checked image { color: #ffffff; }
.captura-barra button.flat,
.captura-barra button.flat:hover { border-color: transparent; }
.captura-barra button.flat { background-color: transparent; }
.captura-barra separator { background-color: rgba(255, 255, 255, 0.2); }
.captura-barra button:disabled { background-color: rgba(255, 255, 255, 0.03); }
.captura-barra button:disabled label,
.captura-barra button:disabled image,
.captura-barra label:disabled { color: rgba(230, 230, 230, 0.35); }
.captura-barra button:checked:disabled { background-color: rgba(47, 127, 214, 0.35); }
"""


def aplicar_css():
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def pasta_destino(tipo, cfg):
    especial = (GLib.UserDirectory.DIRECTORY_PICTURES if tipo == "imagens"
                else GLib.UserDirectory.DIRECTORY_VIDEOS)
    d = GLib.get_user_special_dir(especial)
    base = Path(d) if d else Path.home() / ("Imagens" if tipo == "imagens" else "Vídeos")
    sub = (cfg.get("subpasta") or "").strip()
    pasta = base / sub if sub else base
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def capturar_raiz():
    raiz = Gdk.get_default_root_window()
    lw, lh = raiz.get_width(), raiz.get_height()
    pb = Gdk.pixbuf_get_from_window(raiz, 0, 0, lw, lh)
    if pb is None:
        raise RuntimeError("Não foi possível ler o conteúdo do ecrã.")
    escala = pb.get_width() / lw
    return pb, lw, lh, escala


def obter_monitores(escala):
    d = Gdk.Display.get_default()
    res = []
    for i in range(d.get_n_monitors()):
        g = d.get_monitor(i).get_geometry()
        res.append(Ret(g.x * escala, g.y * escala, g.width * escala, g.height * escala))
    return res


def obter_janelas(escala, limite):
    """Janelas visíveis, da mais à frente para a mais atrás."""
    if Wnck is None:
        return []
    try:
        ecra = Wnck.Screen.get_default()
        ecra.force_update()
        area = ecra.get_active_workspace()
        res = []
        for j in reversed(ecra.get_windows_stacked()):
            if j.is_minimized():
                continue
            if area is not None and not j.is_visible_on_workspace(area):
                continue
            if j.get_window_type() in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK):
                continue
            x, y, w, h = j.get_geometry()
            r = Ret(x * escala, y * escala, w * escala, h * escala).intersecao(limite)
            if r:
                res.append(r)
        return res
    except Exception:
        return []


def compor(pb, r, monitores):
    """Recorta a área r; o que não pertence a nenhum ecrã fica a preto."""
    out = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, pb.get_has_alpha(), 8, r.w, r.h)
    out.fill(0x000000FF)
    for m in monitores:
        i = m.intersecao(r)
        if i:
            pb.copy_area(i.x, i.y, i.w, i.h, out, i.x - r.x, i.y - r.y)
    return out


def miniatura_de_pixbuf(pb, caminho, lado=320):
    pasta = CACHE_DIR / "miniaturas"
    pasta.mkdir(parents=True, exist_ok=True)
    f = min(lado / pb.get_width(), lado / pb.get_height(), 1.0)
    mini = pb.scale_simple(max(1, int(pb.get_width() * f)), max(1, int(pb.get_height() * f)),
                           GdkPixbuf.InterpType.BILINEAR)
    destino = pasta / (Path(caminho).stem + ".png")
    mini.savev(str(destino), "png", [], [])
    return destino


def miniatura_de_video(video):
    pasta = CACHE_DIR / "miniaturas"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / (Path(video).stem + ".png")
    for inicio in ("0.5", "0"):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", inicio,
                        "-i", str(video), "-frames:v", "1", "-vf", "scale=320:-2", str(destino)],
                       stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL)
        if destino.exists() and destino.stat().st_size > 0:
            return destino
    return ""


class Selecao:
    """Camada por cima de todos os ecrãs para escolher o que capturar."""

    DICAS = {
        "retangulo": "Arraste para selecionar uma área (pode abranger vários ecrãs).",
        "janela": "Clique na janela que quer capturar.",
        "ecra": "Clique num ecrã. Ctrl+clique junta vários ecrãs; Enter confirma.",
        "todos": "Clique em qualquer lado ou prima Enter para capturar todos os ecrãs.",
    }

    def __init__(self, app):
        self.app = app
        cfg = app.cfg
        self.modo, self.regiao, self.audio = cfg["modo"], cfg["regiao"], cfg["audio"]
        self.contagens = {"foto": cfg["contagem_foto"], "video": cfg["contagem"]}
        self.pb, self.lw, self.lh, self.S = capturar_raiz()
        self.W, self.H = self.pb.get_width(), self.pb.get_height()
        self.tudo = Ret(0, 0, self.W, self.H)
        self.monitores = obter_monitores(self.S) or [self.tudo]
        self.janelas = obter_janelas(self.S, self.tudo)
        try:
            self.fundo = Gdk.cairo_surface_create_from_pixbuf(self.pb, 1, None)
        except Exception:
            self.fundo = None
        self.inicio = None
        self.sel = None
        self.mons_sel = []
        self.tentativas = 0
        self.fechada = False
        ptr = Gdk.Display.get_default().get_default_seat().get_pointer()
        _, px, py = ptr.get_position()
        self.px, self.py = px * self.S, py * self.S

        self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.win.set_app_paintable(True)
        self.win.move(0, 0)
        self.win.set_default_size(self.lw, self.lh)
        self.win.set_size_request(self.lw, self.lh)
        self.win.connect("key-press-event", self.on_tecla)

        sobrepor = Gtk.Overlay()
        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                             Gdk.EventMask.POINTER_MOTION_MASK)
        self.area.connect("draw", self.on_desenhar)
        self.area.connect("button-press-event", self.on_premir)
        self.area.connect("button-release-event", self.on_largar)
        self.area.connect("motion-notify-event", self.on_mover)
        sobrepor.add(self.area)
        self.barra = self.criar_barra()
        sobrepor.add_overlay(self.barra)
        self.win.add(sobrepor)

    # ---- barra de ferramentas ------------------------------------------

    def grupo_radio(self, opcoes, ativo, callback):
        caixa = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        caixa.get_style_context().add_class("linked")
        caixa.botoes = {}
        anterior = None
        for valor, rotulo, icone, dica in opcoes:
            b = Gtk.RadioButton.new_from_widget(anterior)
            b.set_mode(False)
            b.set_can_focus(False)
            conteudo = Gtk.Box(spacing=6)
            if icone:
                conteudo.pack_start(Gtk.Image.new_from_icon_name(icone, Gtk.IconSize.BUTTON),
                                    False, False, 0)
            if rotulo:
                conteudo.pack_start(Gtk.Label(label=rotulo), False, False, 0)
            b.add(conteudo)
            if dica:
                b.set_tooltip_text(dica)
            if valor == ativo:
                b.set_active(True)
            b.connect("toggled", lambda btn, v=valor: btn.get_active() and callback(v))
            caixa.pack_start(b, False, False, 0)
            caixa.botoes[valor] = b
            anterior = b
        return caixa

    def criar_barra(self):
        barra = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        barra.get_style_context().add_class("captura-barra")
        barra.set_halign(Gtk.Align.START)
        barra.set_valign(Gtk.Align.START)

        linha = Gtk.Box(spacing=12)
        linha.pack_start(self.grupo_radio([
            ("foto", "Foto", "camera-photo-symbolic", "Tirar fotografia (PNG)"),
            ("video", "Vídeo", "camera-video-symbolic", "Gravar vídeo (MP4)"),
        ], self.modo, self.on_modo), False, False, 0)
        linha.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)
        linha.pack_start(self.grupo_radio([
            ("retangulo", "Retângulo", None, "Selecionar uma área livre"),
            ("janela", "Janela", None, "Capturar uma janela"),
            ("ecra", "Ecrã", None, "Capturar um ou mais ecrãs (Ctrl+clique)"),
            ("todos", "Todos os ecrãs", None, "Capturar todos os ecrãs lado a lado"),
        ], self.regiao, self.on_regiao), False, False, 0)
        fechar = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.BUTTON)
        fechar.set_relief(Gtk.ReliefStyle.NONE)
        fechar.set_can_focus(False)
        fechar.set_tooltip_text("Cancelar (Esc)")
        fechar.connect("clicked", lambda *_: self.cancelar())
        linha.pack_end(fechar, False, False, 0)
        barra.pack_start(linha, False, False, 0)

        # Linhas de opções: áudio (só vídeo) e contagem decrescente
        rotulos = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)

        def linha_opcoes(texto, grupo):
            caixa = Gtk.Box(spacing=10)
            rot = Gtk.Label(label=texto, xalign=0)
            rot.get_style_context().add_class("captura-texto")
            rotulos.add_widget(rot)
            caixa.pack_start(rot, False, False, 0)
            caixa.pack_start(grupo, False, False, 0)
            return caixa

        self.linha_audio = linha_opcoes("Áudio:", self.grupo_radio([
            ("ambos", "Sistema + microfone", "audio-volume-high-symbolic", None),
            ("sistema", "Só sistema", "audio-speakers-symbolic", None),
            ("microfone", "Só microfone", "audio-input-microphone-symbolic", None),
            ("nenhum", "Sem som", "audio-volume-muted-symbolic", None),
        ], self.audio, self.on_audio))
        self.linha_audio.set_tooltip_text("O áudio só se aplica aos vídeos")
        barra.pack_start(self.linha_audio, False, False, 0)

        opcoes = sorted(set(OPCOES_CONTAGEM) | set(self.contagens.values()))
        self.grupo_contagem = self.grupo_radio(
            [(n, "Não" if n == 0 else f"{n} s", None,
              "Sem contagem" if n == 0 else f"Contar {n} segundos antes de capturar")
             for n in opcoes], self.contagens[self.modo], self.on_contagem)
        barra.pack_start(linha_opcoes("Contagem:", self.grupo_contagem), False, False, 0)

        self.dica = Gtk.Label(xalign=0)
        self.dica.get_style_context().add_class("captura-dica")
        barra.pack_start(self.dica, False, False, 0)
        self.atualizar_dica()
        return barra

    def atualizar_dica(self):
        self.dica.set_text(self.DICAS[self.regiao] + "   ·   Esc para cancelar")

    def posicionar_barra(self, *_):
        """Centra a barra no topo do ecrã principal.

        Usa a largura real da barra depois de desenhada (a estimativa inicial
        pode diferir conforme o tema) e volta a centrar sempre que ela muda.
        """
        d = Gdk.Display.get_default()
        mon = d.get_primary_monitor() or d.get_monitor(0)
        g = mon.get_geometry()
        largura = self.barra.get_allocated_width()
        if largura <= 1:  # ainda não foi desenhada: usa a estimativa
            _, natural = self.barra.get_preferred_width()
            largura = natural - self.barra.get_margin_start() - self.barra.get_margin_end()
        x = max(g.x, int(g.x + (g.width - largura) / 2))
        y = g.y + 20
        if self.barra.get_margin_start() != x:
            self.barra.set_margin_start(x)
        if self.barra.get_margin_top() != y:
            self.barra.set_margin_top(y)
        return False

    def _barra_redimensionada(self, _w, alocacao):
        if alocacao.width != getattr(self, "_largura_barra", None):
            self._largura_barra = alocacao.width
            GLib.idle_add(self.posicionar_barra)

    def on_modo(self, v):
        self.modo = v
        # cada modo tem a sua contagem (foto: 0 s, vídeo: 3 s por defeito)
        self.grupo_contagem.botoes[self.contagens[v]].set_active(True)
        self.linha_audio.set_sensitive(v == "video")
        self.area.queue_draw()

    def on_regiao(self, v):
        self.regiao = v
        self.inicio = self.sel = None
        self.mons_sel = []
        self.atualizar_dica()
        self.area.queue_draw()

    def on_audio(self, v):
        self.audio = v

    def on_contagem(self, v):
        self.contagens[self.modo] = v

    # ---- mostrar / fechar ----------------------------------------------

    def mostrar(self):
        self.win.show_all()
        self.linha_audio.set_sensitive(self.modo == "video")
        self.posicionar_barra()
        self.barra.connect("size-allocate", self._barra_redimensionada)
        gw = self.win.get_window()
        if gw:
            gw.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), "crosshair"))
        GLib.timeout_add(20, self.agarrar)

    def agarrar(self):
        """Agarra teclado e rato (necessário para receber o Esc)."""
        if self.fechada:
            return False
        gw = self.win.get_window()
        seat = Gdk.Display.get_default().get_default_seat()
        estado = seat.grab(gw, Gdk.SeatCapabilities.ALL, True, None, None, None, None)
        if estado == Gdk.GrabStatus.SUCCESS:
            return False
        self.tentativas += 1
        return self.tentativas < 50

    def fechar(self):
        if self.fechada:
            return
        self.fechada = True
        Gdk.Display.get_default().get_default_seat().ungrab()
        self.win.destroy()
        Gdk.Display.get_default().flush()

    def cancelar(self):
        self.fechar()
        Gtk.main_quit()

    # ---- lógica de seleção ---------------------------------------------

    def monitor_em(self, x, y):
        for m in self.monitores:
            if m.contem(x, y):
                return m
        return None

    def janela_em(self, x, y):
        for j in self.janelas:
            if j.contem(x, y):
                return j
        return self.monitor_em(x, y)  # fora de janelas: o ambiente de trabalho

    def realces(self):
        if self.regiao == "retangulo":
            return [self.sel] if self.sel else []
        if self.regiao == "janela":
            j = self.janela_em(self.px, self.py)
            return [j] if j else []
        if self.regiao == "ecra":
            m = self.monitor_em(self.px, self.py)
            res = list(self.mons_sel)
            if m and m not in res:
                res.append(m)
            return res
        return list(self.monitores)  # todos

    def confirmar(self):
        if self.regiao == "ecra":
            mons = self.realces()
            if mons:
                self.capturar(Ret.uniao(mons), mons)
        elif self.regiao == "todos":
            self.capturar(Ret.uniao(self.monitores), self.monitores)
        elif self.regiao == "janela":
            j = self.janela_em(self.px, self.py)
            if j:
                self.capturar(j, self.monitores)
        elif self.regiao == "retangulo" and self.sel:
            self.capturar(self.sel, self.monitores)

    def capturar(self, r, mons):
        r = r.intersecao(self.tudo) if r else None
        if not r or r.w < 2 or r.h < 2:
            return
        cfg = self.app.cfg
        cfg["modo"], cfg["regiao"], cfg["audio"] = self.modo, self.regiao, self.audio
        cfg["contagem"], cfg["contagem_foto"] = self.contagens["video"], self.contagens["foto"]
        guardar_cfg(cfg)
        self.fechar()
        if self.modo == "foto" and self.contagens["foto"] > 0:
            # Com contagem, a foto é tirada do ecrã real no fim da contagem
            # (permite, por exemplo, abrir um menu entretanto).
            GLib.timeout_add(300, self.app.foto_com_contagem, r, mons, self.S,
                             self.contagens["foto"])
        elif self.modo == "foto":
            GLib.idle_add(self.app.guardar_foto, self.pb, r, mons)
        else:
            # Pequena pausa para a camada desaparecer antes de começar a gravar.
            GLib.timeout_add(300, self.app.preparar_gravacao, r, self.audio, self.S,
                             self.contagens["video"])

    # ---- eventos -------------------------------------------------------

    def ponto(self, ev):
        return ev.x_root * self.S, ev.y_root * self.S

    def on_premir(self, _w, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        if ev.button == 3:
            self.cancelar()
            return True
        if ev.button != 1:
            return False
        x, y = self.ponto(ev)
        self.px, self.py = x, y
        if self.regiao == "retangulo":
            self.inicio = (x, y)
            self.sel = None
        elif self.regiao == "ecra":
            m = self.monitor_em(x, y)
            if m is None:
                return True
            if ev.state & Gdk.ModifierType.CONTROL_MASK:
                if m in self.mons_sel:
                    self.mons_sel.remove(m)
                else:
                    self.mons_sel.append(m)
                self.area.queue_draw()
            else:
                self.confirmar()
        else:
            self.confirmar()
        return True

    def on_mover(self, _w, ev):
        self.px, self.py = self.ponto(ev)
        if self.regiao == "retangulo" and self.inicio:
            self.sel = Ret.de_pontos(self.inicio[0], self.inicio[1], self.px, self.py).intersecao(self.tudo)
        self.area.queue_draw()
        return True

    def on_largar(self, _w, ev):
        if ev.button != 1 or self.regiao != "retangulo" or not self.inicio:
            return True
        x, y = self.ponto(ev)
        self.sel = Ret.de_pontos(self.inicio[0], self.inicio[1], x, y).intersecao(self.tudo)
        self.inicio = None
        if self.sel and self.sel.w >= 4 and self.sel.h >= 4:
            self.capturar(self.sel, self.monitores)
        else:
            self.sel = None
            self.area.queue_draw()
        return True

    def on_tecla(self, _w, ev):
        k = ev.keyval
        if k == Gdk.KEY_Escape:
            self.cancelar()
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self.confirmar()
        return True

    # ---- desenho -------------------------------------------------------

    def on_desenhar(self, _w, cr):
        S = self.S
        cr.save()
        cr.scale(1 / S, 1 / S)
        if self.fundo is not None:
            cr.set_source_surface(self.fundo, 0, 0)
        else:
            Gdk.cairo_set_source_pixbuf(cr, self.pb, 0, 0)
        cr.paint()

        realces = [r for r in self.realces() if r]
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.rectangle(0, 0, self.W, self.H)
        for r in realces:
            cr.rectangle(r.x, r.y, r.w, r.h)
        cr.set_source_rgba(0, 0, 0, 0.5)
        cr.fill()

        cor = (0.25, 0.62, 1.0) if self.modo == "foto" else (0.95, 0.25, 0.25)
        cr.set_source_rgb(*cor)
        cr.set_line_width(2 * S)
        for r in realces:
            cr.rectangle(r.x + S, r.y + S, max(0, r.w - 2 * S), max(0, r.h - 2 * S))
            cr.stroke()
        total = Ret.uniao(realces)
        if total:
            self.desenhar_dimensoes(cr, total)
        cr.restore()
        return True

    def desenhar_dimensoes(self, cr, r):
        S = self.S
        texto = f"{r.w} × {r.h}"
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(13 * S)
        ext = cr.text_extents(texto)
        pad = 6 * S
        bw, bh = ext.width + 2 * pad, ext.height + 2 * pad
        bx, by = r.x, r.y + r.h + 6 * S
        if by + bh > self.H:
            by = r.y - bh - 6 * S
        if by < 0:
            bx, by = r.x + 8 * S, r.y + 8 * S
        bx = max(0, min(bx, self.W - bw))
        cr.set_source_rgba(0, 0, 0, 0.78)
        cr.rectangle(bx, by, bw, bh)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(bx + pad - ext.x_bearing, by + pad - ext.y_bearing)
        cr.show_text(texto)


class Moldura:
    """Contorno vermelho à volta da área a ser gravada (fica de fora do vídeo)."""

    VERMELHO = (0.92, 0.18, 0.18)
    AZUL = (0.25, 0.62, 1.0)

    def __init__(self, r, S, t=3, cor=VERMELHO):
        self.cor = cor
        lx, ly, lw, lh = r.x / S, r.y / S, r.w / S, r.h / S
        partes = [(lx - t, ly - t, lw + 2 * t, t), (lx - t, ly + lh, lw + 2 * t, t),
                  (lx - t, ly, t, lh), (lx + lw, ly, t, lh)]
        self.janelas = []
        for x, y, w, h in partes:
            win = Gtk.Window(type=Gtk.WindowType.POPUP)
            win.set_app_paintable(True)
            win.set_default_size(max(1, round(w)), max(1, round(h)))
            win.move(round(x), round(y))
            win.connect("draw", self._desenhar)
            win.show()
            try:  # deixa os cliques passar através do contorno
                win.get_window().input_shape_combine_region(cairo.Region(), 0, 0)
            except Exception:
                pass
            self.janelas.append(win)

    def _desenhar(self, _w, cr):
        cr.set_source_rgb(*self.cor)
        cr.paint()
        return True

    def destruir(self):
        for w in self.janelas:
            w.destroy()
        self.janelas = []


class Contagem:
    """Número grande (3, 2, 1) no centro da área, antes de começar a gravar."""

    LADO = 180

    def __init__(self, r, S, segundos, ao_terminar, ao_cancelar, cor=(0.92, 0.2, 0.2)):
        self.cor = cor
        self.total = self.restante = segundos
        self.ao_terminar, self.ao_cancelar = ao_terminar, ao_cancelar
        self.terminada = False
        self.inicio = time.monotonic()

        self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.win.set_app_paintable(True)
        ecra = self.win.get_screen()
        visual = ecra.get_rgba_visual()
        self.transparente = visual is not None and ecra.is_composited()
        if self.transparente:
            self.win.set_visual(visual)
        lado = self.LADO
        cx = (r.x + r.w / 2) / S
        cy = (r.y + r.h / 2) / S
        self.win.set_default_size(lado, lado)
        self.win.move(round(cx - lado / 2), round(cy - lado / 2))
        self.win.connect("draw", self.desenhar)
        # Não agarra o teclado nem o rato: assim é possível abrir menus durante
        # a contagem. Cancela-se clicando no círculo ou com Shift+Win+S.
        self.win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.win.connect("button-press-event", lambda *_: self.cancelar() or True)
        self.win.show()
        self.animacao = GLib.timeout_add(50, self.animar)

    def animar(self):
        if self.terminada:
            return False
        decorrido = time.monotonic() - self.inicio
        self.restante = self.total - decorrido
        if self.restante <= 0:
            self.terminar(cancelada=False)
            return False
        self.win.queue_draw()
        return True

    def cancelar(self):
        self.terminar(cancelada=True)

    def terminar(self, cancelada):
        if self.terminada:
            return
        self.terminada = True
        self.win.destroy()
        Gdk.Display.get_default().flush()
        if cancelada:
            self.ao_cancelar()
        else:
            # Pequena pausa para o número desaparecer antes de gravar.
            GLib.timeout_add(200, self.ao_terminar)

    def desenhar(self, _w, cr):
        lado = self.LADO
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        c = lado / 2
        if self.transparente:
            cr.arc(c, c, c - 2, 0, 2 * math.pi)
            cr.set_source_rgba(0.08, 0.08, 0.09, 0.82)
            cr.fill()
        else:
            cr.set_source_rgb(0.08, 0.08, 0.09)
            cr.paint()
        # anel vermelho que se esvazia ao longo de cada segundo
        fracao = self.restante - math.floor(self.restante) if self.restante > 0 else 0
        if fracao == 0 and self.restante > 0:
            fracao = 1
        cr.set_line_width(8)
        cr.set_source_rgba(1, 1, 1, 0.12)
        cr.arc(c, c, c - 14, 0, 2 * math.pi)
        cr.stroke()
        cr.set_source_rgb(*self.cor)
        cr.arc(c, c, c - 14, -math.pi / 2, -math.pi / 2 + 2 * math.pi * fracao)
        cr.stroke()
        # número
        numero = str(max(1, math.ceil(self.restante)))
        cr.set_source_rgb(1, 1, 1)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(76)
        ext = cr.text_extents(numero)
        cr.move_to(c - ext.width / 2 - ext.x_bearing, c - ext.height / 2 - ext.y_bearing - 8)
        cr.show_text(numero)
        # dica
        cr.set_source_rgba(1, 1, 1, 0.7)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11)
        dica = "Clique para cancelar"
        ext = cr.text_extents(dica)
        cr.move_to(c - ext.width / 2 - ext.x_bearing, c + 44)
        cr.show_text(dica)
        return True


class Gravador:
    def __init__(self, app, r, audio, S, moldura=None):
        self.app, self.cfg, self.r, self.audio, self.S = app, app.cfg, r, audio, S
        self.parando = self.descartar = self.terminou = False
        self.icone = None
        self.moldura = moldura
        self.relogio = None

    def iniciar(self):
        if not shutil.which("ffmpeg"):
            raise RuntimeError("O ffmpeg não está instalado (sudo apt install ffmpeg).")
        fontes, self.avisos = fontes_audio(self.audio)
        self.n_pistas = len(fontes)
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self.tmp = CACHE_DIR / f"gravacao-{int(time.time())}.mkv"
        self.log_path = CACHE_DIR / "ffmpeg.log"
        cmd = comando_ffmpeg(self.cfg, self.r, fontes, self.tmp)
        self.log = open(self.log_path, "w", encoding="utf-8")
        self.log.write(" ".join(shlex.quote(c) for c in cmd) + "\n\n")
        self.log.flush()
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=self.log, stderr=self.log)
        self.t0 = time.monotonic()
        PID_FILE.write_text(str(os.getpid()))

        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, self.proc.pid, self.on_fim)
        self.criar_icone()
        self.relogio = GLib.timeout_add_seconds(1, self.tic)

    # ---- ícone no painel ----------------------------------------------

    def criar_icone(self):
        menu = Gtk.Menu()
        for rotulo, descartar in (("Parar e guardar", False), ("Cancelar gravação", True)):
            item = Gtk.MenuItem(label=rotulo)
            item.connect("activate", lambda _i, d=descartar: self.parar(d))
            menu.append(item)
        menu.show_all()
        self.menu = menu
        dica = "A gravar — clique para parar (ou Shift+Win+S)"
        if XApp is not None:
            ic = XApp.StatusIcon()
            ic.set_name("captura")
            ic.set_icon_name("media-record")
            ic.set_tooltip_text(dica)
            ic.set_label("00:00")
            ic.set_secondary_menu(menu)
            ic.connect("activate", lambda *_: self.parar())
            ic.set_visible(True)
        else:
            ic = Gtk.StatusIcon.new_from_icon_name("media-record")
            ic.set_tooltip_text(dica)
            ic.connect("activate", lambda *_: self.parar())
            ic.connect("popup-menu", lambda _i, b, t: menu.popup(None, None, None, None, b, t))
            ic.set_visible(True)
        self.icone = ic

    def tic(self):
        if self.terminou:
            return False
        texto = formatar_duracao(time.monotonic() - self.t0)
        if XApp is not None and self.icone is not None:
            self.icone.set_label(texto)
        if self.icone is not None:
            self.icone.set_tooltip_text(f"A gravar {texto} — clique para parar (ou Shift+Win+S)")
        return True

    # ---- parar ----------------------------------------------------------

    def parar(self, descartar=False):
        if self.parando or self.terminou:
            return
        self.parando, self.descartar = True, descartar
        self.duracao = time.monotonic() - self.t0
        try:
            self.proc.stdin.write(b"q")
            self.proc.stdin.flush()
            self.proc.stdin.close()
        except (OSError, ValueError):
            try:
                self.proc.send_signal(signal.SIGINT)
            except OSError:
                pass
        GLib.timeout_add_seconds(10, self._forcar)

    def _forcar(self):
        if not self.terminou:
            try:
                self.proc.kill()
            except OSError:
                pass
        return False

    def on_fim(self, _pid, estado):
        self.terminou = True
        try:
            PID_FILE.unlink()
        except OSError:
            pass
        if self.relogio:
            GLib.source_remove(self.relogio)
            self.relogio = None
        if self.moldura:
            self.moldura.destruir()
        if self.icone is not None:
            self.icone.set_visible(False)
        while Gtk.events_pending():
            Gtk.main_iteration()
        try:
            self.log.close()
        except OSError:
            pass
        try:
            self.terminar(estado)
        except Exception as e:  # nunca deixar o processo pendurado
            notificar("Captura — erro", str(e))
        Gtk.main_quit()

    def terminar(self, estado):
        if self.descartar:
            self.tmp.unlink(missing_ok=True)
            return
        if not self.parando:
            self.duracao = time.monotonic() - self.t0
        if not self.tmp.exists() or self.tmp.stat().st_size == 0:
            self.tmp.unlink(missing_ok=True)
            notificar("Erro na gravação", "O ffmpeg terminou sem gravar nada.\n"
                      + self.ultimas_linhas() + f"\nRegisto: {self.log_path}")
            return
        destino = novo_ficheiro(pasta_destino("videos", self.cfg), "Gravação de ecrã", "mp4")
        with open(self.log_path, "a", encoding="utf-8") as log:
            log.write("\n--- conversão para MP4 ---\n")
            log.flush()
            r = subprocess.run(comando_mp4(self.cfg, self.tmp, destino, self.n_pistas),
                               stdin=DEVNULL, stdout=log, stderr=log)
        if r.returncode != 0 or not destino.exists():
            notificar("Erro ao criar o MP4",
                      f"A gravação original ficou guardada em:\n{self.tmp}", str(self.tmp))
            return
        self.tmp.unlink(missing_ok=True)
        mini = miniatura_de_video(destino)
        corpo = f"{destino.name}\nDuração: {formatar_duracao(self.duracao)} · clique para abrir."
        if self.avisos:
            corpo += "\n⚠ " + " ".join(self.avisos)
        if not self.parando:
            corpo += "\n⚠ A gravação parou inesperadamente (ver " + str(self.log_path) + ")."
        notificar("Gravação de ecrã guardada", corpo, str(destino), str(mini) if mini else "")

    def ultimas_linhas(self, n=4):
        try:
            linhas = self.log_path.read_text(encoding="utf-8", errors="replace").splitlines()[1:]
            return "\n".join(l for l in linhas if l.strip())[-600:] if linhas else ""
        except OSError:
            return ""


class App:
    def __init__(self, cfg):
        self.cfg = cfg
        self.gravador = None
        self.contagem = None
        self.moldura = None
        self.a_fotografar = False
        self.largura_total, self.altura_total = 0, 0
        self._raiz = Gdk.get_default_root_window()

    def guardar_foto(self, pb, r, mons):
        try:
            img = compor(pb, r, mons)
            caminho = novo_ficheiro(pasta_destino("imagens", self.cfg), "Captura de ecrã", "png")
            img.savev(str(caminho), "png", [], [])
            copiada = copiar_imagem(caminho) if self.cfg.get("copiar_imagem", True) else False
            mini = miniatura_de_pixbuf(img, caminho)
            corpo = caminho.name + "\n"
            corpo += ("Copiada para a área de transferência · clique para abrir." if copiada
                      else "Clique para abrir.")
            notificar("Captura de ecrã guardada", corpo, str(caminho), str(mini))
        except Exception as e:
            notificar("Captura — erro", f"Não foi possível guardar a imagem: {e}")
        Gtk.main_quit()
        return False

    def foto_imediata(self):
        try:
            pb, _lw, _lh, S = capturar_raiz()
            mons = obter_monitores(S) or [Ret(0, 0, pb.get_width(), pb.get_height())]
            return self.guardar_foto(pb, Ret.uniao(mons), mons)
        except Exception as e:
            notificar("Captura — erro", str(e))
            Gtk.main_quit()
        return False

    def preparar_gravacao(self, r, audio, S, segundos):
        # Dimensões pares (exigência do H.264 / yuv420p)
        r = Ret(r.x, r.y, r.w - r.w % 2, r.h - r.h % 2)
        pb_w = round(self._raiz.get_width() * S)
        pb_h = round(self._raiz.get_height() * S)
        self.largura_total, self.altura_total = pb_w - pb_w % 2, pb_h - pb_h % 2
        self.moldura = None
        if r.w < self.largura_total or r.h < self.altura_total:
            self.moldura = Moldura(r, S)
        # A partir daqui, Shift+Win+S outra vez (SIGUSR1) cancela a contagem
        # ou pára a gravação.
        PID_FILE.write_text(str(os.getpid()))
        for sig in (signal.SIGUSR1, signal.SIGTERM, signal.SIGINT):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, self._sinal)
        if segundos > 0:
            self.contagem = Contagem(r, S, segundos,
                                     lambda: self.iniciar_gravacao(r, audio, S),
                                     self.cancelar_contagem)
        else:
            self.iniciar_gravacao(r, audio, S)
        return False

    def foto_com_contagem(self, r, mons, S, segundos):
        pb_w = round(self._raiz.get_width() * S)
        pb_h = round(self._raiz.get_height() * S)
        self.moldura = None
        if r.w < pb_w or r.h < pb_h:
            self.moldura = Moldura(r, S, cor=Moldura.AZUL)
        PID_FILE.write_text(str(os.getpid()))  # Shift+Win+S outra vez cancela
        for sig in (signal.SIGUSR1, signal.SIGTERM, signal.SIGINT):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, self._sinal)
        self.contagem = Contagem(r, S, segundos,
                                 lambda: self._fotografar_agora(r, mons),
                                 self.cancelar_contagem, cor=Moldura.AZUL)
        return False

    def _fotografar_agora(self, r, mons):
        self.contagem = None
        self.a_fotografar = True
        if self.moldura:
            self.moldura.destruir()
            self.moldura = None
        while Gtk.events_pending():
            Gtk.main_iteration()
        Gdk.Display.get_default().sync()
        try:
            PID_FILE.unlink()
        except OSError:
            pass
        try:
            pb, _lw, _lh, _S = capturar_raiz()
        except Exception as e:
            notificar("Captura — erro", str(e))
            Gtk.main_quit()
            return False
        return self.guardar_foto(pb, r, mons)

    def _sinal(self):
        if self.a_fotografar:
            return True
        if self.gravador is not None:
            self.gravador.parar()
        elif self.contagem is not None:
            self.contagem.cancelar()
        else:
            self.cancelar_contagem()
        return True

    def cancelar_contagem(self):
        self.contagem = None
        if self.moldura:
            self.moldura.destruir()
        try:
            PID_FILE.unlink()
        except OSError:
            pass
        Gtk.main_quit()

    def iniciar_gravacao(self, r, audio, S):
        self.contagem = None
        try:
            self.gravador = Gravador(self, r, audio, S, self.moldura)
            self.gravador.iniciar()
        except Exception as e:
            self.gravador = None
            if self.moldura:
                self.moldura.destruir()
            notificar("Captura — erro", f"Não foi possível iniciar a gravação: {e}")
            try:
                PID_FILE.unlink()
            except OSError:
                pass
            Gtk.main_quit()
        return False


def main():
    args = sys.argv[1:]
    if args[:1] == ["--notificar"]:
        modo_notificar(*(args[1:] + ["", "", "", ""])[:4])
        return 0
    if args[:1] in (["-h"], ["--help"]):
        print(__doc__.strip())
        return 0
    # Segundo toque no atalho durante uma gravação = parar.
    if parar_gravacao_em_curso() or args[:1] == ["--parar"]:
        return 0
    if os.environ.get("XDG_SESSION_TYPE") == "wayland":
        notificar("Captura", "A sessão Wayland não é suportada. Termine a sessão e "
                             "escolha «Cinnamon» (X11) no ecrã de entrada.")
        return 1
    if not os.environ.get("DISPLAY"):
        print("Captura: não há DISPLAY (é preciso uma sessão gráfica X11).", file=sys.stderr)
        return 1
    if not obter_bloqueio():
        return 0  # já existe uma seleção aberta

    carregar_gi()
    aplicar_css()
    limpar_cache()
    app = App(carregar_cfg())
    if args[:1] == ["--ecra-inteiro"]:
        GLib.idle_add(app.foto_imediata)
    else:
        try:
            Selecao(app).mostrar()
        except Exception as e:
            notificar("Captura — erro", str(e))
            return 1
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
