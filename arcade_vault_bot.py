#!/usr/bin/env python3
"""
Arcade Vault Pro v3 — 16-Game Animated Arcade, Wealth Rank System, Referral Engine,
Custom/Max Bet Selector, Anti-Loophole Economy, Keyless AI Assistant,
Broadcast Engine & Full-Permission Chat/Channel Management Bot.
Compatible with python-telegram-bot v21+ (async ApplicationBuilder) and SQLite3.
"""

from __future__ import annotations

import asyncio
import html
import json
import logging
import io
import os
import random
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from contextlib import contextmanager
from typing import Any, Dict, Generator, List, Optional, Tuple

from telegram import (
    BotCommand,
    ChatMemberAdministrator,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    Update,
)
from telegram.constants import ChatMemberStatus, ChatType, ParseMode
from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ==============================================================================
# CONFIGURATION
# ==============================================================================

BOT_TOKEN: str = os.getenv(
    "BOT_TOKEN", "9137463407:AAFSWsjPt5sSLAoiZxdGM4cX9xDpLGPE37Y"
)
OWNER_CHAT_ID: int = int(os.getenv("OWNER_CHAT_ID", "8262734720"))
FREE_AI_API_KEY: str = os.getenv("FREE_AI_API_KEY", "").strip()
DB_PATH: str = os.getenv("ARCADE_DB_PATH", "arcade_vault.db")

STARTING_COINS: int = 500
DAILY_BONUS_COINS: int = 300
WEEKLY_BONUS_COINS: int = 1500
REFERRER_REWARD: int = 500
REFERRED_BONUS: int = 250
DAILY_COOLDOWN_SECONDS: int = 86400
WEEKLY_COOLDOWN_SECONDS: int = 604800
WORK_COOLDOWN_SECONDS: int = 3600
DEFAULT_WAGER: int = 50
MIN_WAGER: int = 10

logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("ArcadeVaultPro")

# Per-user async lock to prevent rapid double-tap / race-condition exploits
USER_LOCKS: Dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

# Group Multiplayer Live Session Registries (keyed by chat_id)
AVIATOR_SESSIONS: Dict[int, Dict[str, Any]] = {}
POT_SESSIONS: Dict[int, Dict[str, Any]] = {}
GDICE_SESSIONS: Dict[int, Dict[str, Any]] = {}
RACE_SESSIONS: Dict[int, Dict[str, Any]] = {}
CHAT_LOCKS: Dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
CARTOON_BET_ROOMS: Dict[str, Dict[str, Any]] = {}
PENDING_CUSTOM_BET: Dict[int, Dict[str, Any]] = {}

CARTOON_ITEMS: List[Dict[str, Any]] = [
    # Vehicles
    {"id": "car", "emoji": "🏎️", "name": "Turbo Sports Car", "bonus_pct": 10, "img": "assets/cartoon_items/car.jpg", "prompt": "glossy red racing sports car with neon rims"},
    {"id": "bike", "emoji": "🏍️", "name": "Neon Superbike", "bonus_pct": 10, "img": "assets/cartoon_items/bike.jpg", "prompt": "neon blue and orange racing superbike motorcycle"},
    {"id": "jet", "emoji": "✈️", "name": "Golden Private Jet", "bonus_pct": 15, "img": "assets/cartoon_items/jet.jpg", "prompt": "sleek white and gold luxury private jet airplane"},
    {"id": "heli", "emoji": "🚁", "name": "Cyber Helicopter", "bonus_pct": 14, "img": "assets/cartoon_items/jet.jpg", "prompt": "futuristic neon red and gold luxury helicopter"},
    {"id": "yacht", "emoji": "🛥️", "name": "Mega Luxury Yacht", "bonus_pct": 18, "img": "assets/cartoon_items/house.jpg", "prompt": "giant luxury mega yacht on sparkling blue ocean"},
    {"id": "monster", "emoji": "🚜", "name": "Monster Truck", "bonus_pct": 12, "img": "assets/cartoon_items/car.jpg", "prompt": "giant fiery orange monster truck with huge tires"},
    {"id": "rocket", "emoji": "🚀", "name": "Space Rocket", "bonus_pct": 16, "img": "assets/cartoon_items/jet.jpg", "prompt": "shiny red and silver cartoon space rocket blasting off"},
    {"id": "ufo", "emoji": "🛸", "name": "Alien UFO Saucer", "bonus_pct": 20, "img": "assets/cartoon_items/jet.jpg", "prompt": "glowing neon green and purple cartoon alien UFO spaceship"},
    {"id": "train", "emoji": "🚂", "name": "Golden Express Train", "bonus_pct": 14, "img": "assets/cartoon_items/car.jpg", "prompt": "royal golden steam express locomotive train"},
    {"id": "hover", "emoji": "🛹", "name": "Cyber Hoverboard", "bonus_pct": 12, "img": "assets/cartoon_items/bike.jpg", "prompt": "glowing neon cyberpunk hoverboard floating with sparks"},
    # Real Estate & Luxury
    {"id": "house", "emoji": "🏠", "name": "Luxury Dream Villa", "bonus_pct": 15, "img": "assets/cartoon_items/house.jpg", "prompt": "cozy luxury dream villa mansion with swimming pool and palm trees"},
    {"id": "castle", "emoji": "🏰", "name": "Royal Diamond Castle", "bonus_pct": 22, "img": "assets/cartoon_items/house.jpg", "prompt": "majestic royal fairy tale golden castle with crystal towers"},
    {"id": "island", "emoji": "🏝️", "name": "Private Tropical Island", "bonus_pct": 20, "img": "assets/cartoon_items/house.jpg", "prompt": "private tropical paradise island with villa and treasure chest"},
    {"id": "watch", "emoji": "⌚", "name": "Diamond Gold Watch", "bonus_pct": 12, "img": "assets/cartoon_items/watch.jpg", "prompt": "luxury golden wristwatch studded with sparkling diamonds"},
    {"id": "crown", "emoji": "👑", "name": "Royal Ruby Crown", "bonus_pct": 20, "img": "assets/cartoon_items/crown.jpg", "prompt": "royal gold crown studded with red rubies and blue diamonds"},
    {"id": "ring", "emoji": "💍", "name": "Giant Diamond Ring", "bonus_pct": 18, "img": "assets/cartoon_items/crown.jpg", "prompt": "huge sparkling blue diamond gold ring in velvet box"},
    {"id": "briefcase", "emoji": "💼", "name": "Golden Cash Briefcase", "bonus_pct": 15, "img": "assets/cartoon_items/watch.jpg", "prompt": "open golden briefcase overflowing with cash and gold bars"},
    {"id": "gem", "emoji": "💎", "name": "Neon Crystal Gem", "bonus_pct": 18, "img": "assets/cartoon_items/crown.jpg", "prompt": "giant glowing cyan and magenta magical diamond crystal"},
    {"id": "trophy", "emoji": "🏆", "name": "World Champion Trophy", "bonus_pct": 16, "img": "assets/cartoon_items/crown.jpg", "prompt": "giant shining golden world champion trophy cup with stars"},
    # Tech & Gaming
    {"id": "phone", "emoji": "📱", "name": "Golden Smartphone", "bonus_pct": 10, "img": "assets/cartoon_items/watch.jpg", "prompt": "luxury 24k gold smartphone with holographic screen"},
    {"id": "console", "emoji": "🎮", "name": "Neon Gaming Console", "bonus_pct": 12, "img": "assets/cartoon_items/watch.jpg", "prompt": "futuristic RGB neon gaming controller and console"},
    {"id": "pc", "emoji": "💻", "name": "Cyber Gaming PC", "bonus_pct": 14, "img": "assets/cartoon_items/watch.jpg", "prompt": "glowing RGB cyber gaming PC setup with neon monitors"},
    {"id": "robot", "emoji": "🤖", "name": "Battle Mecha Robot", "bonus_pct": 16, "img": "assets/cartoon_items/bike.jpg", "prompt": "cool cute armored red and gold battle mecha robot"},
    {"id": "headphones", "emoji": "🎧", "name": "Gold DJ Headphones", "bonus_pct": 10, "img": "assets/cartoon_items/watch.jpg", "prompt": "glossy gold and neon cyan DJ headphones with music notes"},
    {"id": "vr", "emoji": "🕶️", "name": "Cyber VR Headset", "bonus_pct": 12, "img": "assets/cartoon_items/bike.jpg", "prompt": "futuristic glowing purple and gold VR headset visor"},
    # Pets & Fantasy
    {"id": "lion", "emoji": "🦁", "name": "Golden Lion Cub", "bonus_pct": 15, "img": "assets/cartoon_items/crown.jpg", "prompt": "cute royal golden lion cub wearing a tiny crown"},
    {"id": "dragon", "emoji": "🐉", "name": "Mini Fire Dragon", "bonus_pct": 22, "img": "assets/cartoon_items/crown.jpg", "prompt": "cute fiery red and gold baby dragon breathing sparkles"},
    {"id": "unicorn", "emoji": "🦄", "name": "Rainbow Unicorn", "bonus_pct": 18, "img": "assets/cartoon_items/crown.jpg", "prompt": "magical white cartoon unicorn with rainbow mane and golden horn"},
    {"id": "trex", "emoji": "🦖", "name": "Cartoon T-Rex", "bonus_pct": 15, "img": "assets/cartoon_items/car.jpg", "prompt": "cool green cartoon T-Rex dinosaur wearing sunglasses"},
    {"id": "panda", "emoji": "🐼", "name": "Kung Fu Panda", "bonus_pct": 14, "img": "assets/cartoon_items/house.jpg", "prompt": "cute martial arts panda wearing red headband with gold coins"},
    {"id": "eagle", "emoji": "🦅", "name": "Golden Falcon", "bonus_pct": 16, "img": "assets/cartoon_items/jet.jpg", "prompt": "majestic golden armored falcon eagle with glowing wings"},
    # Fun, Food & Wildcards
    {"id": "pizza", "emoji": "🍕", "name": "Giant Golden Pizza", "bonus_pct": 10, "img": "assets/cartoon_items/house.jpg", "prompt": "delicious giant cheesy pepperoni cartoon pizza slice glowing"},
    {"id": "burger", "emoji": "🍔", "name": "Mega King Burger", "bonus_pct": 10, "img": "assets/cartoon_items/house.jpg", "prompt": "towering deluxe cartoon cheeseburger with a tiny gold crown"},
    {"id": "cake", "emoji": "🎂", "name": "Royal Party Cake", "bonus_pct": 12, "img": "assets/cartoon_items/crown.jpg", "prompt": "colorful 3 tier royal celebration cake with sparkling candles"},
    {"id": "guitar", "emoji": "🎸", "name": "Electric Rock Guitar", "bonus_pct": 14, "img": "assets/cartoon_items/bike.jpg", "prompt": "flaming neon red and gold electric rock guitar with lightning"},
    {"id": "football", "emoji": "⚽", "name": "Golden World Ball", "bonus_pct": 15, "img": "assets/cartoon_items/car.jpg", "prompt": "glowing golden soccer football on fire inside neon stadium"},
]


def _fetch_ai_cartoon_image_bytes(item_prompt: str) -> Optional[bytes]:
    """Generate a brand-new unique 2D cartoon illustration via free keyless Pollinations Image API."""
    full_prompt = (
        f"vibrant 2d cartoon style {item_prompt}, playful mobile game icon art, "
        f"bold clean outlines, glowing arcade spotlight background, gold coins sparkling around, centered, no text"
    )
    seed = random.randint(1, 999999)
    url = (
        "https://image.pollinations.ai/prompt/"
        + urllib.parse.quote(full_prompt)
        + f"?width=768&height=576&nologo=true&seed={seed}"
    )
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; ArcadeVaultBot/6.0)"},
        )
        with urllib.request.urlopen(req, timeout=14) as resp:
            data = resp.read()
            if data and len(data) > 5000 and (data.startswith(b"\xff\xd8") or data.startswith(b"\x89PNG")):
                return data
    except Exception as exc:
        logger.debug("AI cartoon image API fallback triggered: %s", exc)
    return None



# ==============================================================================
# WEALTH RANK SYSTEM (AUTOMATIC TITLE BASED ON COINS)
# ==============================================================================

RANK_TIERS: List[Tuple[int, str]] = [
    (0, "🪙 Rookie"),
    (500, "🥉 Hustler"),
    (2_000, "🥈 High Roller"),
    (5_000, "🥇 Tycoon"),
    (15_000, "💎 VIP Whale"),
    (50_000, "👑 Centurion"),
    (200_000, "🏦 Multi-Lakhpati"),
    (1_000_000, "💰 Millionaire"),
    (10_000_000, "🚀 Multi-Millionaire"),
    (100_000_000, "🌌 Billionaire"),
    (1_000_000_000, "👑⚡ Trillionaire Emperor"),
]


def get_rank_info(coins: int) -> Tuple[str, Optional[str], Optional[int]]:
    """Return (current_rank_title, next_rank_title, coins_needed_for_next)."""
    current_title = RANK_TIERS[0][1]
    next_title: Optional[str] = None
    next_threshold: Optional[int] = None
    for idx, (threshold, title) in enumerate(RANK_TIERS):
        if coins >= threshold:
            current_title = title
            if idx + 1 < len(RANK_TIERS):
                next_threshold, next_title = RANK_TIERS[idx + 1]
            else:
                next_threshold, next_title = None, None
        else:
            break
    needed = max(0, next_threshold - coins) if next_threshold is not None else None
    return current_title, next_title, needed


# ==============================================================================
# TYPOGRAPHY & ANIMATION ENGINE
# ==============================================================================

class TypographyEngine:
    """Stylized Unicode alphabets, animated progress bars, dividers & frames."""

    _SCRIPT_LOWER = "𝒶𝒷𝒸𝒹𝑒𝒻𝑔𝒽𝒾𝒿𝓀𝓁𝓂𝓃𝑜𝓅𝓆𝓇𝓈𝓉𝓊𝓋𝓌𝓍𝓎𝓏"
    _SCRIPT_UPPER = "𝒜𝐵𝒞𝒟𝐸𝐹𝒢𝐻𝐼𝒥𝒦𝐿𝑀𝒩𝒪𝒫𝒬𝑅𝒮𝒯𝒰𝒱𝒲𝒳𝒴𝒵"
    _DOUBLE_LOWER = "𝕒𝕓𝕔𝕕𝕖𝕗𝕘𝕙𝕚𝕛𝕜𝕝𝕞𝕟𝕠𝕡𝕢𝕣𝕤𝕥𝕦𝕧𝕨𝕩𝕪𝕫"
    _DOUBLE_UPPER = "𝔸𝔹ℂ𝔻𝔼𝔽𝔾ℍ𝕀𝕁𝕂𝕃𝕄ℕ𝕆ℙℚℝ𝕊𝕋𝕌𝕍𝕎𝕏𝕐ℤ"
    _DOUBLE_DIGITS = "𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡"
    _MONO_LOWER = "𝚊𝚋𝚌𝚍𝚎𝚏𝚐𝚑𝚒𝚓𝚔𝚕𝚖𝚗𝚘𝚙𝚚𝚛𝚜𝚝𝚞𝚟𝚠𝚡𝚢𝚣"
    _MONO_UPPER = "𝙰𝙱𝙲𝙳𝙴𝙵𝙶𝙷𝙸𝙹𝙺𝙻𝙼𝙽𝙾𝙿𝚀𝚁𝚂𝚃𝚄𝚅𝚆𝚇𝚈𝚉"
    _MONO_DIGITS = "𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿"
    _CIRCLED_LOWER = "ⓐⓑⓒⓓⓔⓕⓖⓗⓘⓙⓚⓛⓜⓝⓞⓟⓠⓡⓢⓣⓤⓥⓦⓧⓨⓩ"
    _CIRCLED_UPPER = "ⒶⒷⒸⒹⒺⒻⒼⒽⒾⒿⓀⓁⓂⓃⓄⓅⓆⓇⓈⓉⓊⓋⓌⓍⓎⓏ"
    _BOXED_UPPER = "🄰🄱🄲🄳🄴🄵🄶🄷🄸🄹🄺🄻🄼🄽🄾🄿🅀🅁🅂🅃🅄🅅🅆🅇🅈🅉"

    @classmethod
    def stylize(cls, text: str, mode: str = "double") -> str:
        out: List[str] = []
        for ch in text:
            if "a" <= ch <= "z":
                idx = ord(ch) - ord("a")
                mapping = {
                    "script": cls._SCRIPT_LOWER,
                    "double": cls._DOUBLE_LOWER,
                    "mono": cls._MONO_LOWER,
                    "circled": cls._CIRCLED_LOWER,
                    "boxed": cls._BOXED_UPPER,
                }
                out.append(mapping[mode][idx] if mode in mapping else ch)
            elif "A" <= ch <= "Z":
                idx = ord(ch) - ord("A")
                mapping = {
                    "script": cls._SCRIPT_UPPER,
                    "double": cls._DOUBLE_UPPER,
                    "mono": cls._MONO_UPPER,
                    "circled": cls._CIRCLED_UPPER,
                    "boxed": cls._BOXED_UPPER,
                }
                out.append(mapping[mode][idx] if mode in mapping else ch)
            elif "0" <= ch <= "9":
                idx = ord(ch) - ord("0")
                if mode == "double":
                    out.append(cls._DOUBLE_DIGITS[idx])
                elif mode == "mono":
                    out.append(cls._MONO_DIGITS[idx])
                else:
                    out.append(ch)
            else:
                out.append(ch)
        return "".join(out)

    @staticmethod
    def progress_bar(
        current: int,
        total: int,
        length: int = 12,
        filled: str = "▰",
        empty: str = "▱",
    ) -> str:
        if total <= 0:
            return empty * length
        ratio = max(0.0, min(1.0, current / total))
        fill_count = round(ratio * length)
        pct = int(ratio * 100)
        return f"{filled * fill_count}{empty * (length - fill_count)} {pct}%"

    @staticmethod
    def divider(style: str = "diamond") -> str:
        dividers = {
            "diamond": "◈━━━━━━━━━━━━━━◈━━━━━━━━━━━━━━◈",
            "pulse": "✦ ── ⋆⋅☆⋅⋆ ── ✦ ── ⋆⋅☆⋅⋆ ── ✦",
            "circuit": "╠══════════════════════════════╣",
            "spark": "✧･ﾟ: *✧･ﾟ:* ────── *:･ﾟ✧*:･ﾟ✧",
            "neon": "╔══════════════════════════════╗",
            "neon_end": "╚══════════════════════════════╝",
        }
        return dividers.get(style, dividers["diamond"])

    @classmethod
    def header(cls, title: str, icon: str = "⚡", mode: str = "double") -> str:
        styled = cls.stylize(title, mode=mode)
        return f"{icon} <b>{html.escape(styled)}</b> {icon}\n{cls.divider('diamond')}"

    @classmethod
    def boot_frames(cls, bot_name: str) -> List[str]:
        safe_name = html.escape(bot_name)
        title = cls.stylize("ARCADE VAULT PRO", "double")
        return [
            (
                f"⚡ <b>{title}</b>\n"
                f"{cls.divider('neon')}\n"
                f"🛰 <code>[1/4] Booting Async Engine...</code>\n"
                f"{cls.progress_bar(2, 10, 12, '█', '░')}\n"
                f"{cls.divider('neon_end')}"
            ),
            (
                f"🪙 <b>{title}</b>\n"
                f"{cls.divider('neon')}\n"
                f"🏦 <code>[2/4] Syncing Ranks, Referrals &amp; Shop...</code>\n"
                f"{cls.progress_bar(5, 10, 12, '▰', '▱')}\n"
                f"{cls.divider('neon_end')}"
            ),
            (
                f"🎮 <b>{title}</b>\n"
                f"{cls.divider('neon')}\n"
                f"🕹 <code>[3/4] Loading 16 Animated Games...</code>\n"
                f"{cls.progress_bar(8, 10, 12, '◆', '◇')}\n"
                f"{cls.divider('neon_end')}"
            ),
            (
                f"🚀 <b>{title}</b>\n"
                f"{cls.divider('neon')}\n"
                f"🤖 <code>[4/4] {safe_name} AI Core Ready!</code>\n"
                f"{cls.progress_bar(10, 10, 12, '●', '○')}\n"
                f"{cls.divider('neon_end')}"
            ),
        ]


# ==============================================================================
# SHOP ITEMS CATALOG
# ==============================================================================

SHOP_ITEMS: Dict[str, Dict[str, Any]] = {
    "vip_badge": {
        "name": "👑 VIP Crown Badge",
        "price": 1000,
        "desc": "Displays a VIP Crown on your profile & wallet",
    },
    "lucky_charm": {
        "name": "🍀 Lucky Charm",
        "price": 750,
        "desc": "Collector charm for elite arcade players",
    },
    "shield": {
        "name": "🛡️ Vault Shield",
        "price": 600,
        "desc": "Protects your vault reputation",
    },
    "cyber_trophy": {
        "name": "🏆 Cyber Trophy",
        "price": 2500,
        "desc": "Rare prestige trophy for top players",
    },
    "diamond_ring": {
        "name": "💍 Diamond Ring",
        "price": 25000,
        "desc": "Luxury collector flex badge",
    },
}


# ==============================================================================
# SQLITE PERSISTENCE LAYER
# ==============================================================================

class DatabaseManager:
    """Thread-safe SQLite manager with auto-migrations and anti-loophole helpers."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_db()

    @contextmanager
    def _conn(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._conn() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT DEFAULT '',
                    full_name TEXT DEFAULT '',
                    coins INTEGER DEFAULT 500,
                    wins INTEGER DEFAULT 0,
                    losses INTEGER DEFAULT 0,
                    streak INTEGER DEFAULT 0,
                    banned INTEGER DEFAULT 0,
                    last_daily INTEGER DEFAULT 0,
                    last_weekly INTEGER DEFAULT 0,
                    last_work INTEGER DEFAULT 0,
                    inventory_json TEXT DEFAULT '[]',
                    default_bet TEXT DEFAULT '50',
                    referred_by INTEGER DEFAULT 0,
                    referrals INTEGER DEFAULT 0,
                    updated_at INTEGER DEFAULT 0
                )
                """
            )
            cols = {
                r["name"]
                for r in cur.execute("PRAGMA table_info(users)").fetchall()
            }
            migrations = [
                ("last_weekly", "INTEGER DEFAULT 0"),
                ("last_work", "INTEGER DEFAULT 0"),
                ("inventory_json", "TEXT DEFAULT '[]'"),
                ("default_bet", "TEXT DEFAULT '50'"),
                ("referred_by", "INTEGER DEFAULT 0"),
                ("referrals", "INTEGER DEFAULT 0"),
            ]
            for col_name, col_def in migrations:
                if col_name not in cols:
                    cur.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS known_chats (
                    chat_id INTEGER PRIMARY KEY,
                    chat_type TEXT NOT NULL,
                    title TEXT DEFAULT '',
                    username TEXT DEFAULT '',
                    last_seen INTEGER DEFAULT 0
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_scores (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    coins INTEGER DEFAULT 0,
                    wins INTEGER DEFAULT 0,
                    losses INTEGER DEFAULT 0,
                    PRIMARY KEY (chat_id, user_id)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS active_games (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    game_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at INTEGER NOT NULL,
                    PRIMARY KEY (chat_id, user_id)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS custom_cmds (
                    cmd_name TEXT PRIMARY KEY,
                    response_text TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS allowed_operators (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT DEFAULT '',
                    added_by INTEGER NOT NULL,
                    added_at INTEGER NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS bot_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS group_autoquiz (
                    chat_id INTEGER PRIMARY KEY,
                    enabled INTEGER DEFAULT 1,
                    interval_mins INTEGER DEFAULT 30,
                    last_sent INTEGER DEFAULT 0
                )
                """
            )
            defaults = {
                "allow_operator_broadcast": "0",
                "broadcast_owner_msg": "",
                "broadcast_msg_position": "footer",
            }
            for k, v in defaults.items():
                cur.execute(
                    "INSERT OR IGNORE INTO bot_settings (key, value) VALUES (?, ?)",
                    (k, v),
                )

    # --- Settings ---

    def get_setting(self, key: str, default: str = "") -> str:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT value FROM bot_settings WHERE key = ?", (key,)
            ).fetchone()
            return str(row["value"]) if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO bot_settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    def can_operators_broadcast(self) -> bool:
        return self.get_setting("allow_operator_broadcast", "0") == "1"

    def set_group_autoquiz(self, chat_id: int, enabled: bool, interval_mins: int = 30) -> None:
        mins = max(5, min(interval_mins, 720))
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO group_autoquiz (chat_id, enabled, interval_mins, last_sent)
                VALUES (?, ?, ?, 0)
                ON CONFLICT(chat_id) DO UPDATE SET
                    enabled = excluded.enabled,
                    interval_mins = excluded.interval_mins
                """,
                (chat_id, 1 if enabled else 0, mins),
            )

    def mark_autoquiz_sent(self, chat_id: int) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO group_autoquiz (chat_id, enabled, interval_mins, last_sent)
                VALUES (?, 1, 30, ?)
                ON CONFLICT(chat_id) DO UPDATE SET last_sent = excluded.last_sent
                """,
                (chat_id, now),
            )

    def get_due_autoquiz_chats(self) -> List[int]:
        now = int(time.time())
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT kc.chat_id,
                       COALESCE(ga.enabled, 1) AS enabled,
                       COALESCE(ga.interval_mins, 30) AS interval_mins,
                       COALESCE(ga.last_sent, 0) AS last_sent
                FROM known_chats kc
                LEFT JOIN group_autoquiz ga ON kc.chat_id = ga.chat_id
                WHERE kc.chat_type IN ('group', 'supergroup')
                """
            ).fetchall()
            due: List[int] = []
            for r in rows:
                if int(r["enabled"]) == 1 and (now - int(r["last_sent"])) >= int(r["interval_mins"]) * 60:
                    due.append(int(r["chat_id"]))
            return due

    # --- Users, Bet Settings & Referrals ---

    def upsert_user(
        self,
        user_id: int,
        username: Optional[str],
        full_name: str,
    ) -> Tuple[sqlite3.Row, bool]:
        """Insert or update user. Returns (row, is_newly_created)."""
        now = int(time.time())
        clean_uname = (username or "").lstrip("@").lower()
        is_new = False
        with self._conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = cur.fetchone()
            if row is None:
                is_new = True
                cur.execute(
                    """
                    INSERT INTO users (
                        user_id, username, full_name, coins, wins, losses,
                        streak, banned, last_daily, last_weekly, last_work,
                        inventory_json, default_bet, referred_by, referrals, updated_at
                    ) VALUES (?, ?, ?, ?, 0, 0, 0, 0, 0, 0, 0, '[]', ?, 0, 0, ?)
                    """,
                    (user_id, clean_uname, full_name, STARTING_COINS, str(DEFAULT_WAGER), now),
                )
            else:
                cur.execute(
                    """
                    UPDATE users
                    SET username = ?, full_name = ?, updated_at = ?
                    WHERE user_id = ?
                    """,
                    (clean_uname, full_name, now, user_id),
                )
            cur.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            return cur.fetchone(), is_new

    def apply_referral(self, new_user_id: int, referrer_id: int) -> bool:
        """Atomically credit referrer & new user once (blocks self-ref & duplicates)."""
        if new_user_id == referrer_id or referrer_id <= 0:
            return False
        now = int(time.time())
        with self._conn() as conn:
            cur = conn.cursor()
            new_u = cur.execute(
                "SELECT referred_by FROM users WHERE user_id = ?", (new_user_id,)
            ).fetchone()
            ref_u = cur.execute(
                "SELECT user_id FROM users WHERE user_id = ?", (referrer_id,)
            ).fetchone()
            if new_u is None or ref_u is None:
                return False
            if int(new_u["referred_by"] or 0) != 0:
                return False

            cur.execute(
                """
                UPDATE users
                SET referred_by = ?, coins = coins + ?, updated_at = ?
                WHERE user_id = ?
                """,
                (referrer_id, REFERRED_BONUS, now, new_user_id),
            )
            cur.execute(
                """
                UPDATE users
                SET referrals = referrals + 1, coins = coins + ?, updated_at = ?
                WHERE user_id = ?
                """,
                (REFERRER_REWARD, now, referrer_id),
            )
            return True

    def get_user(self, user_id: int) -> Optional[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()

    def find_user_by_username(self, username: str) -> Optional[sqlite3.Row]:
        clean = username.lstrip("@").lower()
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM users WHERE LOWER(username) = ? LIMIT 1", (clean,)
            ).fetchone()

    def set_user_bet(self, user_id: int, bet_spec: str) -> None:
        """Save user's preferred bet ('50', '500', 'half', or 'max')."""
        with self._conn() as conn:
            conn.execute(
                "UPDATE users SET default_bet = ?, updated_at = ? WHERE user_id = ?",
                (bet_spec.lower(), int(time.time()), user_id),
            )

    def get_effective_wager(
        self, user_id: int, override_token: Optional[str] = None
    ) -> Tuple[int, int, str]:
        """Return (resolved_wager, current_balance, bet_label)."""
        row = self.get_user(user_id)
        bal = int(row["coins"]) if row else STARTING_COINS
        spec = (
            override_token.strip().lower()
            if override_token
            else str((row["default_bet"] if row and row["default_bet"] else DEFAULT_WAGER)).lower()
        )
        if spec in ("max", "all", "allin"):
            return max(MIN_WAGER, bal), bal, "MAX"
        if spec == "half":
            return max(MIN_WAGER, bal // 2), bal, "HALF"
        if spec.isdigit():
            val = max(MIN_WAGER, int(spec))
            return val, bal, f"{val:,}"
        return DEFAULT_WAGER, bal, str(DEFAULT_WAGER)

    def is_banned(self, user_id: int) -> bool:
        if user_id == OWNER_CHAT_ID:
            return False
        row = self.get_user(user_id)
        return bool(row and row["banned"])

    def set_banned(self, user_id: int, banned: bool) -> bool:
        now = int(time.time())
        with self._conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
            if cur.fetchone() is None:
                cur.execute(
                    "INSERT INTO users (user_id, coins, banned, updated_at) VALUES (?, ?, ?, ?)",
                    (user_id, STARTING_COINS, 1 if banned else 0, now),
                )
            else:
                cur.execute(
                    "UPDATE users SET banned = ?, updated_at = ? WHERE user_id = ?",
                    (1 if banned else 0, now, user_id),
                )
            return True

    def adjust_coins(self, user_id: int, delta: int) -> int:
        now = int(time.time())
        with self._conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT coins FROM users WHERE user_id = ?", (user_id,))
            row = cur.fetchone()
            if row is None:
                new_bal = max(0, STARTING_COINS + delta)
                cur.execute(
                    "INSERT INTO users (user_id, coins, updated_at) VALUES (?, ?, ?)",
                    (user_id, new_bal, now),
                )
                return new_bal
            new_bal = max(0, int(row["coins"]) + delta)
            cur.execute(
                "UPDATE users SET coins = ?, updated_at = ? WHERE user_id = ?",
                (new_bal, now, user_id),
            )
            return new_bal

    def set_coins(self, user_id: int, amount: int) -> int:
        now = int(time.time())
        clamped = max(0, amount)
        with self._conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
            if cur.fetchone() is None:
                cur.execute(
                    "INSERT INTO users (user_id, coins, updated_at) VALUES (?, ?, ?)",
                    (user_id, clamped, now),
                )
            else:
                cur.execute(
                    "UPDATE users SET coins = ?, updated_at = ? WHERE user_id = ?",
                    (clamped, now, user_id),
                )
            return clamped

    def get_inventory(self, user_id: int) -> List[str]:
        row = self.get_user(user_id)
        if not row:
            return []
        try:
            return list(json.loads(row["inventory_json"] or "[]"))
        except Exception:
            return []

    def add_inventory_item(self, user_id: int, item_key: str) -> List[str]:
        inv = self.get_inventory(user_id)
        if item_key not in inv:
            inv.append(item_key)
        with self._conn() as conn:
            conn.execute(
                "UPDATE users SET inventory_json = ?, updated_at = ? WHERE user_id = ?",
                (json.dumps(inv), int(time.time()), user_id),
            )
        return inv

    def reset_user_stats(self, user_id: int) -> bool:
        now = int(time.time())
        with self._conn() as conn:
            cur = conn.execute(
                """
                UPDATE users
                SET coins = ?, wins = 0, losses = 0, streak = 0,
                    last_daily = 0, last_weekly = 0, last_work = 0,
                    inventory_json = '[]', default_bet = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (STARTING_COINS, str(DEFAULT_WAGER), now, user_id),
            )
            conn.execute("DELETE FROM chat_scores WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM active_games WHERE user_id = ?", (user_id,))
            return cur.rowcount > 0

    def record_game_result(
        self,
        chat_id: int,
        user_id: int,
        wallet_delta: int,
        won: Optional[bool],
        net_score_delta: Optional[int] = None,
    ) -> int:
        """
        Update user's wallet and per-chat leaderboard accurately.
        wallet_delta: coins added/subtracted now from user's wallet.
        net_score_delta: true net profit/loss for chat leaderboard (prevents stake-farming).
        """
        now = int(time.time())
        score_delta = wallet_delta if net_score_delta is None else net_score_delta
        with self._conn() as conn:
            cur = conn.cursor()
            row = cur.execute(
                "SELECT coins, wins, losses, streak FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if row is None:
                coins = max(0, STARTING_COINS + wallet_delta)
                wins = 1 if won is True else 0
                losses = 1 if won is False else 0
                streak = 1 if won is True else 0
                cur.execute(
                    """
                    INSERT INTO users (user_id, coins, wins, losses, streak, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, coins, wins, losses, streak, now),
                )
            else:
                coins = max(0, int(row["coins"]) + wallet_delta)
                wins = int(row["wins"]) + (1 if won is True else 0)
                losses = int(row["losses"]) + (1 if won is False else 0)
                if won is True:
                    streak = int(row["streak"]) + 1
                elif won is False:
                    streak = 0
                else:
                    streak = int(row["streak"])
                cur.execute(
                    """
                    UPDATE users
                    SET coins = ?, wins = ?, losses = ?, streak = ?, updated_at = ?
                    WHERE user_id = ?
                    """,
                    (coins, wins, losses, streak, now, user_id),
                )

            c_row = cur.execute(
                "SELECT coins, wins, losses FROM chat_scores WHERE chat_id = ? AND user_id = ?",
                (chat_id, user_id),
            ).fetchone()
            c_win = 1 if won is True else 0
            c_loss = 1 if won is False else 0
            if c_row is None:
                cur.execute(
                    """
                    INSERT INTO chat_scores (chat_id, user_id, coins, wins, losses)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (chat_id, user_id, max(0, score_delta), c_win, c_loss),
                )
            else:
                cur.execute(
                    """
                    UPDATE chat_scores
                    SET coins = MAX(0, coins + ?), wins = wins + ?, losses = losses + ?
                    WHERE chat_id = ? AND user_id = ?
                    """,
                    (score_delta, c_win, c_loss, chat_id, user_id),
                )
            return coins

    def claim_timed_reward(
        self,
        user_id: int,
        field: str,
        cooldown: int,
        reward: int,
    ) -> Tuple[bool, int, int]:
        now = int(time.time())
        with self._conn() as conn:
            cur = conn.cursor()
            row = cur.execute(
                f"SELECT coins, {field} FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()
            if row is None:
                new_bal = STARTING_COINS + reward
                cur.execute(
                    f"INSERT INTO users (user_id, coins, {field}, updated_at) VALUES (?, ?, ?, ?)",
                    (user_id, new_bal, now, now),
                )
                return True, new_bal, 0
            elapsed = now - int(row[field] or 0)
            if elapsed < cooldown:
                return False, int(row["coins"]), cooldown - elapsed
            new_bal = int(row["coins"]) + reward
            cur.execute(
                f"UPDATE users SET coins = ?, {field} = ?, updated_at = ? WHERE user_id = ?",
                (new_bal, now, now, user_id),
            )
            return True, new_bal, 0

    def get_global_top(self, limit: int = 10) -> List[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                """
                SELECT user_id, username, full_name, coins, wins, losses, streak
                FROM users
                WHERE banned = 0
                ORDER BY coins DESC, wins DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    def get_chat_top(self, chat_id: int, limit: int = 10) -> List[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                """
                SELECT cs.user_id, cs.coins AS chat_coins, cs.wins, cs.losses,
                       COALESCE(u.coins, 0) AS total_coins,
                       COALESCE(u.username, '') AS username,
                       COALESCE(u.full_name, 'Player') AS full_name
                FROM chat_scores cs
                LEFT JOIN users u ON cs.user_id = u.user_id
                WHERE cs.chat_id = ? AND COALESCE(u.banned, 0) = 0
                ORDER BY cs.coins DESC, cs.wins DESC
                LIMIT ?
                """,
                (chat_id, limit),
            ).fetchall()

    # --- Known Chats & Channels ---

    def upsert_chat(
        self,
        chat_id: int,
        chat_type: str,
        title: Optional[str],
        username: Optional[str],
    ) -> None:
        now = int(time.time())
        clean_uname = (username or "").lstrip("@").lower()
        clean_title = title or clean_uname or str(chat_id)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO known_chats (chat_id, chat_type, title, username, last_seen)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(chat_id) DO UPDATE SET
                    chat_type = excluded.chat_type,
                    title = excluded.title,
                    username = excluded.username,
                    last_seen = excluded.last_seen
                """,
                (chat_id, chat_type, clean_title, clean_uname, now),
            )

    def remove_chat(self, chat_id: int) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM known_chats WHERE chat_id = ?", (chat_id,))

    def get_chats(self, chat_types: Optional[List[str]] = None) -> List[sqlite3.Row]:
        with self._conn() as conn:
            if not chat_types:
                return conn.execute(
                    "SELECT * FROM known_chats ORDER BY last_seen DESC"
                ).fetchall()
            placeholders = ",".join("?" for _ in chat_types)
            return conn.execute(
                f"SELECT * FROM known_chats WHERE chat_type IN ({placeholders}) ORDER BY last_seen DESC",
                tuple(chat_types),
            ).fetchall()

    def get_broadcast_targets(self, mode: str = "all") -> List[int]:
        with self._conn() as conn:
            if mode == "groups_channels":
                rows = conn.execute(
                    """
                    SELECT DISTINCT chat_id AS target_id
                    FROM known_chats
                    WHERE chat_type IN ('group', 'supergroup', 'channel')
                    """
                ).fetchall()
            elif mode == "users":
                rows = conn.execute(
                    "SELECT DISTINCT user_id AS target_id FROM users WHERE banned = 0"
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT DISTINCT target_id FROM (
                        SELECT user_id AS target_id FROM users WHERE banned = 0
                        UNION
                        SELECT chat_id AS target_id FROM known_chats
                        WHERE chat_type IN ('group', 'supergroup', 'channel')
                    )
                    """
                ).fetchall()
            return [int(r["target_id"]) for r in rows]

    # --- Active Stateful Games ---

    def set_active_game(
        self,
        chat_id: int,
        user_id: int,
        game_type: str,
        payload: Dict[str, Any],
    ) -> None:
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO active_games (chat_id, user_id, game_type, payload_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(chat_id, user_id) DO UPDATE SET
                    game_type = excluded.game_type,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (chat_id, user_id, game_type, json.dumps(payload), now),
            )

    def get_active_game(
        self,
        chat_id: int,
        user_id: int,
    ) -> Optional[Tuple[str, Dict[str, Any]]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT game_type, payload_json FROM active_games WHERE chat_id = ? AND user_id = ?",
                (chat_id, user_id),
            ).fetchone()
            if row is None:
                return None
            return str(row["game_type"]), json.loads(row["payload_json"])

    def clear_active_game(self, chat_id: int, user_id: int) -> None:
        with self._conn() as conn:
            conn.execute(
                "DELETE FROM active_games WHERE chat_id = ? AND user_id = ?",
                (chat_id, user_id),
            )

    def flush_all_games(self) -> int:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM active_games")
            return cur.rowcount

    # --- Custom Commands ---

    def add_custom_cmd(self, cmd_name: str, response_text: str) -> None:
        now = int(time.time())
        clean = cmd_name.lstrip("/").lower()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO custom_cmds (cmd_name, response_text, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(cmd_name) DO UPDATE SET
                    response_text = excluded.response_text,
                    created_at = excluded.created_at
                """,
                (clean, response_text, now),
            )

    def delete_custom_cmd(self, cmd_name: str) -> bool:
        clean = cmd_name.lstrip("/").lower()
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM custom_cmds WHERE cmd_name = ?", (clean,))
            return cur.rowcount > 0

    def get_custom_cmd(self, cmd_name: str) -> Optional[str]:
        clean = cmd_name.lstrip("/").lower()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT response_text FROM custom_cmds WHERE cmd_name = ?", (clean,)
            ).fetchone()
            return str(row["response_text"]) if row else None

    def list_custom_cmds(self) -> List[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT cmd_name, response_text, created_at FROM custom_cmds ORDER BY cmd_name ASC"
            ).fetchall()

    # --- Allowed Operators ---

    def add_operator(self, user_id: int, username: str, added_by: int) -> None:
        now = int(time.time())
        clean_uname = username.lstrip("@").lower()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO allowed_operators (user_id, username, added_by, added_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    added_by = excluded.added_by,
                    added_at = excluded.added_at
                """,
                (user_id, clean_uname, added_by, now),
            )

    def remove_operator(self, user_id: int) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM allowed_operators WHERE user_id = ?", (user_id,)
            )
            return cur.rowcount > 0

    def is_operator(self, user_id: int) -> bool:
        if user_id == OWNER_CHAT_ID:
            return True
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM allowed_operators WHERE user_id = ?", (user_id,)
            ).fetchone()
            return row is not None

    def list_operators(self) -> List[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM allowed_operators ORDER BY added_at DESC"
            ).fetchall()

    # --- Telemetry ---

    def get_telemetry(self) -> Dict[str, int]:
        with self._conn() as conn:
            users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            banned_count = conn.execute(
                "SELECT COUNT(*) FROM users WHERE banned = 1"
            ).fetchone()[0]
            chats_count = conn.execute("SELECT COUNT(*) FROM known_chats").fetchone()[0]
            groups_count = conn.execute(
                "SELECT COUNT(*) FROM known_chats WHERE chat_type IN ('group', 'supergroup')"
            ).fetchone()[0]
            channels_count = conn.execute(
                "SELECT COUNT(*) FROM known_chats WHERE chat_type = 'channel'"
            ).fetchone()[0]
            total_coins = conn.execute(
                "SELECT COALESCE(SUM(coins), 0) FROM users"
            ).fetchone()[0]
            active_games = conn.execute(
                "SELECT COUNT(*) FROM active_games"
            ).fetchone()[0]
            operators = conn.execute(
                "SELECT COUNT(*) FROM allowed_operators"
            ).fetchone()[0]
            custom_cmds = conn.execute(
                "SELECT COUNT(*) FROM custom_cmds"
            ).fetchone()[0]
            return {
                "users": int(users_count),
                "banned": int(banned_count),
                "chats": int(chats_count),
                "groups": int(groups_count),
                "channels": int(channels_count),
                "coins": int(total_coins),
                "active_games": int(active_games),
                "operators": int(operators),
                "custom_cmds": int(custom_cmds),
            }


DB = DatabaseManager(DB_PATH)


# ==============================================================================
# MULTI-PROVIDER FREE AI ENGINE (NO API KEY REQUIRED)
# ==============================================================================

def _sync_gemini_request(prompt: str, api_key: str) -> Optional[str]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={urllib.parse.quote(api_key)}"
    )
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1024},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    candidates = data.get("candidates") or []
    if not candidates:
        return None
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(str(p.get("text", "")) for p in parts).strip()
    return text or None


def _sync_pollinations_post(prompt: str) -> Optional[str]:
    url = "https://text.pollinations.ai/openai"
    payload = json.dumps(
        {
            "model": "openai",
            "messages": [
                {"role": "system", "content": "You are a concise, helpful AI assistant inside a Telegram bot."},
                {"role": "user", "content": prompt},
            ],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "ArcadeVaultPro/3.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = resp.read().decode("utf-8", errors="replace").strip()
    try:
        parsed = json.loads(raw)
        choices = parsed.get("choices") or []
        if choices:
            content = choices[0].get("message", {}).get("content", "").strip()
            if content:
                return content
    except json.JSONDecodeError:
        if raw:
            return raw
    return None


def _sync_pollinations_get(prompt: str) -> str:
    encoded = urllib.parse.quote(prompt, safe="")
    url = f"https://text.pollinations.ai/{encoded}"
    req = urllib.request.Request(
        url, headers={"User-Agent": "ArcadeVaultPro/3.0"}, method="GET"
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        text = resp.read().decode("utf-8", errors="replace").strip()
    return text or "No response returned by AI endpoint."


async def query_ai_assistant(prompt: str) -> Tuple[str, str]:
    if FREE_AI_API_KEY:
        try:
            reply = await asyncio.to_thread(_sync_gemini_request, prompt, FREE_AI_API_KEY)
            if reply:
                return reply, "Gemini 2.5 Flash"
        except Exception as exc:
            logger.warning("Gemini API fallback triggered: %s", exc)

    try:
        reply = await asyncio.to_thread(_sync_pollinations_post, prompt)
        if reply:
            return reply, "Pollinations Free AI"
    except Exception as exc:
        logger.warning("Pollinations POST fallback triggered: %s", exc)

    try:
        reply = await asyncio.to_thread(_sync_pollinations_get, prompt)
        return reply, "Pollinations Direct AI"
    except Exception as exc:
        logger.error("All AI providers failed: %s", exc)
        return "AI servers are busy right now. Please try again in a few seconds.", "Offline"


# ==============================================================================
# HELPERS & SAFE MESSAGING
# ==============================================================================

async def safe_edit_text(
    message: Any,
    text: str,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
    parse_mode: str = ParseMode.HTML,
) -> None:
    if getattr(message, "photo", None):
        try:
            await message.reply_text(
                text=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode,
                disable_web_page_preview=True,
            )
        except TelegramError as exc:
            logger.debug("safe_edit_text photo fallback error: %s", exc)
        return
    try:
        await message.edit_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
            disable_web_page_preview=True,
        )
    except RetryAfter as exc:
        await asyncio.sleep(float(exc.retry_after) + 0.25)
        try:
            await message.edit_text(
                text=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode,
                disable_web_page_preview=True,
            )
        except TelegramError:
            pass
    except BadRequest as exc:
        low = str(exc).lower()
        if "there is no text in the message" in low:
            try:
                await message.reply_text(
                    text=text,
                    reply_markup=reply_markup,
                    parse_mode=parse_mode,
                    disable_web_page_preview=True,
                )
            except TelegramError:
                pass
        elif "message is not modified" not in low:
            logger.debug("safe_edit_text BadRequest: %s", exc)
    except TelegramError as exc:
        logger.debug("safe_edit_text error: %s", exc)


async def safe_edit_caption(
    bot: Any,
    chat_id: int,
    message_id: int,
    caption: str,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
    parse_mode: str = ParseMode.HTML,
) -> None:
    try:
        await bot.edit_message_caption(
            chat_id=chat_id,
            message_id=message_id,
            caption=caption,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
        )
    except BadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            try:
                await bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=message_id,
                    text=caption,
                    reply_markup=reply_markup,
                    parse_mode=parse_mode,
                )
            except TelegramError:
                pass
    except TelegramError:
        pass


def format_duration(seconds: int) -> str:
    days, rem = divmod(max(0, seconds), 86400)
    hrs, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hrs:02d}h {mins:02d}m"
    return f"{hrs:02d}h {mins:02d}m {secs:02d}s"


def display_name(row: sqlite3.Row) -> str:
    if row["username"]:
        return f"@{row['username']}"
    return row["full_name"] or f"User {row['user_id']}"


def is_owner(user_id: Optional[int]) -> bool:
    return user_id is not None and user_id == OWNER_CHAT_ID


def is_authorized_operator(user_id: Optional[int]) -> bool:
    return user_id is not None and DB.is_operator(user_id)


async def resolve_target_user(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    arg_index: int = 0,
) -> Tuple[Optional[int], str]:
    """Resolve target user from 'me', reply_to_message, numeric ID, or @username."""
    msg = update.effective_message
    caller = update.effective_user
    if context.args and len(context.args) > arg_index:
        raw = context.args[arg_index].strip()
        if raw.lower() in ("me", "self") and caller:
            return caller.id, (caller.username or "")
        if raw.lstrip("-").isdigit():
            uid = int(raw)
            row = DB.get_user(uid)
            return uid, (row["username"] if row else "")
        clean = raw.lstrip("@").lower()
        row = DB.find_user_by_username(clean)
        if row:
            return int(row["user_id"]), str(row["username"])
        try:
            chat = await context.bot.get_chat(f"@{clean}")
            return int(chat.id), (chat.username or clean)
        except TelegramError:
            return None, clean

    if msg and msg.reply_to_message and msg.reply_to_message.from_user:
        target = msg.reply_to_message.from_user
        DB.upsert_user(target.id, target.username, target.full_name)
        return target.id, (target.username or "")

    return None, ""


def post_game_keyboard(game_key: str) -> InlineKeyboardMarkup:
    """Standard post-game keyboard: ALWAYS includes Play Again + Change Bet + Back + Home."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🔁 Play Again", callback_data=f"game:{game_key}"),
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
            ],
            [
                InlineKeyboardButton("✏️ Type Custom Bet Amount", callback_data="bet:custom"),
            ],
            [
                InlineKeyboardButton("⬅️ Back to Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"),
            ],
        ]
    )


def back_nav_keyboard(include_arcade: bool = True) -> InlineKeyboardMarkup:
    row = []
    if include_arcade:
        row.append(InlineKeyboardButton("🎮 Arcade", callback_data="menu:games"))
    row.append(InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"))
    return InlineKeyboardMarkup([row])


# ==============================================================================
# PASSIVE TRACKERS (USERS, GROUPS & CHANNELS)
# ==============================================================================

async def passive_tracker(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user and not user.is_bot:
        # Don't prematurely register on `/start ref_...` so referral logic detects truly new users
        msg_text = (update.effective_message.text or "") if update.effective_message else ""
        if not msg_text.startswith("/start ref_"):
            DB.upsert_user(user.id, user.username, user.full_name)

    chat = update.effective_chat
    if chat:
        DB.upsert_chat(chat.id, str(chat.type), chat.title, chat.username)


async def track_my_chat_member(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    member_update = update.my_chat_member
    if not member_update:
        return
    chat = member_update.chat
    new_status = member_update.new_chat_member.status
    if new_status in (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED):
        DB.remove_chat(chat.id)
    else:
        DB.upsert_chat(chat.id, str(chat.type), chat.title, chat.username)


# ==============================================================================
# MENUS & KEYBOARDS
# ==============================================================================

def build_main_menu_keyboard(bot_username: str) -> InlineKeyboardMarkup:
    uname = bot_username.lstrip("@")
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("➕ Add to Group", url=f"https://t.me/{uname}?startgroup=true"),
                InlineKeyboardButton("📢 Add to Channel", url=f"https://t.me/{uname}?startchannel=true"),
            ],
            [
                InlineKeyboardButton("🎪 Cartoon Item Bet (2+ Players)", callback_data="game:itembet"),
            ],
            [
                InlineKeyboardButton("🎮 112 Games (7 Categories)", callback_data="menu:games"),
                InlineKeyboardButton("💰 Set Bet / Max", callback_data="menu:bet"),
            ],
            [
                InlineKeyboardButton("🪙 Wallet & Rank", callback_data="menu:wallet"),
                InlineKeyboardButton("🤝 Refer & Earn", callback_data="menu:refer"),
            ],
            [
                InlineKeyboardButton("🎁 Daily Bonus", callback_data="menu:daily"),
                InlineKeyboardButton("💼 Work (+Coins)", callback_data="menu:work"),
            ],
            [
                InlineKeyboardButton("🛒 Item Shop", callback_data="menu:shop"),
                InlineKeyboardButton("🤖 Free AI", callback_data="menu:ai"),
            ],
            [
                InlineKeyboardButton("🏆 Global Top", callback_data="menu:top"),
                InlineKeyboardButton("📊 Chat Top", callback_data="menu:ctop"),
            ],
        ]
    )


def build_games_keyboard(user_id: int) -> InlineKeyboardMarkup:
    wager, _, label = DB.get_effective_wager(user_id)
    bet_btn_text = f"💰 Bet: {label} ({wager:,} 🪙) — Tap to Change"
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(bet_btn_text, callback_data="menu:bet")],
            [
                InlineKeyboardButton("🎲 Dice", callback_data="game:dice"),
                InlineKeyboardButton("🎰 Slots", callback_data="game:slots"),
                InlineKeyboardButton("🪙 Flip", callback_data="game:flip"),
                InlineKeyboardButton("✊ RPS", callback_data="game:rps"),
            ],
            [
                InlineKeyboardButton("🎪 Cartoon Item Bet (2+)", callback_data="game:itembet"),
                InlineKeyboardButton("✈️ Live Aviator", callback_data="game:aviator"),
            ],
            [
                InlineKeyboardButton("🎉 Group Party Games", callback_data="menu:party"),
            ],
            [
                InlineKeyboardButton("💣 Bomb", callback_data="game:bomb"),
                InlineKeyboardButton("💎 Mines", callback_data="game:mines"),
                InlineKeyboardButton("📈 Hi-Lo", callback_data="game:highlow"),
                InlineKeyboardButton("🔴 Roulette", callback_data="game:roulette"),
            ],
            [
                InlineKeyboardButton("🃏 Blackjack", callback_data="game:bj"),
                InlineKeyboardButton("⚽ Penalty", callback_data="game:penalty"),
                InlineKeyboardButton("🎁 Box", callback_data="game:box"),
                InlineKeyboardButton("🪙 Plinko", callback_data="game:plinko"),
            ],
            [
                InlineKeyboardButton("🎡 Wheel", callback_data="game:wheel"),
                InlineKeyboardButton("🔐 Vault", callback_data="game:vault"),
                InlineKeyboardButton("🔢 Hunt", callback_data="game:hunt"),
                InlineKeyboardButton("🧠 Trivia", callback_data="game:trivia"),
            ],
            [
                InlineKeyboardButton("➕ Math", callback_data="game:math"),
                InlineKeyboardButton("🪙 Wallet", callback_data="menu:wallet"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )


def build_bet_keyboard(user_id: int) -> InlineKeyboardMarkup:
    _, bal, _ = DB.get_effective_wager(user_id)
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("10 🪙", callback_data="bet:set:10"),
                InlineKeyboardButton("50 🪙", callback_data="bet:set:50"),
                InlineKeyboardButton("100 🪙", callback_data="bet:set:100"),
                InlineKeyboardButton("250 🪙", callback_data="bet:set:250"),
            ],
            [
                InlineKeyboardButton("500 🪙", callback_data="bet:set:500"),
                InlineKeyboardButton("1,000 🪙", callback_data="bet:set:1000"),
                InlineKeyboardButton("5,000 🪙", callback_data="bet:set:5000"),
                InlineKeyboardButton("25,000 🪙", callback_data="bet:set:25000"),
            ],
            [
                InlineKeyboardButton(f"½ Half ({max(MIN_WAGER, bal // 2):,} 🪙)", callback_data="bet:set:half"),
                InlineKeyboardButton(f"🔥 MAX ALL-IN ({bal:,} 🪙)", callback_data="bet:set:max"),
            ],
            [
                InlineKeyboardButton("⬅️ Back to Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"),
            ],
        ]
    )


def build_shop_keyboard(user_id: int) -> InlineKeyboardMarkup:
    inv = DB.get_inventory(user_id)
    rows: List[List[InlineKeyboardButton]] = []
    for key, item in SHOP_ITEMS.items():
        owned = " ✅" if key in inv else f" ({item['price']:,} 🪙)"
        rows.append(
            [InlineKeyboardButton(f"{item['name']}{owned}", callback_data=f"shop:buy:{key}")]
        )
    rows.append(
        [
            InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
            InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_bcast_settings_text() -> str:
    op_allowed = DB.can_operators_broadcast()
    owner_msg = DB.get_setting("broadcast_owner_msg", "")
    pos = DB.get_setting("broadcast_msg_position", "footer")
    status_badge = "✅ ENABLED" if op_allowed else "❌ DISABLED"
    msg_preview = html.escape(owner_msg) if owner_msg else "<i>Not set</i>"
    return (
        f"{TypographyEngine.header('BROADCAST SETTINGS', '📡', 'double')}\n"
        f"👮 <b>Allowed Users Broadcast:</b> {status_badge}\n"
        f"📌 <b>Owner Message Position:</b> <code>{pos.upper()}</code>\n"
        f"✍️ <b>Auto-Attached Owner Message:</b>\n"
        f"<blockquote>{msg_preview}</blockquote>\n"
        f"{TypographyEngine.divider('pulse')}\n"
        f"• <code>/gbcast &lt;msg&gt;</code> — All Groups &amp; Channels ek sath\n"
        f"• <code>/bcast &lt;msg&gt;</code> — All Users + Groups + Channels\n"
        f"• <code>/pbcast &lt;msg&gt;</code> — Only Private Users\n"
        f"• <code>/setbcastmsg &lt;text&gt;</code> · <code>/clearbcastmsg</code>"
    )


def build_bcast_settings_keyboard() -> InlineKeyboardMarkup:
    op_allowed = DB.can_operators_broadcast()
    pos = DB.get_setting("broadcast_msg_position", "footer")
    toggle_label = (
        "🔴 Disable Allowed-User Broadcast"
        if op_allowed
        else "🟢 Enable Allowed-User Broadcast"
    )
    pos_label = (
        "⬆️ Switch Owner Msg to TOP" if pos == "footer" else "⬇️ Switch Owner Msg to BOTTOM"
    )
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(toggle_label, callback_data="bset:toggle_op")],
            [InlineKeyboardButton(pos_label, callback_data="bset:toggle_pos")],
            [InlineKeyboardButton("🗑️ Clear Owner Broadcast Msg", callback_data="bset:clear_msg")],
            [InlineKeyboardButton("⬅️ Owner Panel", callback_data="owner:refresh")],
        ]
    )


def build_owner_panel_text() -> str:
    stats = DB.get_telemetry()
    owner_row = DB.get_user(OWNER_CHAT_ID)
    owner_coins = int(owner_row["coins"]) if owner_row else STARTING_COINS
    owner_rank, _, _ = get_rank_info(owner_coins)
    op_bcast = "ON ✅" if DB.can_operators_broadcast() else "OFF ❌"
    owner_tag = "SET ✅" if DB.get_setting("broadcast_owner_msg") else "EMPTY"
    return (
        f"{TypographyEngine.header('OWNER FULL-ACCESS PANEL', '🛡️', 'double')}\n"
        f"👑 <b>Your Balance:</b> <code>{owner_coins:,}</code> 🪙 ({owner_rank})\n"
        f"👥 <b>Users:</b> <code>{stats['users']}</code> (Banned: <code>{stats['banned']}</code>)\n"
        f"🌐 <b>Groups:</b> <code>{stats['groups']}</code>  |  📢 <b>Channels:</b> <code>{stats['channels']}</code>\n"
        f"🪙 <b>Coins in Economy:</b> <code>{stats['coins']:,}</code>  |  🎮 <b>Active Games:</b> <code>{stats['active_games']}</code>\n"
        f"🔑 <b>Allowed Users:</b> <code>{stats['operators']}</code>  |  📡 <b>Op Broadcast:</b> <code>{op_bcast}</code>  |  ✍️ <b>Tag:</b> <code>{owner_tag}</code>\n"
        f"{TypographyEngine.divider('pulse')}\n"
        f"<b>Balance Controls (use <code>me</code>, @user, ID, or reply):</b>\n"
        f"• <code>/addcoins me 1000000</code> (ya <code>/gift</code>) — Balance badhao\n"
        f"• <code>/removecoins @user 500</code> — Balance ghatao\n"
        f"• <code>/setcoins me 5000000</code> — Exact balance set karo\n"
        f"<b>Admin &amp; Broadcast:</b>\n"
        f"• <code>/promot @user all</code> · <code>/demote @user</code>\n"
        f"• <code>/gbcast</code> · <code>/bcast</code> · <code>/pbcast</code> · <code>/bcast_settings</code>\n"
        f"• <code>/allow</code> · <code>/revoke</code> · <code>/allowed</code> · <code>/ban</code> · <code>/unban</code> · <code>/backup</code>"
    )


def build_owner_panel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("⚡ 1-Click Promote Me (All)", callback_data="owner:promot_all_me"),
                InlineKeyboardButton("🔍 Check Permissions", callback_data="owner:check_perms"),
            ],
            [
                InlineKeyboardButton("💰 +100K Me", callback_data="owner:addme:100000"),
                InlineKeyboardButton("💰 +1M Me", callback_data="owner:addme:1000000"),
                InlineKeyboardButton("➖ -100K Me", callback_data="owner:addme:-100000"),
            ],
            [
                InlineKeyboardButton("🔄 Refresh", callback_data="owner:refresh"),
                InlineKeyboardButton("📡 Broadcast Settings", callback_data="owner:bsettings"),
            ],
            [
                InlineKeyboardButton("🔑 Allowed Users", callback_data="owner:allowed"),
                InlineKeyboardButton("🌐 Chats (1-Click Promote)", callback_data="owner:chats"),
            ],
            [
                InlineKeyboardButton("⚙️ Custom Cmds", callback_data="owner:cmds"),
                InlineKeyboardButton("🧹 Flush Games", callback_data="owner:flush"),
            ],
            [
                InlineKeyboardButton("💾 Download DB Backup", callback_data="owner:backup"),
            ],
        ]
    )


# ==============================================================================
# PUBLIC COMMANDS
# ==============================================================================

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    uid = update.effective_user.id
    if DB.is_banned(uid):
        return

    user_row, is_new = DB.upsert_user(
        uid, update.effective_user.username, update.effective_user.full_name
    )

    # Handle Cartoon Item Bet invite deep link: /start cbet_<room_id>
    if context.args and context.args[0].startswith("cbet_"):
        room_code = context.args[0][5:].strip().upper()
        await open_cartoon_bet_room_for_user(
            update.effective_message,
            context.bot,
            room_code,
            uid,
            update.effective_user.first_name,
        )
        return

    # Handle referral deep link: /start ref_<referrer_id>
    ref_banner = ""
    if is_new and context.args and context.args[0].startswith("ref_"):
        ref_raw = context.args[0][4:]
        if ref_raw.isdigit():
            ref_id = int(ref_raw)
            if DB.apply_referral(uid, ref_id):
                user_row = DB.get_user(uid) or user_row
                ref_banner = (
                    f"\n🎁 <b>Referral Bonus Applied!</b> You got <b>+{REFERRED_BONUS}</b> extra coins!\n"
                )
                try:
                    await context.bot.send_message(
                        chat_id=ref_id,
                        text=(
                            f"🎉 <b>New Referral!</b> {html.escape(update.effective_user.full_name)} joined via your link!\n"
                            f"🪙 You earned <b>+{REFERRER_REWARD:,}</b> coins!"
                        ),
                        parse_mode=ParseMode.HTML,
                    )
                except TelegramError:
                    pass

    bot_me = await context.bot.get_me()
    bot_name = bot_me.first_name or "Arcade Vault"
    bot_username = bot_me.username or ""

    frames = TypographyEngine.boot_frames(bot_name)
    msg = await update.effective_message.reply_text(frames[0], parse_mode=ParseMode.HTML)
    for frame in frames[1:]:
        await asyncio.sleep(0.28)
        await safe_edit_text(msg, frame)

    await asyncio.sleep(0.2)
    coins = int(user_row["coins"])
    rank_title, _, _ = get_rank_info(coins)
    main_text = (
        f"{TypographyEngine.header('ARCADE VAULT PRO', '🕹️', 'double')}\n"
        f"Welcome, <b>{html.escape(update.effective_user.first_name)}</b>!\n"
        f"🏅 <b>Rank:</b> {rank_title}\n"
        f"🪙 <b>Balance:</b> <code>{coins:,}</code> coins  |  🔥 <b>Streak:</b> <code>{user_row['streak']}</code>"
        f"{ref_banner}\n"
        f"✨ Play <b>16 animated games</b>, set custom/MAX bets, earn referral coins, "
        f"or chat with our <b>Free AI Assistant</b>!\n"
        f"{TypographyEngine.divider('spark')}"
    )
    await safe_edit_text(
        msg, main_text, reply_markup=build_main_menu_keyboard(bot_username)
    )

    if (
        update.effective_chat
        and update.effective_chat.type == ChatType.PRIVATE
        and is_owner(uid)
    ):
        await update.effective_message.reply_text(
            build_owner_panel_text(),
            parse_mode=ParseMode.HTML,
            reply_markup=build_owner_panel_keyboard(),
        )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    text = (
        f"{TypographyEngine.header('COMMAND GUIDE', '📘', 'double')}\n"
        f"<b>Economy, Ranks &amp; Referrals:</b>\n"
        f"• <code>/start</code> · <code>/games</code> — Main menu &amp; 16-game arcade\n"
        f"• <code>/bet &lt;amount|half|max&gt;</code> — Set custom or MAX bet\n"
        f"• <code>/wallet</code> · <code>/ranks</code> — Balance, badges &amp; wealth ranks\n"
        f"• <code>/refer</code> — Invite friends (+{REFERRER_REWARD} 🪙 per referral)\n"
        f"• <code>/daily</code> · <code>/weekly</code> · <code>/work</code> — Free coin rewards\n"
        f"• <code>/pay &lt;@user|reply&gt; &lt;coins&gt;</code> — Send coins\n"
        f"• <code>/shop</code> · <code>/inv</code> — Buy &amp; view VIP items\n"
        f"• <code>/top</code> · <code>/ctop</code> — Global &amp; chat leaderboards\n"
        f"• <code>/ai &lt;question&gt;</code> · <code>/id</code> — Free AI &amp; ID lookup\n\n"
        f"<b>16 Arcade Games (e.g. /dice 200 or /slots max):</b>\n"
        f"<code>/dice</code> · <code>/slots</code> · <code>/flip</code> · <code>/rps</code> · "
        f"<code>/bomb</code> · <code>/mines</code> · <code>/highlow</code> · <code>/crash</code> · "
        f"<code>/bj</code> · <code>/penalty</code> · <code>/box</code> · <code>/wheel</code> · "
        f"<code>/vault</code> · <code>/hunt</code> · <code>/trivia</code> · <code>/math</code>"
    )
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=build_games_keyboard(update.effective_user.id),
    )


async def games_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await update.effective_message.reply_text(
        f"{TypographyEngine.header('7 CATEGORIES · 112 GAMES', '🎮', 'double')}\n"
        f"Choose a category below (16 games in every category!):",
        parse_mode=ParseMode.HTML,
        reply_markup=build_categories_keyboard(update.effective_user.id),
    )


async def bet_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    uid = update.effective_user.id
    if DB.is_banned(uid):
        return
    if context.args:
        token = context.args[0].strip().lower()
        if token in ("max", "all", "allin"):
            DB.set_user_bet(uid, "max")
        elif token == "half":
            DB.set_user_bet(uid, "half")
        elif token.isdigit() and int(token) >= MIN_WAGER:
            DB.set_user_bet(uid, token)
        else:
            await update.effective_message.reply_text(
                f"❌ Enter a number ≥ {MIN_WAGER}, <code>half</code>, or <code>max</code>.",
                parse_mode=ParseMode.HTML,
            )
            return
    wager, bal, label = DB.get_effective_wager(uid)
    await update.effective_message.reply_text(
        f"{TypographyEngine.header('BET / WAGER SELECTOR', '💰', 'double')}\n"
        f"🏦 <b>Your Balance:</b> <code>{bal:,}</code> 🪙\n"
        f"🎯 <b>Active Bet:</b> <code>{label}</code> (<code>{wager:,}</code> 🪙)\n"
        f"<i>Or type <code>/bet 500</code> / <code>/bet max</code> anytime!</i>",
        parse_mode=ParseMode.HTML,
        reply_markup=build_bet_keyboard(uid),
    )


def format_refer_text(user_row: sqlite3.Row, bot_username: str) -> Tuple[str, InlineKeyboardMarkup]:
    uid = int(user_row["user_id"])
    refs = int(user_row["referrals"] or 0)
    earned = refs * REFERRER_REWARD
    link = f"https://t.me/{bot_username.lstrip('@')}?start=ref_{uid}"
    share_url = (
        "https://t.me/share/url?"
        + urllib.parse.urlencode(
            {
                "url": link,
                "text": f"🎮 Join Arcade Vault Pro & claim +{REFERRED_BONUS} bonus coins!",
            }
        )
    )
    text = (
        f"{TypographyEngine.header('REFER & EARN COINS', '🤝', 'double')}\n"
        f"🎁 <b>Per Referral Reward:</b> <code>+{REFERRER_REWARD:,}</code> 🪙\n"
        f"🎉 <b>Friend Welcome Bonus:</b> <code>+{REFERRED_BONUS:,}</code> 🪙\n"
        f"👥 <b>Your Total Referrals:</b> <code>{refs}</code>\n"
        f"💰 <b>Total Earned:</b> <code>{earned:,}</code> 🪙\n\n"
        f"🔗 <b>Your Invite Link:</b>\n<code>{html.escape(link)}</code>"
    )
    kb = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("📤 Share Invite Link", url=share_url)],
            [
                InlineKeyboardButton("🎮 Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"),
            ],
        ]
    )
    return text, kb


async def refer_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    row, _ = DB.upsert_user(
        update.effective_user.id,
        update.effective_user.username,
        update.effective_user.full_name,
    )
    bot_me = await context.bot.get_me()
    text, kb = format_refer_text(row, bot_me.username or "")
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def ranks_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    row, _ = DB.upsert_user(
        update.effective_user.id,
        update.effective_user.username,
        update.effective_user.full_name,
    )
    coins = int(row["coins"])
    curr, nxt, needed = get_rank_info(coins)
    lines = [
        TypographyEngine.header("WEALTH RANK TIERS", "🏅", "double"),
        f"👤 <b>Your Rank:</b> {curr} (<code>{coins:,}</code> 🪙)",
    ]
    if nxt and needed is not None:
        lines.append(f"⬆️ <b>Next Rank:</b> {nxt} (Need <code>{needed:,}</code> more 🪙)\n")
    else:
        lines.append("👑 <b>MAX RANK ACHIEVED!</b>\n")
    for thresh, title in RANK_TIERS:
        mark = " ✅" if coins >= thresh else ""
        lines.append(f"• {title} — <code>{thresh:,}+</code> 🪙{mark}")
    await update.effective_message.reply_text(
        "\n".join(lines), parse_mode=ParseMode.HTML, reply_markup=back_nav_keyboard()
    )


async def id_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    uid = update.effective_user.id
    cid = update.effective_chat.id
    lines = [
        TypographyEngine.header("ID INSPECTOR", "🆔", "double"),
        f"👤 <b>Your User ID:</b> <code>{uid}</code>",
        f"💬 <b>Current Chat ID:</b> <code>{cid}</code> (<code>{update.effective_chat.type}</code>)",
    ]
    if update.effective_message.reply_to_message and update.effective_message.reply_to_message.from_user:
        r_user = update.effective_message.reply_to_message.from_user
        lines.append(
            f"↩️ <b>Replied User ID:</b> <code>{r_user.id}</code> ({html.escape(r_user.full_name)})"
        )
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


def format_wallet_text(user_row: sqlite3.Row) -> str:
    coins = int(user_row["coins"])
    rank_title, next_rank, needed = get_rank_info(coins)
    total = int(user_row["wins"]) + int(user_row["losses"])
    win_rate = round((int(user_row["wins"]) / total) * 100, 1) if total else 0.0
    inv = DB.get_inventory(int(user_row["user_id"]))
    badges = " ".join(SHOP_ITEMS[k]["name"].split()[0] for k in inv if k in SHOP_ITEMS) or "None"
    next_line = (
        f"⬆️ <b>Next Rank:</b> {next_rank} (<code>{needed:,}</code> 🪙 to go)\n"
        if next_rank and needed is not None
        else "👑 <b>Max Wealth Rank Reached!</b>\n"
    )
    return (
        f"{TypographyEngine.header('PLAYER WALLET & RANK', '🪙', 'double')}\n"
        f"👤 <b>Player:</b> {html.escape(display_name(user_row))}\n"
        f"🏅 <b>Rank:</b> <b>{rank_title}</b>\n"
        f"{next_line}"
        f"💰 <b>Coins:</b> <code>{coins:,}</code>  |  🎯 <b>Bet:</b> <code>{user_row['default_bet'] or DEFAULT_WAGER}</code>\n"
        f"🏆 <b>Wins:</b> <code>{user_row['wins']}</code>  |  💀 <b>Losses:</b> <code>{user_row['losses']}</code> (<code>{win_rate}%</code>)\n"
        f"🔥 <b>Streak:</b> <code>{user_row['streak']}</code>  |  🤝 <b>Referrals:</b> <code>{user_row['referrals'] or 0}</code>\n"
        f"🎖️ <b>Badges:</b> {badges}\n"
        f"{TypographyEngine.divider('spark')}"
    )


async def wallet_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    row, _ = DB.upsert_user(
        update.effective_user.id,
        update.effective_user.username,
        update.effective_user.full_name,
    )
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("💰 Set Bet", callback_data="menu:bet"),
                InlineKeyboardButton("🤝 Refer & Earn", callback_data="menu:refer"),
            ],
            [
                InlineKeyboardButton("🎮 Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"),
            ],
        ]
    )
    await update.effective_message.reply_text(
        format_wallet_text(row), parse_mode=ParseMode.HTML, reply_markup=kb
    )


def format_daily_text(user_id: int) -> str:
    claimed, balance, remaining = DB.claim_timed_reward(
        user_id, "last_daily", DAILY_COOLDOWN_SECONDS, DAILY_BONUS_COINS
    )
    rank, _, _ = get_rank_info(balance)
    if claimed:
        return (
            f"{TypographyEngine.header('DAILY REWARD CLAIMED', '🎁', 'double')}\n"
            f"✨ Received <b>+{DAILY_BONUS_COINS:,}</b> coins!\n"
            f"💰 <b>Balance:</b> <code>{balance:,}</code> 🪙 ({rank})"
        )
    return (
        f"{TypographyEngine.header('DAILY COOLDOWN', '⏳', 'double')}\n"
        f"🕒 Next claim in: <code>{format_duration(remaining)}</code>\n"
        f"💰 <b>Balance:</b> <code>{balance:,}</code> 🪙"
    )


async def daily_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await update.effective_message.reply_text(
        format_daily_text(update.effective_user.id),
        parse_mode=ParseMode.HTML,
        reply_markup=back_nav_keyboard(),
    )


async def weekly_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    claimed, balance, remaining = DB.claim_timed_reward(
        update.effective_user.id, "last_weekly", WEEKLY_COOLDOWN_SECONDS, WEEKLY_BONUS_COINS
    )
    if claimed:
        text = (
            f"{TypographyEngine.header('WEEKLY JACKPOT CLAIMED', '💎', 'double')}\n"
            f"🎉 Received <b>+{WEEKLY_BONUS_COINS:,}</b> coins!\n"
            f"💰 <b>Balance:</b> <code>{balance:,}</code> 🪙"
        )
    else:
        text = (
            f"{TypographyEngine.header('WEEKLY COOLDOWN', '⏳', 'double')}\n"
            f"🕒 Next weekly bonus in: <code>{format_duration(remaining)}</code>"
        )
    await update.effective_message.reply_text(
        text, parse_mode=ParseMode.HTML, reply_markup=back_nav_keyboard()
    )


def format_work_text(user_id: int) -> str:
    reward = random.randint(80, 220)
    jobs = [
        "repaired an arcade cabinet",
        "mined digital tokens",
        "debugged a neon server",
        "hosted a mini tournament",
        "delivered VIP vault crates",
    ]
    claimed, balance, remaining = DB.claim_timed_reward(
        user_id, "last_work", WORK_COOLDOWN_SECONDS, reward
    )
    if claimed:
        return (
            f"{TypographyEngine.header('SHIFT COMPLETE', '💼', 'double')}\n"
            f"⚡ You {random.choice(jobs)} and earned <b>+{reward}</b> 🪙!\n"
            f"💰 <b>Balance:</b> <code>{balance:,}</code> 🪙"
        )
    return (
        f"{TypographyEngine.header('WORK COOLDOWN', '⏳', 'double')}\n"
        f"🕒 Next shift in: <code>{format_duration(remaining)}</code>"
    )


async def work_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await update.effective_message.reply_text(
        format_work_text(update.effective_user.id),
        parse_mode=ParseMode.HTML,
        reply_markup=back_nav_keyboard(),
    )


async def pay_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    sender_id = update.effective_user.id
    if DB.is_banned(sender_id):
        return

    async with USER_LOCKS[sender_id]:
        msg = update.effective_message
        if msg.reply_to_message and msg.reply_to_message.from_user and context.args and context.args[0].isdigit():
            target_uid = msg.reply_to_message.from_user.id
            amount = int(context.args[0])
        elif len(context.args) >= 2 and context.args[1].isdigit():
            target_uid, _ = await resolve_target_user(update, context, arg_index=0)
            amount = int(context.args[1])
        else:
            await msg.reply_text(
                "Usage: <code>/pay &lt;@user|id&gt; &lt;coins&gt;</code> (or reply with <code>/pay &lt;coins&gt;</code>)",
                parse_mode=ParseMode.HTML,
            )
            return

        if not target_uid or target_uid == sender_id or amount <= 0:
            await msg.reply_text("❌ Invalid recipient or coin amount.")
            return

        sender = DB.get_user(sender_id)
        if not sender or int(sender["coins"]) < amount:
            await msg.reply_text("❌ Insufficient balance.")
            return

        DB.adjust_coins(sender_id, -amount)
        DB.adjust_coins(target_uid, amount)
        await msg.reply_text(
            f"💸 Sent <b>{amount:,}</b> 🪙 to <code>{target_uid}</code>!",
            parse_mode=ParseMode.HTML,
        )


async def shop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    row, _ = DB.upsert_user(
        update.effective_user.id,
        update.effective_user.username,
        update.effective_user.full_name,
    )
    lines = [
        TypographyEngine.header("ARCADE ITEM SHOP", "🛒", "double"),
        f"💰 <b>Balance:</b> <code>{int(row['coins']):,}</code> 🪙\n",
    ]
    for item in SHOP_ITEMS.values():
        lines.append(f"• <b>{item['name']}</b> — <code>{item['price']:,}</code> 🪙\n  <i>{item['desc']}</i>")
    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode=ParseMode.HTML,
        reply_markup=build_shop_keyboard(update.effective_user.id),
    )


async def inv_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    inv = DB.get_inventory(update.effective_user.id)
    lines = [TypographyEngine.header("YOUR INVENTORY", "🎒", "double")]
    if not inv:
        lines.append("Your inventory is empty. Visit <code>/shop</code> to buy badges!")
    else:
        for key in inv:
            if key in SHOP_ITEMS:
                lines.append(f"• {SHOP_ITEMS[key]['name']}")
    await update.effective_message.reply_text(
        "\n".join(lines), parse_mode=ParseMode.HTML, reply_markup=back_nav_keyboard()
    )


def format_global_top_text() -> str:
    rows = DB.get_global_top(10)
    lines = [TypographyEngine.header("GLOBAL LEADERBOARD", "🏆", "double")]
    medals = ["🥇", "🥈", "🥉"]
    if not rows:
        lines.append("No players registered yet.")
    else:
        for idx, row in enumerate(rows):
            rank_pos = medals[idx] if idx < 3 else f"#{idx + 1}"
            wealth_title, _, _ = get_rank_info(int(row["coins"]))
            lines.append(
                f"{rank_pos} <b>{html.escape(display_name(row))}</b> [{wealth_title}]\n"
                f"   └ <code>{int(row['coins']):,}</code> 🪙 ({row['wins']}W/{row['losses']}L)"
            )
    return "\n".join(lines)


def format_chat_top_text(chat_id: int, chat_title: str) -> str:
    rows = DB.get_chat_top(chat_id, 10)
    lines = [TypographyEngine.header(f"CHAT TOP: {chat_title[:18]}", "📊", "double")]
    medals = ["🥇", "🥈", "🥉"]
    if not rows:
        lines.append("No games played in this chat yet.")
    else:
        for idx, row in enumerate(rows):
            rank_pos = medals[idx] if idx < 3 else f"#{idx + 1}"
            wealth_title, _, _ = get_rank_info(int(row["total_coins"]))
            lines.append(
                f"{rank_pos} <b>{html.escape(display_name(row))}</b> [{wealth_title}]\n"
                f"   └ Net <code>{int(row['chat_coins']):,}</code> 🪙 ({row['wins']}W/{row['losses']}L)"
            )
    return "\n".join(lines)


async def top_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await update.effective_message.reply_text(
        format_global_top_text(), parse_mode=ParseMode.HTML, reply_markup=back_nav_keyboard()
    )


async def ctop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    title = update.effective_chat.title or "This Chat"
    await update.effective_message.reply_text(
        format_chat_top_text(update.effective_chat.id, title),
        parse_mode=ParseMode.HTML,
        reply_markup=back_nav_keyboard(),
    )


async def ai_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    prompt = " ".join(context.args).strip()
    if not prompt and update.effective_message.reply_to_message:
        prompt = (update.effective_message.reply_to_message.text or "").strip()
    if not prompt:
        await update.effective_message.reply_text(
            f"{TypographyEngine.header('FREE AI ASSISTANT', '🤖', 'double')}\n"
            f"Usage: <code>/ai &lt;question&gt;</code> or reply to any message with <code>/ai</code>!",
            parse_mode=ParseMode.HTML,
            reply_markup=back_nav_keyboard(),
        )
        return

    loading = await update.effective_message.reply_text(
        f"🤖 <code>Connecting to AI Core...</code>\n{TypographyEngine.progress_bar(3, 10, 10, '◆', '◇')}",
        parse_mode=ParseMode.HTML,
    )
    await asyncio.sleep(0.25)
    await safe_edit_text(
        loading,
        f"🧠 <code>Generating Answer...</code>\n{TypographyEngine.progress_bar(7, 10, 10, '◆', '◇')}",
    )
    reply_text, provider = await query_ai_assistant(prompt)
    if len(reply_text) > 3500:
        reply_text = reply_text[:3497] + "..."
    await safe_edit_text(
        loading,
        f"{TypographyEngine.header('AI RESPONSE', '🤖', 'double')}\n"
        f"{html.escape(reply_text)}\n\n<i>⚡ Powered by {html.escape(provider)}</i>",
        reply_markup=back_nav_keyboard(),
    )


# ==============================================================================
# OWNER PANEL, OPERATOR ACCESS & FULL-PERMISSION PROMOTION / DEMOTION
# ==============================================================================

async def panel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    await update.effective_message.reply_text(
        build_owner_panel_text(),
        parse_mode=ParseMode.HTML,
        reply_markup=build_owner_panel_keyboard(),
    )


async def allow_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    uid, uname = await resolve_target_user(update, context, arg_index=0)
    if uid is None:
        await update.effective_message.reply_text(
            "Usage: <code>/allow &lt;@username or user_id&gt;</code> (or reply)",
            parse_mode=ParseMode.HTML,
        )
        return
    DB.add_operator(uid, uname, update.effective_user.id)
    label = f"@{uname}" if uname else f"<code>{uid}</code>"
    await update.effective_message.reply_text(
        f"✅ Authorized operator {label} (<code>{uid}</code>).", parse_mode=ParseMode.HTML
    )


async def revoke_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    uid, _ = await resolve_target_user(update, context, arg_index=0)
    if uid is None:
        await update.effective_message.reply_text(
            "Usage: <code>/revoke &lt;@username or user_id&gt;</code>", parse_mode=ParseMode.HTML
        )
        return
    if DB.remove_operator(uid):
        await update.effective_message.reply_text(
            f"🗑️ Revoked operator access for <code>{uid}</code>.", parse_mode=ParseMode.HTML
        )
    else:
        await update.effective_message.reply_text(
            f"ℹ️ User <code>{uid}</code> is not an operator.", parse_mode=ParseMode.HTML
        )


async def allowed_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    ops = DB.list_operators()
    lines = [
        TypographyEngine.header("ALLOWED OPERATORS", "🔑", "double"),
        f"👑 <b>Owner:</b> <code>{OWNER_CHAT_ID}</code>",
    ]
    if not ops:
        lines.append("No secondary operators configured.")
    else:
        for op in ops:
            uname = f"@{op['username']}" if op["username"] else "no_username"
            lines.append(f"• <code>{op['user_id']}</code> ({html.escape(uname)})")
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def _promote_in_single_chat(
    context: ContextTypes.DEFAULT_TYPE,
    target_chat_id: int | str,
    target_user_id: int,
) -> Tuple[bool, str]:
    """Mirror EVERY admin permission the bot holds in target_chat_id onto target_user_id."""
    try:
        chat = await context.bot.get_chat(target_chat_id)
        bot_member = await context.bot.get_chat_member(chat.id, context.bot.id)
    except TelegramError as exc:
        return False, f"{target_chat_id}: {exc}"

    if not isinstance(bot_member, ChatMemberAdministrator):
        return False, f"{chat.title or chat.id}: Bot is not an administrator"

    if not getattr(bot_member, "can_promote_members", False):
        return False, f"{chat.title or chat.id}: Bot lacks 'Add New Admins' right"

    def has_perm(attr: str) -> bool:
        return bool(getattr(bot_member, attr, False))

    full_kwargs: Dict[str, Any] = {
        "chat_id": chat.id,
        "user_id": target_user_id,
        "is_anonymous": False,
        "can_manage_chat": has_perm("can_manage_chat"),
        "can_change_info": has_perm("can_change_info"),
        "can_delete_messages": has_perm("can_delete_messages"),
        "can_invite_users": has_perm("can_invite_users"),
        "can_promote_members": has_perm("can_promote_members"),
        "can_post_stories": has_perm("can_post_stories"),
        "can_edit_stories": has_perm("can_edit_stories"),
        "can_delete_stories": has_perm("can_delete_stories"),
        "can_manage_video_chats": has_perm("can_manage_video_chats"),
    }

    if chat.type == ChatType.CHANNEL:
        full_kwargs["can_post_messages"] = has_perm("can_post_messages")
        full_kwargs["can_edit_messages"] = has_perm("can_edit_messages")
        full_kwargs["can_manage_direct_messages"] = has_perm("can_manage_direct_messages")
    else:
        full_kwargs["can_restrict_members"] = has_perm("can_restrict_members")
        full_kwargs["can_pin_messages"] = has_perm("can_pin_messages")
        if getattr(chat, "is_forum", False) or has_perm("can_manage_topics"):
            full_kwargs["can_manage_topics"] = has_perm("can_manage_topics")

    try:
        await context.bot.promote_chat_member(**full_kwargs)
        granted = sum(1 for k, v in full_kwargs.items() if k.startswith("can_") and v)
        return True, f"{chat.title or chat.id} (<code>{chat.id}</code> | {granted} perms)"
    except (TypeError, BadRequest) as exc:
        retry_kwargs = dict(full_kwargs)
        for opt in (
            "can_manage_topics",
            "can_manage_direct_messages",
            "can_post_stories",
            "can_edit_stories",
            "can_delete_stories",
        ):
            retry_kwargs.pop(opt, None)
        try:
            await context.bot.promote_chat_member(**retry_kwargs)
            return True, f"{chat.title or chat.id} (<code>{chat.id}</code> | core full perms)"
        except TelegramError as exc2:
            return False, f"{chat.title or chat.id}: {exc2 or exc}"
    except TelegramError as exc:
        return False, f"{chat.title or chat.id}: {exc}"


async def promot_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if not is_authorized_operator(update.effective_user.id):
        return

    msg = update.effective_message
    if msg.reply_to_message and msg.reply_to_message.from_user:
        target_uid = msg.reply_to_message.from_user.id
        target_uname = msg.reply_to_message.from_user.username or ""
        scope_args = list(context.args) if context.args else [str(update.effective_chat.id)]
    else:
        if not context.args:
            await msg.reply_text(
                "<b>Usage:</b>\n"
                "• <code>/promot &lt;@user|id|me&gt; all</code> — ALL groups &amp; channels\n"
                "• <code>/promot &lt;@user|id|me&gt; all groups</code> / <code>all channels</code>\n"
                "• <code>/promot &lt;@user|id|me&gt; &lt;chat_id|@chat&gt;</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        target_uid, target_uname = await resolve_target_user(update, context, arg_index=0)
        if target_uid is None:
            await msg.reply_text("❌ Could not resolve target user.", parse_mode=ParseMode.HTML)
            return
        scope_args = list(context.args[1:]) if len(context.args) >= 2 else [str(update.effective_chat.id)]

    scope_raw = " ".join(scope_args).strip().lower()
    mass_scopes = {
        "all": ["group", "supergroup", "channel"],
        "all group/channel": ["group", "supergroup", "channel"],
        "all groups/channels": ["group", "supergroup", "channel"],
        "all groups": ["group", "supergroup"],
        "all group": ["group", "supergroup"],
        "all channels": ["channel"],
        "all channel": ["channel"],
    }

    if scope_raw in mass_scopes:
        chats = DB.get_chats(mass_scopes[scope_raw])
        if not chats:
            await msg.reply_text("ℹ️ No matching tracked groups or channels found yet.")
            return
        status_msg = await msg.reply_text(
            f"⚙️ Granting full available permissions across <b>{len(chats)}</b> chats...\n"
            f"{TypographyEngine.progress_bar(0, len(chats))}",
            parse_mode=ParseMode.HTML,
        )
        promoted: List[str] = []
        failed: List[str] = []
        for idx, row in enumerate(chats, start=1):
            ok, detail = await _promote_in_single_chat(context, int(row["chat_id"]), target_uid)
            if ok:
                promoted.append(detail)
            else:
                failed.append(html.escape(detail))
            if idx % 5 == 0 or idx == len(chats):
                await safe_edit_text(
                    status_msg,
                    f"⚙️ Promoting <code>{target_uid}</code>... ({idx}/{len(chats)})\n"
                    f"{TypographyEngine.progress_bar(idx, len(chats))}",
                )
            await asyncio.sleep(0.05)

        summary_lines = [
            TypographyEngine.header("PROMOTION COMPLETE", "🛡️", "double"),
            f"👤 <b>Target:</b> <code>{target_uid}</code> ({html.escape(target_uname or 'user')})",
            f"✅ <b>Promoted:</b> <code>{len(promoted)}</code>  |  ⚠️ <b>Skipped/Failed:</b> <code>{len(failed)}</code>",
        ]
        if promoted:
            summary_lines.append("\n<b>Promoted In:</b>\n• " + "\n• ".join(promoted[:15]))
        if failed:
            summary_lines.append("\n<b>Skipped / Failed:</b>\n• " + "\n• ".join(failed[:15]))
        await safe_edit_text(status_msg, "\n".join(summary_lines))
        return

    dest_token = scope_args[0].strip()
    dest: int | str = int(dest_token) if dest_token.lstrip("-").isdigit() else dest_token
    ok, detail = await _promote_in_single_chat(context, dest, target_uid)
    if ok:
        await msg.reply_text(
            f"✅ Promoted <code>{target_uid}</code> in {detail}.", parse_mode=ParseMode.HTML
        )
    else:
        await msg.reply_text(
            f"❌ Promotion failed: {html.escape(detail)}", parse_mode=ParseMode.HTML
        )


async def demote_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if not is_authorized_operator(update.effective_user.id):
        return
    msg = update.effective_message
    uid, _ = await resolve_target_user(update, context, arg_index=0)
    if uid is None:
        await msg.reply_text(
            "Usage: <code>/demote &lt;@user|id&gt; [chat_id|@chat]</code>",
            parse_mode=ParseMode.HTML,
        )
        return
    dest: int | str = update.effective_chat.id
    if context.args and len(context.args) >= 2:
        t = context.args[1].strip()
        dest = int(t) if t.lstrip("-").isdigit() else t
    try:
        await context.bot.promote_chat_member(
            chat_id=dest,
            user_id=uid,
            can_manage_chat=False,
            can_change_info=False,
            can_post_messages=False,
            can_edit_messages=False,
            can_delete_messages=False,
            can_invite_users=False,
            can_restrict_members=False,
            can_pin_messages=False,
            can_promote_members=False,
            can_manage_video_chats=False,
            can_manage_topics=False,
        )
        await msg.reply_text(
            f"✅ Demoted <code>{uid}</code> in <code>{dest}</code>.", parse_mode=ParseMode.HTML
        )
    except TelegramError as exc:
        await msg.reply_text(f"❌ Demote failed: {html.escape(str(exc))}", parse_mode=ParseMode.HTML)


# ==============================================================================
# BROADCAST ENGINE
# ==============================================================================

def _compose_broadcast_text(raw_body: str) -> str:
    owner_msg = DB.get_setting("broadcast_owner_msg", "").strip()
    pos = DB.get_setting("broadcast_msg_position", "footer")
    body_html = html.escape(raw_body)
    if not owner_msg:
        return body_html
    owner_html = html.escape(owner_msg)
    if pos == "header":
        return f"{owner_html}\n{TypographyEngine.divider('pulse')}\n{body_html}"
    return f"{body_html}\n{TypographyEngine.divider('pulse')}\n{owner_html}"


async def _execute_broadcast(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    mode: str,
) -> None:
    msg = update.effective_message
    user = update.effective_user
    if not msg or not user:
        return
    if not is_owner(user.id):
        if not (is_authorized_operator(user.id) and DB.can_operators_broadcast()):
            return

    replied: Optional[Message] = msg.reply_to_message
    raw_text = ""
    parts = (msg.text or "").split(None, 1)
    if len(parts) > 1:
        raw_text = parts[1].strip()

    if not raw_text and not replied:
        await msg.reply_text(
            "<b>Broadcast Usage:</b>\n"
            "• <code>/gbcast &lt;msg&gt;</code> — All Groups &amp; Channels ek sath\n"
            "• <code>/bcast &lt;msg&gt;</code> — All Users + Groups + Channels\n"
            "• <code>/pbcast &lt;msg&gt;</code> — Only Private Users\n"
            "• <i>Or reply to any photo/video/text!</i>",
            parse_mode=ParseMode.HTML,
        )
        return

    targets = DB.get_broadcast_targets(mode)
    if not targets:
        await msg.reply_text("ℹ️ No broadcast targets found yet.")
        return

    mode_labels = {
        "groups_channels": "All Groups & Channels",
        "users": "Private Users",
        "all": "All Users, Groups & Channels",
    }
    status_msg = await msg.reply_text(
        f"📡 <b>Broadcasting to {mode_labels.get(mode, mode)} ({len(targets)})...</b>\n"
        f"{TypographyEngine.progress_bar(0, len(targets))}",
        parse_mode=ParseMode.HTML,
    )

    owner_extra = DB.get_setting("broadcast_owner_msg", "").strip()
    sent, failed = 0, 0

    for idx, chat_id in enumerate(targets, start=1):
        try:
            if replied and not raw_text:
                base_caption = replied.caption or replied.text or ""
                final_caption = (
                    _compose_broadcast_text(base_caption)
                    if base_caption
                    else html.escape(owner_extra)
                )
                if replied.photo:
                    await context.bot.send_photo(
                        chat_id=chat_id,
                        photo=replied.photo[-1].file_id,
                        caption=final_caption[:1024] if final_caption else None,
                        parse_mode=ParseMode.HTML,
                    )
                elif replied.video:
                    await context.bot.send_video(
                        chat_id=chat_id,
                        video=replied.video.file_id,
                        caption=final_caption[:1024] if final_caption else None,
                        parse_mode=ParseMode.HTML,
                    )
                elif replied.document:
                    await context.bot.send_document(
                        chat_id=chat_id,
                        document=replied.document.file_id,
                        caption=final_caption[:1024] if final_caption else None,
                        parse_mode=ParseMode.HTML,
                    )
                else:
                    await context.bot.send_message(
                        chat_id=chat_id,
                        text=final_caption or "📢 Broadcast",
                        parse_mode=ParseMode.HTML,
                        disable_web_page_preview=True,
                    )
            else:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=_compose_broadcast_text(raw_text),
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True,
                )
            sent += 1
        except RetryAfter as exc:
            await asyncio.sleep(float(exc.retry_after) + 0.3)
            failed += 1
        except (Forbidden, BadRequest, TelegramError):
            failed += 1

        if idx % 10 == 0 or idx == len(targets):
            await safe_edit_text(
                status_msg,
                f"📡 <b>Broadcasting ({idx}/{len(targets)})...</b>\n"
                f"{TypographyEngine.progress_bar(idx, len(targets))}\n"
                f"✅ Sent: <code>{sent}</code>  |  ⚠️ Failed: <code>{failed}</code>",
            )
        await asyncio.sleep(0.04)

    await safe_edit_text(
        status_msg,
        f"{TypographyEngine.header('BROADCAST COMPLETE', '📣', 'double')}\n"
        f"🎯 <b>Scope:</b> {mode_labels.get(mode, mode)}\n"
        f"✅ <b>Delivered:</b> <code>{sent}</code>  |  ⚠️ <b>Failed:</b> <code>{failed}</code>\n"
        f"✍️ <b>Owner Message Attached:</b> <code>{'YES' if owner_extra else 'NO'}</code>",
    )


async def bcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _execute_broadcast(update, context, mode="all")


async def gbcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _execute_broadcast(update, context, mode="groups_channels")


async def pbcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _execute_broadcast(update, context, mode="users")


async def bcast_settings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    await update.effective_message.reply_text(
        build_bcast_settings_text(),
        parse_mode=ParseMode.HTML,
        reply_markup=build_bcast_settings_keyboard(),
    )


async def setbcastmsg_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    parts = (update.effective_message.text or "").split(None, 1)
    if len(parts) < 2 or not parts[1].strip():
        await update.effective_message.reply_text(
            "Usage: <code>/setbcastmsg &lt;your custom message/link&gt;</code>",
            parse_mode=ParseMode.HTML,
        )
        return
    DB.set_setting("broadcast_owner_msg", parts[1].strip())
    await update.effective_message.reply_text(
        "✅ Owner broadcast message saved! Ab har broadcast me aapka message automatically jayega.",
        parse_mode=ParseMode.HTML,
        reply_markup=build_bcast_settings_keyboard(),
    )


async def clearbcastmsg_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    DB.set_setting("broadcast_owner_msg", "")
    await update.effective_message.reply_text("🗑️ Owner broadcast message cleared.")


async def toggle_op_bcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    new_val = "0" if DB.can_operators_broadcast() else "1"
    DB.set_setting("allow_operator_broadcast", new_val)
    state = "ENABLED ✅" if new_val == "1" else "DISABLED ❌"
    await update.effective_message.reply_text(
        f"📡 Allowed Users Broadcast is now <b>{state}</b>.",
        parse_mode=ParseMode.HTML,
        reply_markup=build_bcast_settings_keyboard(),
    )


# ==============================================================================
# OWNER BALANCE & MANAGEMENT COMMANDS
# ==============================================================================

async def addcoins_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Increase (or pass negative to decrease) your own ('me') or any user's balance."""
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    msg = update.effective_message
    if msg.reply_to_message and msg.reply_to_message.from_user and context.args and context.args[0].lstrip("-").isdigit():
        uid = msg.reply_to_message.from_user.id
        amount = int(context.args[0])
    elif len(context.args) == 1 and context.args[0].lstrip("-").isdigit():
        # Shortcut: `/addcoins 10000` updates owner's own balance!
        uid = update.effective_user.id
        amount = int(context.args[0])
    elif len(context.args) >= 2 and context.args[1].lstrip("-").isdigit():
        uid, _ = await resolve_target_user(update, context, arg_index=0)
        amount = int(context.args[1])
    else:
        await msg.reply_text(
            "Usage:\n"
            "• <code>/addcoins 100000</code> — Khud ke coins badhao\n"
            "• <code>/addcoins &lt;@user|id|me&gt; &lt;coins&gt;</code> — Kisi ka balance badhao",
            parse_mode=ParseMode.HTML,
        )
        return
    if uid is None:
        await msg.reply_text("❌ User not found.")
        return
    new_bal = DB.adjust_coins(uid, amount)
    rank, _, _ = get_rank_info(new_bal)
    await msg.reply_text(
        f"🪙 Updated <code>{uid}</code> by <code>{amount:+,}</code> coins.\n"
        f"💰 New Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
        parse_mode=ParseMode.HTML,
    )


async def removecoins_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Decrease your own ('me') or any user's balance cleanly."""
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    msg = update.effective_message
    if msg.reply_to_message and msg.reply_to_message.from_user and context.args and context.args[0].isdigit():
        uid = msg.reply_to_message.from_user.id
        amount = int(context.args[0])
    elif len(context.args) == 1 and context.args[0].isdigit():
        uid = update.effective_user.id
        amount = int(context.args[0])
    elif len(context.args) >= 2 and context.args[1].isdigit():
        uid, _ = await resolve_target_user(update, context, arg_index=0)
        amount = int(context.args[1])
    else:
        await msg.reply_text(
            "Usage:\n"
            "• <code>/removecoins 500</code> — Khud ke coins ghatao\n"
            "• <code>/removecoins &lt;@user|id|me&gt; &lt;coins&gt;</code> — Kisi ka balance ghatao",
            parse_mode=ParseMode.HTML,
        )
        return
    if uid is None:
        await msg.reply_text("❌ User not found.")
        return
    new_bal = DB.adjust_coins(uid, -abs(amount))
    rank, _, _ = get_rank_info(new_bal)
    await msg.reply_text(
        f"📉 Deducted <code>{abs(amount):,}</code> coins from <code>{uid}</code>.\n"
        f"💰 New Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
        parse_mode=ParseMode.HTML,
    )


async def setcoins_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    msg = update.effective_message
    if msg.reply_to_message and msg.reply_to_message.from_user and context.args and context.args[0].isdigit():
        uid = msg.reply_to_message.from_user.id
        amount = int(context.args[0])
    elif len(context.args) == 1 and context.args[0].isdigit():
        uid = update.effective_user.id
        amount = int(context.args[0])
    elif len(context.args) >= 2 and context.args[1].isdigit():
        uid, _ = await resolve_target_user(update, context, arg_index=0)
        amount = int(context.args[1])
    else:
        await msg.reply_text(
            "Usage: <code>/setcoins &lt;@user|id|me&gt; &lt;amount&gt;</code> (or <code>/setcoins 1000000</code>)",
            parse_mode=ParseMode.HTML,
        )
        return
    if uid is None:
        await msg.reply_text("❌ User not found.")
        return
    new_bal = DB.set_coins(uid, amount)
    rank, _, _ = get_rank_info(new_bal)
    await msg.reply_text(
        f"💰 Set balance for <code>{uid}</code> to <code>{new_bal:,}</code> 🪙 ({rank}).",
        parse_mode=ParseMode.HTML,
    )


async def addcmd_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    if len(context.args) < 2:
        await update.effective_message.reply_text(
            "Usage: <code>/addcmd &lt;name&gt; &lt;response text&gt;</code>", parse_mode=ParseMode.HTML
        )
        return
    name = context.args[0].lstrip("/").lower()
    body = update.effective_message.text.split(None, 2)[2]
    DB.add_custom_cmd(name, body)
    await update.effective_message.reply_text(
        f"✅ Saved custom command <code>/{html.escape(name)}</code>.", parse_mode=ParseMode.HTML
    )


async def delcmd_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    if not context.args:
        await update.effective_message.reply_text(
            "Usage: <code>/delcmd &lt;name&gt;</code>", parse_mode=ParseMode.HTML
        )
        return
    name = context.args[0].lstrip("/").lower()
    if DB.delete_custom_cmd(name):
        await update.effective_message.reply_text(
            f"🗑️ Deleted <code>/{html.escape(name)}</code>.", parse_mode=ParseMode.HTML
        )
    else:
        await update.effective_message.reply_text(
            f"ℹ️ Command <code>/{html.escape(name)}</code> not found.", parse_mode=ParseMode.HTML
        )


async def listcmds_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    cmds = DB.list_custom_cmds()
    lines = [TypographyEngine.header("CUSTOM COMMANDS", "⚙️", "double")]
    if not cmds:
        lines.append("No custom commands configured.")
    else:
        for row in cmds:
            preview = row["response_text"][:40].replace("\n", " ")
            lines.append(f"• <code>/{html.escape(row['cmd_name'])}</code> → {html.escape(preview)}")
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def resetuser_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    uid, _ = await resolve_target_user(update, context, arg_index=0)
    if uid is None:
        await update.effective_message.reply_text(
            "Usage: <code>/resetuser &lt;@user|id|me&gt;</code>", parse_mode=ParseMode.HTML
        )
        return
    if DB.reset_user_stats(uid):
        await update.effective_message.reply_text(
            f"🔄 Reset stats &amp; balance for <code>{uid}</code>.", parse_mode=ParseMode.HTML
        )
    else:
        await update.effective_message.reply_text(f"ℹ️ No record for <code>{uid}</code>.", parse_mode=ParseMode.HTML)


async def userinfo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    uid, _ = await resolve_target_user(update, context, arg_index=0)
    if uid is None:
        await update.effective_message.reply_text(
            "Usage: <code>/userinfo &lt;@user|id|me&gt;</code>", parse_mode=ParseMode.HTML
        )
        return
    row = DB.get_user(uid)
    if not row:
        await update.effective_message.reply_text(f"ℹ️ User <code>{uid}</code> not found.", parse_mode=ParseMode.HTML)
        return
    rank, _, _ = get_rank_info(int(row["coins"]))
    op_flag = "Yes" if DB.is_operator(uid) else "No"
    ban_flag = "Yes" if row["banned"] else "No"
    await update.effective_message.reply_text(
        f"{TypographyEngine.header('USER INSPECTOR', '🔍', 'double')}\n"
        f"🆔 <b>ID:</b> <code>{row['user_id']}</code>\n"
        f"👤 <b>Name:</b> {html.escape(row['full_name'] or 'N/A')} (@{html.escape(row['username'] or 'none')})\n"
        f"🏅 <b>Rank:</b> {rank}\n"
        f"🪙 <b>Coins:</b> <code>{int(row['coins']):,}</code>  |  🤝 <b>Referrals:</b> <code>{row['referrals'] or 0}</code>\n"
        f"🏆 <b>W/L:</b> <code>{row['wins']}/{row['losses']}</code>  |  🔑 <b>Op:</b> <code>{op_flag}</code>  |  🚫 <b>Ban:</b> <code>{ban_flag}</code>",
        parse_mode=ParseMode.HTML,
    )


async def ban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    uid, _ = await resolve_target_user(update, context, arg_index=0)
    if uid is None or uid == OWNER_CHAT_ID:
        await update.effective_message.reply_text("❌ Invalid target user.")
        return
    DB.set_banned(uid, True)
    await update.effective_message.reply_text(f"🚫 Banned <code>{uid}</code>.", parse_mode=ParseMode.HTML)


async def unban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    uid, _ = await resolve_target_user(update, context, arg_index=0)
    if uid is None:
        await update.effective_message.reply_text("❌ Invalid target user.")
        return
    DB.set_banned(uid, False)
    await update.effective_message.reply_text(f"✅ Unbanned <code>{uid}</code>.", parse_mode=ParseMode.HTML)


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await panel_cmd(update, context)


async def chats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    chats = DB.get_chats()
    lines = [TypographyEngine.header("TRACKED CHATS & CHANNELS", "🌐", "double")]
    if not chats:
        lines.append("No chats tracked yet.")
    else:
        for ch in chats[:30]:
            uname = f"@{ch['username']}" if ch["username"] else "private"
            lines.append(
                f"• [{ch['chat_type']}] <b>{html.escape(ch['title'])}</b> "
                f"(<code>{ch['chat_id']}</code> | {html.escape(uname)})"
            )
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def flushgames_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    cleared = DB.flush_all_games()
    await update.effective_message.reply_text(
        f"🧹 Flushed <code>{cleared}</code> active game sessions.", parse_mode=ParseMode.HTML
    )


async def leavechat_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    if not context.args or not context.args[0].lstrip("-").isdigit():
        await update.effective_message.reply_text(
            "Usage: <code>/leavechat &lt;chat_id&gt;</code>", parse_mode=ParseMode.HTML
        )
        return
    cid = int(context.args[0])
    try:
        await context.bot.leave_chat(cid)
        DB.remove_chat(cid)
        await update.effective_message.reply_text(f"👋 Left chat <code>{cid}</code>.", parse_mode=ParseMode.HTML)
    except TelegramError as exc:
        await update.effective_message.reply_text(f"❌ Failed: {html.escape(str(exc))}", parse_mode=ParseMode.HTML)


async def backup_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_owner(update.effective_user.id):
        return
    if not os.path.exists(DB_PATH):
        await update.effective_message.reply_text("❌ Database file not found.")
        return
    with open(DB_PATH, "rb") as db_file:
        await context.bot.send_document(
            chat_id=OWNER_CHAT_ID,
            document=db_file,
            filename=os.path.basename(DB_PATH),
            caption="💾 Arcade Vault SQLite Backup",
        )


# ==============================================================================
# 16 ANTI-LOOPHOLE ANIMATED ARCADE GAMES
# ==============================================================================

TRIVIA_BANK: List[Dict[str, Any]] = [
    {"q": "Which Python keyword defines an async coroutine?", "a": "async", "hint": "5 letters"},
    {"q": "What HTTP status code means Too Many Requests?", "a": "429", "hint": "4xx code"},
    {"q": "Which SQL clause filters grouped rows after GROUP BY?", "a": "having", "hint": "Starts with H"},
    {"q": "What data structure uses LIFO (Last-In, First-Out)?", "a": "stack", "hint": "Opposite of queue"},
    {"q": "Which default port does HTTPS use?", "a": "443", "hint": "Three digits"},
    {"q": "What does API stand for?", "a": "application programming interface", "hint": "3 words"},
    {"q": "Which planet is known as the Red Planet?", "a": "mars", "hint": "4 letters"},
    {"q": "What is the chemical symbol for Gold?", "a": "au", "hint": "2 letters"},
]


async def _send_or_edit(
    target: Any,
    text: str,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
    is_callback: bool = False,
) -> Any:
    if is_callback:
        await safe_edit_text(target, text, reply_markup=reply_markup)
        return target
    return await target.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=reply_markup)


def _check_and_resolve_wager(
    user_id: int, override_token: Optional[str] = None
) -> Tuple[bool, int, int]:
    """Return (can_afford, wager, balance)."""
    wager, bal, _ = DB.get_effective_wager(user_id, override_token)
    if bal < MIN_WAGER or bal < wager:
        return False, wager, bal
    return True, wager, bal


async def _insufficient_msg(target_msg: Any, wager: int, bal: int, is_callback: bool) -> None:
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                InlineKeyboardButton("🎁 Daily Bonus", callback_data="menu:daily"),
            ],
            [
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"❌ <b>Insufficient Coins!</b>\n"
        f"Need <code>{wager:,}</code> 🪙 (Your Balance: <code>{bal:,}</code> 🪙).\n"
        f"Lower your bet or claim <code>/daily</code> / <code>/work</code>!",
        reply_markup=kb,
        is_callback=is_callback,
    )


# --- 1. Dice Duel ---

async def play_dice(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return

        faces = ["⚀", "⚁", "⚂", "⚃", "⚄", "⚅"]
        msg = await _send_or_edit(
            target_msg,
            f"🎲 <b>DICE DUEL ({wager:,} 🪙)</b>\n{TypographyEngine.divider('spark')}\nShaking cup... 🎲 ▫️ 🎲",
            is_callback=is_callback,
        )
        for frame_text in ("Rolling... ⚂ ▫️ ⚄", "Bouncing... ⚅ ▫️ ⚁"):
            await asyncio.sleep(0.28)
            await safe_edit_text(
                msg, f"🎲 <b>DICE DUEL ({wager:,} 🪙)</b>\n{TypographyEngine.divider('spark')}\n{frame_text}"
            )
        await asyncio.sleep(0.28)

        p_roll = random.randint(1, 6)
        b_roll = random.randint(1, 6)
        if p_roll > b_roll:
            new_bal = DB.record_game_result(chat_id, user_id, wager, True)
            outcome = f"🏆 <b>YOU WIN!</b> (+{wager:,} 🪙)"
        elif p_roll < b_roll:
            new_bal = DB.record_game_result(chat_id, user_id, -wager, False)
            outcome = f"💀 <b>BOT WINS!</b> (-{wager:,} 🪙)"
        else:
            new_bal = DB.record_game_result(chat_id, user_id, 0, None)
            outcome = "🤝 <b>DRAW!</b> (0 🪙)"

        rank, _, _ = get_rank_info(new_bal)
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('DICE DUEL RESULT', '🎲', 'double')}\n"
            f"👤 You: {faces[p_roll - 1]} <b>{p_roll}</b>  vs  🤖 Bot: {faces[b_roll - 1]} <b>{b_roll}</b>\n"
            f"{outcome}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
            reply_markup=post_game_keyboard("dice"),
        )


async def dice_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await play_dice(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)


# --- 2. Slots Jackpot ---

async def play_slots(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return

        symbols = ["7️⃣", "👑", "💎", "🔔", "🍒"]
        msg = await _send_or_edit(
            target_msg,
            f"🎰 <b>SLOTS JACKPOT ({wager:,} 🪙)</b>\n[ 🍒 | 🔔 | 💎 ]\n⚡ Spinning...",
            is_callback=is_callback,
        )
        for reel in ("[ 💎 | 👑 | 7️⃣ ]\n⚡ Reel 1 locking...", "[ 7️⃣ | 🍒 | 👑 ]\n⚡ Reel 2 locking..."):
            await asyncio.sleep(0.28)
            await safe_edit_text(msg, f"🎰 <b>SLOTS JACKPOT ({wager:,} 🪙)</b>\n{reel}")
        await asyncio.sleep(0.28)

        r1, r2, r3 = random.choices(symbols, weights=[10, 15, 20, 25, 30], k=3)
        if r1 == r2 == r3:
            mult = 8 if r1 == "7️⃣" else 5
            payout = wager * mult
            new_bal = DB.record_game_result(chat_id, user_id, payout, True)
            status = f"💥 <b>TRIPLE JACKPOT ({mult}x)!</b> (+{payout:,} 🪙)"
        elif r1 == r2 or r2 == r3 or r1 == r3:
            payout = wager
            new_bal = DB.record_game_result(chat_id, user_id, payout, True)
            status = f"✨ <b>DOUBLE MATCH!</b> (+{payout:,} 🪙)"
        else:
            new_bal = DB.record_game_result(chat_id, user_id, -wager, False)
            status = f"💨 <b>NO MATCH</b> (-{wager:,} 🪙)"

        rank, _, _ = get_rank_info(new_bal)
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('SLOTS JACKPOT', '🎰', 'double')}\n"
            f"╔══════════════╗\n   {r1}  |  {r2}  |  {r3}\n╚══════════════╝\n"
            f"{status}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
            reply_markup=post_game_keyboard("slots"),
        )


async def slots_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await play_slots(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)


# --- 3. Coin Flip ---

async def start_flip(target_msg: Any, user_id: int, is_callback: bool = False) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🪙 Heads", callback_data=f"flip:{user_id}:heads"),
                InlineKeyboardButton("🦅 Tails", callback_data=f"flip:{user_id}:tails"),
            ],
            [
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('ANIMATED COIN FLIP', '🪙', 'double')}\n"
        f"Bet: <code>{wager:,}</code> 🪙 — Pick a side:",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def flip_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_flip(update.effective_message, update.effective_user.id)


# --- 4. Rock-Paper-Scissors Arena ---

async def start_rps(target_msg: Any, user_id: int, is_callback: bool = False) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✊ Rock", callback_data=f"rps:{user_id}:rock"),
                InlineKeyboardButton("✋ Paper", callback_data=f"rps:{user_id}:paper"),
                InlineKeyboardButton("✌️ Scissors", callback_data=f"rps:{user_id}:scissors"),
            ],
            [
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('RPS ARENA', '⚔️', 'double')}\n"
        f"Bet: <code>{wager:,}</code> 🪙 — Choose your move:",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def rps_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_rps(update.effective_message, update.effective_user.id)


# --- 5. Bomb Defuse (ANTI-LOOPHOLE: Cash Out locked until >=1 safe wire cut!) ---

def _bomb_keyboard(user_id: int, cut_wires: List[int]) -> InlineKeyboardMarkup:
    colors = {1: "🔴 Wire 1", 2: "🔵 Wire 2", 3: "🟢 Wire 3", 4: "🟡 Wire 4"}
    btns = []
    for idx in (1, 2, 3, 4):
        if idx in cut_wires:
            btns.append(InlineKeyboardButton(f"✂️ {idx}", callback_data="bomb:noop"))
        else:
            btns.append(InlineKeyboardButton(colors[idx], callback_data=f"bomb:{user_id}:cut:{idx}"))
    rows = [btns[:2], btns[2:]]
    if len(cut_wires) >= 1:
        rows.append([InlineKeyboardButton("💰 Defuse & Cash Out", callback_data=f"bomb:{user_id}:cashout")])
    else:
        rows.append([InlineKeyboardButton("🔒 Cut at least 1 wire to unlock Cash Out", callback_data="bomb:locked")])
    return InlineKeyboardMarkup(rows)


async def start_bomb(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        DB.adjust_coins(user_id, -wager)
        payload = {"bomb_wire": random.randint(1, 4), "cut": [], "wager": wager, "pot": wager}
        DB.set_active_game(chat_id, user_id, "bomb", payload)
        await _send_or_edit(
            target_msg,
            f"{TypographyEngine.header('BOMB DEFUSE', '💣', 'double')}\n"
            f"4 wires, 1 triggers detonation! Cut at least 1 safe wire to unlock Cash Out.\n"
            f"🎯 <b>Bet:</b> <code>{wager:,}</code> 🪙  |  💵 <b>Current Pot:</b> <code>{payload['pot']:,}</code> 🪙",
            reply_markup=_bomb_keyboard(user_id, []),
            is_callback=is_callback,
        )


async def bomb_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await start_bomb(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)


# --- 6. Number Hunt ---

async def start_hunt(target_msg: Any, chat_id: int, user_id: int, is_callback: bool = False) -> None:
    secret = random.randint(1, 50)
    DB.set_active_game(chat_id, user_id, "hunt", {"secret": secret, "attempts": 0, "max_attempts": 6})
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('NUMBER HUNT (1–50)', '🔢', 'double')}\n"
        f"I picked a secret number between <b>1</b> and <b>50</b>.\n"
        f"Reply in chat with a number! (6 attempts) — Reward: <b>+150</b> 🪙",
        reply_markup=back_nav_keyboard(),
        is_callback=is_callback,
    )


async def hunt_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_hunt(update.effective_message, update.effective_chat.id, update.effective_user.id)


# --- 7. Trivia Blitz ---

async def start_trivia(target_msg: Any, chat_id: int, user_id: int, is_callback: bool = False) -> None:
    item = random.choice(TRIVIA_BANK)
    DB.set_active_game(chat_id, user_id, "trivia", {"answer": item["a"], "question": item["q"]})
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('TRIVIA BLITZ', '🧠', 'double')}\n"
        f"❓ <b>Question:</b> {html.escape(item['q'])}\n"
        f"💡 <i>Hint: {html.escape(item['hint'])}</i>\n\n"
        f"Reply in chat with your answer to win <b>+120</b> 🪙!",
        reply_markup=back_nav_keyboard(),
        is_callback=is_callback,
    )


async def trivia_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_trivia(update.effective_message, update.effective_chat.id, update.effective_user.id)


# --- 8. High-Low Roll (ANTI-LOOPHOLE: Cash Out locked until streak >= 1!) ---

def _highlow_keyboard(user_id: int, streak: int) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton("📈 Higher", callback_data=f"highlow:{user_id}:high"),
            InlineKeyboardButton("📉 Lower", callback_data=f"highlow:{user_id}:low"),
        ]
    ]
    if streak >= 1:
        rows.append([InlineKeyboardButton("💰 Cash Out", callback_data=f"highlow:{user_id}:cashout")])
    else:
        rows.append([InlineKeyboardButton("🔒 Win 1 round to unlock Cash Out", callback_data="highlow:locked")])
    return InlineKeyboardMarkup(rows)


async def start_highlow(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        DB.adjust_coins(user_id, -wager)
        current = random.randint(1, 100)
        payload = {"current": current, "streak": 0, "wager": wager, "pot": wager}
        DB.set_active_game(chat_id, user_id, "highlow", payload)
        await _send_or_edit(
            target_msg,
            f"{TypographyEngine.header('HIGH-LOW ROLL', '📈', 'double')}\n"
            f"🎲 Current Number (1–100): <b>{current}</b>\n"
            f"💵 Pot: <code>{payload['pot']:,}</code> 🪙  |  🔥 Streak: <code>0</code>\n"
            f"Predict Higher or Lower! (Cash Out unlocks after 1 win)",
            reply_markup=_highlow_keyboard(user_id, 0),
            is_callback=is_callback,
        )


async def highlow_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await start_highlow(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)


# --- 9. Mines 3x3 Grid (ANTI-LOOPHOLE: Cash Out locked until >= 1 gem uncovered!) ---

def _mines_keyboard(
    user_id: int, revealed: List[int], mines: List[int], ended: bool = False
) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    for r in range(3):
        btn_row: List[InlineKeyboardButton] = []
        for c in range(3):
            idx = r * 3 + c
            if idx in revealed:
                label = "💣" if idx in mines else "💎"
                cb = "mines:noop"
            elif ended and idx in mines:
                label = "💣"
                cb = "mines:noop"
            else:
                label = "🟦"
                cb = "mines:noop" if ended else f"mines:{user_id}:pick:{idx}"
            btn_row.append(InlineKeyboardButton(label, callback_data=cb))
        rows.append(btn_row)
    if not ended:
        if len(revealed) >= 1:
            rows.append([InlineKeyboardButton("💰 Cash Out", callback_data=f"mines:{user_id}:cashout")])
        else:
            rows.append([InlineKeyboardButton("🔒 Find 1 gem to unlock Cash Out", callback_data="mines:locked")])
    else:
        rows.append(
            [
                InlineKeyboardButton("🔁 Play Again", callback_data="game:mines"),
                InlineKeyboardButton("💰 Bet", callback_data="menu:bet"),
            ]
        )
        rows.append(
            [
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ]
        )
    return InlineKeyboardMarkup(rows)


async def start_mines(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        DB.adjust_coins(user_id, -wager)
        mines = random.sample(range(9), 2)
        payload = {"mines": mines, "revealed": [], "wager": wager, "pot": wager}
        DB.set_active_game(chat_id, user_id, "mines", payload)
        await _send_or_edit(
            target_msg,
            f"{TypographyEngine.header('MINES 3x3 GRID', '💎', 'double')}\n"
            f"2 hidden mines, 7 gems. Uncover at least 1 gem to unlock Cash Out!\n"
            f"💵 Pot: <code>{payload['pot']:,}</code> 🪙",
            reply_markup=_mines_keyboard(user_id, [], mines, ended=False),
            is_callback=is_callback,
        )


async def mines_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await start_mines(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)


# --- 10. Lucky Wheel ---

async def play_wheel(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return

        wheel_frames = [
            f"🎡 <b>LUCKY WHEEL ({wager:,} 🪙)</b>\n⬆️ [ 💎 | 🪙 | 💀 | 🔥 ]\nSpinning fast...",
            f"🎡 <b>LUCKY WHEEL ({wager:,} 🪙)</b>\n⬆️ [ 🔥 | 👑 | 💎 | 🛡️ ]\nSpinning...",
            f"🎡 <b>LUCKY WHEEL ({wager:,} 🪙)</b>\n⬆️ [ 👑 | 🛡️ | 🪙 | 💀 ]\nSlowing down...",
        ]
        msg = await _send_or_edit(target_msg, wheel_frames[0], is_callback=is_callback)
        for frame in wheel_frames[1:]:
            await asyncio.sleep(0.28)
            await safe_edit_text(msg, frame)
        await asyncio.sleep(0.28)

        slices = [
            ("👑 JACKPOT (4x)", wager * 3, True),
            ("💎 BONUS (2x)", wager, True),
            ("🛡️ SHIELD (0x)", 0, None),
            ("🪙 MINI WIN (+50%)", max(10, wager // 2), True),
            ("💀 PENALTY (-100%)", -wager, False),
        ]
        label, delta, won = random.choice(slices)
        new_bal = DB.record_game_result(chat_id, user_id, delta, won)
        rank, _, _ = get_rank_info(new_bal)
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('LUCKY WHEEL RESULT', '🎡', 'double')}\n"
            f"🎯 Landed On: <b>{label}</b> (<code>{delta:+,}</code> 🪙)\n"
            f"💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
            reply_markup=post_game_keyboard("wheel"),
        )


async def wheel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await play_wheel(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)


# --- 11. Vault Lock ---

async def start_vault(target_msg: Any, user_id: int, is_callback: bool = False) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🔐 Tumbler 1", callback_data=f"vault:{user_id}:1"),
                InlineKeyboardButton("🔐 Tumbler 2", callback_data=f"vault:{user_id}:2"),
            ],
            [
                InlineKeyboardButton("🔐 Tumbler 3", callback_data=f"vault:{user_id}:3"),
                InlineKeyboardButton("🔐 Tumbler 4", callback_data=f"vault:{user_id}:4"),
            ],
            [
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('VAULT LOCK CRACKER', '🔐', 'double')}\n"
        f"Bet: <code>{wager:,}</code> 🪙 — Pick the winning tumbler (4x payout!):",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def vault_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_vault(update.effective_message, update.effective_user.id)


# --- 12. Math Sprint ---

async def start_math(target_msg: Any, chat_id: int, user_id: int, is_callback: bool = False) -> None:
    a = random.randint(12, 48)
    b = random.randint(4, 19)
    op = random.choice(["+", "-", "*"])
    if op == "+":
        ans = a + b
    elif op == "-":
        ans = a - b
    else:
        a = random.randint(4, 15)
        ans = a * b
    expr = f"{a} {op} {b}"
    DB.set_active_game(chat_id, user_id, "math", {"answer": ans, "expr": expr})
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('MATH SPRINT', '➕', 'double')}\n"
        f"🧮 Solve: <code>{expr} = ?</code>\n\n"
        f"Reply in chat with the number to win <b>+100</b> 🪙!",
        reply_markup=back_nav_keyboard(),
        is_callback=is_callback,
    )


async def math_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_math(update.effective_message, update.effective_chat.id, update.effective_user.id)


# --- 13. Blackjack 21 (NEW!) ---

def _bj_value(cards: List[int]) -> int:
    total = sum(cards)
    aces = cards.count(11)
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    return total


def _bj_card_str(cards: List[int]) -> str:
    labels = {11: "A", 10: "10/K/Q/J"}
    return " ".join(f"[{labels.get(c, str(c)) if c == 11 else c}]" for c in cards)


def _bj_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🃏 Hit", callback_data=f"bj:{user_id}:hit"),
                InlineKeyboardButton("✋ Stand", callback_data=f"bj:{user_id}:stand"),
            ]
        ]
    )


async def start_bj(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        DB.adjust_coins(user_id, -wager)
        deck = [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 11]
        player = [random.choice(deck), random.choice(deck)]
        dealer = [random.choice(deck), random.choice(deck)]
        p_val = _bj_value(player)
        if p_val == 21:
            payout = int(wager * 2.5)
            new_bal = DB.record_game_result(chat_id, user_id, payout, True, net_score_delta=payout - wager)
            await _send_or_edit(
                target_msg,
                f"{TypographyEngine.header('BLACKJACK 21!', '🃏', 'double')}\n"
                f"👤 Your Hand: {_bj_card_str(player)} (<b>21</b>)\n"
                f"💥 <b>NATURAL BLACKJACK (2.5x)!</b> (+{payout - wager:,} net 🪙)\n"
                f"💰 Balance: <code>{new_bal:,}</code> 🪙",
                reply_markup=post_game_keyboard("bj"),
                is_callback=is_callback,
            )
            return
        DB.set_active_game(
            chat_id, user_id, "bj", {"player": player, "dealer": dealer, "wager": wager}
        )
        await _send_or_edit(
            target_msg,
            f"{TypographyEngine.header('BLACKJACK 21', '🃏', 'double')}\n"
            f"Bet: <code>{wager:,}</code> 🪙\n"
            f"👤 Your Hand: {_bj_card_str(player)} (<b>{p_val}</b>)\n"
            f"🤖 Dealer Shows: [{dealer[0]}] [❓]",
            reply_markup=_bj_keyboard(user_id),
            is_callback=is_callback,
        )


async def bj_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await start_bj(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)


# --- 14. Crash Rocket (NEW! Anti-Loophole: Cash Out locked until >= 1 boost!) ---

CRASH_STEPS = [1.0, 1.35, 1.8, 2.5, 3.8, 6.0, 10.0]


def _crash_keyboard(user_id: int, step: int) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton("🚀 Boost Higher!", callback_data=f"crash:{user_id}:boost")]]
    if step >= 1:
        rows.append([InlineKeyboardButton("💰 Eject & Cash Out", callback_data=f"crash:{user_id}:cashout")])
    else:
        rows.append([InlineKeyboardButton("🔒 Boost at least once to Cash Out", callback_data="crash:locked")])
    return InlineKeyboardMarkup(rows)


async def start_crash(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        DB.adjust_coins(user_id, -wager)
        payload = {"step": 0, "wager": wager, "pot": wager}
        DB.set_active_game(chat_id, user_id, "crash", payload)
        await _send_or_edit(
            target_msg,
            f"{TypographyEngine.header('CRASH ROCKET', '🚀', 'double')}\n"
            f"Bet: <code>{wager:,}</code> 🪙  |  Multiplier: <b>1.0x</b>\n"
            f"🚀 Tap <b>Boost Higher</b> to multiply your pot before the rocket explodes!",
            reply_markup=_crash_keyboard(user_id, 0),
            is_callback=is_callback,
        )


async def crash_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await start_crash(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)


# --- 15. Penalty Shootout (NEW!) ---

async def start_penalty(target_msg: Any, user_id: int, is_callback: bool = False) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("⬅️ Left", callback_data=f"pen:{user_id}:left"),
                InlineKeyboardButton("⬆️ Center", callback_data=f"pen:{user_id}:center"),
                InlineKeyboardButton("➡️ Right", callback_data=f"pen:{user_id}:right"),
            ],
            [
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('PENALTY SHOOTOUT', '⚽', 'double')}\n"
        f"Bet: <code>{wager:,}</code> 🪙 — Beat the goalkeeper to win <b>1.5x</b>!\n"
        f"🥅 Pick where to shoot:",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def penalty_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_penalty(update.effective_message, update.effective_user.id)


# --- 16. Mystery Box (NEW!) ---

async def start_box(target_msg: Any, user_id: int, is_callback: bool = False) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🎁 Box 1", callback_data=f"box:{user_id}:1"),
                InlineKeyboardButton("🎁 Box 2", callback_data=f"box:{user_id}:2"),
                InlineKeyboardButton("🎁 Box 3", callback_data=f"box:{user_id}:3"),
            ],
            [
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('MYSTERY BOX', '🎁', 'double')}\n"
        f"Bet: <code>{wager:,}</code> 🪙 — 1 box is empty, 1 has Silver (1.5x), 1 has Gold (3x)!",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def box_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_box(update.effective_message, update.effective_user.id)


# ==============================================================================
# STATEFUL TEXT-REPLY GAME HANDLER & CUSTOM COMMANDS
# ==============================================================================

async def active_text_game_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    user_id = update.effective_user.id
    if DB.is_banned(user_id):
        return
    text = (update.effective_message.text or "").strip()
    if not text:
        return

    chat_id = update.effective_chat.id

    # Handle pending custom bet input (for Cartoon Item Bet or /bet custom)
    pending_bet = PENDING_CUSTOM_BET.get(user_id)
    if pending_bet and pending_bet.get("chat_id") == chat_id:
        clean_num = text.replace(",", "").strip().lower()
        if clean_num in ("cancel", "stop", "exit"):
            PENDING_CUSTOM_BET.pop(user_id, None)
            await update.effective_message.reply_text("❌ Custom bet cancelled.")
            return
        if clean_num.isdigit():
            amount = int(clean_num)
            PENDING_CUSTOM_BET.pop(user_id, None)
            mode = pending_bet.get("mode")
            if mode == "global_bet":
                if amount < MIN_WAGER:
                    await update.effective_message.reply_text(f"❌ Minimum bet is <code>{MIN_WAGER}</code> 🪙.", parse_mode=ParseMode.HTML)
                    return
                DB.set_user_bet(user_id, str(amount))
                wager, bal, label = DB.get_effective_wager(user_id)
                await update.effective_message.reply_text(
                    f"✅ Custom bet set to <code>{wager:,}</code> 🪙! (Wallet: <code>{bal:,}</code> 🪙)",
                    parse_mode=ParseMode.HTML,
                    reply_markup=build_bet_keyboard(user_id),
                )
                return
            if mode == "cbet_room":
                room_id = pending_bet.get("room_id", "")
                await place_cartoon_bet_amount(
                    update.effective_message,
                    context.bot,
                    room_id,
                    user_id,
                    update.effective_user.first_name,
                    amount,
                    is_reply_msg=True,
                )
                return

    active = DB.get_active_game(chat_id, user_id)
    if not active:
        return
    game_type, payload = active

    if game_type == "hunt":
        if not text.lstrip("-").isdigit():
            return
        guess = int(text)
        secret = int(payload["secret"])
        attempts = int(payload["attempts"]) + 1
        max_attempts = int(payload["max_attempts"])
        if guess == secret:
            DB.clear_active_game(chat_id, user_id)
            new_bal = DB.record_game_result(chat_id, user_id, 150, True)
            await update.effective_message.reply_text(
                f"🎯 <b>BULLSEYE!</b> Found <code>{secret}</code> in {attempts} tries!\n"
                f"🏆 +150 🪙  |  💰 Balance: <code>{new_bal:,}</code>",
                parse_mode=ParseMode.HTML,
                reply_markup=post_game_keyboard("hunt"),
            )
            return
        if attempts >= max_attempts:
            DB.clear_active_game(chat_id, user_id)
            DB.record_game_result(chat_id, user_id, 0, False)
            await update.effective_message.reply_text(
                f"💀 <b>Out of attempts!</b> Secret number was <code>{secret}</code>.",
                parse_mode=ParseMode.HTML,
                reply_markup=post_game_keyboard("hunt"),
            )
            return
        payload["attempts"] = attempts
        DB.set_active_game(chat_id, user_id, "hunt", payload)
        hint = "📈 Go <b>HIGHER</b>!" if guess < secret else "📉 Go <b>LOWER</b>!"
        await update.effective_message.reply_text(
            f"{hint} (Attempt <code>{attempts}/{max_attempts}</code>)", parse_mode=ParseMode.HTML
        )

    elif game_type == "trivia":
        expected = str(payload["answer"]).lower().strip()
        DB.clear_active_game(chat_id, user_id)
        if text.lower() == expected:
            new_bal = DB.record_game_result(chat_id, user_id, 120, True)
            await update.effective_message.reply_text(
                f"🧠 <b>CORRECT!</b> (+120 🪙)\n💰 Balance: <code>{new_bal:,}</code>",
                parse_mode=ParseMode.HTML,
                reply_markup=post_game_keyboard("trivia"),
            )
        else:
            DB.record_game_result(chat_id, user_id, 0, False)
            await update.effective_message.reply_text(
                f"❌ Answer was: <code>{html.escape(expected)}</code>.",
                parse_mode=ParseMode.HTML,
                reply_markup=post_game_keyboard("trivia"),
            )

    elif game_type == "math":
        if not text.lstrip("-").isdigit():
            return
        DB.clear_active_game(chat_id, user_id)
        if int(text) == int(payload["answer"]):
            new_bal = DB.record_game_result(chat_id, user_id, 100, True)
            await update.effective_message.reply_text(
                f"⚡ <b>SOLVED!</b> (+100 🪙)\n💰 Balance: <code>{new_bal:,}</code>",
                parse_mode=ParseMode.HTML,
                reply_markup=post_game_keyboard("math"),
            )
        else:
            DB.record_game_result(chat_id, user_id, 0, False)
            await update.effective_message.reply_text(
                f"❌ Wrong! <code>{payload['expr']} = {payload['answer']}</code>.",
                parse_mode=ParseMode.HTML,
                reply_markup=post_game_keyboard("math"),
            )


async def custom_command_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    text = (update.effective_message.text or "").strip()
    if not text.startswith("/"):
        return
    cmd = text.split()[0].lstrip("/").split("@")[0].lower()
    resp = DB.get_custom_cmd(cmd)
    if resp is not None:
        await update.effective_message.reply_text(html.escape(resp), parse_mode=ParseMode.HTML)



# ==============================================================================
# V4 UPGRADE: PERMISSION CHECKER, LIVE AVIATOR, GROUP PARTY GAMES, ROULETTE & PLINKO
# ==============================================================================

def build_party_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🎪 Cartoon Item Bet (2+ Players)", callback_data="game:itembet"),
            ],
            [
                InlineKeyboardButton("✈️ Live Aviator (Group/Solo)", callback_data="game:aviator"),
            ],
            [
                InlineKeyboardButton("🎰 Group Jackpot Pot", callback_data="game:pot"),
                InlineKeyboardButton("🎲 Group Dice Royale", callback_data="game:gdice"),
            ],
            [
                InlineKeyboardButton("⚡ Group Reflex Race", callback_data="game:race"),
            ],
            [
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )


async def _build_permissions_report(context: ContextTypes.DEFAULT_TYPE) -> str:
    """Inspect bot's actual admin permissions across all tracked groups & channels."""
    chats = DB.get_chats(["group", "supergroup", "channel"])
    lines = [TypographyEngine.header("BOT PERMISSIONS CHECK", "🔍", "double")]
    if not chats:
        lines.append("No groups or channels tracked yet. Add the bot to a group/channel first.")
        return "\n".join(lines)

    ready_count = 0
    for row in chats[:20]:
        cid = int(row["chat_id"])
        title = html.escape(str(row["title"])[:22])
        ctype = str(row["chat_type"])
        try:
            member = await context.bot.get_chat_member(cid, context.bot.id)
            if isinstance(member, ChatMemberAdministrator):
                p_prom = "✅" if getattr(member, "can_promote_members", False) else "❌"
                p_del = "✅" if getattr(member, "can_delete_messages", False) else "❌"
                p_ban = "✅" if getattr(member, "can_restrict_members", False) else "❌"
                p_pin = "✅" if getattr(member, "can_pin_messages", False) else "❌"
                p_inv = "✅" if getattr(member, "can_invite_users", False) else "❌"
                p_post = "✅" if getattr(member, "can_post_messages", False) else "❌"
                if getattr(member, "can_promote_members", False):
                    ready_count += 1
                if ctype == "channel":
                    flags = f"Promote:{p_prom} Post:{p_post} Del:{p_del} Inv:{p_inv}"
                else:
                    flags = f"Promote:{p_prom} Ban:{p_ban} Del:{p_del} Pin:{p_pin} Inv:{p_inv}"
                lines.append(f"🟢 <b>{title}</b> [<code>{ctype}</code>]\n   └ {flags}")
            else:
                lines.append(f"🔴 <b>{title}</b> [<code>{ctype}</code>] — Not Admin")
        except TelegramError as exc:
            lines.append(f"⚠️ <b>{title}</b> — {html.escape(str(exc)[:45])}")

    lines.insert(1, f"📊 <b>Checked:</b> <code>{len(chats)}</code>  |  ⚡ <b>Promote-Ready:</b> <code>{ready_count}</code>\n")
    return "\n".join(lines)


async def checkperms_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if not is_authorized_operator(update.effective_user.id):
        return
    wait_msg = await update.effective_message.reply_text(
        "🔍 Scanning bot permissions across tracked groups &amp; channels...",
        parse_mode=ParseMode.HTML,
    )
    report = await _build_permissions_report(context)
    await safe_edit_text(wait_msg, report, reply_markup=build_owner_panel_keyboard())


# --- LIVE REAL-TIME AVIATOR (SOLO + GROUP MULTIPLAYER) ---

def _generate_aviator_crash_point() -> float:
    """Weighted crash multiplier (1.15x to 12.0x) with fair house edge."""
    r = random.random()
    if r < 0.26:
        return round(random.uniform(1.12, 1.45), 2)
    if r < 0.62:
        return round(random.uniform(1.50, 2.60), 2)
    if r < 0.86:
        return round(random.uniform(2.70, 5.20), 2)
    return round(random.uniform(5.50, 12.00), 2)


def _aviator_flight_text(session: Dict[str, Any]) -> str:
    mult = float(session["multiplier"])
    status = session["status"]
    players: Dict[int, Dict[str, Any]] = session["players"]
    cashed: Dict[int, Dict[str, Any]] = session["cashed"]

    if status == "lobby":
        secs = int(session.get("countdown", 8))
        p_list = (
            "\n".join(
                f"• {html.escape(p['name'])} — <code>{p['wager']:,}</code> 🪙"
                for p in players.values()
            )
            or "<i>Waiting for players...</i>"
        )
        return (
            f"{TypographyEngine.header('LIVE AVIATOR LOBBY', '✈️', 'double')}\n"
            f"⏱️ <b>Takeoff in:</b> <code>{secs}s</code>\n"
            f"👥 <b>Passengers ({len(players)}):</b>\n{p_list}\n\n"
            f"Tap <b>Join Flight</b> to board with your bet before takeoff!"
        )

    step = int(session.get("tick", 0))
    runway = "═" * min(step, 10) + "✈️" + "·" * max(0, 10 - step)
    lines = [
        TypographyEngine.header("LIVE AVIATOR FLIGHT", "✈️", "double"),
        f"🛫 <code>[{runway}]</code>",
        f"📈 <b>MULTIPLIER:</b> <code>{mult:.2f}x</code>",
        TypographyEngine.divider("spark"),
    ]
    if status == "crashed":
        lines[0] = TypographyEngine.header(f"FLEW AWAY AT {mult:.2f}x!", "💥", "double")
        lines[1] = "💨 <code>[══════════💥]</code>"

    if cashed:
        lines.append("<b>💰 Cashed Out Winners:</b>")
        for c in cashed.values():
            lines.append(
                f"• ✅ {html.escape(c['name'])} @ <b>{c['mult']:.2f}x</b> (+{c['payout']:,} 🪙)"
            )
    still_in = [p for uid, p in players.items() if uid not in cashed]
    if still_in:
        label = "<b>💀 Crashed Onboard:</b>" if status == "crashed" else "<b>🔥 Still Flying:</b>"
        lines.append(label)
        for p in still_in[:10]:
            est = int(p["wager"] * mult)
            if status == "crashed":
                lines.append(f"• 💥 {html.escape(p['name'])} (-{p['wager']:,} 🪙)")
            else:
                lines.append(f"• ✈️ {html.escape(p['name'])} (Pot: <code>{est:,}</code> 🪙)")
    return "\n".join(lines)


def _aviator_keyboard(chat_id: int, status: str) -> InlineKeyboardMarkup:
    if status == "lobby":
        return InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("🎟️ Join Flight (My Bet)", callback_data=f"avi:{chat_id}:join"),
                    InlineKeyboardButton("🛫 Launch Now", callback_data=f"avi:{chat_id}:launch"),
                ],
                [
                    InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                    InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                ],
            ]
        )
    if status == "flying":
        return InlineKeyboardMarkup(
            [[InlineKeyboardButton("💰 CASH OUT NOW!", callback_data=f"avi:{chat_id}:cashout")]]
        )
    return post_game_keyboard("aviator")


async def _run_aviator_flight(chat_id: int, message: Any) -> None:
    session = AVIATOR_SESSIONS.get(chat_id)
    if not session:
        return

    # Lobby countdown in groups
    if session["status"] == "lobby":
        for sec in range(int(session["countdown"]), 0, -2):
            if session["status"] != "lobby":
                break
            session["countdown"] = sec
            await safe_edit_text(
                message, _aviator_flight_text(session), reply_markup=_aviator_keyboard(chat_id, "lobby")
            )
            await asyncio.sleep(2.0)

    if session["status"] == "cancelled":
        AVIATOR_SESSIONS.pop(chat_id, None)
        return

    if not session["players"]:
        AVIATOR_SESSIONS.pop(chat_id, None)
        await safe_edit_text(
            message,
            "✈️ Aviator cancelled — no players boarded.",
            reply_markup=post_game_keyboard("aviator"),
        )
        return

    session["status"] = "flying"
    crash_at = float(session["crash_at"])
    mult = 1.00
    tick = 0

    await safe_edit_text(
        message, _aviator_flight_text(session), reply_markup=_aviator_keyboard(chat_id, "flying")
    )

    while session.get("status") == "flying":
        await asyncio.sleep(0.85)
        tick += 1
        # Smooth accelerating multiplier curve
        inc = round(0.14 + tick * 0.06, 2)
        mult = round(mult + inc, 2)
        session["tick"] = tick

        # End early if everyone already cashed out
        if len(session["cashed"]) >= len(session["players"]):
            session["multiplier"] = mult
            session["status"] = "finished"
            await safe_edit_text(
                message,
                _aviator_flight_text(session) + "\n\n🏆 <b>All passengers cashed out safely!</b>",
                reply_markup=_aviator_keyboard(chat_id, "crashed"),
            )
            AVIATOR_SESSIONS.pop(chat_id, None)
            return

        if mult >= crash_at:
            session["multiplier"] = crash_at
            session["status"] = "crashed"
            # Record losses for players who didn't cash out
            for uid, p in session["players"].items():
                if uid not in session["cashed"]:
                    DB.record_game_result(chat_id, uid, 0, False, net_score_delta=-int(p["wager"]))
            await safe_edit_text(
                message,
                _aviator_flight_text(session),
                reply_markup=_aviator_keyboard(chat_id, "crashed"),
            )
            AVIATOR_SESSIONS.pop(chat_id, None)
            return

        session["multiplier"] = mult
        await safe_edit_text(
            message, _aviator_flight_text(session), reply_markup=_aviator_keyboard(chat_id, "flying")
        )


async def start_aviator(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    user_name: str,
    is_group: bool,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    if chat_id in AVIATOR_SESSIONS:
        await _send_or_edit(
            target_msg,
            "✈️ An Aviator flight is already active in this chat! Join or wait for it to finish.",
            is_callback=is_callback,
        )
        return

    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        DB.adjust_coins(user_id, -wager)

    session: Dict[str, Any] = {
        "status": "lobby" if is_group else "flying",
        "countdown": 8 if is_group else 0,
        "multiplier": 1.00,
        "tick": 0,
        "crash_at": _generate_aviator_crash_point(),
        "players": {user_id: {"name": user_name, "wager": wager}},
        "cashed": {},
    }
    AVIATOR_SESSIONS[chat_id] = session
    msg = await _send_or_edit(
        target_msg,
        _aviator_flight_text(session),
        reply_markup=_aviator_keyboard(chat_id, session["status"]),
        is_callback=is_callback,
    )
    asyncio.create_task(_run_aviator_flight(chat_id, msg))


async def aviator_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    is_grp = update.effective_chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)
    await start_aviator(
        update.effective_message,
        update.effective_chat.id,
        update.effective_user.id,
        update.effective_user.first_name,
        is_group=is_grp,
        override_bet=bet,
    )


# --- MULTIPLAYER CARTOON ITEM BETTING (/itembet) ---

def _cbet_caption(room: Dict[str, Any]) -> str:
    item = room["item"]
    players = room["players"]
    total_pot = sum(int(p["wager"]) for p in players.values())
    bonus = int(total_pot * (int(item["bonus_pct"]) / 100.0))
    grand_prize = total_pot + bonus
    if players:
        p_lines = []
        for uid, p in sorted(players.items(), key=lambda kv: kv[1]["wager"], reverse=True):
            w = int(p["wager"])
            pct = (w / total_pot * 100.0) if total_pot > 0 else 0.0
            crown_tag = " 👑" if uid == room["host"] else ""
            p_lines.append(
                f"• <b>{html.escape(p['name'])}</b>{crown_tag} — <code>{w:,}</code> 🪙 (<i>{pct:.1f}%</i>)"
            )
        players_block = "\n".join(p_lines)
    else:
        players_block = "<i>No bets placed yet — tap a button below to bet!</i>"

    status_line = (
        f"✅ <b>{len(players)} Players Ready!</b> Tap <b>🎰 Draw Winner</b> to spin!"
        if len(players) >= 2
        else f"⏳ <b>Need 2+ Players!</b> ({len(players)}/2) — Tap <b>📨 Invite Friends</b>!"
    )
    return (
        f"{TypographyEngine.header('CARTOON ITEM BETTING', item['emoji'], 'double')}\n"
        f"🎁 <b>Item:</b> {item['emoji']} <b>{item['name']}</b> (<code>+{item['bonus_pct']}%</code> Bonus)\n"
        f"🏷️ <b>Room:</b> <code>{room['id']}</code>  |  💰 <b>Pot:</b> <code>{total_pot:,}</code> 🪙\n"
        f"🏆 <b>Total Prize:</b> <code>{grand_prize:,}</code> 🪙\n\n"
        f"👥 <b>Bettors ({len(players)}):</b>\n{players_block}\n\n"
        f"{status_line}\n"
        f"<i>Bet from your wallet balance or tap ✏️ Custom Bet!</i>"
    )


def _cbet_keyboard(room_id: str, bot_username: str, player_count: int) -> InlineKeyboardMarkup:
    uname = bot_username.lstrip("@")
    invite_link = f"https://t.me/{uname}?start=cbet_{room_id}"
    share_url = (
        "https://t.me/share/url?"
        + urllib.parse.urlencode(
            {
                "url": invite_link,
                "text": f"🎪 Join my Cartoon Item Betting Room ({room_id}) on Arcade Vault Pro! Bet coins & win the whole pot!",
            }
        )
    )
    draw_label = f"🎰 Draw Winner ({player_count}P)" if player_count >= 2 else "🔒 Draw (Need 2+ Players)"
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🪙 50", callback_data=f"cbet:{room_id}:bet:50"),
                InlineKeyboardButton("🪙 100", callback_data=f"cbet:{room_id}:bet:100"),
                InlineKeyboardButton("🪙 500", callback_data=f"cbet:{room_id}:bet:500"),
                InlineKeyboardButton("🪙 1K", callback_data=f"cbet:{room_id}:bet:1000"),
            ],
            [
                InlineKeyboardButton("½ Half Wallet", callback_data=f"cbet:{room_id}:bet:half"),
                InlineKeyboardButton("🔥 MAX Wallet", callback_data=f"cbet:{room_id}:bet:max"),
                InlineKeyboardButton("✏️ Custom Bet", callback_data=f"cbet:{room_id}:custom"),
            ],
            [
                InlineKeyboardButton("📨 Invite Friends", url=share_url),
                InlineKeyboardButton(draw_label, callback_data=f"cbet:{room_id}:draw"),
            ],
            [
                InlineKeyboardButton("❌ Cancel & Refund", callback_data=f"cbet:{room_id}:cancel"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )


async def _sync_cbet_room_messages(bot: Any, room: Dict[str, Any], caption: Optional[str] = None, markup: Optional[InlineKeyboardMarkup] = None) -> None:
    cap = caption if caption is not None else _cbet_caption(room)
    kb = markup if markup is not None else _cbet_keyboard(room["id"], room["bot_username"], len(room["players"]))
    for cid, mid in list(room["messages"].items()):
        await safe_edit_caption(bot, cid, mid, cap, reply_markup=kb)


async def _send_cbet_photo_card(
    bot: Any,
    chat_id: int,
    room: Dict[str, Any],
    cap: str,
    kb: InlineKeyboardMarkup,
) -> Any:
    img_bytes: Optional[bytes] = room.get("img_bytes")
    if img_bytes:
        return await bot.send_photo(
            chat_id=chat_id,
            photo=io.BytesIO(img_bytes),
            caption=cap,
            parse_mode=ParseMode.HTML,
            reply_markup=kb,
        )
    img_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), room["item"]["img"])
    if os.path.exists(img_path):
        with open(img_path, "rb") as ph:
            return await bot.send_photo(
                chat_id=chat_id,
                photo=ph,
                caption=cap,
                parse_mode=ParseMode.HTML,
                reply_markup=kb,
            )
    return await bot.send_message(
        chat_id=chat_id,
        text=cap,
        parse_mode=ParseMode.HTML,
        reply_markup=kb,
    )


async def start_cartoon_bet(
    target_msg: Any,
    bot: Any,
    chat_id: int,
    user_id: int,
    user_name: str,
    is_callback: bool = False,
) -> None:
    bot_me = await bot.get_me()
    bot_username = bot_me.username or ""
    item = random.choice(CARTOON_ITEMS)
    room_id = f"CB{random.randint(1000, 9999)}"
    while room_id in CARTOON_BET_ROOMS:
        room_id = f"CB{random.randint(1000, 9999)}"

    loading_msg = None
    try:
        loading_msg = await bot.send_message(
            chat_id=chat_id,
            text=f"🎨 <b>Generating fresh AI cartoon art for {item['emoji']} {item['name']}...</b>",
            parse_mode=ParseMode.HTML,
        )
    except TelegramError:
        pass

    ai_bytes = await asyncio.to_thread(_fetch_ai_cartoon_image_bytes, item["prompt"])

    room: Dict[str, Any] = {
        "id": room_id,
        "host": user_id,
        "host_name": user_name,
        "origin_chat": chat_id,
        "item": item,
        "img_bytes": ai_bytes,
        "players": {},
        "messages": {},
        "bot_username": bot_username,
        "closed": False,
    }
    CARTOON_BET_ROOMS[room_id] = room

    cap = _cbet_caption(room)
    kb = _cbet_keyboard(room_id, bot_username, 0)

    try:
        sent = await _send_cbet_photo_card(bot, chat_id, room, cap, kb)
        room["messages"][chat_id] = sent.message_id
    except TelegramError as exc:
        CARTOON_BET_ROOMS.pop(room_id, None)
        logger.warning("start_cartoon_bet failed: %s", exc)
    finally:
        if loading_msg:
            try:
                await loading_msg.delete()
            except TelegramError:
                pass


async def open_cartoon_bet_room_for_user(
    target_msg: Any,
    bot: Any,
    room_id: str,
    user_id: int,
    user_name: str,
) -> None:
    room = CARTOON_BET_ROOMS.get(room_id)
    if not room or room.get("closed"):
        await target_msg.reply_text(
            "❌ Ye Cartoon Betting room khatam ya band ho chuka hai! Naya room shuru karne ke liye <code>/itembet</code> bhejo.",
            parse_mode=ParseMode.HTML,
        )
        return
    chat_id = target_msg.chat_id
    cap = _cbet_caption(room)
    kb = _cbet_keyboard(room_id, room["bot_username"], len(room["players"]))
    try:
        sent = await _send_cbet_photo_card(bot, chat_id, room, cap, kb)
        room["messages"][chat_id] = sent.message_id
    except TelegramError as exc:
        logger.warning("open_cartoon_bet_room_for_user failed: %s", exc)


async def place_cartoon_bet_amount(
    target_msg: Any,
    bot: Any,
    room_id: str,
    user_id: int,
    user_name: str,
    raw_amount: Any,
    query: Any = None,
    is_reply_msg: bool = False,
) -> None:
    room = CARTOON_BET_ROOMS.get(room_id)
    if not room or room.get("closed"):
        if query:
            await query.answer("Room already ended!", show_alert=True)
        elif is_reply_msg:
            await target_msg.reply_text("❌ Room already ended!")
        return

    async with USER_LOCKS[user_id]:
        row = DB.get_user(user_id)
        if not row:
            row, _ = DB.upsert_user(user_id, None, user_name)
        bal = int(row["coins"])
        if raw_amount == "half":
            wager = max(MIN_WAGER, bal // 2)
        elif raw_amount == "max":
            wager = bal
        else:
            wager = int(raw_amount)

        if wager < MIN_WAGER:
            msg_txt = f"❌ Minimum bet is {MIN_WAGER} coins!"
            if query:
                await query.answer(msg_txt, show_alert=True)
            else:
                await target_msg.reply_text(msg_txt)
            return
        if bal < wager or bal < MIN_WAGER:
            msg_txt = f"❌ Insufficient wallet balance! Need {wager:,} 🪙, you have {bal:,} 🪙."
            if query:
                await query.answer(msg_txt, show_alert=True)
            else:
                await target_msg.reply_text(msg_txt)
            return

        DB.adjust_coins(user_id, -wager)
        prev = room["players"].get(user_id)
        if prev:
            prev["wager"] = int(prev["wager"]) + wager
        else:
            room["players"][user_id] = {"name": user_name, "wager": wager}

        total_user_bet = int(room["players"][user_id]["wager"])
        if query:
            await query.answer(f"✅ Bet placed! Your stake: {total_user_bet:,} 🪙", show_alert=False)
        elif is_reply_msg:
            await target_msg.reply_text(
                f"✅ <b>{html.escape(user_name)}</b> bet <code>{wager:,}</code> 🪙 on {room['item']['emoji']} <b>{room['item']['name']}</b>! (Total stake: <code>{total_user_bet:,}</code> 🪙)",
                parse_mode=ParseMode.HTML,
            )
        await _sync_cbet_room_messages(bot, room)


async def itembet_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_cartoon_bet(
        update.effective_message,
        context.bot,
        update.effective_chat.id,
        update.effective_user.id,
        update.effective_user.first_name,
    )


# --- GROUP MULTIPLAYER 2: JACKPOT POT (/pot) ---

def _pot_text(session: Dict[str, Any]) -> str:
    players = session["players"]
    total_pot = sum(int(p["wager"]) for p in players.values())
    p_lines = "\n".join(
        f"• {html.escape(p['name'])} — <code>{p['wager']:,}</code> 🪙"
        for p in players.values()
    )
    return (
        f"{TypographyEngine.header('GROUP JACKPOT POT', '🎰', 'double')}\n"
        f"💰 <b>Total Prize Pool:</b> <code>{total_pot:,}</code> 🪙\n"
        f"👥 <b>Players ({len(players)}):</b>\n{p_lines}\n\n"
        f"Everyone in the group can tap <b>Join Pot</b>! Winner takes ALL!"
    )


def _pot_keyboard(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🎟️ Join Pot (My Bet)", callback_data=f"pot:{chat_id}:join"),
                InlineKeyboardButton("🎰 Draw Winner Now", callback_data=f"pot:{chat_id}:draw"),
            ],
            [
                InlineKeyboardButton("❌ Cancel & Refund", callback_data=f"pot:{chat_id}:cancel"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )


async def start_pot(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    user_name: str,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    if chat_id in POT_SESSIONS:
        await _send_or_edit(
            target_msg,
            "🎰 A Group Jackpot Pot is already open in this chat! Tap Join Pot on it.",
            is_callback=is_callback,
        )
        return
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        DB.adjust_coins(user_id, -wager)

    POT_SESSIONS[chat_id] = {
        "host": user_id,
        "players": {user_id: {"name": user_name, "wager": wager}},
    }
    await _send_or_edit(
        target_msg,
        _pot_text(POT_SESSIONS[chat_id]),
        reply_markup=_pot_keyboard(chat_id),
        is_callback=is_callback,
    )


async def pot_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await start_pot(
        update.effective_message,
        update.effective_chat.id,
        update.effective_user.id,
        update.effective_user.first_name,
        override_bet=bet,
    )


# --- GROUP MULTIPLAYER 3: DICE BATTLE ROYALE (/gdice) ---

def _gdice_text(session: Dict[str, Any]) -> str:
    players = session["players"]
    total_pot = sum(int(p["wager"]) for p in players.values())
    faces = ["⚀", "⚁", "⚂", "⚃", "⚄", "⚅"]
    p_lines = "\n".join(
        f"• {html.escape(p['name'])}: {faces[p['roll'] - 1]} <b>{p['roll']}</b> (Bet: <code>{p['wager']:,}</code>)"
        for p in sorted(players.values(), key=lambda x: x["roll"], reverse=True)
    )
    return (
        f"{TypographyEngine.header('GROUP DICE ROYALE', '🎲', 'double')}\n"
        f"💰 <b>Pool:</b> <code>{total_pot:,}</code> 🪙  |  👥 <b>Players:</b> <code>{len(players)}</code>\n"
        f"{p_lines}\n\n"
        f"Tap <b>Roll &amp; Join</b> to enter — highest roll wins the whole pool!"
    )


def _gdice_keyboard(chat_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🎲 Roll & Join (My Bet)", callback_data=f"gdice:{chat_id}:roll"),
                InlineKeyboardButton("🏁 Finish & Pay Winner", callback_data=f"gdice:{chat_id}:finish"),
            ],
            [
                InlineKeyboardButton("❌ Cancel & Refund", callback_data=f"gdice:{chat_id}:cancel"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )


async def start_gdice(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    user_name: str,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    if chat_id in GDICE_SESSIONS:
        await _send_or_edit(
            target_msg,
            "🎲 A Group Dice Royale is already open in this chat!",
            is_callback=is_callback,
        )
        return
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        DB.adjust_coins(user_id, -wager)

    GDICE_SESSIONS[chat_id] = {
        "host": user_id,
        "players": {user_id: {"name": user_name, "wager": wager, "roll": random.randint(1, 6)}},
    }
    await _send_or_edit(
        target_msg,
        _gdice_text(GDICE_SESSIONS[chat_id]),
        reply_markup=_gdice_keyboard(chat_id),
        is_callback=is_callback,
    )


async def gdice_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await start_gdice(
        update.effective_message,
        update.effective_chat.id,
        update.effective_user.id,
        update.effective_user.first_name,
        override_bet=bet,
    )


# --- GROUP MULTIPLAYER 4: FAST-FINGER REFLEX RACE (/race) ---

async def start_race(target_msg: Any, chat_id: int, is_callback: bool = False) -> None:
    target_idx = random.randint(0, 5)
    RACE_SESSIONS[chat_id] = {"target": target_idx, "winner": None, "reward": 150}
    btns = []
    for i in range(6):
        emoji = "⚡" if i == target_idx else random.choice(["🧱", "🪨", "📦", "🧊"])
        btns.append(InlineKeyboardButton(emoji, callback_data=f"race:{chat_id}:{i}"))
    kb = InlineKeyboardMarkup([btns[:3], btns[3:]])
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('GROUP REFLEX RACE', '⚡', 'double')}\n"
        f"FIRST person in the chat to tap <b>⚡</b> wins <b>+150 🪙</b>!",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def race_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_race(update.effective_message, update.effective_chat.id)


# --- GAME 19: ROULETTE (/roulette) ---

async def start_roulette(target_msg: Any, user_id: int, is_callback: bool = False) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🔴 Red (2x)", callback_data=f"roul:{user_id}:red"),
                InlineKeyboardButton("⚫ Black (2x)", callback_data=f"roul:{user_id}:black"),
            ],
            [
                InlineKeyboardButton("🟢 Green 0 (14x)", callback_data=f"roul:{user_id}:green"),
            ],
            [
                InlineKeyboardButton("💰 Change Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Arcade", callback_data="menu:games"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('NEON ROULETTE', '🔴', 'double')}\n"
        f"Bet: <code>{wager:,}</code> 🪙 — Pick a color:",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def roulette_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await start_roulette(update.effective_message, update.effective_user.id)


# --- GAME 20: PLINKO DROP (/plinko) ---

async def play_plinko(
    target_msg: Any,
    chat_id: int,
    user_id: int,
    override_bet: Optional[str] = None,
    is_callback: bool = False,
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id, override_bet)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        frames = [
            f"🪙 <b>PLINKO DROP ({wager:,} 🪙)</b>\n      ⚪\n    •   •\n  •   •   •\n[0.2x|0.5x|1.5x|3x|5x]",
            f"🪙 <b>PLINKO DROP ({wager:,} 🪙)</b>\n      •\n    •  ⚪\n  •   •   •\n[0.2x|0.5x|1.5x|3x|5x]",
            f"🪙 <b>PLINKO DROP ({wager:,} 🪙)</b>\n      •\n    •   •\n  •  ⚪  •\n[0.2x|0.5x|1.5x|3x|5x]",
        ]
        msg = await _send_or_edit(target_msg, frames[0], is_callback=is_callback)
        for fr in frames[1:]:
            await asyncio.sleep(0.28)
            await safe_edit_text(msg, fr)
        await asyncio.sleep(0.28)

        slots = [0.2, 0.5, 1.5, 3.0, 5.0]
        mult = random.choices(slots, weights=[32, 30, 22, 11, 5], k=1)[0]
        payout = int(wager * mult)
        net = payout - wager
        won: Optional[bool] = True if net > 0 else (False if net < 0 else None)
        new_bal = DB.record_game_result(chat_id, user_id, net, won)
        rank, _, _ = get_rank_info(new_bal)
        badge = "🏆 WIN!" if net > 0 else "💀 LOSS"
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('PLINKO RESULT', '🪙', 'double')}\n"
            f"🎯 Ball landed in: <b>{mult}x</b> ({badge})\n"
            f"💵 Net: <code>{net:+,}</code> 🪙  |  💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
            reply_markup=post_game_keyboard("plinko"),
        )


async def plinko_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    bet = context.args[0] if context.args else None
    await play_plinko(update.effective_message, update.effective_chat.id, update.effective_user.id, bet)



# ==============================================================================
# V5 UPGRADE: 7 CATEGORIES x 16 GAMES (112 GAMES), COLOR TRADING, LIVE GRAPH TRADING & AUTO-QUIZ
# ==============================================================================

AUTOQUIZ_SESSIONS: Dict[int, Dict[str, Any]] = {}
COLOR_HISTORY: List[str] = ["🟢", "🔴", "🟢", "🟣", "🔴", "🟢"]

# 7 Categories x 16 Playable Games = 112 Distinct Games
# Engine types:
#   "native:<key>"  -> Launches dedicated flagship engine
#   "color"         -> WinGo Color & Big/Small Trading Engine
#   "trade"         -> Live Animated Price Graph (UP/DOWN) Engine
#   "choice"        -> Multi-option animated pick/bet engine (custom labels & multipliers)
#   "spin"          -> Instant animated reel/wheel/drop engine
#   "quiz"          -> Quick interactive 4-option quiz challenge
#   "party"         -> Group multiplayer live drop / race

GAME_CATEGORIES: Dict[str, Dict[str, Any]] = {
    "color": {
        "title": "🎨 Color Trading",
        "desc": "WinGo, Red/Green/Violet, Big/Small & 0–9 Color Predictions",
        "games": [
            ("ct_wingo30", "🎨 WinGo 30s", "color", {"tag": "WinGo 30s"}),
            ("ct_wingo1m", "⏱️ WinGo 1Min", "color", {"tag": "WinGo 1Min"}),
            ("ct_redgreen", "🔴🟢 Red/Green", "color", {"tag": "Red vs Green"}),
            ("ct_bigsmall", "🔼🔽 Big/Small", "color", {"tag": "Big / Small Pro"}),
            ("ct_violet", "🟣 Violet Jackpot", "color", {"tag": "Violet 4.5x"}),
            ("ct_parity", "⚡ Parity Trade", "color", {"tag": "Parity Board"}),
            ("ct_sapre", "💠 Sapre Trade", "color", {"tag": "Sapre Board"}),
            ("ct_bcone", "🔶 Bcone Trade", "color", {"tag": "Bcone Board"}),
            ("ct_emerd", "💚 Emerd Trade", "color", {"tag": "Emerd Board"}),
            ("ct_k3color", "🎲 K3 Color", "color", {"tag": "K3 Color Lotre"}),
            ("ct_5dcolor", "🔢 5D Color", "color", {"tag": "5D Color Draw"}),
            ("ct_trxhash", "⛓️ TRX Hash", "color", {"tag": "TRX Hash Color"}),
            ("ct_dragontiger", "🐉 Color Dragon", "color", {"tag": "Dragon/Tiger Color"}),
            ("ct_rainbow", "🌈 Rainbow Spin", "color", {"tag": "Rainbow Spectrum"}),
            ("ct_neon", "✨ Neon Hue", "color", {"tag": "Neon Color Blitz"}),
            ("ct_ball09", "🎱 Lucky 0-9", "color", {"tag": "Lucky Ball 0-9"}),
        ],
    },
    "trading": {
        "title": "📈 Live Trading",
        "desc": "Real-Time Animated Price Graphs — Predict UP (Call) or DOWN (Put)",
        "games": [
            ("tr_btc", "₿ BTC/USD Live", "trade", {"asset": "BTC/USD", "base": 96400.0, "vol": 280.0, "mult": 1.95}),
            ("tr_eth", "Ξ ETH/USD Live", "trade", {"asset": "ETH/USD", "base": 3620.0, "vol": 25.0, "mult": 1.95}),
            ("tr_sol", "◎ SOL/USD Live", "trade", {"asset": "SOL/USD", "base": 215.0, "vol": 4.2, "mult": 1.95}),
            ("tr_nifty", "🇮🇳 NIFTY 50", "trade", {"asset": "NIFTY 50", "base": 24850.0, "vol": 65.0, "mult": 1.95}),
            ("tr_banknifty", "🏦 BANKNIFTY", "trade", {"asset": "BANKNIFTY", "base": 52400.0, "vol": 140.0, "mult": 1.95}),
            ("tr_sensex", "📊 SENSEX Live", "trade", {"asset": "SENSEX", "base": 81500.0, "vol": 190.0, "mult": 1.95}),
            ("tr_gold", "🥇 GOLD XAU", "trade", {"asset": "XAU/USD", "base": 2680.0, "vol": 12.0, "mult": 1.95}),
            ("tr_silver", "🥈 SILVER XAG", "trade", {"asset": "XAG/USD", "base": 31.4, "vol": 0.45, "mult": 1.95}),
            ("tr_oil", "🛢️ CRUDE OIL", "trade", {"asset": "WTI OIL", "base": 72.8, "vol": 1.1, "mult": 1.95}),
            ("tr_eurusd", "💶 EUR/USD FX", "trade", {"asset": "EUR/USD", "base": 1.084, "vol": 0.006, "mult": 1.95}),
            ("tr_doge", "🐕 DOGE Pump", "trade", {"asset": "DOGE/USD", "base": 0.385, "vol": 0.018, "mult": 2.1}),
            ("tr_ton", "💎 TON/USD", "trade", {"asset": "TON/USD", "base": 6.45, "vol": 0.22, "mult": 1.95}),
            ("tr_nvda", "🟢 NVDA Stock", "trade", {"asset": "NVDA", "base": 142.5, "vol": 2.8, "mult": 1.95}),
            ("tr_tsla", "⚡ TSLA Stock", "trade", {"asset": "TSLA", "base": 345.0, "vol": 6.5, "mult": 2.0}),
            ("tr_btc10x", "🔥 BTC 10x Lev", "trade", {"asset": "BTC 10x", "base": 96400.0, "vol": 520.0, "mult": 2.8}),
            ("tr_aviator", "✈️ Live Aviator", "native:aviator", {}),
        ],
    },
    "casino": {
        "title": "🎰 Casino Classics",
        "desc": "Slots, Roulette, Blackjack, Baccarat, Andar Bahar & Table Games",
        "games": [
            ("cs_slots", "🎰 Slots 777", "native:slots", {}),
            ("cs_bj", "🃏 Blackjack 21", "native:bj", {}),
            ("cs_roul", "🔴 Roulette", "native:roulette", {}),
            ("cs_dice", "🎲 Dice Duel", "native:dice", {}),
            ("cs_wheel", "🎡 Lucky Wheel", "native:wheel", {}),
            ("cs_plinko", "🪙 Plinko Drop", "native:plinko", {}),
            ("cs_highlow", "📈 High-Low", "native:highlow", {}),
            ("cs_vault", "🔐 Vault Lock", "native:vault", {}),
            ("cs_baccarat", "🎴 Baccarat", "choice", {"title": "BACCARAT", "icon": "🎴", "opts": [("👤 Player (2x)", 2.0, 0.45), ("🏦 Banker (1.95x)", 1.95, 0.46), ("🤝 Tie (8x)", 8.0, 0.09)]}),
            ("cs_andar", "🃏 Andar Bahar", "choice", {"title": "ANDAR BAHAR", "icon": "🃏", "opts": [("⬅️ Andar (1.95x)", 1.95, 0.49), ("➡️ Bahar (1.95x)", 1.95, 0.49)]}),
            ("cs_teenpatti", "👑 Teen Patti", "choice", {"title": "TEEN PATTI FLASH", "icon": "👑", "opts": [("🔥 Blind Play (2.2x)", 2.2, 0.44), ("👀 Seen Play (1.8x)", 1.8, 0.52)]}),
            ("cs_dtiger", "🐉 Dragon Tiger", "choice", {"title": "DRAGON TIGER", "icon": "🐉", "opts": [("🐉 Dragon (2x)", 2.0, 0.47), ("🐯 Tiger (2x)", 2.0, 0.47), ("⚖️ Tie (8x)", 8.0, 0.08)]}),
            ("cs_sicbo", "🎲 Sic Bo", "choice", {"title": "SIC BO DICE", "icon": "🎲", "opts": [("🔽 Small 4-10 (2x)", 2.0, 0.48), ("🔼 Big 11-17 (2x)", 2.0, 0.48), ("💥 Triple (12x)", 12.0, 0.06)]}),
            ("cs_craps", "🎯 Craps Roll", "spin", {"title": "CRAPS TABLE", "icon": "🎯", "outcomes": [("🔥 Natural 7/11 (2.5x)", 2.5, 28), ("✨ Point Hit (1.5x)", 1.5, 30), ("💀 Craps Out (0x)", 0.0, 42)]}),
            ("cs_keno", "🎱 Keno Quick", "spin", {"title": "KENO LOTTO", "icon": "🎱", "outcomes": [("👑 5/5 Hit (6x)", 6.0, 8), ("💎 3/5 Hit (2x)", 2.0, 34), ("🪙 2/5 Hit (1x)", 1.0, 20), ("💨 Miss (0x)", 0.0, 38)]}),
            ("cs_mega777", "💎 Mega 777", "spin", {"title": "MEGA JACKPOT 777", "icon": "💎", "outcomes": [("👑 MEGA 777 (10x)", 10.0, 5), ("💎 Triple Bar (3x)", 3.0, 20), ("🍒 Cherry Pair (1.5x)", 1.5, 30), ("💨 Spin Miss (0x)", 0.0, 45)]}),
        ],
    },
    "crash": {
        "title": "🚀 Crash & Mines",
        "desc": "Aviator, Mines, Bomb Defuse, JetX, Tower Climb & Risk Games",
        "games": [
            ("cr_aviator", "✈️ Live Aviator", "native:aviator", {}),
            ("cr_bomb", "💣 Bomb Defuse", "native:bomb", {}),
            ("cr_mines", "💎 Mines 3x3", "native:mines", {}),
            ("cr_rocket", "🚀 Crash Rocket", "native:crash", {}),
            ("cr_box", "🎁 Mystery Box", "native:box", {}),
            ("cr_jetx", "🛩️ JetX Turbo", "choice", {"title": "JETX TURBO", "icon": "🛩️", "opts": [("🛡️ Safe 1.5x", 1.5, 0.62), ("⚡ Mid 2.5x", 2.5, 0.36), ("🔥 Moon 5x", 5.0, 0.17)]}),
            ("cr_spaceman", "🧑‍🚀 Spaceman", "choice", {"title": "SPACEMAN FLIGHT", "icon": "🧑‍🚀", "opts": [("🌙 Orbit 1.6x", 1.6, 0.58), ("🪐 Mars 3x", 3.0, 0.30), ("🌌 Galaxy 6x", 6.0, 0.14)]}),
            ("cr_tower", "🏰 Tower Climb", "choice", {"title": "TOWER CLIMB", "icon": "🏰", "opts": [("🪜 Floor 2 (1.7x)", 1.7, 0.55), ("🗼 Floor 4 (3x)", 3.0, 0.31), ("👑 Roof (6x)", 6.0, 0.14)]}),
            ("cr_balloon", "🎈 Balloon Pop", "choice", {"title": "BALLOON PUMP", "icon": "🎈", "opts": [("💨 2 Pumps (1.5x)", 1.5, 0.63), ("💨 4 Pumps (2.6x)", 2.6, 0.35), ("💥 Max Pump (5x)", 5.0, 0.17)]}),
            ("cr_limbo", "🎯 Limbo Target", "choice", {"title": "LIMBO TARGET", "icon": "🎯", "opts": [("🎯 2.0x Target", 2.0, 0.47), ("🔥 4.0x Target", 4.0, 0.23), ("💎 10.0x Target", 10.0, 0.09)]}),
            ("cr_ladder", "🪜 Coin Ladder", "spin", {"title": "COIN LADDER", "icon": "🪜", "outcomes": [("🏆 Top Rung (4x)", 4.0, 16), ("🪙 Mid Rung (1.8x)", 1.8, 36), ("💀 Slipped (0x)", 0.0, 48)]}),
            ("cr_laser", "🔦 Laser Heist", "choice", {"title": "LASER HEIST", "icon": "🔦", "opts": [("🟢 Low Crawl (1.8x)", 1.8, 0.52), ("🔴 Vault Dash (3.5x)", 3.5, 0.26)]}),
            ("cr_lava", "🌋 Lava Floor", "choice", {"title": "LAVA JUMP", "icon": "🌋", "opts": [("🪨 Left Rock (2x)", 2.0, 0.48), ("🪨 Right Rock (2x)", 2.0, 0.48)]}),
            ("cr_pirate", "🏴‍☠️ Pirate Chest", "choice", {"title": "PIRATE TREASURE", "icon": "🏴‍☠️", "opts": [("🗝️ Chest A (2.5x)", 2.5, 0.38), ("🗝️ Chest B (2.5x)", 2.5, 0.38), ("🗝️ Chest C (2.5x)", 2.5, 0.38)]}),
            ("cr_nuke", "☢️ Nuclear Core", "spin", {"title": "REACTOR CORE", "icon": "☢️", "outcomes": [("⚡ Overcharge (5x)", 5.0, 12), ("🔋 Stabilized (1.7x)", 1.7, 42), ("💥 Meltdown (0x)", 0.0, 46)]}),
            ("cr_diamond", "💠 Diamond Rush", "spin", {"title": "DIAMOND RUSH", "icon": "💠", "outcomes": [("💎 Flawless (4.5x)", 4.5, 14), ("✨ Crystal (1.8x)", 1.8, 38), ("🪨 Coal (0x)", 0.0, 48)]}),
        ],
    },
    "sports": {
        "title": "⚽ Sports & Arena",
        "desc": "Cricket, Football Penalty, IPL Toss, Horse Derby, F1 & Boxing",
        "games": [
            ("sp_penalty", "⚽ Penalty Kick", "native:penalty", {}),
            ("sp_rps", "✊ RPS Arena", "native:rps", {}),
            ("sp_flip", "🪙 Coin Flip", "native:flip", {}),
            ("sp_cricket", "🏏 Super Over", "choice", {"title": "CRICKET SUPER OVER", "icon": "🏏", "opts": [("💥 Lofted Six (2.5x)", 2.5, 0.38), ("🏏 Classic Four (1.7x)", 1.7, 0.55)]}),
            ("sp_ipltoss", "🏆 IPL Toss", "choice", {"title": "IPL MATCH TOSS", "icon": "🏆", "opts": [("🪙 Heads (1.95x)", 1.95, 0.49), ("🦅 Tails (1.95x)", 1.95, 0.49)]}),
            ("sp_freekick", "🥅 Free Kick", "choice", {"title": "FREE KICK CURVE", "icon": "🥅", "opts": [("⬅️ Top Left (2.2x)", 2.2, 0.43), ("➡️ Top Right (2.2x)", 2.2, 0.43)]}),
            ("sp_bball", "🏀 3-Pointer", "choice", {"title": "BASKETBALL SHOT", "icon": "🏀", "opts": [("🏀 Layup (1.5x)", 1.5, 0.62), ("🔥 3-Pointer (2.6x)", 2.6, 0.36)]}),
            ("sp_horse", "🐎 Horse Derby", "choice", {"title": "ROYAL HORSE DERBY", "icon": "🐎", "opts": [("🐎 #1 Thunder (3x)", 3.0, 0.31), ("🐎 #2 Storm (3x)", 3.0, 0.31), ("🐎 #3 Blaze (3x)", 3.0, 0.31)]}),
            ("sp_f1", "🏎️ F1 Sprint", "choice", {"title": "F1 PIT STRATEGY", "icon": "🏎️", "opts": [("🔴 Soft Tires (2.4x)", 2.4, 0.40), ("🟡 Medium (1.7x)", 1.7, 0.55)]}),
            ("sp_boxing", "🥊 Boxing KO", "choice", {"title": "BOXING RING", "icon": "🥊", "opts": [("🥊 Jab Combo (1.6x)", 1.6, 0.58), ("💥 Uppercut KO (2.8x)", 2.8, 0.34)]}),
            ("sp_archery", "🏹 Archery", "spin", {"title": "ARCHERY TARGET", "icon": "🏹", "outcomes": [("🎯 Bullseye (4x)", 4.0, 16), ("🟡 Inner Ring (1.8x)", 1.8, 36), ("💨 Missed (0x)", 0.0, 48)]}),
            ("sp_bowling", "🎳 Bowling", "spin", {"title": "BOWLING ALLEY", "icon": "🎳", "outcomes": [("🎳 STRIKE! (3x)", 3.0, 22), ("✨ Spare (1.5x)", 1.5, 34), ("💨 Gutter (0x)", 0.0, 44)]}),
            ("sp_tennis", "🎾 Tennis Ace", "choice", {"title": "TENNIS SERVE", "icon": "🎾", "opts": [("🎾 Flat Ace (2.3x)", 2.3, 0.41), ("🌀 Spin Serve (1.6x)", 1.6, 0.58)]}),
            ("sp_golf", "⛳ Golf Putt", "spin", {"title": "GOLF GREEN", "icon": "⛳", "outcomes": [("🕳️ Hole-in-One (6x)", 6.0, 8), ("⛳ Birdie (2x)", 2.0, 36), ("💨 Sand Trap (0x)", 0.0, 56)]}),
            ("sp_ufc", "🥋 UFC Octagon", "choice", {"title": "UFC FIGHT NIGHT", "icon": "🥋", "opts": [("🔴 Red Corner (1.95x)", 1.95, 0.49), ("🔵 Blue Corner (1.95x)", 1.95, 0.49)]}),
            ("sp_kabaddi", "🤼 Kabaddi Raid", "choice", {"title": "PRO KABADDI RAID", "icon": "🤼", "opts": [("⚡ Bonus Point (1.7x)", 1.7, 0.55), ("🔥 Super Raid (3x)", 3.0, 0.31)]}),
        ],
    },
    "brain": {
        "title": "🧠 Quiz & Brain",
        "desc": "Trivia, Math, Number Hunt, GK, Coding, Cricket & Bollywood Quizzes",
        "games": [
            ("br_trivia", "🧠 Trivia Blitz", "native:trivia", {}),
            ("br_math", "➕ Math Sprint", "native:math", {}),
            ("br_hunt", "🔢 Number Hunt", "native:hunt", {}),
            ("br_gk", "🌍 India GK", "quiz", {"topic": "gk"}),
            ("br_bolly", "🎬 Bollywood", "quiz", {"topic": "bollywood"}),
            ("br_cricketq", "🏏 Cricket Quiz", "quiz", {"topic": "cricket"}),
            ("br_coding", "💻 Coding Quiz", "quiz", {"topic": "coding"}),
            ("br_science", "🔬 Science", "quiz", {"topic": "science"}),
            ("br_capital", "🗺️ Capitals", "quiz", {"topic": "capitals"}),
            ("br_tech", "🤖 Tech Quiz", "quiz", {"topic": "tech"}),
            ("br_history", "📜 History", "quiz", {"topic": "history"}),
            ("br_riddle", "🧩 Riddles", "quiz", {"topic": "riddles"}),
            ("br_truefalse", "✅ True/False", "quiz", {"topic": "tf"}),
            ("br_iq", "⚡ IQ Logic", "quiz", {"topic": "iq"}),
            ("br_space", "🚀 Space Quiz", "quiz", {"topic": "space"}),
            ("br_finance", "💰 Money Quiz", "quiz", {"topic": "finance"}),
        ],
    },
    "party": {
        "title": "🎉 Group Party",
        "desc": "Sab Log Milke Khelo! Live Multiplayer Group Games & Drops",
        "games": [
            ("pt_aviator", "✈️ Group Aviator", "native:aviator", {}),
            ("pt_pot", "🎰 Jackpot Pot", "native:pot", {}),
            ("pt_gdice", "🎲 Dice Royale", "native:gdice", {}),
            ("pt_race", "⚡ Reflex Race", "native:race", {}),
            ("pt_quizdrop", "🧠 Group Quiz Drop", "party_quiz", {}),
            ("pt_colorpoll", "🎨 Group Color", "color", {"tag": "Group Color Trade"}),
            ("pt_btcgroup", "₿ Group BTC Graph", "trade", {"asset": "BTC/USD Group", "base": 96400.0, "vol": 300.0, "mult": 1.95}),
            ("pt_fastmath", "➕ Fast Math Drop", "party_math", {}),
            ("pt_treasure", "💰 Treasure Tap", "native:race", {}),
            ("pt_bombpass", "💣 Group Bomb", "native:bomb", {}),
            ("pt_spin", "🎡 Party Wheel", "native:wheel", {}),
            ("pt_highroll", "🎲 High Roll", "native:gdice", {}),
            ("pt_raffle", "🎟️ Mega Raffle", "native:pot", {}),
            ("pt_cricket", "🏏 Group Cricket", "choice", {"title": "GROUP CRICKET CLASH", "icon": "🏏", "opts": [("🇮🇳 India Batting (2x)", 2.0, 0.48), ("🏏 Chase Mode (2x)", 2.0, 0.48)]}),
            ("pt_goldrush", "🥇 Group Gold", "trade", {"asset": "GOLD Party", "base": 2680.0, "vol": 14.0, "mult": 1.95}),
            ("pt_boss", "👹 Boss Raid", "spin", {"title": "GROUP BOSS RAID", "icon": "👹", "outcomes": [("⚔️ Critical Hit! (3x)", 3.0, 24), ("🛡️ Hit Landed (1.5x)", 1.5, 34), ("💀 Boss Blocked (0x)", 0.0, 42)]}),
        ],
    },
}

# Build flat lookup map for all 112 games
GAME_INDEX: Dict[str, Tuple[str, str, str, Dict[str, Any]]] = {}
for _cat_key, _cat_data in GAME_CATEGORIES.items():
    for _gid, _glabel, _gengine, _gcfg in _cat_data["games"]:
        GAME_INDEX[_gid] = (_cat_key, _glabel, _gengine, _gcfg)

MCQ_QUIZ_BANK: Dict[str, List[Dict[str, Any]]] = {
    "gk": [
        {"q": "Which city is known as the cleanest city of India?", "opts": ["Indore", "Surat", "Pune", "Jaipur"], "ans": 0},
        {"q": "Which river is the longest in India?", "opts": ["Yamuna", "Ganga", "Godavari", "Narmada"], "ans": 1},
        {"q": "How many states are there in India?", "opts": ["27", "28", "29", "30"], "ans": 1},
    ],
    "bollywood": [
        {"q": "Who directed the movie '3 Idiots'?", "opts": ["Karan Johar", "Rajkumar Hirani", "Rohit Shetty", "SLB"], "ans": 1},
        {"q": "Which film features the dialogue 'Mogambo khush hua'?", "opts": ["Sholay", "Mr. India", "Don", "Deewaar"], "ans": 1},
    ],
    "cricket": [
        {"q": "Who holds the record for most ODI centuries?", "opts": ["Sachin Tendulkar", "Virat Kohli", "Rohit Sharma", "Ricky Ponting"], "ans": 1},
        {"q": "How many players are in one cricket playing XI?", "opts": ["10", "11", "12", "9"], "ans": 1},
    ],
    "coding": [
        {"q": "Which language is used to build this Telegram bot?", "opts": ["Python", "C++", "Ruby", "PHP"], "ans": 0},
        {"q": "What does SQL stand for?", "opts": ["Simple Query List", "Structured Query Language", "System Quick Link", "Script Query Logic"], "ans": 1},
    ],
    "science": [
        {"q": "What is the chemical formula of water?", "opts": ["CO2", "H2O", "O2", "NaCl"], "ans": 1},
        {"q": "Which gas do plants absorb from the air?", "opts": ["Oxygen", "Nitrogen", "Carbon Dioxide", "Helium"], "ans": 2},
    ],
    "capitals": [
        {"q": "What is the capital of Japan?", "opts": ["Seoul", "Tokyo", "Kyoto", "Osaka"], "ans": 1},
        {"q": "What is the capital of Madhya Pradesh?", "opts": ["Indore", "Bhopal", "Gwalior", "Jabalpur"], "ans": 1},
    ],
    "tech": [
        {"q": "What does HTTP stand for?", "opts": ["HyperText Transfer Protocol", "High Tech Text Process", "Host Transfer Tool Path", "Hyperlink Track Protocol"], "ans": 0},
        {"q": "Which company created Android?", "opts": ["Apple", "Microsoft", "Google", "Meta"], "ans": 2},
    ],
    "history": [
        {"q": "In which year did India gain independence?", "opts": ["1945", "1947", "1950", "1942"], "ans": 1},
    ],
    "riddles": [
        {"q": "What has keys that open no locks?", "opts": ["A Keyboard", "A Door", "A Map", "A Clock"], "ans": 0},
    ],
    "tf": [
        {"q": "True or False: Python is an interpreted programming language.", "opts": ["True ✅", "False ❌"], "ans": 0},
    ],
    "iq": [
        {"q": "What comes next: 2, 6, 12, 20, 30, ?", "opts": ["36", "40", "42", "44"], "ans": 2},
    ],
    "space": [
        {"q": "Which is the largest planet in our Solar System?", "opts": ["Earth", "Saturn", "Jupiter", "Mars"], "ans": 2},
    ],
    "finance": [
        {"q": "What does UPI stand for in India?", "opts": ["Unified Payments Interface", "Universal Pay India", "United Payment Index", "User Pay ID"], "ans": 0},
    ],
}


def build_categories_keyboard(user_id: int) -> InlineKeyboardMarkup:
    wager, _, label = DB.get_effective_wager(user_id)
    rows: List[List[InlineKeyboardButton]] = [
        [InlineKeyboardButton("🎪 Cartoon Item Bet (2+ Players)", callback_data="game:itembet")],
        [InlineKeyboardButton(f"💰 Bet: {label} ({wager:,} 🪙) — Tap to Change", callback_data="menu:bet")],
    ]
    cat_items = list(GAME_CATEGORIES.items())
    for i in range(0, len(cat_items), 2):
        pair = cat_items[i : i + 2]
        rows.append(
            [
                InlineKeyboardButton(f"{cdata['title']} (16)", callback_data=f"cat:{ckey}")
                for ckey, cdata in pair
            ]
        )
    rows.append(
        [
            InlineKeyboardButton("🪙 Wallet", callback_data="menu:wallet"),
            InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_category_games_keyboard(cat_key: str, user_id: int) -> InlineKeyboardMarkup:
    cat = GAME_CATEGORIES[cat_key]
    wager, _, label = DB.get_effective_wager(user_id)
    rows: List[List[InlineKeyboardButton]] = [
        [InlineKeyboardButton(f"💰 Bet: {label} ({wager:,} 🪙)", callback_data="menu:bet")]
    ]
    games = cat["games"]
    for i in range(0, len(games), 2):
        pair = games[i : i + 2]
        rows.append(
            [InlineKeyboardButton(glabel, callback_data=f"playcat:{gid}") for gid, glabel, _, _ in pair]
        )
    rows.append(
        [
            InlineKeyboardButton("⬅️ All 7 Categories", callback_data="menu:games"),
            InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def _render_sparkline(prices: List[float]) -> str:
    blocks = "▁▂▃▄▅▆▇█"
    lo, hi = min(prices), max(prices)
    span = hi - lo if hi > lo else 1.0
    return "".join(blocks[min(7, int(((p - lo) / span) * 7))] for p in prices)


async def launch_color_trading(
    target_msg: Any, user_id: int, gid: str, tag: str, is_callback: bool = False
) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    hist = " ".join(COLOR_HISTORY[-8:])
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🟢 Green (2x)", callback_data=f"ct:{user_id}:{gid}:green"),
                InlineKeyboardButton("🔴 Red (2x)", callback_data=f"ct:{user_id}:{gid}:red"),
                InlineKeyboardButton("🟣 Violet (4.5x)", callback_data=f"ct:{user_id}:{gid}:violet"),
            ],
            [
                InlineKeyboardButton("🔼 Big 5-9 (2x)", callback_data=f"ct:{user_id}:{gid}:big"),
                InlineKeyboardButton("🔽 Small 0-4 (2x)", callback_data=f"ct:{user_id}:{gid}:small"),
            ],
            [
                InlineKeyboardButton("💰 Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Color Menu", callback_data="cat:color"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header(tag.upper(), '🎨', 'double')}\n"
        f"📊 <b>Recent Trend:</b> {hist}\n"
        f"🎯 <b>Your Bet:</b> <code>{wager:,}</code> 🪙\n"
        f"Predict the next color or size:",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def launch_live_trade(
    target_msg: Any, user_id: int, gid: str, cfg: Dict[str, Any], is_callback: bool = False
) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    asset = cfg["asset"]
    base = float(cfg["base"])
    vol = float(cfg["vol"])
    mult = float(cfg.get("mult", 1.95))
    # Generate initial preview chart
    pts = [base]
    for _ in range(9):
        pts.append(max(0.01, pts[-1] + random.uniform(-vol * 0.4, vol * 0.4)))
    cur_price = pts[-1]
    chart = _render_sparkline(pts)
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"🟢 BUY / UP ({mult}x)", callback_data=f"tr:{user_id}:{gid}:up"),
                InlineKeyboardButton(f"🔴 SELL / DOWN ({mult}x)", callback_data=f"tr:{user_id}:{gid}:down"),
            ],
            [
                InlineKeyboardButton("💰 Bet", callback_data="menu:bet"),
                InlineKeyboardButton("⬅️ Trading", callback_data="cat:trading"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ],
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header(f'{asset} LIVE CHART', '📈', 'double')}\n"
        f"💹 <b>Spot Price:</b> <code>${cur_price:,.3f}</code>\n"
        f"📊 <b>Live Graph:</b> <code>{chart}</code>\n"
        f"🎯 <b>Bet:</b> <code>{wager:,}</code> 🪙  |  <b>Payout:</b> <code>{mult}x</code>\n"
        f"Will the candle close HIGHER or LOWER?",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def launch_choice_game(
    target_msg: Any, user_id: int, gid: str, cat_key: str, cfg: Dict[str, Any], is_callback: bool = False
) -> None:
    wager, _, _ = DB.get_effective_wager(user_id)
    opts = cfg["opts"]
    btn_rows = [
        [InlineKeyboardButton(lbl, callback_data=f"cg:{user_id}:{gid}:{idx}")]
        for idx, (lbl, _, _) in enumerate(opts)
    ]
    btn_rows.append(
        [
            InlineKeyboardButton("💰 Bet", callback_data="menu:bet"),
            InlineKeyboardButton("⬅️ Back", callback_data=f"cat:{cat_key}"),
            InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
        ]
    )
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header(cfg['title'], cfg['icon'], 'double')}\n"
        f"🎯 <b>Bet:</b> <code>{wager:,}</code> 🪙 — Choose your play:",
        reply_markup=InlineKeyboardMarkup(btn_rows),
        is_callback=is_callback,
    )


async def play_spin_game(
    target_msg: Any, chat_id: int, user_id: int, gid: str, cat_key: str, cfg: Dict[str, Any], is_callback: bool = False
) -> None:
    async with USER_LOCKS[user_id]:
        ok, wager, bal = _check_and_resolve_wager(user_id)
        if not ok:
            await _insufficient_msg(target_msg, wager, bal, is_callback)
            return
        msg = await _send_or_edit(
            target_msg,
            f"{cfg['icon']} <b>{cfg['title']} ({wager:,} 🪙)</b>\n⚡ Playing...",
            is_callback=is_callback,
        )
        await asyncio.sleep(0.32)
        outcomes = cfg["outcomes"]
        labels = [o[0] for o in outcomes]
        mults = [o[1] for o in outcomes]
        weights = [o[2] for o in outcomes]
        idx = random.choices(range(len(outcomes)), weights=weights, k=1)[0]
        label, mult = labels[idx], float(mults[idx])
        net = int(wager * mult) - wager
        won: Optional[bool] = True if net > 0 else (False if net < 0 else None)
        new_bal = DB.record_game_result(chat_id, user_id, net, won)
        rank, _, _ = get_rank_info(new_bal)
        kb = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("🔁 Play Again", callback_data=f"playcat:{gid}"),
                    InlineKeyboardButton("💰 Bet", callback_data="menu:bet"),
                ],
                [
                    InlineKeyboardButton("⬅️ Category", callback_data=f"cat:{cat_key}"),
                    InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
                ],
            ]
        )
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header(cfg['title'], cfg['icon'], 'double')}\n"
            f"🎯 Result: <b>{label}</b> (<code>{net:+,}</code> 🪙)\n"
            f"💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
            reply_markup=kb,
        )


async def drop_mcq_quiz(
    target_or_bot: Any,
    chat_id: int,
    topic: Optional[str] = None,
    is_auto: bool = False,
    is_callback: bool = False,
) -> None:
    """Drop an interactive 4-option quiz into any chat or group; first right answer wins +150 coins!"""
    if topic and topic in MCQ_QUIZ_BANK:
        item = random.choice(MCQ_QUIZ_BANK[topic])
        cat_label = topic.upper()
    else:
        t_key = random.choice(list(MCQ_QUIZ_BANK.keys()))
        item = random.choice(MCQ_QUIZ_BANK[t_key])
        cat_label = t_key.upper()

    AUTOQUIZ_SESSIONS[chat_id] = {
        "ans": int(item["ans"]),
        "answer_text": item["opts"][int(item["ans"])],
        "winner": None,
        "reward": 150,
    }
    rows = [
        [InlineKeyboardButton(opt, callback_data=f"aq:{chat_id}:{idx}")]
        for idx, opt in enumerate(item["opts"])
    ]
    if not is_auto:
        rows.append(
            [
                InlineKeyboardButton("⬅️ Brain Games", callback_data="cat:brain"),
                InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
            ]
        )
    title = "LIVE GROUP QUIZ DROP!" if is_auto else f"QUIZ BLITZ ({cat_label})"
    text = (
        f"{TypographyEngine.header(title, '🧠', 'double')}\n"
        f"❓ <b>{html.escape(item['q'])}</b>\n\n"
        f"⚡ <i>First player to tap the right answer wins <b>+150 🪙</b>!</i>"
    )
    kb = InlineKeyboardMarkup(rows)
    if is_auto:
        await target_or_bot.send_message(
            chat_id=chat_id, text=text, parse_mode=ParseMode.HTML, reply_markup=kb
        )
    else:
        await _send_or_edit(target_or_bot, text, reply_markup=kb, is_callback=is_callback)


async def drop_group_fast_math(target_msg: Any, chat_id: int, is_callback: bool = False) -> None:
    a, b = random.randint(15, 75), random.randint(6, 25)
    ans = a + b
    distractors = {ans}
    while len(distractors) < 4:
        distractors.add(ans + random.choice([-12, -5, -2, 3, 7, 11]))
    opts = list(distractors)
    random.shuffle(opts)
    ans_idx = opts.index(ans)
    AUTOQUIZ_SESSIONS[chat_id] = {
        "ans": ans_idx,
        "answer_text": str(ans),
        "winner": None,
        "reward": 150,
    }
    btns = [InlineKeyboardButton(str(val), callback_data=f"aq:{chat_id}:{i}") for i, val in enumerate(opts)]
    kb = InlineKeyboardMarkup([btns[:2], btns[2:]])
    await _send_or_edit(
        target_msg,
        f"{TypographyEngine.header('GROUP FAST MATH DROP', '⚡', 'double')}\n"
        f"🧮 Solve fast: <code>{a} + {b} = ?</code>\n"
        f"🏆 First to tap right wins <b>+150 🪙</b>!",
        reply_markup=kb,
        is_callback=is_callback,
    )


async def autoquiz_scheduler_loop(application: Application) -> None:
    """AutoQuiz disabled by owner."""
    return
    await asyncio.sleep(20)
    while True:
        try:
            due_chats = DB.get_due_autoquiz_chats()
            for cid in due_chats:
                try:
                    await drop_mcq_quiz(application.bot, cid, is_auto=True)
                    DB.mark_autoquiz_sent(cid)
                except (Forbidden, BadRequest, TelegramError):
                    pass
                await asyncio.sleep(0.5)
        except Exception as exc:
            logger.debug("AutoQuiz loop tick error: %s", exc)
        await asyncio.sleep(60)


async def autoquiz_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    uid = update.effective_user.id
    cid = update.effective_chat.id
    if not is_authorized_operator(uid):
        # Allow group admins to toggle autoquiz in their own group
        try:
            mem = await context.bot.get_chat_member(cid, uid)
            if mem.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
                return
        except TelegramError:
            return
    if not context.args:
        await update.effective_message.reply_text(
            "<b>Auto-Quiz Group Settings:</b>\n"
            "• <code>/autoquiz on 30</code> — Har 30 min me group quiz bhejo\n"
            "• <code>/autoquiz off</code> — Auto-quiz band karo\n"
            "• <code>/dropquiz</code> — Abhi turant group quiz drop karo!",
            parse_mode=ParseMode.HTML,
        )
        return
    mode = context.args[0].lower()
    if mode in ("on", "enable", "start"):
        mins = int(context.args[1]) if len(context.args) > 1 and context.args[1].isdigit() else 30
        DB.set_group_autoquiz(cid, True, mins)
        await update.effective_message.reply_text(
            f"✅ <b>Auto-Quiz ENABLED!</b> Har <code>{max(5, mins)}</code> minutes me naya quiz drop hoga.",
            parse_mode=ParseMode.HTML,
        )
    elif mode in ("off", "disable", "stop"):
        DB.set_group_autoquiz(cid, False, 30)
        await update.effective_message.reply_text("⏸️ <b>Auto-Quiz DISABLED</b> for this chat.", parse_mode=ParseMode.HTML)


async def dropquiz_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user or not update.effective_chat:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await drop_mcq_quiz(update.effective_message, update.effective_chat.id, is_auto=False)


async def color_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    await launch_color_trading(update.effective_message, update.effective_user.id, "ct_wingo30", "WinGo 30s")


async def trade_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_message or not update.effective_user:
        return
    if DB.is_banned(update.effective_user.id):
        return
    _, _, _, cfg = GAME_INDEX["tr_btc"]
    await launch_live_trade(update.effective_message, update.effective_user.id, "tr_btc", cfg)


# ==============================================================================
# INLINE CALLBACK ROUTER (WITH OWNERSHIP & ANTI-DOUBLE-TAP PROTECTION)
# ==============================================================================

async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data or not query.from_user:
        return
    user_id = query.from_user.id
    if DB.is_banned(user_id):
        await query.answer("Access restricted.", show_alert=True)
        return

    data = query.data
    msg = query.message
    if not msg:
        await query.answer()
        return
    chat_id = msg.chat.id

    # --- Locked / No-op Alerts ---
    if data.endswith(":locked"):
        await query.answer("🔒 Make at least 1 winning move before cashing out!", show_alert=True)
        return
    if data.endswith(":noop"):
        await query.answer()
        return

    # --- Public Menus ---
    if data == "menu:home":
        await query.answer()
        bot_me = await context.bot.get_me()
        row, _ = DB.upsert_user(user_id, query.from_user.username, query.from_user.full_name)
        coins = int(row["coins"])
        rank, _, _ = get_rank_info(coins)
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('ARCADE VAULT PRO', '🕹️', 'double')}\n"
            f"🏅 <b>Rank:</b> {rank}\n"
            f"🪙 <b>Balance:</b> <code>{coins:,}</code> coins  |  🔥 <b>Streak:</b> <code>{row['streak']}</code>\n"
            f"Choose an option below:",
            reply_markup=build_main_menu_keyboard(bot_me.username or ""),
        )
        return

    if data == "menu:games":
        await query.answer()
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('7 CATEGORIES · 112 GAMES', '🎮', 'double')}\n"
            f"Choose any category below (16 playable games in each!):",
            reply_markup=build_categories_keyboard(user_id),
        )
        return

    if data.startswith("cat:"):
        await query.answer()
        ckey = data.split(":", 1)[1]
        if ckey in GAME_CATEGORIES:
            cat = GAME_CATEGORIES[ckey]
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header(cat['title'], '🎮', 'double')}\n"
                f"<i>{html.escape(cat['desc'])}</i>\nTap any of the 16 games below:",
                reply_markup=build_category_games_keyboard(ckey, user_id),
            )
        return

    if data.startswith("playcat:"):
        await query.answer()
        gid = data.split(":", 1)[1]
        if gid not in GAME_INDEX:
            return
        cat_key, glabel, engine, cfg = GAME_INDEX[gid]
        if engine.startswith("native:"):
            nkey = engine.split(":", 1)[1]
            native_map = {
                "dice": lambda: play_dice(msg, chat_id, user_id, is_callback=True),
                "slots": lambda: play_slots(msg, chat_id, user_id, is_callback=True),
                "flip": lambda: start_flip(msg, user_id, is_callback=True),
                "rps": lambda: start_rps(msg, user_id, is_callback=True),
                "bomb": lambda: start_bomb(msg, chat_id, user_id, is_callback=True),
                "hunt": lambda: start_hunt(msg, chat_id, user_id, is_callback=True),
                "trivia": lambda: start_trivia(msg, chat_id, user_id, is_callback=True),
                "highlow": lambda: start_highlow(msg, chat_id, user_id, is_callback=True),
                "mines": lambda: start_mines(msg, chat_id, user_id, is_callback=True),
                "wheel": lambda: play_wheel(msg, chat_id, user_id, is_callback=True),
                "vault": lambda: start_vault(msg, user_id, is_callback=True),
                "math": lambda: start_math(msg, chat_id, user_id, is_callback=True),
                "bj": lambda: start_bj(msg, chat_id, user_id, is_callback=True),
                "crash": lambda: start_crash(msg, chat_id, user_id, is_callback=True),
                "penalty": lambda: start_penalty(msg, user_id, is_callback=True),
                "box": lambda: start_box(msg, user_id, is_callback=True),
                "itembet": lambda: start_cartoon_bet(msg, context.bot, chat_id, user_id, query.from_user.first_name, is_callback=True),
            "aviator": lambda: start_aviator(
                    msg, chat_id, user_id, query.from_user.first_name,
                    is_group=(msg.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)),
                    is_callback=True,
                ),
                "pot": lambda: start_pot(msg, chat_id, user_id, query.from_user.first_name, is_callback=True),
                "gdice": lambda: start_gdice(msg, chat_id, user_id, query.from_user.first_name, is_callback=True),
                "race": lambda: start_race(msg, chat_id, is_callback=True),
                "roulette": lambda: start_roulette(msg, user_id, is_callback=True),
                "plinko": lambda: play_plinko(msg, chat_id, user_id, is_callback=True),
            }
            if nkey in native_map:
                await native_map[nkey]()
        elif engine == "color":
            await launch_color_trading(msg, user_id, gid, cfg["tag"], is_callback=True)
        elif engine == "trade":
            await launch_live_trade(msg, user_id, gid, cfg, is_callback=True)
        elif engine == "choice":
            await launch_choice_game(msg, user_id, gid, cat_key, cfg, is_callback=True)
        elif engine == "spin":
            await play_spin_game(msg, chat_id, user_id, gid, cat_key, cfg, is_callback=True)
        elif engine == "quiz":
            await drop_mcq_quiz(msg, chat_id, topic=cfg.get("topic"), is_auto=False, is_callback=True)
        elif engine == "party_quiz":
            await drop_mcq_quiz(msg, chat_id, is_auto=False, is_callback=True)
        elif engine == "party_math":
            await drop_group_fast_math(msg, chat_id, is_callback=True)
        return

    if data == "menu:party":
        await query.answer()
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('GROUP MULTIPLAYER PARTY', '🎉', 'double')}\n"
            f"Add the bot to a group so everyone can play together live on the same round!",
            reply_markup=build_party_keyboard(),
        )
        return

    if data == "menu:bet":
        await query.answer()
        wager, bal, label = DB.get_effective_wager(user_id)
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('BET / WAGER SELECTOR', '💰', 'double')}\n"
            f"🏦 <b>Balance:</b> <code>{bal:,}</code> 🪙\n"
            f"🎯 <b>Current Bet:</b> <code>{label}</code> (<code>{wager:,}</code> 🪙)\n"
            f"Tap a preset or use <code>/bet &lt;amount|half|max&gt;</code>:",
            reply_markup=build_bet_keyboard(user_id),
        )
        return

    if data == "bet:custom":
        _, bal, _ = DB.get_effective_wager(user_id)
        PENDING_CUSTOM_BET[user_id] = {"mode": "global_bet", "chat_id": chat_id}
        await query.answer("Type your custom bet number in chat!", show_alert=False)
        await msg.reply_text(
            f"✏️ <b>Type your Custom Bet amount</b> (e.g. <code>350</code> or <code>2500</code>):\n"
            f"🏦 Your Wallet: <code>{bal:,}</code> 🪙  |  Type <code>cancel</code> to abort.",
            parse_mode=ParseMode.HTML,
        )
        return

    if data.startswith("bet:set:"):
        spec = data.split(":")[2]
        DB.set_user_bet(user_id, spec)
        wager, bal, label = DB.get_effective_wager(user_id)
        await query.answer(f"Bet set to {label} ({wager:,} coins)!", show_alert=False)
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('16-GAME ARCADE', '🎮', 'double')}\n"
            f"✅ Bet updated to <b>{label}</b> (<code>{wager:,}</code> 🪙) | Balance: <code>{bal:,}</code> 🪙",
            reply_markup=build_games_keyboard(user_id),
        )
        return

    if data == "menu:wallet":
        await query.answer()
        row, _ = DB.upsert_user(user_id, query.from_user.username, query.from_user.full_name)
        kb = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("💰 Set Bet", callback_data="menu:bet"),
                    InlineKeyboardButton("🤝 Refer & Earn", callback_data="menu:refer"),
                ],
                [
                    InlineKeyboardButton("🎮 Arcade", callback_data="menu:games"),
                    InlineKeyboardButton("🏠 Main Menu", callback_data="menu:home"),
                ],
            ]
        )
        await safe_edit_text(msg, format_wallet_text(row), reply_markup=kb)
        return

    if data == "menu:refer":
        await query.answer()
        row, _ = DB.upsert_user(user_id, query.from_user.username, query.from_user.full_name)
        bot_me = await context.bot.get_me()
        text, kb = format_refer_text(row, bot_me.username or "")
        await safe_edit_text(msg, text, reply_markup=kb)
        return

    if data == "menu:top":
        await query.answer()
        await safe_edit_text(msg, format_global_top_text(), reply_markup=back_nav_keyboard())
        return

    if data == "menu:ctop":
        await query.answer()
        title = msg.chat.title or "This Chat"
        await safe_edit_text(msg, format_chat_top_text(chat_id, title), reply_markup=back_nav_keyboard())
        return

    if data == "menu:daily":
        await query.answer()
        await safe_edit_text(msg, format_daily_text(user_id), reply_markup=back_nav_keyboard())
        return

    if data == "menu:work":
        await query.answer()
        await safe_edit_text(msg, format_work_text(user_id), reply_markup=back_nav_keyboard())
        return

    if data == "menu:shop":
        await query.answer()
        row, _ = DB.upsert_user(user_id, query.from_user.username, query.from_user.full_name)
        lines = [
            TypographyEngine.header("ARCADE ITEM SHOP", "🛒", "double"),
            f"💰 <b>Balance:</b> <code>{int(row['coins']):,}</code> 🪙\n",
        ]
        for item in SHOP_ITEMS.values():
            lines.append(f"• <b>{item['name']}</b> — <code>{item['price']:,}</code> 🪙")
        await safe_edit_text(msg, "\n".join(lines), reply_markup=build_shop_keyboard(user_id))
        return

    if data.startswith("shop:buy:"):
        async with USER_LOCKS[user_id]:
            item_key = data.split(":")[2]
            item = SHOP_ITEMS.get(item_key)
            if not item:
                await query.answer("Item not found.", show_alert=True)
                return
            if item_key in DB.get_inventory(user_id):
                await query.answer("You already own this item!", show_alert=True)
                return
            row = DB.get_user(user_id)
            bal = int(row["coins"]) if row else 0
            if bal < item["price"]:
                await query.answer(f"Need {item['price']:,} coins (You have {bal:,}).", show_alert=True)
                return
            DB.adjust_coins(user_id, -item["price"])
            DB.add_inventory_item(user_id, item_key)
            await query.answer(f"Purchased {item['name']}!", show_alert=True)
            await safe_edit_text(
                msg,
                f"✅ Purchased <b>{item['name']}</b>!\nCheck <code>/wallet</code> or <code>/inv</code>.",
                reply_markup=build_shop_keyboard(user_id),
            )
        return

    if data == "menu:ai":
        await query.answer()
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('FREE AI ASSISTANT', '🤖', 'double')}\n"
            f"Type <code>/ai &lt;question&gt;</code> anytime — works with zero API key!",
            reply_markup=back_nav_keyboard(),
        )
        return

    # --- Broadcast Settings Callbacks ---
    if data.startswith("bset:"):
        if not is_owner(user_id):
            await query.answer("Owner only.", show_alert=True)
            return
        await query.answer()
        action = data.split(":", 1)[1]
        if action == "toggle_op":
            DB.set_setting("allow_operator_broadcast", "0" if DB.can_operators_broadcast() else "1")
        elif action == "toggle_pos":
            curr = DB.get_setting("broadcast_msg_position", "footer")
            DB.set_setting("broadcast_msg_position", "header" if curr == "footer" else "footer")
        elif action == "clear_msg":
            DB.set_setting("broadcast_owner_msg", "")
        await safe_edit_text(
            msg, build_bcast_settings_text(), reply_markup=build_bcast_settings_keyboard()
        )
        return

    # --- Owner Panel Callbacks ---
    if data.startswith("owner:"):
        if not is_owner(user_id):
            await query.answer("Owner only.", show_alert=True)
            return
        parts = data.split(":")
        action = parts[1]
        if action == "addme" and len(parts) == 3:
            delta = int(parts[2])
            new_bal = DB.adjust_coins(OWNER_CHAT_ID, delta)
            await query.answer(f"Balance: {new_bal:,} coins!", show_alert=False)
            await safe_edit_text(
                msg, build_owner_panel_text(), reply_markup=build_owner_panel_keyboard()
            )
            return
        await query.answer()
        if action == "refresh":
            await safe_edit_text(msg, build_owner_panel_text(), reply_markup=build_owner_panel_keyboard())
        elif action == "bsettings":
            await safe_edit_text(msg, build_bcast_settings_text(), reply_markup=build_bcast_settings_keyboard())
        elif action == "flush":
            cleared = DB.flush_all_games()
            await safe_edit_text(
                msg,
                f"🧹 Flushed <code>{cleared}</code> active games.\n\n" + build_owner_panel_text(),
                reply_markup=build_owner_panel_keyboard(),
            )
        elif action == "allowed":
            ops = DB.list_operators()
            lines = [TypographyEngine.header("ALLOWED OPERATORS", "🔑", "double")]
            if not ops:
                lines.append("No secondary operators.")
            else:
                for op in ops:
                    uname = f"@{op['username']}" if op["username"] else "no_username"
                    lines.append(f"• <code>{op['user_id']}</code> ({html.escape(uname)})")
            await safe_edit_text(msg, "\n".join(lines), reply_markup=build_owner_panel_keyboard())
        elif action == "check_perms":
            await safe_edit_text(msg, "🔍 Checking bot permissions across all tracked chats...")
            report = await _build_permissions_report(context)
            await safe_edit_text(msg, report, reply_markup=build_owner_panel_keyboard())
        elif action == "promot_all_me":
            chats = DB.get_chats(["group", "supergroup", "channel"])
            if not chats:
                await safe_edit_text(
                    msg, "ℹ️ No tracked groups or channels yet.", reply_markup=build_owner_panel_keyboard()
                )
                return
            await safe_edit_text(
                msg,
                f"⚡ One-Click Promoting Owner across <b>{len(chats)}</b> chats...\n"
                f"{TypographyEngine.progress_bar(0, len(chats))}",
            )
            promoted, failed = [], []
            for idx, row in enumerate(chats, start=1):
                ok, detail = await _promote_in_single_chat(context, int(row["chat_id"]), OWNER_CHAT_ID)
                if ok:
                    promoted.append(detail)
                else:
                    failed.append(html.escape(detail))
                await asyncio.sleep(0.05)
            lines = [
                TypographyEngine.header("1-CLICK PROMOTE COMPLETE", "⚡", "double"),
                f"✅ <b>Promoted:</b> <code>{len(promoted)}</code>  |  ⚠️ <b>Skipped/Failed:</b> <code>{len(failed)}</code>",
            ]
            if promoted:
                lines.append("\n<b>Promoted In:</b>\n• " + "\n• ".join(promoted[:12]))
            if failed:
                lines.append("\n<b>Failed:</b>\n• " + "\n• ".join(failed[:12]))
            await safe_edit_text(msg, "\n".join(lines), reply_markup=build_owner_panel_keyboard())
        elif action == "promot_one" and len(parts) == 3:
            target_cid = int(parts[2])
            ok, detail = await _promote_in_single_chat(context, target_cid, OWNER_CHAT_ID)
            res = f"✅ Promoted Owner in {detail}!" if ok else f"❌ Failed: {html.escape(detail)}"
            await safe_edit_text(msg, res, reply_markup=build_owner_panel_keyboard())
        elif action == "chats":
            chats = DB.get_chats(["group", "supergroup", "channel"])
            lines = [TypographyEngine.header("TRACKED CHATS (1-CLICK PROMOTE)", "🌐", "double")]
            kb_rows: List[List[InlineKeyboardButton]] = []
            if not chats:
                lines.append("No groups or channels tracked yet.")
            else:
                for ch in chats[:10]:
                    t_short = str(ch["title"])[:20]
                    lines.append(
                        f"• [{ch['chat_type']}] <b>{html.escape(str(ch['title']))}</b> (<code>{ch['chat_id']}</code>)"
                    )
                    kb_rows.append(
                        [InlineKeyboardButton(f"⚡ Promote Me: {t_short}", callback_data=f"owner:promot_one:{ch['chat_id']}")]
                    )
            kb_rows.append([InlineKeyboardButton("⬅️ Owner Panel", callback_data="owner:refresh")])
            await safe_edit_text(msg, "\n".join(lines), reply_markup=InlineKeyboardMarkup(kb_rows))
        elif action == "cmds":
            cmds = DB.list_custom_cmds()
            lines = [TypographyEngine.header("CUSTOM COMMANDS", "⚙️", "double")]
            if not cmds:
                lines.append("No custom commands.")
            else:
                for row in cmds[:20]:
                    lines.append(f"• <code>/{html.escape(row['cmd_name'])}</code>")
            await safe_edit_text(msg, "\n".join(lines), reply_markup=build_owner_panel_keyboard())
        elif action == "backup":
            if os.path.exists(DB_PATH):
                with open(DB_PATH, "rb") as db_file:
                    await context.bot.send_document(
                        chat_id=OWNER_CHAT_ID,
                        document=db_file,
                        filename=os.path.basename(DB_PATH),
                        caption="💾 Arcade Vault SQLite Backup",
                    )
        return

    # --- Game Launch Callbacks ---
    if data.startswith("game:"):
        await query.answer()
        g = data.split(":", 1)[1]
        launchers = {
            "dice": lambda: play_dice(msg, chat_id, user_id, is_callback=True),
            "slots": lambda: play_slots(msg, chat_id, user_id, is_callback=True),
            "flip": lambda: start_flip(msg, user_id, is_callback=True),
            "rps": lambda: start_rps(msg, user_id, is_callback=True),
            "bomb": lambda: start_bomb(msg, chat_id, user_id, is_callback=True),
            "hunt": lambda: start_hunt(msg, chat_id, user_id, is_callback=True),
            "trivia": lambda: start_trivia(msg, chat_id, user_id, is_callback=True),
            "highlow": lambda: start_highlow(msg, chat_id, user_id, is_callback=True),
            "mines": lambda: start_mines(msg, chat_id, user_id, is_callback=True),
            "wheel": lambda: play_wheel(msg, chat_id, user_id, is_callback=True),
            "vault": lambda: start_vault(msg, user_id, is_callback=True),
            "math": lambda: start_math(msg, chat_id, user_id, is_callback=True),
            "bj": lambda: start_bj(msg, chat_id, user_id, is_callback=True),
            "crash": lambda: start_crash(msg, chat_id, user_id, is_callback=True),
            "penalty": lambda: start_penalty(msg, user_id, is_callback=True),
            "box": lambda: start_box(msg, user_id, is_callback=True),
            "itembet": lambda: start_cartoon_bet(msg, context.bot, chat_id, user_id, query.from_user.first_name, is_callback=True),
            "aviator": lambda: start_aviator(
                msg, chat_id, user_id, query.from_user.first_name,
                is_group=(msg.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)),
                is_callback=True,
            ),
            "pot": lambda: start_pot(msg, chat_id, user_id, query.from_user.first_name, is_callback=True),
            "gdice": lambda: start_gdice(msg, chat_id, user_id, query.from_user.first_name, is_callback=True),
            "race": lambda: start_race(msg, chat_id, is_callback=True),
            "roulette": lambda: start_roulette(msg, user_id, is_callback=True),
            "plinko": lambda: play_plinko(msg, chat_id, user_id, is_callback=True),
        }
        if g in launchers:
            await launchers[g]()
        return

    # --- Helper for Game Ownership Validation ---
    def _owner_matches(cb_parts: List[str]) -> bool:
        return len(cb_parts) >= 2 and cb_parts[1].isdigit() and int(cb_parts[1]) == user_id

    # --- Coin Flip ---
    if data.startswith("flip:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("This isn't your game!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            pick = parts[2]
            for spin in ("🪙 Flipping... ◐", "🪙 Spinning high... ◓", "🪙 Landing... ◑"):
                await safe_edit_text(msg, spin)
                await asyncio.sleep(0.25)
            result = random.choice(["heads", "tails"])
            won = pick == result
            delta = wager if won else -wager
            new_bal = DB.record_game_result(chat_id, user_id, delta, won)
            rank, _, _ = get_rank_info(new_bal)
            status = f"🏆 <b>WIN!</b> (+{wager:,} 🪙)" if won else f"💀 <b>LOSS!</b> (-{wager:,} 🪙)"
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('COIN FLIP RESULT', '🪙', 'double')}\n"
                f"Pick: <b>{pick.title()}</b>  |  Result: <b>{result.title()}</b>\n"
                f"{status}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=post_game_keyboard("flip"),
            )
        return

    # --- RPS ---
    if data.startswith("rps:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("This isn't your game!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            pick = parts[2]
            for step in ("✊ <b>Rock...</b>", "✋ <b>Paper...</b>", "✌️ <b>Scissors... SHOOT!</b>"):
                await safe_edit_text(msg, step)
                await asyncio.sleep(0.24)
            bot_pick = random.choice(["rock", "paper", "scissors"])
            wins_against = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
            if pick == bot_pick:
                new_bal = DB.record_game_result(chat_id, user_id, 0, None)
                outcome = "🤝 <b>DRAW!</b> (0 🪙)"
            elif wins_against[pick] == bot_pick:
                new_bal = DB.record_game_result(chat_id, user_id, wager, True)
                outcome = f"🏆 <b>YOU WIN!</b> (+{wager:,} 🪙)"
            else:
                new_bal = DB.record_game_result(chat_id, user_id, -wager, False)
                outcome = f"💀 <b>BOT WINS!</b> (-{wager:,} 🪙)"
            rank, _, _ = get_rank_info(new_bal)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('RPS ARENA RESULT', '⚔️', 'double')}\n"
                f"You: <b>{pick.title()}</b>  vs  Bot: <b>{bot_pick.title()}</b>\n"
                f"{outcome}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=post_game_keyboard("rps"),
            )
        return

    # --- Bomb Defuse (ANTI-LOOPHOLE) ---
    if data.startswith("bomb:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("This isn't your bomb!", show_alert=True)
            return
        async with USER_LOCKS[user_id]:
            active = DB.get_active_game(chat_id, user_id)
            if not active or active[0] != "bomb":
                await query.answer("Session expired or finished.", show_alert=True)
                return
            payload = active[1]
            action = parts[2]
            wager = int(payload["wager"])

            if action == "cashout":
                if len(payload["cut"]) < 1:
                    await query.answer("🔒 Cut at least 1 safe wire first!", show_alert=True)
                    return
                await query.answer()
                pot = int(payload["pot"])
                DB.clear_active_game(chat_id, user_id)
                new_bal = DB.record_game_result(chat_id, user_id, pot, True, net_score_delta=pot - wager)
                await safe_edit_text(
                    msg,
                    f"🛡️ <b>BOMB DEFUSED!</b> Cashed out <b>+{pot:,}</b> 🪙 (Net +{pot - wager:,})\n"
                    f"💰 Balance: <code>{new_bal:,}</code> 🪙",
                    reply_markup=post_game_keyboard("bomb"),
                )
                return

            await query.answer()
            wire = int(parts[3])
            if wire in payload["cut"]:
                return
            if wire == int(payload["bomb_wire"]):
                DB.clear_active_game(chat_id, user_id)
                DB.record_game_result(chat_id, user_id, 0, False, net_score_delta=-wager)
                await safe_edit_text(
                    msg,
                    f"💥 <b>BOOM!</b> Wire {wire} detonated the bomb! (-{wager:,} 🪙)",
                    reply_markup=post_game_keyboard("bomb"),
                )
                return

            payload["cut"].append(wire)
            payload["pot"] = int(payload["pot"] * 1.45)
            if len(payload["cut"]) >= 3:
                pot = int(wager * 3.5)
                DB.clear_active_game(chat_id, user_id)
                new_bal = DB.record_game_result(chat_id, user_id, pot, True, net_score_delta=pot - wager)
                await safe_edit_text(
                    msg,
                    f"🏆 <b>ALL SAFE WIRES CUT!</b> Payout: <b>+{pot:,}</b> 🪙\n"
                    f"💰 Balance: <code>{new_bal:,}</code> 🪙",
                    reply_markup=post_game_keyboard("bomb"),
                )
                return

            DB.set_active_game(chat_id, user_id, "bomb", payload)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('BOMB DEFUSE', '💣', 'double')}\n"
                f"✅ Wire {wire} was safe! Cash Out unlocked!\n"
                f"💵 <b>Current Pot:</b> <code>{payload['pot']:,}</code> 🪙",
                reply_markup=_bomb_keyboard(user_id, payload["cut"]),
            )
        return

    # --- High-Low (ANTI-LOOPHOLE) ---
    if data.startswith("highlow:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("This isn't your game!", show_alert=True)
            return
        async with USER_LOCKS[user_id]:
            active = DB.get_active_game(chat_id, user_id)
            if not active or active[0] != "highlow":
                await query.answer("Session expired.", show_alert=True)
                return
            payload = active[1]
            action = parts[2]
            wager = int(payload["wager"])

            if action == "cashout":
                if int(payload["streak"]) < 1:
                    await query.answer("🔒 Win at least 1 round first!", show_alert=True)
                    return
                await query.answer()
                pot = int(payload["pot"])
                DB.clear_active_game(chat_id, user_id)
                new_bal = DB.record_game_result(chat_id, user_id, pot, True, net_score_delta=pot - wager)
                await safe_edit_text(
                    msg,
                    f"💰 <b>CASHED OUT!</b> Won <b>+{pot:,}</b> 🪙 (Net +{pot - wager:,})\n"
                    f"Balance: <code>{new_bal:,}</code> 🪙",
                    reply_markup=post_game_keyboard("highlow"),
                )
                return

            await query.answer()
            curr = int(payload["current"])
            nxt = random.randint(1, 100)
            won = (action == "high" and nxt >= curr) or (action == "low" and nxt <= curr)
            if not won:
                DB.clear_active_game(chat_id, user_id)
                DB.record_game_result(chat_id, user_id, 0, False, net_score_delta=-wager)
                await safe_edit_text(
                    msg,
                    f"💀 <b>BUST!</b> Previous: <b>{curr}</b> → Next: <b>{nxt}</b> (-{wager:,} 🪙)",
                    reply_markup=post_game_keyboard("highlow"),
                )
                return

            payload["current"] = nxt
            payload["streak"] = int(payload["streak"]) + 1
            payload["pot"] = int(payload["pot"] * 1.4)
            DB.set_active_game(chat_id, user_id, "highlow", payload)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('HIGH-LOW ROLL', '📈', 'double')}\n"
                f"✅ New Number: <b>{nxt}</b> (was {curr})\n"
                f"💵 Pot: <code>{payload['pot']:,}</code> 🪙  |  🔥 Streak: <code>{payload['streak']}</code>",
                reply_markup=_highlow_keyboard(user_id, payload["streak"]),
            )
        return

    # --- Mines 3x3 (ANTI-LOOPHOLE) ---
    if data.startswith("mines:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("This isn't your board!", show_alert=True)
            return
        async with USER_LOCKS[user_id]:
            active = DB.get_active_game(chat_id, user_id)
            if not active or active[0] != "mines":
                await query.answer("Session expired.", show_alert=True)
                return
            payload = active[1]
            action = parts[2]
            mines = list(payload["mines"])
            revealed = list(payload["revealed"])
            wager = int(payload["wager"])

            if action == "cashout":
                if len(revealed) < 1:
                    await query.answer("🔒 Find at least 1 gem first!", show_alert=True)
                    return
                await query.answer()
                pot = int(payload["pot"])
                DB.clear_active_game(chat_id, user_id)
                new_bal = DB.record_game_result(chat_id, user_id, pot, True, net_score_delta=pot - wager)
                await safe_edit_text(
                    msg,
                    f"💎 <b>MINES CASH OUT!</b> Won <b>+{pot:,}</b> 🪙 (Net +{pot - wager:,})\n"
                    f"💰 Balance: <code>{new_bal:,}</code> 🪙",
                    reply_markup=_mines_keyboard(user_id, revealed, mines, ended=True),
                )
                return

            await query.answer()
            idx = int(parts[3])
            if idx in revealed:
                return
            if idx in mines:
                revealed.append(idx)
                DB.clear_active_game(chat_id, user_id)
                DB.record_game_result(chat_id, user_id, 0, False, net_score_delta=-wager)
                await safe_edit_text(
                    msg,
                    f"💥 <b>MINE HIT!</b> Lost <code>{wager:,}</code> 🪙.",
                    reply_markup=_mines_keyboard(user_id, revealed, mines, ended=True),
                )
                return

            revealed.append(idx)
            payload["revealed"] = revealed
            payload["pot"] = int(payload["pot"] * 1.32)
            if len(revealed) >= 7:
                pot = int(wager * 6)
                DB.clear_active_game(chat_id, user_id)
                new_bal = DB.record_game_result(chat_id, user_id, pot, True, net_score_delta=pot - wager)
                await safe_edit_text(
                    msg,
                    f"🏆 <b>BOARD CLEARED!</b> Won <b>+{pot:,}</b> 🪙\n💰 Balance: <code>{new_bal:,}</code> 🪙",
                    reply_markup=_mines_keyboard(user_id, revealed, mines, ended=True),
                )
                return

            DB.set_active_game(chat_id, user_id, "mines", payload)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('MINES 3x3 GRID', '💎', 'double')}\n"
                f"💎 Safe gem! Gems: <code>{len(revealed)}/7</code>\n"
                f"💵 Pot: <code>{payload['pot']:,}</code> 🪙",
                reply_markup=_mines_keyboard(user_id, revealed, mines, ended=False),
            )
        return

    # --- Vault Lock ---
    if data.startswith("vault:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("This isn't your vault!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            pick = int(parts[2])
            await safe_edit_text(msg, f"🔐 Turning Tumbler #{pick}... <i>*click*</i>")
            await asyncio.sleep(0.32)
            winning = random.randint(1, 4)
            if pick == winning:
                prize = wager * 3
                new_bal = DB.record_game_result(chat_id, user_id, prize, True)
                outcome = f"🔓 <b>VAULT CRACKED (4x)!</b> (+{prize:,} net 🪙)"
            else:
                new_bal = DB.record_game_result(chat_id, user_id, -wager, False)
                outcome = f"🚨 <b>ALARM!</b> Winning tumbler was #{winning} (-{wager:,} 🪙)"
            rank, _, _ = get_rank_info(new_bal)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('VAULT LOCK RESULT', '🔐', 'double')}\n"
                f"{outcome}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=post_game_keyboard("vault"),
            )
        return

    # --- Blackjack 21 ---
    if data.startswith("bj:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("This isn't your hand!", show_alert=True)
            return
        async with USER_LOCKS[user_id]:
            active = DB.get_active_game(chat_id, user_id)
            if not active or active[0] != "bj":
                await query.answer("Hand already finished.", show_alert=True)
                return
            await query.answer()
            payload = active[1]
            player = list(payload["player"])
            dealer = list(payload["dealer"])
            wager = int(payload["wager"])
            deck = [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 11]

            if parts[2] == "hit":
                player.append(random.choice(deck))
                p_val = _bj_value(player)
                if p_val > 21:
                    DB.clear_active_game(chat_id, user_id)
                    new_bal = DB.record_game_result(chat_id, user_id, 0, False, net_score_delta=-wager)
                    await safe_edit_text(
                        msg,
                        f"{TypographyEngine.header('BLACKJACK BUST', '🃏', 'double')}\n"
                        f"👤 Your Hand: {_bj_card_str(player)} (<b>{p_val}</b>)\n"
                        f"💀 <b>BUST!</b> (-{wager:,} 🪙)\n💰 Balance: <code>{new_bal:,}</code> 🪙",
                        reply_markup=post_game_keyboard("bj"),
                    )
                    return
                payload["player"] = player
                DB.set_active_game(chat_id, user_id, "bj", payload)
                await safe_edit_text(
                    msg,
                    f"{TypographyEngine.header('BLACKJACK 21', '🃏', 'double')}\n"
                    f"👤 Your Hand: {_bj_card_str(player)} (<b>{p_val}</b>)\n"
                    f"🤖 Dealer Shows: [{dealer[0]}] [❓]",
                    reply_markup=_bj_keyboard(user_id),
                )
                return

            # Stand: dealer draws to 17
            while _bj_value(dealer) < 17:
                dealer.append(random.choice(deck))
            p_val = _bj_value(player)
            d_val = _bj_value(dealer)
            DB.clear_active_game(chat_id, user_id)

            if d_val > 21 or p_val > d_val:
                payout = wager * 2
                new_bal = DB.record_game_result(chat_id, user_id, payout, True, net_score_delta=wager)
                outcome = f"🏆 <b>YOU WIN!</b> (+{wager:,} net 🪙)"
            elif p_val == d_val:
                new_bal = DB.record_game_result(chat_id, user_id, wager, None, net_score_delta=0)
                outcome = "🤝 <b>PUSH (DRAW)!</b> Stake refunded."
            else:
                new_bal = DB.record_game_result(chat_id, user_id, 0, False, net_score_delta=-wager)
                outcome = f"💀 <b>DEALER WINS!</b> (-{wager:,} 🪙)"

            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('BLACKJACK RESULT', '🃏', 'double')}\n"
                f"👤 You: {_bj_card_str(player)} (<b>{p_val}</b>)\n"
                f"🤖 Dealer: {_bj_card_str(dealer)} (<b>{d_val}</b>)\n"
                f"{outcome}\n💰 Balance: <code>{new_bal:,}</code> 🪙",
                reply_markup=post_game_keyboard("bj"),
            )
        return

    # --- Crash Rocket (ANTI-LOOPHOLE) ---
    if data.startswith("crash:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("This isn't your rocket!", show_alert=True)
            return
        async with USER_LOCKS[user_id]:
            active = DB.get_active_game(chat_id, user_id)
            if not active or active[0] != "crash":
                await query.answer("Flight ended.", show_alert=True)
                return
            payload = active[1]
            step = int(payload["step"])
            wager = int(payload["wager"])
            action = parts[2]

            if action == "cashout":
                if step < 1:
                    await query.answer("🔒 Boost at least once first!", show_alert=True)
                    return
                await query.answer()
                pot = int(payload["pot"])
                DB.clear_active_game(chat_id, user_id)
                new_bal = DB.record_game_result(chat_id, user_id, pot, True, net_score_delta=pot - wager)
                await safe_edit_text(
                    msg,
                    f"🪂 <b>EJECTED SAFELY AT {CRASH_STEPS[step]}x!</b>\n"
                    f"🏆 Won <b>+{pot:,}</b> 🪙 (Net +{pot - wager:,})\n💰 Balance: <code>{new_bal:,}</code> 🪙",
                    reply_markup=post_game_keyboard("crash"),
                )
                return

            await query.answer()
            # Crash chance rises per altitude step
            crash_chance = min(0.55, 0.24 + step * 0.06)
            if random.random() < crash_chance:
                DB.clear_active_game(chat_id, user_id)
                DB.record_game_result(chat_id, user_id, 0, False, net_score_delta=-wager)
                await safe_edit_text(
                    msg,
                    f"💥 <b>ROCKET CRASHED!</b> Lost <code>{wager:,}</code> 🪙.",
                    reply_markup=post_game_keyboard("crash"),
                )
                return

            step += 1
            mult = CRASH_STEPS[min(step, len(CRASH_STEPS) - 1)]
            pot = int(wager * mult)
            if step >= len(CRASH_STEPS) - 1:
                DB.clear_active_game(chat_id, user_id)
                new_bal = DB.record_game_result(chat_id, user_id, pot, True, net_score_delta=pot - wager)
                await safe_edit_text(
                    msg,
                    f"🌌 <b>MOON LANDING ({mult}x)!</b>\n🏆 Won <b>+{pot:,}</b> 🪙\n💰 Balance: <code>{new_bal:,}</code> 🪙",
                    reply_markup=post_game_keyboard("crash"),
                )
                return

            payload["step"] = step
            payload["pot"] = pot
            DB.set_active_game(chat_id, user_id, "crash", payload)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('CRASH ROCKET', '🚀', 'double')}\n"
                f"🔥 Altitude: <b>{mult}x</b>  |  💵 Pot: <code>{pot:,}</code> 🪙\n"
                f"{TypographyEngine.progress_bar(step, len(CRASH_STEPS) - 1, 10, '🔥', '▫️')}",
                reply_markup=_crash_keyboard(user_id, step),
            )
        return

    # --- Penalty Shootout ---
    if data.startswith("pen:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("Not your kick!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            shot = parts[2]
            await safe_edit_text(msg, f"⚽ Shooting towards <b>{shot.upper()}</b> corner...")
            await asyncio.sleep(0.32)
            keeper = random.choice(["left", "center", "right"])
            if shot != keeper:
                profit = max(10, wager // 2)
                new_bal = DB.record_game_result(chat_id, user_id, profit, True)
                outcome = f"🥅⚽ <b>GOOOAL!</b> Keeper dove {keeper}! (+{profit:,} 🪙)"
            else:
                new_bal = DB.record_game_result(chat_id, user_id, -wager, False)
                outcome = f"🧤 <b>SAVED!</b> Keeper blocked {keeper}! (-{wager:,} 🪙)"
            rank, _, _ = get_rank_info(new_bal)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('PENALTY RESULT', '⚽', 'double')}\n"
                f"{outcome}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=post_game_keyboard("penalty"),
            )
        return

    # --- Mystery Box ---
    if data.startswith("box:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("Not your box!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            pick = int(parts[2])
            await safe_edit_text(msg, f"🎁 Opening Box #{pick}... ✨")
            await asyncio.sleep(0.32)
            prizes = ["empty", "silver", "gold"]
            random.shuffle(prizes)
            got = prizes[pick - 1]
            if got == "gold":
                profit = wager * 2
                new_bal = DB.record_game_result(chat_id, user_id, profit, True)
                outcome = f"👑 <b>GOLD CHEST (3x)!</b> (+{profit:,} net 🪙)"
            elif got == "silver":
                profit = max(10, wager // 2)
                new_bal = DB.record_game_result(chat_id, user_id, profit, True)
                outcome = f"🥈 <b>SILVER CHEST (1.5x)!</b> (+{profit:,} net 🪙)"
            else:
                new_bal = DB.record_game_result(chat_id, user_id, -wager, False)
                outcome = f"💨 <b>EMPTY BOX!</b> (-{wager:,} 🪙)"
            rank, _, _ = get_rank_info(new_bal)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('MYSTERY BOX RESULT', '🎁', 'double')}\n"
                f"{outcome}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=post_game_keyboard("box"),
            )
        return



    # --- LIVE AVIATOR MULTIPLAYER CALLBACKS ---
    if data.startswith("avi:"):
        parts = data.split(":")
        target_cid = int(parts[1])
        action = parts[2]
        session = AVIATOR_SESSIONS.get(target_cid)
        if not session:
            await query.answer("Flight already ended!", show_alert=True)
            return

        if action == "launch":
            if session["status"] == "lobby":
                session["status"] = "launching"
                await query.answer("🛫 Taking off now!")
            else:
                await query.answer("Already flying!")
            return

        if action == "join":
            if session["status"] != "lobby":
                await query.answer("✈️ Plane already took off! Wait for next flight.", show_alert=True)
                return
            async with USER_LOCKS[user_id]:
                if user_id in session["players"]:
                    await query.answer("You are already onboard!", show_alert=False)
                    return
                ok, wager, bal = _check_and_resolve_wager(user_id)
                if not ok:
                    await query.answer(f"Need {wager:,} coins (You have {bal:,}).", show_alert=True)
                    return
                DB.adjust_coins(user_id, -wager)
                session["players"][user_id] = {"name": query.from_user.first_name, "wager": wager}
                await query.answer(f"🎟️ Boarded with {wager:,} coins!", show_alert=False)
                await safe_edit_text(
                    msg, _aviator_flight_text(session), reply_markup=_aviator_keyboard(target_cid, "lobby")
                )
            return

        if action == "cashout":
            async with USER_LOCKS[user_id]:
                if session["status"] != "flying":
                    await query.answer("💥 Too late! Plane already crashed!", show_alert=True)
                    return
                if user_id not in session["players"]:
                    await query.answer("You didn't board this flight!", show_alert=True)
                    return
                if user_id in session["cashed"]:
                    await query.answer("Already cashed out!", show_alert=False)
                    return
                mult = float(session["multiplier"])
                if mult <= 1.0:
                    await query.answer("⏳ Wait for takeoff (>1.00x)!", show_alert=False)
                    return
                wager = int(session["players"][user_id]["wager"])
                payout = int(wager * mult)
                session["cashed"][user_id] = {
                    "name": query.from_user.first_name,
                    "mult": mult,
                    "payout": payout,
                }
                DB.record_game_result(target_cid, user_id, payout, True, net_score_delta=payout - wager)
                await query.answer(f"💰 Cashed out at {mult:.2f}x! (+{payout:,} coins)", show_alert=True)
            return

    # --- GROUP JACKPOT POT CALLBACKS ---
    if data.startswith("pot:"):
        parts = data.split(":")
        target_cid = int(parts[1])
        action = parts[2]
        session = POT_SESSIONS.get(target_cid)
        if not session:
            await query.answer("Pot already finished!", show_alert=True)
            return
        if action == "join":
            async with USER_LOCKS[user_id]:
                if user_id in session["players"]:
                    await query.answer("You already joined this pot!", show_alert=False)
                    return
                ok, wager, bal = _check_and_resolve_wager(user_id)
                if not ok:
                    await query.answer(f"Need {wager:,} coins (You have {bal:,}).", show_alert=True)
                    return
                DB.adjust_coins(user_id, -wager)
                session["players"][user_id] = {"name": query.from_user.first_name, "wager": wager}
                await query.answer(f"🎟️ Joined pot with {wager:,} coins!")
                await safe_edit_text(msg, _pot_text(session), reply_markup=_pot_keyboard(target_cid))
            return
        if action == "cancel":
            if user_id != session["host"]:
                await query.answer("Only the host can cancel this pot!", show_alert=True)
                return
            async with CHAT_LOCKS[target_cid]:
                sess = POT_SESSIONS.pop(target_cid, None)
                if not sess:
                    await query.answer("Already ended!", show_alert=True)
                    return
                for uid, p in sess["players"].items():
                    DB.adjust_coins(uid, int(p["wager"]))
            await query.answer("Pot cancelled & all coins refunded!", show_alert=True)
            await safe_edit_text(msg, "❌ <b>Group Jackpot Pot cancelled.</b> All bets refunded.", reply_markup=post_game_keyboard("pot"))
            return
        if action == "draw":
            if len(session["players"]) < 2:
                await query.answer("⚠️ Kam se kam 2 players chahiye! (Or host can Cancel & Refund)", show_alert=True)
                return
            if user_id not in session["players"]:
                await query.answer("Only joined players can draw!", show_alert=True)
                return
            async with CHAT_LOCKS[target_cid]:
                sess = POT_SESSIONS.pop(target_cid, None)
                if not sess:
                    await query.answer("Pot already finished!", show_alert=True)
                    return
            await query.answer()
            players = session["players"]
            total_pot = sum(int(p["wager"]) for p in players.values())
            uids = list(players.keys())
            weights = [int(players[u]["wager"]) for u in uids]
            winner_id = random.choices(uids, weights=weights, k=1)[0]
            winner_name = players[winner_id]["name"]
            winner_wager = int(players[winner_id]["wager"])
            for uid, p in players.items():
                if uid == winner_id:
                    DB.record_game_result(
                        target_cid, uid, total_pot, True, net_score_delta=total_pot - winner_wager
                    )
                else:
                    DB.record_game_result(target_cid, uid, 0, False, net_score_delta=-int(p["wager"]))
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('JACKPOT POT WINNER!', '🏆', 'double')}\n"
                f"👑 <b>Winner:</b> {html.escape(winner_name)}\n"
                f"💰 <b>Won Entire Pool:</b> <code>+{total_pot:,}</code> 🪙 ({len(players)} players)!",
                reply_markup=post_game_keyboard("pot"),
            )
            return

    # --- GROUP DICE ROYALE CALLBACKS ---
    if data.startswith("gdice:"):
        parts = data.split(":")
        target_cid = int(parts[1])
        action = parts[2]
        session = GDICE_SESSIONS.get(target_cid)
        if not session:
            await query.answer("Dice round already finished!", show_alert=True)
            return
        if action == "roll":
            async with USER_LOCKS[user_id]:
                if user_id in session["players"]:
                    await query.answer("You already rolled!", show_alert=False)
                    return
                ok, wager, bal = _check_and_resolve_wager(user_id)
                if not ok:
                    await query.answer(f"Need {wager:,} coins (You have {bal:,}).", show_alert=True)
                    return
                DB.adjust_coins(user_id, -wager)
                roll = random.randint(1, 6)
                session["players"][user_id] = {
                    "name": query.from_user.first_name,
                    "wager": wager,
                    "roll": roll,
                }
                await query.answer(f"🎲 You rolled a {roll}!")
                await safe_edit_text(msg, _gdice_text(session), reply_markup=_gdice_keyboard(target_cid))
            return
        if action == "cancel":
            if user_id != session["host"]:
                await query.answer("Only the host can cancel!", show_alert=True)
                return
            async with CHAT_LOCKS[target_cid]:
                sess = GDICE_SESSIONS.pop(target_cid, None)
                if not sess:
                    await query.answer("Already ended!", show_alert=True)
                    return
                for uid, p in sess["players"].items():
                    DB.adjust_coins(uid, int(p["wager"]))
            await query.answer("Dice Royale cancelled & refunded!", show_alert=True)
            await safe_edit_text(msg, "❌ <b>Group Dice Royale cancelled.</b> All bets refunded.", reply_markup=post_game_keyboard("gdice"))
            return
        if action == "finish":
            if len(session["players"]) < 2:
                await query.answer("⚠️ Kam se kam 2 players chahiye! (Or host can Cancel & Refund)", show_alert=True)
                return
            if user_id not in session["players"]:
                await query.answer("Only joined players can finish the round!", show_alert=True)
                return
            async with CHAT_LOCKS[target_cid]:
                sess = GDICE_SESSIONS.pop(target_cid, None)
                if not sess:
                    await query.answer("Dice round already finished!", show_alert=True)
                    return
            await query.answer()
            players = session["players"]
            total_pot = sum(int(p["wager"]) for p in players.values())
            max_roll = max(int(p["roll"]) for p in players.values())
            winners = [uid for uid, p in players.items() if int(p["roll"]) == max_roll]
            share = total_pot // len(winners)
            for uid, p in players.items():
                if uid in winners:
                    DB.record_game_result(
                        target_cid, uid, share, True, net_score_delta=share - int(p["wager"])
                    )
                else:
                    DB.record_game_result(target_cid, uid, 0, False, net_score_delta=-int(p["wager"]))
            w_names = ", ".join(html.escape(players[u]["name"]) for u in winners)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('DICE ROYALE WINNER!', '🎲', 'double')}\n"
                f"👑 <b>Winner(s) (Rolled {max_roll}):</b> {w_names}\n"
                f"💰 <b>Payout:</b> <code>{share:,}</code> 🪙 each!",
                reply_markup=post_game_keyboard("gdice"),
            )
            return

    # --- GROUP REFLEX RACE CALLBACKS ---
    if data.startswith("race:"):
        parts = data.split(":")
        target_cid = int(parts[1])
        picked = int(parts[2])
        async with CHAT_LOCKS[target_cid]:
            session = RACE_SESSIONS.get(target_cid)
            if not session or session.get("winner") is not None:
                await query.answer("Race already ended!", show_alert=False)
                return
            if picked != int(session["target"]):
                await query.answer("❌ Wrong tile! Tap ⚡!", show_alert=False)
                return
            session["winner"] = user_id
            RACE_SESSIONS.pop(target_cid, None)
        reward = int(session["reward"])
        new_bal = DB.record_game_result(target_cid, user_id, reward, True)
        await query.answer(f"⚡ FASTEST! +{reward} coins!", show_alert=True)
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('REFLEX RACE WINNER!', '⚡', 'double')}\n"
            f"🏆 <b>{html.escape(query.from_user.first_name)}</b> tapped ⚡ first! (+{reward} 🪙)\n"
            f"💰 Balance: <code>{new_bal:,}</code> 🪙",
            reply_markup=post_game_keyboard("race"),
        )
        return

    # --- ROULETTE CALLBACKS ---
    if data.startswith("roul:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("Not your spin!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            pick = parts[2]
            for sp in ("🎡 Spinning... 🔴 ⚫ 🟢", "🎡 Ball bouncing... ⚫ 🔴 ⚫"):
                await safe_edit_text(msg, sp)
                await asyncio.sleep(0.28)
            roll = random.randint(0, 36)
            color = "green" if roll == 0 else ("red" if roll % 2 == 1 else "black")
            c_emoji = {"red": "🔴", "black": "⚫", "green": "🟢"}[color]
            if pick == color:
                mult = 13 if color == "green" else 1
                profit = wager * mult
                new_bal = DB.record_game_result(chat_id, user_id, profit, True)
                outcome = f"🏆 <b>WIN!</b> (+{profit:,} net 🪙)"
            else:
                new_bal = DB.record_game_result(chat_id, user_id, -wager, False)
                outcome = f"💀 <b>LOSS!</b> (-{wager:,} 🪙)"
            rank, _, _ = get_rank_info(new_bal)
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header('ROULETTE RESULT', '🎡', 'double')}\n"
                f"🎯 Landed: {c_emoji} <b>{roll} ({color.upper()})</b>\n"
                f"{outcome}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=post_game_keyboard("roulette"),
            )
        return



    # --- COLOR TRADING (WINGO) RESOLUTION ---
    if data.startswith("ct:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("Not your trade!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            gid, pick = parts[2], parts[3]
            tag = GAME_INDEX[gid][3].get("tag", "WinGo") if gid in GAME_INDEX else "WinGo"
            for sec in (3, 2, 1):
                await safe_edit_text(
                    msg,
                    f"🎨 <b>{tag}</b> — Drawing in <code>{sec}s</code>...\n"
                    f"🎯 Your Pick: <b>{pick.upper()}</b> (<code>{wager:,}</code> 🪙)\n"
                    f"{TypographyEngine.progress_bar(4 - sec, 3, 9, '◆', '◇')}",
                )
                await asyncio.sleep(0.35)
            num = random.randint(0, 9)
            size = "big" if num >= 5 else "small"
            if num in (0, 5):
                color = "violet"
                c_icon = "🟣"
            elif num % 2 == 1:
                color = "green"
                c_icon = "🟢"
            else:
                color = "red"
                c_icon = "🔴"
            COLOR_HISTORY.append(c_icon)
            if len(COLOR_HISTORY) > 20:
                del COLOR_HISTORY[:-12]

            won = False
            mult = 0.0
            if pick == "violet" and color == "violet":
                won, mult = True, 4.5
            elif pick in ("green", "red") and color == pick:
                won, mult = True, 2.0
            elif pick in ("big", "small") and size == pick:
                won, mult = True, 2.0

            net = int(wager * mult) - wager if won else -wager
            new_bal = DB.record_game_result(chat_id, user_id, net, won)
            rank, _, _ = get_rank_info(new_bal)
            status = f"🏆 <b>WIN ({mult}x)!</b> (+{net:,} 🪙)" if won else f"💀 <b>LOSS!</b> (-{wager:,} 🪙)"
            kb = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("🔁 Trade Again", callback_data=f"playcat:{gid}"),
                        InlineKeyboardButton("💰 Bet", callback_data="menu:bet"),
                    ],
                    [
                        InlineKeyboardButton("⬅️ Color Menu", callback_data="cat:color"),
                        InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
                    ],
                ]
            )
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header(f'{tag} RESULT', '🎨', 'double')}\n"
                f"🎱 Number: <b>{num}</b>  |  Color: {c_icon} <b>{color.upper()}</b>  |  Size: <b>{size.upper()}</b>\n"
                f"📊 Trend: {' '.join(COLOR_HISTORY[-8:])}\n"
                f"{status}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=kb,
            )
        return

    # --- LIVE TRADING GRAPH RESOLUTION ---
    if data.startswith("tr:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("Not your position!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            gid, direction = parts[2], parts[3]
            cfg = GAME_INDEX[gid][3] if gid in GAME_INDEX else {"asset": "BTC/USD", "base": 96400.0, "vol": 250.0, "mult": 1.95}
            asset = cfg["asset"]
            entry = float(cfg["base"]) + random.uniform(-float(cfg["vol"]) * 0.2, float(cfg["vol"]) * 0.2)
            vol = float(cfg["vol"])
            mult = float(cfg.get("mult", 1.95))
            pts = [entry]

            for tick in range(1, 5):
                nxt = max(0.01, pts[-1] + random.uniform(-vol * 0.6, vol * 0.6))
                pts.append(nxt)
                pct = ((nxt - entry) / entry) * 100
                arrow = "📈" if nxt >= entry else "📉"
                await safe_edit_text(
                    msg,
                    f"{TypographyEngine.header(f'{asset} LIVE POSITION', arrow, 'double')}\n"
                    f"🎯 Side: <b>{'🟢 BUY (UP)' if direction == 'up' else '🔴 SELL (DOWN)'}</b> (<code>{wager:,}</code> 🪙)\n"
                    f"📍 Entry: <code>${entry:,.3f}</code>  →  Live: <code>${nxt:,.3f}</code> (<code>{pct:+.2f}%</code>)\n"
                    f"📊 Chart: <code>{_render_sparkline(pts)}</code>\n"
                    f"⏱️ Candle closing... {TypographyEngine.progress_bar(tick, 4, 8, '█', '░')}",
                )
                await asyncio.sleep(0.42)

            final_price = pts[-1]
            pct = ((final_price - entry) / entry) * 100
            won = (direction == "up" and final_price > entry) or (direction == "down" and final_price < entry)
            net = int(wager * mult) - wager if won else -wager
            new_bal = DB.record_game_result(chat_id, user_id, net, won)
            rank, _, _ = get_rank_info(new_bal)
            status = f"🏆 <b>PROFIT ({mult}x)!</b> (+{net:,} 🪙)" if won else f"💀 <b>STOPPED OUT!</b> (-{wager:,} 🪙)"
            kb = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("🔁 Trade Again", callback_data=f"playcat:{gid}"),
                        InlineKeyboardButton("💰 Bet", callback_data="menu:bet"),
                    ],
                    [
                        InlineKeyboardButton("⬅️ Trading Menu", callback_data="cat:trading"),
                        InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
                    ],
                ]
            )
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header(f'{asset} TRADE CLOSED', '📈' if won else '📉', 'double')}\n"
                f"📍 Entry: <code>${entry:,.3f}</code>  →  Close: <code>${final_price:,.3f}</code> (<code>{pct:+.2f}%</code>)\n"
                f"📊 Final Graph: <code>{_render_sparkline(pts)}</code>\n"
                f"{status}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=kb,
            )
        return

    # --- CHOICE ENGINE RESOLUTION ---
    if data.startswith("cg:"):
        parts = data.split(":")
        if not _owner_matches(parts):
            await query.answer("Not your game!", show_alert=True)
            return
        await query.answer()
        async with USER_LOCKS[user_id]:
            ok, wager, bal = _check_and_resolve_wager(user_id)
            if not ok:
                await _insufficient_msg(msg, wager, bal, True)
                return
            gid, opt_idx = parts[2], int(parts[3])
            cat_key, _, _, cfg = GAME_INDEX[gid]
            lbl, mult, win_prob = cfg["opts"][opt_idx]
            await safe_edit_text(msg, f"{cfg['icon']} <b>{cfg['title']}</b>\n⚡ Resolving <b>{lbl}</b>...")
            await asyncio.sleep(0.32)
            won = random.random() < float(win_prob)
            net = int(wager * float(mult)) - wager if won else -wager
            new_bal = DB.record_game_result(chat_id, user_id, net, won)
            rank, _, _ = get_rank_info(new_bal)
            status = f"🏆 <b>YOU WIN!</b> (+{net:,} 🪙)" if won else f"💀 <b>LOSS!</b> (-{wager:,} 🪙)"
            kb = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("🔁 Play Again", callback_data=f"playcat:{gid}"),
                        InlineKeyboardButton("💰 Bet", callback_data="menu:bet"),
                    ],
                    [
                        InlineKeyboardButton("⬅️ Category", callback_data=f"cat:{cat_key}"),
                        InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
                    ],
                ]
            )
            await safe_edit_text(
                msg,
                f"{TypographyEngine.header(cfg['title'], cfg['icon'], 'double')}\n"
                f"🎯 Pick: <b>{lbl}</b>\n{status}\n💰 Balance: <code>{new_bal:,}</code> 🪙 ({rank})",
                reply_markup=kb,
            )
        return

    # --- AUTO-QUIZ / GROUP QUIZ DROP RESOLUTION ---
    if data.startswith("aq:"):
        parts = data.split(":")
        target_cid = int(parts[1])
        picked = int(parts[2])
        session = AUTOQUIZ_SESSIONS.get(target_cid)
        if not session or session.get("winner") is not None:
            await query.answer("Quiz already solved!", show_alert=False)
            return
        if picked != int(session["ans"]):
            await query.answer("❌ Wrong answer! Try again!", show_alert=False)
            return
        session["winner"] = user_id
        AUTOQUIZ_SESSIONS.pop(target_cid, None)
        reward = int(session["reward"])
        new_bal = DB.record_game_result(target_cid, user_id, reward, True)
        await query.answer(f"🎉 CORRECT! +{reward} coins!", show_alert=True)
        kb = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("🧠 Next Quiz", callback_data="playcat:pt_quizdrop"),
                    InlineKeyboardButton("🎮 All Games", callback_data="menu:games"),
                ]
            ]
        )
        await safe_edit_text(
            msg,
            f"{TypographyEngine.header('QUIZ SOLVED!', '🏆', 'double')}\n"
            f"👑 <b>Winner:</b> {html.escape(query.from_user.first_name)}\n"
            f"✅ <b>Answer:</b> <code>{html.escape(str(session['answer_text']))}</code>\n"
            f"🪙 <b>Reward:</b> +{reward} 🪙  |  💰 Balance: <code>{new_bal:,}</code>",
            reply_markup=kb,
        )
        return


    # --- MULTIPLAYER CARTOON ITEM BETTING CALLBACKS ---
    if data.startswith("cbet:"):
        parts = data.split(":")
        room_id = parts[1]
        action = parts[2]
        room = CARTOON_BET_ROOMS.get(room_id)
        if not room or room.get("closed"):
            await query.answer("Ye betting round khatam ho chuka hai!", show_alert=True)
            return

        if action == "bet":
            raw_val = parts[3]
            await place_cartoon_bet_amount(
                msg, context.bot, room_id, user_id, query.from_user.first_name, raw_val, query=query
            )
            return

        if action == "custom":
            _, bal, _ = DB.get_effective_wager(user_id)
            PENDING_CUSTOM_BET[user_id] = {"mode": "cbet_room", "room_id": room_id, "chat_id": chat_id}
            await query.answer("Type your custom bet amount in chat!", show_alert=False)
            await msg.reply_text(
                f"✏️ <b>{html.escape(query.from_user.first_name)}</b>, type your Custom Bet for "
                f"{room['item']['emoji']} <b>{room['item']['name']}</b> (Room <code>{room_id}</code>):\n"
                f"🏦 Wallet: <code>{bal:,}</code> 🪙  |  Type <code>cancel</code> to abort.",
                parse_mode=ParseMode.HTML,
            )
            return

        if action == "cancel":
            if user_id != room["host"]:
                await query.answer("Sirf room host cancel kar sakta hai!", show_alert=True)
                return
            async with CHAT_LOCKS[room["origin_chat"]]:
                if room.get("closed"):
                    await query.answer("Already closed!", show_alert=True)
                    return
                room["closed"] = True
                CARTOON_BET_ROOMS.pop(room_id, None)
                for uid, p in room["players"].items():
                    DB.adjust_coins(uid, int(p["wager"]))
            await query.answer("Room cancelled & all coins refunded!", show_alert=True)
            end_kb = InlineKeyboardMarkup(
                [[InlineKeyboardButton("🎪 New Cartoon Bet", callback_data="game:itembet"), InlineKeyboardButton("🏠 Home", callback_data="menu:home")]]
            )
            await _sync_cbet_room_messages(
                context.bot,
                room,
                caption=f"❌ <b>Cartoon Bet Room <code>{room_id}</code> Cancelled.</b>\nAll players' coins have been refunded 100%.",
                markup=end_kb,
            )
            return

        if action == "draw":
            if len(room["players"]) < 2:
                await query.answer("⚠️ Kam se kam 2 players chahiye! Dosto ko Invite karo!", show_alert=True)
                return
            if user_id not in room["players"] and user_id != room["host"]:
                await query.answer("Sirf bet lagane wale players ya host draw kar sakte hain!", show_alert=True)
                return
            async with CHAT_LOCKS[room["origin_chat"]]:
                if room.get("closed"):
                    await query.answer("Round already finished!", show_alert=True)
                    return
                room["closed"] = True
                CARTOON_BET_ROOMS.pop(room_id, None)

            await query.answer("🎰 Spinning Cartoon Item Pot!")
            item = room["item"]
            players = room["players"]
            total_pot = sum(int(p["wager"]) for p in players.values())
            bonus = int(total_pot * (int(item["bonus_pct"]) / 100.0))
            grand_prize = total_pot + bonus
            uids = list(players.keys())
            weights = [int(players[u]["wager"]) for u in uids]
            winner_id = random.choices(uids, weights=weights, k=1)[0]
            winner_name = players[winner_id]["name"]
            winner_wager = int(players[winner_id]["wager"])

            for uid, p in players.items():
                if uid == winner_id:
                    DB.record_game_result(
                        room["origin_chat"], uid, grand_prize, True, net_score_delta=grand_prize - winner_wager
                    )
                else:
                    DB.record_game_result(
                        room["origin_chat"], uid, 0, False, net_score_delta=-int(p["wager"])
                    )

            board = "\n".join(
                f"{'🏆' if u == winner_id else '•'} {html.escape(p['name'])} — <code>{p['wager']:,}</code> 🪙"
                for u, p in sorted(players.items(), key=lambda kv: kv[1]["wager"], reverse=True)
            )
            win_cap = (
                f"{TypographyEngine.header('CARTOON BET WINNER!', '🏆', 'double')}\n"
                f"🎁 <b>Item Won:</b> {item['emoji']} <b>{item['name']}</b>\n"
                f"👑 <b>Champion:</b> <b>{html.escape(winner_name)}</b>\n"
                f"💰 <b>Payout:</b> <code>+{grand_prize:,}</code> 🪙 (Pot <code>{total_pot:,}</code> + <code>{bonus:,}</code> Item Bonus)\n\n"
                f"👥 <b>Players ({len(players)}):</b>\n{board}"
            )
            end_kb = InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("🔄 Next Random Cartoon Item", callback_data="game:itembet")],
                    [
                        InlineKeyboardButton("🎮 All Games", callback_data="menu:games"),
                        InlineKeyboardButton("🏠 Home", callback_data="menu:home"),
                    ],
                ]
            )
            await _sync_cbet_room_messages(context.bot, room, caption=win_cap, markup=end_kb)
            return


# ==============================================================================
# GLOBAL ERROR HANDLER & STARTUP COMMAND MENU
# ==============================================================================

async def global_error_handler(
    update: object, context: ContextTypes.DEFAULT_TYPE
) -> None:
    logger.exception("Unhandled exception: %s", context.error)


async def post_init(application: Application) -> None:
    public_commands = [
        BotCommand("start", "Launch Arcade Vault Pro menu"),
        BotCommand("games", "Open 20+ solo & group games"),
        BotCommand("itembet", "Multiplayer Cartoon Item Betting (2+ Players)"),
        BotCommand("aviator", "Live multiplayer Aviator flight"),
        BotCommand("pot", "Group Jackpot Pot (multiplayer)"),
        BotCommand("gdice", "Group Dice Royale (multiplayer)"),
        BotCommand("race", "Group Fast-Finger Race"),
        BotCommand("bet", "Set custom or MAX bet"),
        BotCommand("wallet", "Balance, rank & badges"),
        BotCommand("ranks", "View all wealth rank tiers"),
        BotCommand("refer", "Invite friends & earn coins"),
        BotCommand("daily", "Claim daily bonus"),
        BotCommand("weekly", "Claim weekly jackpot"),
        BotCommand("work", "Work shift for coins"),
        BotCommand("shop", "Buy VIP badges"),
        BotCommand("pay", "Send coins to a user"),
        BotCommand("top", "Global leaderboard"),
        BotCommand("ctop", "Chat leaderboard"),
        BotCommand("ai", "Ask Free AI Assistant"),
        BotCommand("id", "Check User ID & Chat ID"),
        BotCommand("help", "Command guide"),
    ]
    try:
        await application.bot.set_my_commands(public_commands)
    except TelegramError as exc:
        logger.warning("Could not set bot commands: %s", exc)
    # AutoQuiz disabled by owner request
    # asyncio.create_task(autoquiz_scheduler_loop(application))


# ==============================================================================
# APPLICATION BOOTSTRAP
# ==============================================================================

def build_application() -> Application:
    app = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()

    # Passive tracking
    app.add_handler(MessageHandler(filters.ALL, passive_tracker), group=-1)
    app.add_handler(ChatMemberHandler(track_my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))

    # Public commands
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("games", games_cmd))
    app.add_handler(CommandHandler("bet", bet_cmd))
    app.add_handler(CommandHandler(["wallet", "bal", "profile"], wallet_cmd))
    app.add_handler(CommandHandler("ranks", ranks_cmd))
    app.add_handler(CommandHandler("refer", refer_cmd))
    app.add_handler(CommandHandler("daily", daily_cmd))
    app.add_handler(CommandHandler("weekly", weekly_cmd))
    app.add_handler(CommandHandler("work", work_cmd))
    app.add_handler(CommandHandler(["pay", "give"], pay_cmd))
    app.add_handler(CommandHandler("shop", shop_cmd))
    app.add_handler(CommandHandler(["inv", "inventory"], inv_cmd))
    app.add_handler(CommandHandler("top", top_cmd))
    app.add_handler(CommandHandler("ctop", ctop_cmd))
    app.add_handler(CommandHandler(["ai", "ask"], ai_cmd))
    app.add_handler(CommandHandler("id", id_cmd))

    # 16 Arcade Games
    app.add_handler(CommandHandler("dice", dice_cmd))
    app.add_handler(CommandHandler("slots", slots_cmd))
    app.add_handler(CommandHandler("flip", flip_cmd))
    app.add_handler(CommandHandler("rps", rps_cmd))
    app.add_handler(CommandHandler("bomb", bomb_cmd))
    app.add_handler(CommandHandler("hunt", hunt_cmd))
    app.add_handler(CommandHandler("trivia", trivia_cmd))
    app.add_handler(CommandHandler("highlow", highlow_cmd))
    app.add_handler(CommandHandler("mines", mines_cmd))
    app.add_handler(CommandHandler("wheel", wheel_cmd))
    app.add_handler(CommandHandler("vault", vault_cmd))
    app.add_handler(CommandHandler("math", math_cmd))
    app.add_handler(CommandHandler(["bj", "blackjack"], bj_cmd))
    app.add_handler(CommandHandler("crash", crash_cmd))
    app.add_handler(CommandHandler("penalty", penalty_cmd))
    app.add_handler(CommandHandler("box", box_cmd))
    app.add_handler(CommandHandler(["itembet", "cbet", "cartoonbet"], itembet_cmd))
    app.add_handler(CommandHandler(["aviator", "av"], aviator_cmd))
    app.add_handler(CommandHandler("pot", pot_cmd))
    app.add_handler(CommandHandler("gdice", gdice_cmd))
    app.add_handler(CommandHandler("race", race_cmd))
    app.add_handler(CommandHandler(["roulette", "roul"], roulette_cmd))
    app.add_handler(CommandHandler("plinko", plinko_cmd))
    app.add_handler(CommandHandler("checkperms", checkperms_cmd))
    app.add_handler(CommandHandler(["color", "wingo"], color_cmd))
    app.add_handler(CommandHandler(["trade", "trading"], trade_cmd))
    app.add_handler(CommandHandler("autoquiz", autoquiz_cmd))
    app.add_handler(CommandHandler("dropquiz", dropquiz_cmd))

    # Owner & Operator Full-Access commands
    app.add_handler(CommandHandler(["panel", "owner", "admin"], panel_cmd))
    app.add_handler(CommandHandler("allow", allow_cmd))
    app.add_handler(CommandHandler("revoke", revoke_cmd))
    app.add_handler(CommandHandler("allowed", allowed_cmd))
    app.add_handler(CommandHandler("promot", promot_cmd))
    app.add_handler(CommandHandler("demote", demote_cmd))
    app.add_handler(CommandHandler("bcast", bcast_cmd))
    app.add_handler(CommandHandler("gbcast", gbcast_cmd))
    app.add_handler(CommandHandler("pbcast", pbcast_cmd))
    app.add_handler(CommandHandler("bcast_settings", bcast_settings_cmd))
    app.add_handler(CommandHandler("setbcastmsg", setbcastmsg_cmd))
    app.add_handler(CommandHandler("clearbcastmsg", clearbcastmsg_cmd))
    app.add_handler(CommandHandler("toggle_op_bcast", toggle_op_bcast_cmd))
    app.add_handler(CommandHandler("addcmd", addcmd_cmd))
    app.add_handler(CommandHandler("delcmd", delcmd_cmd))
    app.add_handler(CommandHandler("listcmds", listcmds_cmd))
    app.add_handler(CommandHandler(["addcoins", "gift"], addcoins_cmd))
    app.add_handler(CommandHandler(["removecoins", "deduct", "subcoins"], removecoins_cmd))
    app.add_handler(CommandHandler("setcoins", setcoins_cmd))
    app.add_handler(CommandHandler("resetuser", resetuser_cmd))
    app.add_handler(CommandHandler("userinfo", userinfo_cmd))
    app.add_handler(CommandHandler("ban", ban_cmd))
    app.add_handler(CommandHandler("unban", unban_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CommandHandler("chats", chats_cmd))
    app.add_handler(CommandHandler("flushgames", flushgames_cmd))
    app.add_handler(CommandHandler("leavechat", leavechat_cmd))
    app.add_handler(CommandHandler("backup", backup_cmd))

    # Dynamic custom commands & text-reply games
    app.add_handler(MessageHandler(filters.COMMAND, custom_command_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, active_text_game_handler))

    # Inline callbacks & error handler
    app.add_handler(CallbackQueryHandler(callback_router))
    app.add_error_handler(global_error_handler)

    return app


def start_health_server() -> None:
    """Bind a lightweight HTTP server on 0.0.0.0:$PORT for Render & UptimeRobot."""
    port_str = os.getenv("PORT", "").strip()
    if not port_str.isdigit():
        return
    port = int(port_str)

    class _HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"OK - Arcade Vault Pro Bot is running")

        def do_HEAD(self) -> None:
            self.send_response(200)
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info("Health-check HTTP server listening on 0.0.0.0:%s", port)


def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        raise RuntimeError("Set BOT_TOKEN before running.")
    start_health_server()
    try:
        import runner_bot
        runner_bot.start_in_background()
        logger.info("Runner bot background thread started.")
    except Exception as exc:
        logger.warning("Runner bot failed to start: %s", exc)
    application = build_application()
    logger.info("Arcade Vault Pro v3 starting polling for OWNER_CHAT_ID=%s...", OWNER_CHAT_ID)
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
