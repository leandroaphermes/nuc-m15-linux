#!/usr/bin/env python3
"""Segunda busca de comando de cor: usa os IDs que o firmware reconhece (varredura em comandos.txt).
Para cada setter candidato envia RGB=VERDE em duas formas, aplica o efeito fixo 0x07 e pergunta a cor vista;
antes/depois registra os getters 0x92 e 0x94 automaticamente. Grava em efeitos.txt."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ite8291 import ITE8291
d = ITE8291(); out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "efeitos.txt")
G = (0, 255, 0)
def getter(c):
    d.ctrl(c); time.sleep(0.1); return d.get_ctrl().hex(" ")
setters = [0x11, 0x12, 0x13, 0x19, 0x20, 0x21, 0x87, 0xa2]
with open(out, "a") as f:
    f.write(f"# busca cor 2 {time.strftime('%Y-%m-%d %H:%M')} getters antes: 92={getter(0x92)} 94={getter(0x94)}\n")
    for c in setters:
        for nome, pl in ((f"{c:02x} 00 01 R G B", (c, 0x00, 0x01, *G)), (f"{c:02x} R G B", (c, *G))):
            d.ctrl(*pl); time.sleep(0.1); d.set_effect(0x07, 5, 50, 1); time.sleep(0.3)
            g92, g94 = getter(0x92), getter(0x94)
            r = input(f"{nome} + 0x07  [92={g92} | 94={g94}]\n   cor vista? [Enter = vermelho] ").strip()
            f.write(f"{nome}\t{r or 'vermelho'}\t92={g92}\t94={g94}\n"); f.flush()
d.set_effect(0x07, 5, 30, 1); print("fim")
