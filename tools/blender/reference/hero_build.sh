#!/bin/bash
# Build the hero GLB, then render review views.
# usage: hero_build.sh <out.glb> <render-dir> [views]   (env: BLENDER=<blender executable>)
set -e
GLB=${1:?out.glb}; OUT=${2:?render-dir}; VIEWS=${3:-front,left,back,threequarter,face,hands,cloth,iso20,sil_front}
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
B=${BLENDER:-"/c/Program Files/Blender Foundation/Blender 4.5/blender.exe"}
w() { command -v cygpath >/dev/null && cygpath -w "$1" || echo "$1"; }
run() { nice -n 10 "$B" -t 4 -b --factory-startup -noaudio --python-exit-code 1 "$@"; }
cd "$ROOT"
run --python-expr "import sys; sys.path.insert(0, r'$(w "$ROOT/tools/blender")')" -P tools/blender/characters/humanoid_base.py -- --out "$(w "$GLB")"
run -P tools/blender/reference/hero_review.py -- --glb "$(w "$GLB")" --out "$(w "$OUT")" --views "$VIEWS"
