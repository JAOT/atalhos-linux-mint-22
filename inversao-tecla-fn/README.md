# Inversão da função da tecla Fn — teclado HP 720

O teclado do conjunto sem fios **HP 720** (part number **9T5A9AA**, recetor «HP Unifying Dongle» `03f0:964a`) liga sempre com as teclas F1–F12 nas funções multimédia. Para usar F2, F4, F5… é preciso carregar em **Fn** ou ligar o Fn Lock de cada vez que o teclado liga.

Esta ferramenta inverte isso nas teclas que o permitem:

| Tecla | Sem Fn | Com Fn |
|---|---|---|
| F1 | F1 | Sem som |
| F2 | F2 | Baixar volume |
| F3 | F3 | Subir volume |
| F4 | F4 | Faixa anterior |
| F5 | F5 | Reproduzir / pausa |
| F6 | F6 | Faixa seguinte |
| F11 | F11 | Pesquisar |

Faz parte dos [Atalhos de teclado](../README.md).

## Instalação

```bash
git clone https://github.com/JAOT/atalhos-linux-mint-22.git
```

```bash
cd atalhos-linux-mint-22/inversao-tecla-fn && ./instalar.sh
```

O instalador copia a regra para `/etc/udev/hwdb.d/90-hp-720-fkeys.hwdb` e aplica-a logo, sem reiniciar. Pede a palavra-passe. A regra mantém-se depois de reiniciar o computador ou de desligar o teclado, e não há nenhum programa a correr. Só afeta este teclado.

Para remover: `./desinstalar.sh`.

## Limitações

- **F7–F10 e F12 continuam a precisar de Fn.** No modo multimédia estas teclas não enviam um código próprio: o teclado imita atalhos do Windows (Win+D, Win+Tab, Shift+Win+S, Win+I e Win+Espaço). Trocá-las obrigaria a mudar a tecla D, o Tab, etc. no teclado todo.
- **Deixe o Fn Lock desligado.** Com ele ligado, as camadas trocam outra vez e F1–F6 e F11 passam a dar as funções multimédia.
- O próprio teclado não guarda o estado do Fn Lock e não há forma conhecida de o mudar a partir do Linux; por isso a inversão é feita no sistema.

## Outro teclado HP

Se tiver outro modelo, veja os códigos que as teclas enviam com o `evtest` (`sudo apt install evtest`, depois `sudo evtest`, escolher o teclado e carregar nas teclas com e sem Fn). Na regra, troque o identificador `v03F0p964A` pelo do seu recetor (`lsusb`) e os códigos `KEYBOARD_KEY_…` pelos valores de `MSC_SCAN`.
