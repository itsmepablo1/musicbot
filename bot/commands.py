"""
bot/commands.py — Handler semua command Telegram music bot
"""

import asyncio
import io
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    CallbackQueryHandler,
)
from telegram.constants import ParseMode

from bot.player import (
    resolve_track,
    play_track,
    add_to_queue,
    play_next,
    skip_track,
    stop_player,
    pause_player,
    resume_player,
    get_current_track,
    get_queue,
    get_group,
    is_playing,
    is_paused,
    start_progress_updater,
    stop_progress_updater,
)
from bot.utils import (
    build_now_playing_caption,
    build_queue_caption,
    create_now_playing_image,
    format_duration,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Helper: kirim pesan now playing dengan gambar
# ─────────────────────────────────────────────
async def send_now_playing(update: Update, context: ContextTypes.DEFAULT_TYPE, track, chat_id: int):
    caption = build_now_playing_caption(track.to_dict())

    # Keyboard kontrol
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⏸ Pause", callback_data=f"pause:{chat_id}"),
            InlineKeyboardButton("⏭ Skip", callback_data=f"skip:{chat_id}"),
            InlineKeyboardButton("⏹ Stop", callback_data=f"stop:{chat_id}"),
        ],
        [
            InlineKeyboardButton("📋 Queue", callback_data=f"queue:{chat_id}"),
            InlineKeyboardButton("🔄 Resume", callback_data=f"resume:{chat_id}"),
        ],
    ])

    # Coba buat gambar card
    img_bytes = await create_now_playing_image(track.to_dict())

    try:
        if img_bytes:
            msg = await update.message.reply_photo(
                photo=io.BytesIO(img_bytes),
                caption=caption,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=keyboard,
            )
        else:
            msg = await update.message.reply_text(
                caption,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=keyboard,
            )
        # Simpan referensi pesan untuk update progress bar
        gp = get_group(chat_id)
        gp.now_playing_msg = msg
        return msg
    except Exception as e:
        logger.error(f"send_now_playing error: {e}")


# ─────────────────────────────────────────────
# /play <judul atau URL>
# ─────────────────────────────────────────────
async def cmd_play(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "❓ **Cara pakai:**\n"
            "`/play <judul lagu>` atau\n"
            "`/play <link YouTube>`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    chat_id = update.effective_chat.id
    user = update.effective_user
    requested_by = f"@{user.username}" if user.username else user.full_name
    query = " ".join(context.args)

    # Kirim pesan loading
    loading_msg = await update.message.reply_text(
        f"🔍 Mencari: **{query}**...",
        parse_mode=ParseMode.MARKDOWN,
    )

    try:
        # Resolve track (yt-dlp, tanpa download)
        track = await resolve_track(query, requested_by)

        currently_playing = is_playing(chat_id)

        if currently_playing:
            # Sudah ada musik → masukkan ke queue
            pos = await add_to_queue(chat_id, track)
            await loading_msg.edit_text(
                f"✅ **Ditambahkan ke queue** (posisi #{pos})\n\n"
                f"🎵 {track.title}\n"
                f"⏱ {format_duration(track.duration)}",
                parse_mode=ParseMode.MARKDOWN,
            )
        else:
            # Belum ada musik → langsung play
            # ⚠️ Jalankan play_track DULU sebelum delete loading_msg
            # supaya error VC masih bisa ditampilkan ke user
            await loading_msg.edit_text("📡 Menghubungkan ke Voice Chat...")
            await play_track(chat_id, track)
            await loading_msg.delete()
            msg = await send_now_playing(update, context, track, chat_id)
            if msg:
                start_progress_updater(chat_id)

    except ValueError as e:
        await loading_msg.edit_text(str(e), parse_mode=ParseMode.MARKDOWN)
    except RuntimeError as e:
        await loading_msg.edit_text(str(e), parse_mode=ParseMode.MARKDOWN)
    except Exception as e:
        logger.error(f"cmd_play error: {e}")
        await loading_msg.edit_text(f"❌ Terjadi error:\n`{e}`", parse_mode=ParseMode.MARKDOWN)


# ─────────────────────────────────────────────
# /skip
# ─────────────────────────────────────────────
async def cmd_skip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    if not is_playing(chat_id):
        await update.message.reply_text("❌ Tidak ada musik yang sedang diputar.")
        return

    next_track = await skip_track(chat_id)
    if next_track:
        await update.message.reply_text("⏭ Skipped! Memutar lagu berikutnya...")
        msg = await send_now_playing(update, context, next_track, chat_id)
        if msg:
            start_progress_updater(chat_id)
    else:
        await update.message.reply_text("⏹ Queue habis. Musik selesai.")


# ─────────────────────────────────────────────
# /stop
# ─────────────────────────────────────────────
async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    if not is_playing(chat_id):
        await update.message.reply_text("❌ Tidak ada musik yang sedang diputar.")
        return

    await stop_player(chat_id)  # sudah include stop_progress_updater
    await update.message.reply_text("⏹ Musik dihentikan. Bot leave voice chat.")


# ─────────────────────────────────────────────
# /pause
# ─────────────────────────────────────────────
async def cmd_pause(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    if not is_playing(chat_id):
        await update.message.reply_text("❌ Tidak ada musik yang sedang diputar.")
        return

    if is_paused(chat_id):
        await update.message.reply_text("⏸ Musik sudah dalam keadaan pause.")
        return

    await pause_player(chat_id)
    await update.message.reply_text("⏸ Musik di-pause.")


# ─────────────────────────────────────────────
# /resume
# ─────────────────────────────────────────────
async def cmd_resume(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    if not is_playing(chat_id):
        await update.message.reply_text("❌ Tidak ada musik yang sedang diputar.")
        return

    if not is_paused(chat_id):
        await update.message.reply_text("▶️ Musik sedang berjalan.")
        return

    await resume_player(chat_id)
    await update.message.reply_text("▶️ Musik dilanjutkan.")


# ─────────────────────────────────────────────
# /queue
# ─────────────────────────────────────────────
async def cmd_queue(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    current = get_current_track(chat_id)
    queue = get_queue(chat_id)

    caption = build_queue_caption(
        [t.to_dict() for t in queue],
        current.to_dict() if current else None,
    )
    await update.message.reply_text(caption, parse_mode=ParseMode.MARKDOWN)


# ─────────────────────────────────────────────
# /current — Info lagu yang sedang diputar
# ─────────────────────────────────────────────
async def cmd_current(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    track = get_current_track(chat_id)

    if not track:
        await update.message.reply_text("❌ Tidak ada musik yang sedang diputar.")
        return

    img_bytes = await create_now_playing_image(track.to_dict())
    caption = build_now_playing_caption(track.to_dict())

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⏸ Pause", callback_data=f"pause:{chat_id}"),
            InlineKeyboardButton("⏭ Skip", callback_data=f"skip:{chat_id}"),
            InlineKeyboardButton("⏹ Stop", callback_data=f"stop:{chat_id}"),
        ],
    ])

    if img_bytes:
        await update.message.reply_photo(
            photo=io.BytesIO(img_bytes),
            caption=caption,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard,
        )
    else:
        await update.message.reply_text(
            caption,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard,
        )


# ─────────────────────────────────────────────
# /help
# ─────────────────────────────────────────────
HELP_PAGES = {
    "main": (
        "🎵 *Bot Music Telegram*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "Bot ini bisa memutar musik dari YouTube langsung ke Voice Chat grup kamu secara *real\\-time* tanpa delay\\!\n\n"
        "📖 *Pilih halaman panduan:*"
    ),
    "setup": (
        "⚙️ *Cara Setup & Persyaratan*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "*Yang harus disiapkan:*\n"
        "1\\. Bot harus sudah masuk ke grup\n"
        "2\\. Userbot \\(asisten\\) harus masuk ke grup\n"
        "3\\. Userbot harus jadi *Admin* dengan izin:\n"
        "   • ✅ Manage Voice Chats\n"
        "   • ✅ Delete Messages \\(opsional\\)\n"
        "4\\. Harus ada *Voice Chat aktif* di grup\n"
        "   \\(Klik nama grup → Start Voice Chat\\)\n\n"
        "*Cara membuat Voice Chat:*\n"
        "• Buka grup → tap nama grup di atas\n"
        "• Pilih *Start Voice Chat*\n"
        "• Setelah itu baru kirim `/play`"
    ),
    "commands": (
        "🎮 *Daftar Command Lengkap*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🎵 *Kontrol Musik:*\n"
        "`/play <judul atau URL>` — Putar lagu\n"
        "`/skip` — Skip ke lagu berikutnya\n"
        "`/stop` — Stop musik & bot leave VC\n"
        "`/pause` — Jeda musik\n"
        "`/resume` — Lanjutkan musik\n\n"
        "📋 *Informasi:*\n"
        "`/current` atau `/np` — Info lagu sekarang\n"
        "`/queue` — Lihat antrian lagu\n"
        "`/help` — Tampilkan panduan ini\n\n"
        "🎛️ *Tombol Inline \\(muncul otomatis\\):*\n"
        "⏸ Pause \\| ⏭ Skip \\| ⏹ Stop \\| 📋 Queue \\| 🔄 Resume"
    ),
    "usage": (
        "💡 *Cara Pakai \\(Contoh\\)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "*Putar dengan judul lagu:*\n"
        "`/play shape of you`\n"
        "`/play lagu pop indonesia`\n"
        "`/play bohemian rhapsody queen`\n\n"
        "*Putar dengan link YouTube:*\n"
        "`/play https://youtu.be/xxxx`\n"
        "`/play https://www.youtube.com/watch?v=xxxx`\n\n"
        "*Tambah ke antrian:*\n"
        "Kalau musik sudah berjalan, `/play` berikutnya\n"
        "otomatis masuk ke antrian \\(queue\\)\\.\n\n"
        "*Lihat yang sedang diputar:*\n"
        "`/np` atau `/current`\n\n"
        "*Skip ke lagu berikutnya:*\n"
        "`/skip` atau tekan tombol ⏭ di pesan"
    ),
    "tips": (
        "✨ *Tips & Trik*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🔍 *Pencarian lebih akurat:*\n"
        "Tambahkan nama artis, misal:\n"
        "`/play perfect ed sheeran`\n\n"
        "📌 *Queue otomatis:*\n"
        "Bot auto\\-play lagu berikutnya setelah\n"
        "lagu selesai — tidak perlu input manual\\!\n\n"
        "🖼 *Card Now Playing:*\n"
        "Setiap `/play` mengirim gambar dengan\n"
        "thumbnail cover lagu, durasi, dan progress bar\\.\n\n"
        "⚡ *Zero Delay:*\n"
        "Audio di\\-stream langsung dari YouTube\n"
        "tanpa download — mulai dalam 1\\-3 detik\\!\n\n"
        "🔄 *Kalau bot tidak merespons:*\n"
        "• Pastikan Voice Chat sudah aktif\n"
        "• Pastikan userbot sudah jadi admin\n"
        "• Coba `/stop` lalu `/play` lagi"
    ),
}

HELP_KEYBOARD = {
    "main": InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚙️ Setup", callback_data="help:setup"),
            InlineKeyboardButton("🎮 Commands", callback_data="help:commands"),
        ],
        [
            InlineKeyboardButton("💡 Cara Pakai", callback_data="help:usage"),
            InlineKeyboardButton("✨ Tips", callback_data="help:tips"),
        ],
    ]),
    "setup": InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Kembali", callback_data="help:main")]]),
    "commands": InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Kembali", callback_data="help:main")]]),
    "usage": InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Kembali", callback_data="help:main")]]),
    "tips": InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Kembali", callback_data="help:main")]]),
}


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        HELP_PAGES["main"],
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=HELP_KEYBOARD["main"],
    )


# ─────────────────────────────────────────────
# Callback Query Handler (inline button)
# ─────────────────────────────────────────────
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data
    parts = data.split(":")
    if len(parts) != 2:
        return

    action, value = parts

    # ── Navigasi halaman /help ──
    if action == "help":
        page = value
        if page not in HELP_PAGES:
            return
        await query.edit_message_text(
            text=HELP_PAGES[page],
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=HELP_KEYBOARD[page],
        )
        return

    # ── Kontrol musik (action:chat_id) ──
    try:
        chat_id = int(value)
    except ValueError:
        return

    if action == "pause":
        if is_paused(chat_id):
            await query.answer("Sudah di-pause!", show_alert=False)
        else:
            await pause_player(chat_id)
            try:
                await query.edit_message_caption(
                    caption=query.message.caption + "\n\n⏸ _Musik di-pause_",
                    parse_mode=ParseMode.MARKDOWN,
                )
            except Exception:
                pass

    elif action == "resume":
        if not is_paused(chat_id):
            await query.answer("Musik sedang berjalan!", show_alert=False)
        else:
            await resume_player(chat_id)
            await query.answer("▶️ Dilanjutkan!", show_alert=False)

    elif action == "skip":
        next_track = await skip_track(chat_id)
        if next_track:
            await query.answer("⏭ Skipped!")
        else:
            await query.answer("⏹ Queue habis!")

    elif action == "stop":
        await stop_player(chat_id)
        await query.answer("⏹ Musik dihentikan!")
        try:
            await query.edit_message_caption(
                caption=query.message.caption + "\n\n⏹ _Musik dihentikan._",
                parse_mode=ParseMode.MARKDOWN,
            )
        except Exception:
            pass

    elif action == "queue":
        current = get_current_track(chat_id)
        queue = get_queue(chat_id)
        caption = build_queue_caption(
            [t.to_dict() for t in queue],
            current.to_dict() if current else None,
        )
        await context.bot.send_message(
            chat_id=chat_id,
            text=caption,
            parse_mode=ParseMode.MARKDOWN,
        )


# ─────────────────────────────────────────────
# Register semua handler ke Application
# ─────────────────────────────────────────────
def register_handlers(app: Application):
    app.add_handler(CommandHandler("play", cmd_play))
    app.add_handler(CommandHandler("skip", cmd_skip))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CommandHandler("pause", cmd_pause))
    app.add_handler(CommandHandler("resume", cmd_resume))
    app.add_handler(CommandHandler("queue", cmd_queue))
    app.add_handler(CommandHandler(["current", "np"], cmd_current))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("start", cmd_help))
    app.add_handler(CallbackQueryHandler(handle_callback))
    logger.info("✅ Semua command handler terdaftar.")
