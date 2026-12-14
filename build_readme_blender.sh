/Applications/Blender.app/Contents/MacOS/Blender -b -P build_plop_shibuya.py -- \
  --font ./UnifrakturMaguntia.ttf \
  --text "PLOP" \
  --max-kb 475 \
  --out plop_shibuya.stl

{ printf '```stl\n'; cat plop_shibuya.stl; printf '```\n'; } > README.md