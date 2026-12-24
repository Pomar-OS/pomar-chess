#!/usr/bin/env bash
# Xadrez do Pomar OS (o Xadrez do macOS), com tabuleiro e peças próprios. Idempotente.
#   /usr/local/bin/macbook-xadrez                          o app
#   /usr/local/share/pomar/xadrez/{regras,motor,desenho}.py regras, motor próprio (UCI) e desenho
#   /usr/local/share/applications/macbook-xadrez.desktop e o ícone em hicolor
# O Stockfish (apt: stockfish) é opcional: com ele, é o adversário invisível (1 thread, tempo curto por lance);
# sem ele, joga o motor próprio. Quem instala o pacote é o 75-macos.sh (ver INTEGRAR.md).
# Os dados de cada usuário (~/.config/macbook-xadrez.json, ~/.local/share/pomar/xadrez) ficam ao remover.
# Uso (root): instalar.sh [usuário]        instalar.sh --remover
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
APPS=/usr/local/share/applications
ICO=/usr/local/share/icons/hicolor/scalable/apps
LIB=/usr/local/share/pomar/xadrez
if [ "${1:-}" = --remover ]; then
  rm -rf /usr/local/bin/macbook-xadrez "$LIB" "$APPS/macbook-xadrez.desktop" "$ICO/macbook-xadrez.svg"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "xadrez: removido (as partidas e preferências dos usuários ficam)"; exit 0
fi
install -Dm755 "$AQUI/xadrez.py" /usr/local/bin/macbook-xadrez
for m in regras motor desenho; do install -Dm644 "$AQUI/$m.py" "$LIB/$m.py"; done
install -Dm644 "$AQUI/macbook-xadrez.desktop" "$APPS/macbook-xadrez.desktop"
install -Dm644 "$AQUI/macbook-xadrez.svg" "$ICO/macbook-xadrez.svg"
python3 -m py_compile /usr/local/bin/macbook-xadrez "$LIB"/regras.py "$LIB"/motor.py "$LIB"/desenho.py
rm -rf /usr/local/bin/__pycache__
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database "$APPS" 2>/dev/null || true
echo "xadrez: instalado"
