#!/bin/bash
# ============================================================
# run.sh — Kelola bot (otomatis pilih systemd atau screen)
# ============================================================
# Cara pakai:
#   ./run.sh              → start / restart bot
#   ./run.sh stop         → stop bot
#   ./run.sh restart      → restart bot
#   ./run.sh log          → lihat log realtime
#   ./run.sh status       → cek status

SERVICE_NAME="musicbot"

# Cek apakah systemd service sudah terpasang
is_service_installed() {
    systemctl list-unit-files 2>/dev/null | grep -q "^${SERVICE_NAME}.service"
}

# ── Mode SYSTEMD ──────────────────────────────────────────
run_systemd() {
    case "$1" in
        stop)
            echo "[*] Stopping service..."
            systemctl stop "$SERVICE_NAME" && echo "[OK] Bot dihentikan." || echo "[ERR] Gagal stop."
            ;;
        restart)
            echo "[*] Pulling latest code..."
            git pull origin main 2>/dev/null || git pull origin master 2>/dev/null || true
            echo "[*] Restarting service..."
            systemctl restart "$SERVICE_NAME"
            sleep 2
            systemctl is-active "$SERVICE_NAME" > /dev/null && echo "[OK] Bot di-restart!" || echo "[ERR] Restart gagal."
            ;;
        log)
            echo "[*] Log realtime (Ctrl+C untuk keluar)..."
            journalctl -u "$SERVICE_NAME" -f
            ;;
        status)
            systemctl status "$SERVICE_NAME" --no-pager
            ;;
        *)
            # Default: pull + restart
            echo "[*] Pulling latest code from Git..."
            git pull origin main 2>/dev/null || git pull origin master 2>/dev/null || true
            echo "[*] Restarting service..."
            systemctl restart "$SERVICE_NAME"
            sleep 2
            STATUS=$(systemctl is-active "$SERVICE_NAME")
            if [ "$STATUS" = "active" ]; then
                echo "[OK] Bot berjalan via systemd!"
                echo "     Log: journalctl -u $SERVICE_NAME -f"
            else
                echo "[ERR] Bot gagal start. Cek: journalctl -u $SERVICE_NAME -n 30"
            fi
            ;;
    esac
}

# ── Mode SCREEN (fallback jika systemd belum setup) ────────
run_screen() {
    SCREEN_NAME="musicbot"
    case "$1" in
        stop)
            screen -S "$SCREEN_NAME" -X quit 2>/dev/null && echo "[OK] Bot dihentikan." || echo "[!] Bot tidak berjalan."
            ;;
        log)
            screen -S "$SCREEN_NAME" -r 2>/dev/null || tail -f bot.log
            ;;
        status)
            screen -list | grep -q "$SCREEN_NAME" && echo "[ON] Bot berjalan (screen)" || echo "[OFF] Bot tidak berjalan"
            ;;
        *)
            screen -S "$SCREEN_NAME" -X quit 2>/dev/null || true
            sleep 1
            git pull origin main 2>/dev/null || git pull origin master 2>/dev/null || true
            screen -dmS "$SCREEN_NAME" bash -c "python3 main.py 2>&1 | tee -a bot.log; exec bash"
            sleep 2
            screen -list | grep -q "$SCREEN_NAME" && echo "[OK] Bot berjalan via screen!" || echo "[ERR] Gagal start."
            ;;
    esac
}

# ── Entry point ────────────────────────────────────────────
if is_service_installed; then
    echo "[*] Mode: systemd service"
    run_systemd "$1"
else
    echo "[*] Mode: screen (belum setup systemd, jalankan ./setup_service.sh)"
    run_screen "$1"
fi
