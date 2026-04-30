"""
bot/utils.py — Helper functions: format durasi, thumbnail, template pesan
"""

import aiohttp
import asyncio
import io
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from datetime import timedelta


# ─────────────────────────────────────────────
# Format durasi detik → "m:ss" atau "h:mm:ss"
# ─────────────────────────────────────────────
def format_duration(seconds: int) -> str:
    if not seconds or seconds <= 0:
        return "∞"
    td = timedelta(seconds=seconds)
    total_secs = int(td.total_seconds())
    hours = total_secs // 3600
    minutes = (total_secs % 3600) // 60
    secs = total_secs % 60
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


# ─────────────────────────────────────────────
# Progress bar visual
# ─────────────────────────────────────────────
def make_progress_bar(elapsed: int, total: int, length: int = 12) -> str:
    if total <= 0:
        return "▓" * length
    ratio = min(elapsed / total, 1.0)
    filled = int(ratio * length)
    bar = "▓" * filled + "░" * (length - filled)
    return bar


# ─────────────────────────────────────────────
# Download thumbnail dari URL
# ─────────────────────────────────────────────
async def download_thumbnail(url: str) -> bytes | None:
    if not url:
        return None
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status == 200:
                    return await resp.read()
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────
# Buat gambar "Now Playing" dengan thumbnail + overlay info
# ─────────────────────────────────────────────
async def create_now_playing_image(track: dict) -> bytes | None:
    """
    Buat gambar card "Now Playing" dengan:
    - Thumbnail YouTube sebagai background (blur)
    - Overlay gelap semi-transparent
    - Teks judul, artist, durasi
    """
    try:
        thumb_data = await download_thumbnail(track.get("thumbnail"))

        # Ukuran card
        W, H = 800, 300

        # Base image (hitam jika tidak ada thumbnail)
        if thumb_data:
            thumb_img = Image.open(io.BytesIO(thumb_data)).convert("RGBA")
            # Resize & crop ke 800x300 (16:6)
            thumb_img = thumb_img.resize((W, H), Image.LANCZOS)
            # Blur background
            bg = thumb_img.filter(ImageFilter.GaussianBlur(radius=15))
        else:
            bg = Image.new("RGBA", (W, H), (15, 15, 25, 255))

        # Dark overlay
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 160))
        card = Image.alpha_composite(bg.convert("RGBA"), overlay)

        # Thumbnail kecil di kiri (tidak blur)
        if thumb_data:
            small_thumb = Image.open(io.BytesIO(thumb_data)).convert("RGBA")
            small_thumb = small_thumb.resize((220, 200), Image.LANCZOS)
            # Rounded corners effect (manual)
            card.paste(small_thumb, (40, 50), small_thumb)

        draw = ImageDraw.Draw(card)

        # Coba load font, fallback ke default
        try:
            font_big = ImageFont.truetype("arial.ttf", 28)
            font_med = ImageFont.truetype("arial.ttf", 20)
            font_sm = ImageFont.truetype("arial.ttf", 16)
        except Exception:
            font_big = ImageFont.load_default()
            font_med = font_big
            font_sm = font_big

        # Posisi teks (kanan thumbnail)
        tx = 290
        ty = 50

        # Badge "NOW PLAYING"
        draw.rounded_rectangle([tx, ty, tx + 130, ty + 26], radius=5, fill=(99, 102, 241))
        draw.text((tx + 8, ty + 4), "▶  NOW PLAYING", font=font_sm, fill=(255, 255, 255))

        # Judul lagu
        title = track.get("title", "Unknown Title")
        if len(title) > 35:
            title = title[:33] + "…"
        draw.text((tx, ty + 40), title, font=font_big, fill=(255, 255, 255))

        # Artist/Channel
        artist = track.get("uploader", track.get("artist", "Unknown Artist"))
        if len(artist) > 40:
            artist = artist[:38] + "…"
        draw.text((tx, ty + 80), f"👤  {artist}", font=font_med, fill=(180, 180, 200))

        # Durasi
        dur = format_duration(track.get("duration", 0))
        draw.text((tx, ty + 112), f"⏱  {dur}", font=font_med, fill=(180, 180, 200))

        # Sumber
        source = "YouTube" if "youtube" in track.get("webpage_url", "").lower() else "Audio"
        draw.text((tx, ty + 140), f"📡  {source}", font=font_med, fill=(180, 180, 200))

        # Progress bar
        elapsed = track.get("elapsed", 0)
        total = track.get("duration", 0)
        bar = make_progress_bar(elapsed, total)
        elapsed_str = format_duration(elapsed)
        total_str = format_duration(total)
        draw.text((tx, ty + 175), f"{bar}  {elapsed_str} / {total_str}", font=font_sm, fill=(130, 130, 160))

        # Requested by
        req_by = track.get("requested_by", "")
        if req_by:
            draw.text((tx, ty + 205), f"📌 Diputar oleh: {req_by}", font=font_sm, fill=(100, 120, 160))

        # Convert ke bytes
        buf = io.BytesIO()
        card.convert("RGB").save(buf, format="JPEG", quality=92)
        buf.seek(0)
        return buf.read()

    except Exception as e:
        print(f"[utils] Error create_now_playing_image: {e}")
        return None


# ─────────────────────────────────────────────
# Build caption teks "Now Playing"
# ─────────────────────────────────────────────
def build_now_playing_caption(track: dict) -> str:
    title = track.get("title", "Unknown")
    artist = track.get("uploader", track.get("artist", "Unknown"))
    duration = format_duration(track.get("duration", 0))
    source = "YouTube" if "youtube" in track.get("webpage_url", "").lower() else "Audio"
    requested_by = track.get("requested_by", "")
    elapsed = track.get("elapsed", 0)
    total = track.get("duration", 0)
    bar = make_progress_bar(elapsed, total)
    elapsed_str = format_duration(elapsed)

    lines = [
        "🎵 **Now Playing**\n",
        f"🎧 **Judul**  : {title}",
        f"👤 **Artist** : {artist}",
        f"⏱ **Durasi** : {duration}",
        f"📡 **Sumber** : {source}",
        "",
        f"`{bar}` {elapsed_str} / {duration}",
    ]
    if requested_by:
        lines.append(f"\n📌 Diputar oleh: {requested_by}")

    return "\n".join(lines)


# ─────────────────────────────────────────────
# Build caption untuk queue
# ─────────────────────────────────────────────
def build_queue_caption(queue: list, current: dict | None) -> str:
    if not queue and not current:
        return "📭 Queue kosong."

    lines = ["🎶 **Antrian Musik**\n"]

    if current:
        title = current.get("title", "Unknown")[:40]
        dur = format_duration(current.get("duration", 0))
        lines.append(f"▶️ **Sedang diputar:** {title} `[{dur}]`\n")

    if queue:
        lines.append("**Selanjutnya:**")
        for i, track in enumerate(queue[:10], 1):
            title = track.get("title", "Unknown")[:35]
            dur = format_duration(track.get("duration", 0))
            req = track.get("requested_by", "")
            lines.append(f"  `{i}.` {title} `[{dur}]`" + (f" — {req}" if req else ""))

        if len(queue) > 10:
            lines.append(f"\n  _...dan {len(queue) - 10} lagu lainnya_")
    else:
        lines.append("_Queue kosong — tidak ada lagu berikutnya._")

    return "\n".join(lines)
