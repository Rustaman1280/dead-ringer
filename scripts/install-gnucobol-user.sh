#!/usr/bin/env bash
# Install GnuCOBOL 3.2 into ~/.local/opt/gnucobol without root (Debian/Ubuntu only).
# Downloads the .deb packages and extracts them; the tests and `ringer` CLI pick this
# location up automatically (or set RINGER_GNUCOBOL_HOME yourself).
# If you have root, `sudo apt-get install gnucobol3` is simpler.
set -euo pipefail

DEST="${RINGER_GNUCOBOL_HOME:-$HOME/.local/opt/gnucobol}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

cd "$WORK"
apt-get download gnucobol3 libcob4t64 libcob4-dev libgmp-dev
mkdir -p "$DEST"
for deb in ./*.deb; do dpkg-deb -x "$deb" "$DEST"; done

echo "GnuCOBOL extracted to $DEST"
echo "Runtime libraries (gmp, db5.3, json-c, xml2, ncurses) and gcc must already be installed."
