#!/usr/bin/env python3
"""Ferramenta de teste para o controlador ITE 8291 (048d:6007) da barra de LED via hidraw.

Uso (root):
  hidcmd.py feature 08 02 01 01 32 08 00 00      envia um feature report (8 bytes, sem report ID)
  hidcmd.py getfeature                           le o feature report (8 bytes)
  hidcmd.py output <64 bytes hex...>             envia um relatorio de saida (interrupt OUT, 64 bytes)
  hidcmd.py read [timeout_s]                     le relatorios de entrada (64 bytes) por alguns segundos
Opcional: --dev /dev/hidrawN (padrao: o hidraw do 048d:6007)
"""
import fcntl, glob, os, select, struct, sys, time

def find_dev():
    for h in glob.glob("/sys/class/hidraw/hidraw*"):
        try:
            uevent = open(h + "/device/uevent").read()
        except OSError:
            continue
        if "HID_ID=0003:0000048D:00006007" in uevent.upper().replace("0X", "0x") or "048D:00006007" in uevent.upper():
            return "/dev/" + os.path.basename(h)
    return None

def _IOC(dir_, typ, nr, size):
    return (dir_ << 30) | (size << 16) | (ord(typ) << 8) | nr
IOC_READ, IOC_WRITE = 2, 1
def HIDIOCSFEATURE(n): return _IOC(IOC_READ | IOC_WRITE, 'H', 0x06, n)
def HIDIOCGFEATURE(n): return _IOC(IOC_READ | IOC_WRITE, 'H', 0x07, n)

def main():
    args = sys.argv[1:]
    dev = None
    if args and args[0] == "--dev":
        dev = args[1]; args = args[2:]
    dev = dev or find_dev()
    if not dev or not args:
        print(__doc__); print(f"dispositivo: {dev}"); sys.exit(1)
    fd = os.open(dev, os.O_RDWR | os.O_NONBLOCK)
    cmd, rest = args[0], args[1:]
    if cmd == "feature":
        data = bytes(int(b, 16) for b in rest)
        buf = bytearray(data)
        r = fcntl.ioctl(fd, HIDIOCSFEATURE(len(buf)), buf)
        print(f"feature enviado ({r} bytes): {data.hex(' ')}")
    elif cmd == "getfeature":
        # sem report ID: hidraw usa buf[0]=0 e precisa de tamanho_do_relatorio+1 bytes (8+1)
        n = int(rest[0]) if rest else 9
        buf = bytearray(n); buf[0] = 0
        r = fcntl.ioctl(fd, HIDIOCGFEATURE(n), buf)
        print(f"feature lido ({r} bytes): {bytes(buf[1:r]).hex(' ')}")
    elif cmd == "output":
        data = bytes(int(b, 16) for b in rest)
        data = data + bytes(64 - len(data)) if len(data) < 64 else data
        n = os.write(fd, bytes([0]) + data)   # report ID 0 (sem numeracao) + 64 bytes
        print(f"output enviado ({n} bytes)")
    elif cmd == "read":
        t = float(rest[0]) if rest else 3.0
        end = time.time() + t
        while time.time() < end:
            r, _, _ = select.select([fd], [], [], 0.5)
            if r:
                print("in:", os.read(fd, 65).hex(' '))
    else:
        print(__doc__); sys.exit(1)

if __name__ == "__main__":
    main()
