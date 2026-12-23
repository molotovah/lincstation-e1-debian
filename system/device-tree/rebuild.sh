#!/bin/sh
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
out=${1:?Usage: ./rebuild.sh NEW_OUTPUT_DIRECTORY}
[ ! -e "$out" ] || { echo 'Choose a new output directory'; exit 1; }
mkdir -p "$out"
cpp -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
  -I "$base/kernel-tree/include" \
  -I "$base/kernel-tree/arch/arm64/boot/dts/rockchip" \
  "$base/e1-board.dts" > "$out/board.pp.dts"
dtc -@ -I dts -O dtb -o "$out/board.dtb" "$out/board.pp.dts"
sha256sum "$out/board.dtb"
echo 'The images use the separately hash-pinned, hardware-tested system/device-tree/board.dtb.'
