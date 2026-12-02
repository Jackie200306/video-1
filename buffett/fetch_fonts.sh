#!/usr/bin/env bash
# Downloads the open-source fonts used by the renderer (SIL OFL), ~150 MB, not committed.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p fonts
R=https://raw.githubusercontent.com
for f in NotoSerifCJKsc-Black NotoSerifCJKsc-Bold NotoSerifCJKsc-Medium; do
  curl -fsSL -o "fonts/$f.otf" "$R/notofonts/noto-cjk/main/Serif/OTF/SimplifiedChinese/$f.otf"
done
for f in NotoSansCJKsc-Bold NotoSansCJKsc-Medium; do
  curl -fsSL -o "fonts/$f.otf" "$R/notofonts/noto-cjk/main/Sans/OTF/SimplifiedChinese/$f.otf"
done
curl -fsSL -o fonts/BarlowCondensed-SemiBold.ttf "$R/google/fonts/main/ofl/barlowcondensed/BarlowCondensed-SemiBold.ttf"
curl -fsSL -o fonts/CormorantGaramond-Italic.ttf "$R/google/fonts/main/ofl/cormorantgaramond/CormorantGaramond-Italic%5Bwght%5D.ttf"
curl -fsSL -o fonts/CormorantGaramond.ttf "$R/google/fonts/main/ofl/cormorantgaramond/CormorantGaramond%5Bwght%5D.ttf"
