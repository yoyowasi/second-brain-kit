#!/usr/bin/env bash
# Installs second-brain for Claude Code and/or Codex (and optionally Antigravity): skill, hooks, settings, rules copies.
# It finds Python 3.9+ and runs tools/setup.py, which detects your setup, asks a few questions, shows what will
# change, applies it, and moves existing learned rules into the vault.
# Usage: bash install.sh [--yes] [--codex] [--antigravity] [--all] [--remove] [--agents claude,codex]
#        [--model-backend claude|codex] [--model NAME] [--vault DIR]
# --yes answers no questions (defaults: previous ~/.second-brain/config.json values, then detected values).
# --codex installs the Codex part even if Codex was not detected. --antigravity also copies the skill to ~/.gemini.
# --all is --codex --antigravity. --remove only unregisters the hooks (files are never deleted).
# Personal settings live in ~/.second-brain/ (config.json, local.md). Files are edited only after a .bak-<timestamp> copy.
set -euo pipefail

kit="$(cd "$(dirname "$0")" && pwd)"
action=install
flags=()
while [ $# -gt 0 ]; do
  case "$1" in
    --codex|--antigravity|--all|--yes) flags+=("$1") ;;
    --agents=*|--model=*|--model-backend=*|--vault=*) flags+=("${1%%=*}" "${1#*=}") ;;
    --agents|--model|--model-backend|--vault)
      [ $# -ge 2 ] || { echo "Missing value for $1" >&2; exit 1; }
      flags+=("$1" "$2"); shift ;;
    --remove) action=remove ;;
    *) echo "Unknown option: $1 (use --yes, --codex, --antigravity, --all, --remove, --agents, --model, --model-backend, --vault)" >&2; exit 1 ;;
  esac
  shift
done

py=python3; python3 -c "" 2>/dev/null || py=python   # Windows Git Bash: python3 may be a Store alias
"$py" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' ||
  { echo "Python 3.9+ not found as $py. Install it and run again." >&2; exit 1; }

# stdin stays attached so the questions work in a real terminal
"$py" "$kit/tools/setup.py" "$action" --python "$py" --home "$HOME" --claude-dir "$HOME/.claude" ${flags[@]+"${flags[@]}"}
