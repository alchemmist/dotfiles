#!/bin/bash
# Build only; do not touch the installed saver or security settings.
set -eu
cd "$(dirname "$0")"
bundle='build/ASCII Eye.saver'
movie=${1:-"$HOME/Movies/ASCII Eye - Violet Large.mp4"}
test -r "$movie" || { echo "Missing video: $movie" >&2; exit 1; }
mkdir -p "$bundle/Contents/"{MacOS,Resources}
cp Info.plist "$bundle/Contents/Info.plist"
/usr/bin/clang -fobjc-arc -bundle Eye.m -framework Cocoa -framework AVFoundation \
  -framework QuartzCore -framework ScreenSaver -o "$bundle/Contents/MacOS/ASCI"
cp -c "$movie" "$bundle/Contents/Resources/eye.mp4" || cp "$movie" "$bundle/Contents/Resources/eye.mp4"
codesign -fs - "$bundle"
codesign --verify "$bundle"
echo "Built: $PWD/$bundle"
