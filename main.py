"""
main.py — Entry point bot music Telegram
Arsitektur: Pure Pyrogram (satu event loop dengan PyTgCalls)

Cara menjalankan:
  1. Copy .env.example → .env dan isi semua nilai
  2. python session_gen.py  (generate SESSION_STRING, lakukan sekali)
  3. pip install -r requirements.txt
  4. python main.py
"""

import asyncio
import logging
import os
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logging.getLogger("pyrogram").setLevel(logging.WARNING)
logging.getLogger("pytgcalls").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")


# ─────────────────────────────────────────────
# Handler: stream selesai → auto play next
# ─────────────────────────────────────────────
def setup_stream_end_handler(call_client, bot_client):
    from pytgcalls.types import StreamEnded

    @call_client.on_update()
    async def on_stream_ended(_, update):
        if isinstance(update, StreamEnded):
            chat_id = update.chat_id
            logger.info(f"[stream] Ended in chat {chat_id}, checking queue...")
            from bot.player import play_next, get_group, stop_progress_updater
            from bot.utils import build_now_playing_caption
            from bot.player import get_current_track
            import io

            gp = get_group(chat_id)
            stop_progress_updater(chat_id)

            if gp.queue:
                next_track = await play_next(chat_id)
                if next_track and gp.now_playing_msg:
                    # Update pesan lama atau kirim baru
                    try:
                        from bot.utils import create_now_playing_image, build_now_playing_caption
                        from bot.player import start_progress_updater
                        img = await create_now_playing_image(next_track.to_dict())
                        cap = build_now_playing_caption(next_track.to_dict())
                        if img:
                            sent = await bot_client.send_photo(
                                chat_id=chat_id,
                                photo=img,
                                caption=cap,
                            )
                        else:
                            sent = await bot_client.send_message(chat_id=chat_id, text=cap)
                        gp.now_playing_msg = sent
                        start_progress_updater(chat_id)
                    except Exception as e:
                        logger.error(f"[stream_end] auto-play notify error: {e}")
            else:
                gp.playing = False
                gp.current = None
                gp.now_playing_msg = None
                logger.info(f"[stream] Queue habis di chat {chat_id}.")


# ─────────────────────────────────────────────
# Setup command handlers via Pyrogram filters
# ─────────────────────────────────────────────
def setup_pyrogram_handlers(bot_client, call_client):
    """Register command handlers langsung ke Pyrogram bot client."""
    from pyrogram import filters
    from bot.handlers import register_all

    register_all(bot_client, call_client)


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────
async def main():
    api_id = os.getenv("API_ID", "")
    api_hash = os.getenv("API_HASH", "")
    session = os.getenv("SESSION_STRING", "")

    if not BOT_TOKEN:
        logger.error("❌ BOT_TOKEN belum diisi di file .env!")
        return
    if not api_id or not api_hash:
        logger.error("❌ API_ID atau API_HASH belum diisi di .env!")
        return
    if not session:
        logger.error("❌ SESSION_STRING belum diisi! Jalankan: python session_gen.py")
        return

    logger.info("🚀 Starting Telegram Music Bot...")

    from bot.client import pyro_client, bot_client, call_client

    # Setup handlers (Pyrogram-based, bukan python-telegram-bot)
    setup_pyrogram_handlers(bot_client, call_client)
    setup_stream_end_handler(call_client, bot_client)

    # Start semua client di event loop yang SAMA
    logger.info("🔌 Connecting userbot (Pyrogram)...")
    await pyro_client.start()
    me = await pyro_client.get_me()
    logger.info(f"✅ Userbot: {me.first_name} (@{me.username})")

    logger.info("🤖 Connecting bot (Pyrogram Bot)...")
    await bot_client.start()
    bot_me = await bot_client.get_me()
    logger.info(f"✅ Bot: {bot_me.first_name} (@{bot_me.username})")

    # Set command suggestions
    from pyrogram.types import BotCommand
    commands = [
        BotCommand("play",    "▶️ Putar lagu — ketik judul atau link YouTube"),
        BotCommand("skip",    "⏭ Skip ke lagu berikutnya dalam queue"),
        BotCommand("stop",    "⏹ Stop musik dan bot leave voice chat"),
        BotCommand("pause",   "⏸ Jeda musik yang sedang diputar"),
        BotCommand("resume",  "▶️ Lanjutkan musik yang di-pause"),
        BotCommand("queue",   "📋 Lihat daftar antrian lagu"),
        BotCommand("current", "🎵 Info lagu yang sedang diputar"),
        BotCommand("np",      "🎵 Now Playing — sama dengan /current"),
        BotCommand("help",    "❓ Panduan lengkap cara menggunakan bot"),
    ]
    await bot_client.set_bot_commands(commands)
    logger.info("✅ Command suggestions terdaftar!")

    logger.info("📡 Starting PyTgCalls...")
    await call_client.start()
    logger.info("✅ PyTgCalls siap!")

    logger.info("=" * 55)
    logger.info("🎵  Music Bot AKTIF! Ketik /help di grup Telegram.")
    logger.info("    Tekan Ctrl+C untuk stop.")
    logger.info("=" * 55)

    # Keep running
    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        logger.info("🛑 Shutting down...")
        try:
            await call_client.stop()
        except Exception:
            pass
        await bot_client.stop()
        await pyro_client.stop()
        logger.info("✅ Bot berhenti.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot dihentikan oleh user.")
