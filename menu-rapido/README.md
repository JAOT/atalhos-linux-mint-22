# Menu rápido — Win+X para Linux Mint

Menu de acesso rápido ao estilo do **Win+X** do Windows, para o Linux Mint (Cinnamon), com a janela **Executar** do **Win+R** incluída.

Faz parte dos [Atalhos de teclado](../README.md).

![Menu rápido aberto no canto inferior esquerdo, com «Gestor de tarefas» selecionado pelo teclado e as letras de atalho sublinhadas](imagens/menu.png)

## Instalação

```bash
git clone https://github.com/JAOT/atalhos-linux-mint-22.git
```

```bash
cd atalhos-linux-mint-22/menu-rapido && ./instalar.sh
```

O instalador instala as dependências (bibliotecas GTK, já presentes no Mint), copia o programa para `~/.local/bin/menu-rapido` e regista os atalhos **Win+X** e **Win+R** no Cinnamon (Definições do Sistema → Teclado → Atalhos → Atalhos personalizados).

Se os atalhos não responderem logo, recarregue o Cinnamon com **Ctrl+Alt+Esc**.

Outros atalhos: `ATALHO_MENU='<Primary><Alt>x' ATALHO_EXECUTAR='' ./instalar.sh`. Um atalho vazio não é registado.

Para atualizar, dentro da pasta `atalhos-linux-mint-22/menu-rapido`: `git pull && ./instalar.sh`. Para remover: `./desinstalar.sh`.

## O menu (Win+X)

Abre no canto inferior esquerdo do ecrã principal, junto ao botão do menu do Mint:

| Entrada | Abre | Equivalente no Windows |
|---|---|---|
| **A**plicações instaladas | Gestor de Software | Aplicações instaladas |
| Opções de **e**nergia | Definições → Energia | Opções de energia |
| Registos do si**s**tema | Registos (`gnome-logs`) ou `journalctl` num terminal | Visualizador de eventos |
| **I**nformação do sistema | Definições → Informação do sistema | Sistema |
| Gestor de **c**ontroladores | Gestor de Controladores do Mint | Gestor de dispositivos |
| **L**igações de rede | Definições → Rede | Ligações de rede |
| **G**estão de discos | Discos | Gestão de discos |
| Ter**m**inal | Terminal | Terminal |
| Terminal (A**d**ministrador) | Terminal com `sudo -i` | Terminal (Administrador) |
| Gestor de **t**arefas | Monitor do Sistema | Gestor de tarefas |
| Defi**n**ições | Definições do Sistema | Definições |
| Gestor de **f**icheiros | Nemo, na pasta pessoal | Explorador de ficheiros |
| Executa**r** | Janela Executar | Executar |
| Encerrar o**u** terminar sessão ▸ | **B**loquear, **T**erminar sessão, **S**uspender, **R**einiciar, **E**ncerrar | Encerrar ou terminar sessão |
| Ambiente de trabal**h**o | Mostra/esconde o ambiente de trabalho | Ambiente de trabalho |

Entradas cujo programa não esteja instalado não aparecem.

**Teclado:** setas para navegar, **Enter** abre, a **letra sublinhada** abre diretamente, **→** abre o submenu e **←** ou **Esc** fecha-o. **Esc**, um clique fora do menu ou **Win+X** outra vez fecham o menu.

**Rato:** passar por cima de «Encerrar ou terminar sessão» abre o submenu ao lado.

![Submenu «Encerrar ou terminar sessão» aberto ao lado do menu](imagens/submenu.png)

Terminar sessão, reiniciar e encerrar atuam logo, sem o diálogo de confirmação do Cinnamon, como no Windows. As aplicações abertas são fechadas de forma ordenada pelo gestor de sessão, tal como depois desse diálogo.

## Executar (Win+R)

![Janela Executar com um endereço escrito](imagens/executar.png)

Escreva o nome de um programa (`gedit`, `firefox`…), uma pasta (`~/Imagens`, `/etc`), um documento ou um endereço (`www.linuxmint.com`) e prima Enter. Se o programa ou a pasta não existir, aparece um aviso e a janela continua aberta.

## Notas

- Precisa da sessão **Cinnamon normal (X11)**. A sessão Wayland não é suportada.
- O menu aparece no ecrã principal, que se escolhe em Definições do Sistema → Ecrã. Se o painel estiver no topo do ecrã, o menu abre no canto superior esquerdo.

## Licença

Domínio público ([Unlicense](../LICENSE)): pode usar, copiar, modificar e distribuir livremente, para qualquer fim.
