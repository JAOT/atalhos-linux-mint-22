#!/usr/bin/env bash
# Remove os atalhos de teclado.
#   ./desinstalar.sh                 remove todas as ferramentas
#   ./desinstalar.sh menu-rapido     remove só as indicadas
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

disponiveis=()
for d in "$DIR"/*/; do
    [ -f "$d/desinstalar.sh" ] || continue
    disponiveis+=("$(basename "$d")")
done

if [ $# -gt 0 ]; then
    escolhidas=("$@")
    for f in "${escolhidas[@]}"; do
        f="${f%/}"
        if [ ! -f "$DIR/$f/desinstalar.sh" ]; then
            echo "Ferramenta desconhecida: $f" >&2
            echo "Disponíveis: ${disponiveis[*]}" >&2
            exit 1
        fi
    done
else
    escolhidas=("${disponiveis[@]}")
fi

for f in "${escolhidas[@]}"; do
    f="${f%/}"
    echo "######## $f ########"
    bash "$DIR/$f/desinstalar.sh"
done
