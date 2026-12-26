#!/bin/sh
# Compiles vad.c three ways. Needs clang and lld (Ubuntu: sudo apt install clang lld).
#   1. static/wasm/vad.wasm      for the browser (this file is committed, so the app needs no compiler)
#   2. audio_core/libvad.so      for Python tests and benchmarks
#   3. a bare ARM Cortex-M object, only to prove that it needs no C library and to print its size
set -e
cd "$(dirname "$0")"

clang --target=wasm32 -Oz -nostdlib -fno-builtin \
  -Wl,--no-entry -Wl,--strip-all -Wl,-z,stack-size=4096 -Wl,--initial-memory=65536 \
  -Wl,--export=vad_buffer -Wl,--export=vad_reset -Wl,--export=vad_step \
  -Wl,--export=vad_level_q8 -Wl,--export=vad_floor_q8 -Wl,--export=vad_clipped \
  -o ../static/wasm/vad.wasm vad.c
echo "browser   static/wasm/vad.wasm   $(wc -c < ../static/wasm/vad.wasm) bytes"

cc -O2 -shared -fPIC -o libvad.so vad.c
echo "native    audio_core/libvad.so"

if clang --target=thumbv7m-none-eabi -mcpu=cortex-m3 -Os -ffreestanding -fno-builtin -c -o vad.arm.o vad.c 2>/dev/null; then
  echo "cortex-m3 code size:"
  (llvm-size vad.arm.o || size vad.arm.o) 2>/dev/null || true
  rm -f vad.arm.o
fi
