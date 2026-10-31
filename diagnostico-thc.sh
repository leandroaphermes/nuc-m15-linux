#!/bin/bash
# Coleta informacoes do THC (ACPI, PCI, dmesg) para depurar o driver ithc.
# Uso: sudo ./diagnostico-thc.sh   (gera diagnostico-thc.txt na mesma pasta)
set -u
OUT="$(dirname "$0")/diagnostico-thc.txt"
[ "$(id -u)" -eq 0 ] || { echo "Execute com sudo"; exit 1; }
command -v acpidump >/dev/null || apt-get install -y acpica-tools >/dev/null
TMP=$(mktemp -d)
{
  echo "### lspci"; lspci -vvnn -s 00:10.6
  echo; echo "### dmesg ithc"; dmesg | grep -iE "ithc|thc|DMAR|iommu" | tail -80
  echo; echo "### modinfo"; modinfo ithc 2>&1 | head -5
  echo; echo "### DSDT: THC0 e filhos"
  cd "$TMP" && acpidump -b -n DSDT >/dev/null 2>&1 && iasl -d dsdt.dat >/dev/null 2>&1
  awk '/Device \(THC0\)/,0' dsdt.dsl | awk 'BEGIN{d=0} {print; for(i=1;i<=length($0);i++){c=substr($0,i,1); if(c=="{")d++; if(c=="}")d--} if(d<=0 && NR>1 && $0 ~ /}/){exit}}' | head -400
  echo; echo "### GUIDs HIDSPI/QuickSPI presentes no DSDT?"
  grep -ciE "6e2ac436|300d35b7|84005682" dsdt.dsl
} > "$OUT" 2>&1
rm -rf "$TMP"
echo "Gerado: $OUT"
