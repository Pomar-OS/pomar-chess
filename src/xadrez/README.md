# Xadrez

O Xadrez do macOS (Sequoia/Tahoe) para o Pomar OS: mesma disposição e mesmo jeito de usar, com tabuleiro e peças
desenhados pelo próprio app (nenhuma imagem da Apple nem de terceiros).

- `xadrez.py` → `/usr/local/bin/macbook-xadrez`: a janela (PyQt5).
- `regras.py`: as regras (lances legais, SAN, FEN, PGN, xeque, mate, afogamento, repetição tripla, 50 lances,
  material insuficiente, promoção, roque, en passant). Conferido por perft.
- `motor.py`: o adversário. Usa o **Stockfish** (pacote `stockfish`, em `/usr/games`) por UCI, invisível e leve
  (1 thread, 16 MB, tempo curto por lance); sem ele, o motor próprio (alfa-beta) em outro processo, pelo mesmo UCI
  (`python3 motor.py --uci`). A legalidade vem sempre de `regras.py`.
- `desenho.py`: peças vetoriais (estilo Staunton) e tabuleiros Madeira, Mármore, Ardósia e Clássico, em cache.

## Uso

- Clicar na peça e na casa, ou arrastar. Pontos mostram os lances possíveis; o último lance fica realçado e o rei
  em xeque fica vermelho. Na promoção aparece a escolha Dama/Cavalo/Torre/Bispo.
- Jogo ▸ Novo Jogo (⌘N): Brancas e Pretas como Pessoa ou Computador, a força (Fácil…Difícil) e o relógio.
- Editar ▸ Desfazer/Refazer Lance (⌘Z/⇧⌘Z); contra o computador volta até a sua vez.
- Jogo ▸ Pedir Dica (⇧⌘H) desenha uma seta; Mostrar Último Lance (⇧⌘L) repete a animação.
- Oferecer Empate, Abandonar e Narrar Lances (spd-say, desligado por padrão).
- Visualizar ▸ Girar Tabuleiro (⌘R), Registro de Lances (⌘L), estilo do tabuleiro, coordenadas, animação.
- Arquivo ▸ Abrir/Salvar (⌘O/⌘S) em PGN; Editar ▸ Copiar FEN (⇧⌘C), Copiar PGN e Colar Posição ou Partida (⌘V).
- A partida em andamento é guardada ao fechar (`~/.local/share/pomar/xadrez/partida-atual.pgn`) e volta ao abrir.

Opções: `--novo`, `--dica`, `--estilo madeira|marmore|ardosia|classico`, `--fen FEN`, `--lances "e4 e5 …"`,
`--sem-restaurar`, `arquivo.pgn`. Claro/escuro seguem `~/.config/macbook-aparencia` (ou `MACBOOK_APARENCIA`).

## Testes

`python3 teste_xadrez.py [/usr/local/bin/macbook-xadrez]` (offscreen, HOME falso, motor próprio).
