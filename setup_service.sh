#!/bin/bash
# ============================================================
# setup_service.sh — Install bot sebagai systemd service
# Jalankan setelah deploy.sh
# ============================================================

set -e

BOT_DIR="$(pwd)"
SERVICE_NAME="musicbot"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
PYTHON_PATH="$BOT_DIR/venv/bin/python3"

echo "========================================"
echo "  Bot Music — Systemd Service Setup"
echo "========================================"
echo ""

# Cek venv
if [ ! -f "$PYTHON_PATH" ]; then
    echo "[ERR] venv belum dibuat! Jalankan dulu: ./deploy.sh"
    exit 1
fi

# Cek .env
if [ ! -f "$BOT_DIR/.env" ]; then
    echo "[ERR] File .env belum ada! Jalankan: cp .env.example .env && nano .env"
    exit 1
fi

echo "[*] Bot directory : $BOT_DIR"
echo "[*] Python path   : $PYTHON_PATH"
echo ""

# Buat service file
echo "[*] Membuat: $SERVICE_FILE"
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

echo "[*] Reload systemd..."
systemctl daemon-reload

echo "[*] Enable service (auto-start saat reboot)..."
systemctl enable "$SERVICE_NAME"

echo "[*] Start service..."
systemctl start "$SERVICE_NAME"

sleep 3

STATUS=$(systemctl is-active "$SERVICE_NAME")
echo ""
echo "========================================"
if [ "$STATUS" = "active" ]; then
    echo "[OK] Bot AKTIF sebagai systemd service!"
    echo ""
    echo "  Perintah penting:"
    echo "  ./run.sh              — restart + pull terbaru"
    echo "  ./run.sh stop         — stop bot"
    echo "  ./run.sh status       — cek status"
    echo "  ./run.sh log          — lihat log live"
else
    echo "[ERR] Service status: $STATUS"
    echo "      Lihat error: journalctl -u $SERVICE_NAME -n 30"
fi
echo "========================================"
