🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Xadrez

O Xadrez do macOS: jogue contra o computador ou contra outra pessoa, com tabuleiro e peças desenhados por nós.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Xadrez](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/xadrez.webp)

## O que faz

- Tabuleiro 2D em Madeira, Mármore, Ardósia ou Clássico, com peças animadas; clicar ou arrastar para jogar
- Novo Jogo (⌘N): Brancas e Pretas como pessoa ou computador, força de Fácil a Difícil e relógio opcional
- Registro de Lances (⌘L) em notação algébrica com figuras, peças capturadas e de quem é a vez
- Desfazer e refazer lances (⌘Z/⇧⌘Z), Pedir Dica (⇧⌘H), Mostrar Último Lance e Girar Tabuleiro (⌘R)
- Todas as regras: xeque, mate, afogamento, repetição, 50 lances, material insuficiente, promoção, roque e en passant
- Abrir e salvar partidas em PGN, copiar a posição em FEN; oferecer empate, abandonar e narração dos lances
- O computador é o Stockfish, leve (1 thread e pouco tempo por lance), ou o motor próprio quando ele falta

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘N | novo jogo |
| ⌘Z / ⇧⌘Z | desfazer / refazer lance |
| ⇧⌘H | pedir dica |
| ⇧⌘L | mostrar último lance |
| ⌘R | girar tabuleiro |
| ⌘L | registro de lances |
| ⌘O / ⌘S | abrir / salvar PGN |
| ⇧⌘C | copiar FEN |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

