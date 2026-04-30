"""
bot/player.py — Core player: queue manager, yt-dlp resolver, streaming control
Compatible dengan py-tgcalls 2.2.x
"""

import asyncio
import logging
import os
import yt_dlp
from dataclasses import dataclass, field
from typing import Optional

from pytgcalls.types import MediaStream, AudioQuality, StreamEnded
from bot.client import call_client

logger = logging.getLogger(__name__)
MAX_QUEUE = int(os.getenv("MAX_QUEUE", "20"))


# ─────────────────────────────────────────────
# Data structure untuk 1 track
# ─────────────────────────────────────────────
@dataclass
class Track:
    title: str
    uploader: str
    duration: int
    stream_url: str
    webpage_url: str
    thumbnail: str
    requested_by: str
    elapsed: int = 0

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "uploader": self.uploader,
            "duration": self.duration,
            "stream_url": self.stream_url,
            "webpage_url": self.webpage_url,
            "thumbnail": self.thumbnail,
            "requested_by": self.requested_by,
            "elapsed": self.elapsed,
        }


# ─────────────────────────────────────────────
# State per group
# ─────────────────────────────────────────────
class GroupPlayer:
    def __init__(self):
        self.queue: list[Track] = []
        self.current: Optional[Track] = None
        self.playing: bool = False
        self.paused: bool = False
        self.now_playing_msg = None       # Telegram message object
        self.start_time: float = 0.0      # epoch saat mulai putar
        self._updater_task: Optional[asyncio.Task] = None  # background progress task


_groups: dict[int, GroupPlayer] = {}


def get_group(chat_id: int) -> GroupPlayer:
    if chat_id not in _groups:
        _groups[chat_id] = GroupPlayer()
    return _groups[chat_id]


# ─────────────────────────────────────────────
# Resolve YouTube URL / judul → Track (tanpa download)
# ─────────────────────────────────────────────
YDL_OPTS = {
    "format": "bestaudio[ext=webm]/bestaudio[ext=m4a]/bestaudio/best",
    "quiet": True,
    "no_warnings": True,
    "noplaylist": True,
    "extract_flat": False,
    "socket_timeout": 15,
    "retries": 3,
    "source_address": "0.0.0.0",
}


async def resolve_track(query: str, requested_by: str) -> Track:
    """Resolve judul/URL YouTube → Track object. Tidak download."""
    loop = asyncio.get_event_loop()

    def _extract():
        opts = dict(YDL_OPTS)
        search_query = query if query.startswith(("http://", "https://")) else f"ytsearch1:{query}"
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(search_query, download=False)
            if "entries" in info:
                info = info["entries"][0]
            return info

    info = await loop.run_in_executor(None, _extract)

    stream_url = info.get("url", "")
    if not stream_url:
        for fmt in reversed(info.get("formats", [])):
            if fmt.get("url") and fmt.get("acodec") != "none":
                stream_url = fmt["url"]
                break

    if not stream_url:
        raise ValueError(f"❌ Tidak bisa mendapatkan stream URL untuk: `{query}`")

    thumbnail = (
        info.get("thumbnail")
        or (info.get("thumbnails", [{}])[-1].get("url") if info.get("thumbnails") else "")
        or ""
    )

    return Track(
        title=info.get("title", "Unknown"),
        uploader=info.get("uploader", info.get("channel", "Unknown")),
        duration=int(info.get("duration") or 0),
        stream_url=stream_url,
        webpage_url=info.get("webpage_url", info.get("original_url", query)),
        thumbnail=thumbnail,
        requested_by=requested_by,
    )


# ─────────────────────────────────────────────
# Progress bar updater (background task)
# ─────────────────────────────────────────────
async def _progress_updater_loop(chat_id: int):
    """Update caption Now Playing setiap 12 detik dengan elapsed terbaru."""
    from bot.utils import build_now_playing_caption
    from telegram.constants import ParseMode

    await asyncio.sleep(12)  # tunggu sebentar sebelum update pertama

    while True:
        gp = get_group(chat_id)

        # Berhenti kalau sudah tidak playing atau tidak ada msg
        if not gp.playing or not gp.now_playing_msg or not gp.current:
            break

        # Kalau pause, tunggu saja — jangan update
        if gp.paused:
            await asyncio.sleep(5)
            continue

        try:
            track = get_current_track(chat_id)
            if not track:
                break

            caption = build_now_playing_caption(track.to_dict())
            await gp.now_playing_msg.edit_caption(
                caption=caption,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=gp.now_playing_msg.reply_markup,
            )
        except asyncio.CancelledError:
            break
        except Exception as e:
            # Rate limit atau pesan dihapus — berhenti update
            logger.debug(f"[updater] chat {chat_id}: {e}")
            break

        await asyncio.sleep(12)


def start_progress_updater(chat_id: int):
    """Mulai background task update progress bar."""
    gp = get_group(chat_id)
    stop_progress_updater(chat_id)  # cancel task lama jika ada
    gp._updater_task = asyncio.create_task(_progress_updater_loop(chat_id))
    logger.debug(f"[updater] Started for chat {chat_id}")


def stop_progress_updater(chat_id: int):
    """Stop background task update progress bar."""
    gp = get_group(chat_id)
    if gp._updater_task and not gp._updater_task.done():
        gp._updater_task.cancel()
        gp._updater_task = None
        logger.debug(f"[updater] Stopped for chat {chat_id}")


# ─────────────────────────────────────────────
# Streaming control
# ─────────────────────────────────────────────
async def play_track(chat_id: int, track: Track):
    """Join voice chat dan mulai stream audio secara real-time."""
    gp = get_group(chat_id)
    gp.current = track
    gp.playing = True
    gp.paused = False
    gp.start_time = asyncio.get_event_loop().time()

    media = MediaStream(
        track.stream_url,
        audio_parameters=AudioQuality.HIGH,
        video_flags=MediaStream.Flags.IGNORE,  # Audio only
        ffmpeg_parameters="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    )

    logger.info(f"[player] Joining VC in chat {chat_id} → {track.title}")
    try:
        await call_client.play(chat_id, media)
        logger.info(f"[player] ✅ Streaming dimulai: {track.title}")
    except Exception as e:
        gp.playing = False
        gp.current = None
        err_str = str(e).lower()
        logger.error(f"[player] ❌ play() failed: {e}")

        if any(k in err_str for k in ["no active", "groupcall", "not found", "forbidden", "chat not found"]):
            raise RuntimeError(
                "❌ *Gagal join Voice Chat!*\n\n"
                "Pastikan:\n"
                "• Ada Voice Chat aktif di grup\n"
                "• Userbot sudah masuk grup\n"
                "• Userbot sudah jadi Admin dengan izin _Manage Voice Chats_"
            )
        raise RuntimeError(f"❌ Error saat streaming:\n`{e}`")


async def add_to_queue(chat_id: int, track: Track) -> int:
    gp = get_group(chat_id)
    if len(gp.queue) >= MAX_QUEUE:
        raise ValueError(f"❌ Queue sudah penuh ({MAX_QUEUE} lagu)!")
    gp.queue.append(track)
    return len(gp.queue)


async def play_next(chat_id: int) -> Optional[Track]:
    """Mainkan lagu berikutnya dari queue."""
    gp = get_group(chat_id)
    stop_progress_updater(chat_id)

    if not gp.queue:
        gp.current = None
        gp.playing = False
        gp.now_playing_msg = None
        return None

    next_track = gp.queue.pop(0)
    await play_track(chat_id, next_track)
    return next_track


async def skip_track(chat_id: int) -> Optional[Track]:
    gp = get_group(chat_id)
    if not gp.playing:
        return None
    stop_progress_updater(chat_id)
    return await play_next(chat_id)


async def stop_player(chat_id: int):
    stop_progress_updater(chat_id)
    gp = get_group(chat_id)
    gp.queue.clear()
    gp.current = None
    gp.playing = False
    gp.paused = False
    gp.now_playing_msg = None
    try:
        await call_client.leave_call(chat_id)
    except Exception:
        pass


async def pause_player(chat_id: int):
    gp = get_group(chat_id)
    if gp.playing and not gp.paused:
        await call_client.pause(chat_id)
        gp.paused = True


async def resume_player(chat_id: int):
    gp = get_group(chat_id)
    if gp.playing and gp.paused:
        await call_client.resume(chat_id)
        gp.paused = False


def get_current_track(chat_id: int) -> Optional[Track]:
    gp = get_group(chat_id)
    if gp.current and gp.playing and not gp.paused and gp.start_time > 0:
        elapsed = int(asyncio.get_event_loop().time() - gp.start_time)
        gp.current.elapsed = min(elapsed, gp.current.duration)
    return gp.current


def get_queue(chat_id: int) -> list[Track]:
    return get_group(chat_id).queue


def is_playing(chat_id: int) -> bool:
    return get_group(chat_id).playing


def is_paused(chat_id: int) -> bool:
    return get_group(chat_id).paused
