# Captura — Shift+Win+S para Linux Mint

Ferramenta de capturas e gravações de ecrã para o Linux Mint (Cinnamon), ao estilo do Windows.

Faz parte dos [Atalhos de teclado](../README.md).

![Seleção de uma área em modo Foto, com a barra de opções no topo](imagens/foto-retangulo.png)

## Instalação

```bash
git clone https://github.com/JAOT/atalhos-linux-mint-22.git
```

```bash
cd atalhos-linux-mint-22/captura && ./instalar.sh
```

Para atualizar mais tarde, dentro da pasta `atalhos-linux-mint-22/captura`:

```bash
git pull && ./instalar.sh
```

O instalador:
- instala as dependências (`ffmpeg`, `xclip`, `libnotify-bin`, `pulseaudio-utils` e bibliotecas GTK). Pede a palavra-passe;
- copia o programa para `~/.local/bin/captura`;
- regista o atalho **Shift + Win + S** no Cinnamon (Definições do Sistema → Teclado → Atalhos → Atalhos personalizados);
- cria a entrada «Captura de ecrã» no menu.

Para usar outro atalho: `ATALHO='<Primary><Shift>s' ./instalar.sh`.
Para remover: `./desinstalar.sh`. As capturas já feitas não são apagadas.

## Utilização

Prima **Shift + Win + S**. O ecrã fica congelado e escurecido, com uma barra no topo do ecrã principal:

| Opção | O que faz |
|---|---|
| **Foto / Vídeo** | Escolhe entre imagem (PNG) e gravação (MP4) |
| **Retângulo** | Arraste para selecionar uma área. Pode atravessar vários ecrãs |
| **Janela** | Clique numa janela |
| **Ecrã** | Clique num ecrã. **Ctrl+clique** junta vários ecrãs e **Enter** confirma |
| **Todos os ecrãs** | Clique ou Enter. Todos os monitores ficam lado a lado, sem cortes |
| **Áudio** (só em vídeo; fica esbatido em foto) | Sistema + microfone · Só sistema · Só microfone · Sem som |
| **Contagem** | Não · 3 s · 5 s · 10 s antes de capturar. Foto e vídeo têm valores próprios |

**Esc** ou o botão direito do rato cancelam. A aplicação lembra-se das últimas opções.

### Fotografias
- São gravadas em `~/Imagens/Capturas de ecrã/` como PNG.
- Com **contagem** (desligada por defeito), a foto é tirada do ecrã real no fim da contagem. Assim pode, por exemplo, abrir um menu entretanto. Para cancelar, clique no círculo ou prima Shift + Win + S.
- São **copiadas para a área de transferência**: basta colar com Ctrl+V.
- Aparece uma notificação com a miniatura. Clicar abre a imagem no visualizador pré-definido; o botão «Mostrar na pasta» abre o gestor de ficheiros.

### Vídeos

![Modo Vídeo: a janela debaixo do cursor fica realçada a vermelho e a barra mostra as opções de áudio e contagem](imagens/video-janela.png)

- Antes de gravar aparece uma contagem decrescente (3 s por defeito) no centro da área, que não fica no vídeo. Para cancelar, **clique no círculo** ou prima **Shift + Win + S**.
- A área gravada fica com um contorno vermelho, que não aparece no vídeo. No painel surge um ícone vermelho com o tempo decorrido.

![Contagem decrescente no centro da área, antes de começar a gravar](imagens/contagem.png)

- **Para parar:** prima **Shift + Win + S** outra vez, ou clique no ícone do painel. No menu do botão direito desse ícone também pode cancelar.
- São gravados em `~/Vídeos/Capturas de ecrã/` como MP4 (vídeo H.264, áudio AAC).
- Por defeito o áudio junta o som do sistema e o microfone. A notificação mostra uma miniatura e, ao clicar, abre o vídeo no leitor pré-definido.

### Outros comandos
```bash
captura --ecra-inteiro
```
Fotografa logo todos os ecrãs. Pode associá-lo, por exemplo, à tecla Print Screen.

```bash
captura --parar
```
Pára a gravação em curso.

## Configuração

O ficheiro `~/.config/captura/config.json` é criado na primeira utilização:

| Chave | Predefinição | Significado |
|---|---|---|
| `subpasta` | `"Capturas de ecrã"` | Subpasta dentro de Imagens/Vídeos. `""` grava diretamente em Imagens/Vídeos |
| `copiar_imagem` | `true` | Copiar a foto para a área de transferência |
| `fps` | `30` | Fotogramas por segundo do vídeo |
| `crf` | `23` | Qualidade do vídeo (18 = muito alta, 28 = ficheiros pequenos) |
| `preset` | `"veryfast"` | Velocidade do codificador. Use `"ultrafast"` em computadores mais lentos |
| `mostrar_cursor` | `true` | Mostrar o cursor do rato no vídeo |
| `bitrate_audio` | `"192k"` | Qualidade do áudio |
| `contagem` | `3` | Segundos de contagem antes de gravar vídeo (`0` = sem contagem) |
| `contagem_foto` | `0` | Segundos de contagem antes de tirar a foto (`0` = sem contagem) |

## Notas

- Precisa da sessão **Cinnamon normal (X11)**. A sessão Wayland, ainda experimental no Mint, não é suportada.
- Se os monitores tiverem alturas diferentes, a imagem de vários ecrãs é um retângulo, e a zona onde um monitor não tem píxeis fica a **preto**.
- O som do sistema é a saída de áudio pré-definida e o microfone é a entrada pré-definida. Ambos se mudam em Definições do Sistema → Som.
- Se uma gravação falhar, o registo do ffmpeg fica em `~/.cache/captura/ffmpeg.log`.

## Licença

Domínio público ([Unlicense](../LICENSE)): pode usar, copiar, modificar e distribuir livremente, para qualquer fim.
