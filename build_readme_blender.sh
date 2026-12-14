#!/usr/bin/env bash
# Path A: Blender font-extruded sign (+ optional --heightmap depth.png) -> README.md.
# Usage: ./build_readme_blender.sh ./UnifrakturMaguntia.ttf [extra args...]
set -euo pipefail
cd "$(dirname "$0")"
FONT="${1:?usage: $0 <blackletter.ttf> [extra build_plop_shibuya.py args]}"; shift
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
"$BLENDER" -b -P build_plop_shibuya.py -- \
  --font "$FONT" \
  --text "PLOP" \
  --max-kb 470 \
  --out plop_shibuya.stl "$@"
{ printf '```stl\n'; cat plop_shibuya.stl; printf '```\n'; } > README.md
echo "README.md: $(wc -c < README.md | tr -d ' ') bytes"
