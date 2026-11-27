#!/usr/bin/env python3
"""Curva de ventoinha por temperatura da CPU para o Intel NUC M15 / Avell B.ON.

O firmware deste notebook entrega o controle da ventoinha ao sistema operacional (campo F1CM do EC
fica em 1 no _REG/_WAK). O Linux expoe isso como o dispositivo de resfriamento ACPI "TFN1"
(/sys/class/thermal/cooling_deviceN, estados 0..50 = duty 0..100% em passos de 2%, via _FSL).
Sem ninguem escrevendo nesse estado, a ventoinha fica parada e a CPU faz throttling.

Este daemon le a temperatura do pacote (coretemp), interpola o duty na curva configurada, aplica
histerese na descida e escreve o estado. Ao encerrar, deixa um duty de seguranca.
"""
import argparse, configparser, glob, os, signal, socket, sys, time

def sd_notify(msg):
    """Avisa o systemd (Type=notify / WatchdogSec) sem depender de bibliotecas externas."""
    path = os.environ.get("NOTIFY_SOCKET")
    if not path:
        return
    try:
        if path.startswith("@"):
            path = "\0" + path[1:]
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.connect(path)
            s.send(msg.encode())
    except OSError:
        pass

CONF = "/etc/nuc-fan-curve.conf"
DEFAULTS = {
    "points": "45:0, 55:25, 65:40, 75:55, 85:75, 92:100",
    "hysteresis": "3",
    "interval": "2",
    "failsafe_duty": "60",
    "sensor": "coretemp",
    "cooling_type": "TFN1",
    "max_step_down": "10",
    "smoothing": "0.25",
    "deadband": "4",
    "fast_rise": "8",
}

def find_hwmon_temp(name):
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            if open(h + "/name").read().strip() == name:
                return h + "/temp1_input"
        except OSError:
            pass
    return None

def find_cooling(type_):
    for c in glob.glob("/sys/class/thermal/cooling_device*"):
        try:
            if open(c + "/type").read().strip() == type_:
                return c
        except OSError:
            pass
    return None

def find_imok():
    """Atributo 'imok' do driver int3400 (INTC1040/INT3400): chama o metodo ACPI IMOK, que marca no EC
    (DTTF |= 2) que o SO esta no controle ativo da ventoinha. Sem esse heartbeat o EC ignora o duty."""
    for d in glob.glob("/sys/bus/platform/devices/INT*:00/imok"):
        return d
    return None

def find_fan_rpm():
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            if open(h + "/name").read().strip() == "acpi_fan":
                return h + "/fan1_input"
        except OSError:
            pass
    return None

def parse_points(s):
    pts = []
    for item in s.replace(";", ",").split(","):
        item = item.strip()
        if not item:
            continue
        t, d = item.split(":")
        pts.append((float(t), float(d)))
    pts.sort()
    if len(pts) < 2:
        raise ValueError("a curva precisa de pelo menos 2 pontos")
    return pts

def interp(pts, t):
    if t <= pts[0][0]:
        return pts[0][1]
    if t >= pts[-1][0]:
        return pts[-1][1]
    for (t0, d0), (t1, d1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            return d0 + (d1 - d0) * (t - t0) / (t1 - t0)
    return pts[-1][1]

def decide(last_duty, target_up, target_down, deadband, max_step_down):
    """Proximo duty. Sobe na hora para target_up (curva na temperatura atual) se passar do deadband.
    Desce rumo a target_down, que e a curva avaliada em (temperatura suavizada + histerese): a rotacao so cai
    quando a CPU esfriou 'hyst' graus alem do ponto da curva, no maximo max_step_down por iteracao. Como o alvo
    de descida depende so da temperatura (e nao de uma referencia gravada na ultima mudanca), o duty sempre
    converge para a curva quando a temperatura estabiliza."""
    if last_duty is None:
        return target_up
    if target_up >= last_duty + deadband:
        return target_up
    if target_down <= last_duty - deadband:
        return max(target_down, last_duty - max_step_down)
    if target_down < last_duty and target_down <= 0:
        return 0.0  # ultimo degrau ate parar, mesmo menor que o deadband
    return last_duty

def read_int(path):
    with open(path) as f:
        return int(f.read().strip())

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=CONF)
    ap.add_argument("--dry-run", action="store_true", help="so mostra o que faria, nao escreve")
    ap.add_argument("--once", action="store_true", help="uma iteracao e sai")
    ap.add_argument("--verbose", "-v", action="store_true")
    args = ap.parse_args()

    cp = configparser.ConfigParser(defaults=DEFAULTS)
    cp.read(args.config)
    sec = cp["curve"] if cp.has_section("curve") else cp["DEFAULT"]
    pts = parse_points(sec.get("points"))
    hyst = sec.getfloat("hysteresis")
    interval = sec.getfloat("interval")
    failsafe = sec.getfloat("failsafe_duty")
    max_step_down = sec.getfloat("max_step_down")
    alpha = sec.getfloat("smoothing")   # media movel exponencial da temperatura (0<alpha<=1; 1 = sem suavizacao)
    deadband = sec.getfloat("deadband") # so muda o duty se a diferenca for >= deadband pontos percentuais
    fast_rise = sec.getfloat("fast_rise")  # salto de temperatura (C) acima da media que dispara resposta imediata

    temp_path = find_hwmon_temp(sec.get("sensor"))
    cdev = find_cooling(sec.get("cooling_type"))
    rpm_path = find_fan_rpm()
    imok = find_imok()
    if not temp_path or not cdev:
        print(f"sensor={temp_path} cooling={cdev}: hardware nao encontrado", file=sys.stderr)
        sys.exit(1)
    max_state = read_int(cdev + "/max_state")
    step = 100.0 / max_state

    def heartbeat():
        if imok and not args.dry_run:
            try:
                with open(imok, "w") as f:
                    f.write("1")
            except OSError as e:
                print(f"imok: {e}", file=sys.stderr, flush=True)

    def write_duty(duty):
        state = int(round(max(0.0, min(100.0, duty)) / step))
        if args.dry_run:
            return state
        heartbeat()
        with open(cdev + "/cur_state", "w") as f:
            f.write(str(state))
        return state

    stopping = {"flag": False}
    def on_sig(*_):
        stopping["flag"] = True
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, on_sig)

    print(f"nuc-fan-curve: sensor={temp_path} cooling={cdev} (max_state={max_state}) imok={imok} curva={pts} "
          f"histerese={hyst}C intervalo={interval}s", flush=True)
    last_duty = None
    smooth = None
    sd_notify("READY=1")
    try:
        while not stopping["flag"]:
            sd_notify("WATCHDOG=1")
            heartbeat()
            try:
                t = read_int(temp_path) / 1000.0
            except (OSError, ValueError) as e:
                # sem leitura confiavel de temperatura, nao arrisca: duty de seguranca
                print(f"falha lendo sensor ({e}); aplicando duty de seguranca", file=sys.stderr, flush=True)
                write_duty(failsafe); last_duty = failsafe
                time.sleep(interval); continue
            smooth = t if smooth is None else smooth + alpha * (t - smooth)
            target = interp(pts, smooth)        # em regime, segue a temperatura suavizada
            # subida: usa a temperatura instantanea apenas em salto grande ou acima do penultimo ponto
            # da curva (zona quente); fora disso, a media evita o sobe-e-desce com picos curtos de idle
            if t - smooth >= fast_rise or t >= pts[-2][0]:
                target_up = max(target, interp(pts, t))
            else:
                target_up = target
            duty = decide(last_duty, target_up, interp(pts, smooth + hyst), deadband, max_step_down)
            if duty != last_duty:
                state = write_duty(duty)
                last_duty = duty
                if args.verbose or args.dry_run:
                    rpm = read_int(rpm_path) if rpm_path else -1
                    print(f"{time.strftime('%H:%M:%S')} temp={t:.1f}C (suav {smooth:.1f}) alvo={target_up:.0f}% duty={duty:.0f}% "
                          f"estado={state} rpm={rpm}", flush=True)
            elif args.verbose:
                rpm = read_int(rpm_path) if rpm_path else -1
                print(f"{time.strftime('%H:%M:%S')} temp={t:.1f}C duty={duty:.0f}% rpm={rpm}", flush=True)
            if args.once:
                break
            time.sleep(interval)
    finally:
        if not args.once:
            st = write_duty(failsafe)
            print(f"nuc-fan-curve: encerrando, duty de seguranca {failsafe:.0f}% (estado {st})", flush=True)

if __name__ == "__main__":
    main()
