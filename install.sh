#!/bin/sh
# ClaudeDive on Linux and Mac:  sh install.sh [-linux | -mac] [check | remove]
# Without -linux or -mac it finds the system itself. Only the files of that system are installed.
# Finds a Python that is new enough and starts the installer. That one shows what it would do and asks first.
here="$(cd "$(dirname "$0")" && pwd)" || exit 1
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) echo 'This is Windows: double click "Install ClaudeDive.cmd".'; exit 0 ;;
esac
for p in python3.14 python3.13 python3.12 python3.11 python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    exec "$p" "$here/app/scripts/unix_setup.py" "$@"
  fi
done
echo "ClaudeDive needs Python 3.11 or newer."
case "$(uname -s)" in
  Darwin) echo "Get it from https://www.python.org/downloads/ or with: brew install python" ;;
  *) echo "Get it from the software centre of your system, for example: sudo apt install python3 python3-venv" ;;
esac
exit 1
