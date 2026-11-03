#!/bin/bash
# Testa a webcam do NUC M15 / Avell B.ON: kernel (IPU6 + sensor), servico sob demanda ipu6-webcam,
# no PipeWire "IPU6 ISP Camera" e dispositivo V4L2 /dev/video90. Gera JPEGs em webcam/ (4 s de captura: a camera leva ~1-2 s para ligar).
# Uso: ./testar-webcam.sh   (sem sudo)
cd "$(dirname "$0")" || exit 1
echo "==> Kernel"
lspci -nn | grep -q 8086:9a19 && echo "IPU6 presente" || echo "IPU6 AUSENTE (habilite Webcam na BIOS)"
echo "modulos: $(lsmod | grep -oE '^(intel_ipu6_psys|intel_ipu6_isys|intel_ipu6|ipu_bridge|ov01a1s)' | tr '\n' ' ')"
echo "sensor: $(readlink /sys/bus/i2c/devices/i2c-OVTI01AF:00/driver 2>/dev/null | xargs -r basename || echo 'sem driver')"
ls /dev/ipu-psys0 >/dev/null 2>&1 && echo "PSYS: /dev/ipu-psys0 ok" || echo "PSYS: AUSENTE"
journalctl -k -b 0 --no-pager | grep -iE "csi2-5 error" | tail -1 | sed 's/^/ultimo erro CSI2: /'
echo "==> Servico ipu6-webcam (sob demanda): $(systemctl --user is-active ipu6-webcam 2>/dev/null); camera agora: $([ -e "${XDG_RUNTIME_DIR:-/run/user/$UID}/ipu6-webcam/active" ] && echo ligada || echo desligada)"
journalctl --user -u ipu6-webcam -b 0 --no-pager -o cat 2>/dev/null | grep -E "camera:" | tail -3
journalctl --user -u ipu6-webcam -b 0 --no-pager 2>/dev/null | grep -iE "error" | tail -2
echo "==> PipeWire (fontes de video)"
wpctl status 2>/dev/null | sed -n '/^Video/,/^Settings/p' | sed -n '/Sources/,/Filters/p' | grep -vE "Filters|^ │  $"
echo "==> Captura via PipeWire -> webcam/captura-pw.jpg"
rm -f webcam/captura-pw.jpg
timeout -s INT 15 gst-launch-1.0 -e -q pipewiresrc target-object=ipu6_isp_camera num-buffers=120 ! videoconvert ! jpegenc ! multifilesink location=webcam/captura-pw.jpg max-files=1 2>&1 | grep -iE "erro|error" | head -2
ls -la webcam/captura-pw.jpg 2>/dev/null && echo "OK" || echo "FALHA (no PipeWire ausente?)"
echo "==> Captura via V4L2 /dev/video90 -> webcam/captura-isp.jpg"
rm -f webcam/captura-isp.jpg
timeout -s INT 15 gst-launch-1.0 -e -q v4l2src device=/dev/video90 num-buffers=120 ! videoconvert ! jpegenc ! multifilesink location=webcam/captura-isp.jpg max-files=1 2>&1 | grep -iE "erro|error" | head -2
ls -la webcam/captura-isp.jpg 2>/dev/null && echo "OK" || echo "FALHA"
