#!/bin/bash
# Installe Movix DRP comme agent lancé à l'ouverture de session (macOS).
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
CFG="$HOME/.config/movix-drp"; mkdir -p "$CFG"
[ -f "$CFG/config.json" ] || echo '{}' > "$CFG/config.json"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
PLIST="$HOME/Library/LaunchAgents/com.movix.drp.plist"
sed -e "s#__PYTHON__#$(command -v python3)#" -e "s#__SCRIPT__#$DIR/movix_drp.py#" \
    -e "s#__LOG__#$HOME/Library/Logs/movix-drp.log#" "$DIR/launchd/com.movix.drp.plist" > "$PLIST"
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "Installé. Config : $CFG/config.json  |  Logs : ~/Library/Logs/movix-drp.log"
