#!/usr/bin/env python3
"""ipu6-webcam-ondemand: webcam do NUC M15 (IPU6 + ISP Intel) publicada sob demanda.

Duas pipelines GStreamer no mesmo processo:
  provedor (sempre ligado, custo ~zero): appsrc -> tee -> /dev/video90 (v4l2loopback) + no PipeWire
      "IPU6 ISP Camera" (pipewiresink mode=provide). Em repouso nao empurra quadros (so um preto na partida,
      que leva os caps aos sinks); mantem o no PipeWire e o formato do loopback sempre visiveis para os apps.
  camera (sob demanda, pesada): subprocesso gst-launch icamerasrc (sensor + ISP) -> videoconvert -> videoflip
      -> fdsink; os quadros chegam por pipe e sao empurrados no appsrc do provedor. Em subprocesso para que as
      bibliotecas do HAL Intel (~300 MB) sejam devolvidas em repouso e um travamento do HAL nao derrube o
      provedor. Sobe quando alguem consome a webcam e desce IDLE_SECONDS depois do ultimo consumidor sair.

Deteccao de consumidores:
  - PipeWire: `pw-dump -m <no>` em modo monitor; estado "running" = ha cliente ligado ao no.
  - V4L2: inotify em /dev/video90 (open/close); a cada evento, varre /proc por outros processos com o
    dispositivo aberto (o proprio provedor e ignorado).
Enquanto a camera esta ligada, existe o arquivo $XDG_RUNTIME_DIR/ipu6-webcam/active (usado pelo nucbar-events).
Opcional (ISYS_UNBIND=yes, desligado por padrao): desvincular o driver ISYS em repouso via helper root
/usr/local/sbin/ipu6-isys-ctl, para sumir com os 64 nos brutos. Perigoso no kernel 7.0.0-42: ver comentario em
ISYS_UNBIND.

Ambiente: WIDTH, HEIGHT, FPS, OUTPUT (/dev/video90), FLIP (yes/no), IDLE_SECONDS, NODE (ipu6_isp_camera),
SHARPNESS (padrao 90), ICAMERASRC_EXTRA (propriedades extras do icamerasrc, ex.: "contrast=10 saturation=10"),
ALWAYS_ON=yes para manter a camera ligada o tempo todo (comportamento antigo), IDLE_FPS (quadros pretos por
segundo em repouso; 0 = nenhum).
"""
import ctypes, ctypes.util, json, os, signal, subprocess, sys, time
import gi
gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst
try:
    from gi.repository import GLibUnix
    _fd_add, _signal_add = GLibUnix.fd_add_full, GLibUnix.signal_add
except (ImportError, ValueError):
    _fd_add, _signal_add = GLib.unix_fd_add_full, GLib.unix_signal_add

W = int(os.environ.get("WIDTH", "1280")); H = int(os.environ.get("HEIGHT", "720")); FPS = int(os.environ.get("FPS", "30"))
OUT = os.environ.get("OUTPUT", "/dev/video90"); FLIP = os.environ.get("FLIP", "yes") == "yes"
IDLE = float(os.environ.get("IDLE_SECONDS", "5")); NODE = os.environ.get("NODE", "ipu6_isp_camera")
ALWAYS_ON = os.environ.get("ALWAYS_ON", "no") == "yes"
CAPS = (f"video/x-raw,format=YUY2,width={W},height={H},framerate={FPS}/1,"
        "interlace-mode=progressive,pixel-aspect-ratio=1/1,colorimetry=bt709")  # completos: o v4l2sink recusa caps nao fixados
STATE_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "ipu6-webcam")
STATE_FILE = os.path.join(STATE_DIR, "active")
# Helper root (sudo sem senha) que desvincula o driver ISYS em repouso: sem ele os 64 nos /dev/videoN brutos do
# IPU6 ficam o tempo todo, lotando o limite de 64 do PipeWire (webcams USB somem) e poluindo o Firefox/Chrome.
# DESLIGADO por padrao (ISYS_UNBIND=yes liga): no kernel 7.0.0-42 o ipu6-isys sofre Oops (NULL em v4l2_release)
# se qualquer processo fechar um no do ISYS depois do unbind, e o sensor fica sem /dev/v4l-subdev ate reiniciar.
ISYS_CTL = os.environ.get("ISYS_CTL", "/usr/local/sbin/ipu6-isys-ctl")
ISYS_UNBIND = os.environ.get("ISYS_UNBIND", "no") == "yes"

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def isys(action):
    """bind/unbind do ISYS via helper; True se ok, None se desativado ou helper ausente."""
    if not ISYS_UNBIND or not os.path.exists(ISYS_CTL):
        return None
    t = time.time()
    try:
        r = subprocess.run(["sudo", "-n", ISYS_CTL, action], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"isys {action}: falhou ({e})"); return False
    out = (r.stdout + r.stderr).strip().replace("\n", " | ")
    log(f"isys {action}: {out} ({time.time() - t:.1f}s)" + ("" if r.returncode == 0 else f" [codigo {r.returncode}]"))
    return r.returncode == 0

PROVIDER = (
    f"appsrc name=src is-live=true format=time do-timestamp=true block=false max-buffers=4 leaky-type=downstream "
    f"caps=\"{CAPS}\" ! tee name=t "
    f"t. ! queue leaky=downstream max-size-buffers=3 ! v4l2sink device={OUT} sync=false "
    f"t. ! queue leaky=downstream max-size-buffers=3 ! pipewiresink name=pwsink mode=provide sync=false"
)
PW_PROPS = (f"props,media.class=(string)Video/Source,media.role=(string)Camera,node.name=(string){NODE},"
            'node.description=(string)"IPU6\\ ISP\\ Camera",node.nick=(string)"IPU6\\ ISP\\ Camera"')
SHARPNESS = int(os.environ.get("SHARPNESS", "90"))  # -128..127; o tuning generico da Intel sai "aquarela", +90 recupera detalhe sem subir ruido
CAMERA = ["gst-launch-1.0", "-q", "icamerasrc", "device-name=ov01a1s-uf", f"sharpness={SHARPNESS}"] + \
         os.environ.get("ICAMERASRC_EXTRA", "").split() + ["!", f"video/x-raw,format=YUY2,width={W},height={H}",
          "!", "videoconvert", "!"] + (["videoflip", "method=rotate-180", "!"] if FLIP else []) + \
         [CAPS, "!", "fdsink", "fd=1", "sync=false"]
FRAME = W * H * 2  # bytes por quadro YUY2
IDLE_FPS = float(os.environ.get("IDLE_FPS", "0"))  # >0: quadros pretos por segundo em repouso (batimento)
BLACK = bytes([0x10, 0x80]) * (W * H)  # YUY2 preto

# ---- inotify minimo (sem dependencias) ----
IN_OPEN, IN_CLOSE_WRITE, IN_CLOSE_NOWRITE = 0x20, 0x08, 0x10
_libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)

def v4l2_consumers(path):
    """PIDs (alem do nosso) com `path` aberto."""
    me = str(os.getpid()); pids = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or pid == me:
            continue
        try:
            fds = os.listdir(f"/proc/{pid}/fd")
        except OSError:
            continue
        for fd in fds:
            try:
                if os.readlink(f"/proc/{pid}/fd/{fd}") == path:
                    pids.append(int(pid)); break
            except OSError:
                continue
    return pids

class Controller:
    def __init__(self):
        self.loop = GLib.MainLoop()
        self.provider = None; self.camera = None
        self.pw_running = False; self.v4l2_users = []
        self.stop_timer = None; self.retry_timer = None; self.mon = None; self.mon_buf = []; self.mon_raw = b""
        self.cam_started_at = 0; self.cam_watch = self.cam_err_watch = None; self.cam_raw = bytearray(); self.cam_frames = 0

    # ---- pipelines ----
    def start_provider(self, tries=30):
        """Sobe o provedor; tenta de novo por alguns segundos (no login o loopback/PipeWire podem ainda estar subindo)."""
        for i in range(tries):
            self.provider = Gst.parse_launch(PROVIDER)
            self.provider.get_by_name("pwsink").set_property("stream-properties", Gst.Structure.from_string(PW_PROPS)[0])
            self.src = self.provider.get_by_name("src")
            bus = self.provider.get_bus()
            if self.provider.set_state(Gst.State.PLAYING) != Gst.StateChangeReturn.FAILURE:
                bus.add_signal_watch(); bus.connect("message", self.on_bus, "provedor")
                break
            msg = bus.timed_pop_filtered(0, Gst.MessageType.ERROR)
            err = msg.parse_error()[0].message if msg else "?"
            self.provider.set_state(Gst.State.NULL); self.provider = None
            log(f"provedor nao iniciou ({err}); tentativa {i + 1}/{tries}")
            time.sleep(1)
        else:
            raise RuntimeError("provedor nao iniciou")
        log(f"provedor ligado: {CAPS} -> {OUT} + no PipeWire {NODE}")
        self.push_black()  # o primeiro buffer leva os caps aos sinks (formato do loopback, conexao do no PipeWire)
        if IDLE_FPS > 0:
            GLib.timeout_add(int(1000 / IDLE_FPS), self.heartbeat)

    def push_black(self):
        self.src.emit("push-buffer", Gst.Buffer.new_wrapped(BLACK))

    def heartbeat(self):
        if not self.camera:
            self.push_black()
        return True

    def start_camera(self):
        if self.camera:
            return
        self.cam_started_at = time.time()
        if isys("bind") is False:
            log("camera: ISYS nao ligou; nova tentativa em 3 s"); self.schedule_retry(); return
        try:
            self.camera = subprocess.Popen(CAMERA, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=os.environ)
        except OSError as e:
            log("camera: falha ao iniciar:", e); self.schedule_retry(); return
        self.cam_raw = bytearray(); self.cam_frames = 0
        for fd in (self.camera.stdout.fileno(), self.camera.stderr.fileno()):
            os.set_blocking(fd, False)
        self.cam_watch = _fd_add(GLib.PRIORITY_DEFAULT, self.camera.stdout.fileno(), GLib.IOCondition.IN | GLib.IOCondition.HUP, self.on_frames, None)
        self.cam_err_watch = _fd_add(GLib.PRIORITY_DEFAULT, self.camera.stderr.fileno(), GLib.IOCondition.IN | GLib.IOCondition.HUP, self.on_camera_stderr, None)
        os.makedirs(STATE_DIR, exist_ok=True); open(STATE_FILE, "w").close()
        log(f"camera: ligada (sensor + ISP, pid {self.camera.pid})")

    def on_frames(self, fd, cond, _):
        while True:
            try:
                chunk = os.read(fd, 1 << 20)
            except BlockingIOError:
                break
            if not chunk:  # EOF: o gst-launch saiu
                GLib.idle_add(self.camera_exited); return False
            self.cam_raw += chunk
        while len(self.cam_raw) >= FRAME:
            frame = bytes(self.cam_raw[:FRAME]); del self.cam_raw[:FRAME]
            self.src.emit("push-buffer", Gst.Buffer.new_wrapped(frame)); self.cam_frames += 1
            if self.cam_frames == 1:
                log(f"camera: primeiro quadro apos {time.time() - self.cam_started_at:.1f}s")
        return True

    def on_camera_stderr(self, fd, cond, _):
        try:
            data = os.read(fd, 65536)
        except BlockingIOError:
            return True
        if not data:
            return False
        for line in data.decode(errors="replace").splitlines():
            if line.strip():
                log("camera (gst):", line.strip()[:200])
        return True

    def camera_exited(self):
        if self.camera and self.camera.poll() is not None:
            rc = self.camera.returncode
            self.drop_camera(); log(f"camera: subprocesso terminou (codigo {rc}); nova tentativa se houver demanda")
            self.schedule_retry()
        return False

    def drop_camera(self):
        if not self.camera:
            return
        for w in (self.cam_watch, self.cam_err_watch):
            if w:
                GLib.source_remove(w)
        self.cam_watch = self.cam_err_watch = None
        if self.camera.poll() is None:
            self.camera.terminate()
            try:
                self.camera.wait(3)
            except subprocess.TimeoutExpired:
                self.camera.kill(); self.camera.wait()
        self.camera.stdout.close(); self.camera.stderr.close(); self.camera = None; self.cam_raw = bytearray()
        try:
            os.unlink(STATE_FILE)
        except OSError:
            pass
        self.push_black()  # nao deixar a ultima imagem parada no loopback / no PipeWire
        if not ALWAYS_ON:
            isys("unbind")

    def stop_camera(self):
        if self.camera:
            self.drop_camera(); log(f"camera: desligada (apos {time.time() - self.cam_started_at:.0f}s)")

    def on_bus(self, bus, msg, who):
        t = msg.type
        if t == Gst.MessageType.ERROR:
            err, dbg = msg.parse_error(); log(f"{who}: ERRO {err.message} ({dbg or ''})"); self.loop.quit()
        elif t == Gst.MessageType.EOS:
            log(f"{who}: EOS"); self.loop.quit()
        elif t == Gst.MessageType.WARNING:
            w, _ = msg.parse_warning(); log(f"{who}: aviso {w.message}")

    def schedule_retry(self):
        if self.retry_timer is None:
            self.retry_timer = GLib.timeout_add_seconds(3, self.retry)

    def retry(self):
        self.retry_timer = None; self.evaluate(); return False

    # ---- demanda ----
    def demand(self):
        return ALWAYS_ON or self.pw_running or bool(self.v4l2_users)

    def evaluate(self):
        if self.demand():
            if self.stop_timer:
                GLib.source_remove(self.stop_timer); self.stop_timer = None
            self.start_camera()
        elif self.camera and self.stop_timer is None:
            self.stop_timer = GLib.timeout_add(int(IDLE * 1000), self.idle_stop)
        return False

    def idle_stop(self):
        self.stop_timer = None
        if not self.demand():
            self.stop_camera()
        return False

    # ---- PipeWire: pw-dump -m ----
    def start_monitor(self, tries=0):
        try:
            out = subprocess.run(["pw-dump", NODE], capture_output=True, text=True, timeout=3).stdout
            ok = bool(json.loads(out)) if out.strip() else False
        except (OSError, subprocess.TimeoutExpired, ValueError):
            ok = False
        if not ok:
            if tries >= 20:
                log("aviso: no PipeWire nao apareceu; deteccao PipeWire inativa"); return False
            GLib.timeout_add(500, lambda: self.start_monitor(tries + 1)); return False
        # stdbuf -oL: por pipe o pw-dump bufferiza em blocos e as transicoes chegariam com segundos de atraso
        self.mon = subprocess.Popen(["stdbuf", "-oL", "pw-dump", "-m", NODE], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        fd = self.mon.stdout.fileno(); os.set_blocking(fd, False); self.mon_raw = b""; self.mon_buf = []
        _fd_add(GLib.PRIORITY_DEFAULT, fd, GLib.IOCondition.IN | GLib.IOCondition.HUP, self.on_monitor, None)
        log("monitor PipeWire ligado (pw-dump -m)")
        return False

    def on_monitor(self, fd, cond, _):
        # le tudo que ha disponivel (nao-bloqueante): cada atualizacao e um array JSON de "[" a "]" na coluna 0
        eof = False
        while True:
            try:
                chunk = os.read(fd, 65536)
            except BlockingIOError:
                break
            if not chunk:
                eof = True; break
            self.mon_raw += chunk
        lines = self.mon_raw.split(b"\n"); self.mon_raw = lines.pop()
        for raw in lines:
            line = raw.decode(errors="replace")
            self.mon_buf.append(line)
            if line.rstrip() == "]":
                try:
                    objs = json.loads("\n".join(self.mon_buf))
                except ValueError:
                    objs = []
                self.mon_buf = []
                states = [o.get("info", {}).get("state") for o in objs if o.get("info")]
                if states:
                    running = states[-1] == "running"
                    if running != self.pw_running:
                        self.pw_running = running; log("PipeWire:", "cliente ligado" if running else "sem cliente"); self.evaluate()
        if eof:
            log("monitor PipeWire encerrou; religando"); self.mon = None
            GLib.timeout_add(1000, self.start_monitor); return False
        return True

    # ---- V4L2: inotify ----
    def start_inotify(self):
        fd = _libc.inotify_init1(0o4000)  # IN_NONBLOCK
        if fd < 0 or _libc.inotify_add_watch(fd, OUT.encode(), IN_OPEN | IN_CLOSE_WRITE | IN_CLOSE_NOWRITE) < 0:
            log("aviso: inotify indisponivel; deteccao V4L2 so por varredura periodica"); return
        _fd_add(GLib.PRIORITY_DEFAULT, fd, GLib.IOCondition.IN, self.on_inotify, fd)
        log(f"inotify ligado em {OUT}")

    def on_inotify(self, fd, cond, _):
        try:
            os.read(fd, 4096)
        except BlockingIOError:
            pass
        GLib.timeout_add(100, self.check_v4l2)  # da tempo do open() terminar
        return True

    def check_v4l2(self):
        users = v4l2_consumers(OUT)
        if bool(users) != bool(self.v4l2_users):
            log("V4L2:", f"consumidor(es) {users}" if users else "sem consumidor")
        self.v4l2_users = users
        self.evaluate(); return False

    def periodic(self):  # rede de seguranca: perda de evento inotify
        self.check_v4l2(); return True

    def run(self):
        Gst.init(None)
        # a pasta de estado existe sempre que o servico roda (o nucbar-events usa "pasta existe" para confiar em
        # "active"); um "active" que sobrou de um travamento anterior e apagado
        os.makedirs(STATE_DIR, exist_ok=True)
        try:
            os.unlink(STATE_FILE)
        except OSError:
            pass
        self.start_provider()
        self.start_inotify()
        GLib.timeout_add(1500, self.start_monitor)
        GLib.timeout_add_seconds(30, self.periodic)
        GLib.timeout_add(500, self.check_v4l2)
        if ALWAYS_ON:
            log("ALWAYS_ON: camera sempre ligada"); self.evaluate()
        elif ISYS_UNBIND and isys("unbind") is None:
            log(f"aviso: {ISYS_CTL} ausente; os 64 nos brutos do IPU6 ficam visiveis (PipeWire perde webcams USB)")
        for s in (signal.SIGTERM, signal.SIGINT):
            _signal_add(GLib.PRIORITY_HIGH, s, lambda *_: (self.loop.quit(), False)[1])
        try:
            self.loop.run()
        finally:
            self.stop_camera()
            if self.mon:
                self.mon.terminate()
            if self.provider:
                self.provider.set_state(Gst.State.NULL)
            log("encerrado")

if __name__ == "__main__":
    os.environ.setdefault("LC_ALL", "C")
    os.environ.setdefault("GST_PLUGIN_PATH", "/usr/local/lib/gstreamer-1.0")
    Controller().run()
