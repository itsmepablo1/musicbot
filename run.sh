#!/bin/bash
# ============================================================
# run.sh — Jalankan / Restart bot di VPS menggunakan screen
# ============================================================
# Cara pakai:
#   ./run.sh          → start / restart bot
#   ./run.sh stop     → stop bot
#   ./run.sh log      → lihat log realtime
#   ./run.sh status   → cek status bot

SESSION_NAME="musicbot"

start_bot() {
    echo "[*] Stopping old session (if any)..."
    screen -S "$SESSION_NAME" -X quit 2>/dev/null || true
    sleep 1

    echo "[*] Pulling latest code from Git..."
    git pull origin main 2>/dev/null || git pull origin master 2>/dev/null || echo "[!] Git pull skipped."

    echo "[*] Starting bot in screen session: $SESSION_NAME"
    screen -dmS "$SESSION_NAME" bash -c "
        echo '--- Bot started at: '\$(date) '---';
        python3 main.py 2>&1 | tee -a bot.log;
        echo '--- Bot exited at: '\$(date) '---';
        exec bash
    "
    sleep 2

    if screen -list | grep -q "$SESSION_NAME"; then
        echo "[OK] Bot berjalan! Screen session: $SESSION_NAME"
        echo ""
        echo "  Lihat log  : ./run.sh log"
        echo "  Stop bot   : ./run.sh stop"
        echo "  Detach     : Ctrl+A lalu D"
    else
        echo "[ERR] Bot gagal start. Cek log: cat bot.log"
    fi
}

stop_bot() {
    echo "[*] Stopping bot..."
    screen -S "$SESSION_NAME" -X quit 2>/dev/null && echo "[OK] Bot dihentikan." || echo "[!] Bot tidak sedang berjalan."
}

show_log() {
    echo "[*] Menampilkan log (Ctrl+C untuk keluar)..."
    screen -S "$SESSION_NAME" -r 2>/dev/null || tail -f bot.log
}

show_status() {
    if screen -list | grep -q "$SESSION_NAME"; then
        echo "[ON]  Bot sedang berjalan (screen: $SESSION_NAME)"
    else
        echo "[OFF] Bot tidak berjalan"
    fi
}

case "$1" in
    stop)   stop_bot ;;
    log)    show_log ;;
    status) show_status ;;
    *)      start_bot ;;
esac
