#!/bin/bash
# ============================================================
# deploy.sh — Setup awal di VPS (jalankan SEKALI)
# ============================================================
# Cara pakai di VPS:
#   chmod +x deploy.sh
#   ./deploy.sh

set -e

echo "========================================"
echo "  Bot Music — VPS Initial Setup"
echo "========================================"

# 1. Update & install system dependencies
echo "[1/5] Installing system packages..."
apt-get update -y
apt-get install -y python3 python3-pip python3-venv ffmpeg git screen

# 2. Cek ffmpeg
echo "[2/5] Checking FFmpeg..."
ffmpeg -version | head -n 1

# 3. Install Python dependencies
echo "[3/5] Installing Python packages..."
pip3 install -r requirements.txt

# 4. Buat file .env jika belum ada
if [ ! -f ".env" ]; then
    echo "[4/5] Creating .env from template..."
    cp .env.example .env
    echo ""
    echo "  >> PENTING: Edit file .env dan isi:"
    echo "     BOT_TOKEN, API_ID, API_HASH, SESSION_STRING"
    echo "     nano .env"
    echo ""
else
    echo "[4/5] .env sudah ada, skip."
fi

# 5. Buat script jalankan bot
echo "[5/5] Setup selesai!"
echo ""
echo "========================================"
echo "  Langkah selanjutnya:"
echo "  1. nano .env  (isi konfigurasi)"
echo "  2. ./run.sh   (jalankan bot)"
echo "========================================"
