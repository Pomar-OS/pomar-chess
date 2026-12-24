"""Desenho do Xadrez: peças vetoriais próprias (estilo Staunton) e tabuleiros de madeira, mármore, ardósia e clássico.

Tudo é desenhado com QPainterPath numa caixa de 100×100 e guardado em QPixmap por tamanho: pintar o tabuleiro
é só copiar imagens (leve para a Intel HD 3000). Nenhuma imagem de terceiros.
"""
import random

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap,
                         QRadialGradient, QTransform)

__version__ = '1.0.0'


# ---------------------------------------------------------------- peças

def _ret(x0, y0, x1, y1, r=0):
    p = QPainterPath()
    p.addRoundedRect(QRectF(x0, y0, x1 - x0, y1 - y0), r, r)
    return p


def _circ(cx, cy, r):
    p = QPainterPath()
    p.addEllipse(QPointF(cx, cy), r, r)
    return p


def _unir(*ps):
    r = ps[0]
    for p in ps[1:]:
        r = r.united(p)
    return r.simplified()


def _base(topo=79):
    """Pedestal comum: degrau largo e anel."""
    return _unir(_ret(21, topo + 1, 79, 90, 4.5), _ret(27, topo - 6, 73, topo + 2, 3))


def silhueta(tipo):
    """(contorno, [linhas de detalhe], [pontos cheios]) da peça, na caixa 100×100."""
    det, pts = [], []
    if tipo == 'p':
        corpo = QPainterPath()
        corpo.moveTo(41, 46)
        corpo.cubicTo(41, 58, 34, 66, 31, 75)
        corpo.lineTo(69, 75)
        corpo.cubicTo(66, 66, 59, 58, 59, 46)
        corpo.closeSubpath()
        c = _unir(_base(), corpo, _ret(36, 40, 64, 47, 3.5), _circ(50, 29, 12.5))
        det += [((36, 47), (64, 47)), ((28, 80), (72, 80))]
    elif tipo == 'r':
        corpo = QPainterPath()
        corpo.moveTo(35, 41)
        corpo.lineTo(65, 41)
        corpo.lineTo(68, 73)
        corpo.lineTo(32, 73)
        corpo.closeSubpath()
        topo = _unir(_ret(27, 15, 38, 35, 1.5), _ret(44.5, 15, 55.5, 35, 1.5), _ret(62, 15, 73, 35, 1.5),
                     _ret(27, 24, 73, 36, 1.5))
        c = _unir(_base(), corpo, _ret(29, 34, 71, 42, 2), topo)
        det += [((30, 42), (70, 42)), ((29, 35), (71, 35)), ((32, 73), (68, 73)), ((28, 80), (72, 80))]
    elif tipo == 'b':
        mitra = QPainterPath()
        mitra.moveTo(50, 19)
        mitra.cubicTo(65, 27, 72, 43, 65, 56)
        mitra.lineTo(61, 63)
        mitra.lineTo(39, 63)
        mitra.lineTo(35, 56)
        mitra.cubicTo(28, 43, 35, 27, 50, 19)
        mitra.closeSubpath()
        c = _unir(_base(), _ret(37, 61, 63, 74, 3), mitra, _circ(50, 15, 5.5))
        det += [((55, 31), (46, 44)), ((40, 63), (60, 63)), ((28, 80), (72, 80))]
    elif tipo == 'q':
        corpo = QPainterPath()
        corpo.moveTo(35, 72)
        corpo.cubicTo(34, 58, 28, 44, 21, 30)
        corpo.lineTo(34, 45)
        corpo.lineTo(36, 25)
        corpo.lineTo(44, 43)
        corpo.lineTo(50, 22)
        corpo.lineTo(56, 43)
        corpo.lineTo(64, 25)
        corpo.lineTo(66, 45)
        corpo.lineTo(79, 30)
        corpo.cubicTo(72, 44, 66, 58, 65, 72)
        corpo.closeSubpath()
        c = _unir(_base(), corpo, _circ(21, 27, 4.2), _circ(36, 22, 4.2), _circ(50, 18.5, 4.5),
                  _circ(64, 22, 4.2), _circ(79, 27, 4.2))
        det += [((33, 58), (67, 58), 'arco'), ((35, 72), (65, 72)), ((28, 80), (72, 80))]
    elif tipo == 'k':
        corpo = QPainterPath()
        corpo.moveTo(36, 72)
        corpo.cubicTo(33, 60, 22, 52, 23, 41)
        corpo.cubicTo(24, 31, 39, 28, 50, 40)
        corpo.cubicTo(61, 28, 76, 31, 77, 41)
        corpo.cubicTo(78, 52, 67, 60, 64, 72)
        corpo.closeSubpath()
        cupula = QPainterPath()
        cupula.moveTo(42, 40)
        cupula.cubicTo(42, 30, 46, 26, 50, 26)
        cupula.cubicTo(54, 26, 58, 30, 58, 40)
        cupula.closeSubpath()
        c = _unir(_base(), corpo, cupula, _ret(47, 7, 53, 28, 1.2), _ret(42, 12.5, 58, 18.5, 1.2))
        det += [((50, 40), (50, 58)), ((33, 58), (67, 58), 'arco'), ((36, 72), (64, 72)), ((28, 80), (72, 80))]
    else:                                   # cavalo, olhando para a esquerda
        k = QPainterPath()
        k.moveTo(31, 74)
        k.cubicTo(31, 64, 39, 58, 46, 52)
        k.cubicTo(41, 51, 34, 55, 27, 58.5)
        k.cubicTo(22, 61, 16, 58, 17, 52)
        k.cubicTo(17.5, 47, 22, 43, 27, 38.5)
        k.cubicTo(32, 33, 37, 25, 44, 20)
        k.lineTo(46, 9.5)
        k.lineTo(53, 17)
        k.cubicTo(68, 20, 79, 34, 79, 52)
        k.cubicTo(79, 62, 75, 69, 71, 74)
        k.closeSubpath()
        c = _unir(_base(), k)
        det += [((56, 21), (70, 40), 'crina'), ((28, 80), (72, 80)), ((31, 74), (71, 74))]
        pts += [(40.5, 31, 2.6), (22.5, 51.5, 1.5)]
    return c, det, pts


def desenhar_peca(p, peca, r, sombra=True):
    """Pinta a peça (letra do FEN) no retângulo r (quadrado)."""
    branca = peca.isupper()
    contorno, det, pts = silhueta(peca.lower())
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(r.x(), r.y())
    s = r.width() / 100.0
    p.scale(s, s)
    if sombra:
        g = QRadialGradient(QPointF(52, 90), 34)
        g.setColorAt(0, QColor(0, 0, 0, 80))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QRectF(16, 84, 72, 12))
    grad = QLinearGradient(25, 10, 78, 90)
    if branca:
        grad.setColorAt(0, QColor('#ffffff'))
        grad.setColorAt(0.55, QColor('#f3efe6'))
        grad.setColorAt(1, QColor('#cfc7b6'))
        traco, linha_det = QColor('#2a2622'), QColor('#2a2622')
    else:
        grad.setColorAt(0, QColor('#5b5652'))
        grad.setColorAt(0.5, QColor('#2b2826'))
        grad.setColorAt(1, QColor('#121110'))
        traco, linha_det = QColor('#0b0a09'), QColor(235, 228, 214, 150)
    p.setBrush(QBrush(grad))
    p.setPen(QPen(traco, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(contorno)
    # brilho suave à esquerda (volume)
    p.save()
    p.setClipPath(contorno)
    brilho = QLinearGradient(20, 0, 60, 0)
    brilho.setColorAt(0, QColor(255, 255, 255, 120 if branca else 60))
    brilho.setColorAt(1, QColor(255, 255, 255, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(brilho)
    p.drawRect(QRectF(0, 0, 50, 100))
    p.restore()
    p.setPen(QPen(linha_det, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    for d in det:
        (x0, y0), (x1, y1) = d[0], d[1]
        if len(d) > 2 and d[2] == 'arco':
            q = QPainterPath()
            q.moveTo(x0, y0)
            q.quadTo((x0 + x1) / 2, y0 + 5, x1, y1)
            p.drawPath(q)
        elif len(d) > 2 and d[2] == 'crina':
            q = QPainterPath()
            q.moveTo(x0, y0)
            q.cubicTo(66, 26, 72, 36, 73, 52)
            q.moveTo(x0 + 2, y0 + 8)
            q.cubicTo(62, 34, 66, 44, 67, 56)
            p.drawPath(q)
        else:
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
    p.setPen(Qt.NoPen)
    p.setBrush(traco if branca else QColor(235, 228, 214, 200))
    for x, y, rr in pts:
        p.drawEllipse(QPointF(x, y), rr, rr)
    p.restore()


def desenhar_figura(p, tipo, r, cor, vazada=False):
    """Figura da notação (como as do Mac): a silhueta cheia na cor do texto; vazada = só o contorno."""
    contorno, _, _ = silhueta(tipo.lower())
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(r.x(), r.y())
    s = r.width() / 100.0
    p.scale(s, s)
    corte = None
    if tipo.lower() == 'b':                 # o corte da mitra distingue o bispo do peão em tamanho pequeno
        corte = QPainterPath(QPointF(57, 29))
        corte.lineTo(45, 45)
    if vazada:
        p.setPen(QPen(cor, 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(contorno)
        if corte:
            p.drawPath(corte)
    else:
        if corte:
            st = QPainterPathStroker()
            st.setWidth(8)
            st.setCapStyle(Qt.RoundCap)
            contorno = contorno.subtracted(st.createStroke(corte))
        p.setPen(QPen(cor, 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(cor)
        p.drawPath(contorno)
    p.restore()


_cache_pecas = {}


def pixmap_peca(peca, tam, dpr=1.0):
    chave = (peca, int(tam), dpr)
    pm = _cache_pecas.get(chave)
    if pm is None:
        n = max(1, int(tam * dpr))
        pm = QPixmap(n, n)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        desenhar_peca(q, peca, QRectF(0, 0, n, n))
        q.end()
        pm.setDevicePixelRatio(dpr)
        if len(_cache_pecas) > 200:
            _cache_pecas.clear()
        _cache_pecas[chave] = pm
    return pm


# ---------------------------------------------------------------- tabuleiros

ESTILOS = [('madeira', 'Madeira'), ('marmore', 'Mármore'), ('ardosia', 'Ardósia'), ('classico', 'Clássico')]
# (casa clara, casa escura, moldura, texto das coordenadas)
CORES_ESTILO = {
    'madeira': ('#e9cc9c', '#a9713f', '#5a3a22', '#f0dcb8'),
    'marmore': ('#ece8e1', '#5f6f6a', '#2f3533', '#e8e4dc'),
    'ardosia': ('#dfe4ea', '#8a9cab', '#3d4752', '#e2e7ec'),
    'classico': ('#efeed3', '#779556', '#33402a', '#e9ecd8'),
}


def _veio_madeira(p, r, base, rnd, vertical):
    """Uma casa de madeira: base com gradiente e veios ondulados."""
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, base.lighter(106))
    g.setColorAt(1, base.darker(106))
    p.fillRect(r, g)
    p.save()
    p.setClipRect(r)
    p.translate(r.center())
    if vertical:
        p.rotate(90)
    w, h = r.width(), r.height()
    n = 15
    for i in range(n):
        y = -h / 2 + (i + rnd.random()) * h / n
        c = base.darker(112 + rnd.randint(0, 22))
        c.setAlpha(rnd.randint(45, 110))
        p.setPen(QPen(c, max(0.6, rnd.uniform(0.5, 1.6) * w / 80)))
        caminho = QPainterPath(QPointF(-w, y))
        amp = rnd.uniform(0.5, 2.6) * h / 80
        fase = rnd.uniform(0, 6.28)
        passos = 6
        for k in range(1, passos + 1):
            x = -w + k * (2 * w / passos)
            import math
            caminho.lineTo(x, y + math.sin(fase + k * 1.1) * amp)
        p.drawPath(caminho)
    # um nó de madeira de vez em quando
    if rnd.random() < 0.18:
        c = base.darker(135)
        c.setAlpha(70)
        p.setPen(QPen(c, max(0.8, w / 90)))
        p.setBrush(Qt.NoBrush)
        cx, cy = rnd.uniform(-w / 4, w / 4), rnd.uniform(-h / 4, h / 4)
        for k in range(3):
            p.drawEllipse(QPointF(cx, cy), w / 12 + k * w / 22, h / 30 + k * h / 50)
    p.restore()


def _marmore(p, r, base, rnd, escura):
    g = QRadialGradient(r.center() + QPointF(rnd.uniform(-r.width() / 3, r.width() / 3), 0), r.width())
    g.setColorAt(0, base.lighter(108))
    g.setColorAt(1, base.darker(108))
    p.fillRect(r, g)
    p.save()
    p.setClipRect(r)
    # manchas suaves
    for _ in range(4):
        c = QColor(base.lighter(120) if escura else base.darker(110))
        c.setAlpha(40)
        rg = QRadialGradient(QPointF(r.x() + rnd.random() * r.width(), r.y() + rnd.random() * r.height()),
                             r.width() * rnd.uniform(0.2, 0.5))
        rg.setColorAt(0, c)
        rg.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
        p.fillRect(r, rg)
    # veios
    for _ in range(rnd.choice((0, 1, 1, 2))):
        x, y = r.x() + rnd.random() * r.width(), r.y() - 2
        pontos = [QPointF(x, y)]
        ang = rnd.uniform(-0.6, 0.9)
        while y < r.bottom() + 2 and r.x() - 10 < x < r.right() + 10:
            x += rnd.uniform(-1, 1) * r.width() / 14 + ang * r.width() / 10
            y += r.height() / 6
            pontos.append(QPointF(x, y))
        caminho = QPainterPath(pontos[0])
        for a, b in zip(pontos[1:], pontos[2:]):         # curva suave pelos pontos médios
            caminho.quadTo(a, (a + b) / 2)
        if len(pontos) > 1:
            caminho.lineTo(pontos[-1])
        c = QColor(255, 255, 255, 70) if escura else QColor(120, 120, 125, 60)
        largo = QColor(c)
        largo.setAlpha(c.alpha() // 5)
        p.setPen(QPen(largo, r.width() / 22))
        p.drawPath(caminho)
        p.setPen(QPen(c, max(0.6, r.width() / 80)))
        p.drawPath(caminho)
    p.restore()


def _plano(p, r, base, rnd, escura):
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, base.lighter(103))
    g.setColorAt(1, base.darker(103))
    p.fillRect(r, g)


_cache_tab = {}


def pixmap_casas(estilo, tam, dpr=1.0):
    """As 64 casas (a8 no canto superior esquerdo), num pixmap quadrado de lado tam."""
    chave = (estilo, int(tam), dpr)
    pm = _cache_tab.get(chave)
    if pm is not None:
        return pm
    n = max(8, int(tam * dpr))
    img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    clara, escura = (QColor(c) for c in CORES_ESTILO.get(estilo, CORES_ESTILO['madeira'])[:2])
    rnd = random.Random(7)
    lado = n / 8
    for f in range(8):
        for c in range(8):
            r = QRectF(round(c * lado), round(f * lado), round((c + 1) * lado) - round(c * lado),
                       round((f + 1) * lado) - round(f * lado))
            e_escura = (f + c) % 2 == 1
            base = escura if e_escura else clara
            if estilo == 'madeira':
                _veio_madeira(p, r, base, rnd, vertical=(f + c) % 2 == 0)
            elif estilo == 'marmore':
                _marmore(p, r, base, rnd, e_escura)
            else:
                _plano(p, r, base, rnd, e_escura)
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    if len(_cache_tab) > 8:
        _cache_tab.clear()
    _cache_tab[chave] = pm
    return pm


def pintar_moldura(p, r, estilo, escuro):
    """Moldura em volta das casas (r é o retângulo de fora)."""
    cor = QColor(CORES_ESTILO.get(estilo, CORES_ESTILO['madeira'])[2])
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    # sombra
    for i in range(10, 0, -2):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 10 if not escuro else 18))
        p.drawRoundedRect(r.adjusted(-i * 0.6, -i * 0.3, i * 0.6, i * 1.1), 10 + i * 0.5, 10 + i * 0.5)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, cor.lighter(125))
    g.setColorAt(0.5, cor)
    g.setColorAt(1, cor.darker(125))
    p.setBrush(g)
    p.drawRoundedRect(r, 9, 9)
    if estilo == 'madeira':
        rnd = random.Random(3)
        p.setClipRect(r)
        for i in range(40):
            y = r.y() + rnd.random() * r.height()
            c = cor.darker(130)
            c.setAlpha(50)
            p.setPen(QPen(c, 0.8))
            p.drawLine(QPointF(r.x(), y), QPointF(r.right(), y + rnd.uniform(-3, 3)))
        p.setClipping(False)
    p.setPen(QPen(QColor(255, 255, 255, 40), 1))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 8, 8)
    p.restore()


def cor_coordenadas(estilo):
    return QColor(CORES_ESTILO.get(estilo, CORES_ESTILO['madeira'])[3])


def icone_app(tam=256):
    """Ícone do app: um cavalo branco sobre um quadrado arredondado de madeira escura e clara."""
    pm = QPixmap(tam, tam)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(tam * 0.08, tam * 0.08, tam * 0.84, tam * 0.84)
    caminho = QPainterPath()
    caminho.addRoundedRect(r, tam * 0.19, tam * 0.19)
    p.setClipPath(caminho)
    casas = pixmap_casas('madeira', tam * 0.84 / 2)
    p.drawPixmap(r.topLeft(), casas.copy(0, 0, casas.width() // 4, casas.height() // 4).scaled(
        int(r.width()), int(r.height()), Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    p.setClipping(False)
    desenhar_peca(p, 'N', QRectF(tam * 0.17, tam * 0.13, tam * 0.66, tam * 0.66))
    p.end()
    return pm
