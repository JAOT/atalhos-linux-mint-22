#!/usr/bin/env bash
# Instala os atalhos de teclado.
#   ./instalar.sh                    instala todas as ferramentas
#   ./instalar.sh captura            instala só as indicadas
#   ./instalar.sh --lista            mostra as ferramentas disponíveis
# Cada ferramenta está numa pasta própria com o seu instalar.sh.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

disponiveis=()
for d in "$DIR"/*/; do
    [ -f "$d/instalar.sh" ] || continue
    disponiveis+=("$(basename "$d")")
done

if [ "${1:-}" = "--lista" ] || [ "${1:-}" = "-l" ]; then
    printf '%s\n' "${disponiveis[@]}"
    exit 0
fi

if [ $# -gt 0 ]; then
    escolhidas=("$@")
    for f in "${escolhidas[@]}"; do
        f="${f%/}"
        if [ ! -f "$DIR/$f/instalar.sh" ]; then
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
    echo
    echo "######## $f ########"
    bash "$DIR/$f/instalar.sh"
done

echo
echo "Instalado: ${escolhidas[*]}"
