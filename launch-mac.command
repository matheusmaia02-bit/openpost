#!/bin/bash
# Use only well-known installation folders. Do not depend on Terminal's PATH.
set -eu
here="$(cd "$(dirname "$0")" && pwd -P)"
if [ -d "$here/../Resources/openpost" ]; then
  cd "$here/../Resources"
else
  cd "$here"
fi
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
for interpreter in /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12 \
  /opt/homebrew/opt/python@3.12/bin/python3.12 /usr/local/opt/python@3.12/bin/python3.12 \
  /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
  /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [ -x "$interpreter" ] && "$interpreter" -I -B -c 'import sys, tkinter; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
    exec "$interpreter" -I -B -c 'import sys,os; sys.path.insert(0,os.getcwd()); from openpost.gui import main; main([p for p in sys.argv[1:] if not p.startswith("-psn_")])' "$@"
  fi
done
/usr/bin/osascript -e 'display alert "OpenPost" message "Instale o Python 3.12 com Tk e o FFmpeg. Veja o guia LEIA-ME incluído no pacote." as critical'
exit 1
