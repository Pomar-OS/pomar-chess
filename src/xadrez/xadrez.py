#!/usr/bin/env python3
"""Xadrez: o Xadrez do macOS (Sequoia/Tahoe), com tabuleiro e peças desenhados pelo próprio app.

- Tabuleiro 2D com estilos Madeira, Mármore, Ardósia e Clássico; peças animadas; clicar ou arrastar para jogar.
- Jogo ▸ Novo Jogo (⌘N): uma folha com quem joga de Brancas e de Pretas (pessoa ou computador), a força do
  computador (Fácil…Difícil) e o relógio opcional.
- Registro de Lances (⌘L) na lateral, em notação algébrica com as figuras das peças; peças capturadas e de quem é a vez.
- Desfazer/Refazer (⌘Z/⇧⌘Z), Pedir Dica (⇧⌘H), Mostrar Último Lance, Girar Tabuleiro (⌘R), Abrir/Salvar PGN
  (⌘O/⌘S), copiar FEN/PGN, oferecer empate e abandonar; narração dos lances (spd-say), desligada por padrão.
- Regras em regras.py (xeque, mate, afogamento, repetição, 50 lances, material insuficiente, promoção, roque e
  en passant). O computador é o Stockfish (se instalado) ou o motor próprio, sempre noutro processo (motor.py).
Claro/escuro seguem ~/.config/macbook-aparencia. A partida em andamento é guardada ao fechar e volta ao abrir.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/xadrez', os.path.join(AQUI, '..', 'comum')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import regras as R                    # noqa: E402
import motor as M                     # noqa: E402
import desenho as D                   # noqa: E402

try:
    import macmenu
except ImportError:
    macmenu = None
try:
    import marca
except ImportError:
    marca = None
try:
    import som                        # comum/som.py: sons do sistema (Ajustes ▸ Som)
except ImportError:
    som = None
if som:
    som.ligar_beep()                  # QApplication.beep() toca o som de alerta escolhido

from PyQt5.QtCore import (QEasingCurve, QFileSystemWatcher, QObject, QPoint, QPointF, QPropertyAnimation,  # noqa
                          QRectF, QSize, QStandardPaths, QTimer, QVariantAnimation, Qt, pyqtSignal)
from PyQt5.QtGui import (QColor, QFont, QFontMetricsF, QIcon, QKeySequence, QPainter, QPainterPath,  # noqa
                         QPalette, QPen, QPolygonF, QRadialGradient)
from PyQt5.QtWidgets import (QAction, QActionGroup, QApplication, QComboBox, QFileDialog, QGridLayout,  # noqa
                             QHBoxLayout, QLabel, QMainWindow, QPushButton, QScrollArea, QSlider, QVBoxLayout,
                             QWidget)

__version__ = '1.0.0'
CONF_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
CONFIG = os.path.join(CONF_DIR, 'macbook-xadrez.json')
APARENCIA = os.path.join(CONF_DIR, 'macbook-aparencia')
DADOS = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'pomar', 'xadrez')
ATUAL = os.path.join(DADOS, 'partida-atual.pgn')
NOME_COR = {'w': 'Brancas', 'b': 'Pretas'}
RELOGIOS = [('Sem relógio', 0, 0), ('3 minutos', 180, 0), ('5 minutos', 300, 0), ('10 minutos', 600, 0),
            ('15 min + 10 s', 900, 10), ('30 minutos', 1800, 0)]


def nome_app():
    return marca.nome('xadrez', 'Xadrez') if marca else 'Xadrez'


# ---------------------------------------------------------------- aparência

def tema_escuro():
    """MACBOOK_APARENCIA (testes e capturas) > ~/.config/macbook-aparencia > paleta do sistema."""
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


class Cores:
    def __init__(self, escuro):
        self.escuro = escuro
        if escuro:
            self.fundo, self.painel, self.cartao = QColor('#1d1d1f'), QColor('#252527'), QColor('#2f2f32')
            self.texto, self.sub, self.linha = QColor('#f2f2f7'), QColor('#98989d'), QColor(255, 255, 255, 26)
            self.destaque, self.controle = QColor('#0a84ff'), QColor('#3a3a3d')
            self.folha = QColor('#2c2c2e')
        else:
            self.fundo, self.painel, self.cartao = QColor('#e8e8ea'), QColor('#f5f5f7'), QColor('#ffffff')
            self.texto, self.sub, self.linha = QColor('#1d1d1f'), QColor('#6e6e73'), QColor(0, 0, 0, 22)
            self.destaque, self.controle = QColor('#007aff'), QColor('#e3e3e7')
            self.folha = QColor('#f6f6f8')


def css(c):
    return f'rgba({c.red()},{c.green()},{c.blue()},{c.alpha() / 255:.3f})'


def paleta(c):
    p = QPalette()
    p.setColor(QPalette.Window, c.fundo)
    p.setColor(QPalette.WindowText, c.texto)
    p.setColor(QPalette.Base, c.cartao)
    p.setColor(QPalette.AlternateBase, c.painel)
    p.setColor(QPalette.Text, c.texto)
    p.setColor(QPalette.Button, c.controle)
    p.setColor(QPalette.ButtonText, c.texto)
    p.setColor(QPalette.Highlight, c.destaque)
    p.setColor(QPalette.HighlightedText, QColor('white'))
    p.setColor(QPalette.ToolTipBase, c.cartao)
    p.setColor(QPalette.ToolTipText, c.texto)
    for papel in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, papel, c.sub)
    return p


def fonte(px, peso=QFont.Normal, base=None):
    f = QFont(base or QApplication.font())
    f.setPixelSize(px)
    f.setWeight(peso)
    return f


def texto_relogio(s):
    if s is None:
        return ''
    s = max(0.0, s)
    if s < 10:
        return f'0:{s:04.1f}'.replace('.', ',')
    s = int(math.ceil(s))
    h, m, ss = s // 3600, s // 60 % 60, s % 60
    return f'{h}:{m:02d}:{ss:02d}' if h else f'{m}:{ss:02d}'


# ---------------------------------------------------------------- fala

def fala_do_lance(san):
    """'Nxf3+' → 'Cavalo captura f3, xeque'."""
    if san.startswith('O-O-O'):
        t = 'Roque grande'
    elif san.startswith('O-O'):
        t = 'Roque pequeno'
    else:
        s = san.rstrip('+#')
        nomes = {'K': 'Rei', 'Q': 'Dama', 'R': 'Torre', 'B': 'Bispo', 'N': 'Cavalo'}
        promo = ''
        if '=' in s:
            s, q = s.split('=')
            promo = ', promove a ' + nomes[q[0]]
        peca = nomes.get(s[0], 'Peão')
        if s[0] in nomes:
            s = s[1:]
        cap = 'x' in s
        destino = s[-2:]
        t = f'{peca} {"captura " if cap else ""}{destino}{promo}'
    if san.endswith('#'):
        t += ', xeque-mate'
    elif san.endswith('+'):
        t += ', xeque'
    return t


def falar(texto):
    if shutil.which('spd-say'):
        try:
            subprocess.Popen(['spd-say', '-l', 'pt', '--', texto], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            pass
    return False


# ---------------------------------------------------------------- tabuleiro

class Tabuleiro(QWidget):
    lance_feito = pyqtSignal(object, bool)        # (Lance, animar)

    MARGEM = 0.44                                 # moldura, em fração da casa

    def __init__(self, pai=None):
        super().__init__(pai)
        self.pos = R.Posicao.de_fen()
        self.girado = False
        self.estilo = 'madeira'
        self.coordenadas = True
        self.mostrar_alvos = True
        self.animacao = True
        self.interativo = True
        self.cores = Cores(False)
        self.sel = None
        self.alvos = []
        self.ultimo = None
        self.dica = None
        self.arraste = None               # (casa, QPointF do cursor)
        self.promo = None                 # (de, para, cor)
        self.anim = None
        self.realce = 1.0                 # piscar do último lance
        self._va = QVariantAnimation(self)
        self._va.setStartValue(0.0)
        self._va.setEndValue(1.0)
        self._va.setEasingCurve(QEasingCurve.OutCubic)
        self._va.valueChanged.connect(self._passo)
        self._va.finished.connect(self._fim_anim)
        self.setMouseTracking(True)
        self.setMinimumSize(360, 360)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName('Tabuleiro')

    # ---------- geometria
    def geometria(self):
        w, h = self.width(), self.height()
        lado = int(max(16, (min(w, h) - 24) / (8 + 2 * self.MARGEM)))
        x0 = (w - 8 * lado) // 2
        y0 = (h - 8 * lado) // 2
        return x0, y0, lado

    def ret_casa(self, s):
        x0, y0, lado = self.geometria()
        c, f = s % 8, s // 8
        col, lin = (7 - c, f) if self.girado else (c, 7 - f)
        return QRectF(x0 + col * lado, y0 + lin * lado, lado, lado)

    def casa_em(self, pt):
        x0, y0, lado = self.geometria()
        col, lin = int((pt.x() - x0) // lado), int((pt.y() - y0) // lado)
        if not (0 <= col < 8 and 0 <= lin < 8):
            return None
        return (lin * 8 + 7 - col) if self.girado else ((7 - lin) * 8 + col)

    # ---------- estado
    def definir(self, pos, ultimo=None, animar_de=None):
        antes = self.pos
        self.pos = pos
        self.ultimo = ultimo
        self.sel, self.alvos, self.promo, self.arraste = None, [], None, None
        self.dica = None
        if animar_de is not None and self.animacao and self.isVisible():
            self.animar(animar_de if animar_de is not True else antes, pos)
        else:
            self._va.stop()
            self.anim = None
        self.update()

    def animar(self, antes, depois, ms=240):
        a, d = antes.tab, depois.tab
        sumiu = {s: a[s] for s in range(64) if a[s] and a[s] != d[s]}
        surgiu = {s: d[s] for s in range(64) if d[s] and d[s] != a[s]}
        movs = []

        def dist(x, y):
            return abs(x % 8 - y % 8) + abs(x // 8 - y // 8)
        for mesma_peca in (True, False):
            for s, p in sorted(surgiu.items()):
                cand = [o for o, q in sumiu.items() if (q == p if mesma_peca else R.cor_de(q) == R.cor_de(p))]
                if cand:
                    o = min(cand, key=lambda o: dist(o, s))
                    movs.append((p, o, s))
                    del sumiu[o]
            for _, _, s in movs:
                surgiu.pop(s, None)
        ocultar = {s for _, _, s in movs} | set(surgiu)
        self.anim = dict(movs=movs, some=list(sumiu.items()), surge=list(surgiu.items()), ocultar=ocultar, t=0.0)
        self._va.stop()
        self._va.setDuration(ms)
        self._va.start()

    def _passo(self, v):
        if self.anim:
            self.anim['t'] = v
        self.update()

    def _fim_anim(self):
        self.anim = None
        self.update()

    def piscar_ultimo(self):
        if not self.ultimo:
            return
        self.realce = 0.0
        va = QVariantAnimation(self)
        va.setStartValue(0.0)
        va.setEndValue(6.0)
        va.setDuration(1200)
        va.valueChanged.connect(lambda v: (setattr(self, 'realce', 0.5 + 0.5 * math.cos(v * math.pi)), self.update()))
        va.finished.connect(lambda: (setattr(self, 'realce', 1.0), self.update()))
        va.start(QVariantAnimation.DeleteWhenStopped)

    # ---------- pintura
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        x0, y0, lado = self.geometria()
        dpr = self.devicePixelRatioF()
        m = lado * self.MARGEM
        tab = QRectF(x0, y0, 8 * lado, 8 * lado)
        D.pintar_moldura(p, tab.adjusted(-m, -m, m, m), self.estilo, self.cores.escuro)
        casas = D.pixmap_casas(self.estilo, 8 * lado, dpr)
        if self.girado:
            p.save()
            p.translate(tab.center())
            p.rotate(180)
            p.translate(-tab.center())
            p.drawPixmap(QPointF(x0, y0), casas)
            p.restore()
        else:
            p.drawPixmap(QPointF(x0, y0), casas)
        p.setPen(QPen(QColor(0, 0, 0, 60), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRect(tab.adjusted(-0.5, -0.5, 0.5, 0.5))
        # realces
        if self.ultimo:
            cor = QColor(255, 214, 10, int(105 * self.realce))
            for s in (self.ultimo.de, self.ultimo.para):
                p.fillRect(self.ret_casa(s), cor)
        if self.sel is not None:
            p.fillRect(self.ret_casa(self.sel), QColor(255, 204, 0, 150))
        if self.pos.em_xeque():
            r = self.ret_casa(self.pos.rei(self.pos.vez))
            g = QRadialGradient(r.center(), lado * 0.62)
            g.setColorAt(0, QColor(255, 40, 30, 230))
            g.setColorAt(0.55, QColor(230, 20, 20, 150))
            g.setColorAt(1, QColor(200, 0, 0, 0))
            p.fillRect(r, g)
        if self.arraste:
            alvo = self.casa_em(self.arraste[1])
            if alvo is not None and alvo in self.alvos:
                p.setPen(QPen(QColor(255, 255, 255, 200), max(2, lado / 22)))
                p.drawRect(self.ret_casa(alvo).adjusted(1.5, 1.5, -1.5, -1.5))
        # peças paradas
        ocultar = set(self.anim['ocultar']) if self.anim else set()
        if self.arraste:
            ocultar.add(self.arraste[0])
        for s, pc in enumerate(self.pos.tab):
            if pc and s not in ocultar:
                self._peca(p, pc, self.ret_casa(s), lado, dpr)
        # lances possíveis
        if self.mostrar_alvos and self.alvos:
            p.setPen(Qt.NoPen)
            for s in set(self.alvos):
                r = self.ret_casa(s)
                if self.pos.tab[s] or (self.pos.ep == s and self.pos.tab[self.sel] in ('P', 'p')):
                    p.setPen(QPen(QColor(0, 0, 0, 70), lado * 0.075))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(r.center(), lado * 0.43, lado * 0.43)
                    p.setPen(Qt.NoPen)
                else:
                    p.setBrush(QColor(0, 0, 0, 62))
                    p.drawEllipse(r.center(), lado * 0.15, lado * 0.15)
        # animação
        if self.anim:
            t = self.anim['t']
            for pc, s in self.anim['some']:
                p.setOpacity(max(0.0, 1 - t * 1.4))
                self._peca(p, pc, self.ret_casa(s), lado, dpr)
            for pc, s in self.anim['surge']:
                p.setOpacity(t)
                self._peca(p, pc, self.ret_casa(s), lado, dpr)
            p.setOpacity(1)
            for pc, de, para in self.anim['movs']:
                a, b = self.ret_casa(de), self.ret_casa(para)
                r = QRectF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t, lado, lado)
                self._peca(p, pc, r, lado, dpr)
        if self.dica:
            self._seta(p, self.dica, lado)
        if self.coordenadas:
            self._coords(p, x0, y0, lado, m)
        if self.arraste:
            pc = self.pos.tab[self.arraste[0]]
            if pc:
                r = QRectF(0, 0, lado * 1.12, lado * 1.12)
                r.moveCenter(self.arraste[1])
                self._peca(p, pc, r, lado * 1.12, dpr)
        if self.promo:
            self._promocao(p, lado, dpr)

    def _peca(self, p, pc, r, lado, dpr):
        tam = r.width() * 0.94
        q = QRectF(0, 0, tam, tam)
        q.moveCenter(r.center() + QPointF(0, -r.height() * 0.01))
        p.drawPixmap(q, D.pixmap_peca(pc, int(tam), dpr), QRectF(0, 0, int(tam * dpr), int(tam * dpr)))

    def _seta(self, p, l, lado):
        a, b = self.ret_casa(l.de).center(), self.ret_casa(l.para).center()
        dx, dy = b.x() - a.x(), b.y() - a.y()
        n = math.hypot(dx, dy) or 1
        ux, uy = dx / n, dy / n
        cab = lado * 0.42
        fim = QPointF(b.x() - ux * cab * 0.8, b.y() - uy * cab * 0.8)
        cor = QColor(self.cores.destaque)
        cor.setAlpha(200)
        p.setPen(QPen(cor, lado * 0.16, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(a.x() + ux * lado * 0.2, a.y() + uy * lado * 0.2), fim)
        p.setPen(Qt.NoPen)
        p.setBrush(cor)
        px, py = -uy, ux
        ponta = QPointF(b.x() - ux * lado * 0.08, b.y() - uy * lado * 0.08)
        base = QPointF(ponta.x() - ux * cab, ponta.y() - uy * cab)
        p.drawPolygon(QPolygonF([ponta, QPointF(base.x() + px * cab * 0.62, base.y() + py * cab * 0.62),
                                 QPointF(base.x() - px * cab * 0.62, base.y() - py * cab * 0.62)]))

    def _coords(self, p, x0, y0, lado, m):
        p.setPen(D.cor_coordenadas(self.estilo))
        p.setFont(fonte(max(9, int(lado * 0.2)), QFont.DemiBold))
        for i in range(8):
            col = R.COLUNAS[7 - i] if self.girado else R.COLUNAS[i]
            lin = str(i + 1) if self.girado else str(8 - i)
            p.drawText(QRectF(x0 + i * lado, y0 + 8 * lado, lado, m), Qt.AlignCenter, col)
            p.drawText(QRectF(x0 - m, y0 + i * lado, m, lado), Qt.AlignCenter, lin)

    def _ret_promo(self):
        de, para, cor = self.promo
        r = self.ret_casa(para)
        x0, y0, lado = self.geometria()
        desce = r.y() < y0 + 4 * lado
        res = []
        for i, k in enumerate('qnrb'):
            res.append((k, QRectF(r.x(), r.y() + (i if desce else -i) * lado, lado, lado)))
        return res

    def _promocao(self, p, lado, dpr):
        _, _, cor = self.promo
        x0, y0, _ = self.geometria()
        m = lado * self.MARGEM
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawRoundedRect(QRectF(x0 - m, y0 - m, 8 * lado + 2 * m, 8 * lado + 2 * m), 9, 9)
        itens = self._ret_promo()
        tudo = itens[0][1].united(itens[-1][1]).adjusted(-4, -4, 4, 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawRoundedRect(tudo.translated(0, 3), 12, 12)
        p.setBrush(self.cores.folha)
        p.drawRoundedRect(tudo, 12, 12)
        sob = self.casa_em(self.mapFromGlobal(self.cursor().pos()))
        for k, r in itens:
            if sob is not None and self.ret_casa(sob) == r:
                p.setBrush(QColor(self.cores.destaque.red(), self.cores.destaque.green(), self.cores.destaque.blue(), 60))
                p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 9, 9)
            self._peca(p, k.upper() if cor == 'w' else k, r, lado, dpr)

    # ---------- mouse
    def _selecionar(self, s):
        self.sel = s
        self.alvos = [l.para for l in self.pos.lances_legais() if l.de == s]

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        pt = QPointF(e.pos())
        if self.promo:
            for k, r in self._ret_promo():
                if r.contains(pt):
                    de, para, _ = self.promo
                    self.promo = None
                    self.lance_feito.emit(R.Lance(de, para, k), True)
                    return
            self.promo = None
            self.update()
            return
        if not self.interativo:
            return
        s = self.casa_em(pt)
        if s is None:
            self.sel, self.alvos = None, []
            self.update()
            return
        pc = self.pos.tab[s]
        if self.sel is not None and s in self.alvos:
            self._tentar(self.sel, s, True)
            return
        if pc and R.cor_de(pc) == self.pos.vez:
            self._selecionar(s)
            self.arraste = (s, pt)
        else:
            self.sel, self.alvos = None, []
        self.update()

    def mouseMoveEvent(self, e):
        if self.arraste:
            self.arraste = (self.arraste[0], QPointF(e.pos()))
            self.update()
        elif self.promo:
            self.update()
        s = self.casa_em(QPointF(e.pos()))
        pc = self.pos.tab[s] if s is not None else None
        self.setCursor(Qt.PointingHandCursor if self.interativo and pc and R.cor_de(pc) == self.pos.vez
                       else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        if not self.arraste:
            return
        de = self.arraste[0]
        self.arraste = None
        s = self.casa_em(QPointF(e.pos()))
        if s is not None and s != de and s in self.alvos:
            self._tentar(de, s, False)
        self.update()

    def _tentar(self, de, para, animar):
        if self.pos.precisa_promocao(de, para):
            self.promo = (de, para, self.pos.vez)
            self.sel, self.alvos = None, []
            self.update()
            return
        cand = [l for l in self.pos.lances_legais() if l.de == de and l.para == para]
        if cand:
            self.sel, self.alvos = None, []
            self.lance_feito.emit(cand[0], animar)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and (self.promo or self.sel is not None):
            self.promo, self.sel, self.alvos = None, None, []
            self.update()
            return
        super().keyPressEvent(e)


# ---------------------------------------------------------------- painel lateral

class Cartao(QWidget):
    """Um jogador: peça da cor, nome, situação, relógio e as peças que ele capturou."""

    def __init__(self, cor, pai=None):
        super().__init__(pai)
        self.cor = cor
        self.nome, self.situacao, self.relogio = NOME_COR[cor], '', None
        self.capturou, self.vantagem, self.ativo = [], 0, False
        self.cores = Cores(False)
        self.setFixedHeight(84)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(c.destaque if self.ativo else c.linha, 1.5 if self.ativo else 1))
        p.setBrush(c.cartao)
        p.drawRoundedRect(r, 11, 11)
        D.desenhar_peca(p, 'K' if self.cor == 'w' else 'k', QRectF(10, 9, 34, 34), sombra=False)
        p.setPen(c.texto)
        p.setFont(fonte(13, QFont.DemiBold))
        larg_rel = 0
        if self.relogio is not None:
            f = fonte(17, QFont.DemiBold)
            f.setStyleHint(QFont.Monospace)
            p.setFont(f)
            t = texto_relogio(self.relogio)
            larg_rel = QFontMetricsF(f).horizontalAdvance(t) + 16
            q = QRectF(r.right() - larg_rel - 8, 12, larg_rel, 28)
            p.setPen(Qt.NoPen)
            p.setBrush(c.destaque if self.ativo else c.controle)
            if self.relogio < 20 and self.ativo:
                p.setBrush(QColor('#ff3b30'))
            p.drawRoundedRect(q, 7, 7)
            p.setPen(QColor('white') if self.ativo else c.texto)
            p.setFont(f)
            p.drawText(q, Qt.AlignCenter, t)
            p.setFont(fonte(13, QFont.DemiBold))
        p.setPen(c.texto)
        fm = QFontMetricsF(p.font())
        p.drawText(QRectF(50, 9, r.width() - 60 - larg_rel, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(self.nome, Qt.ElideRight, r.width() - 60 - larg_rel))
        p.setPen(c.destaque if self.ativo else c.sub)
        p.setFont(fonte(11, QFont.Medium if self.ativo else QFont.Normal))
        p.drawText(QRectF(50, 27, r.width() - 60 - larg_rel, 16), Qt.AlignLeft | Qt.AlignVCenter, self.situacao)
        # capturadas
        x = 12.0
        tam = 21
        anterior = None
        for pc in self.capturou:
            if anterior is not None:
                x += tam * (0.42 if pc == anterior else 0.68)
            q = QRectF(x, 50, tam, tam)
            if c.escuro and pc.islower():           # halo claro: a peça preta não some no cartão escuro
                D.desenhar_figura(p, pc, q, QColor(255, 255, 255, 95), vazada=True)
            D.desenhar_peca(p, pc, q, sombra=False)
            anterior = pc
        if self.vantagem > 0:
            p.setPen(c.sub)
            p.setFont(fonte(11, QFont.DemiBold))
            p.drawText(QRectF(x + tam + 4, 50, 40, tam), Qt.AlignLeft | Qt.AlignVCenter, f'+{self.vantagem}')


class Registro(QWidget):
    """Registro de Lances: número, lance das Brancas e das Pretas; o lance atual em destaque."""
    ALT = 26
    clicado = pyqtSignal(int)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.sans, self.num0, self.vez0 = [], 1, 'w'
        self.cores = Cores(False)
        self.setMinimumHeight(60)

    def definir(self, sans, num0, vez0):
        self.sans, self.num0, self.vez0 = list(sans), num0, vez0
        self.setMinimumHeight(max(60, self.linhas() * self.ALT + 8))
        self.updateGeometry()
        self.update()

    def linhas(self):
        n = len(self.sans) + (1 if self.vez0 == 'b' else 0)
        return (n + 1) // 2

    def sizeHint(self):
        return QSize(220, max(60, self.linhas() * self.ALT + 8))

    def ret_lance(self, i):
        k = i + (1 if self.vez0 == 'b' else 0)
        lin, col = k // 2, k % 2
        w = self.width()
        x = 44 + col * (w - 52) / 2
        return QRectF(x, 4 + lin * self.ALT, (w - 52) / 2 - 4, self.ALT - 4)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        if not self.sans:
            p.setPen(c.sub)
            p.setFont(fonte(12))
            p.drawText(QRectF(self.rect()).adjusted(0, 8, 0, 0), Qt.AlignHCenter | Qt.AlignTop, 'Nenhum lance ainda')
            return
        for lin in range(self.linhas()):
            y = 4 + lin * self.ALT
            if lin % 2 == 1:
                p.setPen(Qt.NoPen)
                p.setBrush(c.linha)
                p.drawRoundedRect(QRectF(4, y - 1, self.width() - 8, self.ALT - 2), 6, 6)
            p.setPen(c.sub)
            p.setFont(fonte(12))
            p.drawText(QRectF(4, y - 2, 34, self.ALT - 2), Qt.AlignRight | Qt.AlignVCenter, f'{self.num0 + lin}.')
        for i, san in enumerate(self.sans):
            r = self.ret_lance(i)
            atual = i == len(self.sans) - 1
            if atual:
                p.setPen(Qt.NoPen)
                p.setBrush(c.destaque)
                p.drawRoundedRect(r.adjusted(-4, -1, 0, 0), 6, 6)
            self._san(p, san, r, QColor('white') if atual else c.texto, i % 2 == 0 if self.vez0 == 'w' else i % 2 == 1)

    def _san(self, p, san, r, cor, branca):
        f = fonte(13, QFont.Medium)
        p.setFont(f)
        fm = QFontMetricsF(f)
        x = r.x()
        tam = 17

        def figura(letra):
            nonlocal x
            D.desenhar_figura(p, letra, QRectF(x - 2, r.center().y() - tam / 2 - 1, tam, tam), cor, vazada=branca)
            x += tam - 3

        def texto(t):
            nonlocal x
            p.setPen(cor)
            p.drawText(QRectF(x, r.y(), r.width(), r.height()), Qt.AlignLeft | Qt.AlignVCenter, t)
            x += fm.horizontalAdvance(t)
        s = san
        if s[0] in 'KQRBN':
            figura(s[0])
            s = s[1:]
        if '=' in s:
            a, b = s.split('=')
            texto(a + '=')
            figura(b[0])
            texto(b[1:])
        else:
            texto(s)

    def mousePressEvent(self, e):
        for i in range(len(self.sans)):
            if self.ret_lance(i).contains(QPointF(e.pos())):
                self.clicado.emit(i)
                return


class Segmentos(QWidget):
    """Controle segmentado do Mac (Pessoa | Computador)."""
    escolhido = pyqtSignal(object)

    def __init__(self, opcoes, valor, pai=None):
        super().__init__(pai)
        self.opcoes, self.valor = opcoes, valor
        self.cores = Cores(False)
        self.setFixedHeight(26)
        self.setMinimumWidth(230)
        self.setFocusPolicy(Qt.TabFocus)

    def definir(self, v):
        self.valor = v
        self.update()

    def mousePressEvent(self, e):
        i = int(e.pos().x() // (self.width() / len(self.opcoes)))
        if 0 <= i < len(self.opcoes) and self.opcoes[i][0] != self.valor:
            self.definir(self.opcoes[i][0])
            self.escolhido.emit(self.valor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(Qt.NoPen)
        p.setBrush(c.controle)
        p.drawRoundedRect(r, 7, 7)
        w = r.width() / len(self.opcoes)
        p.setFont(fonte(12, QFont.Medium))
        for i, (v, rot) in enumerate(self.opcoes):
            q = QRectF(r.left() + i * w, r.top(), w, r.height())
            if v == self.valor:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 30))
                p.drawRoundedRect(q.adjusted(2, 2.6, -2, -1.4), 5.5, 5.5)
                p.setBrush(QColor('#636366') if c.escuro else QColor('white'))
                p.drawRoundedRect(q.adjusted(2, 2, -2, -2), 5.5, 5.5)
            p.setPen(c.texto)
            p.drawText(q, Qt.AlignCenter, rot)


# ---------------------------------------------------------------- folhas e faixa

class Folha(QWidget):
    """Folha do Mac: desce do alto da janela, por cima do conteúdo, que escurece um pouco."""
    fechada = pyqtSignal()

    def __init__(self, pai, cores, largura=440):
        super().__init__(pai)
        self.cores = cores
        self.cartao = QWidget(self)
        self.cartao.setObjectName('cartao')
        self.cartao.setFixedWidth(largura)
        self.cartao.paintEvent = self._pinta_cartao
        self.corpo = QVBoxLayout(self.cartao)
        self.corpo.setContentsMargins(24, 20, 24, 18)
        self.corpo.setSpacing(12)
        self.botoes = []
        self.padrao = None
        self.cancelar = None
        self._anim = None
        self.hide()

    def _pinta_cartao(self, _):
        p = QPainter(self.cartao)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.cartao.rect()).adjusted(8, 2, -8, -12)
        for i in range(8, 0, -1):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 7))
            p.drawRoundedRect(r.adjusted(-i * 0.8, -i * 0.2, i * 0.8, i * 1.2), 14 + i, 14 + i)
        p.setBrush(self.cores.folha)
        p.setPen(QPen(QColor(255, 255, 255, 30) if self.cores.escuro else QColor(0, 0, 0, 28), 1))
        p.drawRoundedRect(r, 14, 14)

    def titulo(self, t, sub=None):
        l = QLabel(t)
        l.setFont(fonte(15, QFont.Bold))
        self.corpo.addWidget(l)
        if sub:
            s = QLabel(sub)
            s.setWordWrap(True)
            s.setFont(fonte(12))
            s.setStyleSheet(f'color: {css(self.cores.sub)};')
            self.corpo.addWidget(s)
        return l

    def botoes_rodape(self, itens):
        """itens: [(texto, fn, papel)] com papel 'padrao', 'cancelar' ou None."""
        h = QHBoxLayout()
        h.setSpacing(10)
        h.addStretch(1)
        for texto, fn, papel in itens:
            b = QPushButton(texto)
            b.setMinimumWidth(92)
            b.setFixedHeight(28)
            b.setCursor(Qt.PointingHandCursor)
            cor = self.cores.destaque if papel == 'padrao' else self.cores.controle
            tc = 'white' if papel == 'padrao' else css(self.cores.texto)
            b.setStyleSheet(f'QPushButton {{ background: {css(cor)}; color: {tc}; border: none; border-radius: 7px;'
                            f' padding: 0 14px; font-size: 13px; font-weight: 500; }}'
                            f' QPushButton:pressed {{ background: {css(cor.darker(115))}; }}')
            b.clicked.connect(lambda _=False, fn=fn: self._clicou(fn))
            h.addWidget(b)
            self.botoes.append(b)
            if papel == 'padrao':
                self.padrao = fn
            elif papel == 'cancelar':
                self.cancelar = fn
        self.corpo.addSpacing(4)
        self.corpo.addLayout(h)

    def _clicou(self, fn):
        self.fechar()
        if fn:
            fn()

    def abrir(self):
        pai = self.parentWidget()
        self.setGeometry(pai.rect())
        self.cartao.adjustSize()
        x = (self.width() - self.cartao.width()) // 2
        self.cartao.move(x, -self.cartao.height())
        self.show()
        self.raise_()
        self.setFocus()
        a = QPropertyAnimation(self.cartao, b'pos', self)
        a.setDuration(230)
        a.setStartValue(QPoint(x, -self.cartao.height()))
        a.setEndValue(QPoint(x, 0))
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.start(QPropertyAnimation.DeleteWhenStopped)
        self._anim = a

    def fechar(self):
        a = QPropertyAnimation(self.cartao, b'pos', self)
        a.setDuration(170)
        a.setStartValue(self.cartao.pos())
        a.setEndValue(QPoint(self.cartao.x(), -self.cartao.height()))
        a.setEasingCurve(QEasingCurve.InCubic)
        a.finished.connect(self._some)
        a.start(QPropertyAnimation.DeleteWhenStopped)
        self._anim = a

    def _some(self):
        self.hide()
        self.fechada.emit()
        self.deleteLater()

    def resizeEvent(self, _):
        self.cartao.move((self.width() - self.cartao.width()) // 2, self.cartao.y())

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 55 if self.cores.escuro else 28))

    def mousePressEvent(self, e):
        e.accept()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._clicou(self.cancelar)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.padrao:
            self._clicou(self.padrao)
        else:
            super().keyPressEvent(e)


class Faixa(QWidget):
    """O aviso do fim da partida, por cima do tabuleiro (Xeque-mate, Empate...)."""
    novo = pyqtSignal()

    def __init__(self, pai, cores):
        super().__init__(pai)
        self.cores = cores
        self.titulo, self.sub, self.icone = '', '', None
        self.opac = 0.0
        self.setAttribute(Qt.WA_NoSystemBackground)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addStretch(1)
        h = QHBoxLayout()
        h.addStretch(1)
        self.b_ver = QPushButton('Ver Tabuleiro')
        self.b_novo = QPushButton('Novo Jogo…')
        for b in (self.b_ver, self.b_novo):
            b.setFixedHeight(28)
            b.setMinimumWidth(116)
            b.setCursor(Qt.PointingHandCursor)
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.b_ver.clicked.connect(self.esconder)
        self.b_novo.clicked.connect(lambda: (self.esconder(), self.novo.emit()))
        self.hide()

    def estilo(self):
        c = self.cores
        for b, cor in ((self.b_ver, c.controle), (self.b_novo, c.destaque)):
            tc = 'white' if b is self.b_novo else css(c.texto)
            b.setStyleSheet(f'QPushButton {{ background: {css(cor)}; color: {tc}; border: none; border-radius: 7px;'
                            f' padding: 0 14px; font-size: 13px; font-weight: 500; }}')

    def mostrar(self, titulo, sub, icone):
        self.titulo, self.sub, self.icone = titulo, sub, icone
        self.estilo()
        self.posicionar()
        self.show()
        self.raise_()
        va = QVariantAnimation(self)
        va.setStartValue(0.0)
        va.setEndValue(1.0)
        va.setDuration(320)
        va.setEasingCurve(QEasingCurve.OutCubic)
        va.valueChanged.connect(lambda v: (setattr(self, 'opac', v), self.update()))
        va.start(QVariantAnimation.DeleteWhenStopped)

    def esconder(self):
        self.hide()

    def posicionar(self):
        pai = self.parentWidget()
        w, h = 340, 220
        self.setGeometry((pai.width() - w) // 2, (pai.height() - h) // 2, w, h)
        self.layout().setContentsMargins(0, 0, 0, 22)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self.opac)
        c = self.cores
        r = QRectF(self.rect()).adjusted(10, 6, -10, -10)
        for i in range(10, 0, -1):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 9))
            p.drawRoundedRect(r.adjusted(-i * 0.7, -i * 0.3, i * 0.7, i * 1.1), 18 + i, 18 + i)
        fundo = QColor(c.folha)
        fundo.setAlpha(250)
        p.setBrush(fundo)
        p.setPen(QPen(QColor(255, 255, 255, 30) if c.escuro else QColor(0, 0, 0, 25), 1))
        p.drawRoundedRect(r, 18, 18)
        y = r.y() + 16
        if self.icone:
            if self.icone == 'empate':
                D.desenhar_peca(p, 'K', QRectF(r.center().x() - 46, y, 48, 48), sombra=False)
                D.desenhar_peca(p, 'k', QRectF(r.center().x() - 2, y, 48, 48), sombra=False)
            else:
                D.desenhar_peca(p, self.icone, QRectF(r.center().x() - 26, y, 52, 52))
        p.setPen(c.texto)
        p.setFont(fonte(21, QFont.Bold))
        p.drawText(QRectF(r.x(), y + 56, r.width(), 30), Qt.AlignCenter, self.titulo)
        p.setPen(c.sub)
        p.setFont(fonte(13))
        p.drawText(QRectF(r.x(), y + 86, r.width(), 22), Qt.AlignCenter, self.sub)


# ---------------------------------------------------------------- janela

class Sinais(QObject):
    pensou = pyqtSignal(int, str, str)         # pedido, lance UCI, tipo ('jogada' | 'dica')


class Xadrez(QMainWindow):
    def __init__(self, restaurar=True):
        super().__init__()
        self.cfg = self.ler_cfg()
        self.escuro = tema_escuro()
        self.cores = Cores(self.escuro)
        self.partida = R.Partida()
        self.jogadores = dict(self.cfg.get('jogadores') or {'w': 'humano', 'b': 'computador'})
        self.nivel = int(self.cfg.get('nivel', 3))
        self.relogio_cfg = int(self.cfg.get('relogio', 0))
        self.tempos = None                       # {'w': s, 'b': s} ou None
        self.incremento = 0
        self.arquivo = None
        self.pedido = 0
        self.pensando = None                     # 'jogada' | 'dica' | None
        self.mensagem = ''
        self.sinais = Sinais()
        self.sinais.pensou.connect(self._pensou)
        cmd, nome = M.comando_motor()
        self.cliente = M.ClienteUCI(cmd, nome)
        self.setWindowTitle(nome_app())
        self.setMinimumSize(720, 520)
        self._montar()
        self._menus()
        self.aplicar_tema()
        self.relogio = QTimer(self)
        self.relogio.setInterval(100)
        self.relogio.timeout.connect(self._tique)
        self._marca_tempo, self._vez_marcada = None, None
        self._observar_tema()
        g = self.cfg.get('janela')
        if g and len(g) == 4:
            self.setGeometry(*g)
        else:
            self.resize(1020, 740)
        if restaurar and os.path.isfile(ATUAL):
            try:
                with open(ATUAL, encoding='utf-8') as f:
                    self.carregar(R.Partida.de_pgn(f.read()), manter_jogadores=True)
            except (OSError, ValueError):
                self.atualizar()
        else:
            self.atualizar()

    # ---------- configuração
    def ler_cfg(self):
        try:
            with open(CONFIG) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def salvar_cfg(self):
        self.cfg.update(jogadores=self.jogadores, nivel=self.nivel, relogio=self.relogio_cfg,
                        estilo=self.tab.estilo, coordenadas=self.tab.coordenadas, alvos=self.tab.mostrar_alvos,
                        animacao=self.tab.animacao, registro=self.painel.isVisibleTo(self),
                        girado=self.tab.girado, narrar=self.a_narrar.isChecked(),
                        janela=[self.x(), self.y(), self.width(), self.height()])
        try:
            os.makedirs(CONF_DIR, exist_ok=True)
            with open(CONFIG, 'w') as f:
                json.dump(self.cfg, f, indent=1)
        except OSError:
            pass

    # ---------- montagem
    def _montar(self):
        central = QWidget()
        central.setObjectName('central')
        central.setAttribute(Qt.WA_StyledBackground, True)
        self.setCentralWidget(central)
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        esq = QWidget()
        v = QVBoxLayout(esq)
        v.setContentsMargins(18, 12, 18, 12)
        v.setSpacing(4)
        self.status = QLabel()
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setFont(fonte(14, QFont.DemiBold))
        self.substatus = QLabel()
        self.substatus.setAlignment(Qt.AlignCenter)
        self.substatus.setFont(fonte(12))
        v.addWidget(self.status)
        v.addWidget(self.substatus)
        self.tab = Tabuleiro()
        self.tab.estilo = self.cfg.get('estilo', 'madeira')
        self.tab.coordenadas = self.cfg.get('coordenadas', True)
        self.tab.mostrar_alvos = self.cfg.get('alvos', True)
        self.tab.animacao = self.cfg.get('animacao', True)
        self.tab.girado = self.cfg.get('girado', False)
        self.tab.lance_feito.connect(self.fazer_lance)
        v.addWidget(self.tab, 1)
        h.addWidget(esq, 1)
        # lateral
        self.painel = QWidget()
        self.painel.setObjectName('painel')
        self.painel.setAttribute(Qt.WA_StyledBackground, True)
        self.painel.setFixedWidth(276)
        pv = QVBoxLayout(self.painel)
        pv.setContentsMargins(14, 14, 14, 14)
        pv.setSpacing(10)
        self.cartoes = {'w': Cartao('w'), 'b': Cartao('b')}
        self.titulo_registro = QLabel('Registro de Lances')
        self.titulo_registro.setFont(fonte(12, QFont.DemiBold))
        self.registro = Registro()
        self.registro.clicado.connect(lambda i: self.tab.piscar_ultimo() if i == len(self.partida.sans) - 1 else None)
        self.rolagem = QScrollArea()
        self.rolagem.setWidget(self.registro)
        self.rolagem.setWidgetResizable(True)
        self.rolagem.setFrameShape(QScrollArea.NoFrame)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pv = pv
        self._ordem_painel()
        self.painel.setVisible(self.cfg.get('registro', True))
        h.addWidget(self.painel)
        self.faixa = Faixa(self.tab, self.cores)
        self.faixa.novo.connect(self.novo_jogo)

    def _ordem_painel(self):
        """O jogador de baixo do tabuleiro fica embaixo no painel."""
        pv = self.pv
        while pv.count():
            pv.takeAt(0)
        de_cima, de_baixo = ('w', 'b') if self.tab.girado else ('b', 'w')
        pv.addWidget(self.cartoes[de_cima])
        pv.addSpacing(4)
        pv.addWidget(self.titulo_registro)
        pv.addWidget(self.rolagem, 1)
        pv.addWidget(self.cartoes[de_baixo])

    def aplicar_tema(self):
        self.escuro = tema_escuro()
        c = self.cores = Cores(self.escuro)
        QApplication.instance().setPalette(paleta(c))
        self.setPalette(paleta(c))
        for w in (self.tab, self.registro, self.faixa, *self.cartoes.values()):
            w.cores = c
            w.update()
        self.setStyleSheet(f'''
            QMainWindow, QWidget#central {{ background: {css(c.fundo)}; }}
            QWidget#painel {{ background: {css(c.painel)}; border-left: 1px solid {css(c.linha)}; }}
            QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
            QLabel {{ color: {css(c.texto)}; background: transparent; }}
            QComboBox {{ background: {css(c.controle)}; color: {css(c.texto)}; border: none; border-radius: 6px;
                         padding: 3px 10px; font-size: 13px; min-height: 20px; }}
            QComboBox::drop-down {{ border: none; width: 18px; }}
            QComboBox QAbstractItemView {{ background: {css(c.cartao)}; color: {css(c.texto)};
                                          selection-background-color: {css(c.destaque)}; selection-color: white;
                                          border: 1px solid {css(c.linha)}; border-radius: 6px; padding: 4px; }}
            QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
            QScrollBar::handle:vertical {{ background: {css(c.sub)}; border-radius: 3px; min-height: 24px; }}
            QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}
        ''')
        self.rolagem.viewport().setAutoFillBackground(False)
        self.registro.setAutoFillBackground(False)
        self.titulo_registro.setStyleSheet(f'color: {css(c.sub)};')
        self.status.setStyleSheet(f'color: {css(c.texto)};')
        self.substatus.setStyleSheet(f'color: {css(c.sub)};')

    def _observar_tema(self):
        self._vigia = QFileSystemWatcher(self)
        for x in (APARENCIA, CONF_DIR):
            if os.path.exists(x):
                self._vigia.addPath(x)
        self._vigia.fileChanged.connect(self._tema_mudou)
        self._vigia.directoryChanged.connect(self._tema_mudou)

    def _tema_mudou(self, *_):
        if os.path.exists(APARENCIA) and APARENCIA not in self._vigia.files():
            self._vigia.addPath(APARENCIA)
        if tema_escuro() != self.escuro:
            self.aplicar_tema()

    # ---------- menus
    def _menus(self):
        def acao(menu, nome, atalhos, f, marcavel=False):
            a = QAction(nome, self)
            if atalhos:
                a.setShortcuts([QKeySequence(x) for x in (atalhos if isinstance(atalhos, (list, tuple)) else [atalhos])])
            a.setCheckable(marcavel)
            a.triggered.connect(lambda *_: f())
            menu.addAction(a)
            self.addAction(a)
            return a
        b = self.menuBar()
        self.acoes = {}
        m = b.addMenu('Arquivo')
        self.acoes['abrir'] = acao(m, 'Abrir…', 'Ctrl+O', self.abrir)
        m.addSeparator()
        self.acoes['salvar'] = acao(m, 'Salvar', 'Ctrl+S', self.salvar)
        self.acoes['salvar_como'] = acao(m, 'Salvar Como…', 'Ctrl+Shift+S', self.salvar_como)
        m.addSeparator()
        acao(m, 'Fechar', 'Ctrl+W', self.close)
        acao(m, f'Sair do {nome_app()}', 'Ctrl+Q', self.close)
        m = b.addMenu('Editar')
        self.acoes['desfazer'] = acao(m, 'Desfazer Lance', 'Ctrl+Z', self.desfazer)
        self.acoes['refazer'] = acao(m, 'Refazer Lance', 'Ctrl+Shift+Z', self.refazer)
        m.addSeparator()
        acao(m, 'Copiar FEN', ['Ctrl+Shift+C', 'Ctrl+Shift+Insert'], self.copiar_fen)
        acao(m, 'Copiar PGN', None, self.copiar_pgn)
        acao(m, 'Colar Posição ou Partida', ['Ctrl+V', 'Shift+Insert'], self.colar)
        m = b.addMenu('Jogo')
        acao(m, 'Novo Jogo…', 'Ctrl+N', self.novo_jogo)
        m.addSeparator()
        self.acoes['dica'] = acao(m, 'Pedir Dica', 'Ctrl+Shift+H', self.pedir_dica)
        self.acoes['ultimo'] = acao(m, 'Mostrar Último Lance', 'Ctrl+Shift+L', self.mostrar_ultimo)
        m.addSeparator()
        self.acoes['empate'] = acao(m, 'Oferecer Empate…', None, self.oferecer_empate)
        self.acoes['abandonar'] = acao(m, 'Abandonar…', None, self.abandonar)
        m.addSeparator()
        self.a_narrar = acao(m, 'Narrar Lances', None, self.salvar_cfg, marcavel=True)
        self.a_narrar.setChecked(bool(self.cfg.get('narrar', False)))
        self.a_narrar.setEnabled(bool(shutil.which('spd-say')))
        m = b.addMenu('Visualizar')
        acao(m, 'Girar Tabuleiro', 'Ctrl+R', self.girar)
        self.a_registro = acao(m, 'Mostrar Registro de Lances', 'Ctrl+L', self.alternar_registro, marcavel=True)
        self.a_registro.setChecked(self.painel.isVisibleTo(self) or self.cfg.get('registro', True))
        m.addSeparator()
        est = m.addMenu('Tabuleiro')
        g = QActionGroup(self)
        self.a_estilos = {}
        for k, nome in D.ESTILOS:
            a = QAction(nome, self)
            a.setCheckable(True)
            a.setChecked(self.tab.estilo == k)
            a.triggered.connect(lambda _=False, k=k: self.definir_estilo(k))
            g.addAction(a)
            est.addAction(a)
            self.a_estilos[k] = a
        a = acao(m, 'Mostrar Coordenadas', None, lambda: self._opcao('coordenadas'), marcavel=True)
        a.setChecked(self.tab.coordenadas)
        a = acao(m, 'Mostrar Lances Possíveis', None, lambda: self._opcao('mostrar_alvos'), marcavel=True)
        a.setChecked(self.tab.mostrar_alvos)
        a = acao(m, 'Animar Peças', None, lambda: self._opcao('animacao'), marcavel=True)
        a.setChecked(self.tab.animacao)
        m = b.addMenu('Janela')
        acao(m, 'Minimizar', 'Ctrl+M', self.showMinimized)

    def _opcao(self, nome):
        setattr(self.tab, nome, not getattr(self.tab, nome))
        self.tab.update()
        self.salvar_cfg()

    def definir_estilo(self, k):
        self.tab.estilo = k
        self.a_estilos[k].setChecked(True)
        self.tab.update()
        self.salvar_cfg()

    def girar(self):
        self.tab.girado = not self.tab.girado
        self._ordem_painel()
        self.tab.update()
        self.salvar_cfg()

    def alternar_registro(self):
        self.painel.setVisible(not self.painel.isVisible())
        self.a_registro.setChecked(self.painel.isVisible())
        self.salvar_cfg()

    # ---------- jogo
    def humanos(self):
        return [c for c in 'wb' if self.jogadores[c] == 'humano']

    def nome_jogador(self, cor):
        if self.jogadores[cor] == 'computador':
            return 'Computador'
        return 'Você' if len(self.humanos()) == 1 else NOME_COR[cor]

    def nome_motor(self):
        return 'Stockfish' if self.cliente.nome == 'Stockfish' else 'motor próprio'

    def carregar(self, partida, manter_jogadores=False, jogadores=None):
        self.cancelar_motor()
        self.faixa.esconder()
        self.partida = partida
        if jogadores:
            self.jogadores = dict(jogadores)
        elif not manter_jogadores:
            self.jogadores = {'w': 'humano', 'b': 'humano'}
        self.tempos = None
        self.relogio.stop()
        self.tab.definir(partida.pos, partida.ultimo())
        self.atualizar()
        self.vez_do_computador()

    def comecar(self, jogadores, nivel, relogio):
        self.jogadores, self.nivel, self.relogio_cfg = dict(jogadores), int(nivel), int(relogio)
        p = R.Partida()
        for c, tag in (('w', 'White'), ('b', 'Black')):
            p.tags[tag] = (f'Computador (nível {self.nivel})' if self.jogadores[c] == 'computador'
                           else self.nome_jogador(c))
        from datetime import date
        p.tags['Date'] = date.today().strftime('%Y.%m.%d')
        self.arquivo = None
        self.carregar(p, jogadores=self.jogadores)
        # quem joga sozinho de Pretas contra o computador vê as Pretas embaixo
        if self.humanos() == ['b'] and not self.tab.girado or self.humanos() == ['w'] and self.tab.girado:
            self.girar()
        _, seg, inc = RELOGIOS[self.relogio_cfg] if 0 <= self.relogio_cfg < len(RELOGIOS) else RELOGIOS[0]
        if seg:
            self.tempos, self.incremento = {'w': float(seg), 'b': float(seg)}, inc
            self._marca_tempo, self._vez_marcada = None, None
            self.relogio.start()
        self.atualizar()
        self.salvar_cfg()

    def fazer_lance(self, l, animar=True):
        if self.partida.terminada() or l not in self.partida.pos.lances_legais():
            return
        if self.pensando == 'dica':
            self.cancelar_motor()
        antes = self.partida.pos
        vez = antes.vez
        san = self.partida.jogar(l)
        if self.tempos:
            self._descontar()                    # desconta de quem jogou e passa a contar o outro
            self.tempos[vez] += self.incremento
        self.mensagem = ''
        self.tab.definir(self.partida.pos, l, antes if animar else None)
        if som is not None:                     # peça na casa (quando a animação termina): captura e xeque à parte
            nome = 'chess-check' if san[-1:] in '+#' else ('chess-capture' if 'x' in san else 'chess-move')
            QTimer.singleShot(220 if animar else 0, lambda n=nome: som.tocar(n))
        if self.a_narrar.isChecked():
            falar(fala_do_lance(san))
        self.atualizar()
        self.vez_do_computador()

    def vez_do_computador(self):
        if self.partida.terminada() or self.jogadores[self.partida.pos.vez] != 'computador':
            return
        QTimer.singleShot(260, lambda pedido=self.pedido: self._pedir('jogada') if pedido == self.pedido else None)

    def _pedir(self, tipo):
        if self.partida.terminada():
            return
        if tipo == 'jogada' and self.jogadores[self.partida.pos.vez] != 'computador':
            return
        self.pedido += 1
        pedido = self.pedido
        self.pensando = tipo
        fen0 = self.partida.fen_inicial
        ucis = [x.uci() for x in self.partida.lances]
        skill, prof, ms = M.DICA if tipo == 'dica' else M.NIVEIS.get(self.nivel, M.NIVEIS[3])
        cliente = self.cliente

        def trabalho():
            u = ''
            try:
                u = cliente.pensar(fen0, ucis, skill, prof, ms) or ''
            except M.ErroMotor:
                if pedido != self.pedido:
                    return
                if cliente.nome != 'Pomar':              # sem Stockfish: passa ao motor próprio
                    cmd = [sys.executable, os.path.join(AQUI, 'motor.py'), '--uci']
                    if not os.path.isfile(cmd[1]):
                        cmd[1] = '/usr/local/share/pomar/xadrez/motor.py'
                    self.cliente = M.ClienteUCI(cmd, 'Pomar')
                    try:
                        u = self.cliente.pensar(fen0, ucis, skill, prof, ms) or ''
                    except M.ErroMotor:
                        u = ''
            except Exception:                            # nunca derruba a janela
                u = ''
            self.sinais.pensou.emit(pedido, u, tipo)
        threading.Thread(target=trabalho, daemon=True).start()
        self.atualizar()

    def _pensou(self, pedido, u, tipo):
        if pedido != self.pedido:
            return
        self.pensando = None
        pos = self.partida.pos
        l = R.de_uci(u) if u else None
        if l is None or l not in pos.lances_legais():
            # último recurso: o motor próprio aqui mesmo, rápido
            l = M.melhor_lance(pos, nivel=3, limite_s=0.3)
        if l is None:
            self.atualizar()
            return
        if tipo == 'dica':
            self.tab.dica = l
            self.mensagem = 'Dica: ' + pos.san(l)
            self.tab.update()
            self.atualizar()
        else:
            self.fazer_lance(l)

    def cancelar_motor(self):
        self.pedido += 1
        if self.pensando:
            self.pensando = None
            if self.cliente.nome == 'Pomar':
                self.cliente.fechar()                    # o motor próprio não para no meio: recomeça limpo
            else:
                self.cliente.parar()

    def pedir_dica(self):
        if self.partida.terminada() or self.jogadores[self.partida.pos.vez] != 'humano' or self.pensando:
            QApplication.beep()
            return
        self.mensagem = 'Procurando uma dica…'
        self._pedir('dica')

    def mostrar_ultimo(self):
        if len(self.partida.posicoes) < 2:
            QApplication.beep()
            return
        self.tab.ultimo = self.partida.ultimo()
        self.tab.animar(self.partida.posicoes[-2], self.partida.pos, ms=520)
        self.tab.piscar_ultimo()

    def desfazer(self):
        if not self.partida.pode_desfazer():
            QApplication.beep()
            return
        self.cancelar_motor()
        antes = self.partida.pos
        self.partida.desfazer()
        # contra o computador, volta até a vez de uma pessoa
        if self.humanos() and len(self.humanos()) < 2:
            while self.partida.pode_desfazer() and self.jogadores[self.partida.pos.vez] == 'computador':
                self.partida.desfazer()
        self.faixa.esconder()
        self.mensagem = ''
        self.tab.definir(self.partida.pos, self.partida.ultimo(), antes)
        self.atualizar()
        if not self.humanos():
            return
        self.vez_do_computador()

    def refazer(self):
        if not self.partida.pode_refazer():
            QApplication.beep()
            return
        self.cancelar_motor()
        antes = self.partida.pos
        self.partida.refazer()
        if self.humanos() and len(self.humanos()) < 2:
            while self.partida.pode_refazer() and self.jogadores[self.partida.pos.vez] == 'computador':
                self.partida.refazer()
        self.mensagem = ''
        self.tab.definir(self.partida.pos, self.partida.ultimo(), antes)
        self.atualizar()
        if not self.partida.pode_refazer():
            self.vez_do_computador()

    def oferecer_empate(self):
        if self.partida.terminada():
            return
        vez = self.partida.pos.vez
        outro = R.outra(vez)
        if self.jogadores[outro] == 'computador':
            v = self.partida.vantagem() * (1 if outro == 'w' else -1)
            if len(self.partida.lances) >= 30 and v <= 0:
                self.terminar('1/2-1/2', 'acordo')
            else:
                self.mensagem = 'O computador recusou o empate.'
                self.atualizar()
            return
        f = Folha(self.centralWidget(), self.cores, 400)
        f.titulo(f'As {NOME_COR[vez]} oferecem empate', f'As {NOME_COR[outro]} aceitam o empate?')
        f.botoes_rodape([('Recusar', None, 'cancelar'), ('Aceitar Empate', lambda: self.terminar('1/2-1/2', 'acordo'),
                                                          'padrao')])
        f.abrir()

    def abandonar(self):
        if self.partida.terminada():
            return
        vez = self.partida.pos.vez
        if self.jogadores[vez] == 'computador' and self.humanos():
            vez = self.humanos()[0]
        f = Folha(self.centralWidget(), self.cores, 400)
        quem = 'Você quer' if len(self.humanos()) == 1 else f'As {NOME_COR[vez]} querem'
        f.titulo(f'{quem} abandonar a partida?', 'A partida termina e a vitória vai para o outro lado.')
        f.botoes_rodape([('Cancelar', None, 'cancelar'),
                         ('Abandonar', lambda: self.terminar('0-1' if vez == 'w' else '1-0', 'abandono'), 'padrao')])
        f.abrir()

    def terminar(self, resultado, motivo):
        self.cancelar_motor()
        self.partida.encerrar(resultado, motivo)
        self.atualizar()

    # ---------- relógio
    def _descontar(self):
        """Tira do relógio de quem estava jogando o tempo desde a última marca."""
        agora = time.monotonic()
        if self.tempos and self._marca_tempo is not None and self._vez_marcada:
            self.tempos[self._vez_marcada] -= agora - self._marca_tempo
        self._marca_tempo = agora
        self._vez_marcada = self.partida.pos.vez

    def _tique(self):
        if not self.tempos or self.partida.terminada():
            self.relogio.stop()
            return
        self._descontar()
        vez = self.partida.pos.vez
        if self.tempos[vez] <= 0:
            self.tempos[vez] = 0
            outro = R.outra(vez)
            if self.partida.pos.tem_material_para_vencer(outro):
                self.terminar('1-0' if outro == 'w' else '0-1', 'tempo')
            else:
                self.terminar('1/2-1/2', 'tempo')
            return
        for c in 'wb':
            self.cartoes[c].relogio = self.tempos[c]
            self.cartoes[c].update()

    # ---------- interface
    def atualizar(self):
        p = self.partida
        pos = p.pos
        est = p.estado()
        vez = pos.vez
        if est:
            res, motivo = est
            self.status.setText(self.texto_fim(res, motivo, curto=True))
        elif self.pensando == 'jogada':
            self.status.setText(f'As {NOME_COR[vez]} estão pensando…')
        else:
            self.status.setText(('Xeque! ' if pos.em_xeque() else '') + f'Vez das {NOME_COR[vez]}')
        if self.mensagem:
            self.substatus.setText(self.mensagem)
        elif not est and self.jogadores[vez] == 'humano' and len(self.humanos()) == 1:
            self.substatus.setText('Sua vez')
        elif not est and self.jogadores[vez] == 'computador':
            self.substatus.setText(f'Computador · nível {self.nivel}')
        else:
            self.substatus.setText(f'{len(p.lances)} lances' if p.lances else ' ')
        self.tab.interativo = not est and self.jogadores[vez] == 'humano' and self.pensando != 'jogada'
        if self.tab.pos is not pos:
            self.tab.definir(pos, p.ultimo())
        caps = p.capturadas()
        van = p.vantagem()
        for c in 'wb':
            k = self.cartoes[c]
            k.nome = self.nome_jogador(c)
            k.ativo = not est and vez == c
            k.capturou = caps[R.outra(c)]
            k.vantagem = van if c == 'w' else -van
            k.relogio = self.tempos[c] if self.tempos else None
            if est:
                ganhou = est[0] == ('1-0' if c == 'w' else '0-1')
                k.situacao = 'Venceu' if ganhou else ('Empate' if est[0] == '1/2-1/2' else '')
            elif vez == c:
                k.situacao = 'Pensando…' if self.pensando == 'jogada' else ('Em xeque' if pos.em_xeque() else 'Joga agora')
            else:
                k.situacao = f'Nível {self.nivel} · {self.nome_motor()}' if self.jogadores[c] == 'computador' else ''
            k.update()
        self.registro.definir(p.sans, p.inicial.num, p.inicial.vez)
        QTimer.singleShot(0, lambda: self.rolagem.verticalScrollBar().setValue(
            self.rolagem.verticalScrollBar().maximum()))
        self.acoes['desfazer'].setEnabled(p.pode_desfazer())
        self.acoes['refazer'].setEnabled(p.pode_refazer())
        self.acoes['dica'].setEnabled(not est and self.jogadores[vez] == 'humano')
        self.acoes['ultimo'].setEnabled(bool(p.lances))
        self.acoes['empate'].setEnabled(not est)
        self.acoes['abandonar'].setEnabled(not est)
        if est and not self.faixa.isVisible() and getattr(self, '_faixa_de', None) != len(p.lances):
            self._faixa_de = len(p.lances)
            res, motivo = est
            icone = 'empate' if res == '1/2-1/2' else ('K' if res == '1-0' else 'k')
            self.faixa.mostrar(R.MOTIVOS[motivo], self.texto_fim(res, motivo), icone)
            self.relogio.stop()
            if self.a_narrar.isChecked():
                falar(f'{R.MOTIVOS[motivo]}. {self.texto_fim(res, motivo)}')
        elif not est:
            self._faixa_de = None
        titulo = nome_app()
        if self.arquivo:
            titulo = f'{os.path.basename(self.arquivo)} — {titulo}'
        self.setWindowTitle(titulo)

    def texto_fim(self, res, motivo, curto=False):
        if res == '1/2-1/2':
            return 'Empate' + (f' — {R.MOTIVOS[motivo].lower()}' if curto and motivo != 'acordo' else
                               (' por acordo' if curto else ''))
        venc = 'w' if res == '1-0' else 'b'
        if len(self.humanos()) == 1:
            frase = 'Você venceu!' if self.jogadores[venc] == 'humano' else 'O computador venceu'
        else:
            frase = f'As {NOME_COR[venc]} vencem'
        return f'{R.MOTIVOS[motivo]} — {frase}' if curto else frase

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.faixa.isVisible():
            self.faixa.posicionar()
        for f in self.centralWidget().findChildren(Folha):
            f.setGeometry(self.centralWidget().rect())

    # ---------- folha Novo Jogo
    def novo_jogo(self):
        for f in self.centralWidget().findChildren(Folha):
            if f.isVisible():
                return
        f = Folha(self.centralWidget(), self.cores, 460)
        f.titulo('Novo Jogo')
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)
        opcoes = [('humano', 'Pessoa'), ('computador', 'Computador')]
        segs = {}
        for i, c in enumerate('wb'):
            l = QLabel(NOME_COR[c] + ':')
            l.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            l.setFont(fonte(13))
            s = Segmentos(opcoes, self.jogadores.get(c, 'humano'))
            s.cores = self.cores
            segs[c] = s
            g.addWidget(l, i, 0)
            g.addWidget(s, i, 1)
        lf = QLabel('Força:')
        lf.setAlignment(Qt.AlignRight | Qt.AlignTop)
        lf.setFont(fonte(13))
        caixa = QWidget()
        vf = QVBoxLayout(caixa)
        vf.setContentsMargins(0, 2, 0, 0)
        vf.setSpacing(2)
        sl = QSlider(Qt.Horizontal)
        sl.setRange(1, 10)
        sl.setValue(self.nivel)
        sl.setTickPosition(QSlider.TicksBelow)
        sl.setTickInterval(1)
        sl.setPageStep(1)
        c = self.cores
        sl.setStyleSheet(
            f'QSlider::groove:horizontal {{ height: 4px; background: {css(c.controle.darker(110) if not c.escuro else c.controle.lighter(130))};'
            f' border-radius: 2px; }}'
            f' QSlider::sub-page:horizontal {{ background: {css(c.destaque)}; border-radius: 2px; }}'
            f' QSlider::handle:horizontal {{ background: white; border: 1px solid rgba(0,0,0,0.18); width: 18px;'
            f' height: 18px; margin: -8px 0; border-radius: 9px; }}'
            f' QSlider::sub-page:horizontal:disabled {{ background: {css(c.sub)}; }}'
            f' QSlider::handle:horizontal:disabled {{ background: {css(c.controle)}; }}')
        rot = QHBoxLayout()
        for t, al in (('Fácil', Qt.AlignLeft), ('Difícil', Qt.AlignRight)):
            x = QLabel(t)
            x.setFont(fonte(11))
            x.setStyleSheet(f'color: {css(c.sub)};')
            rot.addWidget(x, 1, al)
        vf.addWidget(sl)
        vf.addLayout(rot)
        g.addWidget(lf, 2, 0)
        g.addWidget(caixa, 2, 1)
        lr = QLabel('Relógio:')
        lr.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lr.setFont(fonte(13))
        cb = QComboBox()
        for nome, _, _ in RELOGIOS:
            cb.addItem(nome)
        cb.setCurrentIndex(self.relogio_cfg if 0 <= self.relogio_cfg < len(RELOGIOS) else 0)
        cb.setFixedWidth(170)
        g.addWidget(lr, 3, 0)
        g.addWidget(cb, 3, 1, Qt.AlignLeft)
        motor = QLabel()
        motor.setFont(fonte(11))
        motor.setStyleSheet(f'color: {css(c.sub)};')
        g.addWidget(motor, 4, 1)
        g.setColumnStretch(1, 1)
        f.corpo.addLayout(g)

        def ver():
            tem = any(s.valor == 'computador' for s in segs.values())
            sl.setEnabled(tem)
            lf.setEnabled(tem)
            motor.setText(('Adversário: ' + self.nome_motor())
                          if tem else 'Duas pessoas no mesmo computador')
        for s in segs.values():
            s.escolhido.connect(lambda *_: ver())
        ver()
        f.botoes_rodape([('Cancelar', None, 'cancelar'),
                         ('Começar', lambda: self.comecar({k: s.valor for k, s in segs.items()}, sl.value(),
                                                          cb.currentIndex()), 'padrao')])
        self.folha_novo = f
        self._segs_novo, self._slider_novo, self._relogio_novo = segs, sl, cb
        f.abrir()
        return f

    # ---------- arquivos
    def pasta_padrao(self):
        d = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or os.path.expanduser('~')
        return d

    def abrir(self):
        nome, _ = QFileDialog.getOpenFileName(self, 'Abrir Partida', self.pasta_padrao(),
                                              'Partidas de xadrez (*.pgn);;Todos os arquivos (*)')
        if nome:
            self.abrir_arquivo(nome)

    def abrir_arquivo(self, nome):
        try:
            with open(nome, encoding='utf-8', errors='replace') as f:
                p = R.Partida.de_pgn(f.read())
        except (OSError, ValueError) as e:
            self.mensagem = f'Não foi possível abrir: {e}'
            self.atualizar()
            return False
        self.arquivo = nome
        self.carregar(p)
        return True

    def salvar(self):
        if not self.arquivo:
            return self.salvar_como()
        return self.gravar(self.arquivo)

    def salvar_como(self):
        sugestao = os.path.join(self.pasta_padrao(), 'Partida de Xadrez.pgn')
        nome, _ = QFileDialog.getSaveFileName(self, 'Salvar Partida', sugestao, 'Partidas de xadrez (*.pgn)')
        if not nome:
            return False
        if not nome.lower().endswith('.pgn'):
            nome += '.pgn'
        return self.gravar(nome)

    def gravar(self, nome):
        try:
            with open(nome, 'w', encoding='utf-8') as f:
                f.write(self.partida.pgn())
        except OSError as e:
            self.mensagem = f'Não foi possível salvar: {e}'
            self.atualizar()
            return False
        self.arquivo = nome
        self.atualizar()
        return True

    def copiar_fen(self):
        QApplication.clipboard().setText(self.partida.pos.fen())
        self.mensagem = 'FEN copiado'
        self.atualizar()

    def copiar_pgn(self):
        QApplication.clipboard().setText(self.partida.pgn())
        self.mensagem = 'PGN copiado'
        self.atualizar()

    def colar(self):
        t = (QApplication.clipboard().text() or '').strip()
        if not t:
            QApplication.beep()
            return
        try:
            p = R.Partida(t) if t.count('/') == 7 and '[' not in t and len(t.split()) <= 6 else R.Partida.de_pgn(t)
        except (ValueError, IndexError):
            self.mensagem = 'A área de transferência não tem uma posição (FEN) nem uma partida (PGN)'
            self.atualizar()
            return
        self.arquivo = None
        self.carregar(p)

    def closeEvent(self, e):
        self.cancelar_motor()
        self.cliente.fechar()
        try:
            os.makedirs(DADOS, exist_ok=True)
            if self.partida.lances and not self.partida.terminada():
                with open(ATUAL, 'w', encoding='utf-8') as f:
                    f.write(self.partida.pgn())
            elif os.path.exists(ATUAL):
                os.remove(ATUAL)
        except OSError:
            pass
        self.salvar_cfg()
        super().closeEvent(e)


def main():
    if '--version' in sys.argv:
        print(f'macbook-xadrez {__version__}')
        return
    for k, v in (('XDG_CURRENT_DESKTOP', 'KDE'), ('KDE_FULL_SESSION', 'true'), ('KDE_SESSION_VERSION', '5')):
        os.environ.setdefault(k, v)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    if macmenu:
        macmenu.instalar(app)
    app.setApplicationName(nome_app())
    app.setDesktopFileName('macbook-xadrez')
    ic = QIcon.fromTheme('macbook-xadrez')
    app.setWindowIcon(ic if not ic.isNull() else QIcon(D.icone_app(128)))
    args = sys.argv[1:]
    j = Xadrez(restaurar='--sem-restaurar' not in args and '--lances' not in args and '--fen' not in args)

    def valor(op):
        return args[args.index(op) + 1] if op in args and args.index(op) + 1 < len(args) else None
    if valor('--estilo'):
        j.definir_estilo(valor('--estilo'))
    if valor('--fen'):
        j.carregar(R.Partida(valor('--fen')))
    if valor('--lances'):
        p = R.Partida()
        for s in valor('--lances').split():
            p.jogar_san(s)
        j.carregar(p, jogadores={'w': 'humano', 'b': 'computador'})
    for a in args:
        if a.lower().endswith('.pgn') and os.path.isfile(a):
            j.abrir_arquivo(a)
    j.show()
    if '--novo' in args:
        QTimer.singleShot(400, j.novo_jogo)
    if '--dica' in args:
        QTimer.singleShot(600, j.pedir_dica)
    if shutil.which('wmctrl'):
        QTimer.singleShot(250, lambda: subprocess.call(['wmctrl', '-ia', hex(int(j.winId()))], stderr=subprocess.DEVNULL))
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
