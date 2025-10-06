#!/usr/bin/env bash
set -euo pipefail
VENV="${HOME}/.venvs/lcd"
UNIT="${HOME}/.config/systemd/user/lcd-qubes.service"

echo "[+] Creating venv at ${VENV}"
python3 -m venv "${VENV}"
source "${VENV}/bin/activate"
pip install -U pip wheel

echo "[+] Installing lcd-qubes from PyPI (and deps)"
pip install -e .

echo "[+] Installing systemd user unit"
mkdir -p "$(dirname "${UNIT}")"
install -m 0644 "$(dirname "$0")/systemd/lcd-qubes.service" "${UNIT}"

echo "[+] Enabling user service"
systemctl --user daemon-reload
systemctl --user enable --now lcd-qubes.service
