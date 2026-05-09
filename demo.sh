#!/bin/bash
# AutoApply Demo Script
# Usage: bash demo.sh [--dry-run]
#
# Before running:
# 1. cp .env.example .env && edit .env (or export ANTHROPIC_API_KEY=...)
# 2. Make sure Chrome is open and you're logged into LinkedIn

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON="$HOME/.pyenv/versions/3.11.8/bin/python3"
PYENV_BIN="$HOME/.pyenv/versions/3.11.8/bin"

# Add pyenv bin to PATH so browser-harness script is accessible
export PATH="$PYENV_BIN:$PATH"

# Fallback to system python3 if pyenv not found
if ! "$PYTHON" --version &>/dev/null 2>&1; then
    PYTHON=$(which python3)
fi

echo ""
echo "╔══════════════════════════════════════╗"
echo "║       AutoApply — Hackathon Demo      ║"
echo "║   AI Job Application Agent by ARA    ║"
echo "╚══════════════════════════════════════╝"
echo ""

# Check API key
if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "❌ ANTHROPIC_API_KEY not set"
    echo "   cp .env.example .env and set ANTHROPIC_API_KEY, or export it"
    exit 1
fi

echo "✅ API key found"

# Run setup first (installs deps if needed)
echo ""
echo "🔧 Running setup..."
$PYTHON setup.py

echo ""
echo "🚀 Starting AutoApply..."
echo ""

# Pass any args through (e.g. --dry-run)
$PYTHON main.py --resume sample_resume.txt "$@"
