"""Regras do xadrez do Xadrez do Pomar: posição, lances legais, notação algébrica (SAN), FEN, PGN e fim de jogo.

Módulo próprio, sem dependências (conferido por perft no teste). Casas de 0 (a1) a 63 (h8): casa = fileira*8 + coluna.
Peças: letras do FEN ('P N B R Q K' brancas, minúsculas pretas). Cores: 'w' (brancas) e 'b' (pretas).
"""
import re
from collections import namedtuple

__version__ = '1.0.0'

INICIAL = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
COLUNAS = 'abcdefgh'
NOMES_PECA = {'p': 'Peão', 'n': 'Cavalo', 'b': 'Bispo', 'r': 'Torre', 'q': 'Dama', 'k': 'Rei'}
VALOR = {'p': 1, 'n': 3, 'b': 3, 'r': 5, 'q': 9, 'k': 0}

Lance = namedtuple('Lance', 'de para promo')
Lance.__new__.__defaults__ = (None,)
Lance.uci = lambda self: nome_casa(self.de) + nome_casa(self.para) + (self.promo or '')


def nome_casa(s):
    return COLUNAS[s % 8] + str(s // 8 + 1)


def casa(n):
    return (int(n[1]) - 1) * 8 + COLUNAS.index(n[0])


def cor_de(peca):
    return 'w' if peca.isupper() else 'b'


def outra(cor):
    return 'b' if cor == 'w' else 'w'


def de_uci(t):
    t = t.strip().lower()
    if not re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?', t):
        return None
    return Lance(casa(t[:2]), casa(t[2:4]), t[4] if len(t) > 4 else None)


# ---------------------------------------------------------------- tabelas pré-calculadas

def _tabelas():
    cav, rei, raios_t, raios_b, peao_de = [], [], [], [], {'w': [], 'b': []}
    for s in range(64):
        c, f = s % 8, s // 8

        def alvo(dc, df):
            return (f + df) * 8 + c + dc if 0 <= c + dc < 8 and 0 <= f + df < 8 else None
        cav.append([x for x in (alvo(a, b) for a, b in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1),
                                                         (-2, 1), (-1, 2))) if x is not None])
        rei.append([x for x in (alvo(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b) if x is not None])

        def raio(dc, df):
            r, k = [], 1
            while True:
                x = alvo(dc * k, df * k)
                if x is None:
                    return r
                r.append(x)
                k += 1
        raios_t.append([r for r in (raio(1, 0), raio(-1, 0), raio(0, 1), raio(0, -1)) if r])
        raios_b.append([r for r in (raio(1, 1), raio(-1, 1), raio(1, -1), raio(-1, -1)) if r])
        # de onde um peão daquela cor ataca esta casa
        peao_de['w'].append([x for x in (alvo(-1, -1), alvo(1, -1)) if x is not None])
        peao_de['b'].append([x for x in (alvo(-1, 1), alvo(1, 1)) if x is not None])
    return cav, rei, raios_t, raios_b, peao_de


CAVALO, REI, RAIOS_T, RAIOS_B, PEAO_DE = _tabelas()
# roques perdidos quando uma peça sai ou é capturada nesta casa
_PERDE = {0: 'Q', 7: 'K', 4: 'KQ', 56: 'q', 63: 'k', 60: 'kq'}


class ErroFEN(ValueError):
    pass


class ErroPGN(ValueError):
    pass


class Posicao:
    __slots__ = ('tab', 'vez', 'roque', 'ep', 'meio', 'num', '_legais')

    def __init__(self, tab, vez='w', roque='', ep=None, meio=0, num=1):
        self.tab, self.vez, self.roque, self.ep, self.meio, self.num = tab, vez, roque, ep, meio, num
        self._legais = None

    # ---------- FEN
    @classmethod
    def de_fen(cls, fen=INICIAL):
        partes = fen.strip().split()
        if len(partes) < 4:
            raise ErroFEN('FEN incompleto')
        linhas = partes[0].split('/')
        if len(linhas) != 8:
            raise ErroFEN('o tabuleiro precisa de 8 fileiras')
        tab = [None] * 64
        for i, linha in enumerate(linhas):
            f, c = 7 - i, 0
            for ch in linha:
                if ch.isdigit():
                    c += int(ch)
                elif ch.lower() in 'pnbrqk':
                    if c > 7:
                        raise ErroFEN('fileira longa demais')
                    tab[f * 8 + c] = ch
                    c += 1
                else:
                    raise ErroFEN(f'peça desconhecida: {ch}')
            if c != 8:
                raise ErroFEN('fileira com tamanho errado')
        if partes[1] not in ('w', 'b'):
            raise ErroFEN('vez inválida')
        if tab.count('K') != 1 or tab.count('k') != 1:
            raise ErroFEN('cada lado precisa de um rei')
        roque = '' if partes[2] == '-' else ''.join(x for x in 'KQkq' if x in partes[2])
        # direitos de roque só valem com rei e torre no lugar
        roque = ''.join(x for x in roque if tab[{'K': 4, 'Q': 4, 'k': 60, 'q': 60}[x]] == ('K' if x.isupper() else 'k')
                        and tab[{'K': 7, 'Q': 0, 'k': 63, 'q': 56}[x]] == ('R' if x.isupper() else 'r'))
        ep = None if partes[3] == '-' else casa(partes[3])
        meio = int(partes[4]) if len(partes) > 4 else 0
        num = int(partes[5]) if len(partes) > 5 else 1
        p = cls(tab, partes[1], roque, ep, meio, max(1, num))
        if p.atacada(p.rei(outra(p.vez)), p.vez):
            raise ErroFEN('o lado que não joga está em xeque')
        return p

    def fen(self):
        linhas = []
        for f in range(7, -1, -1):
            s, vazio = '', 0
            for c in range(8):
                x = self.tab[f * 8 + c]
                if x is None:
                    vazio += 1
                else:
                    s += (str(vazio) if vazio else '') + x
                    vazio = 0
            linhas.append(s + (str(vazio) if vazio else ''))
        ep = nome_casa(self.ep) if self.ep is not None else '-'
        return f"{'/'.join(linhas)} {self.vez} {self.roque or '-'} {ep} {self.meio} {self.num}"

    def chave(self):
        """Identidade para a repetição: peças, vez, roques e en passant só se ele for possível de fato."""
        ep = self.ep if self.ep is not None and any(
            l.para == self.ep and self.tab[l.de].lower() == 'p' for l in self.lances_legais()) else None
        return (tuple(self.tab), self.vez, self.roque, ep)

    # ---------- ataques
    def rei(self, cor):
        return self.tab.index('K' if cor == 'w' else 'k')

    def atacada(self, s, por):
        """A casa s está atacada pelas peças da cor `por`?"""
        t = self.tab
        if por == 'w':
            P, N, B, R, Q, K = 'PNBRQK'
        else:
            P, N, B, R, Q, K = 'pnbrqk'
        for x in PEAO_DE[por][s]:
            if t[x] == P:
                return True
        for x in CAVALO[s]:
            if t[x] == N:
                return True
        for x in REI[s]:
            if t[x] == K:
                return True
        for raio in RAIOS_T[s]:
            for x in raio:
                y = t[x]
                if y is not None:
                    if y == R or y == Q:
                        return True
                    break
        for raio in RAIOS_B[s]:
            for x in raio:
                y = t[x]
                if y is not None:
                    if y == B or y == Q:
                        return True
                    break
        return False

    def em_xeque(self):
        return self.atacada(self.rei(self.vez), outra(self.vez))

    # ---------- geração
    def pseudo(self):
        t, cor = self.tab, self.vez
        branco = cor == 'w'
        res = []
        for s in range(64):
            p = t[s]
            if p is None or p.isupper() != branco:
                continue
            k = p.lower()
            if k == 'p':
                passo = 8 if branco else -8
                f = s // 8
                ultima = 6 if branco else 1
                um = s + passo
                if t[um] is None:
                    if f == ultima:
                        res.extend(Lance(s, um, q) for q in 'qrbn')
                    else:
                        res.append(Lance(s, um))
                        if f == (1 if branco else 6) and t[um + passo] is None:
                            res.append(Lance(s, um + passo))
                for x in (s + passo - 1, s + passo + 1):
                    if abs(x % 8 - s % 8) != 1:
                        continue
                    y = t[x]
                    if (y is not None and y.isupper() != branco) or x == self.ep:
                        if f == ultima:
                            res.extend(Lance(s, x, q) for q in 'qrbn')
                        else:
                            res.append(Lance(s, x))
            elif k == 'n' or k == 'k':
                for x in (CAVALO if k == 'n' else REI)[s]:
                    y = t[x]
                    if y is None or y.isupper() != branco:
                        res.append(Lance(s, x))
            else:
                raios = (RAIOS_T[s] if k == 'r' else RAIOS_B[s] if k == 'b' else RAIOS_T[s] + RAIOS_B[s])
                for raio in raios:
                    for x in raio:
                        y = t[x]
                        if y is None:
                            res.append(Lance(s, x))
                        else:
                            if y.isupper() != branco:
                                res.append(Lance(s, x))
                            break
        # roques
        if self.roque:
            inimigo = outra(cor)
            base = 0 if branco else 56
            lados = ('K', 'Q') if branco else ('k', 'q')
            if any(x in self.roque for x in lados) and not self.atacada(base + 4, inimigo):
                if lados[0] in self.roque and t[base + 5] is None and t[base + 6] is None and \
                        not self.atacada(base + 5, inimigo) and not self.atacada(base + 6, inimigo):
                    res.append(Lance(base + 4, base + 6))
                if lados[1] in self.roque and t[base + 3] is None and t[base + 2] is None and t[base + 1] is None and \
                        not self.atacada(base + 3, inimigo) and not self.atacada(base + 2, inimigo):
                    res.append(Lance(base + 4, base + 2))
        return res

    def lances_legais(self):
        if self._legais is None:
            cor, inimigo = self.vez, outra(self.vez)
            leg = []
            for l in self.pseudo():
                n = self.jogar(l, conferir=False)
                if not n.atacada(n.rei(cor), inimigo):
                    leg.append(l)
            self._legais = leg
        return self._legais

    def legal(self, l):
        return l in self.lances_legais()

    def jogar(self, l, conferir=True):
        """Nova posição depois do lance (a atual não muda)."""
        if conferir and l not in self.lances_legais():
            raise ValueError(f'lance ilegal: {l.uci()}')
        t = self.tab[:]
        p = t[l.de]
        k = p.lower()
        captura = t[l.para] is not None
        t[l.para] = p
        t[l.de] = None
        ep = None
        if k == 'p':
            if l.para == self.ep and not captura:
                t[l.para + (-8 if p == 'P' else 8)] = None
                captura = True
            if l.promo:
                t[l.para] = l.promo.upper() if p == 'P' else l.promo
            if abs(l.para - l.de) == 16:
                ep = (l.para + l.de) // 2
        elif k == 'k' and abs(l.para - l.de) == 2:
            if l.para > l.de:
                t[l.de + 1], t[l.de + 3] = t[l.de + 3], None
            else:
                t[l.de - 1], t[l.de - 4] = t[l.de - 4], None
        roque = self.roque
        if roque:
            for s in (l.de, l.para):
                if s in _PERDE:
                    roque = ''.join(x for x in roque if x not in _PERDE[s])
        meio = 0 if (k == 'p' or captura) else self.meio + 1
        num = self.num + (1 if self.vez == 'b' else 0)
        return Posicao(t, outra(self.vez), roque, ep, meio, num)

    # ---------- informações do lance
    def e_captura(self, l):
        return self.tab[l.para] is not None or (self.tab[l.de] in ('P', 'p') and l.para == self.ep)

    def e_roque(self, l):
        return self.tab[l.de] in ('K', 'k') and abs(l.para - l.de) == 2

    def e_en_passant(self, l):
        return self.tab[l.de] in ('P', 'p') and l.para == self.ep and self.tab[l.para] is None

    def precisa_promocao(self, de, para):
        p = self.tab[de]
        return p in ('P', 'p') and para // 8 in (0, 7) and any(
            l.de == de and l.para == para and l.promo for l in self.lances_legais())

    # ---------- SAN
    def san(self, l, sufixo=True):
        t = self.tab
        p = t[l.de]
        k = p.upper()
        if self.e_roque(l):
            s = 'O-O' if l.para > l.de else 'O-O-O'
        elif k == 'P':
            s = (COLUNAS[l.de % 8] + 'x' if self.e_captura(l) else '') + nome_casa(l.para)
            if l.promo:
                s += '=' + l.promo.upper()
        else:
            rivais = [m.de for m in self.lances_legais() if m.para == l.para and m.de != l.de and t[m.de] == p]
            dis = ''
            if rivais:
                if all(r % 8 != l.de % 8 for r in rivais):
                    dis = COLUNAS[l.de % 8]
                elif all(r // 8 != l.de // 8 for r in rivais):
                    dis = str(l.de // 8 + 1)
                else:
                    dis = nome_casa(l.de)
            s = k + dis + ('x' if self.e_captura(l) else '') + nome_casa(l.para)
        if sufixo:
            n = self.jogar(l, conferir=False)
            if n.em_xeque():
                s += '#' if not n.lances_legais() else '+'
        return s

    def lance_de_san(self, texto):
        """Lance a partir do SAN (aceita 0-0, e8Q, sufixos !? +#) ou do UCI. None se não houver."""
        t = re.sub(r'[+#!?]+$', '', texto.strip()).replace('0-0-0', 'O-O-O').replace('0-0', 'O-O')
        if not t:
            return None
        u = de_uci(t) if re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbnQRBN]?', t) else None
        if u and u in self.lances_legais():
            return u
        alvo = t.replace('=', '')
        for l in self.lances_legais():
            s = self.san(l, sufixo=False)
            if s == t or s.replace('=', '') == alvo:
                return l
        # promoção sem a letra da peça ou com minúscula (e8q)
        m = re.fullmatch(r'([a-h]x)?([a-h][18])=?([qrbnQRBN])', t)
        if m:
            for l in self.lances_legais():
                if l.promo == m.group(3).lower() and self.san(l, False).replace('=', '').lower() == alvo.lower():
                    return l
        return None

    # ---------- material
    def material_insuficiente(self):
        resto = [(s, p) for s, p in enumerate(self.tab) if p is not None and p not in ('K', 'k')]
        if not resto:
            return True
        if any(p.lower() in 'prq' for _, p in resto):
            return False
        if len(resto) == 1:                     # rei e um bispo ou um cavalo contra rei
            return True
        if all(p.lower() == 'b' for _, p in resto):        # só bispos, todos na mesma cor de casa
            return len({(s % 8 + s // 8) % 2 for s, _ in resto}) == 1
        return False

    def tem_material_para_vencer(self, cor):
        """Para a queda da bandeira: o lado `cor` ainda poderia dar mate?"""
        suas = [p for p in self.tab if p is not None and cor_de(p) == cor and p.lower() != 'k']
        if not suas:
            return False
        if any(p.lower() in 'prq' for p in suas):
            return True
        return len(suas) >= 2 or bool([p for p in self.tab if p is not None and cor_de(p) != cor and p.lower() != 'k'])


def perft(pos, prof):
    if prof == 0:
        return 1
    lances = pos.lances_legais()
    if prof == 1:
        return len(lances)
    return sum(perft(pos.jogar(l, conferir=False), prof - 1) for l in lances)


# ---------------------------------------------------------------- partida

RESULTADOS = ('1-0', '0-1', '1/2-1/2')
MOTIVOS = {
    'mate': 'Xeque-mate', 'afogamento': 'Afogamento', 'repeticao': 'Repetição tripla',
    'cinquenta': 'Regra dos 50 lances', 'material': 'Material insuficiente', 'abandono': 'Abandono',
    'acordo': 'Empate por acordo', 'tempo': 'Tempo esgotado',
}


class Partida:
    """A partida: posições, lances em SAN, desfazer/refazer, fim de jogo e PGN."""

    def __init__(self, fen=INICIAL):
        self.inicial = Posicao.de_fen(fen)
        self.fen_inicial = self.inicial.fen()
        self.posicoes = [self.inicial]
        self.lances, self.sans = [], []
        self.a_refazer = []                  # [(lance, san)]
        self.manual = None                   # (resultado, motivo): abandono, acordo, tempo
        self.tags = {'Event': 'Partida', 'Site': 'Pomar OS', 'Date': '????.??.??', 'Round': '-',
                     'White': 'Brancas', 'Black': 'Pretas'}
        self._chaves = [self.inicial.chave()]

    @property
    def pos(self):
        return self.posicoes[-1]

    def jogar(self, l):
        if self.terminada():
            raise ValueError('a partida terminou')
        san = self.pos.san(l)
        nova = self.pos.jogar(l)
        self.posicoes.append(nova)
        self._chaves.append(nova.chave())
        self.lances.append(l)
        self.sans.append(san)
        self.a_refazer.clear()
        return san

    def jogar_san(self, texto):
        l = self.pos.lance_de_san(texto)
        if l is None:
            raise ValueError(f'lance inválido: {texto}')
        return self.jogar(l)

    def desfazer(self):
        if not self.lances:
            return None
        self.manual = None
        self.posicoes.pop()
        self._chaves.pop()
        l, s = self.lances.pop(), self.sans.pop()
        self.a_refazer.append((l, s))
        return l

    def refazer(self):
        if not self.a_refazer or self.terminada():
            return None
        l, s = self.a_refazer.pop()
        guardado = list(self.a_refazer)
        self.jogar(l)
        self.a_refazer = guardado
        return l

    def pode_desfazer(self):
        return bool(self.lances)

    def pode_refazer(self):
        return bool(self.a_refazer) and not self.terminada()

    def encerrar(self, resultado, motivo):
        self.manual = (resultado, motivo)

    def estado(self):
        """None durante o jogo; (resultado, motivo) no fim."""
        if self.manual:
            return self.manual
        p = self.pos
        if not p.lances_legais():
            if p.em_xeque():
                return ('0-1' if p.vez == 'w' else '1-0', 'mate')
            return ('1/2-1/2', 'afogamento')
        if p.material_insuficiente():
            return ('1/2-1/2', 'material')
        if p.meio >= 100:
            return ('1/2-1/2', 'cinquenta')
        if self._chaves.count(self._chaves[-1]) >= 3:
            return ('1/2-1/2', 'repeticao')
        return None

    def terminada(self):
        return self.estado() is not None

    def ultimo(self):
        return self.lances[-1] if self.lances else None

    def capturadas(self):
        """{'w': [peças brancas capturadas], 'b': [...]} pelas diferenças de material desde o início."""
        conta = {}
        for p in self.inicial.tab:
            if p:
                conta[p] = conta.get(p, 0) + 1
        for p in self.pos.tab:
            if p:
                conta[p] = conta.get(p, 0) - 1
        res = {'w': [], 'b': []}
        for p, n in conta.items():
            for _ in range(max(0, n)):
                res[cor_de(p)].append(p)
        ordem = 'qrbnp'
        for c in res:
            res[c].sort(key=lambda x: ordem.index(x.lower()))
        return res

    def vantagem(self):
        """Material das brancas menos o das pretas."""
        return sum((VALOR[p.lower()] if p.isupper() else -VALOR[p]) for p in self.pos.tab if p)

    # ---------- PGN
    def pgn(self):
        est = self.estado()
        res = est[0] if est else '*'
        tags = dict(self.tags)
        tags['Result'] = res
        if self.fen_inicial != Posicao.de_fen(INICIAL).fen():
            tags['SetUp'] = '1'
            tags['FEN'] = self.fen_inicial
        if est and est[1] in ('abandono', 'tempo', 'acordo'):
            tags['Termination'] = {'abandono': 'abandoned', 'tempo': 'time forfeit', 'acordo': 'normal'}[est[1]]
        ordem = ['Event', 'Site', 'Date', 'Round', 'White', 'Black', 'Result']
        linhas = [f'[{k} "{tags[k]}"]' for k in ordem if k in tags]
        linhas += [f'[{k} "{v}"]' for k, v in tags.items() if k not in ordem]
        corpo, num, vez = [], self.inicial.num, self.inicial.vez
        for i, s in enumerate(self.sans):
            if vez == 'w':
                corpo.append(f'{num}. {s}')
            elif i == 0:
                corpo.append(f'{num}... {s}')
            else:
                corpo.append(s)
            if vez == 'b':
                num += 1
            vez = outra(vez)
        corpo.append(res)
        texto, linha = [], ''
        for pedaco in corpo:
            if len(linha) + len(pedaco) + 1 > 79:
                texto.append(linha)
                linha = pedaco
            else:
                linha = (linha + ' ' + pedaco).strip()
        texto.append(linha)
        return '\n'.join(linhas) + '\n\n' + '\n'.join(texto) + '\n'

    @classmethod
    def de_pgn(cls, texto):
        tags = dict(re.findall(r'^\s*\[(\w+)\s+"((?:[^"\\]|\\.)*)"\]', texto, re.M))
        corpo = re.sub(r'^\s*\[.*?\]\s*$', '', texto, flags=re.M)
        corpo = re.sub(r'\{[^}]*\}', ' ', corpo)
        corpo = re.sub(r';[^\n]*', ' ', corpo)
        while re.search(r'\([^()]*\)', corpo):
            corpo = re.sub(r'\([^()]*\)', ' ', corpo)
        corpo = re.sub(r'\$\d+', ' ', corpo)
        p = cls(tags.get('FEN', INICIAL))
        for k, v in tags.items():
            if k not in ('FEN', 'SetUp', 'Result'):
                p.tags[k] = v
        resultado = tags.get('Result', '*')
        for tok in corpo.split():
            tok = re.sub(r'^\d+\.+', '', tok)
            if not tok:
                continue
            if tok in RESULTADOS or tok == '*':
                resultado = tok
                break
            if p.terminada():
                break
            l = p.pos.lance_de_san(tok)
            if l is None:
                raise ErroPGN(f'lance inválido no PGN: {tok}')
            p.jogar(l)
        if resultado in RESULTADOS and not p.terminada():
            term = tags.get('Termination', '').lower()
            motivo = 'tempo' if 'time' in term else ('acordo' if resultado == '1/2-1/2' else 'abandono')
            p.encerrar(resultado, motivo)
        return p
