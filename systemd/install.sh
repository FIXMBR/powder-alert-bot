#!/usr/bin/env bash
# Installs or updates the timers. To remove them: systemctl --user disable --now stefan-snieg.timer stefan-snieg-inbox.timer
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ~/.config/systemd/user
cp stefan-snieg*.service stefan-snieg*.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now stefan-snieg.timer stefan-snieg-inbox.timer
systemctl --user list-timers 'stefan-snieg*' --no-pager
