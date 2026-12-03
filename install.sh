#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="$HOME/.local/bin"
TARGET_PATH="$TARGET_DIR/syshealth"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${1:-}" == "--uninstall" ]]; then
    if [[ -e "$TARGET_PATH" || -L "$TARGET_PATH" ]]; then
        rm -f "$TARGET_PATH"
        echo "Removed $TARGET_PATH"
    else
        echo "syshealth is not installed at $TARGET_PATH"
    fi
    exit 0
fi

mkdir -p "$TARGET_DIR"
cp "$SCRIPT_DIR/syshealth.py" "$TARGET_PATH"
chmod +x "$TARGET_PATH"
echo "Installed syshealth -> $TARGET_PATH"

case ":$PATH:" in
    *":$TARGET_DIR:"*) ;;
    *) echo "Note: add $TARGET_DIR to your PATH if 'syshealth' isn't found." ;;
esac
