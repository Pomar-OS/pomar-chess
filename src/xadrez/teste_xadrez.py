#!/usr/bin/env python3
"""Testes do Xadrez, sem tela (offscreen), com HOME falso.
Uso: python3 teste_xadrez.py [caminho/do/xadrez]     SO=trecho filtra os casos; DEPURAR=1 mostra o erro inteiro."""
import os
import shutil
import sys
import tempfile
import time
import traceback
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['MACBOOK_APARENCIA'] = 'escuro'
os.environ['XADREZ_MOTOR'] = 'proprio'          # os testes não dependem do Stockfish
BASE = Path(tempfile.mkdtemp(prefix='teste-xadrez-'))
os.environ['HOME'] = str(BASE)
os.environ['XDG_CONFIG_HOME'] = str(BASE / 'config')
os.environ['XDG_DATA_HOME'] = str(BASE / 'dados')
AQUI = Path(__file__).resolve().parent
APP = Path(sys.argv[1] if len(sys.argv) > 1 else AQUI / 'xadrez.py')
for p in (str(AQUI), '/usr/local/share/pomar/xadrez'):
    if os.path.isfile(os.path.join(p, 'regras.py')):
        sys.path.insert(0, p)
        break
import regras as R      # noqa: E402
import motor as M       # noqa: E402

KIWIPETE = 'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1'
casos = []


def caso(f):
    casos.append(f)
    return f


def igual(a, b, msg=''):
    assert a == b, f'{msg} esperado {b!r}, veio {a!r}'


def partida(lances, fen=R.INICIAL):
    p = R.Partida(fen)
    for s in lances.split():
        p.jogar_san(s)
    return p


# ---------------------------------------------------------------- perft

@caso
def perft_posicao_inicial():
    p = R.Posicao.de_fen()
    igual([R.perft(p, d) for d in (1, 2, 3)], [20, 400, 8902])


@caso
def perft_kiwipete():
    p = R.Posicao.de_fen(KIWIPETE)
    igual([R.perft(p, d) for d in (1, 2)], [48, 2039])


@caso
def perft_posicoes_traicoeiras():
    # posição 3 (en passant e cravadas), 4 (promoções e roques) e 5 do Chess Programming Wiki
    igual([R.perft(R.Posicao.de_fen('8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1'), d) for d in (1, 2, 3)],
          [14, 191, 2812])
    igual([R.perft(R.Posicao.de_fen('r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1'), d)
           for d in (1, 2)], [6, 264])
    igual([R.perft(R.Posicao.de_fen('rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8'), d)
           for d in (1, 2)], [44, 1486])


# ---------------------------------------------------------------- lances especiais

@caso
def roque_pequeno_e_grande():
    p = R.Partida('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1')
    igual(p.jogar_san('O-O'), 'O-O')
    igual(p.pos.tab[R.casa('g1')], 'K')
    igual(p.pos.tab[R.casa('f1')], 'R')
    igual(p.jogar_san('0-0-0'), 'O-O-O')
    igual(p.pos.tab[R.casa('c8')], 'k')
    igual(p.pos.tab[R.casa('d8')], 'r')
    igual(p.pos.roque, '')


@caso
def roque_proibido_em_xeque_e_por_casa_atacada():
    pos = R.Posicao.de_fen('r3k2r/8/8/8/4r3/8/8/R3K2R w KQkq - 0 1')       # rei em xeque
    assert not any(pos.e_roque(l) for l in pos.lances_legais())
    pos = R.Posicao.de_fen('r3k2r/8/8/8/5r2/8/8/R3K2R w KQkq - 0 1')       # f1 atacada
    sans = {pos.san(l) for l in pos.lances_legais()}
    assert 'O-O' not in sans and 'O-O-O' in sans, sans
    # torre capturada perde o direito
    p = R.Partida('r3k2r/8/8/8/8/8/6b1/R3K2R b KQkq - 0 1')
    p.jogar_san('Bxh1')
    igual(p.pos.roque, 'Qkq')


@caso
def en_passant():
    p = partida('e4 a6 e5 d5')
    igual(R.nome_casa(p.pos.ep), 'd6')
    igual(p.jogar_san('exd6'), 'exd6')
    igual(p.pos.tab[R.casa('d5')], None)
    igual(p.pos.tab[R.casa('d6')], 'P')
    # en passant que deixaria o rei em xeque (cravada na fileira) é ilegal
    pos = R.Posicao.de_fen('8/8/8/K2pP2r/8/8/8/7k w - d6 0 1')
    assert 'exd6' not in {pos.san(l) for l in pos.lances_legais()}


@caso
def promocao_e_subpromocao():
    p = R.Partida('8/P7/8/8/8/8/6k1/4K3 w - - 0 1')
    pos = p.pos
    assert pos.precisa_promocao(R.casa('a7'), R.casa('a8'))
    igual(len([l for l in pos.lances_legais() if l.de == R.casa('a7')]), 4)
    igual(p.jogar_san('a8=N'), 'a8=N')
    igual(p.pos.tab[R.casa('a8')], 'N')
    p.desfazer()
    igual(p.jogar_san('a8Q'), 'a8=Q+')


@caso
def san_desambiguacao_e_xeques():
    pos = R.Posicao.de_fen('4k3/8/8/8/8/2N3N1/8/4K3 w - - 0 1')
    sans = {pos.san(l) for l in pos.lances_legais()}
    assert 'Nce4' in sans and 'Nge4' in sans, sans
    pos = R.Posicao.de_fen('4k3/8/8/8/R7/8/8/R3K3 w - - 0 1')
    sans = {pos.san(l) for l in pos.lances_legais()}
    assert 'R1a2' in sans and 'R4a2' in sans, sans
    p = partida('f3 e5 g4')
    igual(p.jogar_san('Qh4#'), 'Qh4#')


# ---------------------------------------------------------------- fim de jogo

@caso
def xeque_mate():
    p = partida('e4 e5 Bc4 Nc6 Qh5 Nf6 Qxf7#')
    igual(p.estado(), ('1-0', 'mate'))
    assert p.terminada() and not p.pode_refazer()
    try:
        p.jogar_san('Ke7')
        raise AssertionError('jogou depois do mate')
    except ValueError:
        pass


@caso
def afogamento():
    p = R.Partida('7k/5Q2/6K1/8/8/8/8/8 w - - 0 1')
    p.jogar_san('Qf6')                               # não é afogamento ainda
    assert p.estado() is None
    p = R.Partida('7k/8/6KQ/8/8/8/8/8 b - - 0 1')
    assert p.estado() is None
    p = R.Partida('k7/2Q5/1K6/8/8/8/8/8 b - - 0 1')
    igual(p.estado(), ('1/2-1/2', 'afogamento'))


@caso
def repeticao_tripla():
    p = partida('Nf3 Nf6 Ng1 Ng8 Nf3 Nf6 Ng1')
    assert p.estado() is None
    p.jogar_san('Ng8')
    igual(p.estado(), ('1/2-1/2', 'repeticao'))
    p.desfazer()
    assert p.estado() is None


@caso
def regra_dos_50_lances():
    p = R.Partida('4k3/8/8/8/8/8/8/R3K3 w - - 99 80')
    assert p.estado() is None
    p.jogar_san('Ra2')
    igual(p.estado(), ('1/2-1/2', 'cinquenta'))


@caso
def material_insuficiente():
    for fen, esperado in (('4k3/8/8/8/8/8/8/4K3 w - - 0 1', True),
                          ('4k3/8/8/8/8/8/8/2B1K3 w - - 0 1', True),
                          ('4k3/8/8/8/8/8/8/1N2K3 w - - 0 1', True),
                          ('2b1k3/8/8/8/8/8/8/2B1K3 w - - 0 1', False),     # bispos em cores diferentes
                          ('3bk3/8/8/8/8/8/8/2B1K3 w - - 0 1', True),       # mesma cor
                          ('4k3/8/8/8/8/8/8/1NN1K3 w - - 0 1', False),
                          ('4k3/8/8/8/8/8/4P3/4K3 w - - 0 1', False)):
        igual(R.Posicao.de_fen(fen).material_insuficiente(), esperado, fen)
    p = R.Partida('4k3/8/8/8/8/8/3r4/4K3 w - - 0 1')
    p.jogar_san('Kxd2')
    igual(p.estado(), ('1/2-1/2', 'material'))


# ---------------------------------------------------------------- FEN, PGN, desfazer

@caso
def fen_ida_e_volta():
    for fen in (R.INICIAL, KIWIPETE, '8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1',
                'rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3'):
        igual(R.Posicao.de_fen(fen).fen(), fen)
    for ruim in ('8/8/8 w - - 0 1', 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNX w KQkq - 0 1',
                 '8/8/8/8/8/8/8/8 w - - 0 1'):
        try:
            R.Posicao.de_fen(ruim)
            raise AssertionError(f'aceitou {ruim}')
        except R.ErroFEN:
            pass


@caso
def pgn_ida_e_volta():
    p = partida('e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Na5 Bc2 c5 d4 Qc7')
    p.tags['White'] = 'Ana'
    texto = p.pgn()
    assert '[White "Ana"]' in texto and '1. e4 e5 2. Nf3' in texto and texto.rstrip().endswith('*'), texto
    q = R.Partida.de_pgn(texto)
    igual(q.sans, p.sans)
    igual(q.pos.fen(), p.pos.fen())
    igual(q.tags['White'], 'Ana')
    # comentários, variantes, NAGs e resultado
    q = R.Partida.de_pgn('[Event "x"]\n\n1. e4 {bom} e5 (1... c5 2. Nf3) 2. Qh5?! $2 Nc6 3. Bc4 Nf6?? 4. Qxf7# 1-0')
    igual(q.estado(), ('1-0', 'mate'))
    # partida de posição montada e abandono
    p = R.Partida('4k3/8/8/8/8/8/8/R3K3 b - - 0 40')
    p.jogar_san('Kd7')
    p.encerrar('1-0', 'abandono')
    texto = p.pgn()
    assert '[FEN "4k3/8/8/8/8/8/8/R3K3 b - - 0 40"]' in texto and '40... Kd7' in texto, texto
    q = R.Partida.de_pgn(texto)
    igual(q.estado(), ('1-0', 'abandono'))
    try:
        R.Partida.de_pgn('1. e4 e5 2. Ke3 Ke6 3. Qz9')
        raise AssertionError('aceitou um lance inválido')
    except R.ErroPGN:
        pass


@caso
def desfazer_e_refazer():
    p = partida('e4 e5 Nf3')
    fen = p.pos.fen()
    igual(p.desfazer(), R.Lance(R.casa('g1'), R.casa('f3')))
    p.desfazer()
    igual(len(p.sans), 1)
    assert p.pode_refazer()
    p.refazer()
    p.refazer()
    igual(p.pos.fen(), fen)
    assert not p.pode_refazer()
    p.desfazer()
    p.jogar_san('Nc3')                                # lance novo apaga o refazer
    assert not p.pode_refazer()
    igual(p.sans, ['e4', 'e5', 'Nc3'])


@caso
def capturadas_e_vantagem():
    p = partida('e4 d5 exd5 Qxd5 Nc3 Qa5 Nd5 Qxd2+ Qxd2')
    c = p.capturadas()
    igual(c['b'], ['q', 'p'])
    igual(c['w'], ['P', 'P'])
    igual(p.vantagem(), 8)


# ---------------------------------------------------------------- motor

@caso
def motor_proprio_rapido_e_legal():
    pos = R.Posicao.de_fen(KIWIPETE)
    for nivel in (1, 5, 10):
        t = time.monotonic()
        l = M.melhor_lance(pos, nivel, limite_s=0.6)
        assert l in pos.lances_legais(), l
        assert time.monotonic() - t < 2.0, f'nível {nivel} demorou {time.monotonic() - t:.2f}s'
    # acha o mate em 1 e não entrega a dama
    pos = R.Posicao.de_fen('6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1')
    igual(pos.san(M.melhor_lance(pos, 8)), 'Ra8#')
    pos = R.Posicao.de_fen('4k3/8/8/3p4/8/2Q5/8/4K3 w - - 0 1')
    assert pos.san(M.melhor_lance(pos, 8)) not in ('Qc4', 'Qc6', 'Qe5')      # casas atacadas pelo peão
    igual(M.melhor_lance(R.Posicao.de_fen('k7/2Q5/1K6/8/8/8/8/8 b - - 0 1')), None)


@caso
def motor_proprio_fala_uci():
    c = M.ClienteUCI([sys.executable, str(Path(M.__file__)), '--uci'], 'Pomar')
    try:
        u = c.pensar(R.INICIAL, ['e2e4'], skill=4, prof=2, ms=300)
        pos = R.Posicao.de_fen().jogar(R.de_uci('e2e4'))
        assert R.de_uci(u) in pos.lances_legais(), u
    finally:
        c.fechar()


FALSO = r'''
import sys
vistos = []
for linha in sys.stdin:
    linha = linha.strip()
    vistos.append(linha)
    if linha == 'uci':
        print('id name Falso'); print('uciok', flush=True)
    elif linha == 'isready':
        print('readyok', flush=True)
    elif linha.startswith('go'):
        with open(sys.argv[1], 'w') as f:
            f.write('\n'.join(vistos))
        print('info depth 1 score cp 10'); print('bestmove g1f3 ponder d7d5', flush=True)
    elif linha == 'quit':
        break
'''


@caso
def cliente_uci_com_motor_falso():
    script = BASE / 'falso.py'
    script.write_text(FALSO)
    log = BASE / 'falso.log'
    c = M.ClienteUCI([sys.executable, str(script), str(log)], 'Falso')
    try:
        igual(c.pensar(R.INICIAL, ['e2e4', 'e7e5'], skill=7, prof=5, ms=200), 'g1f3')
        vistos = log.read_text().splitlines()
        for esperado in ('setoption name Threads value 1', 'setoption name Hash value 16',
                         'setoption name Skill Level value 7',
                         f'position fen {R.INICIAL} moves e2e4 e7e5', 'go depth 5 movetime 200'):
            assert esperado in vistos, (esperado, vistos)
        # segunda vez: não repete o Skill Level
        c.pensar(R.INICIAL, [], skill=7, prof=None, ms=100)
        vistos = log.read_text().splitlines()
        igual(vistos.count('setoption name Skill Level value 7'), 1)
        assert 'go movetime 100' in vistos
    finally:
        c.fechar()
    # motor que não existe: erro claro, sem travar
    c = M.ClienteUCI(['/nao/existe/stockfish'], 'Stockfish')
    try:
        c.pensar(R.INICIAL, [])
        raise AssertionError('não deu erro')
    except M.ErroMotor:
        pass


@caso
def escolha_do_motor():
    os.environ['XADREZ_MOTOR'] = 'proprio'
    cmd, nome = M.comando_motor()
    igual(nome, 'Pomar')
    assert cmd[-1] == '--uci'
    igual(sorted(M.NIVEIS), list(range(1, 11)))
    assert all(0 <= s <= 20 and ms <= 1500 for s, _, ms in M.NIVEIS.values())


# ---------------------------------------------------------------- interface

_app = None


def janela():
    global _app
    from PyQt5.QtWidgets import QApplication
    spec = spec_from_loader('xadrez_app', SourceFileLoader('xadrez_app', str(APP)))
    X = module_from_spec(spec)
    spec.loader.exec_module(X)
    if _app is None:
        _app = QApplication.instance() or QApplication(['teste'])
    return _app, X


def esperar(cond, s=8.0):
    fim = time.monotonic() + s
    while time.monotonic() < fim:
        _app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


@caso
def interface_monta_e_joga():
    app, X = janela()
    j = X.Xadrez(restaurar=False)
    j.resize(1000, 720)
    j.show()
    j.comecar({'w': 'humano', 'b': 'humano'}, 3, 0)
    igual(j.status.text(), 'Vez das Brancas')
    # clicar e2 e depois e4
    from PyQt5.QtCore import QPoint
    from PyQt5.QtTest import QTest
    t = j.tab
    QTest.mouseClick(t, Qt_().LeftButton, pos=t.ret_casa(R.casa('e2')).center().toPoint())
    igual(sorted(t.alvos), [R.casa('e3'), R.casa('e4')])
    QTest.mouseClick(t, Qt_().LeftButton, pos=t.ret_casa(R.casa('e4')).center().toPoint())
    igual(j.partida.sans, ['e4'])
    igual(j.status.text(), 'Vez das Pretas')
    igual(j.registro.sans, ['e4'])
    # arrastar e7 → e5
    QTest.mousePress(t, Qt_().LeftButton, pos=t.ret_casa(R.casa('e7')).center().toPoint())
    QTest.mouseMove(t, t.ret_casa(R.casa('e6')).center().toPoint())
    QTest.mouseRelease(t, Qt_().LeftButton, pos=t.ret_casa(R.casa('e5')).center().toPoint())
    igual(j.partida.sans, ['e4', 'e5'])
    # girar, desfazer/refazer, menus
    j.girar()
    assert t.girado and t.casa_em(t.ret_casa(R.casa('a1')).center()) == R.casa('a1')
    j.desfazer()
    igual(j.partida.sans, ['e4'])
    j.refazer()
    igual(j.partida.sans, ['e4', 'e5'])
    menus = [a.text() for a in j.menuBar().actions()]
    igual(menus, ['Arquivo', 'Editar', 'Jogo', 'Visualizar', 'Janela'])
    atalhos = {a.text(): a.shortcut().toString() for a in j.actions()}
    for nome, at in (('Novo Jogo…', 'Ctrl+N'), ('Desfazer Lance', 'Ctrl+Z'), ('Refazer Lance', 'Ctrl+Shift+Z'),
                     ('Pedir Dica', 'Ctrl+Shift+H'), ('Girar Tabuleiro', 'Ctrl+R'),
                     ('Mostrar Registro de Lances', 'Ctrl+L'), ('Salvar', 'Ctrl+S'), ('Abrir…', 'Ctrl+O')):
        igual(atalhos.get(nome), at, nome)
    # ⌘⇧C/⌘V também como o keyd os entregaria pela camada [cmd] (Ctrl+Shift+Insert, Shift+Insert)
    todos = {a.text(): [k.toString() for k in a.shortcuts()] for a in j.actions()}
    igual(todos['Copiar FEN'], ['Ctrl+Shift+C', 'Ctrl+Shift+Ins'])
    igual(todos['Colar Posição ou Partida'], ['Ctrl+V', 'Shift+Ins'])
    j.alternar_registro()
    assert not j.painel.isVisible()
    j.alternar_registro()
    for k, _ in X.D.ESTILOS:
        j.definir_estilo(k)
        j.grab()
    j.close()


def Qt_():
    from PyQt5.QtCore import Qt
    return Qt


@caso
def interface_promocao_pelo_seletor():
    app, X = janela()
    j = X.Xadrez(restaurar=False)
    j.show()
    j.carregar(R.Partida('8/P7/8/8/8/8/6k1/4K3 w - - 0 1'))
    t = j.tab
    t._tentar(R.casa('a7'), R.casa('a8'), True)
    assert t.promo is not None
    itens = t._ret_promo()
    igual([k for k, _ in itens], ['q', 'n', 'r', 'b'])
    from PyQt5.QtTest import QTest
    QTest.mouseClick(t, Qt_().LeftButton, pos=dict(itens)['n'].center().toPoint())
    igual(j.partida.sans, ['a8=N'])
    j.close()


@caso
def interface_contra_o_computador_e_desfazer():
    app, X = janela()
    j = X.Xadrez(restaurar=False)
    j.show()
    j.comecar({'w': 'humano', 'b': 'computador'}, 1, 0)
    j.fazer_lance(j.partida.pos.lance_de_san('e4'))
    assert esperar(lambda: len(j.partida.lances) == 2, 15), 'o computador não jogou'
    assert j.tab.interativo
    j.desfazer()                                     # volta os dois lances: é a vez da pessoa de novo
    igual(len(j.partida.lances), 0)
    j.refazer()
    igual(len(j.partida.lances), 2)
    # dica
    j.pedir_dica()
    assert esperar(lambda: j.tab.dica is not None, 15), 'sem dica'
    assert j.tab.dica in j.partida.pos.lances_legais()
    assert j.substatus.text().startswith('Dica: ')
    # computador de Brancas: o tabuleiro gira para a pessoa
    j.comecar({'w': 'computador', 'b': 'humano'}, 1, 0)
    assert j.tab.girado
    assert esperar(lambda: len(j.partida.lances) == 1, 15)
    j.close()


@caso
def interface_folha_novo_jogo_e_relogio():
    app, X = janela()
    j = X.Xadrez(restaurar=False)
    j.show()
    f = j.novo_jogo()
    assert f.isVisible()
    j._segs_novo['w'].definir('humano')
    j._segs_novo['b'].definir('humano')
    j._slider_novo.setValue(7)
    j._relogio_novo.setCurrentIndex(2)             # 5 minutos
    f._clicou(f.padrao)
    igual(j.jogadores, {'w': 'humano', 'b': 'humano'})
    igual(j.nivel, 7)
    igual(j.tempos, {'w': 300.0, 'b': 300.0})
    esperar(lambda: False, 0.3)
    assert j.tempos['w'] < 300, 'o relógio das Brancas não andou'
    j.tempos['w'] = 0.05
    assert esperar(lambda: j.partida.terminada(), 3)
    igual(j.partida.estado(), ('0-1', 'tempo'))
    assert j.faixa.isVisible()
    j.close()


@caso
def interface_mate_mostra_a_faixa_e_salva_pgn():
    app, X = janela()
    j = X.Xadrez(restaurar=False)
    j.show()
    j.comecar({'w': 'humano', 'b': 'humano'}, 3, 0)
    for s in 'e4 e5 Bc4 Nc6 Qh5 Nf6 Qxf7#'.split():
        j.fazer_lance(j.partida.pos.lance_de_san(s), False)
    assert j.faixa.isVisible()
    igual(j.faixa.titulo, 'Xeque-mate')
    igual(j.faixa.sub, 'As Brancas vencem')
    assert not j.tab.interativo
    arq = BASE / 'mate.pgn'
    assert j.gravar(str(arq))
    assert '1-0' in arq.read_text()
    j2 = X.Xadrez(restaurar=False)
    assert j2.abrir_arquivo(str(arq))
    igual(j2.partida.estado(), ('1-0', 'mate'))
    j2.copiar_fen()
    igual(_app.clipboard().text(), j.partida.pos.fen())
    j.close()
    j2.close()


@caso
def interface_guarda_a_partida_e_abandono():
    app, X = janela()
    j = X.Xadrez(restaurar=False)
    j.show()
    j.comecar({'w': 'humano', 'b': 'humano'}, 3, 0)
    for s in 'd4 d5 c4'.split():
        j.fazer_lance(j.partida.pos.lance_de_san(s), False)
    j.close()
    assert os.path.isfile(X.ATUAL)
    j = X.Xadrez()
    j.show()
    igual(j.partida.sans, ['d4', 'd5', 'c4'])
    j.terminar('1-0', 'abandono')
    assert j.faixa.isVisible() and j.faixa.titulo == 'Abandono'
    j.close()
    assert not os.path.isfile(X.ATUAL)


@caso
def aparencia_clara_e_escura_e_fala():
    app, X = janela()
    os.environ['MACBOOK_APARENCIA'] = 'claro'
    j = X.Xadrez(restaurar=False)
    assert not j.escuro and j.cores.fundo.lightness() > 200
    j.close()
    os.environ['MACBOOK_APARENCIA'] = 'escuro'
    j = X.Xadrez(restaurar=False)
    assert j.escuro and j.cores.fundo.lightness() < 60
    j.grab()
    assert not j.a_narrar.isChecked()             # narração desligada por padrão
    j.close()
    igual(X.fala_do_lance('Nxf3+'), 'Cavalo captura f3, xeque')
    igual(X.fala_do_lance('e8=Q#'), 'Peão e8, promove a Dama, xeque-mate')
    igual(X.fala_do_lance('O-O-O'), 'Roque grande')
    igual(X.texto_relogio(65), '1:05')
    igual(X.texto_relogio(4.25), '0:04,2')


def main():
    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        t = time.monotonic()
        try:
            c()
            ok += 1
            print(f'OK    xadrez: {c.__name__.replace("_", " ")}  ({time.monotonic() - t:.1f}s)')
        except Exception as e:
            print(f'FALHA xadrez: {c.__name__.replace("_", " ")}\n        → {e}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Xadrez: {ok}/{len(sel)} OK')
    shutil.rmtree(BASE, ignore_errors=True)
    return 0 if ok == len(sel) else 1


if __name__ == '__main__':
    sys.exit(main())
