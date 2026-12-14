#!/usr/bin/env bash
# Path B (zero dependencies): procedural diorama -> README.md with an ```stl fence.
set -euo pipefail
cd "$(dirname "$0")"
python3 gen_plop_stl.py --out plop_shibuya.stl "$@"
{ printf '```stl\n'; cat plop_shibuya.stl; printf '```\n'; } > README.md
echo "README.md: $(wc -c < README.md | tr -d ' ') bytes"
