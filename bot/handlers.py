"""
bot/handlers.py — Command handlers berbasis Pyrogram Bot API
Semua berjalan di event loop yang SAMA dengan PyTgCalls — zero conflict.
"""

import asyncio
import io
import logging
from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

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
# Keyboard kontrol musik
# ─────────────────────────────────────────────
def music_keyboard(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⏸ Pause",  callback_data=f"pause:{chat_id}"),
            InlineKeyboardButton("⏭ Skip",   callback_data=f"skip:{chat_id}"),
            InlineKeyboardButton("⏹ Stop",   callback_data=f"stop:{chat_id}"),
        ],
        [
            InlineKeyboardButton("📋 Queue",  callback_data=f"queue:{chat_id}"),
            InlineKeyboardButton("🔄 Resume", callback_data=f"resume:{chat_id}"),
        ],
    ])


# ─────────────────────────────────────────────
# Helper: kirim Now Playing card
# ─────────────────────────────────────────────
async def send_now_playing(bot: Client, chat_id: int, track, reply_to=None) -> Message | None:
    caption = build_now_playing_caption(track.to_dict())
    keyboard = music_keyboard(chat_id)
    img_bytes = await create_now_playing_image(track.to_dict())

    try:
        if img_bytes:
            msg = await bot.send_photo(
                chat_id=chat_id,
                photo=io.BytesIO(img_bytes),
                caption=caption,
                reply_markup=keyboard,
                reply_to_message_id=reply_to,
            )
        else:
            msg = await bot.send_message(
                chat_id=chat_id,
                text=caption,
                reply_markup=keyboard,
                reply_to_message_id=reply_to,
            )
        # Simpan referensi pesan untuk progress updater
        gp = get_group(chat_id)
        gp.now_playing_msg = msg
        return msg
    except Exception as e:
        logger.error(f"send_now_playing error: {e}")
        return None


# ─────────────────────────────────────────────
# /play
# ─────────────────────────────────────────────
async def cmd_play(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply(
            "❓ **Cara pakai:**\n"
            "`/play <judul lagu>` atau\n"
            "`/play <link YouTube>`"
        )
        return

    chat_id = message.chat.id
    user = message.from_user
    requested_by = f"@{user.username}" if user.username else user.first_name
    query = " ".join(message.command[1:])

    loading = await message.reply(f"🔍 Mencari: **{query}**...")

    try:
        track = await resolve_track(query, requested_by)

        if is_playing(chat_id):
            pos = await add_to_queue(chat_id, track)
            await loading.edit(
                f"✅ **Ditambahkan ke queue** (posisi #{pos})\n\n"
                f"🎵 {track.title}\n"
                f"⏱ {format_duration(track.duration)}"
            )
        else:
            await loading.edit("📡 Menghubungkan ke Voice Chat...")
            await play_track(chat_id, track)
            await loading.delete()
            msg = await send_now_playing(client, chat_id, track, reply_to=message.id)
            if msg:
                start_progress_updater(chat_id)

    except (ValueError, RuntimeError) as e:
        await loading.edit(str(e))
    except Exception as e:
        logger.error(f"cmd_play error: {e}", exc_info=True)
        await loading.edit(f"❌ Error tidak terduga:\n`{e}`")


# ─────────────────────────────────────────────
# /skip
# ─────────────────────────────────────────────
async def cmd_skip(client: Client, message: Message):
    chat_id = message.chat.id
    if not is_playing(chat_id):
        await message.reply("❌ Tidak ada musik yang sedang diputar.")
        return

    next_track = await skip_track(chat_id)
    if next_track:
        await message.reply("⏭ Skipped!")
        msg = await send_now_playing(client, chat_id, next_track, reply_to=message.id)
        if msg:
            start_progress_updater(chat_id)
    else:
        await message.reply("⏹ Queue habis. Musik selesai.")


# ─────────────────────────────────────────────
# /stop
# ─────────────────────────────────────────────
async def cmd_stop(client: Client, message: Message):
    chat_id = message.chat.id
    if not is_playing(chat_id):
        await message.reply("❌ Tidak ada musik yang sedang diputar.")
        return
    await stop_player(chat_id)
    await message.reply("⏹ Musik dihentikan. Bot leave voice chat.")


# ─────────────────────────────────────────────
# /pause
# ─────────────────────────────────────────────
async def cmd_pause(client: Client, message: Message):
    chat_id = message.chat.id
    if not is_playing(chat_id):
        await message.reply("❌ Tidak ada musik yang sedang diputar.")
        return
    if is_paused(chat_id):
        await message.reply("⏸ Musik sudah di-pause.")
        return
    await pause_player(chat_id)
    await message.reply("⏸ Musik di-pause.")


# ─────────────────────────────────────────────
# /resume
# ─────────────────────────────────────────────
async def cmd_resume(client: Client, message: Message):
    chat_id = message.chat.id
    if not is_playing(chat_id):
        await message.reply("❌ Tidak ada musik yang sedang diputar.")
        return
    if not is_paused(chat_id):
        await message.reply("▶️ Musik sedang berjalan.")
        return
    await resume_player(chat_id)
    await message.reply("▶️ Musik dilanjutkan.")


# ─────────────────────────────────────────────
# /queue
# ─────────────────────────────────────────────
async def cmd_queue(client: Client, message: Message):
    chat_id = message.chat.id
    current = get_current_track(chat_id)
    queue = get_queue(chat_id)
    text = build_queue_caption(
        [t.to_dict() for t in queue],
        current.to_dict() if current else None,
    )
    await message.reply(text)


# ─────────────────────────────────────────────
# /current (/np)
# ─────────────────────────────────────────────
async def cmd_current(client: Client, message: Message):
    chat_id = message.chat.id
    track = get_current_track(chat_id)
    if not track:
        await message.reply("❌ Tidak ada musik yang sedang diputar.")
        return
    await send_now_playing(client, chat_id, track, reply_to=message.id)


# ─────────────────────────────────────────────
# /help
# ─────────────────────────────────────────────
HELP_PAGES = {
    "main": (
        "🎵 **Bot Music Telegram**\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "Bot ini memutar musik dari YouTube langsung ke Voice Chat "
        "grup kamu secara **real-time** tanpa delay!\n\n"
        "📖 **Pilih halaman panduan:**"
    ),
    "setup": (
        "⚙️ **Cara Setup & Persyaratan**\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "**Yang harus disiapkan:**\n"
        "1. Bot harus sudah masuk ke grup\n"
        "2. Userbot (asisten) harus masuk ke grup\n"
        "3. Userbot harus jadi **Admin** dengan izin:\n"
        "   • ✅ Manage Voice Chats\n"
        "   • ✅ Delete Messages (opsional)\n"
        "4. Harus ada **Voice Chat aktif** di grup\n"
        "   (Klik nama grup → Start Voice Chat)\n\n"
        "**Cara membuat Voice Chat:**\n"
        "• Buka grup → tap nama grup di atas\n"
        "• Pilih **Start Voice Chat**\n"
        "• Setelah itu baru kirim `/play`"
    ),
    "commands": (
        "🎮 **Daftar Command Lengkap**\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🎵 **Kontrol Musik:**\n"
        "`/play <judul atau URL>` — Putar lagu\n"
        "`/skip` — Skip ke lagu berikutnya\n"
        "`/stop` — Stop musik & bot leave VC\n"
        "`/pause` — Jeda musik\n"
        "`/resume` — Lanjutkan musik\n\n"
        "📋 **Informasi:**\n"
        "`/current` atau `/np` — Info lagu sekarang\n"
        "`/queue` — Lihat antrian lagu\n"
        "`/help` — Tampilkan panduan ini\n\n"
        "🎛️ **Tombol Inline (muncul otomatis):**\n"
        "⏸ Pause | ⏭ Skip | ⏹ Stop | 📋 Queue | 🔄 Resume"
    ),
    "usage": (
        "💡 **Cara Pakai (Contoh)**\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "**Putar dengan judul lagu:**\n"
        "`/play shape of you`\n"
        "`/play lagu pop indonesia`\n"
        "`/play bohemian rhapsody queen`\n\n"
        "**Putar dengan link YouTube:**\n"
        "`/play https://youtu.be/xxxx`\n"
        "`/play https://www.youtube.com/watch?v=xxxx`\n\n"
        "**Tambah ke antrian:**\n"
        "Kalau musik sudah berjalan, `/play` berikutnya\n"
        "otomatis masuk ke antrian (queue).\n\n"
        "**Skip ke lagu berikutnya:**\n"
        "`/skip` atau tekan tombol ⏭ di pesan"
    ),
    "tips": (
        "✨ **Tips & Trik**\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🔍 **Pencarian lebih akurat:**\n"
        "Tambahkan nama artis:\n"
        "`/play perfect ed sheeran`\n\n"
        "📌 **Queue otomatis:**\n"
        "Bot auto-play lagu berikutnya setelah\n"
        "lagu selesai — tidak perlu input manual!\n\n"
        "🖼 **Card Now Playing:**\n"
        "Setiap `/play` mengirim gambar dengan\n"
        "thumbnail cover lagu, durasi, dan progress bar\n"
        "yang **update otomatis** setiap ~12 detik.\n\n"
        "⚡ **Zero Delay:**\n"
        "Audio di-stream langsung dari YouTube\n"
        "tanpa download — mulai dalam 1-3 detik!\n\n"
        "🔄 **Kalau bot tidak merespons:**\n"
        "• Pastikan Voice Chat sudah aktif\n"
        "• Pastikan userbot sudah jadi admin\n"
        "• Coba `/stop` lalu `/play` lagi"
    ),
}

HELP_KEYBOARD = {
    "main": InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚙️ Setup",      callback_data="help:setup"),
            InlineKeyboardButton("🎮 Commands",   callback_data="help:commands"),
        ],
        [
            InlineKeyboardButton("💡 Cara Pakai", callback_data="help:usage"),
            InlineKeyboardButton("✨ Tips",        callback_data="help:tips"),
        ],
    ]),
    "setup":    InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Kembali", callback_data="help:main")]]),
    "commands": InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Kembali", callback_data="help:main")]]),
    "usage":    InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Kembali", callback_data="help:main")]]),
    "tips":     InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Kembali", callback_data="help:main")]]),
}


async def cmd_help(client: Client, message: Message):
    await message.reply(
        HELP_PAGES["main"],
        reply_markup=HELP_KEYBOARD["main"],
    )


# ─────────────────────────────────────────────
# Callback Query Handler (inline buttons)
# ─────────────────────────────────────────────
async def handle_callback(client: Client, callback: CallbackQuery):
    await callback.answer()
    data = callback.data
    parts = data.split(":", 1)
    if len(parts) != 2:
        return

    action, value = parts

    # ── Navigasi halaman help ──
    if action == "help":
        page = value
        if page not in HELP_PAGES:
            return
        await callback.message.edit_text(
            HELP_PAGES[page],
            reply_markup=HELP_KEYBOARD[page],
        )
        return

    # ── Kontrol musik ──
    try:
        chat_id = int(value)
    except ValueError:
        return

    if action == "pause":
        if is_paused(chat_id):
            await callback.answer("Sudah di-pause!", show_alert=True)
        else:
            await pause_player(chat_id)
            await callback.answer("⏸ Di-pause")
            try:
                orig = callback.message.caption or ""
                await callback.message.edit_caption(
                    caption=orig + "\n\n⏸ _Musik di-pause_",
                    reply_markup=callback.message.reply_markup,
                )
            except Exception:
                pass

    elif action == "resume":
        if not is_paused(chat_id):
            await callback.answer("Musik sedang berjalan!", show_alert=True)
        else:
            await resume_player(chat_id)
            await callback.answer("▶️ Dilanjutkan!")

    elif action == "skip":
        next_track = await skip_track(chat_id)
        if next_track:
            await callback.answer("⏭ Skipped!")
            msg = await send_now_playing(client, chat_id, next_track)
            if msg:
                start_progress_updater(chat_id)
        else:
            await callback.answer("⏹ Queue habis!", show_alert=True)

    elif action == "stop":
        await stop_player(chat_id)
        await callback.answer("⏹ Musik dihentikan!")
        try:
            orig = callback.message.caption or ""
            await callback.message.edit_caption(
                caption=orig + "\n\n⏹ _Musik dihentikan._",
                reply_markup=None,
            )
        except Exception:
            pass

    elif action == "queue":
        current = get_current_track(chat_id)
        queue = get_queue(chat_id)
        text = build_queue_caption(
            [t.to_dict() for t in queue],
            current.to_dict() if current else None,
        )
        await client.send_message(chat_id=chat_id, text=text)


# ─────────────────────────────────────────────
# Register semua handler ke Pyrogram bot client
# ─────────────────────────────────────────────
def register_all(bot: Client, call_client=None):
    bot.on_message(filters.command("play")   & (filters.group | filters.private))(cmd_play)
    bot.on_message(filters.command("skip")   & (filters.group | filters.private))(cmd_skip)
    bot.on_message(filters.command("stop")   & (filters.group | filters.private))(cmd_stop)
    bot.on_message(filters.command("pause")  & (filters.group | filters.private))(cmd_pause)
    bot.on_message(filters.command("resume") & (filters.group | filters.private))(cmd_resume)
    bot.on_message(filters.command("queue")  & (filters.group | filters.private))(cmd_queue)
    bot.on_message(filters.command(["current", "np"]) & (filters.group | filters.private))(cmd_current)
    bot.on_message(filters.command(["help", "start"]) & (filters.group | filters.private))(cmd_help)
    bot.on_callback_query()(handle_callback)
    logger.info("✅ Semua handler terdaftar (Pyrogram)")
