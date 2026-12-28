#!/usr/bin/env bash
# What every Ghostty terminal runs. The quick terminal gets the switcher, a window
# the switcher opened gets its session, and any other window gets plain Zellij.
set -euo pipefail

quick=${GHOSTTY_QUICK_TERMINAL:-} session=${SWITCHER_SESSION:-}
# Zellij would pass these on to every pane.
unset GHOSTTY_QUICK_TERMINAL SWITCHER_SESSION

if [[ -n $quick ]]; then
  # Folders to list as projects. The star is the name shown.
  export SWITCHER_PROJECTS="$HOME/code/*"
  # Where sessions made with ctrl+n start. Without it, your home folder.
  # export SWITCHER_DIR="$HOME/code"
  exec switcher
elif [[ -z $session ]]; then
  exec zellij
fi

# The switcher finds a session's window by its title, which Zellij sets only later.
printf '\e]2;%s\a' "$session"
exec zellij attach --create "$session"
