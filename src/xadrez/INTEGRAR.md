# Integrar: Xadrez (o Xadrez do macOS)

Tudo está em `scripts/remote/arquivos/xadrez/`. Fora desta pasta nada foi alterado.

## 0. Marca

Chave nova `xadrez` (o app lê `marca.nome('xadrez', 'Xadrez')`): nos dois pacotes o nome é o mesmo.

`marca/pomar/nomes` e `marca/apple/nomes`:

```
xadrez=Xadrez
xadrez.genero=m
xadrez.en=Chess
```

e em `comum/marca.py`, `PADRAO`: `'xadrez': 'Xadrez', 'xadrez.genero': 'm',` (o teste da marca confere que o
PADRAO é igual a `marca/pomar/nomes`).

## 1. Instalação (75-macos.sh)

Depois dos apps do macOS (antes do bloco "Marca", que reescreve os nomes dos .desktop):

```bash
# Xadrez (o Xadrez do macOS). O Stockfish é só o motor invisível (1 thread, tempo curto); sem ele joga o motor próprio
apt_i stockfish || aviso "Stockfish não instalado (o Xadrez usa o motor próprio)"
bash "$ARQ/xadrez/instalar.sh" "$DESKTOP_USER" || aviso "Xadrez não instalado"
```

No bloco `--remover`:

```bash
  bash "$ARQ/xadrez/instalar.sh" --remover || true
```

Pacotes: `stockfish` (universe, 16-1build1 no 24.04; ~1 MB + rede neural ~40 MB, binário em `/usr/games/stockfish`).
Opcional: `speech-dispatcher` para Jogo ▸ Narrar Lances (sem ele o item fica desativado). Sem `python3-chess`.

## 2. Apps (Launchpad)

O .desktop tem `Categories=Game;BoardGame;` e o `launchpad.py` já põe `Game` na pasta **Jogos** (NOMES_PASTA).
Se quiser fixar, em `macos/launchpad.py`, `MAPA`:

```python
    'macbook-xadrez.desktop': JOGOS,
```

## 3. Testes (85-testes.sh)

```bash
teste_app "Xadrez"               xadrez/teste_xadrez.py   /usr/local/bin/macbook-xadrez
chk "Xadrez: Stockfish como motor" "test -x /usr/games/stockfish"
chk "Xadrez nos Apps (Jogos)"    "grep -q '^Categories=Game' /usr/local/share/applications/macbook-xadrez.desktop"
```

Capturas (bloco `app ...`):

```bash
  app 60-xadrez                  macbook-xadrez --sem-restaurar --lances "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d4 exd4 cxd4 Bb4+ Bd2 Bxd2+ Nbxd2 d5 exd5 Nxd5 Qb3 Nce7 O-O O-O"
  app 60b-xadrez-novo-jogo       macbook-xadrez --sem-restaurar --estilo marmore --novo
  app 60c-xadrez-xeque-mate      macbook-xadrez --lances "e4 e5 Bc4 Nc6 Qh5 Nf6 Qxf7#"
  app 60d-xadrez-dica            macbook-xadrez --estilo ardosia --dica --lances "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6"
```

(`--lances` abre a partida sem tocar na partida guardada do usuário; `--estilo` fica gravado como preferência:
voltar com `--estilo madeira` no fim, se a captura rodar na conta real.)

## 4. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Xadrez próprio (`macbook-xadrez`, PyQt5) no lugar de um app de terceiros | O Xadrez do Mac não existe no Linux e os apps do KDE/GNOME (Knights, gnome-chess) não têm o visual nem a folha Novo Jogo do Mac. Tabuleiro, peças e figuras da notação desenhados por nós (QPainterPath), sem imagens de terceiros |
| 2026-12-24 | Stockfish (apt) só como motor invisível, por UCI, com 1 thread, 16 MB de hash e 60–1500 ms por lance; força pelo Skill Level 0–20 e pela profundidade | É o motor livre mais forte e leve do Ubuntu; limitado assim não pesa na CPU do MacBook. A legalidade dos lances vem sempre do nosso `regras.py` (testado por perft) |
| 2026-12-24 | Motor próprio (alfa-beta + quiescência, `motor.py --uci`) quando falta o Stockfish, também noutro processo | A janela nunca trava pensando; o mesmo cliente UCI serve aos dois |
| 2026-12-24 | Repetição tripla e 50 lances encerram a partida sozinhos (empate) | Como o Xadrez do Mac: ninguém precisa "reivindicar" o empate |
| 2026-12-24 | 2D apenas (sem tabuleiro 3D inclinado) | Leve para a Intel HD 3000; o 2D com sombra e moldura já fica próximo do visual do Mac |

## 5. scripts/publicar/apps.py

```python
    dict(repo='pomar-chess', nome='Xadrez', en='Chess', pagina='xadrez',
         papel='Xadrez', papel_en='Chess',
         fontes=['xadrez'], bin='macbook-xadrez',
         imagens=['xadrez', 'xadrez-novo-jogo', 'xadrez-xeque-mate', 'xadrez-dica'],
         resumo='O Xadrez do macOS: jogue contra o computador ou contra outra pessoa, com tabuleiro e peças desenhados por nós.',
         resumo_en='The macOS Chess app: play the computer or another person, on a board and pieces we drew ourselves.',
         itens=['Tabuleiro 2D em Madeira, Mármore, Ardósia ou Clássico, com peças animadas; clicar ou arrastar para jogar',
                'Novo Jogo (⌘N): Brancas e Pretas como pessoa ou computador, força de Fácil a Difícil e relógio opcional',
                'Registro de Lances (⌘L) em notação algébrica com figuras, peças capturadas e de quem é a vez',
                'Desfazer e refazer lances (⌘Z/⇧⌘Z), Pedir Dica (⇧⌘H), Mostrar Último Lance e Girar Tabuleiro (⌘R)',
                'Todas as regras: xeque, mate, afogamento, repetição, 50 lances, material insuficiente, promoção, roque e en passant',
                'Abrir e salvar partidas em PGN, copiar a posição em FEN; oferecer empate, abandonar e narração dos lances',
                'O computador é o Stockfish, leve (1 thread e pouco tempo por lance), ou o motor próprio quando ele falta'],
         itens_en=['2D board in Wood, Marble, Slate or Classic, with animated pieces; click or drag to move',
                   'New Game (⌘N): White and Black as a person or the computer, strength from Easy to Hard and an optional clock',
                   'Game Log (⌘L) in figurine algebraic notation, captured pieces and whose turn it is',
                   'Take back and redo moves (⌘Z/⇧⌘Z), Show Hint (⇧⌘H), Show Last Move and Rotate Board (⌘R)',
                   'Every rule: check, mate, stalemate, repetition, 50 moves, insufficient material, promotion, castling and en passant',
                   'Open and save games as PGN, copy the position as FEN; offer a draw, resign and spoken moves',
                   'The computer is Stockfish, kept light (1 thread and little time per move), or our own engine when it is missing'],
         atalhos=[('⌘N', 'novo jogo', 'new game'), ('⌘Z / ⇧⌘Z', 'desfazer / refazer lance', 'take back / redo move'),
                  ('⇧⌘H', 'pedir dica', 'show hint'), ('⇧⌘L', 'mostrar último lance', 'show last move'),
                  ('⌘R', 'girar tabuleiro', 'rotate board'), ('⌘L', 'registro de lances', 'game log'),
                  ('⌘O / ⌘S', 'abrir / salvar PGN', 'open / save PGN'), ('⇧⌘C', 'copiar FEN', 'copy FEN')]),
```

EQUIVALENCIAS (macOS → Pomar):

| pt | en |
|---|---|
| Xadrez → Xadrez (`macbook-xadrez`) | Chess → Xadrez (`macbook-xadrez`) |
| Xadrez ▸ Jogo ▸ Novo Jogo → Novo Jogo (⌘N), folha com jogadores, força e relógio | Chess ▸ Game ▸ New Game → Novo Jogo (⌘N), a sheet with players, strength and clock |
| Xadrez ▸ Lances ▸ Desfazer/Refazer, Mostrar Dica, Mostrar Último Lance → Editar ▸ Desfazer/Refazer Lance, Jogo ▸ Pedir Dica / Mostrar Último Lance | Chess ▸ Moves ▸ Take Back/Redo, Show Hint, Show Last Move → Editar ▸ Desfazer/Refazer Lance, Jogo ▸ Pedir Dica / Mostrar Último Lance |
| Xadrez ▸ Janela ▸ Registro do Jogo → Visualizar ▸ Registro de Lances (⌘L), na lateral | Chess ▸ Window ▸ Game Log → Visualizar ▸ Registro de Lances (⌘L), in a sidebar |
| Xadrez ▸ Ajustes ▸ estilo do tabuleiro e das peças → Visualizar ▸ Tabuleiro (Madeira, Mármore, Ardósia, Clássico) | Chess ▸ Settings ▸ board and piece style → Visualizar ▸ Tabuleiro (Wood, Marble, Slate, Classic) |
| Xadrez ▸ Ajustes ▸ Falar lances → Jogo ▸ Narrar Lances (spd-say) | Chess ▸ Settings ▸ Speak moves → Jogo ▸ Narrar Lances (spd-say) |

Capturas para as páginas (`docs/imagens/`): `xadrez.png` (meio de partida, claro), `xadrez-novo-jogo.png` (folha,
escuro, mármore), `xadrez-xeque-mate.png` (faixa do mate) e `xadrez-dica.png` (seta da dica, ardósia). As da VM
estão em `/tmp/claude-1000/s/123531634340/scratchpad/xadrez/vm-*.png` (sessão; refazer com as linhas do item 3).
