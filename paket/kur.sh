#!/usr/bin/env bash
# KeyPaste kurulum — Linux (tek dosya binary)
#
#   curl -fsSL https://raw.githubusercontent.com/sonersimsek85-afk/keypaste/main/paket/kur.sh | bash
#   ya da elindeki binary ile:  ./kur.sh ./keypaste
#
# Yaptığı: binary'yi ~/.local/bin/keypaste'e koyar, systemd --user servisini kurar,
#          paneli 127.0.0.1:8789'da açar. Kasa: ~/.config/keypaste/anahtarlar.kasa.json
set -euo pipefail

HEDEF="${KEYPASTE_BIN:-$HOME/.local/bin/keypaste}"
SERVIS="$HOME/.config/systemd/user/keypaste.service"

kaynak="${1:-}"
if [[ -z "$kaynak" ]]; then
  echo "→ GitHub Releases'ten indiriliyor…"
  url=$(curl -fsSL https://api.github.com/repos/sonersimsek85-afk/keypaste/releases/latest \
        | grep -oE '"browser_download_url": *"[^"]*keypaste-linux[^"]*"' | head -1 | cut -d'"' -f4)
  [[ -n "$url" ]] || { echo "✗ release bulunamadı — binary yolunu argüman olarak ver: kur.sh ./keypaste" >&2; exit 1; }
  gecici=$(mktemp)
  curl -fsSL "$url" -o "$gecici"
  kaynak="$gecici"
fi

[[ -f "$kaynak" ]] || { echo "✗ dosya yok: $kaynak" >&2; exit 1; }

mkdir -p "$(dirname "$HEDEF")" "$HOME/.config/keypaste"
install -m 755 "$kaynak" "$HEDEF"
echo "✓ binary: $HEDEF"

mkdir -p "$(dirname "$SERVIS")"
cat > "$SERVIS" <<EOF
[Unit]
Description=KeyPaste — yerel API anahtarı kasası (127.0.0.1:8789)
After=network.target

[Service]
Type=simple
Environment=KEYPASTE_PORT=8789
ExecStart=$HEDEF
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now keypaste.service
sleep 2
systemctl --user is-active keypaste.service >/dev/null && echo "✓ servis çalışıyor"
echo "→ panel: http://127.0.0.1:8789"
echo
echo "Yeni makinede anahtarları geri almak için:"
echo "  git clone git@github.com:sonersimsek85-afk/keypaste-lilit.git ~/Belgeler/keypaste-lilit"
echo "  install -m 600 ~/Belgeler/keypaste-lilit/anahtarlar.kasa.json ~/.config/keypaste/"
echo "  systemctl --user restart keypaste.service   # sonra panelden master parolanı gir"
