#!/bin/bash
# собрать paste-версии всех объектов, проверить и отрендерить
# build.sh OUT_DIR [фильтр]
set -e
D=$(cd "$(dirname "$0")/.." && pwd)
OUT=$1; F=${2:-}
mkdir -p "$OUT"
for f in "$D"/0*.gdl.txt "$D"/src/*.gdl.txt; do
  n=$(basename "$f" .gdl.txt)
  [[ -n "$F" && "$n" != *$F* ]] && continue
  python3 "$D/tools/make_paste.py" "$f" "$OUT/$n"
  python3 "$D/tools/gdl_check.py" "$OUT/$n/_check.gdl.txt" | sed "s|$OUT/||"
  python3 "$D/tools/gdl_preview.py" "$OUT/$n/_check.gdl.txt" "$OUT/$n/preview.png" | sed "s|$OUT/||"
done
