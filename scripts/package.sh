#!/bin/bash
# Builds dist/synthbox-pack.zip: the folders you copy onto the console's ROMS card.
set -e
cd "$(dirname "$0")/.."
rm -rf dist && mkdir -p dist/synthbox-pack
cp -r card/synthbox card/tools dist/synthbox-pack/
cp docs/install.md dist/synthbox-pack/INSTALL.md
find dist -name __pycache__ -prune -exec rm -rf {} +
find dist -name '._*' -delete
chmod +x dist/synthbox-pack/tools/*.sh dist/synthbox-pack/synthbox/boot/*.sh dist/synthbox-pack/synthbox/launch/*.sh
(cd dist && python3 -c "import shutil; shutil.make_archive('synthbox-pack', 'zip', '.', 'synthbox-pack')")
rm -rf dist/synthbox-pack
ls -l dist/synthbox-pack.zip
