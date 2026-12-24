#!/usr/bin/env python3
"""Motor do Xadrez: o adversário do computador e as dicas.

- Com o `stockfish` instalado (apt, /usr/games/stockfish), ele é usado por UCI como motor invisível, leve:
  1 thread, 16 MB de tabela e tempo curto por lance; a força vem do "Skill Level" e da profundidade.
- Sem ele, o motor próprio (alfa-beta com aprofundamento iterativo e quiescência) roda em outro processo,
  falando o mesmo UCI: `python3 motor.py --uci`. Assim a janela nunca trava enquanto o computador pensa.
A legalidade dos lances vem sempre de regras.py.
"""
import os
import queue
import random
import shutil
import subprocess
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/xadrez'):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import regras as R                    # noqa: E402

__version__ = '1.0.0'

# força 1 (Fácil) a 10 (Difícil): (Skill Level do UCI, profundidade máxima ou None, tempo por lance em ms)
NIVEIS = {1: (0, 1, 60), 2: (2, 2, 100), 3: (4, 3, 150), 4: (6, 4, 200), 5: (8, 6, 300),
          6: (10, 8, 400), 7: (13, 10, 500), 8: (16, 12, 700), 9: (18, None, 1000), 10: (20, None, 1500)}
DICA = (20, None, 800)

# ---------------------------------------------------------------- motor próprio

VAL = {'p': 100, 'n': 320, 'b': 330, 'r': 500, 'q': 900, 'k': 0}
# tabelas de posição (do ponto de vista das brancas, a8 primeiro), no espírito das "simplified evaluation"
_PST_TXT = {
    'p': """ 0  0  0  0  0  0  0  0
            50 50 50 50 50 50 50 50
            10 10 20 30 30 20 10 10
             5  5 10 25 25 10  5  5
             0  0  0 20 20  0  0  0
             5 -5-10  0  0-10 -5  5
             5 10 10-20-20 10 10  5
             0  0  0  0  0  0  0  0""",
    'n': """-50-40-30-30-30-30-40-50
            -40-20  0  0  0  0-20-40
            -30  0 10 15 15 10  0-30
            -30  5 15 20 20 15  5-30
            -30  0 15 20 20 15  0-30
            -30  5 10 15 15 10  5-30
            -40-20  0  5  5  0-20-40
            -50-40-30-30-30-30-40-50""",
    'b': """-20-10-10-10-10-10-10-20
            -10  0  0  0  0  0  0-10
            -10  0  5 10 10  5  0-10
            -10  5  5 10 10  5  5-10
            -10  0 10 10 10 10  0-10
            -10 10 10 10 10 10 10-10
            -10  5  0  0  0  0  5-10
            -20-10-10-10-10-10-10-20""",
    'r': """ 0  0  0  0  0  0  0  0
             5 10 10 10 10 10 10  5
            -5  0  0  0  0  0  0 -5
            -5  0  0  0  0  0  0 -5
            -5  0  0  0  0  0  0 -5
            -5  0  0  0  0  0  0 -5
            -5  0  0  0  0  0  0 -5
             0  0  0  5  5  0  0  0""",
    'q': """-20-10-10 -5 -5-10-10-20
            -10  0  0  0  0  0  0-10
            -10  0  5  5  5  5  0-10
             -5  0  5  5  5  5  0 -5
              0  0  5  5  5  5  0 -5
            -10  5  5  5  5  5  0-10
            -10  0  5  0  0  0  0-10
            -20-10-10 -5 -5-10-10-20""",
    'k': """-30-40-40-50-50-40-40-30
            -30-40-40-50-50-40-40-30
            -30-40-40-50-50-40-40-30
            -30-40-40-50-50-40-40-30
            -20-30-30-40-40-30-30-20
            -10-20-20-20-20-20-20-10
             20 20  0  0  0  0 20 20
             20 30 10  0  0 10 30 20""",
    'kf': """-50-40-30-20-20-30-40-50
             -30-20-10  0  0-10-20-30
             -30-10 20 30 30 20-10-30
             -30-10 30 40 40 30-10-30
             -30-10 30 40 40 30-10-30
             -30-10 20 30 30 20-10-30
             -30-30  0  0  0  0-30-30
             -50-30-30-30-30-30-30-50""",
}


def _ler_pst(txt):
    nums, i = [], 0
    s = txt.replace('\n', ' ')
    # números colados ("-5-10") viram tokens separados
    import re
    nums = [int(x) for x in re.findall(r'-?\d+', s)]
    assert len(nums) == 64
    tab = [0] * 64
    for k in range(64):
        f, c = 7 - k // 8, k % 8
        tab[f * 8 + c] = nums[k]
    return tab


PST = {k: _ler_pst(v) for k, v in _PST_TXT.items()}
MATE = 100000


class Tempo(Exception):
    pass


def avaliar(pos):
    """Pontos do ponto de vista de quem joga."""
    t = pos.tab
    pesadas = sum(1 for p in t if p is not None and p.lower() in 'q')
    menores = sum(1 for p in t if p is not None and p.lower() in 'nbr')
    final = pesadas == 0 or (pesadas <= 2 and menores <= 2)
    s = 0
    for i, p in enumerate(t):
        if p is None:
            continue
        k = p.lower()
        tab = PST['kf' if (k == 'k' and final) else k]
        if p.isupper():
            s += VAL[k] + tab[i]
        else:
            s -= VAL[k] + tab[(7 - i // 8) * 8 + i % 8]
    return s if pos.vez == 'w' else -s


def _ordem(pos, lances, primeiro=None):
    t = pos.tab

    def nota(l):
        if l == primeiro:
            return -100000
        v = 0
        alvo = t[l.para]
        if alvo is not None:
            v -= 10 * VAL[alvo.lower()] - VAL[t[l.de].lower()] // 10
        if l.promo:
            v -= VAL[l.promo] * 2
        return v
    return sorted(lances, key=nota)


class Busca:
    def __init__(self, limite_s=1.0, max_nos=None):
        self.fim = time.monotonic() + limite_s
        self.nos = 0
        self.max_nos = max_nos

    def _tempo(self):
        self.nos += 1
        if (self.nos & 255) == 0 and time.monotonic() > self.fim:
            raise Tempo()
        if self.max_nos and self.nos > self.max_nos:
            raise Tempo()

    def quiescencia(self, pos, alfa, beta, prof=0):
        self._tempo()
        parado = avaliar(pos)
        if parado >= beta:
            return beta
        if parado > alfa:
            alfa = parado
        if prof >= 4:
            return alfa
        caps = [l for l in pos.lances_legais() if pos.tab[l.para] is not None or l.promo]
        for l in _ordem(pos, caps):
            v = -self.quiescencia(pos.jogar(l, conferir=False), -beta, -alfa, prof + 1)
            if v >= beta:
                return beta
            if v > alfa:
                alfa = v
        return alfa

    def negamax(self, pos, prof, alfa, beta, ply):
        self._tempo()
        lances = pos.lances_legais()
        if not lances:
            return -(MATE - ply) if pos.em_xeque() else 0
        if pos.meio >= 100 or pos.material_insuficiente():
            return 0
        if prof <= 0:
            return self.quiescencia(pos, alfa, beta)
        melhor = -MATE * 2
        for l in _ordem(pos, lances):
            v = -self.negamax(pos.jogar(l, conferir=False), prof - 1, -beta, -alfa, ply + 1)
            if v > melhor:
                melhor = v
            if v > alfa:
                alfa = v
            if alfa >= beta:
                break
        return melhor

    def raiz(self, pos, prof, primeiro=None):
        """[(nota, lance)] em ordem decrescente na profundidade dada."""
        res = []
        alfa = -MATE * 2
        for l in _ordem(pos, pos.lances_legais(), primeiro):
            v = -self.negamax(pos.jogar(l, conferir=False), prof - 1, -MATE * 2, -alfa + 1, 1)
            res.append((v, l))
            alfa = max(alfa, v)
        res.sort(key=lambda x: -x[0])
        return res


def melhor_lance(pos, nivel=10, limite_s=None, prof_max=None, aleatorio=None):
    """Lance escolhido pelo motor próprio (sempre legal; None só sem lances)."""
    lances = pos.lances_legais()
    if not lances:
        return None
    if len(lances) == 1:
        return lances[0]
    nivel = max(1, min(10, int(nivel)))
    prof_max = prof_max or {1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 4, 10: 4}[nivel]
    limite_s = limite_s if limite_s is not None else 0.25 + nivel * 0.25
    ruido = {1: 260, 2: 180, 3: 120, 4: 80, 5: 50, 6: 30, 7: 15}.get(nivel, 0)
    rnd = aleatorio or random.Random()
    b = Busca(limite_s)
    resultado = [(0, _ordem(pos, lances)[0])]
    for prof in range(1, prof_max + 1):
        try:
            resultado = b.raiz(pos, prof, resultado[0][1])
        except Tempo:
            break
        if resultado[0][0] >= MATE - 100:
            break
    if ruido:
        notas = [(v + rnd.randint(-ruido, ruido) if abs(v) < MATE - 100 else v, l) for v, l in resultado]
        notas.sort(key=lambda x: -x[0])
        return notas[0][1]
    return resultado[0][1]


def uci_loop(entrada=sys.stdin, saida=sys.stdout):
    """O motor próprio falando UCI (o mínimo que o app usa)."""
    def diz(t):
        saida.write(t + '\n')
        saida.flush()
    partida = R.Partida()
    nivel = 10
    for linha in entrada:
        cmd = linha.strip().split()
        if not cmd:
            continue
        c = cmd[0]
        if c == 'uci':
            diz('id name Pomar Xadrez ' + __version__)
            diz('id author Pomar OS')
            diz('option name Skill Level type spin default 20 min 0 max 20')
            diz('uciok')
        elif c == 'isready':
            diz('readyok')
        elif c == 'setoption' and 'Skill' in cmd and 'value' in cmd:
            try:
                nivel = 1 + round(int(cmd[cmd.index('value') + 1]) * 9 / 20)
            except (ValueError, IndexError):
                pass
        elif c == 'ucinewgame':
            partida = R.Partida()
        elif c == 'position':
            try:
                if cmd[1] == 'startpos':
                    fen, resto = R.INICIAL, cmd[2:]
                else:
                    i = cmd.index('moves') if 'moves' in cmd else len(cmd)
                    fen, resto = ' '.join(cmd[2:i]), cmd[i:]
                partida = R.Partida(fen)
                for u in resto[1:] if resto and resto[0] == 'moves' else []:
                    partida.posicoes.append(partida.pos.jogar(R.de_uci(u)))
            except (ValueError, R.ErroFEN, AttributeError, TypeError):
                partida = R.Partida()
        elif c == 'go':
            prof, ms = None, None
            if 'depth' in cmd:
                prof = int(cmd[cmd.index('depth') + 1])
            if 'movetime' in cmd:
                ms = int(cmd[cmd.index('movetime') + 1])
            limite = (ms / 1000) if ms else 0.25 + nivel * 0.25
            l = melhor_lance(partida.pos, nivel, limite_s=limite, prof_max=min(prof, 5) if prof else None)
            diz('bestmove ' + (l.uci() if l else '0000'))
        elif c == 'quit':
            break


# ---------------------------------------------------------------- cliente UCI

def achar_stockfish():
    for c in (shutil.which('stockfish'), '/usr/games/stockfish'):
        if c and os.access(c, os.X_OK):
            return c
    return None


def comando_motor():
    """(comando, nome): o Stockfish se existir; senão o motor próprio em outro processo."""
    if os.environ.get('XADREZ_MOTOR') == 'proprio':
        sf = None
    else:
        sf = achar_stockfish()
    if sf:
        return [sf], 'Stockfish'
    return [sys.executable, os.path.join(AQUI, 'motor.py'), '--uci'], 'Pomar'


class ErroMotor(RuntimeError):
    pass


class ClienteUCI:
    """Conversa com um motor UCI num processo separado. pensar() bloqueia: chame-o numa thread."""

    def __init__(self, cmd, nome='UCI'):
        self.cmd, self.nome = cmd, nome
        self.proc = None
        self.linhas = queue.Queue()
        self.trava = threading.Lock()
        self.skill = None
        self.ocupado = False

    def _ler(self, proc):
        for l in proc.stdout:
            self.linhas.put(l.strip())
        self.linhas.put(None)

    def _manda(self, t):
        try:
            self.proc.stdin.write(t + '\n')
            self.proc.stdin.flush()
        except (OSError, ValueError, AttributeError) as e:
            raise ErroMotor(str(e))

    def _espera(self, prefixo, limite):
        fim = time.monotonic() + limite
        while True:
            resta = fim - time.monotonic()
            if resta <= 0:
                raise ErroMotor(f'o motor não respondeu ({prefixo})')
            try:
                l = self.linhas.get(timeout=resta)
            except queue.Empty:
                continue
            if l is None:
                raise ErroMotor('o motor fechou')
            if l.startswith(prefixo):
                return l

    def abrir(self):
        if self.proc and self.proc.poll() is None:
            return
        self.linhas = queue.Queue()
        try:
            self.proc = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, bufsize=1)
        except OSError as e:
            raise ErroMotor(str(e))
        threading.Thread(target=self._ler, args=(self.proc,), daemon=True).start()
        self._manda('uci')
        self._espera('uciok', 10)
        self._manda('setoption name Threads value 1')
        self._manda('setoption name Hash value 16')
        self._manda('isready')
        self._espera('readyok', 10)
        self.skill = None

    def pensar(self, fen_inicial, lances_uci, skill=20, prof=None, ms=500):
        """Devolve o lance em UCI (texto) ou None."""
        with self.trava:
            self.abrir()
            self.ocupado = True
            try:
                if skill != self.skill:
                    self._manda(f'setoption name Skill Level value {skill}')
                    self.skill = skill
                pos = f'position fen {fen_inicial}'
                if lances_uci:
                    pos += ' moves ' + ' '.join(lances_uci)
                self._manda(pos)
                go = 'go' + (f' depth {prof}' if prof else '') + f' movetime {ms}'
                self._manda(go)
                l = self._espera('bestmove', ms / 1000 + 20)
            finally:
                self.ocupado = False
            m = l.split()
            return m[1] if len(m) > 1 and m[1] not in ('0000', '(none)') else None

    def parar(self):
        if self.proc and self.proc.poll() is None and self.ocupado:
            try:
                self._manda('stop')
            except ErroMotor:
                pass

    def fechar(self):
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.stdin.write('quit\n')
                p.stdin.flush()
                p.wait(1)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                p.kill()


if __name__ == '__main__':
    if '--uci' in sys.argv:
        try:
            os.nice(5)                       # leve: cede a CPU para a janela e o resto do sistema
        except OSError:
            pass
        uci_loop()
    elif '--version' in sys.argv:
        print(__version__)
