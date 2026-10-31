#!/usr/bin/env python3
"""Testa o efeito de cor fixa (0x07) da barra do NUC M15: cor arbitraria via paleta, brilho, e indice 8 (lista).
Uso (root): testar-fixo.py   (interativo; grava em efeitos.txt)"""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from ite8291 import ITE8291
d = ITE8291(); out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "efeitos.txt")
passos = [
  ("A: paleta1=LARANJA(255,100,0), 0x07 cor1 brilho 50 -> esperado laranja fixo", lambda: (d.set_palette(1,(255,100,0)), d.set_effect(0x07,5,50,1))),
  ("B: mesmo, brilho 10 -> esperado laranja fraco", lambda: d.set_effect(0x07,5,10,1)),
  ("C: mesmo, brilho 100 -> mais forte que A ou igual?", lambda: d.set_effect(0x07,5,100,1)),
  ("D: paleta5=ROXO(128,0,255), 0x07 cor5 brilho 50 -> esperado roxo (indice da paleta funciona?)", lambda: (d.set_palette(5,(128,0,255)), d.set_effect(0x07,5,50,5))),
  ("E: paleta1..7 = arco-iris, 0x07 cor8 brilho 50 -> varias cores em zonas ou uma so?", lambda: ([d.set_palette(i,c) for i,c in enumerate([(255,0,0),(255,128,0),(255,255,0),(0,255,0),(0,255,255),(0,0,255),(255,0,255)],1)], d.set_effect(0x07,5,50,8))),
  ("F: 0x07 cor0 brilho 50 -> apaga? ou outra cor?", lambda: d.set_effect(0x07,5,50,0)),
  ("G: 0x08 cor1 brilho 50 (comparar com 0x07)", lambda: (d.set_palette(1,(255,100,0)), d.set_effect(0x08,5,50,1))),
  ("H: desligar com 08 01", lambda: d.turn_off()),
]
with open(out, "a") as f:
    f.write(f"# teste cor fixa {time.strftime('%Y-%m-%d %H:%M')}\n")
    for desc, fn in passos:
        fn(); r = input(f"{desc}\n   o que viu? ").strip()
        f.write(f"{desc.split(':')[0]}\t{r or 'nada'}\n"); f.flush()
d.set_palette(1,(0,0,255)); d.set_effect(0x07,5,30,1); print("fim: azul fixo fraco")
