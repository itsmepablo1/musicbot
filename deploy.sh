#!/bin/bash
# ============================================================
# deploy.sh — Setup awal di VPS (jalankan SEKALI)
# ============================================================

set -e

echo "========================================"
echo "  Bot Music — VPS Initial Setup"
echo "========================================"

# 1. Update & install system dependencies
echo "[1/5] Installing system packages..."
apt-get update -y
apt-get install -y python3 python3-pip python3-venv python3-full ffmpeg git screen

# 2. Cek ffmpeg
echo "[2/5] Checking FFmpeg..."
ffmpeg -version | head -n 1

# 3. Buat virtual environment
echo "[3/5] Creating Python virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "      [OK] venv dibuat."
else
    echo "      [OK] venv sudah ada."
fi

# 4. Install packages ke dalam venv
echo "[4/5] Installing Python packages into venv..."
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt

# 5. Buat file .env jika belum ada
if [ ! -f ".env" ]; then
    echo "[5/5] Creating .env from template..."
    cp .env.example .env
    echo ""
    echo "  >> PENTING: Edit file .env dan isi:"
    echo "     BOT_TOKEN, API_ID, API_HASH, SESSION_STRING"
    echo "     nano .env"
else
    echo "[5/5] .env sudah ada, skip."
fi

echo ""
echo "========================================"
echo "  Setup selesai! Langkah selanjutnya:"
echo "  1. nano .env            (isi konfigurasi)"
echo "  2. ./setup_service.sh   (install systemd)"
echo "     ATAU"
echo "  2. ./run.sh             (jalankan via screen)"
echo "========================================"
