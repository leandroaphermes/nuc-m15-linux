#!/usr/bin/env python3
"""Varredura nao destrutiva dos IDs de comando do ITE 8291 (048d:6007).
Para cada ID 0x00..0xFF (exceto os conhecidos que mudam estado) envia [id, 0,0,0,0,0,0,0] como feature report,
le o feature report de volta e grava em comandos.txt. Verifica depois de cada envio se o hidraw continua existindo.
Uso (root): varrer-comandos.py [inicio] [fim]"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ite8291 import ITE8291, find_dev

PULAR = {0x08, 0x09, 0x14, 0x16, 0x1a}
a = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x00
b = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0xff
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "comandos.txt")
d = ITE8291()
def get():
    try:
        return d.get_ctrl().hex(" ")
    except OSError as e:
        return f"ERRO {e.errno}"
base = get()
d.ctrl(0x80); time.sleep(0.1); fw = get()
d.ctrl(0x88); time.sleep(0.1); ef = get()
with open(out, "a") as f:
    f.write(f"# varredura {time.strftime('%Y-%m-%d %H:%M')} dev={d.dev}\n# estado inicial: {base}\n# 0x80 (fw version): {fw}\n# 0x88 (get effect): {ef}\n")
    print(f"estado={base}\nfw={fw}\neffect={ef}", flush=True)
    for c in range(a, b + 1):
        if c in PULAR:
            f.write(f"{c:02x}\tPULADO\n"); continue
        try:
            d.ctrl(c)
            time.sleep(0.15)
            r = get()
        except OSError as e:
            r = f"ERRO envio {e.errno}"
        vivo = find_dev() is not None
        f.write(f"{c:02x}\t{r}\t{'ok' if vivo else 'DISPOSITIVO SUMIU'}\n"); f.flush()
        if r not in (f"{c:02x} 00 00 00 00 00 00 00",) :
            print(f"{c:02x}: {r}{'' if vivo else '  << DISPOSITIVO SUMIU'}", flush=True)
        if not vivo:
            print("parando: dispositivo desapareceu"); break
        time.sleep(0.1)
d.turn_off()
print(f"fim; gravado em {out}")
