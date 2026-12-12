#!/bin/bash
# Builds the audio engine for the console (aarch64) and for a desktop PC (x86_64, used by tests).
# Needs zig as a cross compiler:  pip install ziglang
# glibc 2.17 is targeted so the library loads on old ArkOS images (Ubuntu 19.10 has 2.30).
set -e
cd "$(dirname "$0")"
OUT=../card/synthbox/app
ZIG="python3 -m ziglang"
$ZIG cc -target aarch64-linux-gnu.2.17 -O2 -s -shared -fPIC -o "$OUT/libsynthbox_aarch64.so" engine.c
$ZIG cc -target x86_64-linux-gnu.2.17 -O2 -s -shared -fPIC -o "$OUT/libsynthbox_x86_64.so" engine.c
file "$OUT"/libsynthbox_*.so 2>/dev/null || ls -l "$OUT"/libsynthbox_*.so
