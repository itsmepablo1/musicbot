#!/bin/bash
# ============================================================
# run.sh — Kelola bot (auto pilih systemd atau screen)
# ============================================================
# ./run.sh              → start/restart + git pull
# ./run.sh stop         → stop bot
# ./run.sh restart      → restart bot
# ./run.sh log          → lihat log live
# ./run.sh status       → cek status

SERVICE_NAME="musicbot"
SCREEN_NAME="musicbot"
BOT_DIR="$(pwd)"
PYTHON="$BOT_DIR/venv/bin/python3"

# Fallback ke system python jika venv belum ada
if [ ! -f "$PYTHON" ]; then
    PYTHON=$(which python3)
fi

is_service_installed() {
    systemctl list-unit-files 2>/dev/null | grep -q "^${SERVICE_NAME}.service"
}

pull_latest() {
    echo "[*] Pulling latest code..."
    git pull origin main 2>/dev/null || git pull origin master 2>/dev/null || echo "[!] Git pull skipped."
}

# ── Mode SYSTEMD ──────────────────────────────────────────
run_systemd() {
    case "$1" in
        stop)
            systemctl stop "$SERVICE_NAME" && echo "[OK] Bot dihentikan." || echo "[ERR] Gagal."
            ;;
        restart)
            pull_latest
            systemctl restart "$SERVICE_NAME"
            sleep 2
            systemctl is-active "$SERVICE_NAME" > /dev/null && echo "[OK] Bot di-restart!" || echo "[ERR] Cek: journalctl -u $SERVICE_NAME -n 20"
            ;;
        log)
            journalctl -u "$SERVICE_NAME" -f
            ;;
        status)
            systemctl status "$SERVICE_NAME" --no-pager -l
            ;;
        *)
            pull_latest
            systemctl restart "$SERVICE_NAME"
            sleep 2
            STATUS=$(systemctl is-active "$SERVICE_NAME")
            [ "$STATUS" = "active" ] && echo "[OK] Bot berjalan! Log: journalctl -u $SERVICE_NAME -f" || echo "[ERR] journalctl -u $SERVICE_NAME -n 30"
            ;;
    esac
}

# ── Mode SCREEN ────────────────────────────────────────────
run_screen() {
    case "$1" in
        stop)
            screen -S "$SCREEN_NAME" -X quit 2>/dev/null && echo "[OK] Bot dihentikan." || echo "[!] Tidak berjalan."
            ;;
        log)
            screen -S "$SCREEN_NAME" -r 2>/dev/null || tail -f bot.log
            ;;
        status)
            screen -list | grep -q "$SCREEN_NAME" && echo "[ON] Bot berjalan (screen)" || echo "[OFF] Bot mati"
            ;;
        *)
            screen -S "$SCREEN_NAME" -X quit 2>/dev/null || true
            sleep 1
            pull_latest
            screen -dmS "$SCREEN_NAME" bash -c "$PYTHON main.py 2>&1 | tee -a bot.log; exec bash"
            sleep 2
            screen -list | grep -q "$SCREEN_NAME" && echo "[OK] Bot berjalan! (screen -r $SCREEN_NAME untuk attach)" || echo "[ERR] Cek bot.log"
            ;;
    esac
}

# ── Main ───────────────────────────────────────────────────
if is_service_installed; then
    echo "[*] Mode: systemd"
    run_systemd "$1"
else
    echo "[*] Mode: screen (setup systemd dengan ./setup_service.sh)"
    run_screen "$1"
fi
