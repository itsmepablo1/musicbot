#!/bin/bash
# ============================================================
# setup_service.sh — Install bot sebagai systemd service
# Jalankan SEKALI di VPS setelah deploy.sh
# ============================================================
# Cara pakai:
#   chmod +x setup_service.sh
#   ./setup_service.sh

set -e

BOT_DIR="$(pwd)"
SERVICE_NAME="musicbot"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
PYTHON_PATH=$(which python3)

echo "========================================"
echo "  Bot Music — Systemd Service Setup"
echo "========================================"
echo ""
echo "[*] Bot directory : $BOT_DIR"
echo "[*] Python path   : $PYTHON_PATH"
echo ""

# Pastikan .env sudah ada dan terisi
if [ ! -f "$BOT_DIR/.env" ]; then
    echo "[ERR] File .env belum ada!"
    echo "      Jalankan dulu: cp .env.example .env && nano .env"
    exit 1
fi

if grep -q "SESSION_STRING=$" "$BOT_DIR/.env" || ! grep -q "SESSION_STRING=" "$BOT_DIR/.env"; then
    echo "[WARN] SESSION_STRING kosong di .env!"
    echo "       Isi dulu: nano .env"
fi

# Buat file service dengan path dinamis
echo "[*] Membuat service file: $SERVICE_FILE"
cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=Telegram Music Bot
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=$BOT_DIR
ExecStart=$PYTHON_PATH $BOT_DIR/main.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=$SERVICE_NAME
EnvironmentFile=$BOT_DIR/.env

[Install]
WantedBy=multi-user.target
EOF

echo "[*] Reload systemd daemon..."
systemctl daemon-reload

echo "[*] Enable service (auto-start saat reboot)..."
systemctl enable "$SERVICE_NAME"

echo "[*] Start service..."
systemctl start "$SERVICE_NAME"

sleep 2

# Cek status
STATUS=$(systemctl is-active "$SERVICE_NAME")
echo ""
echo "========================================"
if [ "$STATUS" = "active" ]; then
    echo "[OK] Bot berjalan sebagai systemd service!"
    echo ""
    echo "  Perintah yang berguna:"
    echo "  systemctl status $SERVICE_NAME   — cek status"
    echo "  systemctl restart $SERVICE_NAME  — restart bot"
    echo "  systemctl stop $SERVICE_NAME     — stop bot"
    echo "  journalctl -u $SERVICE_NAME -f   — lihat log live"
    echo "  journalctl -u $SERVICE_NAME -n 50 — 50 baris log terakhir"
else
    echo "[ERR] Service status: $STATUS"
    echo "      Cek error: journalctl -u $SERVICE_NAME -n 30"
fi
echo "========================================"
