#!/bin/bash
# Build the Mac app and disk image (run on macOS; GitHub Actions runs this for every version tag):
#   build/dist/PC Cleaner.app
#   build/installer/PC-Cleaner-<version>-mac.dmg   (what you send to friends)
# Needs: python3 -m pip install -r requirements.txt pyinstaller
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"   # PyInstaller reads relative paths from --specpath, so pass full ones
PY=${PYTHON:-python3}
VERSION=$($PY -c "import pc_cleaner; print(pc_cleaner.__version__)")
echo "PC Cleaner $VERSION (macOS $(uname -m))"

# 1. The .app (onedir bundle)
$PY -m PyInstaller --noconfirm --clean --windowed \
  --exclude-module PIL --exclude-module numpy \
    --name "PC Cleaner" \
    --icon "$ROOT/assets/icon.icns" \
    --osx-bundle-identifier io.github.gos1997.pccleaner \
    --add-data "$ROOT/pc_cleaner/ui:pc_cleaner/ui" \
    --distpath build/dist --workpath build/work --specpath build \
    "$ROOT/run_app.py"
APP="build/dist/PC Cleaner.app"
PLIST="$APP/Contents/Info.plist"

# 2. Info.plist: version, and the text macOS shows when it asks to let us control Finder (Empty Trash)
plutil -replace CFBundleShortVersionString -string "$VERSION" "$PLIST"
plutil -replace CFBundleVersion -string "$VERSION" "$PLIST"
plutil -replace NSAppleEventsUsageDescription \
    -string "PC Cleaner asks Finder to empty the Trash when you press Empty Trash." "$PLIST"
plutil -replace LSMinimumSystemVersion -string "12.0" "$PLIST"

# 3. Ad-hoc signature (no Apple Developer account): required to run on Apple Silicon at all.
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"

# 4. Disk image with an Applications shortcut to drag onto
STAGE=build/dmg
rm -rf "$STAGE" && mkdir -p "$STAGE" build/installer
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
DMG="build/installer/PC-Cleaner-$VERSION-mac.dmg"
rm -f "$DMG"
hdiutil create -volname "PC Cleaner $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
ls -lh "$DMG"
