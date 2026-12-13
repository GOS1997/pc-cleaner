#!/bin/sh
# Render share/out/pc-cleaner-1..5.png from share/poster.html with headless Edge.
cd "$(dirname "$0")/.." || exit 1
EDGE="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
for n in 1 2 3 4 5; do
  "$EDGE" --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files \
    --user-data-dir="$USERPROFILE\\.pc-cleaner-edge" --window-size=1080,1920 --virtual-time-budget=6000 \
    --screenshot="$(cygpath -w "$PWD")\\share\\out\\pc-cleaner-$n.png" \
    "file:///$(cygpath -m "$PWD")/share/poster.html?n=$n" 2>/dev/null
done
