#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if ! python3 -c "import tkinter, ensurepip" 2>/dev/null; then
  if command -v pacman >/dev/null; then
    sudo pacman -Syu --needed python tk
  elif command -v apt >/dev/null; then
    sudo apt update
    sudo apt install -y python3 python3-venv python3-tk
  else
    echo "Instale o Python 3 e o Tk e rode novamente."; exit 1
  fi
fi
APP="$HOME/.local/share/buscaki"
mkdir -p "$APP" "$HOME/.local/share/applications"
cp main.py buscaki.png "$APP/"
python3 -m venv --clear "$APP/venv"
"$APP/venv/bin/pip" install customtkinter ddgs requests beautifulsoup4
cat > "$HOME/.local/share/applications/buscaki.desktop" <<FIM
[Desktop Entry]
Type=Application
Name=BuscaKi
Exec="$APP/venv/bin/python" "$APP/main.py"
Icon=$APP/buscaki.png
Terminal=false
Categories=Network;
FIM
echo "Pronto! Procure por BuscaKi no menu de aplicativos."
