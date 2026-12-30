#!/usr/bin/env bash
set -euo pipefail

SUPER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SUPER_DIR/../.." && pwd)"
SRC_DIR="$SUPER_DIR/source"
OUT_DIR="$SUPER_DIR/linux"

mkdir -p "$OUT_DIR"

build_one() {
    local name="$1"
    local src="$SRC_DIR/$name.cpp"
    local out="$OUT_DIR/$name.so"

    if [[ ! -f "$src" ]]; then
        echo "[SKIP] Source file not found: $src"
        return 0
    fi

    echo "[BUILDING] $src -> $out"
    g++ -O3 -shared -fPIC -std=c++17 -o "$out" "$src"
    echo "[SUCCESS] $out built successfully."
}

if [[ $# -gt 0 ]]; then
    build_one "$1"
else
    for src in "$SRC_DIR"/*.cpp; do
        [[ -e "$src" ]] || continue
        build_one "$(basename "${src%.cpp}")"
    done
fi

cd "$ROOT_DIR"
python3 -c "from mini_framework.super_binder import load_super_libs; load_super_libs(strict=True); print('[SUCCESS] All super_bins C++ .so libs loaded cleanly!')"