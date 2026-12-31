#!/usr/bin/env python3
"""
𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ v6.0 — Multi-User GitHub Manager (Colored Buttons + Full Control Panel + AI)
Built for EGO NETWORKS (@EGOxCORE)

Clean, minimal UX (zero clutter):
- First-time /start Language Selector: English / हिन्दी / Hinglish / Русский
- Sleek Welcome screen: Connect GitHub Token | Help • Language | Owner • Support • Updates
- Multi-User Encrypted Token Storage (SQLite + HMAC-SHA256 keystream; token msg auto-deleted)
- Owner Panel (OWNER_ID only): Start Pic/GIF/Video Banner, Clear, Broadcast to ALL users, Stats
- Full Repo Dashboard: Files, Pending Upload Queue (+N pending -> 1 atomic commit), New file,
  Branches, Commits, Issues, Pull requests, Actions, Releases, Collaborators, README,
  Star, Fork, Repo ZIP Download, Settings (Public/Private/Delete), Open on GitHub.
- Auto-cleans phone duplicate suffixes like "index (1).html" -> "index.html".
- Optional [skip ci] toggle per user.
- Built-in lightweight HTTP health server for Render / Koyeb free tier.
"""

import ast
import asyncio
import difflib
import inspect
import json
import base64
import time
import hashlib
import hmac
import io
import logging
import os
import re
import secrets
import sqlite3
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import quote

import aiohttp
try:
    from pymongo import MongoClient
except Exception:
    MongoClient = None
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("EGO-GITBOT-V6")
BOT_START_TS = time.time()

def _load_dotenv_file(path: str = ".env"):
    if not os.path.exists(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass


_load_dotenv_file()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "0").strip() or "0")
LOGGER_ID = int(os.getenv("LOGGER_ID", "0").strip() or "0")
GITHUB_TOKEN = (os.getenv("GITHUB_TOKEN") or os.getenv("OWNER_GITHUB_TOKEN") or "").strip()
GITHUB_USERNAME = (os.getenv("GITHUB_USERNAME") or os.getenv("OWNER_GITHUB_USER") or "MRNOBI-CODER").strip()
DEFAULT_LANG = (os.getenv("DEFAULT_LANG") or "en").strip().lower()
MONGO_URI = (os.getenv("MONGO_URI") or os.getenv("MONGO_DB_URI") or os.getenv("MONGODB_URI") or "").strip()
MONGO_DB_NAME = (os.getenv("MONGO_DB_NAME") or "ego_gitbot").strip()
_MONGO_DB = None
_OWNER_LOGGED_OUT = False
_OWNER_GH_LOGIN = GITHUB_USERNAME
PORT = int(os.getenv("PORT", "8080"))
DB_PATH = os.getenv("DB_PATH", "ego_gitbot.db")
SECRET_FILE = os.getenv("SECRET_FILE", ".ego_gitbot_secret")

OWNER_URL = os.getenv("OWNER_URL", "https://t.me/EGOxCORE")
SUPPORT_URL = os.getenv("SUPPORT_URL", "https://t.me/+AgPZ1wy5MbkzMWZl")
UPDATES_URL = os.getenv("UPDATES_URL", "https://t.me/EGOxNETWORKS")

if not BOT_TOKEN:
    raise SystemExit("ERROR: Set BOT_TOKEN environment variable first.")

GH_API = "https://api.github.com"
TOKEN_CREATE_URL = "https://github.com/settings/tokens/new?scopes=repo,workflow&description=EGO-GITBOT"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()

# ---------------------------------------------------------------------------
# Minimal Multi-Language Copy
# ---------------------------------------------------------------------------
LANGS = {
    "en": {
        "welcome_guest": (
            "<b>Welcome to 𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ</b>\n\n"
            "Connect your GitHub token to manage repositories, upload files or ZIPs, "
            "and run Actions directly from Telegram.\n\n"
            "<i>Tokens are encrypted per user and your message is auto-deleted.</i>"
        ),
        "connect_btn": "Connect GitHub Token",
        "help_btn": "Help",
        "lang_btn": "Language",
        "owner_btn": "Owner",
        "support_btn": "Support",
        "updates_btn": "Updates",
        "send_token": (
            "<b>Send your GitHub Classic Token (<code>ghp_...</code>)</b>\n\n"
            "Required scopes: <code>repo</code> and <code>workflow</code>\n"
            "Your message will be deleted immediately after saving.\n\n"
            "Send /cancel to abort."
        ),
        "connected": "Connected as <b>@{login}</b>. Token message deleted.",
        "repos_btn": "Repositories",
        "new_repo_btn": "New Repo",
        "dash_btn": "Open Dashboard",
        "logout_btn": "Logout",
        "switch_btn": "Switch Token",
    },
    "hi": {
        "welcome_guest": (
            "<b>𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ में आपका स्वागत है</b>\n\n"
            "अपने GitHub repos, files/ZIP uploads, और Actions को सीधे Telegram से मैनेज करने के लिए "
            "अपना GitHub token कनेक्ट करें।\n\n"
            "<i>आपका token एन्क्रिप्टेड रहता है और मैसेज तुरंत डिलीट हो जाता है।</i>"
        ),
        "connect_btn": "GitHub Token कनेक्ट करें",
        "help_btn": "मदद",
        "lang_btn": "भाषा",
        "owner_btn": "Owner",
        "support_btn": "Support",
        "updates_btn": "Updates",
        "send_token": (
            "<b>अपना GitHub Classic Token (<code>ghp_...</code>) भेजें</b>\n\n"
            "जरूरी scopes: <code>repo</code> और <code>workflow</code>\n"
            "सेव होते ही आपका मैसेज तुरंत डिलीट हो जाएगा।\n\n"
            "रद्द करने के लिए /cancel भेजें।"
        ),
        "connected": "<b>@{login}</b> के रूप में कनेक्ट हो गया। Token मैसेज डिलीट कर दिया गया।",
        "repos_btn": "Repositories",
        "new_repo_btn": "नया Repo",
        "dash_btn": "Dashboard खोलें",
        "logout_btn": "लॉगआउट",
        "switch_btn": "Token बदलें",
    },
    "hinglish": {
        "welcome_guest": (
            "<b>Welcome to 𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ</b>\n\n"
            "Apne GitHub repos, files/ZIP upload, aur Actions seedha Telegram se manage karne ke liye "
            "apna GitHub token connect karo.\n\n"
            "<i>Token encrypted rehta hai aur aapka message turant auto-delete ho jata hai.</i>"
        ),
        "connect_btn": "Connect GitHub Token",
        "help_btn": "Help",
        "lang_btn": "Language",
        "owner_btn": "Owner",
        "support_btn": "Support",
        "updates_btn": "Updates",
        "send_token": (
            "<b>Apna GitHub Classic Token (<code>ghp_...</code>) bhejo</b>\n\n"
            "Required scopes: <code>repo</code> aur <code>workflow</code>\n"
            "Save hote hi aapka message turant delete ho jayega.\n\n"
            "Cancel karne ke liye /cancel bhejo."
        ),
        "connected": "<b>@{login}</b> connect ho gaya. Token message auto-delete kar diya.",
        "repos_btn": "Repositories",
        "new_repo_btn": "New Repo",
        "dash_btn": "Open Dashboard",
        "logout_btn": "Logout",
        "switch_btn": "Switch Token",
    },
    "ru": {
        "welcome_guest": (
            "<b>Добро пожаловать в 𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ</b>\n\n"
            "Подключите токен GitHub, чтобы управлять репозиториями, файлами, ZIP и Actions прямо из Telegram.\n\n"
            "<i>Токены шифруются, сообщение удаляется автоматически.</i>"
        ),
        "connect_btn": "Подключить GitHub Token",
        "help_btn": "Помощь",
        "lang_btn": "Язык",
        "owner_btn": "Владелец",
        "support_btn": "Поддержка",
        "updates_btn": "Обновления",
        "send_token": (
            "<b>Отправьте ваш GitHub Classic Token (<code>ghp_...</code>)</b>\n\n"
            "Права: <code>repo</code> и <code>workflow</code>\n"
            "Сообщение будет удалено сразу после сохранения."
        ),
        "connected": "Подключено как <b>@{login}</b>. Сообщение удалено.",
        "repos_btn": "Репозитории",
        "new_repo_btn": "Новый репо",
        "dash_btn": "Панель репо",
        "logout_btn": "Выйти",
        "switch_btn": "Сменить токен",
    },
}


def tr(lang: str, key: str) -> str:
    return LANGS.get(lang or "en", LANGS["en"]).get(key, LANGS["en"][key])


# ---------------------------------------------------------------------------
# At-Rest Token Encryption + SQLite Storage (stdlib only)
# ---------------------------------------------------------------------------
def _load_master_key() -> bytes:
    env_key = os.getenv("MASTER_SECRET", "").strip()
    if env_key:
        return hashlib.sha256(env_key.encode("utf-8")).digest()
    if os.path.exists(SECRET_FILE):
        with open(SECRET_FILE, "rb") as f:
            raw = f.read().strip()
            if len(raw) >= 32:
                return hashlib.sha256(raw).digest()
    # Stable fallback derived from BOT_TOKEN so Heroku dyno restarts never invalidate keys
    return hashlib.sha256(f"ego-gitbot-master:{BOT_TOKEN}".encode("utf-8")).digest()


MASTER_KEY = _load_master_key()


def _keystream(nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hmac.new(MASTER_KEY, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest())
        counter += 1
    return bytes(out[:length])


def encrypt_token(plain: str) -> str:
    data = plain.encode("utf-8")
    nonce = secrets.token_bytes(16)
    ct = bytes(a ^ b for a, b in zip(data, _keystream(nonce, len(data))))
    tag = hmac.new(MASTER_KEY, nonce + ct, hashlib.sha256).digest()[:16]
    return base64.urlsafe_b64encode(nonce + tag + ct).decode("ascii")


def decrypt_token(blob: str) -> str:
    raw = base64.urlsafe_b64decode(blob.encode("ascii"))
    nonce, tag, ct = raw[:16], raw[16:32], raw[32:]
    expected = hmac.new(MASTER_KEY, nonce + ct, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, expected):
        raise ValueError("Token integrity check failed")
    return bytes(a ^ b for a, b in zip(ct, _keystream(nonce, len(ct)))).decode("utf-8")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                gh_login TEXT,
                enc_token TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bot_users (
                user_id INTEGER PRIMARY KEY,
                first_name TEXT,
                username TEXT,
                lang TEXT DEFAULT '',
                joined_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
            """
        )
        # Auto-migrate older DB schemas cleanly
        cols = [r[1] for r in conn.execute("PRAGMA table_info(bot_users)").fetchall()]
        if "lang" not in cols:
            conn.execute("ALTER TABLE bot_users ADD COLUMN lang TEXT DEFAULT ''")
        if "last_repo" not in cols:
            conn.execute("ALTER TABLE bot_users ADD COLUMN last_repo TEXT DEFAULT ''")
        if "last_branch" not in cols:
            conn.execute("ALTER TABLE bot_users ADD COLUMN last_branch TEXT DEFAULT 'main'")
        if "skip_ci" not in cols:
            conn.execute("ALTER TABLE bot_users ADD COLUMN skip_ci INTEGER DEFAULT 0")
        if "ai_provider" not in cols:
            conn.execute("ALTER TABLE bot_users ADD COLUMN ai_provider TEXT DEFAULT ''")
        if "enc_ai_key" not in cols:
            conn.execute("ALTER TABLE bot_users ADD COLUMN enc_ai_key TEXT DEFAULT ''")
        if "banned" not in cols:
            conn.execute("ALTER TABLE bot_users ADD COLUMN banned INTEGER DEFAULT 0")
        conn.commit()
    cloud_restore_db()


def _cloud_bg(fn, *args):
    if _MONGO_DB is None:
        return
    def _runner():
        try:
            fn(*args)
        except Exception as exc:
            log.warning("Cloud DB sync error: %s", exc)
    threading.Thread(target=_runner, daemon=True).start()


def _cloud_upsert_user(uid: int):
    if _MONGO_DB is None:
        return
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT user_id, gh_login, enc_token, updated_at FROM users WHERE user_id=?",
            (uid,),
        ).fetchone()
    if row:
        _MONGO_DB["users"].update_one(
            {"_id": int(row[0])},
            {"$set": {"user_id": int(row[0]), "gh_login": row[1], "enc_token": row[2], "updated_at": row[3]}},
            upsert=True,
        )


def _cloud_delete_user(uid: int):
    if _MONGO_DB is None:
        return
    _MONGO_DB["users"].delete_one({"_id": int(uid)})


def _cloud_upsert_bot_user(uid: int):
    if _MONGO_DB is None:
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM bot_users WHERE user_id=?", (uid,)).fetchone()
    if row:
        doc = dict(row)
        _MONGO_DB["bot_users"].update_one({"_id": int(uid)}, {"$set": doc}, upsert=True)


def _cloud_upsert_setting(key: str, value: str | None):
    if _MONGO_DB is None:
        return
    if value is None:
        _MONGO_DB["settings"].delete_one({"_id": key})
    else:
        _MONGO_DB["settings"].update_one({"_id": key}, {"$set": {"key": key, "value": value}}, upsert=True)


def cloud_restore_db():
    """Connect to MongoDB (if MONGO_URI is set) and restore ALL users, settings & tokens into SQLite."""
    global _MONGO_DB
    if not MONGO_URI:
        return
    if MongoClient is None:
        log.warning("MONGO_URI is set, but pymongo is not installed! Add pymongo & dnspython to requirements.txt.")
        return
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=6000)
        client.admin.command("ping")
        db = client[MONGO_DB_NAME]
        _MONGO_DB = db
        u_cnt = bu_cnt = s_cnt = 0
        with sqlite3.connect(DB_PATH) as conn:
            for doc in db["users"].find():
                uid = doc.get("user_id", doc.get("_id"))
                enc = doc.get("enc_token")
                if uid is not None and enc:
                    conn.execute(
                        """
                        INSERT INTO users (user_id, gh_login, enc_token, updated_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(user_id) DO UPDATE SET
                          gh_login=excluded.gh_login,
                          enc_token=excluded.enc_token,
                          updated_at=excluded.updated_at
                        """,
                        (int(uid), doc.get("gh_login", ""), enc, doc.get("updated_at") or ""),
                    )
                    u_cnt += 1
            for doc in db["bot_users"].find():
                uid = doc.get("user_id", doc.get("_id"))
                if uid is not None:
                    conn.execute(
                        """
                        INSERT INTO bot_users (
                            user_id, first_name, username, lang, joined_at,
                            last_repo, last_branch, skip_ci, ai_provider, enc_ai_key, banned
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(user_id) DO UPDATE SET
                          first_name=excluded.first_name,
                          username=excluded.username,
                          lang=excluded.lang,
                          last_repo=excluded.last_repo,
                          last_branch=excluded.last_branch,
                          skip_ci=excluded.skip_ci,
                          ai_provider=excluded.ai_provider,
                          enc_ai_key=excluded.enc_ai_key,
                          banned=excluded.banned
                        """,
                        (
                            int(uid),
                            doc.get("first_name", ""),
                            doc.get("username", ""),
                            doc.get("lang", ""),
                            doc.get("joined_at") or "",
                            doc.get("last_repo", ""),
                            doc.get("last_branch", "main"),
                            int(doc.get("skip_ci") or 0),
                            doc.get("ai_provider", ""),
                            doc.get("enc_ai_key", ""),
                            int(doc.get("banned") or 0),
                        ),
                    )
                    bu_cnt += 1
            for doc in db["settings"].find():
                k = doc.get("key", doc.get("_id"))
                v = doc.get("value")
                if k and v is not None:
                    conn.execute(
                        "INSERT INTO settings (key, value) VALUES (?, ?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (str(k), str(v)),
                    )
                    s_cnt += 1
            conn.commit()
        log.info("MongoDB Cloud Sync ACTIVE — restored %s tokens, %s users, %s settings", u_cnt, bu_cnt, s_cnt)
    except Exception as exc:
        _MONGO_DB = None
        log.warning("MongoDB Cloud Sync failed (falling back to local SQLite): %s", exc)



def is_banned(uid: int) -> bool:
    if is_owner_id(uid):
        return False
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT banned FROM bot_users WHERE user_id=?", (uid,)).fetchone()
    return bool(row and row[0])


def set_banned(uid: int, flag: bool):
    if is_owner_id(uid):
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO bot_users (user_id, banned) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET banned=excluded.banned",
            (uid, 1 if flag else 0),
        )
        conn.commit()
    _cloud_bg(_cloud_upsert_bot_user, uid)


def count_banned() -> int:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT COUNT(*) FROM bot_users WHERE banned=1").fetchone()
    return int(row[0] if row else 0)


def count_ai_users() -> int:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT COUNT(*) FROM bot_users WHERE enc_ai_key != ''").fetchone()
    return int(row[0] if row else 0)


def get_recent_users(limit: int = 20) -> list[tuple]:
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            """
            SELECT b.user_id, b.first_name, b.username, b.banned, u.gh_login
            FROM bot_users b
            LEFT JOIN users u ON u.user_id = b.user_id
            ORDER BY b.joined_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()


def is_maintenance() -> bool:
    return get_setting("maintenance_mode") == "1"


def maintenance_text() -> str:
    return (
        f"<b>{ego_font('Maintenance Mode')}</b>\n\n"
        f"<blockquote>{ego_font('Bot is temporarily under upgrade.')}\n"
        f"{ego_font('Please try again in a few minutes.')}</blockquote>\n\n"
        "<b>© 2026 𝐄ɢᴏ 𝐍ᴇᴛᴡᴏʀᴋs</b>"
    )

def is_owner_id(uid: int) -> bool:
    return bool(OWNER_ID and uid == OWNER_ID)


def touch_bot_user(user) -> bool:
    """Upsert user into bot_users. Returns True if this is a brand-new user."""
    if not user:
        return False
    with sqlite3.connect(DB_PATH) as conn:
        existed = conn.execute(
            "SELECT 1 FROM bot_users WHERE user_id=?",
            (user.id,),
        ).fetchone() is not None
        conn.execute(
            """
            INSERT INTO bot_users (user_id, first_name, username)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
              first_name=excluded.first_name,
              username=excluded.username
            """,
            (user.id, user.first_name or "", user.username or ""),
        )
        conn.commit()
    _cloud_bg(_cloud_upsert_bot_user, user.id)
    return not existed


def get_logger_id() -> int:
    saved = get_setting("logger_id")
    if saved is not None:
        try:
            return int(saved)
        except Exception:
            return 0
    if LOGGER_ID:
        return LOGGER_ID
    return OWNER_ID


async def send_log_event(bot, html_text: str):
    chat_id = get_logger_id()
    if not chat_id:
        return
    media_id = get_setting("logger_media_id")
    media_type = get_setting("logger_media_type") or "photo"
    try:
        if media_id:
            if media_type == "video":
                await bot.send_video(chat_id=chat_id, video=media_id, caption=html_text, parse_mode=ParseMode.HTML)
                return
            if media_type == "animation":
                await bot.send_animation(chat_id=chat_id, animation=media_id, caption=html_text, parse_mode=ParseMode.HTML)
                return
            await bot.send_photo(chat_id=chat_id, photo=media_id, caption=html_text, parse_mode=ParseMode.HTML)
            return
        await bot.send_message(
            chat_id=chat_id,
            text=html_text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except Exception as exc:
        log.warning("Logger send failed (chat_id=%s): %s", chat_id, exc)


async def log_bot_started(bot):
    try:
        me = await bot.get_me()
        bot_name = esc(me.first_name or "EGO GitBot")
        bot_un = f"@{esc(me.username)}" if me.username else f"ID:{me.id}"
    except Exception:
        bot_name, bot_un = "EGO GitBot", "—"
    ai_lbl = "Active" if (GEMINI_API_KEY or GROQ_API_KEY) else "User Keys"
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    text = (
        f"<b>⚡ {ego_font('Bot Started')}  •  𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ</b>\n\n"
        f"<blockquote>"
        f"{ego_font('Bot')}: <b>{bot_name}</b> (<code>{bot_un}</code>)\n"
        f"{ego_font('Version')}: <code>v7.3</code>  •  {ego_font('Ai')}: <code>{ai_lbl}</code>\n"
        f"{ego_font('Users')}: <code>{count_bot_users()}</code>  •  {ego_font('GitHub Linked')}: <code>{count_users()}</code>\n"
        f"{ego_font('Time')}: <code>{ts}</code>"
        f"</blockquote>"
    )
    await send_log_event(bot, text)


async def log_new_user(bot, user):
    if not user or is_owner_id(user.id):
        return
    fname = esc(user.full_name or user.first_name or "User")
    uname = f"@{esc(user.username)}" if user.username else "<i>None</i>"
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    text = (
        f"<b>✦ {ego_font('New User Started Bot')}</b>\n\n"
        f"<blockquote>"
        f"{ego_font('Name')}: <a href=\"tg://user?id={user.id}\">{fname}</a>\n"
        f"{ego_font('Username')}: {uname}\n"
        f"{ego_font('User Id')}: <code>{user.id}</code>\n"
        f"{ego_font('Total Users')}: <code>{count_bot_users()}</code>\n"
        f"{ego_font('Time')}: <code>{ts}</code>"
        f"</blockquote>"
    )
    await send_log_event(bot, text)


def get_user_lang(uid: int) -> str:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT lang FROM bot_users WHERE user_id=?", (uid,)).fetchone()
    return (row[0] or "") if row else ""



def save_user_prefs(uid: int, repo: str | None = None, branch: str | None = None, skip_ci: bool | None = None):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO bot_users (user_id) VALUES (?) ON CONFLICT(user_id) DO NOTHING",
            (uid,),
        )
        if repo is not None:
            conn.execute("UPDATE bot_users SET last_repo=? WHERE user_id=?", (repo or "", uid))
        if branch is not None:
            conn.execute("UPDATE bot_users SET last_branch=? WHERE user_id=?", (branch or "main", uid))
        if skip_ci is not None:
            conn.execute("UPDATE bot_users SET skip_ci=? WHERE user_id=?", (1 if skip_ci else 0, uid))
        conn.commit()
    _cloud_bg(_cloud_upsert_bot_user, uid)


def load_user_prefs(uid: int) -> dict:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT last_repo, last_branch, skip_ci FROM bot_users WHERE user_id=?",
            (uid,),
        ).fetchone()
    if not row:
        return {"repo": None, "branch": "main", "skip_ci": False}
    return {
        "repo": (row[0] or None),
        "branch": (row[1] or "main"),
        "skip_ci": bool(row[2]),
    }


def strip_zip_wrapper(paths: list[str]) -> bool:
    """Return True if all non-empty zip paths share a single top-level folder."""
    roots = set()
    for path in paths:
        parts = [pt for pt in path.strip("/").split("/") if pt]
        if len(parts) < 2:
            return False
        roots.add(parts[0])
    return len(roots) == 1

def set_user_lang(uid: int, lang: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO bot_users (user_id, lang) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET lang=excluded.lang",
            (uid, lang),
        )
        conn.commit()
    _cloud_bg(_cloud_upsert_bot_user, uid)


def get_all_bot_user_ids() -> list[int]:
    with sqlite3.connect(DB_PATH) as conn:
        r1 = conn.execute("SELECT user_id FROM bot_users").fetchall()
        r2 = conn.execute("SELECT user_id FROM users").fetchall()
    return sorted({int(r[0]) for r in r1 + r2})


def count_bot_users() -> int:
    return len(get_all_bot_user_ids())


def set_setting(key: str, value: str | None):
    with sqlite3.connect(DB_PATH) as conn:
        if value is None:
            conn.execute("DELETE FROM settings WHERE key=?", (key,))
        else:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )
        conn.commit()
    _cloud_bg(_cloud_upsert_setting, key, value)


def get_setting(key: str) -> str | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def save_user_token(user_id: int, gh_login: str, token: str):
    global _OWNER_LOGGED_OUT, _OWNER_GH_LOGIN
    if is_owner_id(user_id):
        _OWNER_LOGGED_OUT = False
        _OWNER_GH_LOGIN = gh_login
    enc = encrypt_token(token)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO users (user_id, gh_login, enc_token, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
              gh_login=excluded.gh_login,
              enc_token=excluded.enc_token,
              updated_at=CURRENT_TIMESTAMP
            """,
            (user_id, gh_login, enc),
        )
        conn.commit()
    _cloud_bg(_cloud_upsert_user, user_id)


def get_user_record(user_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT gh_login, enc_token FROM users WHERE user_id=?", (user_id,)
        ).fetchone()
    if row:
        try:
            return {"login": row[0], "token": decrypt_token(row[1])}
        except Exception:
            pass
    if is_owner_id(user_id) and GITHUB_TOKEN and not _OWNER_LOGGED_OUT:
        return {"login": _OWNER_GH_LOGIN or GITHUB_USERNAME, "token": GITHUB_TOKEN}
    return None


def delete_user_record(user_id: int):
    global _OWNER_LOGGED_OUT
    if is_owner_id(user_id):
        _OWNER_LOGGED_OUT = True
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM users WHERE user_id=?", (user_id,))
        conn.commit()
    _cloud_bg(_cloud_delete_user, user_id)


def count_users() -> int:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT COUNT(*) FROM users").fetchone()
    return int(row[0] if row else 0)


SESSIONS: dict[int, dict] = {}


def get_sess(uid: int) -> dict:
    if uid not in SESSIONS:
        prefs = load_user_prefs(uid)
        SESSIONS[uid] = {
            "repo": prefs["repo"],
            "branch": prefs["branch"],
            "path": "",
            "skip_ci": prefs["skip_ci"],
            "awaiting": None,
            "temp": {},
            "pending_files": [],
            "cached_repos": [],
            "cached_entries": [],
            "cached_branches": [],
            "cached_wfs": [],
        }
    return SESSIONS[uid]


def clean_filename(name: str) -> str:
    name = name.strip().replace("\\", "/").split("/")[-1]
    name = re.sub(r"\s*\(\d+\)(?=\.[^.]+$|$)", "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name



# ---------------------------------------------------------------------------
# Signature Font (Bold Serif + Small-Caps) & Smooth Minimal Animation
# ---------------------------------------------------------------------------
_BOLD_SERIF_UPPER = {chr(ord("A") + i): ch for i, ch in enumerate("𝐀𝐁𝐂𝐃𝐄𝐅𝐆𝐇𝐈𝐉𝐊𝐋𝐌𝐍𝐎𝐏𝐐𝐑𝐒𝐓𝐔𝐕𝐖𝐗𝐘𝐙")}
_SMALL_CAPS = str.maketrans(
    "abcdefghijklmnopqrstuvwxyz",
    "ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ",
)


def ego_font(text: str) -> str:
    """Apply EGO NETWORKS Bold Serif (caps) + Small-Caps (lower) style."""
    out = []
    for ch in text:
        if ch in _BOLD_SERIF_UPPER:
            out.append(_BOLD_SERIF_UPPER[ch])
        else:
            out.append(ch.translate(_SMALL_CAPS))
    return "".join(out)



_BTN_PARAMS = set(inspect.signature(InlineKeyboardButton.__init__).parameters.keys())


def btn(
    text: str,
    callback_data: str | None = None,
    url: str | None = None,
    style: str | None = None,
    emoji_id: str | None = None,
) -> InlineKeyboardButton:
    """Create a Telegram Bot API 9.4 styled button (primary=Blue, success=Green, danger=Red).
    Works cleanly on any python-telegram-bot v20/21/22+ version; style is 100% FREE (no Premium needed).
    """
    kwargs = {"text": text}
    if callback_data is not None:
        kwargs["callback_data"] = callback_data
    if url is not None:
        kwargs["url"] = url
    extra = {}
    if style in ("primary", "success", "danger"):
        if "style" in _BTN_PARAMS:
            kwargs["style"] = style
        else:
            extra["style"] = style
    if emoji_id:
        if "icon_custom_emoji_id" in _BTN_PARAMS:
            kwargs["icon_custom_emoji_id"] = emoji_id
        else:
            extra["icon_custom_emoji_id"] = emoji_id
    if extra:
        kwargs["api_kwargs"] = extra
    return InlineKeyboardButton(**kwargs)

def fmt_uptime() -> str:
    secs = int(max(0, time.time() - BOT_START_TS))
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    if d:
        return f"{d}d {h}h {m}m"
    if h:
        return f"{h}h {m}m"
    return f"{m}m {s}s"


async def animate_progress(msg, label: str, steps: int = 3, delay: float = 0.24):
    """Smooth minimal luxury loading bar animation."""
    frames = ["▸ ▫▫▫", "▸ ▸▫▫", "▸ ▸▸▫", "▸ ▸▸▸"]
    for i in range(1, min(steps + 1, len(frames))):
        try:
            await msg.edit_text(
                f"<b>{ego_font(label)}</b>\n<code>{frames[i]}</code>",
                parse_mode=ParseMode.HTML,
            )
            await asyncio.sleep(delay)
        except Exception:
            break

def esc(text) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def gh_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "EGO-GitBot/6.0",
    }


async def gh_req(
    token: str,
    method: str,
    path: str,
    json_body: dict = None,
    params: dict = None,
    raw: bool = False,
):
    url = f"{GH_API}{path}"
    timeout = aiohttp.ClientTimeout(total=50)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.request(
            method, url, headers=gh_headers(token), json=json_body, params=params, allow_redirects=True
        ) as resp:
            if raw:
                return resp.status, await resp.read()
            if resp.status == 204:
                return resp.status, {}
            try:
                data = await resp.json()
            except Exception:
                data = {"message": (await resp.text())[:260]}
            return resp.status, data


async def gh_req_headers(token: str, method: str, path: str, params: dict = None):
    url = f"{GH_API}{path}"
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.request(method, url, headers=gh_headers(token), params=params, allow_redirects=True) as resp:
            try:
                data = await resp.json()
            except Exception:
                data = {"message": (await resp.text())[:260]}
            return resp.status, data, dict(resp.headers)


def commit_msg(sess: dict, msg: str) -> str:
    return f"{msg} [skip ci]" if sess.get("skip_ci") and "[skip ci]" not in msg else msg


# ---------------------------------------------------------------------------
# Clean Minimal UI Builders
# ---------------------------------------------------------------------------
def lang_picker_text() -> str:
    return (
        f"<b>𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ  •  {ego_font('Select Language')}</b>\n\n"
        "<blockquote>"
        f"▸ {ego_font('Choose your language')}\n"
        "▸ अपनी भाषा चुनें\n"
        f"▸ {ego_font('Apni language choose karo')}\n"
        "▸ Выберите язык"
        "</blockquote>\n\n"
        "<b>© 2026 𝐄ɢᴏ 𝐍ᴇᴛᴡᴏʀᴋs</b>"
    )


def lang_picker_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            btn(ego_font("English"), callback_data="setlang:en", style="primary"),
            btn("हिन्दी", callback_data="setlang:hi"),
        ],
        [
            btn(ego_font("Hinglish"), callback_data="setlang:hinglish", style="success"),
            btn("Русский", callback_data="setlang:ru"),
        ],
    ])


def home_text(uid: int, user_rec: dict | None, sess: dict) -> str:
    lang = get_user_lang(uid) or "en"
    if not user_rec:
        return (
            f"<b>𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ  •  {ego_font('Ai Edition')}</b>\n\n"
            f"<blockquote>{tr(lang, 'welcome_guest')}</blockquote>\n\n"
            "<b>© 2026 𝐄ɢᴏ 𝐍ᴇᴛᴡᴏʀᴋs</b>"
        )
    repo_line = f"<code>{esc(sess['repo'])}</code>" if sess.get("repo") else "<i>None</i>"
    skip_lbl = "ON" if sess.get("skip_ci") else "OFF"
    ai_lbl = esc(ai_status_label(uid))
    return (
        f"<b>𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ  •  {ego_font('Control Panel')}</b>\n\n"
        f"<blockquote>"
        f"{ego_font('Account')}: <code>@{esc(user_rec['login'])}</code>\n"
        f"{ego_font('Repository')}: {repo_line}\n"
        f"{ego_font('Branch')}: <code>{esc(sess['branch'])}</code>  •  skip-ci: <code>{skip_lbl}</code>\n"
        f"{ego_font('Ai Engine')}: <code>{ai_lbl}</code>"
        f"</blockquote>\n\n"
        "<b>© 2026 𝐄ɢᴏ 𝐍ᴇᴛᴡᴏʀᴋs</b>"
    )


def home_kb(uid: int, user_rec: dict | None, sess: dict) -> InlineKeyboardMarkup:
    lang = get_user_lang(uid) or "en"
    if not user_rec:
        rows = [
            [btn(f"◈ {ego_font(tr(lang, 'connect_btn'))}", callback_data="login", style="primary")],
            [
                btn(ego_font(tr(lang, "help_btn")), callback_data="token_help"),
                btn(ego_font(tr(lang, "lang_btn")), callback_data="lang_menu"),
            ],
            [
                btn(ego_font(tr(lang, "owner_btn")), url=OWNER_URL),
                btn(ego_font(tr(lang, "support_btn")), url=SUPPORT_URL),
                btn(ego_font(tr(lang, "updates_btn")), url=UPDATES_URL),
            ],
        ]
    else:
        rows = [
            [btn(f"◈ {ego_font('Repositories')}", callback_data="repos:0", style="primary")],
            [btn(f"＋ {ego_font('New Repository')}", callback_data="new_repo", style="success")],
        ]
        if sess.get("repo"):
            rows.append([btn(f"▸ {ego_font('Active Dashboard')}", callback_data="repo_dash", style="primary")])
        rows.extend([
            [
                btn(ego_font("Profile"), callback_data="gh_profile", style="primary"),
                btn(ego_font("Inbox"), callback_data="gh_inbox", style="primary"),
            ],
            [
                btn(ego_font("Starred"), callback_data="gh_starred"),
                btn(ego_font("Followers"), callback_data="gh_followers"),
            ],
            [
                btn(ego_font("Search"), callback_data="search_hub", style="primary"),
                btn(ego_font("Gists"), callback_data="gh_gists"),
            ],
            [
                btn(ego_font("Organizations"), callback_data="gh_orgs"),
                btn(ego_font("Account"), callback_data="account_menu"),
            ],
            [btn(f"✦ {ego_font('Ai Agent & Studio')}", callback_data="ai_studio", style="primary")],
            [
                btn(ego_font("Help"), callback_data="token_help"),
                btn(ego_font("Language"), callback_data="lang_menu"),
            ],
            [
                btn(ego_font("Owner"), url=OWNER_URL),
                btn(ego_font("Support"), url=SUPPORT_URL),
                btn(ego_font("Updates"), url=UPDATES_URL),
            ],
        ])
    if is_owner_id(uid):
        rows.append([btn(f"⚡ {ego_font('Owner Suite')}", callback_data="owner_panel", style="danger")])
    return InlineKeyboardMarkup(rows)


def owner_panel_text() -> str:
    has_pic = "SET" if get_setting("start_media_id") else "OFF"
    maint = "ON" if is_maintenance() else "OFF"
    try:
        db_kb = round(os.path.getsize(DB_PATH) / 1024, 1)
    except Exception:
        db_kb = 0.0
    srv_ai = (
        "Gemini + Groq"
        if (GEMINI_API_KEY and GROQ_API_KEY)
        else ("Gemini" if GEMINI_API_KEY else ("Groq" if GROQ_API_KEY else "None"))
    )
    return (
        f"<b>𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ  •  {ego_font('Owner Suite')}</b>\n"
        f"<i>{ego_font('Private Admin Control — Locked to Owner ID')}</i>\n\n"
        f"<blockquote>"
        f"{ego_font('Total Users')}: <code>{count_bot_users()}</code>  •  {ego_font('Banned')}: <code>{count_banned()}</code>\n"
        f"{ego_font('GitHub Linked')}: <code>{count_users()}</code>  •  {ego_font('Ai Keys')}: <code>{count_ai_users()}</code>\n"
        f"{ego_font('Server Ai')}: <code>{srv_ai}</code>\n"
        f"{ego_font('Start Banner')}: <code>{has_pic}</code>  •  {ego_font('Maint')}: <code>{maint}</code>\n"
        f"{ego_font('Logger')}: <code>{get_logger_id() or 'OFF'}</code>  •  {ego_font('Log Pic')}: <code>{'SET' if get_setting('logger_media_id') else 'OFF'}</code>\n"
        f"{ego_font('Cloud Db')}: <code>{'MongoDB ✓' if _MONGO_DB is not None else 'Local SQLite'}</code>  •  {ego_font('Db')}: <code>{db_kb} KB</code>\n"
        f"{ego_font('Uptime')}: <code>{fmt_uptime()}</code>"
        f"</blockquote>\n\n"
        f"<b>{ego_font('Commands')}:</b> <code>/owner</code>  <code>/broadcast</code>  <code>/users</code>  <code>/ban</code>  <code>/unban</code>  <code>/maint</code>  <code>/backup</code>  <code>/setlogger</code>"
    )


def owner_panel_kb() -> InlineKeyboardMarkup:
    maint_lbl = f"{ego_font('Maint')}: ON" if is_maintenance() else f"{ego_font('Maint')}: OFF"
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(ego_font("Start Media"), callback_data="owner_set_media"),
            InlineKeyboardButton(ego_font("Clear Media"), callback_data="owner_clear_media"),
        ],
        [
            InlineKeyboardButton(ego_font("Broadcast All"), callback_data="owner_broadcast"),
            InlineKeyboardButton(maint_lbl, callback_data="owner_toggle_maint"),
        ],
        [
            InlineKeyboardButton(ego_font("Users List"), callback_data="owner_users"),
            InlineKeyboardButton(ego_font("Ban / Unban"), callback_data="owner_ban_menu"),
        ],
        [
            btn(ego_font("Logger Settings"), callback_data="owner_logger_menu", style="primary"),
            InlineKeyboardButton(ego_font("Export Backup"), callback_data="owner_backup"),
        ],
        [
            btn(ego_font("Ai Model"), callback_data="owner_ai_model", style="primary"),
            InlineKeyboardButton(ego_font("All Commands"), callback_data="owner_cmds"),
        ],
        [
            InlineKeyboardButton(ego_font("Refresh"), callback_data="owner_panel"),
            InlineKeyboardButton(ego_font("Home"), callback_data="home"),
        ],
    ])


async def _send_or_edit(msg_target, text: str, kb: InlineKeyboardMarkup | None, edit: bool = True):
    if edit:
        try:
            if (
                getattr(msg_target, "photo", None)
                or getattr(msg_target, "video", None)
                or getattr(msg_target, "animation", None)
            ):
                return await msg_target.edit_caption(caption=text, parse_mode=ParseMode.HTML, reply_markup=kb)
            return await msg_target.edit_text(
                text, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True
            )
        except Exception:
            pass
    return await msg_target.reply_text(
        text, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True
    )


async def send_home_screen(msg, uid: int, edit: bool = False):
    rec = get_user_record(uid)
    sess = get_sess(uid)
    text = home_text(uid, rec, sess)
    kb = home_kb(uid, rec, sess)
    if not edit:
        media_id = get_setting("start_media_id")
        media_type = get_setting("start_media_type") or "photo"
        if media_id:
            try:
                if media_type == "video":
                    return await msg.reply_video(video=media_id, caption=text, parse_mode=ParseMode.HTML, reply_markup=kb)
                if media_type == "animation":
                    return await msg.reply_animation(animation=media_id, caption=text, parse_mode=ParseMode.HTML, reply_markup=kb)
                return await msg.reply_photo(photo=media_id, caption=text, parse_mode=ParseMode.HTML, reply_markup=kb)
            except Exception:
                pass
    return await _send_or_edit(msg, text, kb, edit=edit)


async def render_repo_dashboard(msg_target, uid: int, edit: bool = True):
    rec = get_user_record(uid)
    sess = get_sess(uid)
    if not rec:
        return await send_home_screen(msg_target, uid, edit=edit)
    if not sess.get("repo"):
        return await show_repos(msg_target, uid, 0, edit=edit)

    st, r = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}")
    if st != 200 or not isinstance(r, dict):
        return await _send_or_edit(
            msg_target,
            f"Could not load repo (HTTP {st}): {esc(r.get('message', ''))}",
            home_kb(uid, rec, sess),
            edit,
        )

    vis = "Private" if r.get("private") else "Public"
    desc = esc(r.get("description") or "— no description —")
    stars = r.get("stargazers_count", 0)
    forks = r.get("forks_count", 0)
    issues = r.get("open_issues_count", 0)
    updated = str(r.get("updated_at", "")).replace("T", " ")[:16]
    html_url = r.get("html_url", f"https://github.com/{sess['repo']}")

    text = (
        f"<b>◈ {esc(r.get('full_name', sess['repo']))}</b>\n\n"
        f"<blockquote>"
        f"<i>{desc}</i>\n"
        f"{ego_font(vis)}  •  ★ {stars}  •  {ego_font('Forks')} {forks}  •  {ego_font('Issues')} {issues}\n"
        f"{ego_font('Branch')}: <code>{esc(sess['branch'])}</code>\n"
        f"{ego_font('Updated')}: <code>{updated}</code>"
        f"</blockquote>"
    )
    kb = InlineKeyboardMarkup([
        [
            btn(ego_font("Files"), callback_data="browse:", style="primary"),
            btn(ego_font("Upload"), callback_data="upload_mode", style="success"),
        ],
        [
            btn(ego_font("New file"), callback_data="new_file"),
            btn(ego_font("Branches"), callback_data="branches"),
            btn(ego_font("Commits"), callback_data="commits"),
        ],
        [
            btn(ego_font("Issues"), callback_data="issues", style="primary"),
            btn(ego_font("Pull reqs"), callback_data="prs", style="success"),
            btn(ego_font("Actions"), callback_data="actions", style="primary"),
        ],
        [
            btn(ego_font("Releases"), callback_data="releases", style="success"),
            btn(ego_font("Collabs"), callback_data="collabs"),
            btn(ego_font("Readme"), callback_data="readme"),
        ],
        [
            btn(ego_font("Star"), callback_data="star_repo"),
            btn(ego_font("Fork"), callback_data="fork_repo"),
            btn(ego_font("Zip"), callback_data="dl_zip"),
        ],
        [
            btn(f"✦ {ego_font('Ai Studio')}", callback_data="ai_studio", style="primary"),
            btn(ego_font("Settings"), callback_data="settings"),
        ],
        [
            btn(ego_font("Open on GitHub"), url=html_url),
        ],
        [
            btn(ego_font("Repositories"), callback_data="repos:0", style="primary"),
            btn(ego_font("Home"), callback_data="home"),
        ],
    ])
    await _send_or_edit(msg_target, text, kb, edit)


async def show_repos(msg_target, uid: int, page: int = 0, edit: bool = True):
    rec = get_user_record(uid)
    sess = get_sess(uid)
    if not rec:
        return await send_home_screen(msg_target, uid, edit=edit)
    st, data = await gh_req(rec["token"], "GET", "/user/repos", params={"per_page": 100, "sort": "updated"})
    if st != 200 or not isinstance(data, list):
        return await _send_or_edit(
            msg_target,
            f"Failed to load repos (HTTP {st}): {esc(data.get('message', ''))}",
            home_kb(uid, rec, sess),
            edit,
        )
    sess["cached_repos"] = data
    per_page = 8
    start = page * per_page
    chunk = data[start:start + per_page]
    kb = []
    for idx, r in enumerate(chunk, start=start):
        tag = "🔒" if r.get("private") else "🌐"
        kb.append([InlineKeyboardButton(f"{tag} {r['name']}", callback_data=f"selrepo:{idx}")])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("‹ Prev", callback_data=f"repos:{page-1}"))
    if start + per_page < len(data):
        nav.append(InlineKeyboardButton("Next ›", callback_data=f"repos:{page+1}"))
    if nav:
        kb.append(nav)
    kb.append([
        btn(ego_font("Search"), callback_data="repo_search", style="primary"),
        btn(ego_font("New Repo"), callback_data="new_repo", style="success"),
        btn(ego_font("Home"), callback_data="home"),
    ])
    await _send_or_edit(
        msg_target,
        f"<b>◈ {ego_font('Your Repositories')}</b>  •  <code>{len(data)}</code>  (<code>Page {page+1}</code>)",
        InlineKeyboardMarkup(kb),
        edit,
    )


async def render_folder_page(msg_target, uid: int, page: int = 0, edit: bool = True):
    sess = get_sess(uid)
    entries = sess.get("cached_entries") or []
    folder_path = sess.get("path", "")
    per_page = 8
    total = len(entries)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    sess["folder_page"] = page

    start = page * per_page
    chunk = entries[start:start + per_page]
    kb = []
    for idx, e in enumerate(chunk, start=start):
        prefix = "📁 " if e.get("type") == "dir" else "📄 "
        kb.append([InlineKeyboardButton(f"{prefix}{e['name']}", callback_data=f"entry:{idx}")])

    pager = []
    if page > 0:
        pager.append(btn("‹ Prev", callback_data=f"fpage:{page - 1}"))
    if page + 1 < total_pages:
        pager.append(btn("Next ›", callback_data=f"fpage:{page + 1}"))
    if pager:
        kb.append(pager)

    kb.append([
        btn(f"↑ {ego_font('Upload Here')}", callback_data="upload_mode", style="success"),
        btn(ego_font("New File"), callback_data="new_file"),
    ])
    bottom = []
    if folder_path:
        parent = "/".join(folder_path.split("/")[:-1])
        bottom.append(btn(f"← {ego_font('Back')}", callback_data=f"bparent:{parent}"))
    bottom.append(btn(ego_font("Dashboard"), callback_data="repo_dash", style="primary"))
    kb.append(bottom)

    await _send_or_edit(
        msg_target,
        f"<b>◈ {esc(sess['repo'])}</b>\n"
        f"<blockquote>{ego_font('Branch')}: <code>{esc(sess['branch'])}</code>  •  {ego_font('Path')}: <code>/{esc(folder_path)}</code>\n"
        f"{ego_font('Page')}: <code>{page + 1}/{total_pages}</code>  •  <code>{total}</code> {ego_font('items')}</blockquote>",
        InlineKeyboardMarkup(kb),
        edit,
    )


async def show_folder(msg_target, uid: int, folder_path: str = "", edit: bool = True, page: int = 0):
    rec = get_user_record(uid)
    sess = get_sess(uid)
    folder_path = folder_path.strip("/")
    sess["path"] = folder_path
    enc_path = "/".join(quote(p, safe="") for p in folder_path.split("/") if p)
    ep = f"/repos/{sess['repo']}/contents/{enc_path}" if enc_path else f"/repos/{sess['repo']}/contents"
    st, data = await gh_req(rec["token"], "GET", ep, params={"ref": sess["branch"]})

    if st == 404:
        sess["cached_entries"] = []
        kb = InlineKeyboardMarkup([
            [btn(f"↑ {ego_font('Upload Here')}", callback_data="upload_mode", style="success"), btn(ego_font("New File"), callback_data="new_file")],
            [btn(ego_font("Dashboard"), callback_data="repo_dash", style="primary")],
        ])
        return await _send_or_edit(
            msg_target,
            f"<code>{esc(sess['repo'])}</code> → <code>/{esc(folder_path)}</code>\n\n<i>Empty folder.</i>",
            kb, edit,
        )
    if st != 200 or not isinstance(data, list):
        return await _send_or_edit(
            msg_target,
            f"Could not browse (HTTP {st}): {esc(data.get('message', ''))}",
            InlineKeyboardMarkup([[btn(ego_font("Dashboard"), callback_data="repo_dash", style="primary")]]),
            edit,
        )

    entries = sorted(data, key=lambda e: (0 if e.get("type") == "dir" else 1, e.get("name", "").lower()))
    sess["cached_entries"] = entries
    await render_folder_page(msg_target, uid, page=page, edit=edit)


async def show_upload_prompt(msg_target, uid: int, is_new_repo: bool = False, edit: bool = True):
    sess = get_sess(uid)
    sess["awaiting"] = "upload_queue"
    sess["temp"]["create_repo_after"] = is_new_repo
    n = len(sess["pending_files"])
    done_label = "Done — create repo" if is_new_repo else f"Done — upload ({n})"
    rows = []
    if n > 0 or is_new_repo:
        rows.append([btn(ego_font(done_label), callback_data="upload_done", style="success")])
    rows.append([btn(ego_font("Cancel"), callback_data="upload_cancel", style="danger")])
    text = (
        f"<b>↑ {ego_font('Upload Queue')}</b>  •  <code>+{n} pending</code>\n\n"
        "<blockquote>Send one or more files, or a <b>.zip</b> archive.\n"
        "Caption = optional folder path (e.g. <code>api</code>).\n"
        "Phone duplicates like <code>index (1).html</code> are cleaned automatically.</blockquote>\n"
        "All pending files commit in <b>1 atomic commit</b>."
    )
    await _send_or_edit(msg_target, text, InlineKeyboardMarkup(rows), edit)


# ---------------------------------------------------------------------------
# Smart Safety & Confirm Guard (v6.5)
# ---------------------------------------------------------------------------
_TEXT_CODE_EXTS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".html", ".htm", ".css",
    ".scss", ".md", ".txt", ".yml", ".yaml", ".toml", ".sh", ".bash",
    ".env", ".cfg", ".ini", ".xml", ".sql", ".java", ".c", ".cpp", ".h",
    ".go", ".rs", ".rb", ".php", ".dockerfile",
}
_SENSITIVE_FILES = {
    ".env", ".env.local", ".env.prod", ".env.production", ".env.development",
    "id_rsa", "id_ed25519", ".ego_gitbot_secret", "secrets.json", "credentials.json",
}
_SENSITIVE_EXTS = {".db", ".sqlite", ".sqlite3", ".pem", ".key", ".p12", ".pfx"}
_SECRET_PATTERNS = [
    ("GitHub Token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Google/Gemini Key", re.compile(r"\b(?:AIza[0-9A-Za-z_-]{30,}|AQ\.[A-Za-z0-9_-]{30,})\b")),
    ("Groq Key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("Telegram Bot Token", re.compile(r"\b\d{8,10}:AA[A-Za-z0-9_-]{30,}\b")),
]


def fmt_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{round(n / 1024, 1)} KB"
    return f"{round(n / (1024 * 1024), 2)} MB"


def analyze_file_safety(target_path: str, raw_bytes: bytes, uploaded_name: str | None = None) -> list[str]:
    """Run smart pre-commit checks: filename/ext mismatch, binary-in-text, syntax, secrets."""
    warnings: list[str] = []
    target_base = target_path.rsplit("/", 1)[-1]
    _, target_ext = os.path.splitext(target_base.lower())

    # 1. Filename / extension mismatch when replacing a specific file
    if uploaded_name:
        up_clean = clean_filename(uploaded_name)
        _, up_ext = os.path.splitext(up_clean.lower())
        if target_ext and up_ext and target_ext != up_ext:
            warnings.append(
                f"⚠️ <b>Wrong file type:</b> target is <code>{esc(target_base)}</code>, "
                f"but uploaded <code>{esc(up_clean)}</code>"
            )
        elif up_clean.lower() != target_base.lower():
            warnings.append(
                f"⚠️ <b>Filename mismatch:</b> replacing <code>{esc(target_base)}</code> "
                f"with <code>{esc(up_clean)}</code>"
            )

    # 2. Empty file or binary data uploaded into a text/code file
    if len(raw_bytes) == 0:
        if target_base.lower() not in ("__init__.py", ".gitkeep", ".keep", ".nojekyll"):
            warnings.append(f"⚠️ <b>Empty file:</b> <code>{esc(target_base)}</code> is 0 B")
        return warnings

    is_binary = b"\x00" in raw_bytes[:512]
    if is_binary and target_ext in _TEXT_CODE_EXTS:
        warnings.append(
            f"⚠️ <b>Binary data detected:</b> uploaded file doesn't look like valid <code>{esc(target_ext)}</code> text"
        )

    # 3. Sensitive file check (.env, .db, .pem, .key, etc.)
    tlow = target_base.lower()
    if (tlow in _SENSITIVE_FILES or target_ext in _SENSITIVE_EXTS) and not any(
        k in tlow for k in ("example", "sample", "template")
    ):
        warnings.append(
            f"🔐 <b>Sensitive file:</b> <code>{esc(target_base)}</code> — avoid pushing private secrets/DBs"
        )

    # 4. Syntax & Secret scans for text files
    if not is_binary and len(raw_bytes) <= 350_000:
        text = raw_bytes.decode("utf-8", errors="replace")
        if target_ext == ".py":
            try:
                ast.parse(text)
            except SyntaxError as e:
                ln = e.lineno or "?"
                msg = (e.msg or "syntax error")[:75]
                warnings.append(f"⚠️ <b>Python syntax error</b> (line {ln}): <code>{esc(msg)}</code>")
        elif target_ext == ".json":
            try:
                json.loads(text)
            except Exception as e:
                warnings.append(f"⚠️ <b>Invalid JSON:</b> <code>{esc(str(e)[:75])}</code>")

        if not any(k in tlow for k in ("example", "sample", "template")):
            hits = [label for label, pat in _SECRET_PATTERNS if pat.search(text)]
            if hits:
                warnings.append(
                    f"🔐 <b>Possible secret leak:</b> {', '.join(hits)} in <code>{esc(target_base)}</code>"
                )

    return warnings


def compute_diff_summary(old_bytes: bytes | None, new_bytes: bytes) -> str:
    """Return a concise +added / -removed line summary between old and new file versions."""
    if old_bytes is None:
        return ""
    if old_bytes == new_bytes:
        return "ℹ️ <i>No changes — file is identical to current version.</i>"
    if b"\x00" in old_bytes[:512] or b"\x00" in new_bytes[:512]:
        return "📦 <i>Binary file updated.</i>"
    old_lines = old_bytes.decode("utf-8", errors="replace").splitlines()
    new_lines = new_bytes.decode("utf-8", errors="replace").splitlines()
    added = 0
    removed = 0
    for line in difflib.unified_diff(old_lines, new_lines, n=0):
        if line.startswith("+++") or line.startswith("---") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            added += 1
        elif line.startswith("-"):
            removed += 1
    return f"📊 <b>{ego_font('Diff')}:</b> <code>+{added}</code> / <code>-{removed}</code> lines"


async def fetch_current_file_bytes(token: str, repo: str, branch: str, fpath: str, max_size: int = 450_000) -> bytes | None:
    try:
        st_f, fd = await gh_req(token, "GET", f"/repos/{repo}/contents/{fpath}", params={"ref": branch})
        if st_f == 200 and isinstance(fd, dict) and fd.get("content") and int(fd.get("size") or 0) <= max_size:
            return base64.b64decode(fd["content"])
    except Exception:
        pass
    return None


def build_confirm_edit_card(
    sess: dict,
    target_path: str,
    raw_bytes: bytes,
    action: str = "Replace",
    old_size: int | None = None,
    uploaded_name: str | None = None,
    warnings: list[str] | None = None,
    diff_line: str = "",
) -> tuple[str, InlineKeyboardMarkup]:
    warnings = warnings or []
    head_icon = "⚠️" if warnings else "✓"
    title = ego_font("Confirm File Change")
    lines = [
        f"<b>{ego_font('Repo')}:</b> <code>{esc(sess.get('repo') or '')}</code> (<code>{esc(sess.get('branch') or 'main')}</code>)",
        f"<b>{ego_font('Target')}:</b> <code>{esc(target_path)}</code>",
    ]
    if uploaded_name:
        lines.append(f"<b>{ego_font('Uploaded')}:</b> <code>{esc(uploaded_name)}</code>")
    if old_size is not None:
        lines.append(f"<b>{ego_font('Size')}:</b> <code>{fmt_size(old_size)}</code> → <code>{fmt_size(len(raw_bytes))}</code>")
    else:
        lines.append(f"<b>{ego_font('Size')}:</b> <code>{fmt_size(len(raw_bytes))}</code>")
    if diff_line:
        lines.append(diff_line)

    if warnings:
        lines.append("")
        lines.extend(warnings[:5])
    else:
        lines.append("")
        lines.append("✓ <i>Safety check passed — ready to commit.</i>")

    body = "\n".join(lines)
    confirm_lbl = "Confirm Anyway" if warnings else f"Confirm {action}"
    text = f"<b>{head_icon} {title}</b>\n\n<blockquote>{body}</blockquote>"
    kb = InlineKeyboardMarkup([
        [
            btn(f"✓ {ego_font(confirm_lbl)}", callback_data="confirm_edit", style="success"),
            btn(f"✕ {ego_font('Cancel')}", callback_data="cancel_edit", style="danger"),
        ]
    ])
    return text, kb


def _is_zip_junk(raw_path: str) -> bool:
    """Filter out OS/git/cache junk files inside ZIP archives."""
    norm = raw_path.replace("\\", "/").strip("/")
    if not norm:
        return True
    parts = norm.split("/")
    for p in parts:
        pl = p.lower()
        if pl in ("__macosx", ".git", "__pycache__", ".ds_store", "thumbs.db", ".idea"):
            return True
    if norm.lower().endswith((".pyc", ".pyo")):
        return True
    return False


async def analyze_repo_sync_diff(token: str, repo: str, branch: str, pending_files: list[dict]) -> dict | None:
    """Compare pending files against live GitHub branch tree (replace / add / remove)."""
    try:
        st, tdata = await gh_req(
            token, "GET", f"/repos/{repo}/git/trees/{branch}", params={"recursive": "1"}
        )
        if st != 200 or not isinstance(tdata, dict) or not isinstance(tdata.get("tree"), list):
            return None
        repo_paths = {
            item["path"]
            for item in tdata["tree"]
            if item.get("type") == "blob" and item.get("path")
        }
        pend_paths = {f["path"] for f in pending_files if f.get("path")}
        return {
            "replace": sorted(pend_paths & repo_paths),
            "add": sorted(pend_paths - repo_paths),
            "remove": sorted(repo_paths - pend_paths),
        }
    except Exception:
        return None


def fmt_sync_plan(diff: dict | None) -> str:
    if not diff:
        return ""
    r_n = len(diff["replace"])
    a_n = len(diff["add"])
    d_n = len(diff["remove"])
    return (
        f"📊 <b>{ego_font('Sync Plan')}:</b> "
        f"<code>~{r_n} replace</code>  •  <code>+{a_n} add</code>  •  <code>-{d_n} old</code>"
    )


# ---------------------------------------------------------------------------
# Git Tree Bulk Atomic Commit
# ---------------------------------------------------------------------------
async def commit_files_atomic(token: str, repo: str, branch: str, files: list[dict], message: str, sess: dict | None = None, mirror: bool = False) -> tuple[bool, str]:
    st_ref, ref_data = await gh_req(token, "GET", f"/repos/{repo}/git/ref/heads/{branch}")
    if st_ref != 200:
        return False, f"Branch ref failed (HTTP {st_ref})"
    head_sha = ref_data["object"]["sha"]
    st_c0, c0 = await gh_req(token, "GET", f"/repos/{repo}/git/commits/{head_sha}")
    if st_c0 != 200:
        return False, f"Head commit read failed (HTTP {st_c0})"
    base_tree = c0["tree"]["sha"]

    tree_items = []
    for item in files:
        st_b, b_data = await gh_req(
            token, "POST", f"/repos/{repo}/git/blobs",
            json_body={"content": base64.b64encode(item["bytes"]).decode("ascii"), "encoding": "base64"},
        )
        if st_b not in (200, 201):
            return False, f"Blob failed for {item['path']} (HTTP {st_b}): {b_data.get('message', '')}"
        tree_items.append({"path": item["path"], "mode": "100644", "type": "blob", "sha": b_data["sha"]})

    tree_payload = {"tree": tree_items} if mirror else {"base_tree": base_tree, "tree": tree_items}
    st_t, t_data = await gh_req(token, "POST", f"/repos/{repo}/git/trees", json_body=tree_payload)
    if st_t not in (200, 201):
        return False, f"Tree failed (HTTP {st_t}): {t_data.get('message', '')}"

    st_cm, cm_data = await gh_req(
        token, "POST", f"/repos/{repo}/git/commits",
        json_body={"message": message, "tree": t_data["sha"], "parents": [head_sha]},
    )
    if st_cm not in (200, 201):
        return False, f"Commit failed (HTTP {st_cm}): {cm_data.get('message', '')}"

    st_u, u_data = await gh_req(
        token, "PATCH", f"/repos/{repo}/git/refs/heads/{branch}",
        json_body={"sha": cm_data["sha"]},
    )
    if st_u != 200:
        return False, f"Ref update failed (HTTP {st_u}): {u_data.get('message', '')}"
    if sess is not None:
        sess["last_commit"] = {
            "repo": repo,
            "branch": branch,
            "prev_sha": head_sha,
            "new_sha": cm_data["sha"],
            "msg": message,
        }
    return True, f"Pushed {len(files)} file(s) in 1 commit ({cm_data['sha'][:7]})"


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    is_new_user = touch_bot_user(update.effective_user)
    if is_new_user:
        asyncio.create_task(log_new_user(context.bot, update.effective_user))
    uid = update.effective_user.id
    if is_banned(uid):
        return await update.effective_message.reply_text(f"<b>{ego_font('Access Restricted')}</b>", parse_mode=ParseMode.HTML)
    if is_maintenance() and not is_owner_id(uid):
        return await update.effective_message.reply_text(maintenance_text(), parse_mode=ParseMode.HTML)
    get_sess(uid)["awaiting"] = None
    boot = await update.effective_message.reply_text(f"<b>{ego_font('Ego GitBot')}</b>\n<code>▸ ▫▫▫</code>", parse_mode=ParseMode.HTML)
    await animate_progress(boot, "Ego GitBot", steps=2, delay=0.22)
    try:
        await boot.delete()
    except Exception:
        pass
    if not get_user_lang(uid):
        return await update.effective_message.reply_text(
            lang_picker_text(),
            parse_mode=ParseMode.HTML,
            reply_markup=lang_picker_kb(),
        )
    await send_home_screen(update.effective_message, uid, edit=False)



async def cmd_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    rows = get_recent_users(20)
    lines = []
    for u_id, fname, uname, banned, gh in rows:
        un = f"@{uname}" if uname else (fname or "User")
        st = "BANNED" if banned else (f"@{gh}" if gh else "no-gh")
        lines.append(f"• <code>{u_id}</code> {esc(un)} — <code>{esc(st)}</code>")
    body = "\n".join(lines) if lines else "<i>No users yet.</i>"
    await update.effective_message.reply_text(
        f"<b>{ego_font('Recent Users')} ({count_bot_users()})</b>\n\n{body}",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(ego_font("Owner Panel"), callback_data="owner_panel")]]),
    )


async def cmd_ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    if not context.args or not context.args[0].isdigit():
        return await update.effective_message.reply_text("Usage: <code>/ban 123456789</code>", parse_mode=ParseMode.HTML)
    tid = int(context.args[0])
    set_banned(tid, True)
    await update.effective_message.reply_text(f"Banned user <code>{tid}</code>.", parse_mode=ParseMode.HTML)


async def cmd_unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    if not context.args or not context.args[0].isdigit():
        return await update.effective_message.reply_text("Usage: <code>/unban 123456789</code>", parse_mode=ParseMode.HTML)
    tid = int(context.args[0])
    set_banned(tid, False)
    await update.effective_message.reply_text(f"Unbanned user <code>{tid}</code>.", parse_mode=ParseMode.HTML)


async def cmd_maint(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    nxt = "0" if is_maintenance() else "1"
    set_setting("maintenance_mode", nxt)
    state = "ON" if nxt == "1" else "OFF"
    await update.effective_message.reply_text(
        f"Maintenance mode: <b>{state}</b>",
        parse_mode=ParseMode.HTML,
        reply_markup=owner_panel_kb(),
    )


async def cmd_backup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    if not os.path.exists(DB_PATH):
        return await update.effective_message.reply_text("Database file not found yet.")
    with open(DB_PATH, "rb") as f:
        await update.effective_message.reply_document(
            document=f,
            filename="ego_gitbot_backup.db",
            caption=f"<b>{ego_font('Db Backup')}</b>  •  <code>{count_bot_users()} users</code>",
            parse_mode=ParseMode.HTML,
        )


async def cmd_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    get_sess(uid)["awaiting"] = "owner_broadcast"
    await update.effective_message.reply_text(
        f"<b>{ego_font('Broadcast')} ({count_bot_users()} users)</b>\n\nSend any Text, Photo, GIF, or Video (with caption).",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(ego_font("Cancel"), callback_data="owner_panel")]]),
    )


async def cmd_setlogger(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    if not context.args:
        return await update.effective_message.reply_text(
            f"<b>{ego_font('Logger Config')}</b>\n\n"
            f"Current: <code>{get_logger_id() or 'OFF'}</code>\n"
            "Usage: <code>/setlogger -1001234567890</code> or <code>/setlogger off</code>",
            parse_mode=ParseMode.HTML,
        )
    arg = context.args[0].strip().lower()
    if arg in ("off", "0", "none"):
        set_setting("logger_id", "0")
        return await update.effective_message.reply_text("Logger turned <b>OFF</b>.", parse_mode=ParseMode.HTML)
    try:
        cid = int(arg)
    except ValueError:
        return await update.effective_message.reply_text("Send a valid numeric chat ID (e.g. <code>-1001234567890</code>).", parse_mode=ParseMode.HTML)
    set_setting("logger_id", str(cid))
    await update.effective_message.reply_text(f"Logger set to <code>{cid}</code>.", parse_mode=ParseMode.HTML)

async def cmd_owner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    get_sess(uid)["awaiting"] = None
    await update.effective_message.reply_text(owner_panel_text(), parse_mode=ParseMode.HTML, reply_markup=owner_panel_kb())


async def cmd_login(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    uid = update.effective_user.id
    lang = get_user_lang(uid) or "en"
    get_sess(uid)["awaiting"] = "token"
    await update.effective_message.reply_text(tr(lang, "send_token"), parse_mode=ParseMode.HTML)


async def cmd_logout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    delete_user_record(uid)
    SESSIONS.pop(uid, None)
    await send_home_screen(update.effective_message, uid, edit=False)


async def cmd_repos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    await show_repos(update.effective_message, update.effective_user.id, 0, edit=False)


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    sess = get_sess(uid)
    sess["awaiting"] = None
    sess["pending_files"] = []
    sess["temp"] = {}
    await send_home_screen(update.effective_message, uid, edit=False)



async def render_status(msg_target, uid: int, edit: bool = True):
    rec = get_user_record(uid)
    sess = get_sess(uid)
    if not rec:
        return await send_home_screen(msg_target, uid, edit=edit)
    st, rdata, hdrs = await gh_req_headers(rec["token"], "GET", "/rate_limit")
    core = rdata.get("resources", {}).get("core", {}) if isinstance(rdata, dict) else {}
    rem = core.get("remaining", hdrs.get("X-RateLimit-Remaining", "?"))
    lim = core.get("limit", hdrs.get("X-RateLimit-Limit", "?"))
    repo_line = f"<code>{esc(sess['repo'])}</code>" if sess.get("repo") else "<i>None</i>"
    skip_lbl = "ON" if sess.get("skip_ci") else "OFF"
    pending_n = len(sess.get("pending_files") or [])
    text = (
        "<b>Account Status — 𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ</b>\n\n"
        f"GitHub: <code>@{esc(rec['login'])}</code>\n"
        f"Active repo: {repo_line}\n"
        f"Branch: <code>{esc(sess['branch'])}</code>\n"
        f"skip-ci: <code>{skip_lbl}</code>  •  Pending uploads: <code>{pending_n}</code>\n"
        f"API rate left: <code>{rem}/{lim}</code>\n\n"
        "<i>Tip: Send any <code>owner/repo</code> link anytime to jump straight into it.</i>"
    )
    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Repositories", callback_data="repos:0"),
            InlineKeyboardButton("Refresh", callback_data="status_view"),
        ],
        [InlineKeyboardButton("Home", callback_data="home")],
    ])
    return await _send_or_edit(msg_target, text, kb, edit=edit)


async def cmd_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    uid = update.effective_user.id
    rec = get_user_record(uid)
    sess = get_sess(uid)
    if not rec:
        return await send_home_screen(update.effective_message, uid, edit=False)
    query = " ".join(context.args or []).strip().lower()
    if query:
        return await run_repo_search(update.effective_message, uid, query, edit=False)
    sess["awaiting"] = "repo_search"
    return await update.effective_message.reply_text(
        "<b>Search Repositories</b>\n\nType part of a repo name (e.g. <code>dukey</code> or <code>bot</code>).",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="home")]]),
    )


async def run_repo_search(msg_target, uid: int, query: str, edit: bool = True):
    rec = get_user_record(uid)
    sess = get_sess(uid)
    if not rec:
        return await send_home_screen(msg_target, uid, edit=edit)
    repos = sess.get("cached_repos") or []
    if not repos:
        st, data = await gh_req(rec["token"], "GET", "/user/repos", params={"per_page": 100, "sort": "updated"})
        if st == 200 and isinstance(data, list):
            repos = data
            sess["cached_repos"] = repos
    matches = [
        (idx, r) for idx, r in enumerate(repos)
        if query in r.get("name", "").lower() or query in r.get("full_name", "").lower()
    ]
    if not matches:
        return await _send_or_edit(
            msg_target,
            f"No repositories matched <code>{esc(query)}</code>.",
            InlineKeyboardMarkup([
                [InlineKeyboardButton("Search again", callback_data="repo_search")],
                [InlineKeyboardButton("All Repositories", callback_data="repos:0")],
            ]),
            edit=edit,
        )
    kb = []
    for idx, r in matches[:12]:
        tag = "🔒" if r.get("private") else "🌐"
        kb.append([InlineKeyboardButton(f"{tag} {r['name']}", callback_data=f"selrepo:{idx}")])
    kb.append([
        InlineKeyboardButton("Search again", callback_data="repo_search"),
        InlineKeyboardButton("Home", callback_data="home"),
    ])
    return await _send_or_edit(
        msg_target,
        f"<b>Search:</b> <code>{esc(query)}</code> ({len(matches)} found)",
        InlineKeyboardMarkup(kb),
        edit=edit,
    )



async def cmd_ai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    uid = update.effective_user.id
    sess = get_sess(uid)
    question = " ".join(context.args or []).strip()
    if question:
        if not has_any_ai_key(uid):
            return await update.effective_message.reply_text(
                ai_studio_text(uid, sess) + "\n\n<i>Add a key first to use AI.</i>",
                parse_mode=ParseMode.HTML,
                reply_markup=ai_studio_kb(uid, sess),
            )
        wait = await update.effective_message.reply_text("Thinking...")
        ctx = ""
        rec = get_user_record(uid)
        if rec and sess.get("repo"):
            ctx = await fetch_repo_snapshot(rec["token"], sess["repo"], sess["branch"]) + "\n\n"
        ok, ans = await ai_complete(uid, ctx + f"User question:\n{question}")
        try:
            await wait.delete()
        except Exception:
            pass
        return await send_ai_output(
            update.effective_message,
            "AI Answer" if ok else "AI Notice",
            ans,
            ai_studio_kb(uid, sess),
        )
    return await update.effective_message.reply_text(
        ai_studio_text(uid, sess),
        parse_mode=ParseMode.HTML,
        reply_markup=ai_studio_kb(uid, sess),
    )

async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    return await render_status(update.effective_message, update.effective_user.id, edit=False)


async def cmd_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    uid = update.effective_user.id
    rec = get_user_record(uid)
    if not rec:
        return await send_home_screen(update.effective_message, uid, edit=False)
    sess = get_sess(uid)
    if not sess.get("repo"):
        return await show_repos(update.effective_message, uid, 0, edit=False)
    return await show_upload_prompt(update.effective_message, uid, edit=False)


# ---------------------------------------------------------------------------
# AI Studio Core (Zero extra dependencies: Gemini + Groq via aiohttp)
# ---------------------------------------------------------------------------
def save_user_ai_key(uid: int, provider: str, key: str):
    enc = encrypt_token(key) if key else ""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO bot_users (user_id) VALUES (?) ON CONFLICT(user_id) DO NOTHING",
            (uid,),
        )
        conn.execute(
            "UPDATE bot_users SET ai_provider=?, enc_ai_key=? WHERE user_id=?",
            (provider, enc, uid),
        )
        conn.commit()
    _cloud_bg(_cloud_upsert_bot_user, uid)


def get_user_ai_key(uid: int) -> tuple[str, str]:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT ai_provider, enc_ai_key FROM bot_users WHERE user_id=?",
            (uid,),
        ).fetchone()
    if not row or not row[1]:
        return "", ""
    try:
        return (row[0] or ""), decrypt_token(row[1])
    except Exception:
        return "", ""


def has_any_ai_key(uid: int) -> bool:
    _, uk = get_user_ai_key(uid)
    return bool(uk or GEMINI_API_KEY or GROQ_API_KEY)


def ai_status_label(uid: int) -> str:
    up, uk = get_user_ai_key(uid)
    if uk:
        return f"Personal {up.title() or 'AI'}"
    if GEMINI_API_KEY or GROQ_API_KEY:
        return "EGO AI (Active)"
    return "Not configured"


GEMINI_SMART_CHAIN = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
]
GROQ_SMART_CHAIN = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
]


def get_preferred_model() -> str:
    return (get_setting("ai_model") or "auto").strip()


async def _call_gemini(api_key: str, prompt: str, system: str) -> tuple[bool, str]:
    pref = get_preferred_model()
    models = []
    if pref and pref != "auto" and pref.startswith("gemini"):
        models.append(pref)
    if GEMINI_MODEL and GEMINI_MODEL not in models:
        models.append(GEMINI_MODEL)
    for m in GEMINI_SMART_CHAIN:
        if m not in models:
            models.append(m)

    endpoints = (
        [
            "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
            "https://aiplatform.googleapis.com/v1/publishers/google/models/{m}:generateContent",
        ]
        if api_key.startswith("AQ.")
        else [
            "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
        ]
    )
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1800},
    }
    last_err = "AI request failed."
    timeout = aiohttp.ClientTimeout(total=40)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for ep in endpoints:
            for model_id in models:
                url = ep.format(m=model_id)
                try:
                    async with session.post(url, headers=headers, json=payload) as resp:
                        data = await resp.json(content_type=None)
                        if resp.status == 200:
                            cands = data.get("candidates") or []
                            if cands:
                                parts = (cands[0].get("content") or {}).get("parts") or []
                                text = "".join(pt.get("text", "") for pt in parts).strip()
                                if text:
                                    return True, text
                        msg = (data.get("error", {}) or {}).get("message", f"HTTP {resp.status}")
                        last_err = f"AI error ({model_id}): {msg}"
                        # If API is disabled on this endpoint, skip remaining models on this endpoint
                        if resp.status == 403 and "disabled" in msg.lower():
                            break
                except Exception as exc:
                    last_err = f"AI error ({model_id}): {exc}"
    return False, last_err


async def _call_groq(api_key: str, prompt: str, system: str) -> tuple[bool, str]:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    pref = get_preferred_model()
    models = []
    if pref and pref != "auto" and not pref.startswith("gemini"):
        models.append(pref)
    if GROQ_MODEL and GROQ_MODEL not in models:
        models.append(GROQ_MODEL)
    for m in GROQ_SMART_CHAIN:
        if m not in models:
            models.append(m)
    last_err = "Groq request failed."
    timeout = aiohttp.ClientTimeout(total=40)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for model_id in models:
            payload = {
                "model": model_id,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.4,
                "max_tokens": 1800,
            }
            try:
                async with session.post(url, headers=headers, json=payload) as resp:
                    data = await resp.json(content_type=None)
                    if resp.status == 200:
                        choices = data.get("choices") or []
                        if choices:
                            text = ((choices[0].get("message") or {}).get("content") or "").strip()
                            if text:
                                return True, text
                    msg = (data.get("error", {}) or {}).get("message", f"HTTP {resp.status}")
                    last_err = f"Groq error ({model_id}): {msg}"
            except Exception as exc:
                last_err = f"Groq error ({model_id}): {exc}"
    return False, last_err


async def ai_complete(uid: int, prompt: str, system: str = "") -> tuple[bool, str]:
    sys_msg = system or (
        "You are EGO GitBot AI, a concise senior software engineer inside Telegram. "
        "Be sharp, accurate, practical, and skip fluff."
    )
    providers: list[tuple[str, str]] = []
    up, uk = get_user_ai_key(uid)
    if uk and up:
        providers.append((up, uk))
    if GEMINI_API_KEY:
        providers.append(("gemini", GEMINI_API_KEY))
    if GROQ_API_KEY:
        providers.append(("groq", GROQ_API_KEY))
    if not providers:
        return (
            False,
            "No AI key configured yet. Tap AI Key to add your free Gemini (AIza...) or Groq (gsk_...) key.",
        )
    last_err = "AI request failed."
    seen = set()
    for prov, key in providers:
        sig = (prov, key[:8])
        if sig in seen:
            continue
        seen.add(sig)
        try:
            ok, out = await (_call_gemini(key, prompt, sys_msg) if prov == "gemini" else _call_groq(key, prompt, sys_msg))
            if ok:
                return True, out
            last_err = out
        except Exception as exc:
            last_err = f"{prov.title()} error: {exc}"
    return False, last_err


async def fetch_repo_snapshot(token: str, repo: str, branch: str) -> str:
    st, rinfo = await gh_req(token, "GET", f"/repos/{repo}")
    desc = rinfo.get("description") if st == 200 and isinstance(rinfo, dict) else ""
    lang = rinfo.get("language") if st == 200 and isinstance(rinfo, dict) else ""
    st_t, tree = await gh_req(token, "GET", f"/repos/{repo}/git/trees/{branch}", params={"recursive": 1})
    paths = []
    if st_t == 200 and isinstance(tree, dict):
        paths = [t["path"] for t in (tree.get("tree") or []) if t.get("type") == "blob"][:120]
    snippets = []
    for candidate in ("package.json", "requirements.txt", "Dockerfile", "Procfile", "vercel.json", "README.md"):
        if candidate in paths:
            sc, fd = await gh_req(token, "GET", f"/repos/{repo}/contents/{candidate}", params={"ref": branch})
            if sc == 200 and isinstance(fd, dict) and fd.get("content"):
                try:
                    raw = base64.b64decode(fd["content"]).decode("utf-8", errors="replace")[:900]
                    snippets.append(f"--- {candidate} ---\n{raw}")
                except Exception:
                    pass
    return (
        f"Repository: {repo} (branch: {branch})\n"
        f"Language: {lang or 'unknown'}\n"
        f"Description: {desc or 'none'}\n"
        f"Files ({len(paths)} shown):\n" + "\n".join(paths[:80])
        + ("\n\nKey file snippets:\n" + "\n\n".join(snippets) if snippets else "")
    )


def ai_studio_text(uid: int, sess: dict) -> str:
    repo_lbl = f"<code>{esc(sess['repo'])}</code>" if sess.get("repo") else "<i>None selected</i>"
    return (
        f"<b>𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ  •  {ego_font('Ai Studio')}</b>\n\n"
        f"<blockquote>"
        f"{ego_font('Engine')}: <code>{esc(ai_status_label(uid))}</code>\n"
        f"{ego_font('Active Repo')}: {repo_lbl}\n\n"
        "Generate READMEs, audit repos for bugs &amp; leaks, ask coding questions, or auto-write commit messages."
        f"</blockquote>"
    )


def ai_studio_kb(uid: int, sess: dict) -> InlineKeyboardMarkup:
    rows = []
    if sess.get("repo"):
        rows.append([
            btn(ego_font("Auto Readme"), callback_data="ai_readme", style="success"),
            btn(ego_font("Repo Audit"), callback_data="ai_audit", style="primary"),
        ])
    ask_row = [btn(f"✦ {ego_font('Ask Ai')}", callback_data="ai_ask", style="primary")]
    if (not GEMINI_API_KEY and not GROQ_API_KEY) or is_owner_id(uid):
        ask_row.append(btn(ego_font("Ai Key"), callback_data="ai_key_menu"))
    rows.append(ask_row)
    rows.append([
        btn(ego_font("Back to Repo" if sess.get("repo") else "Repositories"), callback_data="repo_dash" if sess.get("repo") else "repos:0"),
        btn(ego_font("Home"), callback_data="home"),
    ])
    return InlineKeyboardMarkup(rows)


async def send_ai_output(msg_target, title: str, body: str, kb: InlineKeyboardMarkup | None = None):
    limit = 3500
    if len(body) <= limit:
        text = f"<b>{esc(title)}</b>\n\n{esc(body)}"
        return await msg_target.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb, disable_web_page_preview=True)
    chunks = [body[i:i + limit] for i in range(0, len(body), limit)]
    for idx, ch in enumerate(chunks[:3]):
        hdr = f"<b>{esc(title)} ({idx+1}/{min(len(chunks),3)})</b>\n\n" if idx == 0 else ""
        markup = kb if idx == min(len(chunks), 3) - 1 else None
        await msg_target.reply_text(hdr + esc(ch), parse_mode=ParseMode.HTML, reply_markup=markup, disable_web_page_preview=True)

# ---------------------------------------------------------------------------
# Callback Router
# ---------------------------------------------------------------------------
async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    q = update.callback_query
    await q.answer()
    uid = update.effective_user.id
    rec = get_user_record(uid)
    sess = get_sess(uid)
    lang = get_user_lang(uid) or "en"
    data = q.data or ""

    if data == "lang_menu":
        return await _send_or_edit(q.message, lang_picker_text(), lang_picker_kb())

    if data.startswith("setlang:"):
        chosen = data.split(":", 1)[1]
        if chosen in LANGS:
            set_user_lang(uid, chosen)
        try:
            await q.message.delete()
        except Exception:
            pass
        return await send_home_screen(q.message, uid, edit=False)

    if data == "account_menu":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        skip_lbl = f"skip-ci: {'ON' if sess.get('skip_ci') else 'OFF'}"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Account')}</b>\n\n<blockquote>"
            f"GitHub: <code>@{esc(rec['login'])}</code>\n"
            f"AI Engine: <code>{esc(ai_status_label(uid))}</code>"
            f"</blockquote>",
            InlineKeyboardMarkup([
                [btn(ego_font("Change Token"), callback_data="login", style="primary"), btn(ego_font("Log Out"), callback_data="logout", style="danger")],
                [btn(ego_font("Token Info"), callback_data="status_view"), btn(skip_lbl, callback_data="toggle_skip_ci")],
                [btn(ego_font("Home"), callback_data="home")],
            ]),
        )

    if data == "gh_profile":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        st, u = await gh_req(rec["token"], "GET", "/user")
        if st != 200 or not isinstance(u, dict):
            return await _send_or_edit(q.message, f"Could not load profile (HTTP {st}).", home_kb(uid, rec, sess))
        name = esc(u.get("name") or u.get("login"))
        login = esc(u.get("login"))
        bio = esc(u.get("bio") or "—")
        loc = esc(u.get("location") or "—")
        joined = str(u.get("created_at") or "")[:10]
        profile_url = u.get("html_url") or f"https://github.com/{login}"
        text = (
            f"<b>{name}</b> (<code>{login}</code>)\n\n"
            f"<blockquote>{bio}\n"
            f"Location: <code>{loc}</code>\n"
            f"Followers: <code>{u.get('followers', 0)}</code>  •  Following: <code>{u.get('following', 0)}</code>\n"
            f"Repos: <code>{u.get('public_repos', 0)}</code>  •  Gists: <code>{u.get('public_gists', 0)}</code>\n"
            f"Joined: <code>{joined}</code></blockquote>"
        )
        return await _send_or_edit(
            q.message,
            text,
            InlineKeyboardMarkup([
                [btn(ego_font("Edit Bio"), callback_data="gh_edit_bio", style="primary"), btn(ego_font("Open on GitHub"), url=profile_url)],
                [btn(ego_font("Followers"), callback_data="gh_followers"), btn(ego_font("Following"), callback_data="gh_following")],
                [btn(ego_font("Starred"), callback_data="gh_starred"), btn(ego_font("Gists"), callback_data="gh_gists")],
                [btn(ego_font("Home"), callback_data="home")],
            ]),
        )

    if data == "gh_edit_bio":
        sess["awaiting"] = "edit_gh_bio"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Edit GitHub Bio')}</b>\n\nSend your new GitHub bio text:",
            InlineKeyboardMarkup([[btn(ego_font("Cancel"), callback_data="gh_profile", style="danger")]]),
        )

    if data == "gh_starred":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        st, items = await gh_req(rec["token"], "GET", "/user/starred", params={"per_page": 15})
        if st != 200 or not isinstance(items, list):
            return await _send_or_edit(q.message, f"Failed to load starred repos (HTTP {st}).", home_kb(uid, rec, sess))
        sess["cached_repos"] = items
        rows = [[btn(f"★ {r['full_name']}", callback_data=f"selrepo:{i}")] for i, r in enumerate(items[:10])]
        rows.append([btn(ego_font("Home"), callback_data="home")])
        body = f"<b>{ego_font('Starred Repositories')}</b> ({len(items)})" if items else f"<b>{ego_font('Starred Repositories')}</b>\n\n<i>Nothing starred yet.</i>"
        return await _send_or_edit(q.message, body, InlineKeyboardMarkup(rows))

    if data in ("gh_followers", "gh_following"):
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        ep = "/user/followers" if data == "gh_followers" else "/user/following"
        title = "Your Followers" if data == "gh_followers" else "Following"
        other_cb = "gh_following" if data == "gh_followers" else "gh_followers"
        other_lbl = "Following" if data == "gh_followers" else "Followers"
        st, items = await gh_req(rec["token"], "GET", ep, params={"per_page": 20})
        if st != 200 or not isinstance(items, list):
            return await _send_or_edit(q.message, f"Could not load list (HTTP {st}).", home_kb(uid, rec, sess))
        lines = [f"• <a href=\"{u['html_url']}\">@{esc(u['login'])}</a>" for u in items[:20]]
        body = "\n".join(lines) if lines else "<i>Nothing here yet.</i>"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font(title)}</b> ({len(items)})\n\n<blockquote>{body}</blockquote>",
            InlineKeyboardMarkup([
                [btn(ego_font(other_lbl), callback_data=other_cb, style="primary"), btn(ego_font("Profile"), callback_data="gh_profile")],
                [btn(ego_font("Home"), callback_data="home")],
            ]),
        )

    if data == "gh_gists":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        st, items = await gh_req(rec["token"], "GET", "/gists", params={"per_page": 15})
        if st != 200 or not isinstance(items, list):
            return await _send_or_edit(q.message, f"Could not load gists (HTTP {st}).", home_kb(uid, rec, sess))
        lines = []
        for g in items[:12]:
            fname = next(iter((g.get("files") or {}).keys()), "gist")
            vis = "Private" if not g.get("public") else "Public"
            lines.append(f"• <a href=\"{g['html_url']}\">{esc(fname)}</a> ({vis})")
        body = "\n".join(lines) if lines else "<i>No gists yet.</i>"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Your Gists')}</b> ({len(items)})\n\n<blockquote>{body}</blockquote>",
            InlineKeyboardMarkup([[btn(ego_font("Home"), callback_data="home")]]),
        )

    if data == "gh_orgs":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        st, items = await gh_req(rec["token"], "GET", "/user/orgs", params={"per_page": 20})
        if st != 200 or not isinstance(items, list):
            return await _send_or_edit(q.message, f"Could not load organizations (HTTP {st}).", home_kb(uid, rec, sess))
        lines = [f"• <code>{esc(o['login'])}</code>" for o in items[:20]]
        body = "\n".join(lines) if lines else "<i>No organizations joined.</i>"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Organizations')}</b> ({len(items)})\n\n<blockquote>{body}</blockquote>",
            InlineKeyboardMarkup([[btn(ego_font("Home"), callback_data="home")]]),
        )

    if data == "gh_inbox":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        st, items = await gh_req(rec["token"], "GET", "/notifications", params={"per_page": 12})
        if st != 200 or not isinstance(items, list):
            return await _send_or_edit(
                q.message,
                f"<b>{ego_font('Inbox')}</b>\n\n<i>Enable <code>notifications</code> scope on your token to view GitHub inbox.</i>",
                InlineKeyboardMarkup([[btn(ego_font("Home"), callback_data="home")]]),
            )
        lines = []
        for n in items[:12]:
            rname = (n.get("repository") or {}).get("full_name", "")
            subj = (n.get("subject") or {}).get("title", "")
            lines.append(f"• <b>{esc(rname)}</b>: {esc(subj[:65])}")
        body = "\n".join(lines) if lines else "<i>Inbox is clean — no unread notifications.</i>"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('GitHub Inbox')}</b> ({len(items)})\n\n<blockquote>{body}</blockquote>",
            InlineKeyboardMarkup([[btn(ego_font("Refresh"), callback_data="gh_inbox", style="primary"), btn(ego_font("Home"), callback_data="home")]]),
        )

    if data == "search_hub":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Search GitHub')}</b>\n\nChoose what you want to search:",
            InlineKeyboardMarkup([
                [btn(ego_font("My Repos"), callback_data="repo_search", style="primary")],
                [btn(ego_font("Global Repos"), callback_data="global_repo_search"), btn(ego_font("GitHub Users"), callback_data="global_user_search")],
                [btn(ego_font("Home"), callback_data="home")],
            ]),
        )

    if data == "global_repo_search":
        sess["awaiting"] = "global_repo_search"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Search All GitHub Repos')}</b>\n\nType keywords (e.g. <code>telegram music bot</code>):",
            InlineKeyboardMarkup([[btn(ego_font("Cancel"), callback_data="search_hub", style="danger")]]),
        )

    if data == "global_user_search":
        sess["awaiting"] = "global_user_search"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Search GitHub Users')}</b>\n\nType a username:",
            InlineKeyboardMarkup([[btn(ego_font("Cancel"), callback_data="search_hub", style="danger")]]),
        )

    if data == "ai_studio":
        sess["awaiting"] = None
        return await _send_or_edit(q.message, ai_studio_text(uid, sess), ai_studio_kb(uid, sess))

    if data == "ai_key_menu":
        up, uk = get_user_ai_key(uid)
        state = f"Saved: <code>{esc(up.title())}</code>" if uk else f"Current: <code>{esc(ai_status_label(uid))}</code>"
        rows = [
            [InlineKeyboardButton("Set Gemini / Groq Key", callback_data="ai_set_key")],
        ]
        if uk:
            rows.append([InlineKeyboardButton("Remove My Key", callback_data="ai_clear_key")])
        rows.append([InlineKeyboardButton("Back to AI Studio", callback_data="ai_studio")])
        return await _send_or_edit(
            q.message,
            f"<b>AI Key Settings</b>\n\n{state}\n\n"
            "Paste a free Gemini key (<code>AIza...</code>) or Groq key (<code>gsk_...</code>). "
            "Stored encrypted and your message is auto-deleted.",
            InlineKeyboardMarkup(rows),
        )

    if data == "ai_set_key":
        sess["awaiting"] = "ai_key"
        return await _send_or_edit(
            q.message,
            "<b>Send your AI API Key</b>\n\nSupported: Gemini (<code>AIza...</code>) or Groq (<code>gsk_...</code>).\n"
            "Your message will be auto-deleted.",
            InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="ai_key_menu")]]),
        )

    if data == "ai_clear_key":
        save_user_ai_key(uid, "", "")
        return await _send_or_edit(
            q.message,
            "Removed your saved AI key.\n\n" + ai_studio_text(uid, sess),
            ai_studio_kb(uid, sess),
        )

    if data == "ai_ask":
        if not has_any_ai_key(uid):
            return await _send_or_edit(
                q.message,
                "Add a Gemini or Groq key first to use AI chat.",
                InlineKeyboardMarkup([[InlineKeyboardButton("AI Key", callback_data="ai_key_menu")]]),
            )
        sess["awaiting"] = "ai_ask"
        return await _send_or_edit(
            q.message,
            "<b>Ask AI</b>\n\nType your question, paste code, or send an error log. "
            + (f"Context: <code>{esc(sess['repo'])}</code>" if sess.get("repo") else ""),
            InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="ai_studio")]]),
        )

    if data == "ai_readme":
        if not rec or not sess.get("repo"):
            return await _send_or_edit(q.message, "Select a repository first.", home_kb(uid, rec, sess))
        await _send_or_edit(q.message, "Scanning repository & drafting README.md...", None)
        snap = await fetch_repo_snapshot(rec["token"], sess["repo"], sess["branch"])
        ok, out = await ai_complete(
            uid,
            f"Write a clean, modern, accurate GitHub README.md in raw Markdown (no surrounding triple backticks) for this repository. "
            f"Do not invent features that are not supported by the files.\n\n{snap}",
        )
        if not ok:
            return await send_ai_output(q.message, "AI README Error", out, ai_studio_kb(uid, sess))
        sess["temp"]["ai_readme_md"] = out.strip()
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Commit README.md", callback_data="ai_commit_readme")],
            [InlineKeyboardButton("Back to AI Studio", callback_data="ai_studio")],
        ])
        return await send_ai_output(q.message, "Generated README.md", out[:3400], kb)

    if data == "ai_commit_readme":
        md = sess["temp"].pop("ai_readme_md", "")
        if not md or not rec or not sess.get("repo"):
            return await _send_or_edit(q.message, "No drafted README found. Generate it again.", ai_studio_kb(uid, sess))
        ok, info = await commit_files_atomic(
            rec["token"], sess["repo"], sess["branch"],
            [{"path": "README.md", "bytes": md.encode("utf-8")}],
            commit_msg(sess, "docs: update README.md via EGO GitBot AI"),
        )
        await q.message.reply_text(f"<b>{'Done:' if ok else 'Error:'}</b> {esc(info)}", parse_mode=ParseMode.HTML)
        return await render_repo_dashboard(q.message, uid, edit=False)

    if data == "ai_audit":
        if not rec or not sess.get("repo"):
            return await _send_or_edit(q.message, "Select a repository first.", home_kb(uid, rec, sess))
        await _send_or_edit(q.message, "Auditing repository structure & configs...", None)
        snap = await fetch_repo_snapshot(rec["token"], sess["repo"], sess["branch"])
        ok, out = await ai_complete(
            uid,
            f"Perform a crisp senior code/repo audit on this repository. Highlight: "
            f"(1) possible bugs or missing files, (2) security risks (exposed tokens, env hygiene), "
            f"(3) 3 highest-impact upgrades. Keep it short and actionable.\n\n{snap}",
        )
        return await send_ai_output(q.message, f"Repo Audit — {sess['repo']}", out, ai_studio_kb(uid, sess))

    if data.startswith("ai_file:"):
        idx = int(data.split(":")[1])
        e = sess["cached_entries"][idx]
        await _send_or_edit(q.message, f"Reading <code>{esc(e['name'])}</code> with AI...", None)
        st, fd = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/contents/{e['path']}", params={"ref": sess["branch"]})
        if st != 200 or not fd.get("content"):
            return await _send_or_edit(q.message, "Could not read file content (maybe binary or too large).", InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="browse:")]]))
        content = base64.b64decode(fd["content"]).decode("utf-8", errors="replace")[:9000]
        ok, out = await ai_complete(
            uid,
            f"Explain this file ({e['path']}) briefly: what it does, any bugs/security issues, and 2 quick improvements.\n\n{content}",
        )
        return await send_ai_output(
            q.message,
            f"AI Explain — {e['name']}",
            out,
            InlineKeyboardMarkup([[InlineKeyboardButton("Back to Files", callback_data="browse:")]]),
        )

    if data == "upload_ai_done":
        files = list(sess["pending_files"])
        if not files:
            return await render_repo_dashboard(q.message, uid, edit=True)
        sess["awaiting"] = None
        sess["pending_files"] = []
        sess["temp"] = {}
        file_list = "\n".join(f"- {f['path']} ({len(f['bytes'])} bytes)" for f in files[:30])
        ai_msg = f"Upload {len(files)} file(s)"
        if has_any_ai_key(uid):
            ok_m, gen_m = await ai_complete(
                uid,
                f"Write ONLY one concise Conventional Commit message (max 70 chars, no quotes, no markdown) for uploading these files:\n{file_list}",
            )
            if ok_m and gen_m:
                ai_msg = gen_m.splitlines()[0].strip(" `\"'")[:72] or ai_msg
        await _send_or_edit(q.message, f"Committing <b>{len(files)} file(s)</b>\nMessage: <code>{esc(ai_msg)}</code>", None)
        ok, info = await commit_files_atomic(
            rec["token"], sess["repo"], sess["branch"], files,
            commit_msg(sess, ai_msg), sess=sess,
        )
        undo_kb = InlineKeyboardMarkup([[btn(f"↩ {ego_font('Undo Last Commit')}", callback_data="undo_ask", style="danger")]]) if ok else None
        await q.message.reply_text(f"<b>{'Done:' if ok else 'GitHub error:'}</b> {esc(info)}", parse_mode=ParseMode.HTML, reply_markup=undo_kb)
        return await render_repo_dashboard(q.message, uid, edit=False)

    if data == "owner_toggle_maint":
        if not is_owner_id(uid):
            return
        set_setting("maintenance_mode", "0" if is_maintenance() else "1")
        return await _send_or_edit(q.message, owner_panel_text(), owner_panel_kb())

    if data == "owner_users":
        if not is_owner_id(uid):
            return
        rows = get_recent_users(20)
        lines = []
        for u_id, fname, uname, banned, gh in rows:
            un = f"@{uname}" if uname else (fname or "User")
            st = "BANNED" if banned else (f"@{gh}" if gh else "no-gh")
            lines.append(f"• <code>{u_id}</code> {esc(un)} — <code>{esc(st)}</code>")
        body = "\n".join(lines) if lines else "<i>No users yet.</i>"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Recent Users')} ({count_bot_users()})</b>\n\n<blockquote>{body}</blockquote>",
            InlineKeyboardMarkup([[InlineKeyboardButton(ego_font("Back to Owner"), callback_data="owner_panel")]]),
        )

    if data == "owner_ban_menu":
        if not is_owner_id(uid):
            return
        sess["awaiting"] = "owner_ban_toggle"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Ban / Unban User')}</b>\n\nSend a Telegram User ID to toggle ban status, or use:\n<code>/ban ID</code>  •  <code>/unban ID</code>",
            InlineKeyboardMarkup([[InlineKeyboardButton(ego_font("Cancel"), callback_data="owner_panel")]]),
        )

    if data == "owner_ai_model":
        if not is_owner_id(uid):
            return
        cur = get_preferred_model()
        choices = [
            ("auto", "Auto Smart (Latest)"),
            ("gemini-3.5-flash-lite", "Gemini 3.5 Flash Lite"),
            ("gemini-3.5-flash", "Gemini 3.5 Flash"),
            ("gemini-3-flash-preview", "Gemini 3 Flash"),
            ("llama-3.3-70b-versatile", "Groq Llama 3.3 70B"),
        ]
        rows = []
        for mid, lbl in choices:
            mark = "✓ " if cur == mid else ""
            rows.append([btn(f"{mark}{lbl}", callback_data=f"set_aimodel:{mid}", style="primary" if cur == mid else None)])
        rows.append([btn(ego_font("Back to Owner"), callback_data="owner_panel")])
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Select Ai Model')}</b>\n\nCurrent: <code>{esc(cur)}</code>\n"
            "<i>Auto Smart picks the latest working model and auto-falls back on errors.</i>",
            InlineKeyboardMarkup(rows),
        )

    if data.startswith("set_aimodel:"):
        if not is_owner_id(uid):
            return
        chosen = data.split(":", 1)[1].strip()
        set_setting("ai_model", chosen)
        return await _send_or_edit(
            q.message,
            f"AI model set to <code>{esc(chosen)}</code>.\n\n" + owner_panel_text(),
            owner_panel_kb(),
        )

    if data == "owner_logger_menu":
        if not is_owner_id(uid):
            return
        lid = get_logger_id()
        lpic = "SET" if get_setting("logger_media_id") else "OFF"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Logger Settings')}</b>\n\n"
            f"<blockquote>"
            f"{ego_font('Logger Id')}: <code>{lid or 'OFF'}</code>\n"
            f"{ego_font('Logger Pic')}: <code>{lpic}</code>"
            f"</blockquote>\n\n"
            "<i>Bot Start &amp; New User alerts use this chat ID and banner.</i>",
            InlineKeyboardMarkup([
                [btn(ego_font("Set Logger Id"), callback_data="owner_set_logger", style="primary"), btn(ego_font("Set Logger Pic"), callback_data="owner_set_log_media", style="success")],
                [btn(ego_font("Clear Logger Pic"), callback_data="owner_clear_log_media", style="danger"), btn(ego_font("Test Log"), callback_data="owner_test_logger")],
                [btn(ego_font("Turn Off Logger"), callback_data="owner_off_logger", style="danger")],
                [btn(ego_font("Back to Owner"), callback_data="owner_panel")],
            ]),
        )

    if data == "owner_set_log_media":
        if not is_owner_id(uid):
            return
        sess["awaiting"] = "owner_logger_media"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Send Logger Banner')}</b>\n\nSend any Photo, GIF, or Video to use in Logger alerts.\nSend /cancel to abort.",
            InlineKeyboardMarkup([[btn(ego_font("Cancel"), callback_data="owner_logger_menu", style="danger")]]),
        )

    if data == "owner_clear_log_media":
        if not is_owner_id(uid):
            return
        set_setting("logger_media_id", None)
        set_setting("logger_media_type", None)
        return await _send_or_edit(
            q.message,
            "Logger banner cleared.\n\n" + owner_panel_text(),
            owner_panel_kb(),
        )

    if data == "owner_off_logger":
        if not is_owner_id(uid):
            return
        set_setting("logger_id", "0")
        return await _send_or_edit(
            q.message,
            "Logger turned <b>OFF</b>.\n\n" + owner_panel_text(),
            owner_panel_kb(),
        )

    if data == "owner_test_logger":
        if not is_owner_id(uid):
            return
        lid = get_logger_id()
        if not lid:
            return await q.message.reply_text("Logger ID is OFF. Set it first.")
        await send_log_event(
            context.bot,
            f"<b>✦ {ego_font('Logger Test')}  •  𝐄ɢᴏ 𝐆ɪᴛ𝐁ᴏᴛ</b>\n\n<blockquote>{ego_font('Logger is connected and working properly.')}</blockquote>",
        )
        return await q.message.reply_text(f"Test log sent to <code>{lid}</code>.", parse_mode=ParseMode.HTML)

    if data == "owner_set_logger":
        if not is_owner_id(uid):
            return
        sess["awaiting"] = "owner_set_logger"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Set Logger Chat ID')}</b>\n\n"
            f"Current: <code>{get_logger_id() or 'OFF'}</code>\n\n"
            "Send your Logger Group/Channel ID (e.g. <code>-1001234567890</code>), your own ID, or <code>off</code> to disable.\n"
            "<i>Make sure the bot is added as admin in that group/channel.</i>",
            InlineKeyboardMarkup([[btn(ego_font("Cancel"), callback_data="owner_panel", style="danger")]]),
        )

    if data == "owner_backup":
        if not is_owner_id(uid):
            return
        if not os.path.exists(DB_PATH):
            return await q.answer("No database file yet.", show_alert=True)
        with open(DB_PATH, "rb") as f:
            await q.message.reply_document(
                document=f,
                filename="ego_gitbot_backup.db",
                caption=f"<b>{ego_font('Db Backup')}</b>  •  <code>{count_bot_users()} users</code>",
                parse_mode=ParseMode.HTML,
            )
        return

    if data == "owner_cmds":
        if not is_owner_id(uid):
            return
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Owner Commands')}</b>\n\n"
            "<blockquote>"
            "<code>/owner</code> — Open private Owner Suite\n"
            "<code>/broadcast</code> — Send message to all users\n"
            "<code>/users</code> — List recent bot users\n"
            "<code>/ban ID</code> — Ban a user by ID\n"
            "<code>/unban ID</code> — Unban a user by ID\n"
            "<code>/maint</code> — Toggle maintenance mode\n"
            "<code>/backup</code> — Download SQLite DB backup"
            "</blockquote>\n\n"
            f"<i>{ego_font('Locked strictly to')} OWNER_ID={OWNER_ID}</i>",
            InlineKeyboardMarkup([[InlineKeyboardButton(ego_font("Back to Owner"), callback_data="owner_panel")]]),
        )

    if data == "owner_panel":
        if not is_owner_id(uid):
            return
        sess["awaiting"] = None
        return await _send_or_edit(q.message, owner_panel_text(), owner_panel_kb())

    if data == "owner_set_media":
        if not is_owner_id(uid):
            return
        sess["awaiting"] = "owner_media"
        return await _send_or_edit(
            q.message,
            "<b>Send Start Banner</b>\n\nSend any Photo, GIF, or Video. It will be shown on /start for all users.\nSend /cancel to abort.",
            InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="owner_panel")]]),
        )

    if data == "owner_clear_media":
        if not is_owner_id(uid):
            return
        set_setting("start_media_id", None)
        set_setting("start_media_type", None)
        await q.message.reply_text("Start banner cleared.")
        return await _send_or_edit(q.message, owner_panel_text(), owner_panel_kb())

    if data == "owner_broadcast":
        if not is_owner_id(uid):
            return
        sess["awaiting"] = "owner_broadcast"
        return await _send_or_edit(
            q.message,
            f"<b>Broadcast ({count_bot_users()} users)</b>\n\nSend any Text, Photo, GIF, or Video (with caption) to broadcast.\nSend /cancel to abort.",
            InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="owner_panel")]]),
        )

    if data == "login":
        sess["awaiting"] = "token"
        return await _send_or_edit(
            q.message,
            tr(lang, "send_token"),
            InlineKeyboardMarkup([
                [InlineKeyboardButton("Generate Token (1-Tap)", url=TOKEN_CREATE_URL)],
                [InlineKeyboardButton("Home", callback_data="home")],
            ]),
        )

    if data == "token_help":
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('How to get a GitHub Token (10 sec)')}</b>\n\n"
            "<blockquote>"
            "1. Tap <b>Generate Token (1-Tap)</b> below (<code>repo</code> &amp; <code>workflow</code> pre-selected).\n"
            "2. Scroll down and tap <b>Generate token</b>.\n"
            "3. Copy the <code>ghp_...</code> token.\n"
            "4. Tap <b>Connect GitHub Token</b> and paste it here (message auto-deletes)."
            "</blockquote>",
            InlineKeyboardMarkup([
                [btn(ego_font("Generate Token (1-Tap)"), url=TOKEN_CREATE_URL, style="success")],
                [btn(ego_font("Connect GitHub Token"), callback_data="login", style="primary")],
                [btn(ego_font("Home"), callback_data="home")],
            ]),
        )

    if data == "status_view":
        return await render_status(q.message, uid, edit=True)

    if data == "repo_search":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        sess["awaiting"] = "repo_search"
        return await _send_or_edit(
            q.message,
            "<b>Search Repositories</b>\n\nType part of a repo name (e.g. <code>dukey</code> or <code>bot</code>).",
            InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="repos:0")]]),
        )

    if data == "qpick_menu":
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        repos = sess.get("cached_repos") or []
        if not repos:
            st, rdata = await gh_req(rec["token"], "GET", "/user/repos", params={"per_page": 100, "sort": "updated"})
            if st == 200 and isinstance(rdata, list):
                repos = rdata
                sess["cached_repos"] = repos
        total_p = len(sess.get("pending_files") or [])
        kb_rows = []
        for idx, r in enumerate(repos[:8]):
            tag = "🔒" if r.get("private") else "🌐"
            cur = " ✓" if r.get("full_name") == sess.get("repo") else ""
            kb_rows.append([btn(f"{tag} {r['name']}{cur}", callback_data=f"qpick:{idx}")])
        kb_rows.append([btn(f"✕ {ego_font('Cancel')}", callback_data="upload_cancel", style="danger")])
        return await _send_or_edit(
            q.message,
            f"<b>⇄ {ego_font('Choose Repository')}</b>  •  <code>{total_p} file(s) queued</code>\n\n"
            "<blockquote>Select which repository to sync these files into:</blockquote>",
            InlineKeyboardMarkup(kb_rows),
        )

    if data.startswith("qpick:"):
        if not rec:
            return await send_home_screen(q.message, uid, edit=True)
        idx = int(data.split(":", 1)[1])
        cached = sess.get("cached_repos") or []
        if 0 <= idx < len(cached):
            r = cached[idx]
            sess["repo"] = r["full_name"]
            sess["branch"] = r.get("default_branch") or "main"
            sess["path"] = ""
            save_user_prefs(uid, repo=sess["repo"], branch=sess["branch"])
            total_p = len(sess.get("pending_files") or [])
            if total_p:
                diff = await analyze_repo_sync_diff(rec["token"], sess["repo"], sess["branch"], sess["pending_files"])
                sync_line = fmt_sync_plan(diff)
                preview = "\n".join(f"• <code>{esc(f['path'])}</code>" for f in sess["pending_files"][:6])
                if total_p > 6:
                    preview += f"\n<i>...and {total_p - 6} more</i>"
                q_warnings: list[str] = []
                for pf in sess["pending_files"]:
                    for w in analyze_file_safety(pf["path"], pf["bytes"]):
                        if w not in q_warnings:
                            q_warnings.append(w)
                warn_block = ("\n\n" + "\n".join(q_warnings[:5])) if q_warnings else ""
                done_lbl = f"Confirm Anyway ({total_p})" if q_warnings else f"Smart Sync ({total_p})"
                kb_rows = [
                    [btn(f"✓ {ego_font(done_lbl)}", callback_data="upload_done", style="success")],
                    [btn(f"⚡ {ego_font('Full Mirror Replace')}", callback_data="upload_mirror_ask", style="primary")],
                    [btn(f"✦ {ego_font('Ai Commit & Upload')}", callback_data="upload_ai_done", style="primary")],
                    [btn(f"⇄ {ego_font('Switch Repo')}", callback_data="qpick_menu"), btn(f"✕ {ego_font('Cancel')}", callback_data="upload_cancel", style="danger")],
                ]
                head_icon = "⚠️" if q_warnings else "✓"
                sync_block = (f"\n{sync_line}") if sync_line else ""
                return await _send_or_edit(
                    q.message,
                    f"<b>{head_icon} {ego_font('Confirm Upload')}</b>\n\n"
                    f"<blockquote><b>{ego_font('Target')}:</b> <code>{esc(sess['repo'])}</code> (<code>{esc(sess['branch'])}</code>)"
                    f"{sync_block}\n{preview}{warn_block}</blockquote>\n"
                    "<b>Smart Sync</b> updates/adds only • <b>Full Mirror</b> replaces entire repo cleanly.",
                    InlineKeyboardMarkup(kb_rows),
                )
            return await render_repo_dashboard(q.message, uid, edit=True)

    if data == "logout":
        delete_user_record(uid)
        SESSIONS.pop(uid, None)
        return await _send_or_edit(q.message, home_text(uid, None, get_sess(uid)), home_kb(uid, None, get_sess(uid)))

    if data == "home":
        sess["awaiting"] = None
        return await send_home_screen(q.message, uid, edit=True)

    if not rec:
        return await send_home_screen(q.message, uid, edit=True)

    if data == "toggle_skip_ci":
        sess["skip_ci"] = not sess.get("skip_ci", False)
        save_user_prefs(uid, skip_ci=sess["skip_ci"])
        return await _send_or_edit(q.message, home_text(uid, rec, sess), home_kb(uid, rec, sess))

    if data.startswith("repos:"):
        return await show_repos(q.message, uid, int(data.split(":")[1]), edit=True)

    if data.startswith("selrepo:"):
        idx = int(data.split(":")[1])
        r = sess["cached_repos"][idx]
        sess["repo"] = r["full_name"]
        sess["branch"] = r.get("default_branch", "main")
        sess["path"] = ""
        save_user_prefs(uid, repo=sess["repo"], branch=sess["branch"])
        return await render_repo_dashboard(q.message, uid, edit=True)

    if data == "repo_dash":
        sess["awaiting"] = None
        return await render_repo_dashboard(q.message, uid, edit=True)

    if data == "browse:":
        return await show_folder(q.message, uid, sess.get("path", ""), edit=True, page=sess.get("folder_page", 0))

    if data.startswith("fpage:"):
        pg = int(data.split(":", 1)[1])
        return await render_folder_page(q.message, uid, page=pg, edit=True)

    if data.startswith("bparent:"):
        return await show_folder(q.message, uid, data.split(":", 1)[1], edit=True)

    if data == "new_repo":
        sess["awaiting"] = "new_repo_name"
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('New Repository')}</b>\n\nSend the repository name (e.g. <code>my-app</code>):",
            InlineKeyboardMarkup([[btn(ego_font("Cancel"), callback_data="home", style="danger")]]),
        )

    if data in ("newrepo_vis:private", "newrepo_vis:public"):
        rname = sess["temp"].get("new_repo_name")
        if not rname:
            return await send_home_screen(q.message, uid, edit=True)
        is_priv = data.endswith(":private")
        sess["temp"] = {"new_repo_name": rname, "new_repo_private": is_priv, "create_repo_after": True}
        sess["pending_files"] = []
        sess["awaiting"] = "upload_queue"
        vis_lbl = "Private" if is_priv else "Public"
        kb = InlineKeyboardMarkup([
            [btn(ego_font("Create Empty Repo"), callback_data="upload_done", style="success")],
            [btn(ego_font("Cancel"), callback_data="upload_cancel", style="danger")],
        ])
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Ready')}:</b> <code>{esc(rname)}</code> (<code>{vis_lbl}</code>)\n\n"
            "Send files or a <b>.zip</b> now to include them, or tap <b>Create Empty Repo</b>:",
            kb,
        )

    if data == "upload_mode":
        sess["pending_files"] = []
        return await show_upload_prompt(q.message, uid, is_new_repo=False, edit=True)

    if data == "upload_cancel":
        sess["awaiting"] = None
        sess["pending_files"] = []
        sess["temp"] = {}
        return await render_repo_dashboard(q.message, uid, edit=True)

    if data == "upload_done":
        create_after = bool(sess["temp"].get("create_repo_after"))
        if create_after:
            rname = sess["temp"].get("new_repo_name")
            is_priv = bool(sess["temp"].get("new_repo_private", True))
            st_r, rd = await gh_req(
                rec["token"], "POST", "/user/repos",
                json_body={"name": rname, "private": is_priv, "auto_init": True},
            )
            if st_r not in (200, 201):
                return await _send_or_edit(
                    q.message,
                    f"Repo creation failed (HTTP {st_r}): {esc(rd.get('message', ''))}",
                    home_kb(uid, rec, sess),
                )
            sess["repo"] = rd["full_name"]
            sess["branch"] = rd.get("default_branch", "main")
            sess["path"] = ""

        files = list(sess["pending_files"])
        sess["awaiting"] = None
        sess["pending_files"] = []
        sess["temp"] = {}
        if not files:
            return await render_repo_dashboard(q.message, uid, edit=True)

        await _send_or_edit(q.message, f"Committing <b>{len(files)} file(s)</b> in 1 atomic commit...", None)
        ok, info = await commit_files_atomic(
            rec["token"], sess["repo"], sess["branch"], files,
            commit_msg(sess, f"Upload {len(files)} file(s)"), sess=sess,
        )
        prefix = "Done:" if ok else "GitHub error:"
        undo_kb = InlineKeyboardMarkup([[btn(f"↩ {ego_font('Undo Last Commit')}", callback_data="undo_ask", style="danger")]]) if ok else None
        await q.message.reply_text(f"<b>{prefix}</b> {esc(info)}", parse_mode=ParseMode.HTML, reply_markup=undo_kb)
        return await render_repo_dashboard(q.message, uid, edit=False)

    if data == "upload_mirror_ask":
        files = list(sess.get("pending_files") or [])
        if not files or not sess.get("repo"):
            return await render_repo_dashboard(q.message, uid, edit=True)
        diff = await analyze_repo_sync_diff(rec["token"], sess["repo"], sess["branch"], files)
        r_n = len(diff["replace"]) if diff else 0
        a_n = len(diff["add"]) if diff else len(files)
        rem = diff["remove"] if diff else []
        d_n = len(rem)
        rem_preview = ""
        if rem:
            shown = "\n".join(f"• <code>-{esc(p)}</code>" for p in rem[:8])
            more = f"\n<i>...and {d_n - 8} more old file(s)</i>" if d_n > 8 else ""
            rem_preview = f"\n\n<b>{ego_font('Will Remove Old Files')}:</b>\n{shown}{more}"
        kb = InlineKeyboardMarkup([
            [
                btn(f"⚡ {ego_font('Confirm Full Replace')}", callback_data="upload_mirror_confirm", style="success"),
                btn(f"✕ {ego_font('Cancel')}", callback_data="upload_cancel", style="danger"),
            ]
        ])
        return await _send_or_edit(
            q.message,
            f"<b>⚠️ {ego_font('Confirm Full Repo Replace')}</b>\n\n"
            f"<blockquote><b>{ego_font('Target')}:</b> <code>{esc(sess['repo'])}</code> (<code>{esc(sess['branch'])}</code>)\n"
            f"📊 <code>~{r_n} replace</code>  •  <code>+{a_n} add</code>  •  <code>-{d_n} removed</code>"
            f"{rem_preview}\n\n"
            f"<i>1 atomic commit — ↩ Undo Rollback stays available after push.</i></blockquote>",
            kb,
        )

    if data == "upload_mirror_confirm":
        files = list(sess.get("pending_files") or [])
        sess["awaiting"] = None
        sess["pending_files"] = []
        sess["temp"] = {}
        if not files or not sess.get("repo"):
            return await render_repo_dashboard(q.message, uid, edit=True)
        await _send_or_edit(
            q.message,
            f"⚡ Mirror-replacing <code>{esc(sess['repo'])}</code> with <b>{len(files)} file(s)</b> in 1 atomic commit...",
            None,
        )
        ok, info = await commit_files_atomic(
            rec["token"], sess["repo"], sess["branch"], files,
            commit_msg(sess, f"Full ZIP mirror sync ({len(files)} files)"),
            sess=sess, mirror=True,
        )
        prefix = "Mirror Synced:" if ok else "GitHub error:"
        undo_kb = InlineKeyboardMarkup([[btn(f"↩ {ego_font('Undo Last Commit')}", callback_data="undo_ask", style="danger")]]) if ok else None
        await q.message.reply_text(f"<b>{prefix}</b> {esc(info)}", parse_mode=ParseMode.HTML, reply_markup=undo_kb)
        return await render_repo_dashboard(q.message, uid, edit=False)

    if data.startswith("entry:"):
        idx = int(data.split(":")[1])
        e = sess["cached_entries"][idx]
        if e.get("type") == "dir":
            return await show_folder(q.message, uid, e["path"], edit=True)
        size_b = int(e.get("size") or 0)
        size_lbl = f"{size_b} B" if size_b < 1024 else f"{round(size_b / 1024, 1)} KB"
        code_block = ""
        if size_b <= 90000:
            st_f, fd = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/contents/{e['path']}", params={"ref": sess["branch"]})
            if st_f == 200 and isinstance(fd, dict) and fd.get("content"):
                try:
                    raw_bytes = base64.b64decode(fd["content"])
                    if b"\x00" not in raw_bytes[:512]:
                        preview = raw_bytes.decode("utf-8", errors="replace")[:2600]
                        code_block = f"\n<pre><code>{esc(preview)}</code></pre>"
                except Exception:
                    pass
        kb = InlineKeyboardMarkup([
            [btn(ego_font("Edit"), callback_data=f"editf:{idx}", style="primary"), btn(ego_font("Download"), callback_data=f"dl:{idx}")],
            [btn(ego_font("Explain"), callback_data=f"ai_file:{idx}"), btn(ego_font("Find Bugs"), callback_data=f"ai_bugs:{idx}")],
            [btn(ego_font("Delete File"), callback_data=f"del_ask:{idx}", style="danger"), btn(ego_font("Rename"), callback_data=f"ren:{idx}")],
            [btn(ego_font("Back"), callback_data="browse:")],
        ])
        return await _send_or_edit(
            q.message,
            f"<b>{esc(e['path'])}</b>  •  <code>{size_lbl}</code>{code_block}",
            kb,
        )

    if data.startswith("editf:"):
        idx = int(data.split(":")[1])
        e = sess["cached_entries"][idx]
        sess["awaiting"] = "edit_file_content"
        sess["temp"]["edit_target"] = e
        return await _send_or_edit(
            q.message,
            f"<b>{ego_font('Edit')} <code>{esc(e['path'])}</code></b>\n\n"
            "Send the complete new content as a text message, or upload a replacement file.",
            InlineKeyboardMarkup([[btn(ego_font("Cancel"), callback_data="browse:", style="danger")]]),
        )

    if data == "confirm_edit":
        staged = sess["temp"].pop("staged_edit", None)
        sess["temp"].pop("edit_target", None)
        sess["awaiting"] = None
        if not staged or not sess.get("repo"):
            return await show_folder(q.message, uid, sess.get("path", ""), edit=True)
        fpath = staged["path"]
        action = staged.get("action", "Update")
        await _send_or_edit(q.message, f"Committing <code>{esc(fpath)}</code>...", None)
        ok, info = await commit_files_atomic(
            rec["token"], sess["repo"], sess["branch"],
            [{"path": fpath, "bytes": staged["bytes"]}],
            commit_msg(sess, f"{action} {fpath}"), sess=sess,
        )
        done_word = {"Replace": "Replaced", "Create": "Created"}.get(action, "Updated")
        undo_kb = InlineKeyboardMarkup([[btn(f"↩ {ego_font('Undo Last Commit')}", callback_data="undo_ask", style="danger")]]) if ok else None
        await q.message.reply_text(
            f"<b>{done_word + ':' if ok else 'Error:'}</b> {esc(info)}",
            parse_mode=ParseMode.HTML,
            reply_markup=undo_kb,
        )
        return await show_folder(q.message, uid, sess.get("path", ""), edit=False)

    if data == "cancel_edit":
        sess["temp"].pop("staged_edit", None)
        sess["temp"].pop("edit_target", None)
        sess["awaiting"] = None
        await _send_or_edit(
            q.message,
            f"✕ <b>{ego_font('Cancelled')}</b> — no changes were pushed.",
            None,
        )
        return await show_folder(q.message, uid, sess.get("path", ""), edit=False)

    if data.startswith("ai_bugs:"):
        idx = int(data.split(":")[1])
        e = sess["cached_entries"][idx]
        await _send_or_edit(q.message, f"Scanning <code>{esc(e['name'])}</code> for bugs &amp; security issues...", None)
        st_f, fd = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/contents/{e['path']}", params={"ref": sess["branch"]})
        if st_f != 200 or not fd.get("content"):
            return await _send_or_edit(q.message, "Could not read file content.", InlineKeyboardMarkup([[btn(ego_font("Back"), callback_data="browse:")]]))
        content = base64.b64decode(fd["content"]).decode("utf-8", errors="replace")[:9000]
        ok, out = await ai_complete(
            uid,
            f"Hunt for bugs, logic flaws, edge cases, and security issues in this file ({e['path']}). "
            f"List exact fixes concisely.\n\n{content}",
        )
        return await send_ai_output(
            q.message,
            f"Bug Scan — {e['name']}",
            out,
            InlineKeyboardMarkup([[btn(ego_font("Back to Files"), callback_data="browse:")]]),
        )

    if data.startswith("dl:"):
        idx = int(data.split(":")[1])
        e = sess["cached_entries"][idx]
        st, fd = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/contents/{e['path']}", params={"ref": sess["branch"]})
        if st == 200 and fd.get("content"):
            bio = io.BytesIO(base64.b64decode(fd["content"]))
            bio.name = e["name"]
            await q.message.reply_document(document=bio, caption=f"<code>{esc(e['path'])}</code>", parse_mode=ParseMode.HTML)
        elif fd.get("download_url"):
            await q.message.reply_text(f"Download URL:\n{fd['download_url']}")
        return

    if data.startswith("ren:"):
        idx = int(data.split(":")[1])
        e = sess["cached_entries"][idx]
        sess["awaiting"] = "rename_file"
        sess["temp"]["rename_target"] = e
        return await _send_or_edit(
            q.message,
            f"Send new filename for <code>{esc(e['name'])}</code> (or /cancel):",
            InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="browse:")]]),
        )

    if data.startswith("del_ask:"):
        idx = int(data.split(":")[1])
        e = sess["cached_entries"][idx]
        return await _send_or_edit(
            q.message,
            f"Confirm delete <code>{esc(e['path'])}</code>?",
            InlineKeyboardMarkup([[InlineKeyboardButton("Yes, Delete", callback_data=f"del_ok:{idx}"), InlineKeyboardButton("Cancel", callback_data=f"entry:{idx}")]]),
        )

    if data.startswith("del_ok:"):
        idx = int(data.split(":")[1])
        e = sess["cached_entries"][idx]
        st, resp = await gh_req(
            rec["token"], "DELETE", f"/repos/{sess['repo']}/contents/{e['path']}",
            json_body={"message": commit_msg(sess, f"Delete {e['path']}"), "sha": e["sha"], "branch": sess["branch"]},
        )
        await q.message.reply_text(
            f"Deleted <code>{esc(e['path'])}</code>" if st in (200, 204) else f"Delete failed (HTTP {st}): {esc(resp.get('message', ''))}",
            parse_mode=ParseMode.HTML,
        )
        return await show_folder(q.message, uid, sess.get("path", ""), edit=True)

    if data == "new_file":
        sess["awaiting"] = "new_file_name"
        return await _send_or_edit(
            q.message,
            "Send the file path to create (e.g. <code>notes.txt</code> or <code>src/app.js</code>):",
            InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="repo_dash")]]),
        )

    if data == "branches":
        st, bdata = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/branches")
        branches = bdata if st == 200 and isinstance(bdata, list) else []
        sess["cached_branches"] = [b["name"] for b in branches]
        kb = [[InlineKeyboardButton(("• " if b == sess["branch"] else "") + b, callback_data=f"selbr:{i}")] for i, b in enumerate(sess["cached_branches"][:15])]
        kb.append([InlineKeyboardButton("New Branch", callback_data="new_branch"), InlineKeyboardButton("Dashboard", callback_data="repo_dash")])
        return await _send_or_edit(q.message, f"<b>Branches — {esc(sess['repo'])}</b>", InlineKeyboardMarkup(kb))

    if data.startswith("selbr:"):
        sess["branch"] = sess["cached_branches"][int(data.split(":")[1])]
        sess["path"] = ""
        return await render_repo_dashboard(q.message, uid, edit=True)

    if data == "new_branch":
        sess["awaiting"] = "new_branch"
        return await _send_or_edit(q.message, f"Send new branch name (from <code>{esc(sess['branch'])}</code>):", InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="branches")]]))

    if data == "commits":
        st, cdata = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/commits", params={"sha": sess["branch"], "per_page": 8})
        lines = []
        can_rollback = False
        if st == 200 and isinstance(cdata, list):
            can_rollback = len(cdata) >= 2
            for c in cdata:
                sha = c.get("sha", "")[:7]
                m = esc((c.get("commit", {}).get("message", "") or "").splitlines()[0][:60])
                lines.append(f"• <code>{sha}</code> — {m}")
        body = "\n".join(lines) if lines else "<i>No commits found.</i>"
        text = f"<b>{ego_font('Recent Commits')}</b>  •  <code>{esc(sess['branch'])}</code>\n\n<blockquote>{body}</blockquote>"
        rows = []
        if can_rollback:
            rows.append([btn(f"↩ {ego_font('Rollback Last Commit')}", callback_data="undo_ask", style="danger")])
        rows.append([btn(ego_font("Dashboard"), callback_data="repo_dash", style="primary")])
        return await _send_or_edit(q.message, text, InlineKeyboardMarkup(rows))

    if data == "undo_ask":
        if not sess.get("repo"):
            return await show_repos(q.message, uid, 0, edit=True)
        lc = sess.get("last_commit")
        from_sha = ""
        to_sha = ""
        to_msg = ""
        if lc and lc.get("repo") == sess["repo"] and lc.get("branch") == sess["branch"] and lc.get("prev_sha"):
            from_sha = lc.get("new_sha", "")
            to_sha = lc["prev_sha"]
            to_msg = f"Previous commit before: {lc.get('msg', '')[:50]}"
        else:
            st_c, cdata = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/commits", params={"sha": sess["branch"], "per_page": 2})
            if st_c == 200 and isinstance(cdata, list) and len(cdata) >= 2:
                from_sha = cdata[0].get("sha", "")
                to_sha = cdata[1].get("sha", "")
                to_msg = (cdata[1].get("commit", {}).get("message", "") or "").splitlines()[0][:55]
        if not to_sha:
            return await _send_or_edit(
                q.message,
                f"<b>{ego_font('Rollback Unavailable')}</b>\n\n<blockquote>Need at least 2 commits on <code>{esc(sess['branch'])}</code> to roll back.</blockquote>",
                InlineKeyboardMarkup([[btn(ego_font("Dashboard"), callback_data="repo_dash", style="primary")]]),
            )
        sess["temp"]["pending_undo"] = {
            "repo": sess["repo"],
            "branch": sess["branch"],
            "from_sha": from_sha,
            "to_sha": to_sha,
        }
        kb = InlineKeyboardMarkup([
            [
                btn(f"✓ {ego_font('Confirm Rollback')}", callback_data="undo_confirm", style="success"),
                btn(f"✕ {ego_font('Cancel')}", callback_data="repo_dash", style="danger"),
            ]
        ])
        return await _send_or_edit(
            q.message,
            f"<b>⚠️ {ego_font('Confirm Rollback')}</b>\n\n"
            f"<blockquote><b>{ego_font('Repo')}:</b> <code>{esc(sess['repo'])}</code> (<code>{esc(sess['branch'])}</code>)\n"
            f"<b>{ego_font('Current')}:</b> <code>{esc(from_sha[:7])}</code>\n"
            f"<b>{ego_font('Restore')}:</b> <code>{esc(to_sha[:7])}</code>\n"
            f"<i>{esc(to_msg)}</i></blockquote>",
            kb,
        )

    if data == "undo_confirm":
        pu = sess["temp"].pop("pending_undo", None)
        if not pu:
            return await render_repo_dashboard(q.message, uid, edit=True)
        await _send_or_edit(q.message, f"Rolling back <code>{esc(pu['branch'])}</code> to <code>{esc(pu['to_sha'][:7])}</code>...", None)
        st_r, rdata = await gh_req(
            rec["token"], "PATCH", f"/repos/{pu['repo']}/git/refs/heads/{pu['branch']}",
            json_body={"sha": pu["to_sha"], "force": True},
        )
        if st_r == 200:
            sess["last_commit"] = None
            await q.message.reply_text(
                f"↩ <b>{ego_font('Rolled Back')}</b>  •  <code>{esc(pu['branch'])}</code> restored to <code>{esc(pu['to_sha'][:7])}</code>.",
                parse_mode=ParseMode.HTML,
            )
        else:
            msg = rdata.get("message", "") if isinstance(rdata, dict) else ""
            await q.message.reply_text(
                f"<b>Rollback failed (HTTP {st_r}):</b> {esc(msg)}",
                parse_mode=ParseMode.HTML,
            )
        return await render_repo_dashboard(q.message, uid, edit=False)

    if data == "issues":
        st, idata = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/issues", params={"state": "open", "per_page": 10})
        items = [i for i in (idata if st == 200 and isinstance(idata, list) else []) if "pull_request" not in i]
        lines = [f"• <b>#{i['number']}</b> {esc(i['title'][:55])}" for i in items]
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("New Issue", callback_data="new_issue")],
            [InlineKeyboardButton("Dashboard", callback_data="repo_dash")],
        ])
        return await _send_or_edit(q.message, f"<b>Open Issues ({len(items)})</b>\n\n" + ("\n".join(lines) or "No open issues."), kb)

    if data == "new_issue":
        sess["awaiting"] = "new_issue"
        return await _send_or_edit(q.message, "Send issue title (optional second line = body):", InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="issues")]]))

    if data == "prs":
        st, pdata = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/pulls", params={"state": "open", "per_page": 10})
        items = pdata if st == 200 and isinstance(pdata, list) else []
        lines = [f"• <b>#{p['number']}</b> {esc(p['title'][:55])}" for p in items]
        return await _send_or_edit(
            q.message,
            f"<b>Open Pull Requests ({len(items)})</b>\n\n" + ("\n".join(lines) or "No open pull requests."),
            InlineKeyboardMarkup([[InlineKeyboardButton("Dashboard", callback_data="repo_dash")]]),
        )

    if data == "actions":
        st, wf_data = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/actions/workflows")
        st_r, run_data = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/actions/runs", params={"per_page": 4})
        wfs = wf_data.get("workflows", []) if st == 200 and isinstance(wf_data, dict) else []
        sess["cached_wfs"] = wfs
        kb = [[InlineKeyboardButton(f"Run: {w['name']}", callback_data=f"runwf:{i}")] for i, w in enumerate(wfs[:6])]
        runs = run_data.get("workflow_runs", []) if st_r == 200 and isinstance(run_data, dict) else []
        lines = []
        for r in runs:
            concl = r.get("conclusion") or r.get("status") or "queued"
            lines.append(f"• {esc(r.get('name', 'Run'))} — <code>{concl}</code>")
        kb.append([InlineKeyboardButton("Refresh", callback_data="actions"), InlineKeyboardButton("Dashboard", callback_data="repo_dash")])
        return await _send_or_edit(q.message, "<b>GitHub Actions</b>\n\n" + ("\n".join(lines) or "No recent runs."), InlineKeyboardMarkup(kb))

    if data.startswith("runwf:"):
        wf = sess["cached_wfs"][int(data.split(":")[1])]
        st, resp = await gh_req(rec["token"], "POST", f"/repos/{sess['repo']}/actions/workflows/{wf['id']}/dispatches", json_body={"ref": sess["branch"]})
        await q.message.reply_text("Workflow triggered." if st == 204 else f"Failed (HTTP {st}): {esc(resp.get('message', ''))}")
        return await render_repo_dashboard(q.message, uid, edit=False)

    if data == "releases":
        st, rdata = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/releases", params={"per_page": 6})
        items = rdata if st == 200 and isinstance(rdata, list) else []
        lines = [f"• <code>{esc(r['tag_name'])}</code> — {esc(r.get('name') or '')}" for r in items]
        return await _send_or_edit(
            q.message,
            f"<b>Releases ({len(items)})</b>\n\n" + ("\n".join(lines) or "No releases yet."),
            InlineKeyboardMarkup([[InlineKeyboardButton("Dashboard", callback_data="repo_dash")]]),
        )

    if data == "collabs":
        st, cdata = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/collaborators")
        items = cdata if st == 200 and isinstance(cdata, list) else []
        lines = [f"• @{esc(u['login'])}" for u in items]
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Add Collaborator", callback_data="add_collab")],
            [InlineKeyboardButton("Dashboard", callback_data="repo_dash")],
        ])
        return await _send_or_edit(q.message, f"<b>Collaborators ({len(items)})</b>\n\n" + ("\n".join(lines) or "None."), kb)

    if data == "add_collab":
        sess["awaiting"] = "add_collab"
        return await _send_or_edit(q.message, "Send GitHub username to invite:", InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="collabs")]]))

    if data == "readme":
        st, rd = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/readme", params={"ref": sess["branch"]})
        if st == 200 and rd.get("content"):
            content = base64.b64decode(rd["content"]).decode("utf-8", errors="replace")[:3500]
            return await _send_or_edit(q.message, f"<b>README.md</b>\n\n<pre>{esc(content)}</pre>", InlineKeyboardMarkup([[InlineKeyboardButton("Dashboard", callback_data="repo_dash")]]))
        return await _send_or_edit(q.message, "No README found.", InlineKeyboardMarkup([[InlineKeyboardButton("Dashboard", callback_data="repo_dash")]]))

    if data == "star_repo":
        st_c, _ = await gh_req(rec["token"], "GET", f"/user/starred/{sess['repo']}")
        if st_c == 204:
            await gh_req(rec["token"], "DELETE", f"/user/starred/{sess['repo']}")
            await q.message.reply_text("Unstarred repository.")
        else:
            await gh_req(rec["token"], "PUT", f"/user/starred/{sess['repo']}")
            await q.message.reply_text("Starred repository.")
        return await render_repo_dashboard(q.message, uid, edit=False)

    if data == "fork_repo":
        st, resp = await gh_req(rec["token"], "POST", f"/repos/{sess['repo']}/forks")
        await q.message.reply_text(f"Forked to <code>{esc(resp.get('full_name', ''))}</code>" if st in (200, 202) else f"Fork failed (HTTP {st}).", parse_mode=ParseMode.HTML)
        return

    if data == "dl_zip":
        await q.message.reply_text(f"📦 {ego_font('Preparing Repo Backup Zip')}...", parse_mode=ParseMode.HTML)
        st, zbytes = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/zipball/{sess['branch']}", raw=True)
        if st == 200 and zbytes:
            if len(zbytes) > 48 * 1024 * 1024:
                return await q.message.reply_text(
                    f"⚠️ <b>ZIP too large for Telegram</b> (<code>{fmt_size(len(zbytes))}</code> &gt; 48 MB limit).",
                    parse_mode=ParseMode.HTML,
                )
            bio = io.BytesIO(zbytes)
            bio.name = f"{sess['repo'].split('/')[-1]}-{sess['branch']}.zip"
            await q.message.reply_document(
                document=bio,
                caption=f"📦 <b>{ego_font('Repo Backup')}</b>  •  <code>{esc(sess['repo'])}</code> (<code>{esc(sess['branch'])}</code>)  •  <code>{fmt_size(len(zbytes))}</code>",
                parse_mode=ParseMode.HTML,
            )
        else:
            await q.message.reply_text(f"ZIP download failed (HTTP {st}).")
        return

    if data == "settings":
        st, r = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}")
        is_priv = r.get("private", False) if st == 200 else False
        vis_btn = "Make Public" if is_priv else "Make Private"
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(vis_btn, callback_data="toggle_vis")],
            [InlineKeyboardButton("Delete Repository", callback_data="del_repo_ask")],
            [InlineKeyboardButton("Dashboard", callback_data="repo_dash")],
        ])
        return await _send_or_edit(q.message, f"<b>Settings — {esc(sess['repo'])}</b>\nVisibility: <code>{'Private' if is_priv else 'Public'}</code>", kb)

    if data == "toggle_vis":
        st, r = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}")
        new_priv = not r.get("private", False)
        st2, _ = await gh_req(rec["token"], "PATCH", f"/repos/{sess['repo']}", json_body={"private": new_priv})
        await q.message.reply_text(f"Visibility updated: <b>{'Private' if new_priv else 'Public'}</b>." if st2 == 200 else f"Failed (HTTP {st2}).", parse_mode=ParseMode.HTML)
        return await render_repo_dashboard(q.message, uid, edit=False)

    if data == "del_repo_ask":
        return await _send_or_edit(
            q.message,
            f"<b>PERMANENTLY DELETE</b> <code>{esc(sess['repo'])}</code>?\nThis cannot be undone.",
            InlineKeyboardMarkup([[InlineKeyboardButton("YES, DELETE", callback_data="del_repo_ok"), InlineKeyboardButton("Cancel", callback_data="settings")]]),
        )

    if data == "del_repo_ok":
        st, _ = await gh_req(rec["token"], "DELETE", f"/repos/{sess['repo']}")
        if st == 204:
            old = sess["repo"]
            sess["repo"] = None
            await q.message.reply_text(f"Deleted <code>{esc(old)}</code>.", parse_mode=ParseMode.HTML)
            return await show_repos(q.message, uid, 0, edit=False)
        return await q.message.reply_text(f"Delete failed (HTTP {st}) — check delete_repo scope.")


# ---------------------------------------------------------------------------
# Text, Media & Document Handlers
# ---------------------------------------------------------------------------
async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    uid = update.effective_user.id
    sess = get_sess(uid)
    lang = get_user_lang(uid) or "en"
    mode = sess.get("awaiting")
    txt = (update.effective_message.text or "").strip()
    if not mode:
        rec = get_user_record(uid)
        if rec:
            m = re.match(r"^(?:https?://github\.com/)?([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", txt)
            if m:
                full = f"{m.group(1)}/{m.group(2)}"
                st, rinfo = await gh_req(rec["token"], "GET", f"/repos/{full}")
                if st == 200 and isinstance(rinfo, dict) and rinfo.get("full_name"):
                    sess["repo"] = rinfo["full_name"]
                    sess["branch"] = rinfo.get("default_branch") or "main"
                    sess["path"] = ""
                    save_user_prefs(uid, repo=sess["repo"], branch=sess["branch"])
                    return await render_repo_dashboard(update.effective_message, uid, edit=False)
        return

    if mode == "owner_set_logger" and is_owner_id(uid):
        sess["awaiting"] = None
        val = txt.strip().lower()
        if val in ("off", "0", "none"):
            set_setting("logger_id", "0")
            return await update.effective_message.reply_text("Logger turned <b>OFF</b>.", parse_mode=ParseMode.HTML, reply_markup=owner_panel_kb())
        try:
            cid = int(val)
        except ValueError:
            return await update.effective_message.reply_text("Invalid Chat ID. Example: <code>-1001234567890</code>", parse_mode=ParseMode.HTML, reply_markup=owner_panel_kb())
        set_setting("logger_id", str(cid))
        return await update.effective_message.reply_text(f"Logger updated to <code>{cid}</code>.", parse_mode=ParseMode.HTML, reply_markup=owner_panel_kb())

    if mode == "owner_ban_toggle" and is_owner_id(uid):
        sess["awaiting"] = None
        if not txt.isdigit():
            return await update.effective_message.reply_text("Send a valid numeric User ID.", reply_markup=owner_panel_kb())
        tid = int(txt)
        if is_owner_id(tid):
            return await update.effective_message.reply_text("Cannot ban the owner.", reply_markup=owner_panel_kb())
        currently = is_banned(tid)
        set_banned(tid, not currently)
        label = "UNBANNED" if currently else "BANNED"
        return await update.effective_message.reply_text(
            f"User <code>{tid}</code> is now <b>{label}</b>.",
            parse_mode=ParseMode.HTML,
            reply_markup=owner_panel_kb(),
        )

    if mode == "owner_broadcast" and is_owner_id(uid):
        sess["awaiting"] = None
        ids = get_all_bot_user_ids()
        sent = 0
        failed = 0
        status = await update.effective_message.reply_text(f"Broadcasting to {len(ids)} users...")
        for target_id in ids:
            try:
                await update.effective_message.copy(chat_id=target_id)
                sent += 1
            except Exception:
                failed += 1
        return await status.edit_text(
            f"<b>Broadcast Complete</b>\nSent: <code>{sent}</code>\nFailed: <code>{failed}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=owner_panel_kb(),
        )

    if mode == "ai_key":
        try:
            await update.effective_message.delete()
        except Exception:
            pass
        sess["awaiting"] = None
        if txt.startswith("AIza") or txt.startswith("AQ."):
            prov = "gemini"
        elif txt.startswith("gsk_"):
            prov = "groq"
        else:
            return await update.effective_message.chat.send_message(
                "Invalid AI key format. Use a Gemini key (<code>AIza...</code>) or Groq key (<code>gsk_...</code>).",
                parse_mode=ParseMode.HTML,
                reply_markup=ai_studio_kb(uid, sess),
            )
        save_user_ai_key(uid, prov, txt)
        return await update.effective_message.chat.send_message(
            f"Saved your <b>{prov.title()}</b> key securely (encrypted).\n\n" + ai_studio_text(uid, sess),
            parse_mode=ParseMode.HTML,
            reply_markup=ai_studio_kb(uid, sess),
        )

    if mode == "ai_ask":
        sess["awaiting"] = None
        wait = await update.effective_message.reply_text("Thinking...")
        ctx = ""
        rec_a = get_user_record(uid)
        if rec_a and sess.get("repo"):
            ctx = await fetch_repo_snapshot(rec_a["token"], sess["repo"], sess["branch"]) + "\n\n"
        ok, ans = await ai_complete(uid, ctx + f"User question:\n{txt}")
        try:
            await wait.delete()
        except Exception:
            pass
        return await send_ai_output(update.effective_message, "AI Answer" if ok else "AI Notice", ans, ai_studio_kb(uid, sess))

    if mode == "token":
        try:
            await update.effective_message.delete()
        except Exception:
            pass
        sess["awaiting"] = None
        if not (txt.startswith("ghp_") or txt.startswith("github_pat_")):
            return await update.effective_message.chat.send_message(
                "Invalid token format. Use a GitHub Classic Token starting with <code>ghp_...</code>",
                parse_mode=ParseMode.HTML,
                reply_markup=home_kb(uid, get_user_record(uid), sess),
            )
        st, udata, hdrs = await gh_req_headers(txt, "GET", "/user")
        if st != 200 or not isinstance(udata, dict) or not udata.get("login"):
            return await update.effective_message.chat.send_message(
                f"GitHub rejected token (HTTP {st}).",
                parse_mode=ParseMode.HTML,
                reply_markup=home_kb(uid, get_user_record(uid), sess),
            )
        login = udata["login"]
        scopes = hdrs.get("X-OAuth-Scopes") or hdrs.get("x-oauth-scopes") or ""
        scope_list = [s.strip() for s in scopes.split(",") if s.strip()]
        warn = ""
        if txt.startswith("ghp_") and scope_list:
            missing = [s for s in ("repo", "workflow") if s not in scope_list]
            if missing:
                warn = f"\n<i>Note: missing scope(s): <code>{', '.join(missing)}</code></i>"
        save_user_token(uid, login, txt)
        sess["repo"] = None
        save_user_prefs(uid, repo="")
        rec = get_user_record(uid)
        pub_n = udata.get("public_repos", 0)
        return await update.effective_message.chat.send_message(
            tr(lang, "connected").format(login=esc(login))
            + f"\nPublic repos: <code>{pub_n}</code>{warn}\n\n"
            + home_text(uid, rec, sess),
            parse_mode=ParseMode.HTML,
            reply_markup=home_kb(uid, rec, sess),
        )

    rec = get_user_record(uid)
    if not rec:
        return

    if mode == "edit_file_content":
        target = sess["temp"].get("edit_target")
        if not target or not sess.get("repo"):
            sess["awaiting"] = None
            return await render_repo_dashboard(update.effective_message, uid, edit=False)
        raw = (update.effective_message.text or "").encode("utf-8")
        warnings = analyze_file_safety(target["path"], raw)
        old_bytes = await fetch_current_file_bytes(rec["token"], sess["repo"], sess["branch"], target["path"])
        diff_line = compute_diff_summary(old_bytes, raw)
        sess["temp"]["staged_edit"] = {
            "path": target["path"],
            "bytes": raw,
            "action": "Update",
            "old_size": int(target.get("size") or 0),
        }
        sess["awaiting"] = "confirm_edit"
        card_text, card_kb = build_confirm_edit_card(
            sess, target["path"], raw,
            action="Update",
            old_size=int(target.get("size") or 0),
            warnings=warnings,
            diff_line=diff_line,
        )
        return await update.effective_message.reply_text(
            card_text, parse_mode=ParseMode.HTML, reply_markup=card_kb
        )

    if mode == "edit_gh_bio":
        sess["awaiting"] = None
        st, _ = await gh_req(rec["token"], "PATCH", "/user", json_body={"bio": txt})
        msg = "GitHub bio updated." if st == 200 else f"Failed to update bio (HTTP {st})."
        return await update.effective_message.reply_text(
            msg,
            reply_markup=InlineKeyboardMarkup([[btn(ego_font("Profile"), callback_data="gh_profile", style="primary")]]),
        )

    if mode == "global_repo_search":
        sess["awaiting"] = None
        st, res = await gh_req(rec["token"], "GET", "/search/repositories", params={"q": txt, "per_page": 8})
        items = res.get("items", []) if st == 200 and isinstance(res, dict) else []
        if not items:
            return await update.effective_message.reply_text("No GitHub repositories found.", reply_markup=InlineKeyboardMarkup([[btn(ego_font("Back"), callback_data="search_hub")]]))
        sess["cached_repos"] = items
        rows = [[btn(f"★ {r.get('stargazers_count',0)}  {r['full_name']}", callback_data=f"selrepo:{i}")] for i, r in enumerate(items[:8])]
        rows.append([btn(ego_font("Search Again"), callback_data="search_hub", style="primary"), btn(ego_font("Home"), callback_data="home")])
        return await update.effective_message.reply_text(
            f"<b>{ego_font('GitHub Repos')}:</b> <code>{esc(txt)}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(rows),
        )

    if mode == "global_user_search":
        sess["awaiting"] = None
        st, res = await gh_req(rec["token"], "GET", "/search/users", params={"q": txt, "per_page": 10})
        items = res.get("items", []) if st == 200 and isinstance(res, dict) else []
        lines = [f"• <a href=\"{u['html_url']}\">@{esc(u['login'])}</a>" for u in items[:10]]
        body = "\n".join(lines) if lines else "<i>No users found.</i>"
        return await update.effective_message.reply_text(
            f"<b>{ego_font('GitHub Users')}:</b> <code>{esc(txt)}</code>\n\n<blockquote>{body}</blockquote>",
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([[btn(ego_font("Search Again"), callback_data="search_hub", style="primary"), btn(ego_font("Home"), callback_data="home")]]),
        )

    if mode == "repo_search":
        sess["awaiting"] = None
        return await run_repo_search(update.effective_message, uid, txt.lower(), edit=False)

    if mode == "new_repo_name":
        parts = txt.split()
        rname = re.sub(r"[^A-Za-z0-9._-]", "-", parts[0]).strip("-")
        if not rname:
            return await update.effective_message.reply_text("Send a valid repository name (e.g. <code>my-app</code>).", parse_mode=ParseMode.HTML)
        sess["temp"] = {"new_repo_name": rname}
        sess["awaiting"] = None
        kb = InlineKeyboardMarkup([
            [
                btn(f"🔒 {ego_font('Private')}", callback_data="newrepo_vis:private", style="primary"),
                btn(f"🌐 {ego_font('Public')}", callback_data="newrepo_vis:public", style="success"),
            ],
            [btn(ego_font("Cancel"), callback_data="home", style="danger")],
        ])
        return await update.effective_message.reply_text(
            f"<b>{ego_font('Choose Visibility')}</b>  •  <code>{esc(rname)}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=kb,
        )

    if mode == "new_file_name":
        sess["temp"]["new_file_path"] = txt.strip("/")
        sess["awaiting"] = "new_file_body"
        return await update.effective_message.reply_text(f"Send content for <code>{esc(sess['temp']['new_file_path'])}</code>:", parse_mode=ParseMode.HTML)

    if mode == "new_file_body":
        fpath = sess["temp"].pop("new_file_path", "note.txt")
        raw = (update.effective_message.text or "").encode("utf-8")
        warnings = analyze_file_safety(fpath, raw)
        sess["temp"]["staged_edit"] = {
            "path": fpath,
            "bytes": raw,
            "action": "Create",
            "old_size": None,
        }
        sess["awaiting"] = "confirm_edit"
        card_text, card_kb = build_confirm_edit_card(
            sess, fpath, raw,
            action="Create",
            old_size=None,
            warnings=warnings,
        )
        return await update.effective_message.reply_text(
            card_text, parse_mode=ParseMode.HTML, reply_markup=card_kb
        )

    if mode == "rename_file":
        e = sess["temp"].pop("rename_target", None)
        sess["awaiting"] = None
        if not e:
            return
        new_name = clean_filename(txt)
        parent = "/".join(e["path"].split("/")[:-1])
        new_path = f"{parent}/{new_name}" if parent else new_name
        st_g, fd = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/contents/{e['path']}", params={"ref": sess["branch"]})
        if st_g != 200 or not fd.get("content"):
            return await update.effective_message.reply_text(f"Read failed (HTTP {st_g}).")
        st_p, _ = await gh_req(rec["token"], "PUT", f"/repos/{sess['repo']}/contents/{new_path}", json_body={
            "message": commit_msg(sess, f"Rename {e['path']} -> {new_path}"),
            "content": fd["content"].replace("\n", ""),
            "branch": sess["branch"],
        })
        if st_p in (200, 201):
            await gh_req(rec["token"], "DELETE", f"/repos/{sess['repo']}/contents/{e['path']}", json_body={
                "message": commit_msg(sess, f"Remove old {e['path']}"),
                "sha": e["sha"],
                "branch": sess["branch"],
            })
            await update.effective_message.reply_text(f"Renamed to <code>{esc(new_path)}</code>", parse_mode=ParseMode.HTML)
        else:
            await update.effective_message.reply_text(f"Rename failed (HTTP {st_p}).")
        return await show_folder(update.effective_message, uid, sess.get("path", ""), edit=False)

    if mode == "new_branch":
        sess["awaiting"] = None
        st_ref, ref_d = await gh_req(rec["token"], "GET", f"/repos/{sess['repo']}/git/ref/heads/{sess['branch']}")
        if st_ref != 200:
            return await update.effective_message.reply_text("Failed to read source branch.")
        st_n, nd = await gh_req(rec["token"], "POST", f"/repos/{sess['repo']}/git/refs", json_body={
            "ref": f"refs/heads/{txt.strip()}",
            "sha": ref_d["object"]["sha"],
        })
        if st_n in (200, 201):
            sess["branch"] = txt.strip()
            await update.effective_message.reply_text(f"Switched to <code>{esc(sess['branch'])}</code>", parse_mode=ParseMode.HTML)
        else:
            await update.effective_message.reply_text(f"Branch failed (HTTP {st_n}): {esc(nd.get('message', ''))}")
        return await render_repo_dashboard(update.effective_message, uid, edit=False)

    if mode == "new_issue":
        sess["awaiting"] = None
        lines = txt.splitlines()
        title, body = lines[0], "\n".join(lines[1:])
        st_i, id_d = await gh_req(rec["token"], "POST", f"/repos/{sess['repo']}/issues", json_body={"title": title, "body": body})
        await update.effective_message.reply_text(f"Created Issue #{id_d.get('number')}" if st_i in (200, 201) else f"Issue failed (HTTP {st_i}).")
        return await render_repo_dashboard(update.effective_message, uid, edit=False)

    if mode == "add_collab":
        sess["awaiting"] = None
        username = txt.lstrip("@").strip()
        st_c, cd = await gh_req(rec["token"], "PUT", f"/repos/{sess['repo']}/collaborators/{username}")
        await update.effective_message.reply_text(f"Invited @{esc(username)}" if st_c in (201, 204) else f"Invite failed (HTTP {st_c}): {esc(cd.get('message', ''))}", parse_mode=ParseMode.HTML)
        return await render_repo_dashboard(update.effective_message, uid, edit=False)


async def on_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner_id(uid):
        return
    sess = get_sess(uid)
    mode = sess.get("awaiting")
    msg = update.effective_message
    if not msg:
        return

    if mode == "owner_media":
        sess["awaiting"] = None
        if msg.photo:
            set_setting("start_media_id", msg.photo[-1].file_id)
            set_setting("start_media_type", "photo")
        elif msg.video:
            set_setting("start_media_id", msg.video.file_id)
            set_setting("start_media_type", "video")
        elif msg.animation:
            set_setting("start_media_id", msg.animation.file_id)
            set_setting("start_media_type", "animation")
        return await msg.reply_text("Start banner saved. Send /start to preview.", reply_markup=owner_panel_kb())

    if mode == "owner_logger_media":
        sess["awaiting"] = None
        if msg.photo:
            set_setting("logger_media_id", msg.photo[-1].file_id)
            set_setting("logger_media_type", "photo")
        elif msg.video:
            set_setting("logger_media_id", msg.video.file_id)
            set_setting("logger_media_type", "video")
        elif msg.animation:
            set_setting("logger_media_id", msg.animation.file_id)
            set_setting("logger_media_type", "animation")
        return await msg.reply_text(
            "Logger banner saved. Tap <b>Logger Settings → Test Log</b> to preview.",
            parse_mode=ParseMode.HTML,
            reply_markup=owner_panel_kb(),
        )

    if mode == "owner_broadcast":
        sess["awaiting"] = None
        ids = get_all_bot_user_ids()
        sent = 0
        failed = 0
        status = await msg.reply_text(f"Broadcasting to {len(ids)} users...")
        for target_id in ids:
            try:
                await msg.copy(chat_id=target_id)
                sent += 1
            except Exception:
                failed += 1
        return await status.edit_text(
            f"<b>Broadcast Complete</b>\nSent: <code>{sent}</code>\nFailed: <code>{failed}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=owner_panel_kb(),
        )


async def on_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    touch_bot_user(update.effective_user)
    uid = update.effective_user.id
    rec = get_user_record(uid)
    sess = get_sess(uid)
    if not rec:
        return await update.effective_message.reply_text("Connect your GitHub token first using /login.")
    doc = update.effective_message.document
    if not doc:
        return
    if sess.get("awaiting") == "edit_file_content" and sess["temp"].get("edit_target") and sess.get("repo"):
        target = sess["temp"].get("edit_target")
        orig_up = doc.file_name or "file.bin"
        tg_file = await doc.get_file()
        raw = bytes(await tg_file.download_as_bytearray())
        warnings = analyze_file_safety(target["path"], raw, uploaded_name=orig_up)
        old_bytes = await fetch_current_file_bytes(rec["token"], sess["repo"], sess["branch"], target["path"])
        diff_line = compute_diff_summary(old_bytes, raw)
        sess["temp"]["staged_edit"] = {
            "path": target["path"],
            "bytes": raw,
            "action": "Replace",
            "old_size": int(target.get("size") or 0),
        }
        sess["awaiting"] = "confirm_edit"
        card_text, card_kb = build_confirm_edit_card(
            sess, target["path"], raw,
            action="Replace",
            old_size=int(target.get("size") or 0),
            uploaded_name=orig_up,
            warnings=warnings,
            diff_line=diff_line,
        )
        return await update.effective_message.reply_text(
            card_text, parse_mode=ParseMode.HTML, reply_markup=card_kb
        )
    orig_name = doc.file_name or "file.bin"
    cleaned = clean_filename(orig_name)
    prefix = (update.effective_message.caption or sess.get("path") or "").strip().strip("/")

    tg_file = await doc.get_file()
    raw = bytes(await tg_file.download_as_bytearray())

    added = 0
    stripped_note = ""
    def _queue_file(dest_path: str, file_bytes: bytes):
        for idx_p, existing in enumerate(sess["pending_files"]):
            if existing["path"] == dest_path:
                sess["pending_files"][idx_p] = {"path": dest_path, "bytes": file_bytes}
                return
        sess["pending_files"].append({"path": dest_path, "bytes": file_bytes})

    is_zip_drop = False
    if cleaned.lower().endswith(".zip") and zipfile.is_zipfile(io.BytesIO(raw)):
        is_zip_drop = True
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            all_entries = [info for info in zf.infolist() if not info.is_dir()]
            file_infos = [info for info in all_entries if not _is_zip_junk(info.filename)]
            junk_skipped = len(all_entries) - len(file_infos)
            drop_root = strip_zip_wrapper([info.filename for info in file_infos])
            notes = []
            if drop_root:
                notes.append("wrapper stripped")
            if junk_skipped:
                notes.append(f"{junk_skipped} junk skipped")
            if notes:
                stripped_note = f" <i>({', '.join(notes)})</i>"
            for info in file_infos:
                raw_parts = info.filename.strip("/").split("/")
                if drop_root and len(raw_parts) > 1:
                    raw_parts = raw_parts[1:]
                parts = [
                    clean_filename(pt) if i == len(raw_parts) - 1 else pt
                    for i, pt in enumerate(raw_parts)
                ]
                dest = "/".join([pt for pt in [prefix] + parts if pt])
                if dest and not _is_zip_junk(dest):
                    _queue_file(dest, zf.read(info.filename))
                    added += 1
    else:
        dest = f"{prefix}/{cleaned}" if prefix else cleaned
        _queue_file(dest, raw)
        added = 1

    was_in_upload_mode = sess.get("awaiting") == "upload_queue"
    sess["awaiting"] = "upload_queue"
    total_p = len(sess["pending_files"])
    preview = "\n".join(f"• <code>{esc(f['path'])}</code>" for f in sess["pending_files"][-6:])
    if total_p > 6:
        preview = f"<i>({total_p - 6} earlier queued)</i>\n" + preview

    # Always show Repo Picker when no repo is active OR when a ZIP is dropped outside active Upload mode
    if (not sess.get("repo") or (is_zip_drop and not was_in_upload_mode)) and not sess["temp"].get("create_repo_after"):
        repos = sess.get("cached_repos") or []
        if not repos:
            st, rdata = await gh_req(rec["token"], "GET", "/user/repos", params={"per_page": 100, "sort": "updated"})
            if st == 200 and isinstance(rdata, list):
                repos = rdata
                sess["cached_repos"] = repos
        kb_rows = []
        for idx, r in enumerate(repos[:8]):
            tag = "🔒" if r.get("private") else "🌐"
            cur = " ✓" if r.get("full_name") == sess.get("repo") else ""
            kb_rows.append([btn(f"{tag} {r['name']}{cur}", callback_data=f"qpick:{idx}")])
        kb_rows.append([btn(f"✕ {ego_font('Cancel')}", callback_data="upload_cancel", style="danger")])
        return await update.effective_message.reply_text(
            f"<b>📦 {ego_font('Choose Repository')}</b>  •  <code>+{added} • {total_p} pending</code>{stripped_note}\n\n"
            f"<blockquote>{preview}</blockquote>\n"
            "Pick which repository to sync into:",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(kb_rows),
        )

    q_warnings: list[str] = []
    for pf in sess["pending_files"]:
        for w in analyze_file_safety(pf["path"], pf["bytes"]):
            if w not in q_warnings:
                q_warnings.append(w)

    is_new_repo = bool(sess["temp"].get("create_repo_after"))
    sync_block = ""
    if not is_new_repo and sess.get("repo"):
        diff = await analyze_repo_sync_diff(rec["token"], sess["repo"], sess["branch"], sess["pending_files"])
        sync_line = fmt_sync_plan(diff)
        if sync_line:
            sync_block = f"\n{sync_line}"

    if is_new_repo:
        done_lbl = "Confirm — Create Repo"
    elif q_warnings:
        done_lbl = f"Confirm Anyway ({total_p})"
    else:
        done_lbl = f"Smart Sync ({total_p})" if (is_zip_drop or total_p > 1) else f"Confirm Upload ({total_p})"

    target_lbl = (
        f"<b>{ego_font('New Repo')}:</b> <code>{esc(sess['temp'].get('new_repo_name', ''))}</code>"
        if is_new_repo
        else f"<b>{ego_font('Target')}:</b> <code>{esc(sess['repo'])}</code> (<code>{esc(sess['branch'])}</code>)"
    )
    warn_block = ""
    if q_warnings:
        warn_block = "\n\n" + "\n".join(q_warnings[:5])
        if len(q_warnings) > 5:
            warn_block += f"\n<i>...and {len(q_warnings) - 5} more warning(s)</i>"

    kb_btns = [[btn(f"✓ {ego_font(done_lbl)}", callback_data="upload_done", style="success")]]
    if not is_new_repo and (is_zip_drop or total_p > 1):
        kb_btns.append([btn(f"⚡ {ego_font('Full Mirror Replace')}", callback_data="upload_mirror_ask", style="primary")])
    if not is_new_repo:
        kb_btns.append([btn(f"✦ {ego_font('Ai Commit & Upload')}", callback_data="upload_ai_done", style="primary")])
    if not is_new_repo:
        kb_btns.append([btn(f"⇄ {ego_font('Switch Repo')}", callback_data="qpick_menu"), btn(f"✕ {ego_font('Cancel')}", callback_data="upload_cancel", style="danger")])
    else:
        kb_btns.append([btn(f"✕ {ego_font('Cancel')}", callback_data="upload_cancel", style="danger")])
    kb = InlineKeyboardMarkup(kb_btns)
    head_icon = "⚠️" if q_warnings else "↑"
    hint_line = (
        "<b>Smart Sync</b> updates/adds only • <b>Full Mirror</b> replaces entire repo cleanly."
        if (not is_new_repo and (is_zip_drop or total_p > 1))
        else "Send more files or tap <b>Confirm</b>."
    )
    await update.effective_message.reply_text(
        f"<b>{head_icon} {ego_font('Upload Queue')}</b>  •  <code>+{added} • {total_p} pending</code>{stripped_note}\n\n"
        f"<blockquote>{target_lbl}{sync_block}\n{preview}{warn_block}</blockquote>\n"
        f"{hint_line}",
        parse_mode=ParseMode.HTML,
        reply_markup=kb,
    )


# ---------------------------------------------------------------------------
# Health Check Server & Main
# ---------------------------------------------------------------------------
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"EGO-GITBOT v7.3 Smart Mirror Online")

    def log_message(self, format, *args):
        return


async def _post_init(application: Application):
    try:
        await application.bot.set_my_commands([
            BotCommand("start", "Open home menu"),
            BotCommand("repos", "Browse repositories"),
            BotCommand("search", "Search repositories"),
            BotCommand("upload", "Upload files or ZIP"),
            BotCommand("ai", "AI Studio & code helper"),
            BotCommand("status", "Account & API status"),
            BotCommand("login", "Connect GitHub token"),
            BotCommand("logout", "Disconnect token"),
            BotCommand("cancel", "Cancel current action"),
        ])
        if OWNER_ID:
            from telegram import BotCommandScopeChat
            try:
                # Clear any cached owner-scoped Menu commands so admin commands stay 100% hidden from Menu
                await application.bot.delete_my_commands(scope=BotCommandScopeChat(chat_id=OWNER_ID))
            except Exception:
                pass
    except Exception as exc:
        log.warning("Could not set bot commands: %s", exc)
    if OWNER_ID and GITHUB_TOKEN:
        try:
            with sqlite3.connect(DB_PATH) as conn:
                exists = conn.execute("SELECT 1 FROM users WHERE user_id=?", (OWNER_ID,)).fetchone()
            if not exists:
                st_u, udata = await gh_req(GITHUB_TOKEN, "GET", "/user")
                login = udata.get("login") if (st_u == 200 and isinstance(udata, dict) and udata.get("login")) else GITHUB_USERNAME
                save_user_token(OWNER_ID, login, GITHUB_TOKEN)
                set_user_lang(OWNER_ID, DEFAULT_LANG if DEFAULT_LANG in LANGS else "en")
                log.info("Auto-connected OWNER_ID=%s as @%s from GITHUB_TOKEN env", OWNER_ID, login)
        except Exception as exc:
            log.warning("Owner GITHUB_TOKEN auto-connect skipped: %s", exc)
    await log_bot_started(application.bot)


def main():
    init_db()
    threading.Thread(
        target=lambda: HTTPServer(("0.0.0.0", PORT), HealthHandler).serve_forever(),
        daemon=True,
    ).start()

    app = Application.builder().token(BOT_TOKEN).post_init(_post_init).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("owner", cmd_owner))
    app.add_handler(CommandHandler("users", cmd_users))
    app.add_handler(CommandHandler("ban", cmd_ban))
    app.add_handler(CommandHandler("unban", cmd_unban))
    app.add_handler(CommandHandler("maint", cmd_maint))
    app.add_handler(CommandHandler("backup", cmd_backup))
    app.add_handler(CommandHandler("broadcast", cmd_broadcast))
    app.add_handler(CommandHandler("setlogger", cmd_setlogger))
    app.add_handler(CommandHandler("login", cmd_login))
    app.add_handler(CommandHandler("logout", cmd_logout))
    app.add_handler(CommandHandler("repos", cmd_repos))
    app.add_handler(CommandHandler("search", cmd_search))
    app.add_handler(CommandHandler("upload", cmd_upload))
    app.add_handler(CommandHandler("ai", cmd_ai))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO | filters.ANIMATION, on_media))
    app.add_handler(MessageHandler(filters.Document.ALL, on_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))

    log.info("EGO-GITBOT v7.3 (Smart Mirror Edition) started! OWNER_ID=%s LOGGER_ID=%s PORT=%s", OWNER_ID, get_logger_id(), PORT)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
