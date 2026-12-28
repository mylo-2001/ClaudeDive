#!/bin/sh
# ClaudeDive is written for Windows. This reads which system you have. It installs nothing by itself:
# on macOS and Linux your own Claude Code can adapt the program, and it asks you before every step.
here="$(cd "$(dirname "$0")" && pwd)"
case "$(uname -s)" in
  Darwin) os="macOS" ;;
  Linux) os="Linux" ;;
  MINGW*|MSYS*|CYGWIN*) echo 'This is Windows: double click "Install ClaudeDive.cmd".'; exit 0 ;;
  *) os="$(uname -s)" ;;
esac
case "${LC_ALL:-${LANG:-en}}" in
  el*) a="Έχεις $os. Το ClaudeDive είναι γραμμένο για Windows και δεν έχει δοκιμαστεί εδώ."
       b="Το δικό σου Claude Code μπορεί να προσπαθήσει να το προσαρμόσει. Παίρνει ώρα και χρησιμοποιεί τον λογαριασμό σου. Να ξεκινήσει; [ν/Ο] "
       c="Λείπει το Claude Code: https://claude.com/claude-code" ;;
  fr*) a="Tu as $os. ClaudeDive est écrit pour Windows et n'a pas été testé ici."
       b="Ton Claude Code peut essayer de l'adapter. Cela prend du temps et utilise ton compte. Commencer ? [o/N] "
       c="Claude Code manque : https://claude.com/claude-code" ;;
  de*) a="Du hast $os. ClaudeDive ist für Windows geschrieben und wurde hier nicht getestet."
       b="Dein Claude Code kann versuchen, es anzupassen. Das dauert und nutzt dein Konto. Anfangen? [j/N] "
       c="Claude Code fehlt: https://claude.com/claude-code" ;;
  es*) a="Tienes $os. ClaudeDive está escrito para Windows y no se ha probado aquí."
       b="Tu Claude Code puede intentar adaptarlo. Lleva tiempo y usa tu cuenta. ¿Empezar? [s/N] "
       c="Falta Claude Code: https://claude.com/claude-code" ;;
  *) a="You have $os. ClaudeDive is written for Windows and was not tested here."
     b="Your own Claude Code can try to adapt it. That takes time and uses your account. Start? [y/N] "
     c="Claude Code is missing: https://claude.com/claude-code" ;;
esac
echo "$a"
command -v claude >/dev/null 2>&1 || { echo "$c"; exit 1; }
printf '%s' "$b"
read -r yes || exit 1
case "$yes" in
  y|Y|yes|Yes|YES|ν|Ν|ναι|Ναι|ΝΑΙ|nai|o|O|oui|Oui|j|J|ja|Ja|s|S|si|Si|sí|Sí|sim|Sim) cd "$here" && exec claude "Read CLAUDE.md and PORTING.md in this folder and adapt ClaudeDive to this computer as it says. Speak my language (${LANG:-en})." ;;
  *) exit 0 ;;
esac
