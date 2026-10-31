#!/usr/bin/env python3
"""Mapeia os LEDs da barra na matriz do modo usuario. Uso (root):
  mapear-leds.py rows          acende cada linha (0..5) com uma cor por 4 s
  mapear-leds.py cols LINHA    na linha dada: tercos das colunas em vermelho/verde/azul (6 s), depois um ponto andando
  mapear-leds.py off           desliga
"""
import sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from ite8291 import ITE8291, NUM_COLS, NUM_ROWS

CORES = {0: ("VERMELHO", (255, 0, 0)), 1: ("VERDE", (0, 255, 0)), 2: ("AZUL", (0, 0, 255)),
         3: ("AMARELO", (255, 255, 0)), 4: ("CIANO", (0, 255, 255)), 5: ("MAGENTA", (255, 0, 255))}

d = ITE8291(); mode = sys.argv[1] if len(sys.argv) > 1 else "rows"
if mode == "off":
    d.turn_off(); print("desligado"); sys.exit()
d.user_mode(50); d.clear(); time.sleep(1)
if mode == "rows":
    for r in range(NUM_ROWS):
        nome, rgb = CORES[r]
        d.clear(); d.write_row(r, [rgb] * NUM_COLS)
        print(f"linha {r}: {nome}", flush=True); time.sleep(4)
    d.clear(); print("fim: todas apagadas")
elif mode == "cols":
    row = int(sys.argv[2])
    cols = [(255, 0, 0)] * 7 + [(0, 255, 0)] * 7 + [(0, 0, 255)] * 7
    d.clear(); d.write_row(row, cols)
    print(f"linha {row}: colunas 0-6 VERMELHO, 7-13 VERDE, 14-20 AZUL (6 s)", flush=True); time.sleep(6)
    print("ponto branco andando pelas 21 colunas (0,7 s cada)", flush=True)
    for c in range(NUM_COLS):
        d.write_row(row, [(255, 255, 255) if i == c else (0, 0, 0) for i in range(NUM_COLS)])
        print(f"  coluna {c}", flush=True); time.sleep(0.7)
    d.clear(); print("fim")
