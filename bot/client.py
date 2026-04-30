"""
bot/client.py — Inisialisasi semua client dalam SATU event loop
"""

import os
from pyrogram import Client
from pytgcalls import PyTgCalls
from dotenv import load_dotenv

load_dotenv()

API_ID   = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
SESSION_STRING = os.getenv("SESSION_STRING", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# ── Userbot (untuk join voice chat via PyTgCalls) ──
pyro_client = Client(
    name="music_userbot",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
)

# ── Bot client (untuk terima command, kirim pesan) ──
bot_client = Client(
    name="music_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)

# ── PyTgCalls (wrap userbot untuk streaming audio) ──
call_client = PyTgCalls(pyro_client)
