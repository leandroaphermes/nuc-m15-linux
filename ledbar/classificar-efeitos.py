#!/usr/bin/env python3
"""Classificacao interativa dos efeitos: aplica um codigo, voce descreve o que a barra fez, grava em efeitos.txt.
Uso (root): classificar-efeitos.py [inicio] [fim]     (padrao 0x01..0x1f)
Responda com uma descricao curta (ex.: 'fixo vermelho', 'pulsa', 'onda', 'varias cores') ou so Enter = nada."""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from ite8291 import ITE8291
d = ITE8291()
if len(sys.argv) > 1 and sys.argv[1] == "--lista":
    codes = [int(x, 0) for x in sys.argv[2:]]
else:
    a = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x01
    b = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x1f
    codes = list(range(a, b + 1))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "efeitos.txt")
d.set_palette(1, (255, 0, 0))
with open(out, "a") as f:
    f.write(f"# varredura {time.strftime('%Y-%m-%d %H:%M')} cor=1 (vermelho) brilho=50 velocidade=5\n")
    for e in codes:
        d.set_effect(e, 5, 50, 1)
        r = input(f"efeito 0x{e:02x}: FIXO ou ANIMADO? quantas cores? (ex: 'fixo vermelho', 'anima 1 cor', 'anima varias') [Enter = nada] ").strip()
        f.write(f"0x{e:02x}\t{r or 'nada'}\n"); f.flush()
d.set_effect(0x05, 5, 50, 0)
print(f"gravado em {out}; barra no arco-iris")
