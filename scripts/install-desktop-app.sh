#!/bin/bash
# Put a "Captain Speaking" app on your Mac's Desktop (or another folder).
# Double-click it to start Captain Speaking and open a page with the address to share.
# Quit it (Dock, right-click, Quit) to stop. Remove it by dragging it to the Trash.
#
# Usage: scripts/install-desktop-app.sh [folder]      (default folder: ~/Desktop)
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$HOME/Desktop}"
APP="$DEST/Captain Speaking.app"

if [ "$(uname)" != "Darwin" ]; then echo "This installer is for macOS."; exit 1; fi
for tool in osacompile plutil codesign; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Missing macOS tool: $tool"; exit 1; }
done
[ -d "$DEST" ] || { echo "Folder not found: $DEST"; exit 1; }
[ -f "$DIR/docs/icon/AppIcon.icns" ] || { echo "Icon not found: docs/icon/AppIcon.icns"; exit 1; }

# Get the virtual environment and packages ready now, so the first double-click is quick
"$DIR/start.command" --setup

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
python3 - "$DIR" "$TMP/app.applescript" <<'PY'
import sys
project, out = sys.argv[1], sys.argv[2]
src = open(project + "/scripts/desktop-app.applescript").read()
safe = project.replace("\\", "\\\\").replace('"', '\\"')
open(out, "w").write(src.replace("__PROJECT_DIR__", safe))
PY

# Quit a running copy before replacing it (this also stops a server that copy started)
if pgrep -f "Captain Speaking.app/Contents/MacOS/applet" >/dev/null 2>&1; then
  osascript -e 'tell application id "com.captainspeaking.desktop" to quit' >/dev/null 2>&1 || true
  sleep 2
fi
rm -rf "$APP"
osacompile -s -o "$APP" "$TMP/app.applescript"

# Icon. osacompile adds an asset catalog (Assets.car) and a CFBundleIconName key, and recent
# macOS prefers those over applet.icns, which would keep the generic applet icon. Remove them.
PLIST="$APP/Contents/Info.plist"
rm -f "$APP/Contents/Resources/Assets.car"
plutil -remove CFBundleIconName "$PLIST" 2>/dev/null || true
plutil -replace CFBundleIconFile -string "applet" "$PLIST"
cp "$DIR/docs/icon/AppIcon.icns" "$APP/Contents/Resources/applet.icns"

# Name, and the sentence macOS shows if it asks for permission to read the project folder
plutil -replace CFBundleName -string "Captain Speaking" "$PLIST"
plutil -replace CFBundleIdentifier -string "com.captainspeaking.desktop" "$PLIST"
for key in NSDocumentsFolderUsageDescription NSDesktopFolderUsageDescription NSDownloadsFolderUsageDescription; do
  plutil -replace "$key" -string "Captain Speaking needs to read its project folder to start the server." "$PLIST"
done
codesign --force --deep -s - "$APP" >/dev/null 2>&1 || true
touch "$APP"
# Make macOS notice the new icon (if an old one is still shown, run: killall Finder)
LSREGISTER=/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister
[ -x "$LSREGISTER" ] && "$LSREGISTER" -f "$APP" >/dev/null 2>&1 || true

echo "Installed: $APP"
echo "Double-click it to start Captain Speaking."
case "$DIR" in
  "$HOME/Documents"*|"$HOME/Desktop"*|"$HOME/Downloads"*)
    echo "The first time, macOS will ask to let the app access your files in that folder. Click Allow." ;;
esac
