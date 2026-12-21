#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null; then
  echo "Python 3.10+ is required. See README.pt-BR.md."
  read -r -p "Press Return to close."
  exit 1
fi
python3 -m openpost gui
status=$?
if [ "$status" -ne 0 ]; then
  echo "OpenPost could not start. See README.pt-BR.md."
  read -r -p "Press Return to close."
fi
exit "$status"
