#!/usr/bin/env python3
"""nucbar-events: espelha eventos do sistema na barra de LED do NUC M15 usando os efeitos fixos do firmware.

Regras (todas configuraveis em ~/.config/nucbar-events.conf, ver nucbar-events.conf de exemplo):
  camera          webcam interna em uso            -> efeito fixo (padrao: green-pulse); apaga ao fechar
  mic_mute        microfone padrao mutado          -> efeito fixo (padrao: red, como no Windows/Alexa)
  battery_low     bateria abaixo de X% descarregando -> efeito fixo (padrao: thinking)
  cpu_hot         CPU acima de X C                 -> efeito fixo (padrao: red-dots... ver conf)
  notification    nova notificacao (D-Bus)         -> efeito transitorio (padrao: green-flash)
  charger         carregador conectado/desconectado -> transitorio (blue-dots / red-dots)
  idle            nenhum estado ativo              -> efeito de repouso (padrao: off)
Prioridade dos estados fixos: camera > mic_mute > cpu_hot > battery_low > idle. Transitorios preemptam por N segundos.
"""
import configparser, glob, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ite8291 import ITE8291
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

EFEITOS = {"off": None, "red": 0x07, "red2": 0x08, "idle": 0x02, "idle2": 0x03, "listening": 0x05, "speaking": 0x06,
           "thinking": 0x0a, "green-flash": 0x0c, "green-pulse": 0x0d, "blue-dots": 0x0f, "blue-dots2": 0x10, "red-dots": 0x11}
DEFAULTS = {
    "poll_interval": "2",
    "idle_effect": "off", "idle_brightness": "20",
    "camera_enabled": "yes", "camera_effect": "green-pulse", "camera_brightness": "50",
    "camera_node": "ipu6_isp_camera", "camera_device": "/dev/video90",
    "mic_mute_enabled": "yes", "mic_mute_effect": "red", "mic_mute_brightness": "40",
    "battery_low_enabled": "yes", "battery_low_percent": "15", "battery_low_effect": "thinking", "battery_low_brightness": "40",
    "cpu_hot_enabled": "yes", "cpu_hot_celsius": "90", "cpu_hot_effect": "red-dots", "cpu_hot_brightness": "60",
    "notification_enabled": "yes", "notification_effect": "green-flash", "notification_brightness": "50", "notification_seconds": "3",
    "charger_enabled": "yes", "charger_on_effect": "blue-dots", "charger_off_effect": "red-dots", "charger_brightness": "50", "charger_seconds": "3",
    "startup_effect": "listening", "startup_seconds": "4", "startup_brightness": "50",
}

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def read(path, default=None):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default

def find_hwmon(name):
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        if read(h + "/name") == name:
            return h + "/temp1_input"

def mic_muted():
    try:
        out = subprocess.run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@"], capture_output=True, text=True, timeout=3).stdout
        if "Volume" not in out:
            return None
        return "MUTED" in out
    except (OSError, subprocess.TimeoutExpired):
        return None

CAM_STATE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "ipu6-webcam")

def camera_in_use(node, device):
    """True se algum app consome a webcam. Caminho rapido: o servico ipu6-webcam (sob demanda) mantem
    $XDG_RUNTIME_DIR/ipu6-webcam/active enquanto sensor+ISP estao ligados. Sem esse servico, consulta o no
    PipeWire (`node` em estado running) e V4L2 (processo alem da ponte/provedor com `device` aberto).
    None se nenhuma consulta funcionou."""
    if os.path.isdir(CAM_STATE):
        return os.path.exists(os.path.join(CAM_STATE, "active"))
    pw = None
    try:
        out = subprocess.run(["pw-dump", node], capture_output=True, text=True, timeout=3).stdout
        objs = json.loads(out) if out.strip() else []
        pw = any(o.get("info", {}).get("state") == "running" for o in objs)
        if pw:
            return True
    except (OSError, subprocess.TimeoutExpired, ValueError):
        pass
    v4l2 = None
    try:
        v4l2 = False
        for pid in os.listdir("/proc"):
            if not pid.isdigit() or pid == str(os.getpid()):
                continue
            try:
                fds = os.listdir(f"/proc/{pid}/fd")
            except OSError:
                continue
            for fd in fds:
                try:
                    if os.readlink(f"/proc/{pid}/fd/{fd}") != device:
                        continue
                except OSError:
                    continue
                cmd = read(f"/proc/{pid}/cmdline", "").encode(errors="replace")
                # a ponte antiga (icamerasrc) e o provedor sob demanda mantem o loopback aberto sem ser consumidores
                if b"icamerasrc" not in cmd and b"ipu6-webcam-ondemand" not in cmd:
                    return True
                break
    except OSError:
        v4l2 = None
    return False if (pw is not None or v4l2 is not None) else None

class Bar:
    def __init__(self):
        self.d = ITE8291(); self.current = None
    def apply(self, name, brightness):
        key = (name, int(brightness))
        if key == self.current:
            return
        eff = EFEITOS.get(name)
        if eff is None:
            self.d.turn_off()
        else:
            self.d.set_effect(eff, 5, max(0, min(100, int(brightness))), 1)
        self.current = key
        log(f"barra: {name} ({brightness}%)")
    def force(self):  # reaplica apos um transitorio
        self.current = None

class Daemon:
    def __init__(self, cfg):
        self.c = cfg; self.bar = Bar()
        self.temp_path = find_hwmon("coretemp")
        self.ac_online = None; self.transient_until = 0; self.transient = None
        self.mic_warned = False; self.cam_warned = False; self.cam_state = False
    def steady(self):
        c = self.c
        if c.getboolean("camera_enabled"):
            cam = camera_in_use(c.get("camera_node"), c.get("camera_device"))
            if cam is None and not self.cam_warned:
                log("aviso: nao consegui consultar a camera (pw-dump e /proc); regra camera inativa"); self.cam_warned = True
            if bool(cam) != self.cam_state:
                self.cam_state = bool(cam); log("camera:", "em uso" if cam else "livre")
            if cam:
                return c.get("camera_effect"), c.get("camera_brightness")
        if c.getboolean("mic_mute_enabled"):
            m = mic_muted()
            if m is None and not self.mic_warned:
                log("aviso: nao consegui consultar o microfone (wpctl); regra mic_mute inativa"); self.mic_warned = True
            if m:
                return c.get("mic_mute_effect"), c.get("mic_mute_brightness")
        if c.getboolean("cpu_hot_enabled") and self.temp_path:
            t = int(read(self.temp_path, "0")) / 1000
            if t >= c.getfloat("cpu_hot_celsius"):
                return c.get("cpu_hot_effect"), c.get("cpu_hot_brightness")
        if c.getboolean("battery_low_enabled"):
            for b in glob.glob("/sys/class/power_supply/BAT*"):
                cap = int(read(b + "/capacity", "100")); st = read(b + "/status", "")
                if st == "Discharging" and cap <= c.getint("battery_low_percent"):
                    return c.get("battery_low_effect"), c.get("battery_low_brightness")
        return c.get("idle_effect"), c.get("idle_brightness")
    def fire_transient(self, effect, brightness, seconds):
        self.transient = (effect, brightness); self.transient_until = time.time() + float(seconds)
        self.bar.force(); self.bar.apply(effect, brightness)
    def tick(self):
        c = self.c
        if c.getboolean("charger_enabled"):
            ac = any(read(a + "/online", "0") == "1" for a in glob.glob("/sys/class/power_supply/*") if read(a + "/type") == "Mains")
            if self.ac_online is not None and ac != self.ac_online:
                log("carregador:", "conectado" if ac else "desconectado")
                self.fire_transient(c.get("charger_on_effect" if ac else "charger_off_effect"), c.get("charger_brightness"), c.get("charger_seconds"))
            self.ac_online = ac
        if time.time() < self.transient_until:
            return True
        if self.transient:
            self.transient = None; self.bar.force()
        self.bar.apply(*self.steady())
        return True
    def on_notify(self, app, summary):
        if not self.c.getboolean("notification_enabled"):
            return
        log(f"notificacao de {app!r}: {summary!r}")
        self.fire_transient(self.c.get("notification_effect"), self.c.get("notification_brightness"), self.c.get("notification_seconds"))

def start_notification_monitor(cb):
    addr = os.environ.get("DBUS_SESSION_BUS_ADDRESS") or f"unix:path=/run/user/{os.getuid()}/bus"
    conn = Gio.DBusConnection.new_for_address_sync(addr, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    conn.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus.Monitoring", "BecomeMonitor",
                   GLib.Variant("(asu)", (["interface='org.freedesktop.Notifications',member='Notify'"], 0)), None, Gio.DBusCallFlags.NONE, -1, None)
    def flt(connection, message, incoming, _):
        if incoming and message.get_member() == "Notify":
            try:
                b = message.get_body().unpack(); GLib.idle_add(cb, b[0], b[3])
            except Exception as e:
                log("notify parse:", e)
        return message
    conn.add_filter(flt, None)
    return conn

def main():
    cp = configparser.ConfigParser(defaults=DEFAULTS)
    cp.read([os.path.expanduser("~/.config/nucbar-events.conf"), "/etc/nucbar-events.conf"])
    c = cp["rules"] if cp.has_section("rules") else cp["DEFAULT"]
    d = Daemon(c)
    log("nucbar-events iniciado;", "sensor CPU:", d.temp_path)
    if c.get("startup_effect") != "off":
        d.fire_transient(c.get("startup_effect"), c.get("startup_brightness"), c.get("startup_seconds"))
    try:
        mon = start_notification_monitor(d.on_notify)
    except Exception as e:
        log("aviso: monitor de notificacoes indisponivel:", e); mon = None
    GLib.timeout_add(int(c.getfloat("poll_interval") * 1000), d.tick)
    loop = GLib.MainLoop()
    import signal
    try:
        from gi.repository import GLibUnix
        add_sig = GLibUnix.signal_add
    except (ImportError, ValueError):
        add_sig = GLib.unix_signal_add
    for s in (signal.SIGTERM, signal.SIGINT):
        add_sig(GLib.PRIORITY_HIGH, s, lambda *_: (loop.quit(), False)[1])
    try:
        loop.run()
    finally:
        d.bar.force(); d.bar.apply(c.get("idle_effect"), c.get("idle_brightness")); log("encerrado")

if __name__ == "__main__":
    main()
