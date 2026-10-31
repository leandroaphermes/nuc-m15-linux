#!/usr/bin/env python3
"""1) Restaura a barra apos o '12 00 ff' (que a desligou) testando 0x1a 'on' e variantes de 0x12.
2) Repete os setters 13,19,20,21,87,a2 com RGB=VERDE, religando a barra apos cada um, para ver se mudam a cor.
Interativo; grava em efeitos.txt. Uso (root)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ite8291 import ITE8291
d = ITE8291(); out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "efeitos.txt")
G = (0, 255, 0)
def fixo(): d.set_effect(0x07, 5, 50, 1); time.sleep(0.3)
def ask(nome):
    r = input(f"{nome}\n   barra? (vermelho / off / outra cor) [Enter = off] ").strip() or "off"
    f.write(f"{nome}\t{r}\n"); f.flush(); return r.lower()
with open(out, "a") as f:
    f.write(f"# restaurar e testar {time.strftime('%Y-%m-%d %H:%M')}\n")
    fixo(); estado = ask("R0: so efeito 0x07 (estado atual)")
    ligar = None
    for nome, pl in (("R1: 1a 00 01 04 00 00 00 01", (0x1a,0,1,4,0,0,0,1)), ("R2: 12 00 00", (0x12,0,0)),
                     ("R3: 12 00 01", (0x12,0,1)), ("R4: 12 00 02", (0x12,0,2)), ("R5: 12 00 04", (0x12,0,4)),
                     ("R6: 12 01 00", (0x12,1,0)), ("R7: 08 01 (off) depois 0x07", (0x08,1))):
        d.ctrl(*pl); time.sleep(0.2); fixo()
        if "vermelho" in ask(nome + " + 0x07"):
            ligar = pl; print(f"   -> religou com {nome}"); break
    if ligar is None:
        print("nada religou a barra; parando aqui para nao piorar"); sys.exit(1)
    f.write(f"# religa com: {' '.join(f'{b:02x}' for b in ligar)}\n")
    for c in (0x13, 0x19, 0x20, 0x21, 0x87, 0xa2):
        for nome, pl in ((f"{c:02x} 00 01 R G B", (c,0,1,*G)), (f"{c:02x} R G B", (c,*G))):
            d.ctrl(*pl); time.sleep(0.2); fixo()
            r = ask(nome + " + 0x07")
            if "vermelho" not in r:
                d.ctrl(*ligar); time.sleep(0.2); fixo()
                ask(f"   (apos religar com {' '.join(f'{b:02x}' for b in ligar)})")
d.set_effect(0x07, 5, 30, 1); print("fim")
