# Atalhos de teclado para Linux Mint 22

Pequenas ferramentas para o Linux Mint (Cinnamon) que trazem atalhos de teclado conhecidos do Windows. Cada ferramenta está numa pasta própria e pode ser instalada sozinha.

## Ferramentas

- **[Captura](captura/README.md)**: funcionalidade de captura de ecrã igual à do Windows (Shift+Win+S).
- **[Menu rápido](menu-rapido/README.md)**: menu Win+X e janela Executar (Win+R) semelhantes aos do Windows.
- **[Inversão da tecla Fn](inversao-tecla-fn/README.md)**: inversão do comportamento da tecla Fn no teclado HP 720, para as teclas F funcionarem sem carregar em Fn.

## Atalhos

| Atalho | Ferramenta | O que faz |
|---|---|---|
| **Shift + Win + S** | [Captura](captura/README.md) | Fotografa ou grava parte do ecrã, uma janela, um ecrã ou todos os ecrãs lado a lado. Fotos em PNG (copiadas para a área de transferência) e vídeos em MP4 com som |
| **Win + X** | [Menu rápido](menu-rapido/README.md) | Menu de acesso rápido: definições, terminal, gestor de tarefas, discos, rede, encerrar ou terminar sessão… |
| **Win + R** | [Menu rápido](menu-rapido/README.md) | Janela «Executar»: abre um programa, pasta, documento ou endereço |
| **F1–F6, F11** | [Inversão da tecla Fn](inversao-tecla-fn/README.md) | No teclado HP 720, as teclas F funcionam sem Fn; as funções multimédia passam para Fn + tecla |

## Imagens

### Captura

![Seleção de uma área em modo Foto, com a barra de opções no topo](captura/imagens/foto-retangulo.png)

*Seleção de uma área em modo Foto, com a barra de opções no topo*

![Modo Vídeo: a janela debaixo do cursor fica realçada a vermelho e a barra mostra as opções de áudio e contagem](captura/imagens/video-janela.png)

*Modo Vídeo: a janela debaixo do cursor fica realçada a vermelho e a barra mostra as opções de áudio e contagem*

![Contagem decrescente no centro da área, antes de começar a gravar](captura/imagens/contagem.png)

*Contagem decrescente no centro da área, antes de começar a gravar*

### Menu rápido

![Menu rápido (Win+X) aberto no canto inferior esquerdo, com «Gestor de tarefas» selecionado e as letras de atalho sublinhadas](menu-rapido/imagens/menu.png)

*Menu rápido (Win+X) aberto no canto inferior esquerdo, com «Gestor de tarefas» selecionado e as letras de atalho sublinhadas*

![Submenu «Encerrar ou terminar sessão» aberto ao lado do menu](menu-rapido/imagens/submenu.png)

*Submenu «Encerrar ou terminar sessão» aberto ao lado do menu*

![Janela Executar (Win+R) com um endereço escrito](menu-rapido/imagens/executar.png)

*Janela Executar (Win+R) com um endereço escrito*

## Instalação

```bash
git clone https://github.com/JAOT/atalhos-linux-mint-22.git
```

```bash
cd atalhos-linux-mint-22 && ./instalar.sh
```

Isto instala todas as ferramentas e regista os respetivos atalhos. Pede a palavra-passe para instalar as dependências.

Para instalar só algumas, indique as pastas, por exemplo:

```bash
./instalar.sh captura
```

`./instalar.sh --lista` mostra as ferramentas disponíveis.

Se os atalhos não responderem logo, recarregue o Cinnamon com **Ctrl+Alt+Esc**.

## Atualizar

Dentro da pasta `atalhos-linux-mint-22`:

```bash
git pull && ./instalar.sh
```

## Remover

```bash
./desinstalar.sh
```

Remove todas as ferramentas e os atalhos. Para remover só algumas, indique as pastas: `./desinstalar.sh menu-rapido`. As capturas e gravações já feitas nunca são apagadas.

Depois de instalar, a pasta `atalhos-linux-mint-22` pode ser apagada: os programas ficam em `~/.local/bin`. Para remover mais tarde, volte a clonar o repositório e corra `./desinstalar.sh`.

## Requisitos

- Linux Mint com Cinnamon, na sessão **X11** (a predefinida). A sessão Wayland não é suportada.
- Testado com o Linux Mint 22.

## Acrescentar uma ferramenta

Crie uma pasta com o programa, um `instalar.sh`, um `desinstalar.sh` e um `README.md`. Os scripts da raiz encontram-na automaticamente. Acrescente-a também à tabela acima.

## Licença

Domínio público ([Unlicense](LICENSE)): pode usar, copiar, modificar e distribuir livremente, para qualquer fim.
