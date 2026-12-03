#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="$HOME/.local/bin"

mkdir -p "$TARGET_DIR"
chmod +x "$REPO_DIR/syshealth.py"
ln -sf "$REPO_DIR/syshealth.py" "$TARGET_DIR/syshealth"

echo "Installed syshealth -> $TARGET_DIR/syshealth"
if [[ ":$PATH:" != *":$TARGET_DIR:"* ]]; then
    echo "Note: Add 'export PATH=\"\$HOME/.local/bin:\$PATH\"' to your ~/.bashrc"
fi
