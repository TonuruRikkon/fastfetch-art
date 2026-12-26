#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"
APP_DIR="${HOME}/.local/share/applications"

mkdir -p "${BIN_DIR}" "${APP_DIR}"
chmod +x "${SCRIPT_DIR}/run.sh" "${SCRIPT_DIR}/app.py"

cat > "${BIN_DIR}/fastfetch-art" <<EOF
#!/usr/bin/env bash
exec "${SCRIPT_DIR}/run.sh" "\$@"
EOF
chmod +x "${BIN_DIR}/fastfetch-art"

cat > "${APP_DIR}/fastfetch-art.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Fastfetch Art Studio
Comment=Convert images to text art and apply to Fastfetch
Exec="${SCRIPT_DIR}/run.sh" %f
Icon=image-x-generic
Terminal=false
Categories=Graphics;
Keywords=fastfetch;ascii;art;image;text;terminal;
MimeType=image/png;image/jpeg;image/webp;image/gif;image/bmp;image/svg+xml;
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true
fi

echo "Installed Fastfetch Art Studio!"
echo "- Terminal command: fastfetch-art"
echo "- App launcher entry: Fastfetch Art Studio"
