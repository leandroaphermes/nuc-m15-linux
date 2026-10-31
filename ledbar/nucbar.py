#!/usr/bin/env python3
"""nucbar: controla a barra de LED frontal do Intel NUC M15 / Avell B.ON (ITE 8291, USB 048d:6007).

O firmware da barra e o da experiencia Alexa do NUC M15: efeitos prontos com cores fixas, brilho ajustavel,
sem controle por LED nem paleta livre (comando 0x14 ignorado). Efeitos mapeados em 31/10/2026:

  off            apaga
  red            vermelho fixo (no Windows: microfone mudo)            efeito 0x07
  red2           vermelho fixo (variante)                               efeito 0x08
  idle           branco no centro, azul nas bordas                     efeito 0x02
  idle2          idem                                                   efeito 0x03
  listening      branco expandindo do centro para as bordas azuis      efeito 0x05 (Alexa "Aurora")
  speaking       azul pulsando sobre branco                            efeito 0x06
  thinking       piscar de processamento                               efeito 0x0a
  green-flash    verde fixo por alguns segundos, depois apaga          efeito 0x0c (notificacao)
  green-pulse    verde pulsando                                        efeito 0x0d
  blue-dots      tres pontos azuis piscando uma vez                    efeito 0x0f
  blue-dots2     idem                                                   efeito 0x10
  red-dots       tres pontos vermelhos piscando uma vez                efeito 0x11

Uso:
  nucbar <efeito> [--brilho 0-100] [--velocidade 0-10]
  nucbar status
  nucbar raw 08 02 05 05 32 00 00 00        (envia um feature report cru)
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ite8291 import ITE8291

EFEITOS = {
    "off": None, "red": 0x07, "red2": 0x08, "idle": 0x02, "idle2": 0x03, "listening": 0x05,
    "speaking": 0x06, "thinking": 0x0a, "green-flash": 0x0c, "green-pulse": 0x0d,
    "blue-dots": 0x0f, "blue-dots2": 0x10, "red-dots": 0x11,
}

def main():
    ap = argparse.ArgumentParser(description="Barra de LED do NUC M15", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("comando", help="efeito (" + ", ".join(EFEITOS) + "), status ou raw")
    ap.add_argument("bytes", nargs="*", help="bytes hex para 'raw'")
    ap.add_argument("--brilho", type=int, default=50, help="0-100 (padrao 50)")
    ap.add_argument("--velocidade", type=int, default=5, help="0-10 (padrao 5)")
    ap.add_argument("--force", action="store_true", help="permite comandos raw perigosos")
    a = ap.parse_args()
    try:
        d = ITE8291()
    except (FileNotFoundError, PermissionError) as e:
        sys.exit(f"erro: {e} (instale a regra udev com ledbar/instalar-ledbar.sh ou use sudo)")
    if a.comando == "status":
        print("estado:", d.get_ctrl().hex(" ")); return
    if a.comando == "raw":
        bs = [int(b, 16) for b in a.bytes]
        # 0x12 com valor inesperado (12 00 ff) apagou a barra ate um desligamento completo; 0x13/0x19/0x20/0x21/
        # 0x87/0xa2 sao setters de significado desconhecido. Exigem --force.
        if bs and bs[0] in (0x12, 0x13, 0x19, 0x20, 0x21, 0x87, 0xa2) and not a.force:
            sys.exit(f"comando 0x{bs[0]:02x} bloqueado: pode deixar a barra apagada ate desligar o notebook; use --force se souber o que faz")
        d.ctrl(*bs); print("enviado"); return
    if a.comando not in EFEITOS:
        sys.exit(f"efeito desconhecido: {a.comando}")
    if EFEITOS[a.comando] is None:
        d.turn_off(); return
    d.set_effect(EFEITOS[a.comando], max(0, min(10, a.velocidade)), max(0, min(100, a.brilho)), 1)

if __name__ == "__main__":
    main()
