[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Chess

The macOS Chess app: play the computer or another person, on a board and pieces we drew ourselves.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Xadrez**).

![Chess](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/xadrez.webp)

## What it does

- 2D board in Wood, Marble, Slate or Classic, with animated pieces; click or drag to move
- New Game (⌘N): White and Black as a person or the computer, strength from Easy to Hard and an optional clock
- Game Log (⌘L) in figurine algebraic notation, captured pieces and whose turn it is
- Take back and redo moves (⌘Z/⇧⌘Z), Show Hint (⇧⌘H), Show Last Move and Rotate Board (⌘R)
- Every rule: check, mate, stalemate, repetition, 50 moves, insufficient material, promotion, castling and en passant
- Open and save games as PGN, copy the position as FEN; offer a draw, resign and spoken moves
- The computer is Stockfish, kept light (1 thread and little time per move), or our own engine when it is missing

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘N | new game |
| ⌘Z / ⇧⌘Z | take back / redo move |
| ⇧⌘H | show hint |
| ⇧⌘L | show last move |
| ⌘R | rotate board |
| ⌘L | game log |
| ⌘O / ⌘S | open / save PGN |
| ⇧⌘C | copy FEN |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

