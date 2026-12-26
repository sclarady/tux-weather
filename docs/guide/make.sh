#!/bin/sh
# Makes docs/tux-weather-guide.pdf from guide.html and the pictures. Needs Chromium or Chrome.
# Run it for each new version, before build.sh. Extra words are passed to the browser.
set -eu
cd -- "$(dirname -- "$0")"
version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' ../../tux_weather.py)
trap 'rm -f page.html' EXIT
sed "s/@VERSION@/$version/g" guide.html > page.html
"${CHROME:-chromium}" --headless --no-pdf-header-footer --generate-pdf-document-outline "$@" \
    --print-to-pdf="$PWD/../tux-weather-guide.pdf" "file://$PWD/page.html"
