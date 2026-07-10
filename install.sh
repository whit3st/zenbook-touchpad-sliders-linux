#!/usr/bin/env bash
# Install the asus-edge touchpad edge-zone daemon as a systemd service.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "run with sudo: sudo ./install.sh" >&2
  exit 1
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> installing daemon to /usr/local/bin/asus-edge"
install -m755 "$here/asus-edge" /usr/local/bin/asus-edge

echo "==> installing systemd unit"
install -m644 "$here/asus-edge.service" /etc/systemd/system/asus-edge.service

echo "==> ensuring uinput loads at boot"
echo uinput > /etc/modules-load.d/uinput.conf
modprobe uinput || true

echo "==> enabling + starting service"
systemctl daemon-reload
systemctl enable --now asus-edge.service

echo
systemctl --no-pager status asus-edge.service | head -6 || true
echo
echo "done. watch it with:  journalctl -u asus-edge -f"
echo "if volume/brightness don't respond, add the WM keybindings from the README."
