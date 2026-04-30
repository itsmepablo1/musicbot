"""
session_gen.py — Generate Pyrogram Session String dari AKUN PRIBADI.

PENTING: Jangan gunakan bot token! Harus pakai nomor HP akun Telegram biasa.

Cara pakai:
  python session_gen.py

Masukkan nomor HP (format internasional, contoh: +628123456789)
Lalu masukkan kode OTP yang dikirim ke Telegram kamu.
Copy session string yang muncul, paste ke .env → SESSION_STRING=...
"""

import asyncio
from pyrogram import Client
from dotenv import load_dotenv
import os

load_dotenv()

API_ID   = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")


async def main():
    if not API_ID or not API_HASH:
        print("❌ API_ID atau API_HASH belum diisi di file .env!")
        return

    print("=" * 60)
    print("SESSION STRING GENERATOR - AKUN PRIBADI")
    print("=" * 60)
    print()
    print("PENTING: Login menggunakan NOMOR HP akun Telegram")
    print("biasa (bukan bot token).")
    print("Akun ini yang akan join ke Voice Chat sebagai")
    print("'asisten' yang memainkan musik.")
    print()
    print("Disarankan pakai akun sampingan/alternatif.")
    print()

    async with Client(
        name="session_temp",
        api_id=API_ID,
        api_hash=API_HASH,
        in_memory=True,
    ) as app:
        me = await app.get_me()
        print(f"[OK] Login berhasil sebagai: {me.first_name} (@{me.username})")

        if me.is_bot:
            print()
            print("[ERROR] Kamu login dengan akun BOT!")
            print("PyTgCalls TIDAK bisa pakai akun bot untuk join Voice Chat.")
            print("Gunakan akun Telegram PRIBADI (login dengan nomor HP).")
            return

        session_string = await app.export_session_string()
        print()
        print("=" * 60)
        print("[OK] Session String berhasil!")
        print("=" * 60)
        print(f"\n{session_string}\n")
        print("=" * 60)
        print("Copy string di atas, paste ke .env:")
        print("SESSION_STRING=<paste di sini>")
        print()
        print("JANGAN share session string ini ke siapa pun!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
