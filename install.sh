#!/usr/bin/env bash
# Avatar Anything — One-Command Linux / macOS Installer
# Usage: curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
set -euo pipefail

REPO_URL="https://github.com/konradhanus/avatar-anything.git"
if [[ -f "./installer/setup_avatar_anything.py" ]]; then
  TARGET_DIR="$(pwd)"
else
  TARGET_DIR="$(pwd)/avatar-anything"
fi

echo ""
echo "=================================================================="
echo "  AVATAR ANYTHING  —  100% Local AI 3D Character Pipeline"
echo "  Flow Repo (Apache-2.0) · External Models Downloaded Separately"
echo "=================================================================="
echo ""

command -v git >/dev/null 2>&1 || { echo "Error: git is required." >&2; exit 1; }
PYTHON_BIN="$(command -v python3 || command -v python || true)"
[[ -n "$PYTHON_BIN" ]] || { echo "Error: Python 3.11+ is required." >&2; exit 1; }

if [[ ! -f "$TARGET_DIR/installer/setup_avatar_anything.py" ]]; then
  echo "[1/4] Cloning avatar-anything into $TARGET_DIR ..."
  git clone "$REPO_URL" "$TARGET_DIR"
fi
cd "$TARGET_DIR"

echo "[2/4] Creating isolated Python virtual environment (.venv) ..."
if [[ ! -x ".venv/bin/python" ]]; then
  "$PYTHON_BIN" -m venv .venv
fi

echo "[3/4] Installing lightweight orchestrator & MCP dependencies ..."
.venv/bin/python -m pip install --upgrade pip -q
.venv/bin/python -m pip install -r requirements.txt -q

if command -v npm >/dev/null 2>&1; then
  if [[ ! -f "runner/static/index.html" ]]; then
    echo "[3b/4] Building Studio Web UI (React + Three.js) ..."
    (cd runner/ui && npm install --no-audit --no-fund && npm run build)
  fi
else
  echo "[INFO] Node.js not found — install Node 20+ and run 'cd runner/ui && npm install && npm run build' for the Web UI."
fi

echo "[4/4] Launching Interactive GPU & License Profile Wizard ..."
exec .venv/bin/python installer/setup_avatar_anything.py
