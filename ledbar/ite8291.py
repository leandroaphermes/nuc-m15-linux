#!/usr/bin/env python3
"""Biblioteca minima para o ITE 8291 r3 (048d:6007) via hidraw: efeitos, paleta e modo usuario por LED."""
import fcntl, glob, os

NUM_ROWS, NUM_COLS = 6, 21
ROW_LEN = 3 * NUM_COLS + 2          # 65: byte 0 = report id 0, depois B[21] G[21] R[21]
OFF_B, OFF_G, OFF_R = 1, 1 + NUM_COLS, 1 + 2 * NUM_COLS

def _ioc(dir_, typ, nr, size): return (dir_ << 30) | (size << 16) | (ord(typ) << 8) | nr
HIDIOCSFEATURE = lambda n: _ioc(3, 'H', 0x06, n)
HIDIOCGFEATURE = lambda n: _ioc(3, 'H', 0x07, n)

def find_dev(vid="048D", pid="6007"):
    for h in glob.glob("/sys/class/hidraw/hidraw*"):
        try:
            u = open(h + "/device/uevent").read().upper()
        except OSError:
            continue
        if f"HID_ID=0003:0000{vid}:0000{pid}" in u:
            return "/dev/" + os.path.basename(h)
    return None

class ITE8291:
    def __init__(self, dev=None):
        self.dev = dev or find_dev()
        if not self.dev:
            raise FileNotFoundError("ITE 8291 (048d:6007) nao encontrado")
        self.fd = os.open(self.dev, os.O_RDWR)
    def ctrl(self, *payload):
        buf = bytearray(payload) + bytearray(8 - len(payload))
        fcntl.ioctl(self.fd, HIDIOCSFEATURE(8), buf)
    def get_ctrl(self):
        buf = bytearray(9)
        n = fcntl.ioctl(self.fd, HIDIOCGFEATURE(9), buf)
        return bytes(buf[1:n])
    def set_effect(self, effect, speed=5, brightness=50, color=0, direction=0, save=0):
        self.ctrl(0x08, 0x02, effect, speed, brightness, color, direction, save)
    def turn_off(self):
        self.ctrl(0x08, 0x01)
    def set_brightness(self, b):
        self.ctrl(0x09, 0x02, max(0, min(50, b)))
    def user_mode(self, brightness=50, save=0):
        self.set_effect(0x33, 0, brightness, 0, 0, save)
    def set_palette(self, idx, rgb):
        self.ctrl(0x14, 0x00, idx, *rgb)
    def write_row(self, row, colors):
        """colors: lista de 21 tuplas (r,g,b).
        O firmware espera 65 bytes no endpoint OUT: [0x00, B[21], G[21], R[21], 0x00]. O hidraw remove o
        primeiro byte (report ID 0), entao o buffer tem 66 bytes: report id + os 65 bytes do payload."""
        self.ctrl(0x16, 0x00, row)
        payload = bytearray(ROW_LEN)
        for i, (r, g, b) in enumerate(colors[:NUM_COLS]):
            payload[OFF_R + i], payload[OFF_G + i], payload[OFF_B + i] = r, g, b
        os.write(self.fd, bytes([0]) + bytes(payload))
    def fill(self, rgb, rows=range(NUM_ROWS)):
        for r in rows:
            self.write_row(r, [rgb] * NUM_COLS)
    def clear(self):
        self.fill((0, 0, 0))
