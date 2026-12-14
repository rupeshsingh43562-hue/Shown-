# SHOWN X STORE BOT

from __future__ import annotations
import os
import asyncio
import html
import json
import logging
import random
import re
import unicodedata
import difflib
import secrets
import string
import time
import traceback
import hashlib
import io
import tempfile
from datetime import datetime, timedelta, timezone

import sqlite3
import csv
import shutil
import zipfile
from pathlib import Path
from telegram import (
    CopyTextButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputFile,
    InputMediaAnimation,
    InputMediaPhoto,
    InputMediaVideo,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.constants import ParseMode
from telegram.error import BadRequest, NetworkError, RetryAfter, TelegramError
from telegram.request import HTTPXRequest
from telegram.ext import (
    Application,
    ApplicationBuilder,
    ApplicationHandlerStop,
    CallbackQueryHandler,
    ChatJoinRequestHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    TypeHandler,
    filters,
)


# ============================================================
# EASY CONFIGURATION — edit these values directly, no .env needed
# ============================================================
APP_NAME = "Sʜᴏᴡɴ ꭙ Fɪʟᴇ Sᴛᴏʀᴇ"
BOT_TOKEN = os.environ.get('BOT_TOKEN', '9060308096:AAFfViC8SBLwv-mY8ABNpDHx3SS6hhNMx5o').strip()  # Set with: export BOT_TOKEN='YOUR_NEW_BOT_TOKEN'
OWNER_USERNAME = "@ShownOfficial"  # Owner handle (for reference)
OWNER_ID = 8695946179  # Numeric Telegram user ID
SQLITE_DB_PATH = os.environ.get("SQLITE_DB_PATH", "bot.db").strip() or "bot.db"
# Set by the main process for clone subprocesses so they can validate isolation
# against the real main database path instead of deriving it from their own DB.
MAIN_SQLITE_DB_PATH = os.environ.get("MAIN_SQLITE_DB_PATH", "").strip()
BOT_USERNAME = ""  # Optional; auto-detected on startup
USER_LOG_CHANNEL_ID = 0  # 0 disables user activity logs
RICH_MESSAGES_ENABLED = False
CONCURRENT_UPDATES = 512
HEALTH_CHECK_PORT = int(os.environ.get("PORT", 10000))  # Fixed port; configure your hosting service to use this port
BOT_VERSION = "v18.3-user-feature-hub"
# Transparent team multi-instance: label shown in shared logs (e.g. "ShownX-Main", "Team-Riya")
INSTANCE_LABEL = os.environ.get("INSTANCE_LABEL", "").strip()
# Clone/team subprocess id (set by main when spawning). 0 = main bot.
TEAM_INSTANCE_ID = int(os.environ.get("TEAM_INSTANCE_ID", "0") or 0)
# Set by MAIN when spawning a clone process (instance owner + activity log chat).
CLONE_OWNER_USER_ID = int(os.environ.get("CLONE_OWNER_USER_ID", "0") or 0)
CLONE_ACTIVITY_CHAT_ID = int(os.environ.get("CLONE_ACTIVITY_CHAT_ID", "0") or 0)
# ------------------------------------------------------------
# CLONE / TEAM INSTANCE FEATURE SWITCH
# ------------------------------------------------------------
# True  = THIS is your MAIN bot → Clone Bot + Team Instances ON
# False = THIS is a clone/team bot → those features OFF for everyone
#
# Main bot:  leave True
# Har clone bot jo team instance se run ho: yahan False kar do
#   (ya env: export ENABLE_TEAM_CLONE_FEATURES=0)
# ------------------------------------------------------------
# Detect a spawned clone automatically. Previously the default stayed True
# even when CLONE_OWNER_USER_ID was supplied, so clone owners could be treated
# as ordinary users and the clone's admin controls were hidden/guarded.
_clone_env_owner = int(os.environ.get("CLONE_OWNER_USER_ID", "0") or 0)
_team_env_id = int(os.environ.get("TEAM_INSTANCE_ID", "0") or 0)
_ENABLE_TEAM_CLONE_DEFAULT = not (_clone_env_owner > 0 or _team_env_id > 0)
_enable_team_env = os.environ.get("ENABLE_TEAM_CLONE_FEATURES", "").strip().lower()
ENABLE_TEAM_CLONE_FEATURES = (
    _enable_team_env not in ("0", "false", "no", "off")
    if _enable_team_env
    else _ENABLE_TEAM_CLONE_DEFAULT
)
_BOT_INSTANCE = None


def _validate_config() -> None:
    """Fail early with an actionable message if the top-level settings are unchanged."""
    missing = []
    if not BOT_TOKEN or "PASTE_YOUR_" in BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if not isinstance(OWNER_ID, int) or OWNER_ID <= 0:
        missing.append("OWNER_ID (must be your numeric Telegram user ID)")
    if missing:
        raise RuntimeError(
            "Edit the EASY CONFIGURATION block at the top of this file. Set: "
            + ", ".join(missing)
        )


# ============================================================
# PREMIUM EMOJI + TEXT STYLE ENGINE (auto-applied to everything)
# ============================================================
import re as _pre_re
import html as _pre_html

_PREMIUM_EMOJI_IDS_1 = [
    "5967280668885913944", "5258476306152038031", "5213395028038132311", "5260342697075416641",
    "5258236805890710909", "5260450573768990626", "5429571366384842791", "5956561916573782596",
    "5870930636742595124", "5956561916573782596", "5258514780469075716", "5359719332542718652",
    "5463274047771000031", "5282964865349081926", "5418010521309815154", "5372917041193828849",
    "5870930636742595124", "5260379144167890225", "6280818246476111911", "6111547907393987376",
    "5199552030615558774", "6235403472741603087", "5384544226333711035", "6098159343281121498",
    "6319074379175043387", "5445355530111437729", "5258514780469075716", "6100129320225741245",
    "6100384016081361171", "6098236364929635183", "5453957997418004470", "5462921117423384478",
    "6280578093379754919", "5416081784641168838", "6100388225149310843", "5244837092042750681",
    "5258477770735885832", "5375464961822695044", "5359529383319084413", "5257974976094412956",
    "6201822626692734126", "5897850551156084824", "6005986106703613755", "6203998186541948045",
    "6278463693864838049", "5416081784641168838", "5213395028038132311", "6100258190719457801",
    "6100670735213139506", "6098125829651307984", "6219792052599660507", "5409008750893734809",
    "6269400956387987689", "5447203607294265305", "5453902265922376865", "5377599075237502153",
    "5915833712368424979", "5415722218569089767", "5197480146981906157", "5388846172951558229",
    "5305336095863485125", "5388941018714356665", "6319074379175043387", "5305603955793867793",
    "5280816565657300091",
]

_PREMIUM_EMOJI_LIST_1 = [
    "\u2709\ufe0f", "\U0001f512", "\u2705", "\u274c", "\u2b05\ufe0f", "\u27a1\ufe0f", "\U0001f50e",
    "\U0001f4c4", "\U0001f4ca", "\U0001f4c4",
    "\U0001f4c2", "\U0001f48e", "\U0001f635", "\U0001f49d", "\U0001f3ab", "\U0001f680", "\U0001f4ca",
    "\U0001f53c", "\U0001f4ac", "\U0001f451",
    "\U0001fa99", "\u2b50", "\U0001f381", "\U0001f4b0", "\U0001f48e",
    "\U0001f4e4", "\U0001f4c2", "\U0001f6e1", "\U0001f381", "\U0001f4e2", "\U0001f465", "\U0001f6e0",
    "\u2699\ufe0f", "\U0001f7e2", "\U0001f6ab", "\U0001f4c8",
    "\U0001f4c4", "\U0001f3ac", "\u2795", "\U0001f5bc", "\U0001f399", "\U0001f4d6", "\U0001f4f7",
    "\U0001f451", "\u2b50\ufe0f", "\U0001f7e2", "\u2705", "\U0001f534", "\U0001f7e2",
    "\U0001f389", "\U0001f525", "\U0001f3c6", "\U0001f947", "\U0001f948", "\U0001f949", "\U0001f39f",
    "\U0001f3b0", "\U0001f352", "\U0001f34b\u200d\U0001f7e9", "\U0001f347", "\U0001f349", "\U0001f34a",
    "\U0001f48e", "7\ufe0f\u20e3", "\U0001f3b2",
]

_PREMIUM_EMOJI_IDS_2 = [
    "5418010521309815154", "5258500400918587241", "5451732530048802485", "6332591195306334733",
    "6280368657889501500", "5888781182249738113", "6280648681167266267", "6111396350883010682",
    "5258205968025525531", "5444856076954520455", "5258134813302332906", "5350460637182993292",
    "5803057229909202251", "6280712659000107348", "5258331647358540449", "5870930744116776638",
    "6221832909389570589", "6098271033905650109", "5447203607294265305", "5453902265922376865",
    "6222239449518971912", "5458603043203327669", "6203974332293586380", "5260502250815513613",
    "6172537761552142514", "5280774071250872500", "5384490809825450636", "6278178593935728769",
    "6098271033905650109", "6323166881712709901", "6203957491726818885", "5846210329700217522",
    "5258476306152038031", "5258476306152038031", "6334528491844798409", "5462990652943904884",
    "6280289450102628695", "5197434882321567830", "5469641199348363998", "5445353829304387411",
    "5444856076954520455", "6280368657889501500", "6203998186541948045", "5188187560035234546",
    "6100670735213139506",
]

_PREMIUM_EMOJI_LIST_2 = [
    "\U0001f3ab", "\u270d\ufe0f", "\u23f3", "\U0001f51c",
    "\U0001f464", "\U0001f194", "\U0001f4c5", "\u26d3", "\U0001f4f8", "\U0001f9fe", "\U0001f4e6",
    "\U0001f3af", "\u267b\ufe0f", "\U0001f5d1", "\u270d\ufe0f", "\U0001f4cc", "\U0001f31f",
    "\U0001f947", "\U0001f948", "\U0001f949",
    "\u26a1\ufe0f", "\U0001f514", "\U0001f38a", "\U0001f973", "\U0001f340", "\U0001f37e", "\U0001f381",
    "\U0001f6e1", "\U0001f947", "\U0001f948",
    "\u2705", "\u274c", "\u26a0\ufe0f", "\U0001f512", "\U0001f513", "\U0001f477", "\U0001f634",
    "\U0001f4b0", "\U0001f4b5", "\u2b50\ufe0f", "\U0001f4b3", "\U0001f9fe",
    "\U0001f464", "\U0001f451", "\u26d4\ufe0f",
]

PREMIUM_EMOJI_MAP: dict[str, str] = {}
for _emj, _eid in list(zip(_PREMIUM_EMOJI_LIST_1, _PREMIUM_EMOJI_IDS_1)) + list(
    zip(_PREMIUM_EMOJI_LIST_2, _PREMIUM_EMOJI_IDS_2)
):
    PREMIUM_EMOJI_MAP.setdefault(_emj, _eid)
# also register the plain (no variation-selector) form of every emoji
for _emj, _eid in list(PREMIUM_EMOJI_MAP.items()):
    _plain = _emj.replace("\ufe0f", "")
    if _plain and _plain != _emj:
        PREMIUM_EMOJI_MAP.setdefault(_plain, _eid)
    PREMIUM_EMOJI_MAP.setdefault(_emj + "\ufe0f", _eid)


# ---- extra emojis found in bot text that had no premium id yet ----
_EXTRA_PREMIUM_ALIASES = {
    "\U0001f4c1": "\U0001f4c2",      # folder -> open folder
    "\U0001f3e0": "\U0001f4c2",      # house -> open folder
    "\U0001f4cb": "\U0001f9fe",      # clipboard -> receipt
    "\u2796": "\u26d4\ufe0f",         # minus -> no entry
    "\U0001f4dc": "\U0001f4c4",      # scroll -> page
    "\u2b07\ufe0f": "\U0001f4e4",     # down arrow -> inbox
    "\u2b07": "\U0001f4e4",
    "\U0001f4e5": "\U0001f4e4",      # inbox -> outbox
    "\U0001f4dd": "\u270d\ufe0f",     # memo -> writing hand
    "\u270f\ufe0f": "\u270d\ufe0f",
    "\u270f": "\u270d\ufe0f",
    "\U0001f4e1": "\U0001f4e2",      # satellite -> loudspeaker
    "\U0001f50d": "\U0001f50e",      # magnifier
    "\U0001f6a7": "\u26a0\ufe0f",     # construction -> warning
    "\u2754": "\U0001f4ac",          # question -> speech balloon
    "\U0001f3f7\ufe0f": "\U0001f3ab",  # label -> ticket
    "\U0001f3f7": "\U0001f3ab",
    "\U0001f517": "\u26d3",          # link -> chains
    "\U0001f522": "7\ufe0f\u20e3",    # numbers -> 7
    "\U0001f3b5": "\U0001f399",      # music -> mic
    "\U0001f39e\ufe0f": "\U0001f3ac",
    "\U0001f39e": "\U0001f3ac",
    "\U0001f3a5": "\U0001f3ac",      # camera -> clapper
    "\U0001f4e9": "\u2709\ufe0f",     # envelope w/ arrow -> envelope
    "\U0001f44b": "\U0001f464",      # wave -> person
    "\U0001f440": "\U0001f464",      # eyes -> person
    "\U0001f447": "\U0001f4cc",      # down finger -> pin
    "\U0001f552": "\u23f3",          # clock -> hourglass
    "\U0001f4b1": "\U0001f4b0",      # currency -> money bag
    "\U0001f504": "\u267b\ufe0f",     # refresh -> recycle
    "\U0001f34b": "\U0001f352",      # lemon -> cherries
    "\U0001f300": "\u26a1\ufe0f",     # cyclone -> zap
    "\U0001f622": "\U0001f635",      # cry -> dizzy
    "\U0001f511": "\U0001f512",      # key -> lock
    "\U0001f6d2": "\U0001f4b3",      # cart -> card
    "\U0001f4db": "\U0001f194",      # name badge -> id
}
for _src_emj, _ref in _EXTRA_PREMIUM_ALIASES.items():
    _rid = PREMIUM_EMOJI_MAP.get(_ref) or PREMIUM_EMOJI_MAP.get(_ref.replace("\ufe0f", ""))
    if _rid:
        PREMIUM_EMOJI_MAP.setdefault(_src_emj, _rid)
        PREMIUM_EMOJI_MAP.setdefault(_src_emj + "\ufe0f", _rid)
        PREMIUM_EMOJI_MAP.setdefault(_src_emj.replace("\ufe0f", ""), _rid)

# Buy Files uses these exact custom emoji IDs.  Keep the Unicode fallback
# only for Telegram button text; the button monkeypatch converts it to the
# custom icon before sending.
PREMIUM_EMOJI_MAP["📁"] = "5357315181649076022"
PREMIUM_EMOJI_MAP["🪙"] = "5377690785674175481"
PREMIUM_EMOJI_MAP["🆓"] = "5841267724285646096"
PREMIUM_EMOJI_MAP["🛍"] = "5350699789551935589"
PREMIUM_EMOJI_MAP["📁\ufe0f"] = "5357315181649076022"
PREMIUM_EMOJI_MAP["🪙\ufe0f"] = "5377690785674175481"
PREMIUM_EMOJI_MAP["🆓\ufe0f"] = "5841267724285646096"
PREMIUM_EMOJI_MAP["🛍\ufe0f"] = "5350699789551935589"
PREMIUM_EMOJI_MAP["➡️"] = "5325526651222652842"
PREMIUM_EMOJI_MAP["➡"] = "5325526651222652842"
# 💎 Gems + ⭐ Stars (paid currency) — exact custom emoji IDs requested.
GEM_EMOJI_ID = "5463349398677254406"
STAR_EMOJI_ID = "6235403472741603087"
for _k in ("💎", "💎\ufe0f"):
    PREMIUM_EMOJI_MAP[_k] = GEM_EMOJI_ID
for _k in ("⭐", "⭐\ufe0f", "\u2b50", "\u2b50\ufe0f"):
    PREMIUM_EMOJI_MAP[_k] = STAR_EMOJI_ID

_EMOJI_RE = _pre_re.compile(
    "|".join(_pre_re.escape(k) for k in sorted(PREMIUM_EMOJI_MAP, key=len, reverse=True))
)

# ---------------- text style: 𝗙ɪʀꜱᴛ ʟᴇᴛᴛᴇʀ ʙᴏʟᴅ, ʀᴇꜱᴛ ꜱᴍᴀʟʟ ᴄᴀᴩꜱ ----------------
_BOLD_UPPER = {chr(ord("A") + i): chr(0x1D5D4 + i) for i in range(26)}
_SMALL_CAPS = dict(
    zip(
        "abcdefghijklmnopqrstuvwxyz",
        ["\u1d00", "\u0299", "\u1d04", "\u1d05", "\u1d07", "\ua730", "\u0262", "\u029c", "\u026a",
         "\u1d0a", "\u1d0b", "\u029f", "\u1d0d", "\u0274", "\u1d0f", "\u1d29", "q", "\u0280",
         "\ua731", "\u1d1b", "\u1d1c", "\u1d20", "\u1d21", "x", "\u028f", "\u1d22"],
    )
)
_UNSTYLE = {}
_UNSTYLE.update({v: k for k, v in _SMALL_CAPS.items() if v != k})

_SKIP_RE = _pre_re.compile(
    r"(<[^>]+>|&[a-zA-Z#0-9]+;|https?://\S+|@[A-Za-z0-9_]+|/[a-z_]+)"
)
_WORD_RE = _pre_re.compile(r"[A-Za-z]+")


def _style_word(m: "_pre_re.Match[str]") -> str:
    w = m.group(0)
    out = []
    first = True
    for ch in w:
        if first and ch.isalpha():
            out.append(ch.upper())
            first = False
        else:
            out.append(_SMALL_CAPS.get(ch, ch))
    return "".join(out)


def stylize_text(text: str) -> str:
    """Apply the 𝗛ᴇʟʟᴏ Gᴜʏꜱ style, keeping html tags / links / commands intact."""
    if not text:
        return text
    parts = _SKIP_RE.split(text)
    out = []
    in_code = False
    for part in parts:
        if not part:
            continue
        if part.startswith("<"):
            tag = part.lower()
            if tag.startswith("<code") or tag.startswith("<pre"):
                in_code = True
            elif tag.startswith("</code") or tag.startswith("</pre"):
                in_code = False
            out.append(part)
        elif _SKIP_RE.fullmatch(part):
            out.append(part)
        elif in_code:
            out.append(part)
        else:
            out.append(_WORD_RE.sub(_style_word, part))
    return "".join(out)


def unstyle_text(text: str) -> str:
    """Reverse of stylize_text — used to route incoming keyboard button taps."""
    if not text:
        return text
    return "".join(_UNSTYLE.get(ch, ch) for ch in text)


def _wrap_emoji_segment(seg: str) -> str:
    return _EMOJI_RE.sub(
        lambda m: '<tg-emoji emoji-id="%s">%s</tg-emoji>'
        % (PREMIUM_EMOJI_MAP[m.group(0)], m.group(0)),
        seg,
    )


def premiumize_html(text: str) -> str:
    """Replace normal emoji with premium (custom) emoji inside HTML text.

    Skips content that is already inside a <tg-emoji ...>...</tg-emoji> tag
    so a manually-chosen emoji-id never gets silently overwritten by the
    PREMIUM_EMOJI_MAP lookup.
    """
    if not text:
        return text
    parts = _pre_re.split(r"(<tg-emoji[^>]*>.*?</tg-emoji>|<[^>]+>)", text)
    out = []
    in_code = 0
    for p in parts:
        if p.startswith("<tg-emoji") or p.startswith("<"):
            tag = p.lower()
            if tag.startswith(("<code", "<pre")):
                in_code += 1
            elif tag.startswith(("</code", "</pre")):
                in_code = max(0, in_code - 1)
            out.append(p)
        elif in_code:
            out.append(p)
        else:
            out.append(_wrap_emoji_segment(p))
    return "".join(out)


def beautify(text: str, parse_mode=None):
    """Stylize text + swap in premium emoji. Returns (text, parse_mode)."""
    if not text:
        return text, parse_mode
    if parse_mode is None:
        text = _pre_html.escape(text)
        parse_mode = ParseMode.HTML
    elif str(parse_mode).lower() not in ("html", "parsemode.html"):
        # markdown texts: style only, no custom-emoji tags
        return stylize_text(text), parse_mode
    # Keep outgoing HTML messages visually consistent with Telegram's blockquote style.
    styled = premiumize_html(stylize_text(text))
    if not styled.lstrip().startswith("<blockquote"):
        styled = f"<blockquote>{styled}</blockquote>"
    return styled, parse_mode


def _install_premium_style() -> None:
    """Monkeypatch the Bot + keyboard classes so every message/button is styled."""
    from telegram import Bot

    def _patch_text(name: str, field: str) -> None:
        original = getattr(Bot, name, None)
        if original is None or getattr(original, "_premium_patched", False):
            return

        async def wrapper(self, *args, __orig=original, __field=field, **kwargs):
            if __field in kwargs and isinstance(kwargs[__field], str):
                new_text, pm = beautify(kwargs[__field], kwargs.get("parse_mode"))
                kwargs[__field] = new_text
                kwargs["parse_mode"] = pm

            # Retry only connection-establishment failures. Retrying every
            # NetworkError can duplicate a message if Telegram processed it but
            # the response was lost, so ambiguous failures are raised normally.
            for attempt in range(3):
                try:
                    return await __orig(self, *args, **kwargs)
                except NetworkError as exc:
                    cause = exc
                    connection_failure = False
                    seen = set()
                    while cause is not None and id(cause) not in seen:
                        seen.add(id(cause))
                        cause_name = type(cause).__name__
                        if cause_name in {"ConnectError", "ConnectTimeout", "PoolTimeout"}:
                            connection_failure = True
                            break
                        cause = getattr(cause, "__cause__", None) or getattr(cause, "__context__", None)
                    # Some PTB/httpx versions include the cause only in the text.
                    if not connection_failure:
                        msg = str(exc).lower()
                        connection_failure = any(
                            marker in msg for marker in (
                                "httpx.connecterror", "httpx.connecttimeout", "httpx.pooltimeout"
                            )
                        )
                    if not connection_failure or attempt == 2:
                        raise
                    delay = 0.8 * (2 ** attempt)
                    log.warning(
                        "Telegram connection failed for %s (attempt %s/3); retrying in %.1fs: %s",
                        name, attempt + 1, delay, type(exc).__name__,
                    )
                    await asyncio.sleep(delay)

        wrapper._premium_patched = True  # type: ignore[attr-defined]
        setattr(Bot, name, wrapper)

    for _m in ("send_message", "edit_message_text"):
        _patch_text(_m, "text")
    for _m in (
        "send_photo", "send_document", "send_video", "send_audio", "send_voice",
        "send_animation", "send_video_note", "edit_message_caption",
    ):
        _patch_text(_m, "caption")
    # copy_message is intentionally NOT patched: Telegram server-side copy
    # preserves original entities (custom_emoji, blockquote, bold, links…).
    # Beautifying caption here would strip premium emoji entities.

    # callback answers: plain text only (no html / custom emoji support)
    _orig_answer = Bot.answer_callback_query
    if not getattr(_orig_answer, "_premium_patched", False):
        async def _answer(self, *args, **kwargs):
            if isinstance(kwargs.get("text"), str):
                kwargs["text"] = stylize_text(kwargs["text"])
            elif args and isinstance(args[0], str) and len(args) > 1 and isinstance(args[1], str):
                args = (args[0], stylize_text(args[1])) + args[2:]
            return await _orig_answer(self, *args, **kwargs)

        _answer._premium_patched = True  # type: ignore[attr-defined]
        Bot.answer_callback_query = _answer  # type: ignore[assignment]

    # buttons: Bot API 10.x supports icon_custom_emoji_id on both button types.
    # If the installed python-telegram-bot is older, we silently keep the plain emoji.
    import inspect as _inspect

    for _cls in (InlineKeyboardButton, KeyboardButton):
        _orig_init = _cls.__init__
        if getattr(_orig_init, "_premium_patched", False):
            continue
        try:
            _supports_icon = "icon_custom_emoji_id" in _inspect.signature(_orig_init).parameters
        except (TypeError, ValueError):
            _supports_icon = False

        def _init(self, text=None, *args, __orig=_orig_init, __icon=_supports_icon, **kwargs):
            if text is None and isinstance(kwargs.get("text"), str):
                text = kwargs.pop("text")
            if isinstance(text, str):
                if __icon and "icon_custom_emoji_id" not in kwargs:
                    # Only a leading emoji is a Telegram button icon.
                    # Never strip the emoji if that would leave the label
                    # empty — Telegram rejects empty button text.
                    leading_text = text.lstrip()
                    m = _EMOJI_RE.match(leading_text)
                    if m:
                        emoji = m.group(0)
                        leading_offset = len(text) - len(leading_text)
                        end = leading_offset + m.end()
                        remainder = (text[:leading_offset] + text[end:]).strip()
                        eid = (
                            PREMIUM_EMOJI_MAP.get(emoji)
                            or PREMIUM_EMOJI_MAP.get(emoji.replace("\ufe0f", ""))
                        )
                        if remainder:
                            if eid:
                                kwargs["icon_custom_emoji_id"] = eid
                            text = remainder
                        # else: keep original emoji text so the button is non-empty
                text = stylize_text(text) if text else text
                if not (text or "").strip():
                    text = "·"
            if text is None:
                return __orig(self, *args, **kwargs)
            return __orig(self, text, *args, **kwargs)

        _init._premium_patched = True  # type: ignore[attr-defined]
        _cls.__init__ = _init  # type: ignore[assignment]



async def _normalize_incoming(update, context) -> None:
    """Convert styled keyboard-button text back to plain text before routing."""
    msg = getattr(update, "effective_message", None)
    if msg is None or not getattr(msg, "text", None):
        return
    plain = unstyle_text(msg.text)
    routes = globals().get("TEXT_ROUTES") or {}
    if routes and plain not in routes:
        stripped = _EMOJI_RE.sub("", plain).strip().casefold()
        for key in routes:
            if _EMOJI_RE.sub("", key).strip().casefold() == stripped:
                plain = key
                break
    if plain != msg.text:
        try:
            with msg._unfrozen():
                msg.text = plain
        except Exception:
            try:
                object.__setattr__(msg, "text", plain)
            except Exception:
                pass


_install_premium_style()


# ============================================================
# SAME-MESSAGE EDIT ENGINE
# ------------------------------------------------------------
# Every inline-button screen calls ``query.edit_message_text``.  Telegram
# refuses that call when the message is a photo/video/GIF (it has a caption,
# not text) or a Rich Message, which is why screens used to delete + resend.
# This patch makes the call smart for ALL existing and new handlers:
#   • text message          -> editMessageText   (same message)
#   • photo/video/GIF/doc   -> editMessageCaption (same message, media stays)
#   • "message is not modified" -> silently ignored (double taps)
#   • truly uneditable (rich msg / too long caption / too old)
#                           -> delete + send fresh (last resort only)
# ============================================================
_CAPTION_SAFE_LIMIT = 900  # Telegram caption hard limit is 1024


def _visible_len(text: str) -> int:
    plain = _pre_re.sub(r"<[^>]+>", "", text or "")
    return len(_pre_html.unescape(plain))


def _msg_has_media(msg) -> bool:
    if msg is None:
        return False
    return any(
        getattr(msg, attr, None)
        for attr in ("photo", "video", "animation", "document", "audio", "voice")
    )


def _is_not_modified(exc: Exception) -> bool:
    return "not modified" in str(exc).lower()


def _plain_after_style(text: str, parse_mode) -> str | None:
    """What Telegram will show for ``text`` after our styling (tags removed).

    Used to detect that only the buttons changed (e.g. Buy Files page 1 -> 2),
    so we can edit just the keyboard and keep the very same message.
    """
    if text is None:
        return None
    pm = str(parse_mode).lower() if parse_mode is not None else None
    if pm is None:
        return stylize_text(text).strip()
    if pm in ("html", "parsemode.html"):
        styled = stylize_text(text)
        return _pre_html.unescape(_pre_re.sub(r"<[^>]+>", "", styled)).strip()
    return None  # markdown: don't guess


def _install_smart_edit() -> None:
    from telegram import CallbackQuery

    orig_edit_text = CallbackQuery.edit_message_text
    if getattr(orig_edit_text, "_smart_patched", False):
        return

    async def smart_edit_message_text(self, text=None, *args, **kwargs):
        if text is None:
            text = kwargs.pop("text", "")
        msg = self.message
        parse_mode = kwargs.get("parse_mode")
        reply_markup = kwargs.get("reply_markup")
        has_media = _msg_has_media(msg)

        # Pagination (Buy Files, My Purchases, lists...) usually changes only
        # the buttons. Editing just the keyboard can't fail on caption/entity
        # rules, so the same message is always kept.
        if msg is not None and reply_markup is not None:
            current = (msg.caption if has_media else msg.text) or ""
            new_plain = _plain_after_style(text, parse_mode)
            if new_plain is not None and new_plain == current.strip():
                try:
                    return await self.edit_message_reply_markup(reply_markup=reply_markup)
                except BadRequest as exc:
                    if _is_not_modified(exc):
                        return True
                    log.warning("Keyboard-only edit failed, trying full edit: %s", exc)

        if msg is not None and has_media:
            if _visible_len(text) <= _CAPTION_SAFE_LIMIT:
                try:
                    return await self.edit_message_caption(
                        caption=text, parse_mode=parse_mode, reply_markup=reply_markup,
                    )
                except BadRequest as exc:
                    if _is_not_modified(exc):
                        return True
                    log.warning("Caption edit failed, resending as new message: %s", exc)
        else:
            try:
                return await orig_edit_text(self, text, *args, **kwargs)
            except BadRequest as exc:
                if _is_not_modified(exc):
                    return True
                # A parse error would fail again on resend; deleting first
                # would just make the user's message disappear.
                if msg is None or "parse" in str(exc).lower():
                    raise
                log.warning("Text edit failed, resending as new message: %s", exc)

        # Last resort: the message can't be edited (Rich Message, caption
        # too long, too old...). Replace it so the button never looks dead.
        chat_id = getattr(msg, "chat_id", None) or self.from_user.id
        try:
            await msg.delete()
        except TelegramError:
            pass
        return await self.get_bot().send_message(
            chat_id, text, parse_mode=parse_mode, reply_markup=reply_markup,
        )

    smart_edit_message_text._smart_patched = True  # type: ignore[attr-defined]
    CallbackQuery.edit_message_text = smart_edit_message_text  # type: ignore[assignment]


_install_smart_edit()
# ============================================================

# Telegram Bot API 10.1 Rich Message support.  Use the raw PTB request
# layer because older python-telegram-bot releases do not expose the new
# sendRichMessage method yet.


def _rich_media_binding(file_id: str, media_type: str):
    """Return the Rich HTML reference and InputRichMessageMedia payload."""
    media_type = (media_type or "").strip().lower()
    if media_type in {"gif", "mp4_animation"}:
        media_type = "animation"
    if media_type == "photo":
        return (
            "tg://photo?id=hero_media",
            {"id": "hero_media", "media": {"type": "photo", "media": file_id}},
        )
    if media_type in {"video", "animation"}:
        return (
            "tg://video?id=hero_media",
            {"id": "hero_media", "media": {"type": media_type, "media": file_id}},
        )
    return None, None


def _rich_slideshow_binding(slides: list[dict]):
    """Build a <tg-slideshow> Rich HTML block plus its InputRichMessageMedia
    bindings, for a swipeable multi-image welcome slideshow (Bot API 10.2).
    Each slide dict is {"file_id": ..., "type": "photo"|"video"|"animation"}.
    """
    if not slides:
        return "", []
    figures = []
    media = []
    for i, slide in enumerate(slides):
        media_type = (slide.get("type") or "photo").strip().lower()
        if media_type in {"gif", "mp4_animation"}:
            media_type = "animation"
        slide_id = f"slide{i}"
        tag = "video" if media_type in {"video", "animation"} else "img"
        figures.append(f'<figure><{tag} src="tg://{"video" if tag == "video" else "photo"}?id={slide_id}"/></figure>')
        media.append({"id": slide_id, "media": {"type": media_type, "media": slide["file_id"]}})
    html_block = "<tg-slideshow>" + "".join(figures) + "</tg-slideshow>"
    return html_block, media


async def _send_rich_message(bot, chat_id: int | str, rich_message: dict, reply_markup=None):
    post = getattr(bot, "_post", None)
    if post is None:
        raise RuntimeError("Installed python-telegram-bot has no request layer")
    payload = {"chat_id": chat_id, "rich_message": rich_message}
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup.to_dict()
    result = await post("sendRichMessage", data=payload)
    if isinstance(result, dict) and result.get("ok") is False:
        raise TelegramError(result.get("description", "Telegram rejected Rich Message"))
    return result


async def _send_rich_message_draft(
    bot,
    chat_id: int | str,
    draft_id: int,
    rich_message: dict,
    can_stop: bool = True,
    keep_on_stop: bool = False,
):
    """Send an ephemeral Rich Message draft while a screen is loading."""
    post = getattr(bot, "_post", None)
    if post is None:
        raise RuntimeError("Installed python-telegram-bot has no request layer")
    payload = {
        "chat_id": chat_id,
        "draft_id": draft_id,
        "rich_message": rich_message,
        "can_stop": can_stop,
        "keep_on_stop": keep_on_stop,
    }
    result = await post("sendRichMessageDraft", data=payload)
    if isinstance(result, dict) and result.get("ok") is False:
        raise TelegramError(result.get("description", "Telegram rejected Rich Message draft"))
    return result


async def send_rich_draft_or_ignore(bot, chat_id: int | str, draft_id: int, rich_html: str):
    """Best-effort draft preview; normal bot flows must never depend on it."""
    if not RICH_MESSAGES_ENABLED:
        return None
    try:
        return await _send_rich_message_draft(
            bot,
            chat_id,
            draft_id,
            {"html": premiumize_html(rich_html)},
        )
    except (TelegramError, AttributeError, TypeError, ValueError, RuntimeError) as exc:
        log.debug("Rich Message draft unavailable: %s", exc)
        return None


async def _send_legacy_media(
    bot,
    chat_id: int | str,
    file_id: str,
    media_type: str,
    caption: str,
    reply_markup=None,
):
    media_type = (media_type or "").strip().lower()
    if media_type in {"gif", "mp4_animation"}:
        media_type = "animation"
    if media_type == "photo":
        return await bot.send_photo(
            chat_id, file_id, caption=caption, parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
        )
    if media_type == "video":
        return await bot.send_video(
            chat_id, file_id, caption=caption, parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
        )
    if media_type == "animation":
        return await bot.send_animation(
            chat_id, file_id, caption=caption, parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
        )
    return await bot.send_message(
        chat_id, caption, parse_mode=ParseMode.HTML, reply_markup=reply_markup
    )


async def _send_legacy_media_group(bot, chat_id, slides: list[dict]):
    """Classic-client fallback for a multi-image welcome slideshow: send the
    images as a swipeable Telegram album (media group) before the text menu.
    Media groups cannot carry inline keyboards, so the caption/buttons still
    go out separately right after this."""
    if not slides:
        return None
    items = []
    for i, slide in enumerate(slides[:10]):  # Telegram album hard limit is 10
        media_type = (slide.get("type") or "photo").strip().lower()
        if media_type in {"gif", "mp4_animation"}:
            media_type = "animation"
        file_id = slide["file_id"]
        if media_type == "video":
            items.append(InputMediaVideo(file_id))
        elif media_type == "animation":
            # Telegram media groups don't support animations; send as video
            # so it still appears in the swipeable album.
            items.append(InputMediaVideo(file_id))
        else:
            items.append(InputMediaPhoto(file_id))
    try:
        return await bot.send_media_group(chat_id, items)
    except TelegramError as exc:
        log.warning("Welcome slideshow media group failed: %s", exc)
        return None


async def send_rich_or_fallback(
    bot,
    chat_id,
    rich_html,
    fallback_html,
    reply_markup=None,
    media_file_id="",
    media_type="",
    slides: list[dict] | None = None,
):
    normalized_media_type = (media_type or "").strip().lower()
    if normalized_media_type in {"gif", "mp4_animation"}:
        normalized_media_type = "animation"
    rich_payload = {"html": premiumize_html(rich_html)}

    if slides:
        # A multi-image slideshow takes priority over a single hero image.
        slideshow_html, slideshow_media = _rich_slideshow_binding(slides)
        rich_payload["html"] = slideshow_html + rich_payload["html"]
        rich_payload["media"] = slideshow_media
    else:
        media_ref, media_binding = (
            _rich_media_binding(media_file_id, media_type)
            if media_file_id else (None, None)
        )
        if media_ref and media_binding:
            if normalized_media_type == "photo":
                hero = f'<figure><img src="{media_ref}"/></figure>'
            else:
                hero = f'<figure><video src="{media_ref}"></video></figure>'
            rich_payload["html"] = hero + rich_payload["html"]
            rich_payload["media"] = [media_binding]

    if RICH_MESSAGES_ENABLED:
        try:
            return await _send_rich_message(
                bot, chat_id, rich_payload, reply_markup=reply_markup
            )
        except (TelegramError, AttributeError, TypeError, ValueError, RuntimeError) as exc:
            log.warning("Rich Message unavailable; using HTML fallback: %s", exc)

    if slides:
        await _send_legacy_media_group(bot, chat_id, slides)
        return await bot.send_message(
            chat_id, fallback_html, parse_mode=ParseMode.HTML, reply_markup=reply_markup
        )
    if media_file_id:
        return await _send_legacy_media(
            bot, chat_id, media_file_id, media_type, fallback_html, reply_markup
        )
    return await bot.send_message(
        chat_id, fallback_html, parse_mode=ParseMode.HTML, reply_markup=reply_markup
    )


logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("NOBITA_X_STORE_BOT")

# Suppress noisy PTBUserWarning (per_message=False) logs from ConversationHandler.
import warnings as _warnings
from telegram.warnings import PTBUserWarning as _PTBUserWarning
_warnings.filterwarnings("ignore", category=_PTBUserWarning)

DEFAULT_COIN_PACKAGES = [
    {"coins": 100, "stars": 3},
    {"coins": 500, "stars": 15},
    {"coins": 900, "stars": 25},
    {"coins": 2000, "stars": 50},
    {"coins": 4500, "stars": 100},
]
# 💎 Gems are the PAID currency: only admins can give them or users buy them
# with Telegram Stars. No reward (daily bonus, referral, redeem, mystery...)
# ever pays out Gems.
DEFAULT_GEM_PACKAGES = [
    {"gems": 100, "stars": 100},
    {"gems": 200, "stars": 200},
    {"gems": 500, "stars": 500},
]

LEGACY_DEFAULT_COIN_PACKAGES = [
    {"coins": 100, "stars": 3},
    {"coins": 500, "stars": 15},
    {"coins": 1000, "stars": 28},
    {"coins": 2500, "stars": 65},
    {"coins": 5000, "stars": 120},
]

DEFAULT_SETTINGS = {
    "bot_name": APP_NAME,
    "referral_reward": "50",
    "daily_bonus": "25",
    "premium_daily_bonus_multiplier": "2",
    "premium_daily_bonus": "40",
    "support_username": "p4ime",
    "payment_username": "p4ime",
    "force_join": "1",
    "welcome_title": "Shown File Store",
    "welcome_tagline": "Premium Digital File Vault",
    "welcome_auto_banner": "1",
    "bot_tz_offset_min": "330",
    "maintenance": "0",
    "star_rate": "30",
    "coin_packages": json.dumps(DEFAULT_COIN_PACKAGES),
    "gem_packages": json.dumps(DEFAULT_GEM_PACKAGES),
    "premium_pricing": json.dumps([
        {"days": 7, "price": 300},
        {"days": 30, "price": 900},
        {"days": 90, "price": 2200},
        {"days": 0, "price": 6000},
    ]),
    "coin_rate_bdt": "5",
    "bdt_payment_details": "bKash (Send Money): 01XXXXXXXXX\nNagad (Send Money): 01XXXXXXXXX",
    "mystery_box_pricing": json.dumps([
        {"tier": "random", "label": "🎁 Random File", "price": 100},
        {"tier": "rare", "label": "💎 Rare File", "price": 500},
        {"tier": "premium", "label": "👑 Premium Project", "price": 1000},
    ]),
    "referral_milestones": json.dumps([
        {"count": 5, "reward": 100},
        {"count": 10, "reward": 250},
        {"count": 25, "reward": 700},
        {"count": 50, "reward": 1500},
    ]),
    "streak_rewards": json.dumps([
        {"days": 3, "reward": 30},
        {"days": 7, "reward": 100},
        {"days": 14, "reward": 250},
        {"days": 30, "reward": 600},
    ]),
    # Logs Management (owner-configurable; no source edits required)
    "logs_group_id": "0",
    "logs_enabled": "0",
    "logs_new_user": "1",
    "logs_referral": "1",
    "logs_purchase": "1",
    "logs_payment": "1",
    "logs_admin": "1",
    "logs_timezone": "Asia/Kolkata",
}

FILE_TYPE_ICON = {
    "document": "📄", "video": "🎬", "audio": "🎵", "photo": "🖼",
    "voice": "🎙", "animation": "🎞", "video_note": "🎥",
}

# Publication status for store files. Existing records without a status are
# treated as published so upgrades stay backward-compatible.
FILE_STATUS_DRAFT = "draft"
FILE_STATUS_PUBLISHED = "published"


def file_status(f) -> str:
    try:
        st = f.get("status") if hasattr(f, "get") else f["status"]
    except (KeyError, TypeError, IndexError):
        st = None
    if not st:
        return FILE_STATUS_PUBLISHED
    return str(st).lower()


def is_file_published(f) -> bool:
    return file_status(f) == FILE_STATUS_PUBLISHED


def public_file_filter() -> dict:
    """Files visible in Buy Files / claim flows. Drafts and soft-deleted stay hidden."""
    return {
        "is_deleted": 0,
        "$or": [
            {"status": FILE_STATUS_PUBLISHED},
            {"status": {"$exists": False}},
            {"status": None},
            {"status": ""},
        ],
    }

USE_CUSTOM_EMOJI = False
CUSTOM_EMOJI: dict[str, str] = {
}

DIVIDER = "───────────────────"


_db_lock = asyncio.Lock()


DUPLICATE_COOLDOWN_SECONDS = 0.6
FLOOD_WINDOW_SECONDS = 3.0
FLOOD_MAX_ACTIONS = 12

_last_action_by_key: dict[tuple[int, str], float] = {}
_recent_action_times: dict[int, list[float]] = {}

_user_action_locks: dict[int, asyncio.Lock] = {}
_user_action_locks_guard = asyncio.Lock()

# Home-menu messages pass through guard_user before their actual handler.
# Avoid doing the same SQLite reads/writes for every single button tap.
# Admin-panel callbacks do not normally use guard_user, which is why the
# slowdown is most visible on the user-facing home menu.
_guard_auth_cache: dict[int, tuple[float, bool, bool]] = {}
_guard_touch_cache: dict[int, float] = {}
_GUARD_AUTH_CACHE_TTL = 300.0  # was 15s — matched o.py's 5-min cache pattern, cut a blocking Atlas round trip from nearly every message
_GUARD_TOUCH_CACHE_TTL = 60.0


async def get_user_action_lock(user_id: int) -> asyncio.Lock:
    async with _user_action_locks_guard:
        lock = _user_action_locks.get(user_id)
        if lock is None:
            lock = asyncio.Lock()
            _user_action_locks[user_id] = lock
        return lock


async def group_restriction_guard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Silently discard every update received outside a private chat.

    The log chat/channel is output-only: log_user_activity() may send records
    there, but incoming messages from that chat must not activate bot handlers.
    """
    chat = update.effective_chat
    if chat is None or chat.type == "private":
        return
    # Do not reply, delete, react, or otherwise expose the bot in groups,
    # supergroups, channels, or the configured log destination.
    raise ApplicationHandlerStop


async def flood_guard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user is None:
        return

    if update.callback_query:
        action_id = update.callback_query.data or ""
    elif update.message and update.message.text:
        action_id = update.message.text
    else:
        return

    now = time.monotonic()

    # Keys include free text, so prune old entries to keep memory bounded.
    if len(_last_action_by_key) > 50_000:
        cutoff = now - 60
        for k in [k for k, t in _last_action_by_key.items() if t < cutoff]:
            _last_action_by_key.pop(k, None)
        for uid in [u for u, h in _recent_action_times.items() if not h or h[-1] < cutoff]:
            _recent_action_times.pop(uid, None)

    key = (user.id, action_id)
    last_same = _last_action_by_key.get(key, 0.0)
    _last_action_by_key[key] = now
    if now - last_same < DUPLICATE_COOLDOWN_SECONDS:
        if update.callback_query:
            try:
                await update.callback_query.answer()
            except TelegramError:
                pass
        raise ApplicationHandlerStop

    history = _recent_action_times.setdefault(user.id, [])
    history[:] = [t for t in history if now - t < FLOOD_WINDOW_SECONDS]
    history.append(now)
    if len(history) > FLOOD_MAX_ACTIONS:
        if update.callback_query:
            try:
                await update.callback_query.answer("⏳ Please slow down a little.", show_alert=False)
            except TelegramError:
                pass
        raise ApplicationHandlerStop


class RateLimiter:
    def __init__(self, rate: float):
        self.interval = 1.0 / rate
        self._lock = asyncio.Lock()
        self._next_time = time.monotonic()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self._next_time - now
            if wait > 0:
                await asyncio.sleep(wait)
                now = time.monotonic()
            self._next_time = now + self.interval


TELEGRAM_SEND_LIMITER = RateLimiter(25)

_sqlite_db = None
_settings_cache: dict[str, str] = {}
_settings_cache_lock = asyncio.Lock()

# Short-lived cache of "user has passed the force-join check" results.
# guard_user() runs on every single message, and without this the bot would
# re-verify channel membership via the Telegram API on every message from
# every user — the single biggest source of per-message latency. A user's
# membership status rarely changes second to second, so it's safe to trust
# a recent "passed" result for a short window instead of re-checking live
# every time.
_force_join_pass_cache: dict[int, tuple[list, float]] = {}
_FORCE_JOIN_CACHE_TTL = 1800  # seconds (30 min) — a user who joined stays joined


class SQLiteRow(dict):
    """Dict row that also supports SQLite-style numeric indexing."""
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return self.get(key)


class _SQLiteRowCompat:
    Row = SQLiteRow


aiosqlite = _SQLiteRowCompat()


class ReturnDocument:
    BEFORE = False
    AFTER = True


class UpdateOne:
    def __init__(self, filter, update, upsert=False):
        self.filter = filter
        self.update = update
        self.upsert = upsert


class _WriteResult:
    def __init__(self, matched_count=0, modified_count=0, inserted_id=None):
        self.matched_count = matched_count
        self.modified_count = modified_count
        self.inserted_id = inserted_id


_MISSING = object()


def _path_get(doc, path, default=None):
    current = doc
    for part in str(path).split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default
    return current


def _path_set(doc, path, value):
    parts = str(path).split(".")
    current = doc
    for part in parts[:-1]:
        if not isinstance(current.get(part), dict):
            current[part] = {}
        current = current[part]
    current[parts[-1]] = value


def _path_unset(doc, path):
    parts = str(path).split(".")
    current = doc
    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current:
            return
        current = current[part]
    if isinstance(current, dict):
        current.pop(parts[-1], None)


def _expr_value(expr, doc):
    if isinstance(expr, str) and expr.startswith("$"):
        return _path_get(doc, expr[1:])
    if isinstance(expr, dict) and "$ifNull" in expr:
        args = expr["$ifNull"]
        val = _expr_value(args[0], doc) if args else None
        return val if val is not None else (_expr_value(args[1], doc) if len(args) > 1 else None)
    return expr


def _compare(left, op, right):
    if op == "$in":
        if isinstance(left, list):
            return any(item in right for item in left)
        return left in right
    if op == "$ne":
        return left is _MISSING or left != right
    if op == "$exists":
        return (left is not _MISSING) == bool(right)
    if op == "$regex":
        if left is _MISSING or left is None:
            return False
        flags = re.I if False else 0
        try:
            return re.search(str(right), str(left), flags) is not None
        except re.error:
            return False
    if op == "$type":
        if right == "number":
            return isinstance(left, (int, float)) and not isinstance(left, bool)
        if right == "string":
            return isinstance(left, str)
        if right == "null":
            return left is None
        return True
    if left is _MISSING:
        return op == "$lte" and right is None
    try:
        if op == "$gt": return left > right
        if op == "$gte": return left >= right
        if op == "$lt": return left < right
        if op == "$lte": return left <= right
    except (TypeError, ValueError):
        return False
    return False


def _matches(doc, query):
    if not query:
        return True
    for key, expected in query.items():
        if key == "$and":
            if not all(_matches(doc, q) for q in expected):
                return False
            continue
        if key == "$or":
            if not any(_matches(doc, q) for q in expected):
                return False
            continue
        if key == "$expr":
            expr = expected
            if isinstance(expr, dict) and "$lt" in expr:
                args = expr["$lt"]
                left = _expr_value(args[0], doc)
                right = _expr_value(args[1], doc)
                try:
                    if not left < right:
                        return False
                except (TypeError, ValueError):
                    return False
            continue
        actual = _path_get(doc, key, _MISSING)
        if isinstance(expected, dict) and any(str(k).startswith("$") for k in expected):
            for op, value in expected.items():
                if op == "$options":
                    continue
                if op == "$regex":
                    flags = re.I if "i" in str(expected.get("$options", "")).lower() else 0
                    if actual is _MISSING or actual is None:
                        return False
                    try:
                        if re.search(str(value), str(actual), flags) is None:
                            return False
                    except re.error:
                        return False
                elif not _compare(actual, op, value):
                    return False
        elif expected is None:
            if actual is not _MISSING and actual is not None:
                return False
        elif isinstance(actual, list):
            if expected not in actual:
                return False
        elif actual is _MISSING or actual != expected:
            return False
    return True


def _apply_update(doc, update, inserting=False):
    result = dict(doc)
    if not any(str(k).startswith("$") for k in update):
        return dict(update)
    for field, value in update.get("$set", {}).items():
        _path_set(result, field, value)
    if inserting:
        for field, value in update.get("$setOnInsert", {}).items():
            if _path_get(result, field, _MISSING) is _MISSING:
                _path_set(result, field, value)
    for field, amount in update.get("$inc", {}).items():
        current = _path_get(result, field, 0)
        if current is None:
            current = 0
        _path_set(result, field, current + amount)
    for field, value in update.get("$max", {}).items():
        current = _path_get(result, field, _MISSING)
        if current is _MISSING or current is None or current < value:
            _path_set(result, field, value)
    for field in update.get("$unset", {}):
        _path_unset(result, field)
    return result


def _apply_projection(doc, projection):
    if not projection:
        return dict(doc)
    includes = {k for k, v in projection.items() if v and k != "_id"}
    excludes = {k for k, v in projection.items() if not v}
    if includes:
        out = {k: _path_get(doc, k) for k in includes if _path_get(doc, k, _MISSING) is not _MISSING}
        if projection.get("_id", 1) and "_id" in doc:
            out["_id"] = doc["_id"]
    else:
        out = dict(doc)
    for key in excludes:
        _path_unset(out, key)
    return out


class LocalCursor:
    def __init__(self, loader):
        self._loader = loader
        self._sort_spec = []
        self._skip = 0
        self._limit = 0

    def sort(self, key_or_list, direction=None):
        if isinstance(key_or_list, str):
            self._sort_spec = [(key_or_list, direction or 1)]
        else:
            self._sort_spec = list(key_or_list)
        return self

    def skip(self, count):
        self._skip = max(0, int(count or 0))
        return self

    def limit(self, count):
        self._limit = int(count or 0)
        return self

    async def to_list(self, length=None):
        rows = await self._loader()
        for key, direction in reversed(self._sort_spec):
            rows.sort(
                key=lambda d: (_path_get(d, key, None) is None, _path_get(d, key, None)),
                reverse=int(direction) < 0,
            )
        if self._skip:
            rows = rows[self._skip:]
        lim = self._limit if self._limit > 0 else None
        if length is not None:
            lim = min(lim, length) if lim is not None else length
        if lim is not None:
            rows = rows[:lim]
        return rows

    def __aiter__(self):
        async def iterate():
            for row in await self.to_list():
                yield row
        return iterate()


class SQLiteCollection:
    def __init__(self, database, name):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError("Invalid SQLite collection name")
        self.database = database
        self.name = name
        self.table = f'"{name}"'

    def find(self, query=None, projection=None):
        async def load():
            async with self.database.lock:
                self.database._ensure_collection(self.name)
                rows = self.database.connection.execute(
                    f"SELECT document FROM {self.table}"
                ).fetchall()
                docs = [json.loads(row[0]) for row in rows]
            return [_apply_projection(d, projection) for d in docs if _matches(d, query or {})]
        return LocalCursor(load)

    async def find_one(self, query=None, projection=None, sort=None):
        cursor = self.find(query, projection)
        if sort:
            cursor.sort(sort)
        rows = await cursor.limit(1).to_list(1)
        return rows[0] if rows else None

    async def insert_one(self, document):
        doc = dict(document)
        async with self.database.lock:
            self.database._ensure_collection(self.name)
            if "_id" in doc:
                for row in self.database.connection.execute(f"SELECT document FROM {self.table}").fetchall():
                    if json.loads(row[0]).get("_id") == doc["_id"]:
                        raise ValueError(f"Duplicate _id in {self.name}")
            encoded = json.dumps(doc, ensure_ascii=False, default=str)
            cur = self.database.connection.execute(f"INSERT INTO {self.table}(document) VALUES (?)", (encoded,))
            row_id = cur.lastrowid
            if "_id" not in doc:
                doc["_id"] = row_id
                self.database.connection.execute(
                    f"UPDATE {self.table} SET document=? WHERE rowid=?",
                    (json.dumps(doc, ensure_ascii=False, default=str), row_id),
                )
            return _WriteResult(inserted_id=doc.get("_id"))

    async def insert_many(self, documents):
        ids = []
        for doc in documents:
            ids.append((await self.insert_one(doc)).inserted_id)
        return _WriteResult(inserted_id=ids)

    async def _update_matching(self, query, update, upsert=False, many=False):
        async with self.database.lock:
            self.database._ensure_collection(self.name)
            rows = self.database.connection.execute(
                f"SELECT rowid, document FROM {self.table}"
            ).fetchall()
            matched = []
            for row_id, raw in rows:
                doc = json.loads(raw)
                if _matches(doc, query or {}):
                    matched.append((row_id, doc))
                    if not many:
                        break
            if not matched and upsert:
                seed = {}
                for key, value in (query or {}).items():
                    if not key.startswith("$") and not (isinstance(value, dict) and any(str(k).startswith("$") for k in value)):
                        _path_set(seed, key, value)
                new_doc = _apply_update(seed, update, inserting=True)
                cur = self.database.connection.execute(
                    f"INSERT INTO {self.table}(document) VALUES (?)",
                    (json.dumps(new_doc, ensure_ascii=False, default=str),),
                )
                row_id = cur.lastrowid
                if "_id" not in new_doc:
                    new_doc["_id"] = row_id
                self.database.connection.execute(
                    f"UPDATE {self.table} SET document=? WHERE rowid=?",
                    (json.dumps(new_doc, ensure_ascii=False, default=str), row_id),
                )
                return _WriteResult(0, 0, new_doc.get("_id"))
            modified = 0
            for row_id, old_doc in matched:
                new_doc = _apply_update(old_doc, update)
                if new_doc != old_doc:
                    self.database.connection.execute(
                        f"UPDATE {self.table} SET document=? WHERE rowid=?",
                        (json.dumps(new_doc, ensure_ascii=False, default=str), row_id),
                    )
                    modified += 1
            return _WriteResult(len(matched), modified)

    async def update_one(self, query, update, upsert=False):
        return await self._update_matching(query, update, upsert, False)

    async def update_many(self, query, update, upsert=False):
        return await self._update_matching(query, update, upsert, True)

    async def find_one_and_update(self, query, update, upsert=False, return_document=ReturnDocument.BEFORE, projection=None, sort=None, **kwargs):
        async with self.database.lock:
            self.database._ensure_collection(self.name)
            rows = self.database.connection.execute(
                f"SELECT rowid, document FROM {self.table}"
            ).fetchall()
            matches = [(rid, json.loads(raw)) for rid, raw in rows if _matches(json.loads(raw), query or {})]
            if sort:
                spec = sort if isinstance(sort, list) else [sort]
                for key, direction in reversed(spec):
                    matches.sort(key=lambda pair: _path_get(pair[1], key), reverse=int(direction) < 0)
            if matches:
                row_id, old_doc = matches[0]
                new_doc = _apply_update(old_doc, update)
                self.database.connection.execute(
                    f"UPDATE {self.table} SET document=? WHERE rowid=?",
                    (json.dumps(new_doc, ensure_ascii=False, default=str), row_id),
                )
                result = new_doc if return_document else old_doc
                return _apply_projection(result, projection)
            if not upsert:
                return None
            seed = {}
            for key, value in (query or {}).items():
                if not key.startswith("$") and not (isinstance(value, dict) and any(str(k).startswith("$") for k in value)):
                    _path_set(seed, key, value)
            new_doc = _apply_update(seed, update, inserting=True)
            cur = self.database.connection.execute(
                f"INSERT INTO {self.table}(document) VALUES (?)",
                (json.dumps(new_doc, ensure_ascii=False, default=str),),
            )
            row_id = cur.lastrowid
            if "_id" not in new_doc:
                new_doc["_id"] = row_id
            self.database.connection.execute(
                f"UPDATE {self.table} SET document=? WHERE rowid=?",
                (json.dumps(new_doc, ensure_ascii=False, default=str), row_id),
            )
            return _apply_projection(new_doc, projection) if return_document else None

    async def delete_many(self, query=None):
        async with self.database.lock:
            self.database._ensure_collection(self.name)
            rows = self.database.connection.execute(
                f"SELECT rowid, document FROM {self.table}"
            ).fetchall()
            ids = [rid for rid, raw in rows if _matches(json.loads(raw), query or {})]
            self.database.connection.executemany(
                f"DELETE FROM {self.table} WHERE rowid=?", [(rid,) for rid in ids]
            )
            return _WriteResult(len(ids), len(ids))

    async def count_documents(self, query=None):
        return len(await self.find(query).to_list())

    def aggregate(self, pipeline):
        async def load():
            rows = await self.find({}).to_list()
            for stage in pipeline:
                if "$match" in stage:
                    rows = [d for d in rows if _matches(d, stage["$match"])]
                elif "$sample" in stage:
                    rows = random.sample(rows, min(len(rows), int(stage["$sample"].get("size", 1))))
                elif "$group" in stage:
                    spec = stage["$group"]
                    groups = {}
                    for doc in rows:
                        key_expr = spec.get("_id")
                        key = _expr_value(key_expr, doc)
                        bucket = groups.setdefault(key, {"_id": key})
                        for name, accumulator in spec.items():
                            if name == "_id" or not isinstance(accumulator, dict):
                                continue
                            if "$sum" in accumulator:
                                value = _expr_value(accumulator["$sum"], doc)
                                bucket[name] = bucket.get(name, 0) + (value if isinstance(value, (int, float)) else 0)
                            elif "$max" in accumulator:
                                value = _expr_value(accumulator["$max"], doc)
                                previous = bucket.get(name)
                                bucket[name] = value if previous is None or (value is not None and value > previous) else previous
                    rows = list(groups.values())
                elif "$sort" in stage:
                    for key, direction in reversed(list(stage["$sort"].items())):
                        rows.sort(key=lambda d: (_path_get(d, key) is None, _path_get(d, key)), reverse=int(direction) < 0)
                elif "$limit" in stage:
                    rows = rows[:int(stage["$limit"])]
                elif "$count" in stage:
                    rows = [{stage["$count"]: len(rows)}] if rows else []
            return rows
        return LocalCursor(load)

    async def create_index(self, spec, unique=False, **kwargs):
        """Create a JSON-expression index where possible; unique conflicts are surfaced to caller."""
        fields = [spec] if isinstance(spec, str) else [item[0] for item in spec]
        safe = re.sub(r"[^A-Za-z0-9_]", "_", self.name + "_" + "_".join(fields))
        expressions = ", ".join("json_extract(document, '$." + f.replace("'", "") + "')" for f in fields)
        kind = "UNIQUE " if unique else ""
        async with self.database.lock:
            self.database._ensure_collection(self.name)
            self.database.connection.execute(
                f"CREATE {kind}INDEX IF NOT EXISTS idx_{safe} ON {self.table}({expressions})"
            )

    async def bulk_write(self, operations, ordered=True):
        for operation in operations:
            await self.update_one(operation.filter, operation.update, upsert=operation.upsert)
        return _WriteResult()


class SQLiteDatabase:
    def __init__(self, path):
        raw_path = Path(path)
        self.path = raw_path if raw_path.is_absolute() else Path(__file__).resolve().parent / raw_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = None
        self.lock = asyncio.Lock()

    async def open(self):
        async with self.lock:
            if self.connection is None:
                self.connection = sqlite3.connect(str(self.path), check_same_thread=False, isolation_level=None)
                self.connection.execute("PRAGMA journal_mode=WAL")
                self.connection.execute("PRAGMA synchronous=NORMAL")
                self.connection.execute("PRAGMA busy_timeout=30000")
                self.connection.commit()

    def _ensure_collection(self, name):
        if self.connection is None:
            raise RuntimeError("SQLite database is not open")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError("Invalid SQLite collection name")
        self.connection.execute(
            f'CREATE TABLE IF NOT EXISTS "{name}" (document TEXT NOT NULL)'
        )

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]

    def __getitem__(self, name):
        return SQLiteCollection(self, name)

    async def list_collection_names(self):
        if self.connection is None:
            raise RuntimeError("SQLite database is not open")
        rows = self.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        return [row[0] for row in rows if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", row[0])]

    async def close(self):
        async with self.lock:
            if self.connection is not None:
                self.connection.commit()
                self.connection.close()
                self.connection = None


class SQLiteCursor:
    def __init__(self, rows):
        self.rows = rows
        self.index = 0

    async def fetchone(self):
        if self.index >= len(self.rows):
            return None
        row = self.rows[self.index]
        self.index += 1
        return row

    async def fetchall(self):
        rows = self.rows[self.index:]
        self.index = len(self.rows)
        return rows



def _value(token, params, pos):
    token = token.strip()
    if token == "?":
        return params[pos[0]]
    if token.startswith("'") and token.endswith("'"):
        return token[1:-1].replace("''", "'")
    try:
        return int(token)
    except ValueError:
        return token


def _conditions(where, params):
    if not where:
        return {}
    pos = [0]
    clauses = re.split(r"\s+AND\s+", where, flags=re.I)
    parts = []
    for clause in clauses:
        clause = clause.strip().strip("()")
        # Support the OR expression used by premium statistics as well as
        # the original AND-only queries.  The previous adapter treated the
        # whole "a=1 OR b>?" text as one value, returning incorrect totals.
        alternatives = re.split(r"\s+OR\s+", clause, flags=re.I)
        alternative_docs = []
        for alternative in alternatives:
            alternative = alternative.strip().strip("()")
            in_match = re.match(r"([\w.]+)\s+IN\s*\((.*?)\)", alternative, re.I)
            if in_match:
                field = in_match.group(1).split(".")[-1]
                values = []
                for token in in_match.group(2).split(","):
                    values.append(_value(token, params, pos))
                    if token.strip() == "?":
                        pos[0] += 1
                alternative_docs.append({field: {"$in": values}})
                continue
            m = re.match(r"([\w.]+)\s+IS\s+(NOT\s+)?NULL", alternative, re.I)
            if m:
                alternative_docs.append({
                    m.group(1).split(".")[-1]: {"$ne": None} if m.group(2) else None
                })
                continue
            # SQLite queries in this file use both ``field=?`` and
            # ``field = ?`` forms.  Requiring spaces here silently discarded
            # every WHERE clause in the SQLite compatibility layer, so buttons
            # repeatedly returned the first document in a collection.
            m = re.match(r"([\w.]+)\s*(LIKE|!=|<>|>=|<=|=|>|<)\s*(.+)", alternative, re.I)
            if not m:
                continue
            field, op, raw = m.groups()
            field = field.split(".")[-1]
            val = _value(raw, params, pos)
            if raw.strip() == "?":
                pos[0] += 1
            if op.upper() == "LIKE":
                alternative_docs.append({
                    field: {"$regex": re.escape(str(val)).replace("%", ".*"), "$options": "i"}
                })
            else:
                alternative_docs.append({
                    field: {"=": val, "!=": {"$ne": val}, "<>": {"$ne": val},
                            ">": {"$gt": val}, "<": {"$lt": val},
                            ">=": {"$gte": val}, "<=": {"$lte": val}}[op]
                })
        if len(alternative_docs) == 1:
            parts.append(alternative_docs[0])
        elif alternative_docs:
            parts.append({"$or": alternative_docs})
    if len(parts) == 1:
        return parts[0]
    return {"$and": parts} if parts else {}



class SQLiteCompatConnection:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def commit(self):
        return None

    async def executescript(self, script):
        return None

    async def execute(self, sql, params=()):
        sql = " ".join(str(sql).split())
        params = tuple(params or ())
        command = sql.split()[0].upper()
        if command == "ALTER":
            return SQLiteCursor([])
        if command == "SELECT":
            return await self._select(sql, params)
        if command == "INSERT":
            return await self._insert(sql, params)
        if command == "UPDATE":
            return await self._update(sql, params)
        if command == "DELETE":
            return await self._delete(sql, params)
        return SQLiteCursor([])

    async def _select(self, sql, params):
        if re.search(r"last_insert_rowid", sql, re.I):
            return SQLiteCursor([SQLiteRow({"last_insert_rowid()": getattr(self, "last_id", 0)})])
        m = re.match(
            r"SELECT (.+?) FROM (\w+)"
            r"(?:\s+(?!WHERE\b|ORDER\b|LIMIT\b|OFFSET\b|JOIN\b|GROUP\b)(\w+))?(.*)",
            sql, re.I,
        )
        if not m:
            return SQLiteCursor([])
        fields, table, _alias, tail = m.groups()
        coll = _sqlite_db[table]
        where_m = re.search(r"\bWHERE\b (.*?)(?=\s+ORDER BY|\s+LIMIT|\s+OFFSET|$)", tail, re.I)
        where = _conditions(where_m.group(1), params) if where_m else {}
        # COUNT queries do not need to materialise every document.  This is
        # especially important for the admin statistics screen.
        if ("COUNT(" in fields.upper() and not re.search(r"\bJOIN\b|\bGROUP BY\b", tail, re.I)):
            count = await coll.count_documents(where)
            return SQLiteCursor([SQLiteRow({fields: count})])
        # Handle the one join used by purchase history.
        join = re.search(r"JOIN\s+(\w+)\s+(\w+)\s+ON\s+([\w.]+)\s*=\s*([\w.]+)", tail, re.I)
        group_m = re.search(r"GROUP BY\s+([\w.]+)", tail, re.I)
        order = re.search(r"ORDER BY\s+([\w.]+)(?:\s+(ASC|DESC))?", tail, re.I)
        offset_m = re.search(r"OFFSET\s+(\?|\d+)", tail, re.I)
        limit_m = re.search(r"LIMIT\s+(\?|\d+)", tail, re.I)
        is_random = "ORDER BY RANDOM()" in tail.upper()
        # Fast path: plain SELECT (no JOIN/GROUP BY) can push sort, skip and
        # limit down to SQLite instead of pulling every matching document
        # into Python first. This is the hot path for paginated screens
        # (file lists, purchase history, top files) and avoids transferring
        # the whole collection on every button press.
        #
        # ORDER BY RANDOM() gets its own fast path using SQLite's native
        # $sample aggregation stage, which picks random documents on the
        # server side instead of loading the entire collection into Python
        # and shuffling it there (the old behaviour did a full collection
        # scan + transfer for something like "pick 1 random file").
        if not join and not group_m and is_random:
            lim_val = 1
            if limit_m:
                lim_val = int(_value(
                    limit_m.group(1), params,
                    [max(0, len(params) - 1)],
                ))
            pipeline = []
            if where:
                pipeline.append({"$match": where})
            pipeline.append({"$sample": {"size": max(1, lim_val)}})
            docs = await coll.aggregate(pipeline).to_list(length=None)
            selected = []
            field_parts = [x.strip() for x in fields.split(",")]
            includes_all = fields.strip() == "*" or any(
                re.fullmatch(r"\w+\.\*", part) for part in field_parts
            )
            names = [
                part.split()[-1].split(".")[-1]
                for part in field_parts
                if not re.fullmatch(r"(?:\w+\.)?\*", part)
            ]
            for d in docs:
                row = {k: v for k, v in d.items() if k != "_id"} if includes_all else {}
                for name in names:
                    row[name] = d.get(name)
                selected.append(SQLiteRow(row))
            return SQLiteCursor(selected)
        if not join and not group_m and not is_random:
            cursor = coll.find(where)
            if order:
                key, direction = order.groups()
                key = key.split(".")[-1]
                cursor = cursor.sort(key, -1 if (direction or "").upper() == "DESC" else 1)
            off_val = None
            if offset_m:
                off_val = int(_value(offset_m.group(1), params, [len(params) - 1]))
                cursor = cursor.skip(off_val)
            if limit_m:
                lim_val = int(_value(
                    limit_m.group(1), params,
                    [max(0, len(params) - 2 if offset_m else len(params) - 1)],
                ))
                cursor = cursor.limit(lim_val)
            docs = await cursor.to_list(length=None)
            if "SUM(" in fields.upper():
                field = re.search(r"SUM\((?:\w+\.)?(\w+)\)", fields, re.I).group(1)
                val = sum((d.get(field) or 0) for d in docs)
                return SQLiteCursor([SQLiteRow({fields: val})])
            selected = []
            field_parts = [x.strip() for x in fields.split(",")]
            includes_all = fields.strip() == "*" or any(
                re.fullmatch(r"\w+\.\*", part) for part in field_parts
            )
            names = [
                part.split()[-1].split(".")[-1]
                for part in field_parts
                if not re.fullmatch(r"(?:\w+\.)?\*", part)
            ]
            for d in docs:
                row = {k: v for k, v in d.items() if k != "_id"} if includes_all else {}
                for name in names:
                    row[name] = d.get(name)
                selected.append(SQLiteRow(row))
            return SQLiteCursor(selected)
        # GROUP BY (no JOIN) gets its own fast path using SQLite's native
        # aggregation pipeline ($group + $sort + $limit run on the server).
        # The old behaviour pulled the entire collection into Python just to
        # count-and-group it locally — expensive for a frequently-clicked
        # screen like the referral leaderboard as the collection grows.
        if not join and group_m:
            group_field = group_m.group(1).split(".")[-1]
            count_alias = re.search(r"COUNT\(\*\)\s+AS\s+(\w+)", fields, re.I)
            alias = count_alias.group(1) if count_alias else "COUNT(*)"
            pipeline = []
            if where:
                pipeline.append({"$match": where})
            pipeline.append({"$group": {"_id": f"${group_field}", "_count": {"$sum": 1}}})
            if order:
                key, direction = order.groups()
                key = key.split(".")[-1]
                sort_key = "_count" if key.lower() in (alias.lower(), "cnt") else "_id"
                pipeline.append({"$sort": {sort_key: -1 if (direction or "").upper() == "DESC" else 1}})
            if limit_m:
                lim_val = int(_value(
                    limit_m.group(1), params,
                    [max(0, len(params) - 1)],
                ))
                pipeline.append({"$limit": lim_val})
            docs = await coll.aggregate(pipeline).to_list(length=None)
            return SQLiteCursor([
                SQLiteRow({group_field: d["_id"], alias: d["_count"]})
                for d in docs
            ])
        docs = await coll.find(where).to_list(length=None)
        if join:
            other, alias, left, right = join.groups()
            other_docs = await _sqlite_db[other].find({}).to_list(length=None)
            lk, rk = left.split(".")[-1], right.split(".")[-1]
            docs = [SQLiteRow({**a, **{f"{k}": v for k, v in b.items() if k not in a}})
                    for a in docs for b in other_docs if a.get(lk) == b.get(rk)]
        if group_m:
            group_field = group_m.group(1).split(".")[-1]
            count_alias = re.search(r"COUNT\(\*\)\s+AS\s+(\w+)", fields, re.I)
            alias = count_alias.group(1) if count_alias else "COUNT(*)"
            grouped = {}
            for doc in docs:
                grouped.setdefault(doc.get(group_field), 0)
                grouped[doc.get(group_field)] += 1
            return SQLiteCursor([
                SQLiteRow({group_field: value, alias: count})
                for value, count in grouped.items()
            ])
        if "COUNT(" in fields.upper() or "SUM(" in fields.upper():
            if "COUNT" in fields.upper():
                val = len(docs)
            else:
                field = re.search(r"SUM\((?:\w+\.)?(\w+)\)", fields, re.I).group(1)
                val = sum((d.get(field) or 0) for d in docs)
            return SQLiteCursor([SQLiteRow({fields: val})])
        if is_random:
            random.shuffle(docs)
        if order:
            key, direction = order.groups()
            key = key.split(".")[-1]
            if key.upper() != "RANDOM":
                docs.sort(key=lambda d: d.get(key) or 0, reverse=(direction or "").upper() == "DESC")
        # LIMIT precedes OFFSET in all existing queries; consume the final params.
        if offset_m:
            off = _value(offset_m.group(1), params, [len(params)-1])
            docs = docs[int(off):]
        if limit_m:
            limit = _value(limit_m.group(1), params, [max(0, len(params)-2 if offset_m else len(params)-1)])
            docs = docs[:int(limit)]
        selected = []
        field_parts = [x.strip() for x in fields.split(",")]
        includes_all = fields.strip() == "*" or any(
            re.fullmatch(r"\w+\.\*", part) for part in field_parts
        )
        names = [
            part.split()[-1].split(".")[-1]
            for part in field_parts
            if not re.fullmatch(r"(?:\w+\.)?\*", part)
        ]
        for d in docs:
            row = {k: v for k, v in d.items() if k != "_id"} if includes_all else {}
            for name in names:
                row[name] = d.get(name)
            selected.append(SQLiteRow(row))
        return SQLiteCursor(selected)

    async def _insert(self, sql, params):
        m = re.search(r"INTO\s+(\w+)\s*\((.*?)\)\s*VALUES\s*\((.*?)\)", sql, re.I)
        if not m:
            return SQLiteCursor([])
        table, columns, values = m.groups()
        vals, pos = [], [0]
        for token in values.split(","):
            vals.append(_value(token, params, pos))
            if token.strip() == "?": pos[0] += 1
        doc = dict(zip([c.strip() for c in columns.split(",")], vals))
        if table == "files":
            # SQLite supplied these defaults through the schema. SQLite is
            # schemaless, so missing defaults would hide new files from the
            # ``WHERE is_deleted=0`` Buy Files query.
            doc.setdefault("is_deleted", 0)
            doc.setdefault("downloads_count", 0)
            doc.setdefault("featured", 0)
            doc.setdefault("mystery_tier", None)
            doc.setdefault("status", FILE_STATUS_PUBLISHED)
            doc.setdefault("original_filename", doc.get("file_name") or "")
            doc.setdefault("currency", "coins")
            if "price" in doc and doc.get("price") is None:
                doc["price"] = 0
        elif table == "redeems":
            # These columns had SQLite defaults before the SQLite adapter was
            # introduced. Older/newly-created codes may omit them otherwise,
            # making the redeem handler compare None with the usage limit.
            doc.setdefault("used_count", 0)
            doc.setdefault("expiry_date", None)
            doc.setdefault("status", "active")
            doc.setdefault("source", "admin")
        id_fields = {"files":"file_pk","transactions":"tx_id","payments":"payment_id",
                     "redeem_uses":"id","referrals":"id","force_channels":"id",
                     "downloads":"id","purchases":"id","admin_logs":"log_id",
                     "file_requests":"request_id"}
        pk = id_fields.get(table)
        if pk and pk not in doc:
            doc[pk] = await _next_seq(table, pk)
        conflict = re.search(r"ON CONFLICT\((\w+)\).*?DO UPDATE SET (.*)", sql, re.I)
        if conflict:
            key = conflict.group(1)
            await _sqlite_db[table].update_one({key: doc.get(key)}, {"$set": doc}, upsert=True)
        elif "OR IGNORE" in sql.upper() or re.search(r"ON CONFLICT\(\w+\)\s+DO NOTHING", sql, re.I):
            key = re.search(r"ON CONFLICT\((\w+)\)", sql, re.I)
            if key:
                key = key.group(1)
            else:
                key = next((k for k in ("user_id", "code", "key") if k in doc), "_id")
            await _sqlite_db[table].update_one({key: doc.get(key)},
                                               {"$setOnInsert": doc}, upsert=True)
        else:
            await _sqlite_db[table].insert_one(doc)
        self.last_id = doc.get(pk, 0) if pk else 0
        return SQLiteCursor([])

    async def _update(self, sql, params):
        m = re.match(r"UPDATE\s+(\w+)\s+SET\s+(.*?)\s+WHERE\s+(.*)", sql, re.I)
        if not m: return SQLiteCursor([])
        table, assignments, where = m.groups()
        pos = [0]; updates = {}
        for item in assignments.split(","):
            field, expr = item.split("=", 1); field = field.strip()
            expr = expr.strip()
            inc = re.match(rf"{re.escape(field)}\s*([+-])\s*(\?|\d+)", expr, re.I)
            if inc:
                val = _value(inc.group(2), params, pos)
                if inc.group(2) == "?": pos[0] += 1
                updates[field] = {"$inc": val if inc.group(1) == "+" else -val}
            else:
                updates[field] = _value(expr, params, pos)
                if expr == "?": pos[0] += 1
        # SET placeholders come before WHERE placeholders in UPDATE queries.
        # Keep the parameter positions aligned with the original SQL call.
        filt = _conditions(where, params[pos[0]:])
        for field, value in updates.items():
            if isinstance(value, dict) and "$inc" in value:
                await _sqlite_db[table].update_many(filt, {"$inc": {field: value["$inc"]}})
            else:
                await _sqlite_db[table].update_many(filt, {"$set": {field: value}})
        return SQLiteCursor([])

    async def _delete(self, sql, params):
        m = re.match(r"DELETE FROM\s+(\w+)(?:\s+WHERE\s+(.*))?", sql, re.I)
        if m: await _sqlite_db[m.group(1)].delete_many(_conditions(m.group(2), params))
        return SQLiteCursor([])



def db_conn():
    return SQLiteCompatConnection()


async def init_db_pool() -> None:
    return None


async def close_db_pool() -> None:
    if _sqlite_db:
        await _sqlite_db.close()


_NUMERIC_SETTING_KEYS = {
    "referral_reward", "premium_daily_bonus_multiplier", "premium_daily_bonus",
    "star_rate", "coin_rate_bdt", "daily_bonus",
}
_JSON_SETTING_KEYS = {
    "coin_packages", "gem_packages", "premium_pricing", "mystery_box_pricing",
    "streak_rewards", "referral_milestones",
}


async def _repair_corrupt_settings() -> None:
    """One-time startup sanity check: if a settings value in the DB doesn't
    match its expected type (e.g. text landed in a numeric/JSON field due to
    a bad migration), reset it back to the known-good default instead of
    letting the bot crash on every use."""
    async for doc in _sqlite_db.settings.find({}):
        key, value = doc.get("key"), doc.get("value")
        default = DEFAULT_SETTINGS.get(key)
        if default is None:
            continue
        broken = False
        if key in _NUMERIC_SETTING_KEYS:
            try:
                float(value)
            except (TypeError, ValueError):
                broken = True
        elif key in _JSON_SETTING_KEYS:
            try:
                parsed = json.loads(value) if value else None
                # An empty list/dict where the default has real entries means
                # the pricing/rewards data itself is missing, not just malformed.
                if parsed in (None, [], {}) and default not in ("[]", "{}"):
                    broken = True
            except (TypeError, ValueError, json.JSONDecodeError):
                broken = True
        if broken:
            log.warning("Repairing corrupt setting %r (was %r) -> default %r", key, value, default)
            await _sqlite_db.settings.update_one({"key": key}, {"$set": {"value": default}})


async def _repair_file_ids() -> None:
    """Give every file one stable, unique numeric id.

    The SQL-to-SQLite layer used to generate ids from the current maximum.
    Imported/duplicated documents could therefore receive the same
    ``file_pk``; every inline button then opened whichever duplicate SQLite
    returned first.  Keep the first existing id and assign new ids to later
    duplicates so newly rendered buttons always identify the clicked file.
    """
    # Backfill fields that SQLite used to provide via DEFAULT clauses.
    await _sqlite_db.files.update_many(
        {"is_deleted": {"$exists": False}}, {"$set": {"is_deleted": 0}}
    )
    await _sqlite_db.files.update_many(
        {"downloads_count": {"$exists": False}}, {"$set": {"downloads_count": 0}}
    )
    await _sqlite_db.files.update_many(
        {"featured": {"$exists": False}}, {"$set": {"featured": 0}}
    )
    await _sqlite_db.files.update_many(
        {"mystery_tier": {"$exists": False}}, {"$set": {"mystery_tier": None}}
    )
    # Bulk-upload fields: existing live files stay published; drafts need status.
    await _sqlite_db.files.update_many(
        {"status": {"$exists": False}}, {"$set": {"status": FILE_STATUS_PUBLISHED}}
    )
    await _sqlite_db.files.update_many(
        {"status": None}, {"$set": {"status": FILE_STATUS_PUBLISHED}}
    )
    await _sqlite_db.files.update_many(
        {"status": ""}, {"$set": {"status": FILE_STATUS_PUBLISHED}}
    )
    # Preserve original Telegram filename when only file_name was stored.
    docs_missing_orig = await _sqlite_db.files.find(
        {"original_filename": {"$exists": False}},
        {"_id": 1, "file_name": 1},
    ).to_list(length=None)
    for doc in docs_missing_orig:
        await _sqlite_db.files.update_one(
            {"_id": doc["_id"]},
            {"$set": {"original_filename": doc.get("file_name") or ""}},
        )
    files = await _sqlite_db.files.find(
        {}, {"_id": 1, "file_pk": 1}
    ).sort([("file_pk", 1), ("_id", 1)]).to_list(length=None)
    used: set[int] = set()
    next_id = 1
    repairs = 0
    for doc in files:
        raw_id = doc.get("file_pk")
        try:
            file_id = int(raw_id)
        except (TypeError, ValueError):
            file_id = 0
        if file_id > 0 and file_id not in used:
            if not isinstance(raw_id, int) or isinstance(raw_id, bool):
                await _sqlite_db.files.update_one(
                    {"_id": doc["_id"]}, {"$set": {"file_pk": file_id}}
                )
            used.add(file_id)
            next_id = max(next_id, file_id + 1)
            continue
        while next_id in used:
            next_id += 1
        await _sqlite_db.files.update_one(
            {"_id": doc["_id"]}, {"$set": {"file_pk": next_id}}
        )
        used.add(next_id)
        next_id += 1
        repairs += 1
    if repairs:
        log.warning("Repaired %d duplicate/missing file id(s)", repairs)


async def init_db() -> None:
    global _sqlite_db, SQLITE_DB_PATH
    # A clone owner without an instance id means this process was launched
    # outside the clone manager (or with incomplete environment). Do NOT fall
    # back to the main bot.db, because that would expose the main user list.
    if CLONE_OWNER_USER_ID > 0 and TEAM_INSTANCE_ID <= 0:
        raise RuntimeError(
            "Clone database isolation check failed: clone owner is configured "
            "but TEAM_INSTANCE_ID is missing. Start this clone through the main bot's clone manager."
        )
    # Fail closed for clone processes: never let a clone silently open bot.db
    # (or any other database) if its isolated per-instance path is misconfigured.
    if TEAM_INSTANCE_ID > 0:
        if not MAIN_SQLITE_DB_PATH:
            raise RuntimeError(
                "Clone database isolation check failed: MAIN_SQLITE_DB_PATH is missing. "
                "Start this clone from the main bot's clone manager."
            )
        main_path = Path(MAIN_SQLITE_DB_PATH).expanduser().resolve()
        expected_path = (main_path.parent / CLONE_DB_DIRNAME / f"clone_{TEAM_INSTANCE_ID}.db").resolve()
        configured_path = Path(SQLITE_DB_PATH).expanduser()
        if not configured_path.is_absolute():
            configured_path = Path(__file__).resolve().parent / configured_path
        configured_path = configured_path.resolve()
        if configured_path != expected_path or configured_path == main_path:
            raise RuntimeError(
                "Clone database isolation check failed: configured database path does not "
                f"match this clone's dedicated database ({expected_path})."
            )
        # Normalize to the validated absolute path before opening SQLite.
        SQLITE_DB_PATH = str(expected_path)

    _sqlite_db = SQLiteDatabase(SQLITE_DB_PATH)
    await _sqlite_db.open()
    # Log the effective database file so a deployed clone can be verified from
    # startup logs; clone user-list queries use this same _sqlite_db instance.
    log.info(
        "Database opened: path=%s instance_id=%s clone_owner_id=%s",
        Path(_sqlite_db.path).resolve(), TEAM_INSTANCE_ID, CLONE_OWNER_USER_ID
    )
    # Index the JSON document keys used by common lookups and unique business records.
    indexes = {
        "settings": ["key"],
        "users": ["username"],
        "admins": ["user_id"],
        "files": ["file_pk", "is_deleted", "file_name"],
        "purchases": ["user_id", "file_pk"],
        "wishlist": ["user_id", "file_pk"],
        "store_views": ["user_id", "viewed_at"],
        "support_tickets": ["ticket_id", "user_id", "status"],
        "redeems": ["code", "status"],
        "redeem_uses": ["code", "user_id"],
        "referrals": ["referrer_id", "new_user_id"],
        "transactions": ["user_id", "timestamp"],
        "payments": ["payment_id", "user_id", "status"],
        "force_channels": ["username"],
        "force_join_requests": ["chat_id", "user_id", "status"],
        "bot_admin_chats": ["chat_id", "status"],
        "bot_instances": ["owner_user_id", "bot_id", "status"],
        "clone_requests": ["user_id", "status", "bot_id"],
    }
    for collection, fields in indexes.items():
        for field in fields:
            try:
                await _sqlite_db[collection].create_index(field)
            except Exception:
                log.warning("Could not create SQLite index %s.%s", collection, field)
    for collection, spec in (
        ("files", [("is_deleted", 1), ("file_pk", -1)]),
        ("payments", [("status", 1), ("payment_id", -1)]),
        ("force_join_requests", [("chat_id", 1), ("user_id", 1)]),
    ):
        try:
            await _sqlite_db[collection].create_index(spec)
        except Exception:
            log.warning("Could not create SQLite compound index on %s", collection)
    for collection, spec in (
        ("users", [("user_id", 1)]),
        ("wallet", [("user_id", 1)]),
        ("premium", [("user_id", 1)]),
        ("redeem_uses", [("code", 1), ("user_id", 1)]),
        ("purchases", [("user_id", 1), ("file_pk", 1)]),
        ("referrals", [("new_user_id", 1)]),
        ("redeems", [("code", 1)]),
    ):
        try:
            await _sqlite_db[collection].create_index(spec, unique=True)
        except Exception:
            log.warning("Could not create SQLite unique index on %s", collection)
    await _repair_file_ids()
    for k, v in DEFAULT_SETTINGS.items():
        await _sqlite_db.settings.update_one({"key": k}, {"$setOnInsert": {"key": k, "value": v}}, upsert=True)
    coin_packages_row = await _sqlite_db.settings.find_one(
        {"key": "coin_packages"}, {"value": 1, "_id": 0}
    )
    try:
        stored_coin_packages = json.loads(coin_packages_row.get("value", "[]"))
    except (AttributeError, TypeError, ValueError, json.JSONDecodeError):
        stored_coin_packages = None
    if stored_coin_packages == LEGACY_DEFAULT_COIN_PACKAGES:
        await _sqlite_db.settings.update_one(
            {"key": "coin_packages"},
            {"$set": {"value": json.dumps(DEFAULT_COIN_PACKAGES)}},
        )
    await _repair_corrupt_settings()
    if OWNER_ID > 0:
        await _sqlite_db.admins.update_one(
            {"user_id": OWNER_ID},
            {"$setOnInsert": {"user_id": OWNER_ID, "added_date": datetime.utcnow().isoformat(), "role": "owner"}},
            upsert=True,
        )
    log.info("SQLite database ready: %s", _sqlite_db.path)



async def get_setting(key: str, default: str = "") -> str:
    # Settings are read on almost every screen.  Keep a process-local cache
    # so one Telegram click does not cause several round trips to Atlas.
    async with _settings_cache_lock:
        if key in _settings_cache:
            value = _settings_cache[key]
            return value if value not in (None, "") else default
        row = await _sqlite_db.settings.find_one({"key": key}, {"value": 1, "_id": 0})
        value = row.get("value") if row else default
        _settings_cache[key] = value
        return value if value not in (None, "") else default


async def get_setting_int(key: str, default: int) -> int:
    """Like get_setting but always returns a usable int, even if the stored
    value is missing, blank, or corrupted (falls back to default)."""
    raw = await get_setting(key, str(default))
    try:
        return int(raw)
    except (TypeError, ValueError):
        log.warning("Setting %r has invalid int value %r; using default %r", key, raw, default)
        return default


async def get_setting_float(key: str, default: float) -> float:
    """Like get_setting but always returns a usable float, even if the stored
    value is missing, blank, or corrupted (falls back to default)."""
    raw = await get_setting(key, str(default))
    try:
        return float(raw)
    except (TypeError, ValueError):
        log.warning("Setting %r has invalid float value %r; using default %r", key, raw, default)
        return default


def _reward_steps(raw, step_key: str) -> list[dict]:
    """Clean a referral_milestones / streak_rewards setting.

    Admins edit these as JSON by hand, so entries can be strings ("5"), use
    another key ("coins" instead of "reward"), or not be objects at all.
    Bad entries are skipped instead of crashing My Stats / Refer & Earn.
    """
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    steps = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            step = int(item[step_key])
            reward = int(item.get("reward", item.get("coins", 0)) or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if step > 0:
            steps.append({step_key: step, "reward": reward})
    return sorted(steps, key=lambda x: x[step_key])


async def get_setting_json(key: str, default):
    """Like get_setting but always returns usable parsed JSON, even if the
    stored value is missing, blank, or corrupted (falls back to default)."""
    raw = await get_setting(key, "")
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError, json.JSONDecodeError):
        log.warning("Setting %r has invalid JSON value %r; using default", key, raw)
        return default


async def set_setting(key: str, value: str) -> None:
    # Use a real SQLite upsert here.  The SQL compatibility layer is useful
    # for the older handlers, but it made this frequently used path slower
    # and could leave duplicate settings in imported databases.
    await _sqlite_db.settings.update_one(
        {"key": key},
        {"$set": {"key": key, "value": value}},
        upsert=True,
    )
    async with _settings_cache_lock:
        _settings_cache[key] = value



async def ensure_user(user_id: int, username: str | None, first_name: str | None,
                       referred_by: int | None = None) -> bool:
    """Returns True if this is a newly created user."""
    async with db_conn() as db:
        cur = await db.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
        exists = await cur.fetchone()
        now = datetime.utcnow().isoformat()
        if exists:
            await db.execute(
                "UPDATE users SET username=?, first_name=?, last_seen=? WHERE user_id=?",
                (username, first_name, now, user_id),
            )
            await db.commit()
            return False
        await db.execute(
            "INSERT INTO users (user_id, username, first_name, join_date, referred_by, last_seen) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, username, first_name, now, referred_by, now),
        )
        await db.execute(
            "INSERT OR IGNORE INTO wallet (user_id, coins) VALUES (?, 0)", (user_id,)
        )
        await db.commit()
        return True


_clone_owner_id_cache: int | None = None
_clone_owner_resolved = False


async def get_clone_instance_owner_id() -> int | None:
    """On a clone/team process, return the assigned instance owner user id.

    Main bot always returns None. Clone DBs are isolated (no bot_instances
    table data from main), so ownership is passed via CLONE_OWNER_USER_ID env
    when the main process spawns the clone.
    """
    global _clone_owner_id_cache, _clone_owner_resolved
    if team_clone_features_enabled():
        return None
    if _clone_owner_resolved:
        return _clone_owner_id_cache
    owner_id: int | None = None
    if CLONE_OWNER_USER_ID > 0:
        owner_id = int(CLONE_OWNER_USER_ID)
    _clone_owner_id_cache = owner_id
    _clone_owner_resolved = True
    return owner_id


async def is_clone_instance_owner(user_id: int) -> bool:
    """True if this process is a clone and user_id owns that instance."""
    if team_clone_features_enabled():
        return False
    owner = await get_clone_instance_owner_id()
    return bool(owner and int(user_id) == int(owner))


async def is_admin(user_id: int) -> bool:
    """Main owner, or the explicitly assigned owner of this isolated clone.

    Clone ownership is enabled only in clone mode and is sourced from the
    CLONE_OWNER_USER_ID injected by the main bot's approved instance manager.
    A clone owner can administer only this clone's separate database/process.
    """
    try:
        uid = int(user_id)
        if uid == int(OWNER_ID):
            return True
        return await is_clone_instance_owner(uid)
    except (TypeError, ValueError):
        return False


async def is_banned(user_id: int) -> bool:
    async with db_conn() as db:
        cur = await db.execute("SELECT is_banned FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return bool(row and row[0])


async def get_user_row(user_id: int):
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        return await cur.fetchone()



async def get_balance(user_id: int) -> int:
    async with db_conn() as db:
        cur = await db.execute("SELECT coins FROM wallet WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        if row is None:
            await db.execute("INSERT OR IGNORE INTO wallet (user_id, coins) VALUES (?, 0)", (user_id,))
            await db.commit()
            return 0
        return row[0]


async def add_coins(user_id: int, amount: int, tx_type: str, description: str = "") -> int:
    async with _db_lock:
        async with db_conn() as db:
            await db.execute(
                "INSERT INTO wallet (user_id, coins) VALUES (?, 0) "
                "ON CONFLICT(user_id) DO NOTHING", (user_id,)
            )
            await db.execute(
                "UPDATE wallet SET coins = coins + ? WHERE user_id=?", (amount, user_id)
            )
            await db.execute(
                "INSERT INTO transactions (user_id, tx_type, amount, description, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, tx_type, amount, description, datetime.utcnow().isoformat()),
            )
            await db.commit()
            cur = await db.execute("SELECT coins FROM wallet WHERE user_id=?", (user_id,))
            row = await cur.fetchone()
            new_balance = row[0]
    asyncio.create_task(log_user_activity(
        user_id, f"➕ <b>+{amount} coins</b> [{html.escape(tx_type)}] {html.escape(description)}\n🪙 New balance: {new_balance}"
    ))
    return new_balance


async def remove_coins(user_id: int, amount: int, tx_type: str, description: str = "") -> bool:
    """Returns False if insufficient balance."""
    async with _db_lock:
        async with db_conn() as db:
            cur = await db.execute("SELECT coins FROM wallet WHERE user_id=?", (user_id,))
            row = await cur.fetchone()
            bal = row[0] if row else 0
            if bal < amount:
                return False
            await db.execute(
                "UPDATE wallet SET coins = coins - ? WHERE user_id=?", (amount, user_id)
            )
            await db.execute(
                "INSERT INTO transactions (user_id, tx_type, amount, description, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, tx_type, -amount, description, datetime.utcnow().isoformat()),
            )
            await db.commit()
    asyncio.create_task(log_user_activity(
        user_id, f"➖ <b>-{amount} coins</b> [{html.escape(tx_type)}] {html.escape(description)}\n🪙 New balance: {bal - amount}"
    ))
    return True



# ============================================================
# 💎 GEMS — paid currency core
# ============================================================
GEM_E = f'<tg-emoji emoji-id="{GEM_EMOJI_ID}">💎</tg-emoji>'
STAR_E = f'<tg-emoji emoji-id="{STAR_EMOJI_ID}">⭐</tg-emoji>'
COIN_E = '<tg-emoji emoji-id="5377690785674175481">🪙</tg-emoji>'


def file_currency(f) -> str:
    """'gems' for Gem-priced files, otherwise 'coins' (legacy default)."""
    try:
        cur = f.get("currency") if hasattr(f, "get") else f["currency"]
    except (KeyError, TypeError, IndexError):
        cur = None
    return "gems" if (cur or "").lower() == "gems" else "coins"


def price_text(price: int, currency: str, html_mode: bool = True) -> str:
    price = int(price or 0)
    if price <= 0:
        return "🆓 FREE"
    if currency == "gems":
        return f"💎 {price} Gems"
    return f"🪙 {price} Coins"


_seq_seeded: set[str] = set()


async def _next_seq(collection: str, pk: str) -> int:
    """Atomic auto-increment backed by a ``counters`` collection.

    The old max()+1 approach let two concurrent inserts get the same id
    (e.g. two payment requests with one payment_id, so accepting one could
    mark both as accepted). The counter is seeded once per process with
    $max, so it never goes below ids that already exist.
    """
    key = f"{collection}.{pk}"
    if key not in _seq_seeded:
        last = await _sqlite_db[collection].find_one(
            {pk: {"$type": "number"}}, {pk: 1, "_id": 0}, sort=[(pk, -1)]
        )
        await _sqlite_db.counters.update_one(
            {"_id": key}, {"$max": {"seq": int((last or {}).get(pk, 0) or 0)}}, upsert=True
        )
        _seq_seeded.add(key)
    doc = await _sqlite_db.counters.find_one_and_update(
        {"_id": key}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER
    )
    return int(doc["seq"])


async def _log_gem_tx(user_id: int, amount: int, tx_type: str, description: str) -> None:
    async with _db_lock:
        tx_id = await _next_seq("transactions", "tx_id")
        await _sqlite_db.transactions.insert_one({
            "tx_id": tx_id,
            "user_id": user_id,
            "tx_type": tx_type,
            "amount": amount,
            "currency": "gems",
            "description": description,
            "timestamp": datetime.utcnow().isoformat(),
        })


async def get_gems(user_id: int) -> int:
    doc = await _sqlite_db.wallet.find_one({"user_id": user_id}, {"_id": 0, "gems": 1})
    return int((doc or {}).get("gems", 0) or 0)


async def add_gems(user_id: int, amount: int, tx_type: str, description: str = "") -> int:
    doc = await _sqlite_db.wallet.find_one_and_update(
        {"user_id": user_id},
        {"$inc": {"gems": int(amount)}, "$setOnInsert": {"coins": 0}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    new_balance = int((doc or {}).get("gems", 0) or 0)
    await _log_gem_tx(user_id, int(amount), tx_type, description)
    asyncio.create_task(log_user_activity(
        user_id, f"💎 <b>+{amount} gems</b> [{html.escape(tx_type)}] {html.escape(description)}\n💎 New gems: {new_balance}"
    ))
    return new_balance


async def remove_gems(user_id: int, amount: int, tx_type: str, description: str = "") -> bool:
    """Atomic: returns False (and changes nothing) if balance is too low."""
    amount = int(amount)
    doc = await _sqlite_db.wallet.find_one_and_update(
        {"user_id": user_id, "gems": {"$gte": amount}},
        {"$inc": {"gems": -amount}},
        return_document=ReturnDocument.AFTER,
    )
    if doc is None:
        return False
    await _log_gem_tx(user_id, -amount, tx_type, description)
    asyncio.create_task(log_user_activity(
        user_id, f"💎 <b>-{amount} gems</b> [{html.escape(tx_type)}] {html.escape(description)}\n💎 New gems: {doc.get('gems', 0)}"
    ))
    return True


async def set_gems(user_id: int, amount: int, description: str = "") -> None:
    await _sqlite_db.wallet.update_one(
        {"user_id": user_id},
        {"$set": {"gems": int(amount)}, "$setOnInsert": {"coins": 0}},
        upsert=True,
    )
    await _log_gem_tx(user_id, 0, "admin_setgems", description or f"Admin set gems to {amount}")


# ============================================================
# 🎨 UI KIT — one consistent card design for every screen
#   ┌ header box (icon + title + optional subtitle)
#   ├ content boxes (key : value rows)
#   └ italic footer hint
# Every screen is built with these helpers so the whole bot looks the same.
# ============================================================
from urllib.parse import quote as _url_quote


def ui_head(icon: str, title: str, subtitle: str | None = None) -> str:
    sub = f"\n<i>{subtitle}</i>" if subtitle else ""
    return f"<blockquote>{icon} <b>{title}</b>{sub}</blockquote>"


def ui_box(*lines) -> str:
    body = "\n".join(str(line) for line in lines if line)
    return f"<blockquote>{body}</blockquote>" if body else ""


def ui_kv(icon: str, label: str, value) -> str:
    return f"{icon} <b>{label} :</b> {value}"


def ui_screen(icon: str, title: str, *boxes: str, subtitle: str | None = None,
              footer: str | None = None) -> str:
    parts = [ui_head(icon, title, subtitle)]
    parts.extend(b for b in boxes if b)
    if footer:
        parts.append(f"<i>{footer}</i>")
    return "\n".join(parts)


def ui_bar(current: int, total: int, width: int = 10) -> str:
    total = max(1, int(total or 1))
    current = max(0, min(int(current or 0), total))
    filled = round(width * current / total)
    return "▰" * filled + "▱" * (width - filled) + f"  {int(current * 100 / total)}%"


def kb_grid(buttons: list, cols: int = 2) -> list[list]:
    return [buttons[i:i + cols] for i in range(0, len(buttons), cols)]


def pager_row(prefix: str, page: int, total_pages: int, style: str = "primary") -> list:
    """⬅ Prev | 📄 2/5 | Next ➡ — the middle button is informational."""
    if total_pages <= 1:
        return []
    row = []
    if page > 0:
        row.append(InlineKeyboardButton("⬅ Prev", callback_data=f"{prefix}{page - 1}", style=style))
    row.append(InlineKeyboardButton(f"📄 {page + 1}/{total_pages}", callback_data="ui:noop", style=style))
    if page + 1 < total_pages:
        row.append(InlineKeyboardButton("Next ➡", callback_data=f"{prefix}{page + 1}", style=style))
    return row


def back_row(cb: str, label: str = "⬅ Back") -> list:
    return [InlineKeyboardButton(label, callback_data=cb, style="primary")]


async def cb_ui_noop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        await update.callback_query.answer()
    except TelegramError:
        pass


def _pretty_tx(tx_type: str | None) -> str:
    return html.escape((tx_type or "—").replace("_", " "))


async def premium_status_line(user_id: int) -> str:
    row = await get_premium(user_id)
    if row and row["is_lifetime"]:
        return ui_kv("👑", "Premium", "<b>Lifetime</b> ✅")
    if row and row["expiry_date"]:
        try:
            if datetime.fromisoformat(row["expiry_date"]) > datetime.utcnow():
                return ui_kv("👑", "Premium", f"<b>Active</b> · till {fmt_date(row['expiry_date'])}")
        except (TypeError, ValueError):
            pass
    return ui_kv("⭐", "Premium", "<i>Not Active</i>")



async def get_premium(user_id: int):
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM premium WHERE user_id=?", (user_id,))
        return await cur.fetchone()


async def is_premium_active(user_id: int) -> bool:
    row = await get_premium(user_id)
    if not row:
        return False
    if row["is_lifetime"]:
        return True
    if row["expiry_date"] and datetime.fromisoformat(row["expiry_date"]) > datetime.utcnow():
        return True
    return False


async def grant_premium(user_id: int, days: int | None, admin_id: int) -> None:
    current = await get_premium(user_id)
    if days is not None and current and current["is_lifetime"]:
        return  # already lifetime; a timed grant must not downgrade it
    base = datetime.utcnow()
    if days is not None and current and current["expiry_date"]:
        try:
            existing = datetime.fromisoformat(str(current["expiry_date"]))
            if existing > base:
                base = existing  # extend remaining time instead of resetting it
        except (TypeError, ValueError):
            pass
    async with db_conn() as db:
        if days is None:
            await db.execute(
                "INSERT INTO premium (user_id, expiry_date, is_lifetime, granted_by, granted_at) "
                "VALUES (?, NULL, 1, ?, ?) ON CONFLICT(user_id) DO UPDATE SET "
                "expiry_date=NULL, is_lifetime=1, granted_by=excluded.granted_by, granted_at=excluded.granted_at",
                (user_id, admin_id, datetime.utcnow().isoformat()),
            )
        else:
            expiry = (base + timedelta(days=days)).isoformat()
            await db.execute(
                "INSERT INTO premium (user_id, expiry_date, is_lifetime, granted_by, granted_at) "
                "VALUES (?, ?, 0, ?, ?) ON CONFLICT(user_id) DO UPDATE SET "
                "expiry_date=excluded.expiry_date, is_lifetime=0, granted_by=excluded.granted_by, granted_at=excluded.granted_at",
                (user_id, expiry, admin_id, datetime.utcnow().isoformat()),
            )
        await db.commit()


async def remove_premium(user_id: int) -> None:
    async with db_conn() as db:
        await db.execute("DELETE FROM premium WHERE user_id=?", (user_id,))
        await db.commit()

PREMIUM_FILE_DISCOUNT = 50

async def get_effective_file_price(user_id: int, listed_price: int) -> int:
    """Return the actual price paid by this user for a file."""
    listed_price = int(listed_price or 0)
    if listed_price <= 0:
        return 0
    if await is_premium_active(user_id):
        return max(0, listed_price - PREMIUM_FILE_DISCOUNT)
    return listed_price

def user_reply_keyboard(admin: bool, user_id: int | None = None) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton("Buy Files", style="success", icon_custom_emoji_id="5312361253610475399")],
        [KeyboardButton("Daily Bonus", style="primary", icon_custom_emoji_id="5442939099906325301"),
         KeyboardButton("Mystery Box", style="success", icon_custom_emoji_id="6102393953401705076")],
        [KeyboardButton("Refer & Earn", style="primary", icon_custom_emoji_id="6001078118725456537"),
         KeyboardButton("🎟️ Redeem Code", style="primary")],
        [KeyboardButton("My Stats", style="primary", icon_custom_emoji_id="5229045747130843073"),
         KeyboardButton("Leaderboard", style="primary", icon_custom_emoji_id="6194737030165959506")],
        [KeyboardButton("My Wallet", style="primary", icon_custom_emoji_id="6321018878373667081"),
         KeyboardButton("Support", style="primary", icon_custom_emoji_id="5326026611185704811")],
        [KeyboardButton("More Features", style="primary")],
    ]
    # MAIN bot only: users can request a clone (token → pending → owner approves).
    # Clone/team deployments set ENABLE_TEAM_CLONE_FEATURES=False so these stay hidden.
    if team_clone_features_enabled():
        # MAIN bot only — hidden on clone/team deployments
        rows.append([
            KeyboardButton("Clone Bot", style="success"),
            KeyboardButton("Team Instance", style="primary"),
        ])
        rows.append([KeyboardButton("My Clone Status", style="primary")])
    # Main owner gets the main panel; approved clone owner gets only this
    # clone's panel. CLONE_OWNER_USER_ID is injected by the main manager.
    is_local_clone_owner = (
        not team_clone_features_enabled()
        and CLONE_OWNER_USER_ID > 0
        and user_id is not None
        and int(user_id) == int(CLONE_OWNER_USER_ID)
    )
    if user_id is not None and (int(user_id) == int(OWNER_ID) or is_local_clone_owner):
        rows.append([KeyboardButton("👑 Admin Panel", style="primary")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def admin_reply_keyboard(is_owner: bool = True) -> ReplyKeyboardMarkup:
    """Full admin control keyboard — replaces the user keyboard entirely while
    the admin is inside the Admin Panel. Senior/Junior admins get a reduced
    set — Force Channels and Settings are Owner-only sections. Requires
    python-telegram-bot >= 22.7 (Bot API 9.4+) for `style` to render as
    colored buttons in Telegram; see requirements.txt.

    Clone/team bots (ENABLE_TEAM_CLONE_FEATURES=0): hide infrastructure
    controls — Channel Manager, Team/Clone manager, Logs GC, and anything
    that only the main bot owner should run. Clone instance owners still
    get the day-to-day admin tools (upload, wallet, files, etc.).
    """
    is_main = team_clone_features_enabled()
    admin_mgr_label = "🛡 Admin Manager" if is_owner else "📋 Admin List"
    buttons = ["📤 Upload File", "📂 Manage Files", "💰 Wallet Manager", "🎟 Redeem Manager"]
    buttons += ["📡 Force Channels"]
    # Channel Manager / Team Instances / Logs GC — MAIN bot only
    if is_main:
        buttons += ["📢 Channel Manager"]
        if is_owner:
            buttons += ["Team Instances", "Handle Clone Bots"]
            buttons += ["📊 LOGS MANAGEMENT"]
    buttons += ["📢 Broadcast", "👥 User Manager", "👤 All Users", "👑 Premium Manager", "📊 Statistics", "🛠 Maintenance"]
    buttons += ["🚀 Engagement Manager", "⚙ Settings"]
    buttons += [admin_mgr_label, "🖼 Buy Files Media"]
    if is_owner:
        buttons += ["📝 Welcome Text"]

    rows = [
        [KeyboardButton(buttons[i], style="primary")] + (
            [KeyboardButton(buttons[i + 1], style="primary")] if i + 1 < len(buttons) else []
        )
        for i in range(0, len(buttons), 2)
    ]
    rows.append([KeyboardButton("⬅️ Back to Main", style="primary")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def admin_panel_keyboard() -> InlineKeyboardMarkup:
    """Inline admin home. Clone bots hide DB/auto-backup, Channel Manager,
    Logs GC, and Team/Clone manager — those stay on the MAIN bot only."""
    is_main = team_clone_features_enabled()
    rows = [
        [InlineKeyboardButton("📤 Upload File", callback_data="ad:upload", style="primary"),
         InlineKeyboardButton("📂 Manage Files", callback_data="ad:managefiles", style="primary")],
        [InlineKeyboardButton("💰 Wallet Manager", callback_data="ad:walletmgr", style="primary"),
         InlineKeyboardButton("🎟 Redeem Manager", callback_data="ad:redeemmgr", style="primary")],
        [InlineKeyboardButton("📡 Force Channels", callback_data="ad:fcmgr", style="primary"),
         InlineKeyboardButton("📢 Broadcast", callback_data="ad:broadcast", style="primary")],
        [InlineKeyboardButton("👥 User Manager", callback_data="ad:usermgr", style="primary"),
         InlineKeyboardButton("👑 Premium Manager", callback_data="ad:premiummgr", style="primary")],
        [InlineKeyboardButton("📊 Statistics", callback_data="ad:stats", style="primary"),
         InlineKeyboardButton("🛠 Maintenance", callback_data="ad:maintenance", style="primary")],
        [InlineKeyboardButton("🚀 Engagement Manager", callback_data="eng:home", style="success"),
         InlineKeyboardButton("⚙ Settings", callback_data="ad:settings", style="primary")],
        [InlineKeyboardButton("🛡 Admin Manager", callback_data="ad:adminmgr", style="primary")],
        [InlineKeyboardButton("🖼 Buy Files Media", callback_data="ad:bfmedia", style="primary"),
         InlineKeyboardButton("🎞 Welcome Slides", callback_data="ad:wslides", style="primary")],
        [InlineKeyboardButton("📝 Welcome Text", callback_data="ad:wtext", style="success")],
        [InlineKeyboardButton("📥 Import User Database", callback_data="udb:import", style="primary")],
    ]
    # Infrastructure: MAIN only (auto backup / channel mgr / logs GC / clones)
    if is_main:
        rows.append([
            InlineKeyboardButton("🗄 Database Manager", callback_data="ad:dbmanager", style="primary"),
            InlineKeyboardButton("📢 Channel Manager", callback_data="ad:channelmgr", style="primary"),
        ])
        rows.append([
            InlineKeyboardButton("🗄 Universal Clone DB Manager", callback_data="ucdm:home", style="success"),
        ])
        rows.append([InlineKeyboardButton("📊 LOGS MANAGEMENT", callback_data="ad:logsmgr", style="primary")])
        rows.append([
            InlineKeyboardButton("Team Instances", callback_data="ad:teaminst", style="primary"),
            InlineKeyboardButton("Handle Clone Bots", callback_data="tm:handle", style="success"),
        ])
    return InlineKeyboardMarkup(rows)


# ============================================================
# USER FEATURE HUB — only expose features enabled by the owner
# ============================================================
async def handle_user_feature_hub(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    enabled = {}
    for key, (label, _limit) in ENGAGEMENT_FEATURES.items():
        enabled[key] = (await get_setting(f"eng_{key}_enabled", "0")) == "1"
    rows = []
    if enabled.get("smart_search"):
        rows.append([InlineKeyboardButton("Smart Search", callback_data="feat:search", style="primary")])
    if enabled.get("file_requests"):
        rows.append([InlineKeyboardButton("Request a File", callback_data="feat:request", style="success")])
    if enabled.get("login_streak"):
        rows.append([InlineKeyboardButton("Login Streak", callback_data="feat:streak", style="success")])
    if not rows:
        await update.effective_message.reply_text(
            "<b>More Features</b>\n\nAbhi owner ne koi extra feature enable nahi kiya hai. Jaldi wapas aana!",
            parse_mode=ParseMode.HTML,
        )
        return
    rows.append([InlineKeyboardButton("Close", callback_data="feat:close", style="danger")])
    await update.effective_message.reply_text(
        "<b>More Features</b>\n\nNeeche se feature choose karo:",
        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(rows),
    )


async def cb_user_feature_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await guard_user(update, context):
        return
    action = (q.data or "").split(":", 1)[-1]
    if action == "search":
        if (await get_setting("eng_smart_search_enabled", "0")) != "1":
            await q.answer("Feature is currently disabled.", show_alert=True); return
        await q.answer()
        await q.message.reply_text("<b>Smart Search</b>\n\nFile ka naam ya keyword bhejo:", parse_mode=ParseMode.HTML)
        context.user_data["awaiting_user_smart_search"] = True
    elif action == "request":
        if (await get_setting("eng_file_requests_enabled", "0")) != "1":
            await q.answer("Feature is currently disabled.", show_alert=True); return
        await q.answer()
        await handle_file_request_prompt(update, context)
    elif action == "streak":
        if (await get_setting("eng_login_streak_enabled", "0")) != "1":
            await q.answer("Feature is currently disabled.", show_alert=True); return
        async with db_conn() as db:
            cur = await db.execute("SELECT login_streak, last_login_date FROM users WHERE user_id=?", (update.effective_user.id,))
            row = await cur.fetchone()
        streak = int((row[0] if row else 0) or 0)
        last = row[1] if row else None
        await q.answer()
        await q.message.reply_text(
            f"<b>Daily Login Streak</b>\n\nCurrent streak: <b>{streak} day(s)</b>\nLast check-in: <code>{html.escape(str(last or 'Not yet'))}</code>\n\nBot ko roz open karo aur streak maintain rakho.",
            parse_mode=ParseMode.HTML,
        )
    elif action == "previewinfo":
        if (await get_setting("eng_file_preview_enabled", "0")) != "1":
            await q.answer("Feature is currently disabled.", show_alert=True); return
        await q.answer("Preview is shown on supported file cards in Buy Files.", show_alert=True)
    elif action == "close":
        await q.answer()
        await q.message.delete()
    else:
        await q.answer("Unknown action", show_alert=True)


async def cb_user_smart_search_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    if not await guard_user(update, context):
        return ConversationHandler.END
    if (await get_setting("eng_smart_search_enabled", "0")) != "1":
        await q.answer("Feature is currently disabled.", show_alert=True)
        return ConversationHandler.END
    await q.answer()
    await q.message.reply_text("<b>Smart Search</b>\n\nFile ka naam ya keyword bhejo:", parse_mode=ParseMode.HTML)
    return USER_SEARCH


async def conv_user_smart_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await guard_user(update, context):
        return ConversationHandler.END
    if (await get_setting("eng_smart_search_enabled", "0")) != "1":
        await update.effective_message.reply_text("Smart Search abhi disabled hai.")
        return ConversationHandler.END
    query = (update.effective_message.text or "").strip()
    if len(query) < 2:
        await update.effective_message.reply_text("Kam se kam 2 characters ka keyword bhejo.")
        return USER_SEARCH
    limit = max(1, min(30, await get_setting_int("eng_smart_search_limit", 20)))
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT file_pk, file_name, file_kind, file_size FROM files "
            "WHERE is_deleted=0 AND file_name LIKE ? ORDER BY file_name COLLATE NOCASE LIMIT ?",
            (f"%{query[:80]}%", limit),
        )
        results = await cur.fetchall()
    if not results:
        await update.effective_message.reply_text("😕 Is keyword se koi file nahi mili. Dusra naam try karo.")
        return ConversationHandler.END
    lines = [f"{i}. <b>{html.escape(str(row['file_name']))}</b> · {html.escape(str(row['file_kind'] or 'file'))} · {fmt_size(row['file_size'] or 0)}" for i, row in enumerate(results, 1)]
    await update.effective_message.reply_text(
        "🔎 <b>Search Results</b>\n\n" + "\n".join(lines) +
        "\n\nPurchase/download ke liye <b>Buy Files</b> mein file select karo.",
        parse_mode=ParseMode.HTML,
    )
    return ConversationHandler.END


# ============================================================
# ENGAGEMENT & STORE FEATURE CONTROL CENTER
# ============================================================
ENGAGEMENT_FEATURES = {
    "auto_delivery": ("⏱ Auto File Delivery & Retry", 3),
    "file_preview": ("🖼 File Preview", 1),
    "smart_search": ("🔎 Smart Search", 20),
    "file_requests": ("📨 Request a File", 5),
    "limited_stock": ("📦 Limited Stock", 100),
    "gift_purchase": ("🎁 Gift Purchase", 5),
    "refund_requests": ("↩️ Refund Requests", 7),
    "file_update_alerts": ("🔔 File Update Alerts", 1),
    "multi_language": ("🌐 Multi-Language", 3),
    "user_levels": ("🏅 User Levels", 3),
    "login_streak": ("🔥 Daily Login Streak", 30),
    "daily_mystery": ("🎁 Daily Mystery Box", 1),
    "daily_challenges": ("🎯 Daily Challenges", 3),
    "surprise_drops": ("🚀 Surprise Drops", 10),
    "weekend_special": ("🎉 Weekend Special", 20),
    "flash_sales": ("⚡ Flash Sales", 50),
    "treasure_hunt": ("🗺 Treasure Hunt", 10),
    "comeback_rewards": ("💌 Comeback Rewards", 15),
    "referral_missions": ("👥 Referral Missions", 5),
    "collection_badges": ("🏆 Collection Badges", 20),
}


def _engagement_feature_key(code: str) -> str | None:
    return code if code in ENGAGEMENT_FEATURES else None


async def _engagement_panel_text() -> str:
    lines = ["<b>🚀 Engagement & Store Manager</b>",
             "Yahan se features ON/OFF aur unki numeric limits configure kar sakte ho.", ""]
    for key, (label, default_limit) in ENGAGEMENT_FEATURES.items():
        enabled = (await get_setting(f"eng_{key}_enabled", "0")) == "1"
        limit = await get_setting_int(f"eng_{key}_limit", default_limit)
        lines.append(f"{'🟢' if enabled else '⚪'} {html.escape(label)} — <b>{'ON' if enabled else 'OFF'}</b> · Limit: <code>{limit}</code>")
    lines += ["", "Note: ON/OFF and limits are saved in the existing SQLite settings store."]
    return "\n".join(lines)


def _engagement_panel_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for key, (label, _default) in ENGAGEMENT_FEATURES.items():
        # Keep buttons API-compatible: omit the optional style field entirely.
        rows.append([
            InlineKeyboardButton(label[:30], callback_data=f"eng:toggle:{key}"),
            InlineKeyboardButton("−", callback_data=f"eng:limit:{key}:-"),
            InlineKeyboardButton("+", callback_data=f"eng:limit:{key}:+"),
        ])
    rows.append([InlineKeyboardButton("🔄 Refresh", callback_data="eng:home"),
                 InlineKeyboardButton("⬅ Back", callback_data="ad:home")])
    return InlineKeyboardMarkup(rows)


async def cb_engagement_manager(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Open engagement controls from either a reply-keyboard text button
    or an inline callback button. Text routes do not have callback_query.
    """
    user = update.effective_user
    if user is None or not await is_admin(user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        elif update.effective_message:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return

    panel_text = await _engagement_panel_text()
    if update.callback_query:
        q = update.callback_query
        await q.answer()
        await q.edit_message_text(panel_text, parse_mode=ParseMode.HTML,
                                  reply_markup=_engagement_panel_keyboard())
    elif update.effective_message:
        await update.effective_message.reply_text(
            panel_text, parse_mode=ParseMode.HTML,
            reply_markup=_engagement_panel_keyboard(),
        )


async def cb_engagement_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await is_admin(update.effective_user.id):
        await q.answer(ADMIN_ONLY_MSG, show_alert=True)
        return
    parts = (q.data or "").split(":")
    if len(parts) == 2 and parts[1] == "home":
        await q.answer()
    elif len(parts) == 3 and parts[1] == "toggle":
        key = _engagement_feature_key(parts[2])
        if not key:
            await q.answer("Invalid feature", show_alert=True)
            return
        current = (await get_setting(f"eng_{key}_enabled", "0")) == "1"
        await set_setting(f"eng_{key}_enabled", "0" if current else "1")
        await q.answer("Feature " + ("OFF" if current else "ON"))
    elif len(parts) == 4 and parts[1] == "limit":
        key = _engagement_feature_key(parts[2])
        if not key or parts[3] not in ("+", "-"):
            await q.answer("Invalid setting", show_alert=True)
            return
        default_limit = ENGAGEMENT_FEATURES[key][1]
        current = await get_setting_int(f"eng_{key}_limit", default_limit)
        updated = max(1, min(100000, current + (1 if parts[3] == "+" else -1)))
        await set_setting(f"eng_{key}_limit", str(updated))
        await q.answer(f"Limit: {updated}")
    else:
        await q.answer("Invalid action", show_alert=True)
        return
    await q.edit_message_text(await _engagement_panel_text(), parse_mode=ParseMode.HTML,
                              reply_markup=_engagement_panel_keyboard())


# ============================================================
# DATABASE MANAGER — scheduled backups + portable import/export
# ============================================================
DB_BACKUP_DIR = Path(__file__).resolve().parent / "backups"
DB_BACKUP_JOB_NAME = "database_auto_backup"
DB_IMPORT_MAX_BYTES = 40 * 1024 * 1024
DB_IMPORTABLE_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".json", ".csv", ".sql", ".zip"}
DB_BACKUP_INTERVAL_DEFAULT = 3600


def _db_manager_keyboard(auto_enabled: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📦 Backup Now", callback_data="dbm:backup")],
        [InlineKeyboardButton("⏱ Set Backup Interval", callback_data="dbm:interval"),
         InlineKeyboardButton("🔔 Auto Backup: " + ("ON" if auto_enabled else "OFF"), callback_data="dbm:toggle")],
        [InlineKeyboardButton("📤 Export SQLite", callback_data="dbm:export:sqlite"),
         InlineKeyboardButton("📤 Export JSON", callback_data="dbm:export:json")],
        [InlineKeyboardButton("📤 Export CSV", callback_data="dbm:export:csv"),
         InlineKeyboardButton("📤 Export SQL", callback_data="dbm:export:sql")],
        [InlineKeyboardButton("📥 Import Database", callback_data="dbm:import")],
        [InlineKeyboardButton("🗑 Delete / Reset Database", callback_data="dbm:delete", style="danger")],
        [InlineKeyboardButton("⬅ Back", callback_data="ad:home")],
    ])


async def _db_manager_text() -> str:
    enabled = (await get_setting("db_auto_backup", "0")) == "1"
    interval = await get_setting_int("db_backup_interval", DB_BACKUP_INTERVAL_DEFAULT)
    unit = await get_setting("db_backup_unit", "seconds")
    last = await get_setting("db_backup_last", "Never")
    seconds = interval * {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400}.get(unit, 1)
    next_text = "Enabled" if enabled else "Disabled"
    if enabled and last != "Never":
        try:
            next_text = (datetime.fromisoformat(last) + timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M:%S UTC")
        except ValueError:
            pass
    return ("<b>🗄 Database Manager</b>\n\n"
            f"<b>Automatic backup:</b> {'ON' if enabled else 'OFF'}\n"
            f"<b>Interval:</b> {interval} {unit}\n"
            f"<b>Last backup:</b> {html.escape(last)}\n"
            f"<b>Next backup:</b> {html.escape(next_text)}\n\n"
            "<i>Exports: native SQLite, JSON (MongoDB-compatible collection documents), CSV archive, and SQL dump.\n"
            "Imports support SQLite, JSON, CSV and SQL dump files.</i>")


async def _schedule_db_backup(app: Application) -> None:
    # Auto-backup runs only on the MAIN bot (shared DB — one backup is enough).
    if not team_clone_features_enabled():
        return
    jq = app.job_queue
    if not jq:
        log.warning("JobQueue unavailable; automatic database backups cannot be scheduled")
        return
    for job in jq.get_jobs_by_name(DB_BACKUP_JOB_NAME):
        job.schedule_removal()
    if (await get_setting("db_auto_backup", "0")) != "1":
        return
    value = await get_setting_int("db_backup_interval", DB_BACKUP_INTERVAL_DEFAULT)
    unit = await get_setting("db_backup_unit", "seconds")
    interval = value * {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400}.get(unit, 1)
    jq.run_repeating(job_auto_database_backup, interval=max(10, interval), first=max(10, interval), name=DB_BACKUP_JOB_NAME)


async def _create_database_backup() -> Path:
    if _sqlite_db is None or _sqlite_db.connection is None:
        raise RuntimeError("Database is not initialized")
    DB_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    target = DB_BACKUP_DIR / f"shownxstore_backup_{stamp}.db"
    async with _sqlite_db.lock:
        destination = sqlite3.connect(str(target))
        try:
            _sqlite_db.connection.backup(destination)
            destination.commit()
        finally:
            destination.close()
    return target


async def job_auto_database_backup(context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        path = await _create_database_backup()
        await set_setting("db_backup_last", datetime.utcnow().isoformat(timespec="seconds"))
        log.info("Automatic database backup created: %s", path)
        # Send the backup to the owner so it survives ephemeral hosting disks.
        await context.bot.send_document(chat_id=OWNER_ID, document=path.open("rb"),
                                        filename=path.name, caption="🗄 Automatic database backup")
    except Exception:
        log.exception("Automatic database backup failed")
        try:
            await context.bot.send_message(OWNER_ID, "⚠️ Automatic database backup failed. Check the bot logs.")
        except Exception:
            pass


async def cb_db_manager(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Database Manager + auto-backup: MAIN bot only
    if not await require_team_clone_features(update):
        return
    q = update.callback_query
    if not await require_owner(update):
        return
    await q.answer()
    await q.edit_message_text(await _db_manager_text(), parse_mode=ParseMode.HTML,
                              reply_markup=_db_manager_keyboard((await get_setting("db_auto_backup", "0")) == "1"))


async def cb_db_backup_now(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await require_owner(update): return
    await q.answer("Creating backup…")
    try:
        path = await _create_database_backup()
        await set_setting("db_backup_last", datetime.utcnow().isoformat(timespec="seconds"))
        await q.message.reply_document(document=path.open("rb"), filename=path.name, caption="✅ Manual database backup")
        await q.edit_message_text(await _db_manager_text(), parse_mode=ParseMode.HTML,
                                  reply_markup=_db_manager_keyboard((await get_setting("db_auto_backup", "0")) == "1"))
    except Exception as exc:
        log.exception("Manual database backup failed")
        await q.message.reply_text(f"❌ Backup failed: {html.escape(str(exc)[:300])}", parse_mode=ParseMode.HTML)


async def cb_db_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await require_owner(update): return
    enabled = (await get_setting("db_auto_backup", "0")) != "1"
    await set_setting("db_auto_backup", "1" if enabled else "0")
    await _schedule_db_backup(context.application)
    await q.answer("Automatic backups enabled" if enabled else "Automatic backups disabled")
    await q.edit_message_text(await _db_manager_text(), parse_mode=ParseMode.HTML,
                              reply_markup=_db_manager_keyboard(enabled))


async def cb_db_delete_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await require_owner(update):
        return
    await q.answer()
    await q.edit_message_text(
        "⚠️ <b>Reset Database — permanent data reset</b>\n\n"
        "This will create a safety backup, then replace the active database with a fresh one. "
        "Users, wallets, purchases, files, admins, settings, referrals, payments and logs in the old database "
        "will no longer be active. The owner account will be seeded again on startup.\n\n"
        "The backup remains in the <code>backups</code> folder and can be restored using Import Database.\n\n"
        "Are you absolutely sure?",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🗑 YES — BACKUP & RESET", callback_data="dbm:delete:confirm", style="danger")],
            [InlineKeyboardButton("❌ Cancel", callback_data="dbm:delete:cancel", style="primary")],
        ]),
    )


async def cb_db_delete_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await require_owner(update):
        return
    await q.answer("Reset cancelled")
    await q.edit_message_text(
        await _db_manager_text(), parse_mode=ParseMode.HTML,
        reply_markup=_db_manager_keyboard((await get_setting("db_auto_backup", "0")) == "1"),
    )


async def cb_db_delete_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global _sqlite_db
    q = update.callback_query
    if not await require_owner(update):
        return
    await q.answer("Creating safety backup…")
    backup_path = None
    db_path = Path(_sqlite_db.path) if _sqlite_db is not None else Path(__file__).resolve().parent / SQLITE_DB_PATH
    try:
        # Never destroy the active database unless a verified backup exists.
        backup_path = await _create_database_backup()
        if not backup_path.exists() or backup_path.stat().st_size == 0:
            raise RuntimeError("Safety backup could not be verified; database was not reset")
        await close_db_pool()
        _sqlite_db = None
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(db_path) + suffix)
            if candidate.exists():
                candidate.unlink()
        _settings_cache.clear()
        await init_db()
        await init_db_pool()
        await _schedule_db_backup(context.application)
        await q.edit_message_text(
            "✅ <b>Database reset complete.</b>\n\n"
            "A fresh database has been created and the owner account has been initialized. "
            "All previous records are inactive in the new database.\n\n"
            f"🛟 Safety backup: <code>{html.escape(backup_path.name)}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📤 Download Safety Backup", callback_data="dbm:backup")],
                [InlineKeyboardButton("🗄 Database Manager", callback_data="ad:dbmanager")],
                [InlineKeyboardButton("⬅ Admin Home", callback_data="ad:home")],
            ]),
        )
        log.warning("Owner %s reset the database; safety backup: %s", OWNER_ID, backup_path)
        try:
            with backup_path.open("rb") as backup_file:
                await q.message.reply_document(
                    document=backup_file, filename=backup_path.name,
                    caption="🛟 Safety backup created before database reset. Keep this file safe.",
                )
        except Exception:
            log.exception("Could not send database reset safety backup to owner")
    except Exception as exc:
        log.exception("Database reset failed")
        await q.message.reply_text(
            "❌ Database reset failed. The active database was not intentionally cleared.\n"
            f"Reason: {html.escape(str(exc)[:300])}", parse_mode=ParseMode.HTML,
        )


async def cb_db_interval_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await require_owner(update): return
    await q.answer()
    context.user_data["db_wait_interval"] = True
    await q.message.reply_text("Send the backup interval as a number and unit, e.g. 30 seconds, 5 minutes, 2 hours, or 1 day. Minimum interval is 10 seconds. Send /cancel to stop.")


async def db_interval_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.user_data.get("db_wait_interval"):
        return
    if not await is_admin(update.effective_user.id) or update.effective_user.id != OWNER_ID:
        return
    raw = (update.message.text or "").strip().lower()
    m = re.fullmatch(r"(\d+)\s*(s|sec|secs|second|seconds|m|min|mins|minute|minutes|h|hr|hrs|hour|hours|d|day|days)", raw)
    if not m:
        await update.message.reply_text("Invalid format. Example: 30 seconds, 5 minutes, 2 hours, 1 day.")
        return
    amount = int(m.group(1)); token = m.group(2)
    unit = "seconds" if token in {"s", "sec", "secs", "second", "seconds"} else "minutes" if token in {"m", "min", "mins", "minute", "minutes"} else "hours" if token in {"h", "hr", "hrs", "hour", "hours"} else "days"
    seconds = amount * {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400}[unit]
    if amount < 1 or seconds < 10 or seconds > 31536000:
        await update.message.reply_text("Choose an interval from 10 seconds up to 365 days.")
        return
    context.user_data.pop("db_wait_interval", None)
    await set_setting("db_backup_interval", str(amount)); await set_setting("db_backup_unit", unit)
    await _schedule_db_backup(context.application)
    await update.message.reply_text("✅ Backup interval updated.\n\n" + await _db_manager_text(), parse_mode=ParseMode.HTML,
                                    reply_markup=_db_manager_keyboard((await get_setting("db_auto_backup", "0")) == "1"))


async def _db_export_collections() -> dict[str, list[dict]]:
    names = await _sqlite_db.list_collection_names()
    result = {}
    for name in names:
        result[name] = await _sqlite_db[name].find({}).to_list(length=None)
    return result


async def cb_db_export(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await require_owner(update): return
    await q.answer("Preparing export…")
    kind = q.data.rsplit(":", 1)[-1]
    DB_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    path = DB_BACKUP_DIR / f"shownxstore_export_{stamp}.{kind if kind != 'sqlite' else 'db'}"
    try:
        if kind == "sqlite":
            path = await _create_database_backup()
        elif kind == "json":
            payload = {"format": "shownxstore-mongodb-compatible", "version": 1,
                       "exported_at": datetime.utcnow().isoformat(), "collections": await _db_export_collections()}
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        elif kind == "sql":
            async with _sqlite_db.lock:
                path.write_text("\n".join(_sqlite_db.connection.iterdump()), encoding="utf-8")
        elif kind == "csv":
            payload = await _db_export_collections()
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, docs in payload.items():
                    if not docs: continue
                    import io
                    stream = io.StringIO()
                    fields = sorted({key for doc in docs for key in doc})
                    writer = csv.DictWriter(stream, fieldnames=fields)
                    writer.writeheader()
                    for doc in docs: writer.writerow({k: json.dumps(v, ensure_ascii=False, default=str) if isinstance(v, (dict, list)) else v for k, v in doc.items()})
                    archive.writestr(f"{name}.csv", stream.getvalue())
            path = path.with_suffix(".zip")
        else:
            raise ValueError("Unsupported export format")
        await q.message.reply_document(document=path.open("rb"), filename=path.name, caption=f"✅ Database export ({kind.upper()})")
    except Exception as exc:
        log.exception("Database export failed")
        await q.message.reply_text(f"❌ Export failed: {html.escape(str(exc)[:300])}", parse_mode=ParseMode.HTML)


def _parse_csv_value(value):
    if value == "": return ""
    try: return json.loads(value)
    except (ValueError, TypeError): return value


def _read_import_file(path: Path) -> dict[str, list[dict]]:
    suffix = path.suffix.lower()
    if suffix in {".db", ".sqlite", ".sqlite3"}:
        source = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            tables = source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
            data = {}
            for (name,) in tables:
                cols = [r[1] for r in source.execute(f'PRAGMA table_info("{name}")')]
                if "document" not in cols: continue
                docs = []
                for (raw,) in source.execute(f'SELECT document FROM "{name}"'):
                    doc = json.loads(raw)
                    if isinstance(doc, dict): docs.append(doc)
                data[name] = docs
            if not data: raise ValueError("No compatible document collections found in SQLite file")
            return data
        finally: source.close()
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and isinstance(payload.get("collections"), dict):
            data = payload["collections"]
        elif isinstance(payload, dict) and isinstance(payload.get("documents"), list):
            data = {str(payload.get("collection") or path.stem): payload["documents"]}
        elif isinstance(payload, list):
            data = {path.stem: payload}
        elif isinstance(payload, dict):
            data = {path.stem: [payload]}
        else: raise ValueError("JSON must contain a collection map or a list of documents")
        return {str(k): [dict(x) for x in v if isinstance(x, dict)] for k, v in data.items() if isinstance(v, list)}
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return {path.stem: [{k: _parse_csv_value(v) for k, v in row.items()} for row in csv.DictReader(f)]}
    if suffix == ".zip":
        data = {}
        with zipfile.ZipFile(path, "r") as archive:
            for member in archive.infolist():
                if member.is_dir() or Path(member.filename).suffix.lower() != ".csv":
                    continue
                if Path(member.filename).name != member.filename:
                    raise ValueError("Unsafe path in CSV archive")
                import io
                with archive.open(member) as raw:
                    text_stream = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                    data[Path(member.filename).stem] = [
                        {k: _parse_csv_value(v) for k, v in row.items()}
                        for row in csv.DictReader(text_stream)
                    ]
        if not data:
            raise ValueError("ZIP archive contains no CSV collection exports")
        return data
    if suffix == ".sql":
        temp = sqlite3.connect(":memory:")
        try:
            temp.executescript(path.read_text(encoding="utf-8"))
            data = {}
            for (name,) in temp.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                cols = [r[1] for r in temp.execute(f'PRAGMA table_info("{name}")')]
                if "document" not in cols: continue
                docs = [json.loads(row[0]) for row in temp.execute(f'SELECT document FROM "{name}"')]
                data[name] = [d for d in docs if isinstance(d, dict)]
            if not data: raise ValueError("SQL dump does not contain compatible document collections")
            return data
        finally: temp.close()
    raise ValueError("Supported imports: .db, .sqlite, .sqlite3, .json, .csv, .zip and .sql")


async def cb_db_import_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await require_owner(update): return
    await q.answer()
    context.user_data.pop("wait_user_db_import", None)
    await q.edit_message_text("<b>📥 Import Database</b>\n\nChoose how imported records should be applied. A safety backup is created before import.",
        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Merge", callback_data="dbm:importmode:merge"),
             InlineKeyboardButton("♻ Replace", callback_data="dbm:importmode:replace")],
            [InlineKeyboardButton("⬅ Back", callback_data="ad:dbmanager")]]))


async def cb_db_import_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await require_owner(update): return
    mode = q.data.rsplit(":", 1)[-1]
    context.user_data["db_import_mode"] = mode
    context.user_data["db_wait_import_file"] = True
    await q.answer()
    await q.message.reply_text(f"Selected {mode.upper()}. Now upload one supported database file: .db, .sqlite, .sqlite3, .json, .csv, .zip or .sql (max 40 MB). Send /cancel to stop.")


async def db_import_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.user_data.get("db_wait_import_file"):
        return
    if not update.effective_user or update.effective_user.id != OWNER_ID:
        return
    doc = update.message.document
    suffix = Path(doc.file_name or "").suffix.lower()
    if suffix not in DB_IMPORTABLE_SUFFIXES:
        await update.message.reply_text("Unsupported file. Upload .db, .sqlite, .sqlite3, .json, .csv, .zip or .sql.")
        return
    if doc.file_size and doc.file_size > DB_IMPORT_MAX_BYTES:
        await update.message.reply_text("File is larger than the 40 MB import limit.")
        return
    mode = context.user_data.get("db_import_mode", "merge")
    temp_path = DB_BACKUP_DIR / f"incoming_{secrets.token_hex(6)}{suffix}"
    DB_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    safety = None
    try:
        tg_file = await doc.get_file()
        await tg_file.download_to_drive(custom_path=str(temp_path))
        collections = _read_import_file(temp_path)
        if not collections:
            raise ValueError("No importable documents found")
        # Always take a consistent rollback copy before any destructive operation.
        safety = await _create_database_backup()
        if mode == "replace":
            for name in await _sqlite_db.list_collection_names():
                await _sqlite_db[name].delete_many({})
        inserted = 0
        identity_fields = {
            "settings": ("key",), "users": ("user_id",), "admins": ("user_id",),
            "wallet": ("user_id",), "premium": ("user_id",), "files": ("file_pk",),
            "redeems": ("code",), "redeem_uses": ("code", "user_id"),
            "purchases": ("user_id", "file_pk"), "referrals": ("new_user_id",),
        }
        for name, docs in collections.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                raise ValueError(f"Invalid collection name: {name}")
            for raw in docs:
                item = dict(raw)
                existing = None
                if mode == "merge":
                    if item.get("_id") is not None:
                        existing = await _sqlite_db[name].find_one({"_id": item["_id"]})
                    if existing is None:
                        keys = identity_fields.get(name, ())
                        identity = {key: item[key] for key in keys if key in item and item[key] is not None}
                        if len(identity) == len(keys) and identity:
                            existing = await _sqlite_db[name].find_one(identity)
                if existing:
                    await _sqlite_db[name].update_one({"_id": existing.get("_id")}, {"$set": item})
                else:
                    if mode == "merge" and item.get("_id") is not None and await _sqlite_db[name].find_one({"_id": item["_id"]}):
                        item.pop("_id", None)
                    await _sqlite_db[name].insert_one(item)
                inserted += 1
        # Repair stable file IDs after data restore.
        await _repair_file_ids()
        async with _settings_cache_lock: _settings_cache.clear()
        await update.message.reply_text(f"✅ Import completed ({mode.upper()}).\nCollections: {len(collections)}\nRecords imported: {inserted}\nSafety backup: {safety.name}")
    except Exception as exc:
        log.exception("Database import failed")
        if safety is not None:
            try:
                source = sqlite3.connect(str(safety))
                try:
                    async with _sqlite_db.lock:
                        source.backup(_sqlite_db.connection)
                finally:
                    source.close()
                async with _settings_cache_lock:
                    _settings_cache.clear()
                log.warning("Restored database from pre-import safety backup %s", safety)
            except Exception:
                log.exception("Automatic rollback from safety backup failed")
        await update.message.reply_text(f"❌ Import failed: {str(exc)[:500]}\nA pre-import safety backup was created" + (" and rollback was attempted." if safety else "."))
    finally:
        context.user_data.pop("db_wait_import_file", None)
        context.user_data.pop("db_import_mode", None)
        try: temp_path.unlink(missing_ok=True)
        except Exception: pass


# ============================================================
# USER DATABASE IMPORT — isolated, merge-only, all supported formats
# ============================================================
USER_DB_IMPORT_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".json", ".csv", ".sql", ".zip"}
USER_DB_IMPORT_MAX_BYTES = 40 * 1024 * 1024
_USER_ID_ALIASES = ("user_id", "telegram_id", "telegram_user_id", "tg_id", "userid", "id")
_USER_FIELD_ALIASES = {
    "username": ("username", "user_name", "handle"),
    "first_name": ("first_name", "firstname", "name"),
    "last_name": ("last_name", "lastname"),
    "join_date": ("join_date", "joined_at", "created_at", "registered_at"),
    "referred_by": ("referred_by", "referrer_id", "referral_id"),
    "last_seen": ("last_seen", "last_active", "updated_at"),
    "is_banned": ("is_banned", "banned", "blocked"),
    "language_code": ("language_code", "language", "lang"),
}


async def _require_user_db_import_owner(update: Update) -> bool:
    """Only the main owner or the owner of this specific clone may import users."""
    user = update.effective_user
    allowed = bool(user and (user.id == OWNER_ID or await is_clone_instance_owner(user.id)))
    if not allowed:
        q = update.callback_query
        if q:
            await q.answer("Only the bot owner can import user records.", show_alert=True)
        elif update.effective_message:
            await update.effective_message.reply_text("Only the bot owner can import user records.")
    return allowed


def _rows_from_sqlite_users(path: Path) -> list[dict]:
    """Read a conventional SQLite users table, or the bot's document collections."""
    source = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row
    try:
        names = [r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for table in names:
            if table.lower() not in {"users", "user", "user_data", "telegram_users"}:
                continue
            cols = [r[1] for r in source.execute(f'PRAGMA table_info("{table}")')]
            if "document" in cols:
                rows = []
                for row in source.execute(f'SELECT document FROM "{table}"'):
                    try:
                        obj = json.loads(row[0])
                        if isinstance(obj, dict): rows.append(obj)
                    except (ValueError, TypeError):
                        continue
                return rows
            return [dict(row) for row in source.execute(f'SELECT * FROM "{table}"')]
        raise ValueError("SQLite file has no users/user/user_data table")
    finally:
        source.close()


def _rows_from_sql_users(path: Path) -> list[dict]:
    """Parse SQL dump in memory and extract only user records."""
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    try:
        source.executescript(path.read_text(encoding="utf-8"))
        names = [r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for table in names:
            if table.lower() in {"users", "user", "user_data", "telegram_users"}:
                cols = [r[1] for r in source.execute(f'PRAGMA table_info("{table}")')]
                if "document" in cols:
                    out=[]
                    for row in source.execute(f'SELECT document FROM "{table}"'):
                        try:
                            obj=json.loads(row[0])
                            if isinstance(obj, dict): out.append(obj)
                        except (ValueError, TypeError): pass
                    return out
                return [dict(row) for row in source.execute(f'SELECT * FROM "{table}"')]
        # Also accept this bot's exported SQL collection format.
        for table in names:
            cols = [r[1] for r in source.execute(f'PRAGMA table_info("{table}")')]
            if "document" in cols:
                out=[]
                for row in source.execute(f'SELECT document FROM "{table}"'):
                    try:
                        obj=json.loads(row[0])
                        if isinstance(obj, dict) and any(k in obj for k in _USER_ID_ALIASES): out.append(obj)
                    except (ValueError, TypeError): pass
                if out: return out
        raise ValueError("SQL dump contains no recognizable user records")
    finally:
        source.close()


def _read_user_import_rows(path: Path) -> list[dict]:
    """Read user rows from SQLite/JSON/CSV/SQL/ZIP without importing other collections."""
    suffix = path.suffix.lower()
    if suffix in {".db", ".sqlite", ".sqlite3"}:
        try:
            collections = _read_import_file(path)
            for name in ("users", "user", "user_data", "telegram_users"):
                if name in collections:
                    return [dict(x) for x in collections[name] if isinstance(x, dict)]
        except Exception:
            pass
        return _rows_from_sqlite_users(path)
    if suffix == ".sql":
        try:
            collections = _read_import_file(path)
            for name in ("users", "user", "user_data", "telegram_users"):
                if name in collections:
                    return [dict(x) for x in collections[name] if isinstance(x, dict)]
        except Exception:
            pass
        return _rows_from_sql_users(path)
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and isinstance(payload.get("collections"), dict):
            for name in ("users", "user", "user_data", "telegram_users"):
                rows = payload["collections"].get(name)
                if isinstance(rows, list): return [dict(x) for x in rows if isinstance(x, dict)]
            raise ValueError("JSON collections must include a users collection")
        if isinstance(payload, dict) and isinstance(payload.get("users"), list):
            return [dict(x) for x in payload["users"] if isinstance(x, dict)]
        if isinstance(payload, dict) and isinstance(payload.get("documents"), list):
            return [dict(x) for x in payload["documents"] if isinstance(x, dict)]
        if isinstance(payload, list): return [dict(x) for x in payload if isinstance(x, dict)]
        if isinstance(payload, dict): return [payload]
        raise ValueError("JSON must contain a list of users or a users/documents collection")
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return [{k: _parse_csv_value(v) for k, v in row.items()} for row in csv.DictReader(f)]
    if suffix == ".zip":
        rows=[]
        with zipfile.ZipFile(path, "r") as archive:
            for member in archive.infolist():
                if member.is_dir() or Path(member.filename).suffix.lower() != ".csv": continue
                if Path(member.filename).name != member.filename:
                    raise ValueError("Unsafe path in ZIP archive")
                if Path(member.filename).stem.lower() not in {"users", "user", "user_data", "telegram_users"}:
                    continue
                with archive.open(member) as raw:
                    stream=io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                    rows.extend({k: _parse_csv_value(v) for k, v in row.items()} for row in csv.DictReader(stream))
        if not rows: raise ValueError("ZIP must contain users.csv (or user_data.csv)")
        return rows
    raise ValueError("Supported formats: .db, .sqlite, .sqlite3, .json, .csv, .sql, .zip")


def _normalize_imported_user(raw: dict) -> dict | None:
    source = {str(k).strip().lower(): v for k, v in raw.items()}
    uid = next((source[k] for k in _USER_ID_ALIASES if source.get(k) not in (None, "")), None)
    try:
        uid = int(uid)
        if uid <= 0: return None
    except (TypeError, ValueError):
        return None
    out = {"user_id": uid}
    for target, aliases in _USER_FIELD_ALIASES.items():
        value = next((source[k] for k in aliases if k in source and source[k] not in (None, "")), None)
        if value is None: continue
        if target == "is_banned":
            if isinstance(value, str): value = value.strip().lower() in {"1", "true", "yes", "y", "banned"}
            else: value = bool(value)
            value = int(value)
        elif target == "referred_by":
            try: value = int(value) if value not in (None, "") else None
            except (TypeError, ValueError): value = None
        else:
            value = str(value)
        out[target] = value
    out.setdefault("join_date", datetime.utcnow().isoformat(timespec="seconds"))
    out.setdefault("last_seen", out["join_date"])
    out.setdefault("username", "")
    out.setdefault("first_name", "")
    out.setdefault("is_banned", 0)
    return out


async def cb_user_db_import_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not await _require_user_db_import_owner(update): return
    await q.answer()
    # Avoid overlapping the full-database import flow with this user-only importer.
    context.user_data.pop("db_wait_import_file", None)
    context.user_data.pop("db_import_mode", None)
    context.user_data["wait_user_db_import"] = True
    await q.message.reply_text(
        "📥 Import User Database\n\n"
        "Upload a user database file: SQLite (.db/.sqlite/.sqlite3), JSON, CSV, SQL dump, or ZIP containing users.csv.\n"
        "Only user records are imported into THIS bot's own database; other settings/files/wallet tables are ignored.\n"
        "Import is merge-only (existing local users are preserved), max 40 MB. Send /cancel to stop."
    )


async def user_db_import_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.user_data.get("wait_user_db_import"):
        return
    if not await _require_user_db_import_owner(update):
        context.user_data.pop("wait_user_db_import", None)
        return
    doc = update.message.document if update.message else None
    if not doc: return
    suffix = Path(doc.file_name or "").suffix.lower()
    if suffix not in USER_DB_IMPORT_SUFFIXES:
        await update.message.reply_text("Unsupported file. Use .db, .sqlite, .sqlite3, .json, .csv, .sql or .zip.")
        return
    if doc.file_size and doc.file_size > USER_DB_IMPORT_MAX_BYTES:
        await update.message.reply_text("File is larger than the 40 MB import limit.")
        return
    temp_path = DB_BACKUP_DIR / f"incoming_users_{secrets.token_hex(6)}{suffix}"
    DB_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    safety = None
    try:
        tg_file = await doc.get_file()
        await tg_file.download_to_drive(custom_path=str(temp_path))
        raw_rows = _read_user_import_rows(temp_path)
        normalized = [_normalize_imported_user(row) for row in raw_rows if isinstance(row, dict)]
        normalized = [row for row in normalized if row is not None]
        if not normalized:
            raise ValueError("No valid user IDs found. Expected user_id, telegram_id, tg_id or id columns.")
        # Back up THIS process's database; no main/other clone DB is opened.
        safety = await _create_database_backup()
        inserted = updated = skipped = 0
        for item in normalized:
            uid = item["user_id"]
            existing = await _sqlite_db.users.find_one({"user_id": uid})
            if existing:
                # Merge only imported, non-empty fields; preserve local fields not present in the file.
                updates = {k: v for k, v in item.items() if k != "user_id" and v not in (None, "")}
                if updates:
                    await _sqlite_db.users.update_one({"user_id": uid}, {"$set": updates})
                updated += 1
            else:
                await _sqlite_db.users.insert_one(item)
                inserted += 1
        await update.message.reply_text(
            f"✅ User import completed.\nNew users: {inserted}\nUpdated existing users: {updated}\n"
            f"Invalid rows skipped: {max(0, len(raw_rows) - len(normalized))}\n"
            f"Safety backup: {safety.name if safety else 'unavailable'}\n\n"
            "Only this bot's users collection was changed; other clones and the main bot were not imported into."
        )
    except Exception as exc:
        log.exception("User database import failed")
        await update.message.reply_text(f"❌ User import failed: {html.escape(str(exc)[:400])}")
    finally:
        context.user_data.pop("wait_user_db_import", None)
        try: temp_path.unlink(missing_ok=True)
        except Exception: pass


def back_button(cb: str = "ad:home") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back", callback_data=cb, style="primary")]])



_force_channels_cache: dict = {"data": None, "ts": 0.0}
_FORCE_CHANNELS_CACHE_TTL = 300  # 5 min — avoids a DB hit on every message


async def list_force_channels():
    now = time.monotonic()
    if (
        _force_channels_cache["data"] is not None
        and (now - _force_channels_cache["ts"]) < _FORCE_CHANNELS_CACHE_TTL
    ):
        return _force_channels_cache["data"]
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM force_channels ORDER BY id")
        rows = await cur.fetchall()
    _force_channels_cache["data"] = rows
    _force_channels_cache["ts"] = now
    return rows


def _invalidate_force_channels_cache() -> None:
    _force_channels_cache["data"] = None
    _force_channels_cache["ts"] = 0.0


async def record_force_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Remember a user's pending private-channel join request.

    Telegram does not expose a get-pending-join-requests API to bots. The
    ChatJoinRequest update is therefore the reliable way to know that the
    user is currently in the channel's request list. The request is kept
    until membership is confirmed, or until it expires after seven days.
    """
    request = update.chat_join_request
    if not request:
        return
    chat_id = request.chat.id
    user_id = request.from_user.id
    requested_at = (request.date or datetime.utcnow()).isoformat()

    async with db_conn() as db:
        cur = await db.execute(
            "SELECT 1 FROM force_join_requests WHERE chat_id=? AND user_id=?",
            (chat_id, user_id),
        )
        if await cur.fetchone():
            await db.execute(
                "UPDATE force_join_requests SET requested_at=?, status='pending' "
                "WHERE chat_id=? AND user_id=?",
                (requested_at, chat_id, user_id),
            )
        else:
            await db.execute(
                "INSERT INTO force_join_requests (chat_id, user_id, requested_at, status) "
                "VALUES (?, ?, ?, 'pending')",
                (chat_id, user_id, requested_at),
            )
        await db.commit()


async def has_pending_force_join_request(chat_id: int, user_id: int) -> bool:
    """Return whether this user recently sent a join request for this chat."""
    async with db_conn() as db:
        cur = await db.execute(
            "SELECT requested_at, status FROM force_join_requests "
            "WHERE chat_id=? AND user_id=?",
            (chat_id, user_id),
        )
        row = await cur.fetchone()
    if not row or row["status"] != "pending":
        return False
    try:
        requested_at = datetime.fromisoformat(row["requested_at"])
        # Telegram may provide a timezone-aware datetime while legacy
        # records were stored with naive UTC timestamps.
        if requested_at.tzinfo is not None:
            requested_at = requested_at.replace(tzinfo=None)
        if datetime.utcnow() - requested_at > timedelta(days=7):
            async with db_conn() as db:
                await db.execute(
                    "DELETE FROM force_join_requests WHERE chat_id=? AND user_id=?",
                    (chat_id, user_id),
                )
                await db.commit()
            return False
    except (TypeError, ValueError):
        return False
    return True


async def check_force_join(bot, user_id: int, *, bypass_cache: bool = False) -> list[dict]:
    """Returns list of channels the user has NOT joined.

    Each channel check is a real Telegram API call (get_chat_member), which
    typically costs 200-500ms. Checking channels one at a time in a loop
    made this function (and therefore every single message, since guard_user
    calls it) scale linearly with the number of force-join channels — 4
    channels meant 800ms-2s added to every message before the bot even
    started working on the actual request. Running the checks concurrently
    means the total cost is roughly the slowest single check, not the sum
    of all of them.

    A single result cache (matching o.py's _channel_check_cache) stores
    BOTH outcomes — joined and not-joined — for _FORCE_JOIN_CACHE_TTL, so
    every message reuses the last check instead of re-hitting Telegram.
    bypass_cache=True (used by the explicit ✅ Verify button) clears the
    user's entry first so a join made seconds ago isn't reported stale.
    """
    if (await get_setting("force_join", "1")) != "1":
        return []

    if bypass_cache:
        _force_join_pass_cache.pop(user_id, None)

    now = time.monotonic()
    cached = _force_join_pass_cache.get(user_id)
    if cached is not None and (now - cached[1]) < _FORCE_JOIN_CACHE_TTL:
        return cached[0]

    channels = await list_force_channels()
    if not channels:
        return []

    async def _check_one(ch):
        try:
            member = await bot.get_chat_member(chat_id=ch["chat_id"], user_id=user_id)
            joined = member.status not in ("left", "kicked")
            if not joined:
                # A pending request is intentionally enough to pass. Do not
                # approve it here: the channel owner may want to review it,
                # while the user should still be verified by this bot.
                joined = await has_pending_force_join_request(ch["chat_id"], user_id)
        except TelegramError:
            joined = False
        return ch, joined

    results = await asyncio.gather(*(_check_one(ch) for ch in channels))
    missing = [dict(ch) for ch, joined in results if not joined]
    _force_join_pass_cache[user_id] = (missing, now)
    return missing


async def _ensure_private_force_invite_link(bot, channel: dict) -> str | None:
    """Create a join-request link for a private force-join chat if needed."""
    existing = channel.get("invite_link")
    if existing:
        return existing
    if channel.get("username") and str(channel["username"]).startswith("@"):
        return None
    try:
        invite = await bot.create_chat_invite_link(
            chat_id=channel["chat_id"],
            name="Bot force join",
            creates_join_request=True,
        )
        invite_link = invite.invite_link
        channel["invite_link"] = invite_link
        async with db_conn() as db:
            await db.execute(
                "UPDATE force_channels SET invite_link=? WHERE id=?",
                (invite_link, channel["id"]),
            )
            await db.commit()
        return invite_link
    except TelegramError as e:
        log.warning(
            "Could not create private force-join invite for chat %s: %s",
            channel.get("chat_id"), e,
        )
        return None


async def send_force_join_prompt(update: Update, missing: list[dict], bot) -> None:
    buttons = []
    for ch in missing:
        url = await _ensure_private_force_invite_link(bot, ch)
        if not url and ch.get("invite_link"):
            url = ch["invite_link"]
        elif ch.get("username") and str(ch["username"]).startswith("@"):
            url = f"https://t.me/{ch['username'].lstrip('@')}"
        if not url:
            continue
        buttons.append([InlineKeyboardButton(f"📢 {ch['title']}", url=url, style="primary")])
    buttons.append([InlineKeyboardButton("✅ Verify", callback_data="verify_join", style="primary")])
    text = (
        "🔒 <b>Access Restricted</b>\n\n"
        "To use this bot, please join all required channels below, "
        "then tap <b>✅ Verify</b>.\n\n"
        "For private channels, sending a join request is enough — the bot "
        "does not approve or cancel your request. If a private button is "
        "missing, the bot needs admin permission to create its invite link."
    )
    if update.callback_query:
        await update.callback_query.message.reply_text(
            text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML
        )
    else:
        await update.effective_message.reply_text(
            text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML
        )



(UP_FILE, UP_NAME, UP_DESC, UP_PRICE, UP_CURRENCY, UP_PREVIEW) = range(6)
(BC_PKG, BC_STARS, BC_SCREENSHOT) = range(10, 13)
(RD_CODE,) = range(20, 21)
(FC_ADD,) = range(30, 31)
(UM_SEARCH, UM_AMOUNT) = range(40, 42)
(RM_CODE, RM_COINS, RM_PREMIUM, RM_LIMIT, RM_EXPIRY, RM_DELETE) = range(50, 56)
(BR_CONTENT, BR_CONFIRM) = range(60, 62)
(ST_VALUE,) = range(70, 71)
(EF_FIELD,) = range(80, 81)
(WB_IDS, WB_ACTION, WB_AMOUNT, WB_PREMIUM) = range(90, 94)
(BDT_AMOUNT, BDT_PROOF) = range(94, 96)
(GC_AMOUNT,) = range(96, 97)
(AM_ADD_USER, AM_ADD_ROLE) = range(97, 99)
(FR_TEXT,) = range(103, 104)
(MF_SEARCH,) = range(104, 105)
(USER_SEARCH,) = range(117, 118)
(BF_MEDIA,) = range(105, 106)
(WS_COLLECT,) = range(106, 107)
(WT_VALUE,) = range(125, 126)
(GM_SHOT,) = range(107, 108)
(UP_CURRENCY,) = range(108, 109)
(LG_SET_ID,) = range(109, 110)
(UP_BULK_PRICES,) = range(110, 111)
(CH_PICK, CH_ACTION, CH_POST_CONTENT, CH_DELETE_ID, CH_EDIT_ID, CH_EDIT_TEXT) = range(111, 117)
(TM_TOKEN, TM_OWNER, TM_LABEL) = range(117, 120)
(TM_BROADCAST,) = range(120, 121)
(CL_TOKEN, CL_OWNER, CL_LABEL) = range(121, 124)
(TM_BACKUP_CHAT,) = range(124, 125)
(TM_RETOKEN,) = range(125, 126)

ADMIN_ONLY_MSG = "🚫 This action is for admins only."
OWNER_ONLY_MSG = "🚫 This is restricted to the Owner only. Senior/Junior admins don't have access to this section."
ADMIN_MAX_REDEEM_COINS = 300
ADMIN_MIN_REDEEM_COINS = 20
ADMIN_DAILY_REDEEM_LIMIT = 2


async def require_admin(update: Update) -> bool:
    """Gate for the Admin Panel and all admin callbacks.

    FINAL SECURITY RULE: the entire Admin Panel and every sensitive admin
    action is OWNER_ID only. Senior/Junior admins, clone owners, and
    moderators are rejected. Inline buttons are not a security boundary.
    """
    uid = update.effective_user.id if update.effective_user else 0
    if uid == OWNER_ID:
        return True
    msg = OWNER_ONLY_MSG
    if update.callback_query:
        try:
            await update.callback_query.answer(msg, show_alert=True)
        except TelegramError:
            pass
    elif update.effective_message:
        try:
            await update.effective_message.reply_text(msg)
        except TelegramError:
            pass
    return False


def team_clone_features_enabled() -> bool:
    """True only on the primary (main) bot deployment.

    Clone/team-instance processes must set ENABLE_TEAM_CLONE_FEATURES=0 so
    their users cannot request more clones or open Team Instances. The main
    bot leaves the default (enabled) so YOU still manage clones from here.
    """
    return bool(ENABLE_TEAM_CLONE_FEATURES)


async def require_team_clone_features(update: Update) -> bool:
    """Deny clone/team-instance UI when this process is a clone deployment."""
    if team_clone_features_enabled():
        return True
    msg = (
        "🚫 Clone / Team Instance features are disabled on this bot.\n"
        "They are only available on the main bot."
    )
    if update.callback_query:
        try:
            await update.callback_query.answer(msg, show_alert=True)
        except TelegramError:
            pass
    elif update.effective_message:
        try:
            await update.effective_message.reply_text(msg)
        except TelegramError:
            pass
    return False


async def require_owner(update: Update) -> bool:
    """Allow the main owner, or this clone's assigned owner in clone mode.

    This never grants clone-owner access to the main bot's infrastructure:
    clone processes have their own database and hide main-only controls.
    """
    user = update.effective_user
    if user and (user.id == OWNER_ID or await is_clone_instance_owner(user.id)):
        return True
    if update.callback_query:
        await update.callback_query.answer(OWNER_ONLY_MSG, show_alert=True)
    elif update.effective_message:
        await update.effective_message.reply_text(OWNER_ONLY_MSG)
    return False


def fmt_size(num: int) -> str:
    step = 1024.0
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if num < step:
            return f"{num:.1f} {unit}" if unit != "B" else f"{int(num)} {unit}"
        num /= step
    return f"{num:.1f} PB"


def fmt_date(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%d %b %Y, %H:%M")
    except Exception:
        return iso



async def _update_login_streak(bot, user_id: int) -> None:
    """Increments a user's consecutive-day login streak (resets if a day was
    missed), and grants a one-time bonus whenever a configured streak
    milestone is newly reached. Cheap no-op on repeat calls within the same
    day since guard_user runs on every interaction."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    async with db_conn() as db:
        cur = await db.execute("SELECT login_streak, last_login_date FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        if not row:
            return
        streak, last_date = row[0] or 0, row[1]
        if last_date == today:
            return

        yesterday = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
        new_streak = streak + 1 if last_date == yesterday else 1
        await db.execute(
            "UPDATE users SET login_streak=?, last_login_date=? WHERE user_id=?", (new_streak, today, user_id)
        )
        await db.commit()

    for r in _reward_steps(await get_setting_json("streak_rewards", []), "days"):
        if r["days"] == new_streak:
            await add_coins(user_id, r["reward"], "login_streak", f"{new_streak}-day login streak bonus")
            try:
                await bot.send_message(
                    user_id,
                    f"🔥 <b>{new_streak}-Day Login Streak!</b>\n\n🪙 Bonus: <b>+{r['reward']} Coins</b>\n\nKeep it going!",
                    parse_mode=ParseMode.HTML,
                )
            except TelegramError:
                pass
            break


async def guard_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Returns True if the update should proceed normally."""
    user = update.effective_user
    if user is None:
        return False

    now = time.monotonic()
    cached_auth = _guard_auth_cache.get(user.id)
    if cached_auth and now - cached_auth[0] < _GUARD_AUTH_CACHE_TTL:
        _, admin, banned = cached_auth
    else:
        # These two reads are independent, so keep them concurrent. They are
        # cached briefly because admin/ban changes do not need sub-second
        # propagation, while this removes two Atlas round trips from nearly
        # every home-menu click.
        admin, banned = await asyncio.gather(
            is_admin(user.id),
            is_banned(user.id),
        )
        _guard_auth_cache[user.id] = (now, admin, banned)

    # ensure_user previously ran (and was awaited) on every home-menu message.
    # On SQLite that meant a SELECT + UPDATE (and a daily-streak SELECT)
    # before the requested handler could even start, adding a full Atlas
    # round-trip to the user's perceived response time. None of this needs
    # to finish before the bot replies, so it's fired in the background
    # instead of awaited — the user gets an instant response and the
    # touch/streak update lands a moment later. Still gated to once a
    # minute per user so it doesn't spam SQLite.
    touched_at = _guard_touch_cache.get(user.id)
    if touched_at is None or now - touched_at >= _GUARD_TOUCH_CACHE_TTL:
        _guard_touch_cache[user.id] = now

        async def _touch_user_bg() -> None:
            try:
                await ensure_user(user.id, user.username, user.first_name)
                await _update_login_streak(context.bot, user.id)
            except Exception:
                log.exception("Background user-touch failed for %s", user.id)

        asyncio.create_task(_touch_user_bg())

    maintenance = (await get_setting("maintenance", "0")) == "1"
    if maintenance and not admin:
        await update.effective_message.reply_text(
            "🚧 <b>Bot is under maintenance.</b>\nPlease try again later.",
            parse_mode=ParseMode.HTML,
        )
        return False

    if banned:
        await update.effective_message.reply_text(
            "🚫 You have been banned from using this bot. Contact support if you think this is a mistake."
        )
        return False

    if not admin:
        missing = await check_force_join(context.bot, user.id)
        if missing:
            await send_force_join_prompt(update, missing, context.bot)
            return False

    return True



async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    args = context.args

    now = time.monotonic()
    cached_auth = _guard_auth_cache.get(user.id)
    if cached_auth and now - cached_auth[0] < _GUARD_AUTH_CACHE_TTL:
        _, admin, banned = cached_auth
        maintenance = (await get_setting("maintenance", "0")) == "1"
    else:
        maintenance_raw, admin, banned = await asyncio.gather(
            get_setting("maintenance", "0"),
            is_admin(user.id),
            is_banned(user.id),
        )
        maintenance = maintenance_raw == "1"
        _guard_auth_cache[user.id] = (now, admin, banned)

    if maintenance and not admin:
        await update.effective_message.reply_text(
            "🚧 <b>Bot is under maintenance.</b>\nPlease try again later.",
            parse_mode=ParseMode.HTML,
        )
        return

    if banned:
        await update.effective_message.reply_text("🚫 You have been banned from using this bot.")
        return

    # A single row fetch, reused for both the referral-eligibility check
    # below and maybe_process_referral(), instead of two separate SQLite
    # round trips for the same document.
    existing_row = await get_user_row(user.id)

    referred_by = None
    if args and args[0].isdigit():
        ref_id = int(args[0])
        if ref_id != user.id and existing_row is None:
            referred_by = ref_id

    is_new = await ensure_user(user.id, user.username, user.first_name, referred_by)
    if is_new:
        asyncio.create_task(log_user_activity(user.id, "🆕 <b>Started the bot for the first time</b>", user.username))
        asyncio.create_task(log_event_new_user(user, referred_by))
        _guard_touch_cache[user.id] = now

    if not admin:
        missing = await check_force_join(context.bot, user.id)
        if missing:
            await send_force_join_prompt(update, missing, context.bot)
            return

    referred_by_id = referred_by if is_new else (existing_row["referred_by"] if existing_row else None)
    if referred_by_id:
        await process_referral(context.bot, referred_by_id, user.id)

    await show_main_menu(update, context)


async def maybe_process_referral(bot, user_id: int) -> None:
    """Grants the referral reward once the referred user actually reaches the
    bot (i.e. after passing force-join, or immediately if none is required).
    Safe to call repeatedly — process_referral() is idempotent."""
    row = await get_user_row(user_id)
    if row and row["referred_by"]:
        await process_referral(bot, row["referred_by"], user_id)


async def process_referral(bot, referrer_id: int, new_user_id: int) -> None:
    async with db_conn() as db:
        cur = await db.execute("SELECT 1 FROM users WHERE user_id=?", (referrer_id,))
        if not await cur.fetchone():
            return
        cur = await db.execute("SELECT 1 FROM referrals WHERE new_user_id=?", (new_user_id,))
        if await cur.fetchone():
            return
        reward = await get_setting_int("referral_reward", 50)
        await db.execute(
            "INSERT INTO referrals (referrer_id, new_user_id, date, reward) VALUES (?, ?, ?, ?)",
            (referrer_id, new_user_id, datetime.utcnow().isoformat(), reward),
        )
        await db.commit()

    new_balance = await add_coins(referrer_id, reward, "referral", f"Referral bonus for inviting user {new_user_id}")
    asyncio.create_task(log_event_referral(referrer_id, new_user_id, reward))

    new_user_row = await get_user_row(new_user_id)
    if new_user_row and new_user_row["username"]:
        uname = f"@{new_user_row['username']}"
    elif new_user_row and new_user_row["first_name"]:
        uname = new_user_row["first_name"]
    else:
        uname = f"User {new_user_id}"

    try:
        await bot.send_message(
            referrer_id,
            "🎉 <b>New Referral Alert!</b> 🎉\n\n"
            f"👤 <b>User:</b> {html.escape(uname)}\n"
            f"🪙 <b>You earned:</b> +{reward} coins\n"
            f"💰 <b>Your new balance:</b> {new_balance} coins",
            parse_mode=ParseMode.HTML,
        )
    except TelegramError:
        pass

    await _check_referral_milestone(bot, referrer_id)


async def _check_referral_milestone(bot, referrer_id: int) -> None:
    """Grants a one-time bonus the first time a referrer's total count crosses
    a configured milestone (e.g. 5, 10, 25, 50 referrals)."""
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (referrer_id,))
        total = (await cur.fetchone())[0]
        cur = await db.execute("SELECT referral_milestone_reached FROM users WHERE user_id=?", (referrer_id,))
        row = await cur.fetchone()
        already_reached = row[0] if row and row[0] else 0

    milestones = _reward_steps(await get_setting_json("referral_milestones", []), "count")
    already_reached = int(already_reached or 0)
    for m in milestones:
        if total >= m["count"] > already_reached:
            await add_coins(referrer_id, m["reward"], "referral_milestone", f"Referral milestone: {m['count']} referrals")
            async with db_conn() as db:
                await db.execute("UPDATE users SET referral_milestone_reached=? WHERE user_id=?", (m["count"], referrer_id))
                await db.commit()
            try:
                await bot.send_message(
                    referrer_id,
                    f"🏆 <b>Referral Milestone Reached!</b>\n\n"
                    f"🚀 You've referred <b>{m['count']}</b> people!\n"
                    f"🪙 Bonus: <b>+{m['reward']} Coins</b>",
                    parse_mode=ParseMode.HTML,
                )
            except TelegramError:
                pass
            break


WELCOME_LINE = '<tg-emoji emoji-id="6120775833608001118">➖</tg-emoji>' * 12
WELCOME_SECTION_LINE = '<tg-emoji emoji-id="6114042712162311525">➖</tg-emoji>' * 6
WELCOME_DIAMOND = '<tg-emoji emoji-id="5280858699286471614">💎</tg-emoji>'
WELCOME_FLOWER = '<tg-emoji emoji-id="6125196652035711334">🌸</tg-emoji>'
WELCOME_CHECK = '<tg-emoji emoji-id="6168184301096542467">✔️</tg-emoji>'
WELCOME_COIN = '<tg-emoji emoji-id="5377690785674175481">🪙</tg-emoji>'
WELCOME_STAR = '<tg-emoji emoji-id="6235403472741603087">⭐</tg-emoji>'
WELCOME_CROWN_FILE = '<tg-emoji emoji-id="6176895538449880631">👑</tg-emoji>'
WELCOME_CROWN_PURCHASE = '<tg-emoji emoji-id="6177115191667333299">👑</tg-emoji>'
WELCOME_CROWN_BLOCK = (
    '<blockquote>'
    '<tg-emoji emoji-id="6176895538449880631">👑</tg-emoji>Tᴏᴛᴀʟ Fɪʟᴇ : {total_files}\n'
    '<tg-emoji emoji-id="6177115191667333299">👑</tg-emoji>Tᴏᴛᴀʟ Pᴜʀᴄʜᴀꜱᴇꜱ {total_purchases}'
    '</blockquote>'
)
WELCOME_LOVE = '<tg-emoji emoji-id="6287305455274301148">🥰</tg-emoji>'
WELCOME_HEART = '<tg-emoji emoji-id="6203769797361014730">💘</tg-emoji>'


def _rich_home_html(
    bot_name: str,
    mention: str,
    user_id: int,
    first_name: str,
    username: str | None,
    balance: int,
    ref_count: int,
    premium_status: str,
    total_files: int,
    total_purchases: int,
    gems: int = 0,
) -> str:
    """Native Rich HTML for the home screen.

    Rich HTML is deliberately kept separate from the old styled HTML string:
    the old string remains the guaranteed fallback for older Bot API servers.
    """
    safe_bot_name = html.escape(bot_name)
    safe_first_name = html.escape(first_name or "User")
    safe_username = html.escape(f"@{username}" if username else "—")
    premium_users = PREMIUM_EMOJI_MAP.get("👥")
    users_icon = (
        f'<tg-emoji emoji-id="{premium_users}">👥</tg-emoji>'
        if premium_users else "👥"
    )
    return (
        f"<h1>💎 {safe_bot_name}</h1>"
        f"<p>Welcome to <b>{safe_bot_name}</b>, {mention} ✨</p>"
        "<hr>"
        "<h2>👤 User Information</h2>"
        "<table bordered>"
        f"<tr><td><b>Username</b></td><td>{safe_username}</td></tr>"
        f"<tr><td><b>User ID</b></td><td>{user_id}</td></tr>"
        f"<tr><td><b>Name</b></td><td>{safe_first_name}</td></tr>"
        "</table>"
        "<h2>📊 Account Information</h2>"
        "<table bordered>"
        f"<tr><td>{WELCOME_COIN} <b>Wallet</b></td><td>{balance} Coins</td></tr>"
        f"<tr><td>{GEM_E} <b>Gems</b></td><td>{gems} Gems</td></tr>"
        f"<tr><td>{users_icon} <b>Referrals</b></td><td>{ref_count}</td></tr>"
        f"<tr><td>{WELCOME_STAR} <b>Premium</b></td>"
        f"<td>{html.escape(premium_status)}</td></tr>"
        f"<tr><td>{WELCOME_CROWN_FILE} <b>Total Files</b></td>"
        f"<td>{total_files}</td></tr>"
        f"<tr><td>{WELCOME_CROWN_PURCHASE} <b>Total Purchases</b></td>"
        f"<td>{total_purchases}</td></tr>"
        "</table>"
        "<details>"
        "<summary>⚙ Important Information</summary>"
        "<ul>"
        "<li>Premium custom emojis enabled</li>"
        "<li>Secure file store account</li>"
        "</ul>"
        "</details>"
        "<hr>"
        f"<footer>⬇ Select a menu below to continue<br>Developer : {DEVELOPER_CREDIT}</footer>"
    )



# ============================================================
# PREMIUM WELCOME — greeting, auto-generated banner, new /start layout
# ============================================================
_BOLD_UP, _BOLD_LO, _BOLD_DG = 0x1D5D4, 0x1D5EE, 0x1D7EC   # Mathematical Sans-Serif Bold


def _fancy_bold(text: str) -> str:
    out = []
    for ch in text:
        if "A" <= ch <= "Z":
            out.append(chr(_BOLD_UP + ord(ch) - 65))
        elif "a" <= ch <= "z":
            out.append(chr(_BOLD_LO + ord(ch) - 97))
        elif "0" <= ch <= "9":
            out.append(chr(_BOLD_DG + ord(ch) - 48))
        else:
            out.append(ch)
    return "".join(out)


def _greeting(offset_min: int = 330) -> tuple[str, str]:
    hour = (datetime.now(timezone.utc) + timedelta(minutes=offset_min)).hour
    if 5 <= hour < 12:
        return "🌅", "Good morning"
    if 12 <= hour < 17:
        return "☀️", "Good afternoon"
    if 17 <= hour < 21:
        return "🌆", "Good evening"
    return "🌙", "Good night"


def _make_welcome_banner(title: str, subtitle: str) -> bytes | None:
    """Premium dark/gold banner (JPEG bytes). Needs Pillow; returns None without it."""
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageFilter
    except Exception:
        return None
    try:
        import random
        W, H = 1280, 720

        def font(size):
            for name in ("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"):
                try:
                    return ImageFont.truetype(name, size)
                except Exception:
                    pass
            try:
                return ImageFont.load_default(size=size)
            except Exception:
                return ImageFont.load_default()

        col = Image.new("RGB", (1, H))
        for y in range(H):
            t = y / (H - 1)
            col.putpixel((0, y), (int(10 + 24 * (1 - t)), int(5 + 8 * (1 - t)), int(24 + 40 * (1 - t))))
        img = col.resize((W, H))
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse((W * 0.5 - 380, H * 0.42 - 250, W * 0.5 + 380, H * 0.42 + 250), fill=(120, 70, 20))
        gd.ellipse((-200, H - 260, 520, H + 260), fill=(70, 25, 120))
        gd.ellipse((W - 520, -260, W + 200, 260), fill=(90, 30, 110))
        glow = glow.filter(ImageFilter.GaussianBlur(120))
        img = Image.blend(img, glow, 0.55)
        d = ImageDraw.Draw(img, "RGBA")
        gold = (232, 190, 98)

        rnd = random.Random(7)
        placed = 0
        while placed < 44:
            x, y = rnd.randint(30, W - 30), rnd.randint(20, H - 20)
            if (140 < x < 1140 and 300 < y < 530) or (280 < x < 1000 and 570 < y < 650) or (480 < x < 800 and 40 < y < 340):
                continue                       # keep text + emblem areas clean
            placed += 1
            sz, a = rnd.choice((2, 3, 4, 6)), rnd.randint(70, 200)
            d.polygon([(x, y - sz * 2), (x + sz * .5, y - sz * .5), (x + sz * 2, y), (x + sz * .5, y + sz * .5),
                       (x, y + sz * 2), (x - sz * .5, y + sz * .5), (x - sz * 2, y), (x - sz * .5, y - sz * .5)],
                      fill=(255, 225, 160, a))
        d.rounded_rectangle((26, 26, W - 26, H - 26), radius=34, outline=gold + (150,), width=2)
        d.rounded_rectangle((40, 40, W - 40, H - 40), radius=26, outline=gold + (60,), width=1)

        cx, cy = W // 2, 190
        top = [(cx - 70, cy - 20), (cx - 35, cy - 62), (cx + 35, cy - 62), (cx + 70, cy - 20)]
        d.polygon(top + [(cx, cy + 78)], fill=(120, 205, 255, 235))
        d.polygon([(cx - 70, cy - 20), (cx - 35, cy - 62), (cx, cy - 20)], fill=(190, 235, 255, 255))
        d.polygon([(cx - 35, cy - 62), (cx + 35, cy - 62), (cx, cy - 20)], fill=(235, 250, 255, 255))
        d.polygon([(cx + 35, cy - 62), (cx + 70, cy - 20), (cx, cy - 20)], fill=(150, 215, 255, 255))
        d.polygon([(cx - 70, cy - 20), (cx, cy - 20), (cx, cy + 78)], fill=(95, 170, 240, 255))
        d.polygon([(cx + 70, cy - 20), (cx, cy - 20), (cx, cy + 78)], fill=(70, 140, 220, 255))
        d.line(top + [(cx, cy + 78), top[0]], fill=(255, 255, 255, 230), width=2)
        for r, a in ((105, 90), (128, 55), (152, 30)):
            d.ellipse((cx - r, cy - r + 8, cx + r, cy + r + 8), outline=gold + (a,), width=2)

        def spaced(text, f, y, fill, spacing, shadow=True):
            widths = [d.textlength(ch, font=f) for ch in text]
            x = (W - (sum(widths) + spacing * (len(text) - 1))) / 2
            for ch, w in zip(text, widths):
                if shadow:
                    d.text((x + 3, y + 4), ch, font=f, fill=(0, 0, 0, 170))
                d.text((x, y), ch, font=f, fill=fill)
                x += w + spacing

        title = title.upper()
        size = 86
        while size > 40:                       # long bot names shrink to fit
            f = font(size)
            if sum(d.textlength(ch, font=f) for ch in title) + 14 * (len(title) - 1) <= W - 180:
                break
            size -= 4
        spaced(title, font(size), 322 + (86 - size) // 2, (255, 230, 160), 14)
        y = 452
        d.line((W // 2 - 300, y, W // 2 - 18, y), fill=gold + (200,), width=2)
        d.line((W // 2 + 18, y, W // 2 + 300, y), fill=gold + (200,), width=2)
        d.polygon([(W // 2, y - 8), (W // 2 + 8, y), (W // 2, y + 8), (W // 2 - 8, y)], fill=gold + (255,))
        spaced(subtitle.upper()[:40], font(30), 478, (225, 205, 255), 8, shadow=False)
        f = font(22)
        chips = ("INSTANT DELIVERY", "SECURE", "PREMIUM")
        cw = [d.textlength(c, font=f) + 54 for c in chips]
        x = (W - (sum(cw) + 22 * 2)) / 2
        for c, w in zip(chips, cw):
            d.rounded_rectangle((x, 586, x + w, 636), radius=25, fill=(255, 255, 255, 18), outline=gold + (170,), width=2)
            d.text((x + 27, 598), c, font=f, fill=(250, 232, 180))
            x += w + 22
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=90, optimize=True)
        return buf.getvalue()
    except Exception:
        log.warning("Welcome banner generation failed", exc_info=True)
        return None


_banner_lock = asyncio.Lock()


async def _welcome_title() -> str:
    title = ((await get_setting("welcome_title", "Shown File Store")) or "").strip()
    return title[:40] or "Shown File Store"


async def _auto_banner_key() -> str:
    tagline = (await get_setting("welcome_tagline", "Premium Digital File Vault")) or ""
    return hashlib.sha1(f"v2|{await _welcome_title()}|{tagline}".encode()).hexdigest()[:12]


async def _auto_banner_cached() -> str:
    if (await get_setting("welcome_auto_banner_key", "")) == await _auto_banner_key():
        return await get_setting("welcome_auto_banner_id", "")
    return ""


async def _send_with_new_banner(bot, chat_id: int, caption: str, reply_markup) -> bool:
    """Generate the banner once, send it with the welcome text, cache its file_id."""
    async with _banner_lock:
        cached = await _auto_banner_cached()
        if cached:                                     # another /start finished first
            await _send_legacy_media(bot, chat_id, cached, "photo", caption, reply_markup)
            return True
        tagline = (await get_setting("welcome_tagline", "Premium Digital File Vault")) or "Premium Digital File Vault"
        data = await asyncio.to_thread(_make_welcome_banner, await _welcome_title(), tagline)
        if not data:
            return False
        msg = await _send_legacy_media(bot, chat_id, InputFile(data, filename="welcome.jpg"), "photo", caption, reply_markup)
        try:
            await set_setting("welcome_auto_banner_id", msg.photo[-1].file_id)
            await set_setting("welcome_auto_banner_key", await _auto_banner_key())
        except Exception:
            log.warning("Could not cache welcome banner file_id", exc_info=True)
        return True


def _pe(emoji: str) -> str:
    """Emoji -> Telegram premium custom emoji using exact known IDs."""
    eid = (
        PREMIUM_EMOJI_MAP.get(emoji)
        or PREMIUM_EMOJI_MAP.get(emoji.replace("\ufe0f", ""))
        or PREMIUM_EMOJI_MAP.get(emoji + "\ufe0f")
    )
    return f'<tg-emoji emoji-id="{eid}">{emoji}</tg-emoji>' if eid else emoji


async def _build_welcome_text(user, mention: str, balance: int, gems: int, ref_count: int, is_premium: bool,
                              total_files: int, total_purchases: int, streak: int = 0, offset: int = 330,
                              tagline: str = "") -> str:
    """Compact quote-format home card (premium emoji ids, small-caps via the global stylizer)."""
    title = html.escape(await _welcome_title())
    uname = f"@{html.escape(user.username)}" if getattr(user, "username", None) else "—"
    name = html.escape((getattr(user, "first_name", None) or "User")[:30])
    status = "Active" if is_premium else "Not Active"
    return (
        f"<blockquote>{_pe('💎')} <b>{title}</b>\n"
        f"Welcome to <b>{title}</b>, {mention} {_pe(chr(0x2728))}</blockquote>\n"
        f"<blockquote>{_pe('👤')} <b>User Information</b>\n"
        f"{_pe('👤')} Username : {uname}\n"
        f"{_pe('🆔')} User ID : <code>{user.id}</code>\n"
        f"{_pe('📝')} Name : {name}</blockquote>\n"
        f"<blockquote>{_pe('📊')} <b>Account Information</b>\n"
        f"{_pe('🪙')} Wallet : {balance:,} Coins\n"
        f"{GEM_E} Gems : {gems:,} Gems\n"
        f"{_pe('👥')} Referrals : {ref_count:,}\n"
        f"{_pe('⭐')} Premium : {status}\n"
        f"{_pe('👑')} Total Files : {total_files:,}\n"
        f"{_pe('👑')} Total Purchases : {total_purchases:,}</blockquote>\n"
        f"<blockquote expandable>{_pe('⚙️')} <b>Important Information</b>\n"
        f"• Premium custom emojis enabled\n"
        f"• Secure file store account\n"
        f"• Instant delivery after purchase</blockquote>\n"
        f"{_pe('📤')} <b>Select a menu below to continue</b>"
        + _developer_footer()
    )


# ============================================================
# CUSTOM WELCOME TEXT + PERMANENT DEVELOPER CREDIT
# The credit is appended in code on every render path; it is not a setting,
# so no admin panel, DB import or clone owner can change it.
# ============================================================
DEVELOPER_CREDIT = "@ShownOfficial"
WELCOME_TEXT_MAX = 2500          # visible characters of the admin's template
_CREDIT_WORD_RE = re.compile(r"develope?r", re.IGNORECASE)


def _developer_footer() -> str:
    return f"\n<blockquote>{_pe('👑')} <b>Developer</b> : {DEVELOPER_CREDIT}</blockquote>"


def _fill_placeholders(template: str, values: dict) -> str:
    """Single pass, so braces inside a user's name are never expanded again."""
    return re.sub(r"\{([a-z]+)\}", lambda m: values.get(m.group(1), m.group(0)), template)


def _render_custom_welcome(template: str, title: str, values: dict) -> str:
    body = _fill_placeholders(template, values)
    # Convert mapped Unicode emoji in custom welcome text to their exact
    # Telegram custom-emoji IDs; keep any existing explicit tg-emoji tags.
    body = premiumize_html(body)
    if "<blockquote" not in body:            # Telegram forbids nested blockquotes
        body = f"<blockquote>{body}</blockquote>"
    # Must start with a blockquote, otherwise beautify() wraps everything in one.
    return f"<blockquote>{_pe('💎')} <b>{title}</b></blockquote>\n{body}"


def _exceeds_caption(html_text: str) -> bool:
    plain = html.unescape(re.sub(r"<[^>]+>", "", html_text))
    return len(stylize_text(plain).encode("utf-16-le")) // 2 > 1000


async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    bot_name = APP_NAME

    now = time.monotonic()
    cached_auth = _guard_auth_cache.get(user.id)
    if cached_auth and now - cached_auth[0] < _GUARD_AUTH_CACHE_TTL:
        admin = cached_auth[1]
        balance, gems, ref_count, is_premium, total_files, total_purchases = await asyncio.gather(
            get_balance(user.id),
            get_gems(user.id),
            _count_referrals(user.id),
            is_premium_active(user.id),
            _count_active_files(),
            _count_user_purchases(user.id),
        )
    else:
        # These four were previously awaited one at a time — four sequential
        # SQLite lookups before the main menu could render, on every
        # /start and every tap of the home button. Running them concurrently
        # cuts that to the cost of the single slowest call.
        admin, balance, gems, ref_count, is_premium, total_files, total_purchases = await asyncio.gather(
            is_admin(user.id),
            get_balance(user.id),
            get_gems(user.id),
            _count_referrals(user.id),
            is_premium_active(user.id),
            _count_active_files(),
            _count_user_purchases(user.id),
        )

    premium_status = "Active" if is_premium else "Not Active"
    mention = user.mention_html()
    try:
        offset = int(await get_setting("bot_tz_offset_min", "330") or 330)
    except (TypeError, ValueError):
        offset = 330
    streak = 0
    if (await get_setting("eng_login_streak_enabled", "0")) == "1":
        urow = await get_user_row(user.id)
        streak = int((urow["login_streak"] if urow else 0) or 0)
    tagline = (await get_setting("welcome_tagline", "Premium Digital File Vault")) or "Premium Digital File Vault"
    text = await _build_welcome_text(
        user, mention, balance, gems, ref_count, is_premium, total_files, total_purchases,
        streak, offset, tagline,
    )
    kb = user_reply_keyboard(admin, user.id)
    default_text = text
    custom = await get_setting("welcome_custom_text", "")
    if custom:
        title = html.escape(await _welcome_title())
        text = _render_custom_welcome(custom, title, {
            "name": html.escape((user.first_name or "User")[:30]),
            "mention": mention,
            "username": f"@{html.escape(user.username)}" if user.username else "—",
            "id": str(user.id),
            "coins": f"{balance:,}",
            "gems": f"{gems:,}",
            "referrals": f"{ref_count:,}",
            "premium": premium_status,
            "files": f"{total_files:,}",
            "purchases": f"{total_purchases:,}",
            "bot": title,
        }) + _developer_footer()
    long_text = _exceeds_caption(text)
    # Reuse the exact media configured for Buy Files so /start and Buy Files
    # always show the same photo, video, or GIF (used only when no welcome
    # slideshow is configured — the slideshow takes priority).
    media_file_id, media_type = await _bfmedia_get()
    welcome_slides = await _welcome_slides_get()
    if not media_file_id and not welcome_slides and (await get_setting("welcome_auto_banner", "1")) == "1":
        cached_banner = await _auto_banner_cached()
        if cached_banner:
            media_file_id, media_type = cached_banner, "photo"
        elif not long_text:
            try:
                if await _send_with_new_banner(context.bot, update.effective_chat.id, text, kb):
                    return
            except TelegramError:
                log.warning("Sending the new welcome banner failed; using text only", exc_info=True)
    if long_text and media_file_id and not welcome_slides:
        # Too long for a caption: media first, then the text with the keyboard.
        try:
            await _send_legacy_media(context.bot, update.effective_chat.id, media_file_id, media_type, "", None)
        except TelegramError:
            log.warning("Welcome media failed; sending text only", exc_info=True)
        media_file_id, media_type = "", ""
    rich_home_html = _rich_home_html(
        await _welcome_title(),
        mention,
        user.id,
        user.first_name or "User",
        user.username,
        balance,
        ref_count,
        premium_status,
        total_files,
        total_purchases,
        gems,
    )
    # Bot API 10.2 Rich Message draft: let /start appear as a draft preview
    # before persisting the same fully-rendered home card below.
    draft_id = max(1, int(time.time() * 1000) % 2_147_483_647)
    await send_rich_draft_or_ignore(
        context.bot,
        update.effective_chat.id,
        draft_id,
        rich_home_html,
    )
    if custom:
        rich_home_html = text        # the admin's text replaces the built-in card
    try:
        await send_rich_or_fallback(
            context.bot,
            update.effective_chat.id,
            rich_home_html,
            text,
            reply_markup=kb,
            media_file_id=media_file_id,
            media_type=media_type,
            slides=welcome_slides,
        )
    except BadRequest:
        log.warning("Welcome media rejected by Telegram; sending text only", exc_info=True)
        if media_file_id and media_file_id == await get_setting("welcome_auto_banner_id", ""):
            await set_setting("welcome_auto_banner_key", "")      # regenerate next time
        try:
            await context.bot.send_message(update.effective_chat.id, text, parse_mode=ParseMode.HTML, reply_markup=kb)
        except BadRequest:
            log.warning("Custom welcome text rejected by Telegram; using default", exc_info=True)
            await context.bot.send_message(update.effective_chat.id, default_text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def _count_referrals(user_id: int) -> int:
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (user_id,))
        return (await cur.fetchone())[0]

async def _count_active_files() -> int:
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM files WHERE is_deleted=0")
        return (await cur.fetchone())[0]

async def _count_user_purchases(user_id: int) -> int:
    """Purchases made by THIS user (shown on their own /start card)."""
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM purchases WHERE user_id=?", (user_id,))
        return (await cur.fetchone())[0]


async def _count_purchases() -> int:
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM purchases")
        return (await cur.fetchone())[0]


async def cb_verify_join(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    missing = await check_force_join(context.bot, user.id, bypass_cache=True)
    if missing:
        await query.answer("❌ You haven't joined all channels yet.", show_alert=True)
        return
    await query.answer("✅ Verified!")
    try:
        await query.message.delete()
    except BadRequest:
        pass
    await ensure_user(user.id, user.username, user.first_name)
    await maybe_process_referral(context.bot, user.id)
    await show_main_menu(update, context)



async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    text = ui_screen(
        "📖", "Help & Guide",
        ui_box(
            "📁 <b>Buy Files</b> — browse, buy & download files.",
            "📥 <b>Claim All</b> — get every free + owned file in one tap.",
        ),
        ui_box(
            f"{COIN_E} <b>Coins</b> — free: Daily Bonus, Referrals, Redeem Codes, or buy with ⭐ Stars.",
            f"{GEM_E} <b>Gems</b> — paid currency: buy with ⭐ Stars or get from admin.",
        ),
        ui_box(
            "🎁 <b>Mystery Box</b> — random file for coins.",
            "🎟 <b>Redeem</b> — claim codes or create gift codes.",
            "💬 <b>Support</b> — contact us any time.",
        ),
        footer="Tip: /request lets you ask for a file that isn't in the store yet.",
    )
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)


async def handle_support(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    support_username = (await get_setting("support_username", "p4ime")).lstrip("@")
    text = ui_screen(
        "💬", "Support",
        ui_box(
            ui_kv("👤", "Contact", f"@{html.escape(support_username)}"),
            ui_kv("🕒", "Hours", "10:00 AM – 10:00 PM (IST)"),
        ),
        footer="We usually reply within a few hours.",
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("💬 Message Support", url=f"https://t.me/ShownJones", style="success")],
    ])
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)





async def handle_file_request_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.callback_query:
        await update.callback_query.answer()
    if not await guard_user(update, context):
        return ConversationHandler.END
    if (await get_setting("eng_file_requests_enabled", "0")) != "1":
        await update.effective_message.reply_text("📨 File requests abhi disabled hain.")
        return ConversationHandler.END
    await update.effective_message.reply_text(
        "<b>Request a File</b>\n\nTell us what file/project you're looking for — we'll try to add it:",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="freq:cancel", style="primary")]]),
    )
    return FR_TEXT


async def cb_file_request_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    await update.callback_query.message.reply_text("❌ Cancelled.")
    return ConversationHandler.END


async def conv_file_request_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    user = update.effective_user
    if (await get_setting("eng_file_requests_enabled", "0")) != "1":
        await update.message.reply_text("📨 File requests abhi disabled hain.")
        return ConversationHandler.END
    max_open = max(1, min(100, await get_setting_int("eng_file_requests_limit", 5)))
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM file_requests WHERE user_id=? AND status='open'", (user.id,))
        open_count = int((await cur.fetchone())[0] or 0)
    if open_count >= max_open:
        await update.message.reply_text(f"⏳ Aapke {open_count} pending requests hain. Pehle unka response aane dein.")
        return ConversationHandler.END

    async with db_conn() as db:
        await db.execute(
            "INSERT INTO file_requests (user_id, request_text, status, timestamp) VALUES (?, ?, 'open', ?)",
            (user.id, text, datetime.utcnow().isoformat()),
        )
        await db.commit()
        cur = await db.execute("SELECT last_insert_rowid()")
        req_id = (await cur.fetchone())[0]

    await update.message.reply_text("✅ <b>Request Submitted!</b>\n\nThanks — we'll review it soon.", parse_mode=ParseMode.HTML)

    uname = f"@{user.username}" if user.username else "—"
    notify = (
        f"📥 <b>New File Request #{req_id}</b>\n\n"
        f"👤 From: {html.escape(uname)}\n🆔 User ID: <code>{user.id}</code>\n\n📝 {html.escape(text)}"
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Mark Fulfilled", callback_data=f"freq:done:{req_id}", style="primary")]])
    for admin_id in await get_all_admin_ids():
        try:
            await context.bot.send_message(admin_id, notify, parse_mode=ParseMode.HTML, reply_markup=kb)
        except TelegramError:
            pass
    return ConversationHandler.END


async def cb_file_request_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return
    req_id = int(query.data.split(":")[2])
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM file_requests WHERE request_id=?", (req_id,))
        req = await cur.fetchone()
        if not req:
            await query.answer("❌ Not found.", show_alert=True)
            return
        await db.execute("UPDATE file_requests SET status='fulfilled' WHERE request_id=?", (req_id,))
        await db.commit()
    await query.answer("✅ Marked fulfilled")
    try:
        await query.message.delete()
    except TelegramError:
        pass
    try:
        await context.bot.send_message(
            req["user_id"],
            f"✅ <b>Your file request has been fulfilled!</b>\n\n📝 {html.escape(req['request_text'])}\n\nCheck 📁 Buy Files!",
            parse_mode=ParseMode.HTML,
        )
    except TelegramError:
        pass
    await log_admin_action(context.bot, update.effective_user.id, f"✅ Fulfilled file request #{req_id}")


async def handle_my_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    await send_wallet_view(update, context)


async def send_wallet_view(update: Update, context: ContextTypes.DEFAULT_TYPE, edit: bool = False) -> None:
    user = update.effective_user

    async def _referral_count() -> int:
        return await _sqlite_db.referrals.count_documents({"referrer_id": user.id})

    balance, gems, ref_count, daily_status, is_premium, premium_line = await asyncio.gather(
        get_balance(user.id),
        get_gems(user.id),
        _referral_count(),
        bonus_status_text(user.id),
        is_premium_active(user.id),
        premium_status_line(user.id),
    )
    text = ui_screen(
        "💰", "My Wallet",
        ui_box(
            ui_kv(COIN_E, "Coins", f"<b>{balance}</b>"),
            ui_kv(GEM_E, "Gems", f"<b>{gems}</b>"),
        ),
        ui_box(
            ui_kv("👥", "Referrals", f"<b>{ref_count}</b>"),
            ui_kv("🎁", "Daily Bonus", daily_status),
            premium_line,
        ),
        subtitle=html.escape(user.first_name or "User"),
        footer="🪙 Coins = free rewards  ·  💎 Gems = paid via ⭐ Stars",
    )
    buttons = [
        [InlineKeyboardButton("🪙 Buy Coins", callback_data="wallet:buycoins", style="success"),
         InlineKeyboardButton("💎 Buy Gems", callback_data="gems:buy", style="success")],
        [InlineKeyboardButton("📜 Transactions", callback_data="wallet:tx:0", style="primary"),
         InlineKeyboardButton("🔥 Refer & Earn", callback_data="wallet:refer", style="primary")],
    ]
    if not is_premium:
        buttons.append([InlineKeyboardButton("👑 Buy Premium with Coins", callback_data="wallet:buypremium", style="danger")])
    buttons.append([InlineKeyboardButton("🛍 My Purchases", callback_data="purchases:0", style="primary")])
    kb = InlineKeyboardMarkup(buttons)
    if edit and update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def build_refer_screen(user_id: int, back_cb: str | None = None):
    reward = await get_setting_int("referral_reward", 50)
    count = await _sqlite_db.referrals.count_documents({"referrer_id": user_id})
    milestones = _reward_steps(await get_setting_json("referral_milestones", []), "count")
    nxt = next((m for m in milestones if count < m["count"]), None)
    link = f"https://t.me/{BOT_USERNAME}?start={user_id}"
    if nxt:
        goal = ui_box(
            f"🎯 <b>Next Milestone :</b> {nxt['count']} referrals → +{nxt['reward']} 🪙",
            f"<code>{ui_bar(count, int(nxt['count']))}</code>",
            f"<i>{int(nxt['count']) - count} more to go!</i>",
        )
    else:
        goal = ui_box("🏆 <b>All milestones completed!</b> Legend status 🔥") if milestones else ""
    text = ui_screen(
        "🔥", "Refer & Earn",
        ui_box(
            ui_kv("🪙", "Per Referral", f"<b>+{reward} Coins</b>"),
            ui_kv("👥", "Your Referrals", f"<b>{count}</b>"),
        ),
        goal,
        ui_box("🔗 <b>Your Link</b>", f"<code>{link}</code>"),
        footer="Share your link — every new user = free coins for you.",
    )
    share_text = _url_quote("📁 Join this file store bot and get free coins!")
    rows = [
        [InlineKeyboardButton("📤 Share", url=f"https://t.me/share/url?url={_url_quote(link)}&text={share_text}", style="success"),
         InlineKeyboardButton("📋 Copy Link", copy_text=CopyTextButton(text=link), style="primary")],
        [InlineKeyboardButton("👥 My Referrals", callback_data="myrefs:0", style="primary")],
    ]
    if back_cb:
        rows.append(back_row(back_cb))
    return text, InlineKeyboardMarkup(rows)


async def cb_wallet_refer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    context.user_data["refer_back"] = "wallet:home"
    text, kb = await build_refer_screen(update.effective_user.id, back_cb="wallet:home")
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_refer_home(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    text, kb = await build_refer_screen(
        update.effective_user.id, back_cb=context.user_data.get("refer_back")
    )
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_wallet_buy_premium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if await is_premium_active(update.effective_user.id):
        await query.answer("✅ You already have Premium active.", show_alert=True)
        return
    await query.answer()
    pricing = await get_setting_json("premium_pricing", [])
    balance = await get_balance(update.effective_user.id)
    plan_lines = []
    buttons = []
    for p in pricing:
        label = "Lifetime" if p["days"] == 0 else f"{p['days']} Days"
        can = "✅" if balance >= int(p["price"]) else "🔒"
        plan_lines.append(f"{can} <b>{label}</b> — 🪙 {p['price']}")
        buttons.append(InlineKeyboardButton(
            f"👑 {label} · {p['price']}", callback_data=f"premium:buy:{p['days']}:{p['price']}", style="success"
        ))
    text = ui_screen(
        "👑", "Premium Membership",
        ui_box(ui_kv(COIN_E, "Your Coins", f"<b>{balance}</b>")),
        ui_box(
            "✨ <b>Benefits</b>",
            f"• 🪙 {PREMIUM_FILE_DISCOUNT} coins off every Coin file",
            "• 🎁 Bigger daily bonus",
            "• 👑 Premium badge & priority support",
        ),
        ui_box("📋 <b>Plans</b>", *plan_lines) if plan_lines else "",
        footer="✅ = you can afford it  ·  🔒 = need more coins",
    )
    rows = kb_grid(buttons, 2)
    rows.append(back_row("wallet:home"))
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(rows))


async def cb_premium_purchase(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    _, _, days, _cb_price = query.data.split(":")
    days = int(days)
    # The price inside callback_data is attacker-controlled (and can be stale
    # after an admin edits pricing). Always charge the configured price.
    plan = None
    for p in await get_setting_json("premium_pricing", []):
        try:
            if isinstance(p, dict) and int(p["days"]) == days:
                plan = p
                break
        except (KeyError, TypeError, ValueError):
            continue
    if plan is None:
        await query.answer("❌ This plan is no longer available.", show_alert=True)
        return
    price = int(plan["price"])
    if price <= 0:
        await query.answer("❌ This plan is not purchasable.", show_alert=True)
        return

    lock = await get_user_action_lock(user.id)
    async with lock:
        if await is_premium_active(user.id):
            await query.answer("✅ You already have Premium active.", show_alert=True)
            return
        ok = await remove_coins(user.id, price, "premium_purchase", f"Bought Premium ({'Lifetime' if days == 0 else f'{days} days'})")
        if not ok:
            await query.answer("❌ Not enough Coins for this plan.", show_alert=True)
            return
        await grant_premium(user.id, None if days == 0 else days, admin_id=0)

    await query.answer("👑 Premium activated!")
    label = "Lifetime" if days == 0 else f"{days} Days"
    await query.edit_message_text(
        f"🎉 <b>Premium Activated!</b>\n\n👑 Plan: <b>{label}</b>\n🪙 Paid: <b>{price} coins</b>\n\n"
        "Enjoy your Premium badge, bonus multiplier, and priority support!",
        parse_mode=ParseMode.HTML,
    )


async def bonus_status_text(user_id: int) -> str:
    row = await get_user_row(user_id)
    if row and row["last_bonus_time"]:
        last = datetime.fromisoformat(row["last_bonus_time"])
        elapsed = datetime.utcnow() - last
        if elapsed < timedelta(hours=24):
            remaining = timedelta(hours=24) - elapsed
            h, rem = divmod(int(remaining.total_seconds()), 3600)
            m = rem // 60
            return f"⏳ Available in {h}h {m}m"
    return "✅ Available now"


async def cb_wallet_tx(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    page = int(query.data.split(":")[2])
    per_page = 10
    total, rows = await asyncio.gather(
        _sqlite_db.transactions.count_documents({"user_id": user.id}),
        _sqlite_db.transactions.find({"user_id": user.id}, {"_id": 0})
        .sort("tx_id", -1).skip(page * per_page).limit(per_page).to_list(length=per_page),
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    if not rows:
        body = ui_box("📭 No transactions yet.", "<i>Claim your Daily Bonus to get started!</i>")
    else:
        lines = []
        for r in rows:
            amount = int(r.get("amount") or 0)
            icon = "💎" if r.get("currency") == "gems" else "🪙"
            dot = "🟢" if amount > 0 else ("🔴" if amount < 0 else "⚪")
            sign = "+" if amount > 0 else ""
            lines.append(
                f"{dot} <b>{sign}{amount}</b> {icon}  {_pretty_tx(r.get('tx_type'))}\n"
                f"      <i>{fmt_date(r.get('timestamp'))}</i>"
            )
        body = ui_box(*lines)
    text = ui_screen("📜", "Transactions", body, subtitle=f"Total records: {total}")
    buttons = []
    nav = pager_row("wallet:tx:", page, total_pages)
    if nav:
        buttons.append(nav)
    buttons.append(back_row("wallet:home", "⬅ Back to Wallet"))
    await query.answer()
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def _buycoins_screen():
    packages = await get_setting_json("coin_packages", DEFAULT_COIN_PACKAGES)
    payment_username = (await get_setting("payment_username", "p4ime")).lstrip("@")
    text = ui_screen(
        "⭐", "Bᴜʏ Cᴏɪɴꜱ — Mᴀɴᴜᴀʟ Sᴛᴀʀꜱ Pᴀʏᴍᴇɴᴛ",
        ui_box(*[f"{COIN_E} <b>{p['coins']}</b> Cᴏɪɴꜱ  =  {STAR_E} <b>{p['stars']}</b> Sᴛᴀʀꜱ" for p in packages]),
        ui_box(
            f"📨 Sᴇɴᴅ Sᴛᴀʀꜱ Tᴏ : <b>@{html.escape(payment_username)}</b>",
            f"Aꜰᴛᴇʀ Sᴇɴᴅɪɴɢ, Tᴀᴩ {STAR_E} <b>I Hᴀᴠᴇ Pᴀɪᴅ</b> Bᴇʟᴏᴡ.",
        ),
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("⭐ I Have Paid", callback_data="buycoins:paid", style="success")],
        back_row("wallet:home"),
    ])
    return text, kb


async def cb_wallet_home(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    await send_wallet_view(update, context, edit=True)



async def cb_buycoins_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    text, kb = await _buycoins_screen()
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    return ConversationHandler.END


async def cb_buycoins_paid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Same message: pick the package that was paid for."""
    query = update.callback_query
    await query.answer()
    packages = await get_setting_json("coin_packages", DEFAULT_COIN_PACKAGES)
    buttons = [
        InlineKeyboardButton(f"⭐ {p['stars']} → {p['coins']} Coins", callback_data=f"buycoins:pkg:{i}", style="primary")
        for i, p in enumerate(packages)
    ]
    rows = kb_grid(buttons, 2)
    rows.append([InlineKeyboardButton("✏️ Custom Amount", callback_data="buycoins:custom", style="primary")])
    rows.append(back_row("wallet:buycoins"))
    text = ui_screen(
        "⭐", "Which Package Did You Pay For?",
        ui_box("Select the exact package you sent Stars for 👇",
               "<i>Sent a different amount? Tap ✏️ Custom Amount.</i>"),
    )
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(rows))


async def cb_buycoins_custom(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["bc_prompt"] = (query.message.chat_id, query.message.message_id)
    text = ui_screen(
        "✏️", "Custom Stars Amount",
        ui_box("⭐ How many Stars did you send?", "<i>Numbers only, e.g. 40</i>"),
    )
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=_buycoins_cancel_kb())
    return BC_STARS


async def cb_buycoins_pkg(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    packages = await get_setting_json("coin_packages", DEFAULT_COIN_PACKAGES)
    idx = int(query.data.split(":")[2])
    if idx < 0 or idx >= len(packages):
        text, kb = await _buycoins_screen()
        await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
        return ConversationHandler.END
    pkg = packages[idx]
    context.user_data["bc_stars"] = int(pkg["stars"])
    context.user_data["bc_prompt"] = (query.message.chat_id, query.message.message_id)
    text = ui_screen(
        "📷", "Send Payment Screenshot",
        ui_box(ui_kv(STAR_E, "Stars", f"<b>{pkg['stars']}</b>"), ui_kv(COIN_E, "Coins", f"<b>{pkg['coins']}</b>")),
        footer="Send the screenshot now as a photo or document.",
    )
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=_buycoins_cancel_kb())
    return BC_SCREENSHOT


def _buycoins_cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="buycoins:cancel", style="danger")]])


async def conv_buycoins_stars(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text("❌ Please send a valid number of Stars.")
        return BC_STARS
    context.user_data["bc_stars"] = int(text)
    prompt = await update.message.reply_text(
        ui_screen("📷", "Send Payment Screenshot",
                  ui_box(ui_kv(STAR_E, "Stars", f"<b>{int(text)}</b>")),
                  footer="Send the screenshot now as a photo or document."),
        parse_mode=ParseMode.HTML,
        reply_markup=_buycoins_cancel_kb(),
    )
    context.user_data["bc_prompt"] = (prompt.chat_id, prompt.message_id)
    return BC_SCREENSHOT


async def conv_buycoins_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not update.message.photo and not update.message.document:
        await update.message.reply_text("❌ Please send a screenshot as a photo or document.")
        return BC_SCREENSHOT
    stars = context.user_data.pop("bc_stars", None)
    prompt_ref = context.user_data.pop("bc_prompt", None)
    if not stars:
        await update.message.reply_text("❌ Session expired — open 💰 My Wallet → 🪙 Buy Coins again.")
        return ConversationHandler.END

    file_id = update.message.photo[-1].file_id if update.message.photo else update.message.document.file_id
    user = update.effective_user
    if await _sqlite_db.payments.find_one({"user_id": user.id, "status": "pending"}, {"_id": 1}):
        await update.message.reply_text("⚠️ You already have a pending payment request. Please wait for admin review.")
        return ConversationHandler.END

    packages = await get_setting_json("coin_packages", [])
    coins = next((int(p["coins"]) for p in packages if int(p["stars"]) == stars), 0)
    if coins == 0:
        rate = await get_setting_float("star_rate", 30)
        coins = int(stars * rate / 30 * 100)

    async with _db_lock:
        payment_id = await _next_seq("payments", "payment_id")
        await _sqlite_db.payments.insert_one({
            "payment_id": payment_id,
            "user_id": user.id,
            "stars": stars,
            "coins": coins,
            "currency": "coins",
            "payment_method": "stars",
            "screenshot_file_id": file_id,
            "status": "pending",
            "timestamp": datetime.utcnow().isoformat(),
        })

    done_text = ui_screen(
        "✅", "Payment Request Submitted",
        ui_box(ui_kv(STAR_E, "Stars", f"<b>{stars}</b>"), ui_kv(COIN_E, "Coins", f"<b>{coins}</b>"),
               ui_kv("🆔", "Request", f"#{payment_id}")),
        footer="⏳ You'll be notified once the admin reviews it.",
    )
    back_kb = InlineKeyboardMarkup([back_row("wallet:home", "⬅ Back to Wallet")])
    edited = False
    if prompt_ref:
        try:
            await context.bot.edit_message_text(
                done_text, chat_id=prompt_ref[0], message_id=prompt_ref[1],
                parse_mode=ParseMode.HTML, reply_markup=back_kb,
            )
            edited = True
        except TelegramError:
            pass
    if not edited:
        await update.message.reply_text(done_text, parse_mode=ParseMode.HTML, reply_markup=back_kb)

    uname = f"@{user.username}" if user.username else "—"
    caption = (
        "💰 <b>New Coins Payment Request</b>\n\n"
        f"👤 Username: {html.escape(uname)}\n"
        f"🆔 User ID: <code>{user.id}</code>\n"
        f"⭐ Stars: <b>{stars}</b>\n"
        f"🪙 Coins: <b>{coins}</b>\n"
        f"📅 Time: {fmt_date(datetime.utcnow().isoformat())}"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Accept", callback_data=f"pay:accept:{payment_id}", style="success"),
         InlineKeyboardButton("❌ Reject", callback_data=f"pay:reject:{payment_id}", style="danger")]
    ])
    try:
        if update.message.photo:
            await context.bot.send_photo(OWNER_ID, file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
        else:
            await context.bot.send_document(OWNER_ID, file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
    except TelegramError:
        pass
    return ConversationHandler.END


async def cb_buycoins_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer("❌ Cancelled")
    context.user_data.pop("bc_stars", None)
    context.user_data.pop("bc_prompt", None)
    text, kb = await _buycoins_screen()
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    return ConversationHandler.END



# ============================================================
# 💎 BUY GEMS — Manual Star Payment (same-message flow)
# ============================================================
async def _gem_packages() -> list[dict]:
    packages = await get_setting_json("gem_packages", DEFAULT_GEM_PACKAGES)
    clean = []
    for p in packages if isinstance(packages, list) else []:
        try:
            clean.append({"gems": int(p["gems"]), "stars": int(p["stars"])})
        except (KeyError, TypeError, ValueError):
            continue
    return clean or list(DEFAULT_GEM_PACKAGES)


async def _buygems_screen_text() -> str:
    packages = await _gem_packages()
    payment_username = (await get_setting("payment_username", "P4ime")).lstrip("@")
    return ui_screen(
        STAR_E, "Bᴜʏ Gᴇᴍꜱ — Mᴀɴᴜᴀʟ Sᴛᴀʀ Pᴀʏᴍᴇɴᴛ",
        ui_box(*[f"{STAR_E} <b>{p['stars']}</b> Sᴛᴀʀꜱ  =  {GEM_E} <b>{p['gems']}</b> Gᴇᴍꜱ" for p in packages]),
        ui_box(
            f"📨 Sᴇɴᴅ Sᴛᴀʀꜱ Tᴏ : <b>@{html.escape(payment_username)}</b>",
            f"Aꜰᴛᴇʀ Sᴇɴᴅɪɴɢ, Tᴀᴩ {STAR_E} <b>I Hᴀᴠᴇ Pᴀɪᴅ</b> Bᴇʟᴏᴡ.",
        ),
        footer="💎 Gems = paid currency for premium files.",
    )


def _buygems_screen_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⭐ I Have Paid", callback_data="gems:paid", style="success")],
        [InlineKeyboardButton("⬅ Back", callback_data="wallet:home", style="primary")],
    ])


async def cb_buygems_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data.pop("gm_pkg", None)
    await query.edit_message_text(
        await _buygems_screen_text(), parse_mode=ParseMode.HTML, reply_markup=_buygems_screen_kb()
    )
    return ConversationHandler.END


async def cb_buygems_paid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Same message: ask which package the user paid for."""
    query = update.callback_query
    await query.answer()
    packages = await _gem_packages()
    rows = [
        [InlineKeyboardButton(
            f"⭐ {p['stars']} Stars → 💎 {p['gems']} Gems",
            callback_data=f"gems:pkg:{i}", style="primary",
        )]
        for i, p in enumerate(packages)
    ]
    rows.append([InlineKeyboardButton("⬅ Back", callback_data="gems:buy", style="primary")])
    await query.edit_message_text(
        f"{STAR_E} <b>Wʜɪᴄʜ Pᴀᴄᴋᴀɢᴇ Dɪᴅ Yᴏᴜ Pᴀʏ Fᴏʀ?</b>\n\nSelect the exact package you sent Stars for 👇",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(rows),
    )


async def cb_buygems_pkg(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    packages = await _gem_packages()
    idx = int(query.data.split(":")[2])
    if idx < 0 or idx >= len(packages):
        await query.edit_message_text(
            await _buygems_screen_text(), parse_mode=ParseMode.HTML, reply_markup=_buygems_screen_kb()
        )
        return ConversationHandler.END
    pending = await _sqlite_db.payments.find_one(
        {"user_id": update.effective_user.id, "status": "pending"}, {"_id": 1}
    )
    if pending:
        await query.edit_message_text(
            "⚠️ <b>You already have a pending payment request.</b>\nPlease wait for admin review.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back", callback_data="wallet:home", style="primary")]]),
        )
        return ConversationHandler.END
    pkg = packages[idx]
    context.user_data["gm_pkg"] = pkg
    context.user_data["gm_prompt"] = (query.message.chat_id, query.message.message_id)
    await query.edit_message_text(
        f"{STAR_E} <b>Pᴀᴄᴋᴀɢᴇ :</b> {pkg['stars']} Stars → {GEM_E} {pkg['gems']} Gems\n\n"
        "📷 <b>Now send your payment screenshot</b> (photo or document).",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="gems:cancel", style="danger")]]),
    )
    return GM_SHOT


async def _edit_gems_prompt(context: ContextTypes.DEFAULT_TYPE, text: str, kb=None) -> bool:
    ref = context.user_data.pop("gm_prompt", None)
    if not ref:
        return False
    try:
        await context.bot.edit_message_text(
            text, chat_id=ref[0], message_id=ref[1], parse_mode=ParseMode.HTML, reply_markup=kb
        )
        return True
    except TelegramError:
        return False


async def conv_buygems_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.message
    if not msg.photo and not msg.document:
        await msg.reply_text("❌ Please send the screenshot as a photo or document.")
        return GM_SHOT
    pkg = context.user_data.pop("gm_pkg", None)
    if not pkg:
        await msg.reply_text("❌ Session expired — open 💰 My Wallet → 💎 Buy Gems again.")
        return ConversationHandler.END
    user = update.effective_user
    file_id = msg.photo[-1].file_id if msg.photo else msg.document.file_id

    if await _sqlite_db.payments.find_one({"user_id": user.id, "status": "pending"}, {"_id": 1}):
        await msg.reply_text("⚠️ You already have a pending payment request. Please wait for admin review.")
        return ConversationHandler.END

    async with _db_lock:
        payment_id = await _next_seq("payments", "payment_id")
        await _sqlite_db.payments.insert_one({
            "payment_id": payment_id,
            "user_id": user.id,
            "stars": pkg["stars"],
            "coins": 0,
            "gems": pkg["gems"],
            "currency": "gems",
            "payment_method": "stars",
            "screenshot_file_id": file_id,
            "status": "pending",
            "timestamp": datetime.utcnow().isoformat(),
        })

    done_text = (
        f"✅ <b>Payment Request Submitted!</b>\n\n"
        f"{STAR_E} Stars: <b>{pkg['stars']}</b>\n{GEM_E} Gems: <b>{pkg['gems']}</b>\n\n"
        "⏳ You'll be notified once the admin reviews it."
    )
    back_kb = InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back to Wallet", callback_data="wallet:home", style="primary")]])
    if not await _edit_gems_prompt(context, done_text, back_kb):
        await msg.reply_text(done_text, parse_mode=ParseMode.HTML, reply_markup=back_kb)

    uname = f"@{user.username}" if user.username else "—"
    caption = (
        "💎 <b>New Gems Payment Request</b>\n\n"
        f"👤 Username: {html.escape(uname)}\n"
        f"🆔 User ID: <code>{user.id}</code>\n"
        f"⭐ Stars: <b>{pkg['stars']}</b>\n"
        f"💎 Gems: <b>{pkg['gems']}</b>\n"
        f"📅 Time: {fmt_date(datetime.utcnow().isoformat())}"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Accept", callback_data=f"pay:accept:{payment_id}", style="success"),
         InlineKeyboardButton("❌ Reject", callback_data=f"pay:reject:{payment_id}", style="danger")]
    ])
    try:
        if msg.photo:
            await context.bot.send_photo(OWNER_ID, file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
        else:
            await context.bot.send_document(OWNER_ID, file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
    except TelegramError:
        pass
    return ConversationHandler.END


async def cb_buygems_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer("❌ Cancelled")
    context.user_data.pop("gm_pkg", None)
    context.user_data.pop("gm_prompt", None)
    await query.edit_message_text(
        await _buygems_screen_text(), parse_mode=ParseMode.HTML, reply_markup=_buygems_screen_kb()
    )
    return ConversationHandler.END


async def handle_buy_coins_bdt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.callback_query:
        await update.callback_query.answer()
    if not await guard_user(update, context):
        return
    rate = await get_setting("coin_rate_bdt", "5")
    details = await get_setting("bdt_payment_details", "")
    text = (
        "💵 <b>Buy Coins with Taka (৳)</b>\n"
        f"{DIVIDER}\n"
        f"💱 Rate: <b>1 ৳ = {html.escape(rate)} Coins</b>\n\n"
        f"{html.escape(details)}\n\n"
        "Send the amount via bKash/Nagad (Send Money), then tap <b>💵 I Have Paid</b> below."
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("💵 I Have Paid", callback_data="buybdt:paid", style="primary")]])
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_buybdt_paid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(
        "💵 How many Taka (৳) did you send? (numbers only)",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="buybdt:cancel", style="primary")]]),
    )
    return BDT_AMOUNT


async def conv_buybdt_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text("❌ Please send a valid Taka amount.")
        return BDT_AMOUNT
    context.user_data["bdt_amount"] = int(text)
    await update.message.reply_text(
        "📷 Please send your payment screenshot now — or type your bKash/Nagad Transaction ID as text."
    )
    return BDT_PROOF


async def conv_buybdt_proof(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    amount = context.user_data.pop("bdt_amount", None)
    if amount is None:
        await update.message.reply_text("❌ Something went wrong — please start again from 💵 Buy Coins (৳).")
        return ConversationHandler.END

    file_id = None
    is_photo = False
    txn_text = None
    if update.message.photo:
        file_id = update.message.photo[-1].file_id
        is_photo = True
    elif update.message.document:
        file_id = update.message.document.file_id
    elif update.message.text:
        txn_text = update.message.text.strip()
    else:
        await update.message.reply_text("❌ Please send a screenshot, or type your Transaction ID as text.")
        return BDT_PROOF

    user = update.effective_user

    async with db_conn() as db:
        cur = await db.execute("SELECT 1 FROM payments WHERE user_id=? AND status='pending'", (user.id,))
        if await cur.fetchone():
            await update.message.reply_text("⚠️ You already have a pending payment request. Please wait for admin review.")
            return ConversationHandler.END

        rate = await get_setting_float("coin_rate_bdt", 5)
        coins = int(amount * rate)

        await db.execute(
            "INSERT INTO payments (user_id, coins, screenshot_file_id, status, timestamp, payment_method, amount_bdt) "
            "VALUES (?, ?, ?, 'pending', ?, 'bdt', ?)",
            (user.id, coins, file_id, datetime.utcnow().isoformat(), amount),
        )
        await db.commit()
        cur = await db.execute("SELECT last_insert_rowid()")
        payment_id = (await cur.fetchone())[0]

    await update.message.reply_text("✅ Your payment request has been submitted. You'll be notified once reviewed.")

    uname = f"@{user.username}" if user.username else "—"
    txn_note = f"\n🧾 Transaction ID: <code>{html.escape(txn_text)}</code>" if txn_text else ""
    caption = (
        "💵 <b>New BDT Payment Request</b>\n\n"
        f"👤 Username: {html.escape(uname)}\n"
        f"🆔 User ID: <code>{user.id}</code>\n"
        f"💵 Amount: <b>৳{amount}</b>\n"
        f"🪙 Coins: <b>{coins}</b>{txn_note}\n"
        f"📅 Time: {fmt_date(datetime.utcnow().isoformat())}"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Accept", callback_data=f"pay:accept:{payment_id}", style="primary"),
         InlineKeyboardButton("❌ Reject", callback_data=f"pay:reject:{payment_id}", style="primary")]
    ])
    admin_ids = [OWNER_ID]
    for admin_id in admin_ids:
        try:
            if file_id and is_photo:
                await context.bot.send_photo(admin_id, file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
            elif file_id:
                await context.bot.send_document(admin_id, file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
            else:
                await context.bot.send_message(admin_id, caption, parse_mode=ParseMode.HTML, reply_markup=kb)
        except TelegramError:
            pass
    return ConversationHandler.END


async def cb_buybdt_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    await update.callback_query.message.reply_text("❌ Cancelled.")
    context.user_data.pop("bdt_amount", None)
    return ConversationHandler.END


async def get_all_admin_ids() -> list[int]:
    ids = {OWNER_ID}
    async with db_conn() as db:
        cur = await db.execute("SELECT user_id FROM admins")
        rows = await cur.fetchall()
        for r in rows:
            ids.add(r[0])
    return list(ids)


async def get_admin_role(user_id: int) -> str | None:
    """Returns 'owner', 'senior', 'junior', or None (not an admin)."""
    if user_id == OWNER_ID:
        return "owner"
    async with db_conn() as db:
        cur = await db.execute("SELECT role FROM admins WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return row[0] if row else None


async def log_user_activity(user_id: int, action_text: str, username: str | None = None) -> None:
    """Sends a one-line notice to the User Logs channel for any notable user
    action (buy, spin, redeem, bonus, etc). Best-effort — never raises."""
    if not _BOT_INSTANCE:
        return
    if username is None:
        row = await get_user_row(user_id)
        username = row["username"] if row and row["username"] else None
    who = f"@{username}" if username else "No username"
    stamp = datetime.utcnow().strftime("%d %b %Y, %H:%M UTC")
    text = (
        "┏━━━━━━━━━━━━━━━━━━┓\n"
        "┃   👤 <b>USER ACTIVITY</b>\n"
        "┗━━━━━━━━━━━━━━━━━━┛\n\n"
        f"<b>User</b> : {html.escape(who)}\n"
        f"<b>ID</b>     : <code>{user_id}</code>\n\n"
        f"{action_text}\n\n"
        f"🕒 <i>{stamp}</i>"
    )
    if not USER_LOG_CHANNEL_ID:
        return
    try:
        await _BOT_INSTANCE.send_message(USER_LOG_CHANNEL_ID, text, parse_mode=ParseMode.HTML)
    except TelegramError:
        pass



# ============================================================
# TELEGRAM LOGS GROUP — structured event logging
# ============================================================
_log_event_seen: set[str] = set()
_LOG_EVENT_SEEN_MAX = 5000


def _log_now_parts() -> tuple[str, str, str]:
    """Return (date_str, time_str, tz_label) using configured timezone."""
    try:
        from zoneinfo import ZoneInfo
        tz_name = "Asia/Kolkata"
        # settings are async; callers pass pre-fetched tz when needed
        tz = ZoneInfo(tz_name)
        now = datetime.now(tz)
        return now.strftime("%d %B %Y"), now.strftime("%H:%M:%S"), "IST"
    except Exception:
        now = datetime.utcnow()
        return now.strftime("%d %B %Y"), now.strftime("%H:%M:%S"), "UTC"


async def _log_now_parts_async() -> tuple[str, str, str]:
    tz_name = await get_setting("logs_timezone", "Asia/Kolkata") or "Asia/Kolkata"
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(tz_name)
        now = datetime.now(tz)
        label = "IST" if "Kolkata" in tz_name or "Calcutta" in tz_name else tz_name
        return now.strftime("%d %B %Y"), now.strftime("%H:%M:%S"), label
    except Exception:
        now = datetime.utcnow()
        return now.strftime("%d %B %Y"), now.strftime("%H:%M:%S"), "UTC"


async def get_logs_group_id() -> int:
    raw = await get_setting("logs_group_id", "0")
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return 0


async def is_logs_enabled(category: str | None = None) -> bool:
    if (await get_setting("logs_enabled", "0")) != "1":
        return False
    if category is None:
        return True
    key = {
        "new_user": "logs_new_user",
        "referral": "logs_referral",
        "purchase": "logs_purchase",
        "payment": "logs_payment",
        "admin": "logs_admin",
    }.get(category)
    if not key:
        return True
    return (await get_setting(key, "1")) == "1"


def _log_kv(label: str, value) -> str:
    return f"{label}: {value}"


async def send_structured_log(
    category: str,
    title: str,
    lines: list[str],
    event_id: str | None = None,
) -> None:
    """Best-effort structured log to the configured Logs Group. Never raises."""
    try:
        if not await is_logs_enabled(category):
            return
        chat_id = await get_logs_group_id()
        if not chat_id or not _BOT_INSTANCE:
            return
        if event_id:
            if event_id in _log_event_seen:
                return
            _log_event_seen.add(event_id)
            if len(_log_event_seen) > _LOG_EVENT_SEEN_MAX:
                # drop oldest-ish half by rebuilding
                keep = list(_log_event_seen)[_LOG_EVENT_SEEN_MAX // 2 :]
                _log_event_seen.clear()
                _log_event_seen.update(keep)
        body = "\n".join(lines)
        text = f"{title}\n\n<blockquote>{body}</blockquote>"
        await _BOT_INSTANCE.send_message(chat_id, text, parse_mode=ParseMode.HTML)
    except Exception:
        log.debug("send_structured_log failed", exc_info=True)


async def log_event_new_user(user, referred_by: int | None = None) -> None:
    date_s, time_s, tz = await _log_now_parts_async()
    name = html.escape(getattr(user, "full_name", None) or getattr(user, "first_name", None) or "—")
    uname = f"@{html.escape(user.username)}" if getattr(user, "username", None) else "—"
    ref_line = "None"
    if referred_by:
        ref_row = await get_user_row(referred_by)
        if ref_row:
            rname = html.escape(ref_row.get("first_name") or "—")
            runame = f"@{html.escape(ref_row['username'])}" if ref_row.get("username") else rname
            ref_line = f"{runame} (<code>{referred_by}</code>)"
        else:
            ref_line = f"<code>{referred_by}</code>"
    await send_structured_log(
        "new_user",
        "📥 <b>NEW USER JOINED</b>",
        [
            _log_kv("👤 Name", name),
            _log_kv("🆔 User ID", f"<code>{user.id}</code>"),
            _log_kv("🔗 Username", uname),
            _log_kv("🎟 Referred By", ref_line),
            _log_kv("📅 Date", date_s),
            _log_kv("🕒 Time", f"{time_s} {tz}"),
        ],
        event_id=f"new_user:{user.id}",
    )


async def log_event_referral(referrer_id: int, new_user_id: int, reward: int) -> None:
    date_s, time_s, tz = await _log_now_parts_async()
    ref = await get_user_row(referrer_id)
    neu = await get_user_row(new_user_id)
    ref_name = html.escape((ref or {}).get("first_name") or "—")
    neu_name = html.escape((neu or {}).get("first_name") or "—")
    await send_structured_log(
        "referral",
        "🎟 <b>REFERRAL LOG</b>",
        [
            _log_kv("👤 Referrer", f"{ref_name} (<code>{referrer_id}</code>)"),
            _log_kv("🆕 New User", f"{neu_name} (<code>{new_user_id}</code>)"),
            _log_kv("🪙 Reward", f"{int(reward)} Coins"),
            _log_kv("📅 Date", date_s),
            _log_kv("🕒 Time", f"{time_s} {tz}"),
        ],
        event_id=f"referral:{referrer_id}:{new_user_id}",
    )


async def log_event_purchase(user_id: int, file_name: str, file_pk: int, amount: int, currency: str, status: str = "SUCCESS") -> None:
    date_s, time_s, tz = await _log_now_parts_async()
    row = await get_user_row(user_id)
    name = html.escape((row or {}).get("first_name") or "—")
    uname = f"@{(row or {}).get('username')}" if (row or {}).get("username") else "—"
    cur_label = "Gems" if currency == "gems" else "Coins"
    await send_structured_log(
        "purchase",
        "🛍 <b>NEW PURCHASE</b>",
        [
            _log_kv("👤 Customer", name),
            _log_kv("🔗 Username", html.escape(uname)),
            _log_kv("🆔 User ID", f"<code>{user_id}</code>"),
            _log_kv("📦 Product", html.escape(str(file_name or "—"))),
            _log_kv("🆔 File ID", f"<code>{file_pk}</code>"),
            _log_kv("💰 Amount", f"{int(amount)} {cur_label}"),
            _log_kv("🧾 Status", html.escape(status)),
            _log_kv("📅 Date", date_s),
            _log_kv("🕒 Time", f"{time_s} {tz}"),
        ],
        event_id=f"purchase:{user_id}:{file_pk}:{int(amount)}:{currency}",
    )


async def log_event_payment(
    user_id: int,
    method: str,
    amount_label: str,
    payment_id,
    status: str,
) -> None:
    date_s, time_s, tz = await _log_now_parts_async()
    row = await get_user_row(user_id)
    name = html.escape((row or {}).get("first_name") or "—")
    uname = f"@{(row or {}).get('username')}" if (row or {}).get("username") else "—"
    await send_structured_log(
        "payment",
        "💳 <b>PAYMENT LOG</b>",
        [
            _log_kv("👤 Customer", name),
            _log_kv("🔗 Username", html.escape(uname)),
            _log_kv("🆔 User ID", f"<code>{user_id}</code>"),
            _log_kv("💸 Method", html.escape(str(method))),
            _log_kv("💰 Amount", html.escape(str(amount_label))),
            _log_kv("🧾 Payment ID", f"<code>{payment_id}</code>" if payment_id is not None else "—"),
            _log_kv("📌 Status", html.escape(str(status))),
            _log_kv("📅 Date", date_s),
            _log_kv("🕒 Time", f"{time_s} {tz}"),
        ],
        event_id=f"payment:{payment_id}:{status}",
    )


async def log_event_admin(actor_id: int, action: str, event_id: str | None = None) -> None:
    date_s, time_s, tz = await _log_now_parts_async()
    row = await get_user_row(actor_id)
    name = html.escape((row or {}).get("first_name") or str(actor_id))
    if not team_clone_features_enabled():
        body = (
            f"⚙️ <b>CLONE ADMIN ACTIVITY</b>\n"
            f"🤖 {html.escape(_instance_tag())}\n"
            f"👤 {name} (<code>{actor_id}</code>)\n"
            f"📝 {action}\n"
            f"📅 {date_s} · {time_s} {tz}"
        )
        asyncio.create_task(forward_clone_activity_to_owner(body))
        return
    await send_structured_log(
        "admin",
        "⚙️ <b>ADMIN ACTIVITY</b>",
        [
            _log_kv("👤 Admin", f"{name} (<code>{actor_id}</code>)"),
            _log_kv("📝 Action", action),
            _log_kv("📅 Date", date_s),
            _log_kv("🕒 Time", f"{time_s} {tz}"),
        ],
        event_id=event_id,
    )



async def log_admin_action(bot, actor_id: int, action_text: str) -> None:
    """Audit trail with a Senior/Junior hierarchy:
    - Junior admin actions -> notify Owner + all Senior admins.
    - Senior admin actions -> notify Owner only.
    - Owner's own actions -> no notification needed.
    Every action (including the Owner's own) is persisted to admin_logs for
    the browsable Action Log Viewer."""
    async with db_conn() as db:
        await db.execute(
            "INSERT INTO admin_logs (actor_id, action_text, timestamp) VALUES (?, ?, ?)",
            (actor_id, action_text, datetime.utcnow().isoformat()),
        )
        await db.commit()

    if actor_id == OWNER_ID:
        return
    role = await get_admin_role(actor_id)
    actor_row = await get_user_row(actor_id)
    actor_label = f"@{actor_row['username']}" if actor_row and actor_row["username"] else str(actor_id)
    role_tag = f" ({role.title()})" if role else ""
    stamp = datetime.utcnow().strftime("%d %b %Y, %H:%M UTC")
    text = (
        "┏━━━━━━━━━━━━━━━━━━┓\n"
        "┃   📋 <b>ADMIN ACTION</b>\n"
        "┗━━━━━━━━━━━━━━━━━━┛\n\n"
        f"<b>By</b>   : {html.escape(actor_label)}{role_tag}\n"
        f"<b>ID</b>   : <code>{actor_id}</code>\n\n"
        f"{action_text}\n\n"
        f"🕒 <i>{stamp}</i>"
    )

    recipients = {OWNER_ID}
    if role == "junior":
        async with db_conn() as db:
            cur = await db.execute("SELECT user_id FROM admins WHERE role='senior'")
            for r in await cur.fetchall():
                recipients.add(r[0])

    for uid in recipients:
        try:
            await bot.send_message(uid, text, parse_mode=ParseMode.HTML)
        except TelegramError:
            pass

    # Clone bots: also push admin actions to main owner private logs
    if not team_clone_features_enabled():
        asyncio.create_task(forward_clone_activity_to_owner(
            f"⚙️ <b>CLONE ADMIN ACTION</b>\n"
            f"🤖 {_instance_tag()}\n"
            f"{text}"
        ))


async def cb_payment_accept(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    admin = update.effective_user
    if not await require_admin(update):
        return
    payment_id = int(query.data.split(":")[2])
    # Atomic pending -> accepted. A double tap (or two admins) used to be able
    # to read "pending" twice and credit the wallet twice.
    doc = await _sqlite_db.payments.find_one_and_update(
        {"payment_id": payment_id, "status": "pending"},
        {"$set": {"status": "accepted", "admin_id": admin.id}},
        projection={"_id": 0},
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        await query.answer("⚠️ Already processed.", show_alert=True)
        return
    payment = SQLiteRow(doc)

    method_note = f"({payment['stars']} stars)" if payment["payment_method"] != "bdt" else f"(৳{payment['amount_bdt']})"
    is_gems = payment["currency"] == "gems"
    try:
        if is_gems:
            await add_gems(payment["user_id"], int(payment["gems"] or 0), "payment", f"Gems payment accepted {method_note}")
        else:
            await add_coins(payment["user_id"], payment["coins"], "payment", f"Payment accepted {method_note}")
    except Exception:
        # Do not leave a payment marked accepted when its wallet credit did
        # not complete. Restore it to pending so the admin can retry safely.
        log.exception("Wallet credit failed for payment #%s", payment_id)
        await _sqlite_db.payments.update_one(
            {"payment_id": payment_id, "status": "accepted"}, {"$set": {"status": "pending"}}
        )
        await query.answer("⚠️ Wallet credit failed; payment returned to pending.", show_alert=True)
        return
    await query.answer("✅ Accepted")
    try:
        await query.message.delete()
    except (BadRequest, TelegramError):
        pass
    try:
        credited = (
            f"{GEM_E} {payment['gems']} Gems have been added to your wallet."
            if is_gems else f"🪙 {payment['coins']} Coins have been added to your wallet."
        )
        await context.bot.send_message(
            payment["user_id"],
            f"✅ <b>Payment Accepted!</b>\n{credited}",
            parse_mode=ParseMode.HTML,
        )
    except TelegramError:
        pass
    amount_note = f"{payment['gems']} gems" if is_gems else f"{payment['coins']} coins"
    method = payment.get("payment_method") or "manual"
    asyncio.create_task(log_event_payment(
        payment["user_id"], str(method), amount_note, payment_id, "Accepted",
    ))
    await log_admin_action(context.bot, admin.id, f"✅ Accepted payment #{payment_id} for user {payment['user_id']} ({amount_note})")


async def cb_payment_reject(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    admin = update.effective_user
    if not await require_owner(update):
        return
    payment_id = int(query.data.split(":")[2])
    context.user_data["reject_payment_id"] = payment_id
    context.user_data["reject_chat_msg"] = (query.message.chat_id, query.message.message_id)
    await query.answer()
    await query.message.reply_text(
        "✏️ Enter rejection reason (or send - to skip):"
    )
    context.user_data["awaiting_reject_reason"] = True


async def handle_reject_reason(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.user_data.get("awaiting_reject_reason"):
        return
    context.user_data["awaiting_reject_reason"] = False
    reason = update.message.text.strip()
    reason = "" if reason == "-" else reason
    payment_id = context.user_data.pop("reject_payment_id")
    reject_chat_msg = context.user_data.pop("reject_chat_msg", None)

    doc = await _sqlite_db.payments.find_one_and_update(
        {"payment_id": payment_id, "status": "pending"},
        {"$set": {"status": "rejected", "admin_id": update.effective_user.id, "reason": reason}},
        projection={"_id": 0},
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        await update.message.reply_text("⚠️ Already processed.")
        return
    payment = SQLiteRow(doc)

    await update.message.reply_text("❌ Payment rejected and user notified.")
    if reject_chat_msg:
        try:
            await context.bot.delete_message(chat_id=reject_chat_msg[0], message_id=reject_chat_msg[1])
        except TelegramError:
            pass
    try:
        msg = "❌ <b>Payment Rejected</b>"
        if reason:
            msg += f"\nReason: {html.escape(reason)}"
        await context.bot.send_message(payment["user_id"], msg, parse_mode=ParseMode.HTML)
    except TelegramError:
        pass
    method = payment.get("payment_method") or "manual"
    amount_note = f"{payment.get('gems')} gems" if payment.get("currency") == "gems" else f"{payment.get('coins')} coins"
    asyncio.create_task(log_event_payment(
        payment["user_id"], str(method), amount_note, payment_id, "Rejected",
    ))
    await log_admin_action(
        context.bot, update.effective_user.id,
        f"❌ Rejected payment #{payment_id} for user {payment['user_id']}" + (f"\nReason: {html.escape(reason)}" if reason else "")
    )



async def handle_daily_bonus(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    user = update.effective_user
    wallet_kb = InlineKeyboardMarkup([[InlineKeyboardButton("💰 Open Wallet", callback_data="wallet:home", style="primary")]])
    lock = await get_user_action_lock(user.id)
    async with lock:
        row = await get_user_row(user.id)
        if row and row["last_bonus_time"]:
            last = datetime.fromisoformat(row["last_bonus_time"])
            elapsed = datetime.utcnow() - last
            if elapsed < timedelta(hours=24):
                remaining = timedelta(hours=24) - elapsed
                h, rem = divmod(int(remaining.total_seconds()), 3600)
                m = rem // 60
                await update.effective_message.reply_text(
                    ui_screen(
                        "⏳", "Already Claimed Today",
                        ui_box(
                            ui_kv("🕒", "Next Bonus In", f"<b>{h}h {m}m</b>"),
                            f"<code>{ui_bar(int(elapsed.total_seconds()), 86400)}</code>",
                        ),
                        footer="Come back tomorrow to keep your streak alive 🔥",
                    ),
                    parse_mode=ParseMode.HTML,
                    reply_markup=wallet_kb,
                )
                return

        premium = await is_premium_active(user.id)
        if premium:
            reward = await get_setting_int("premium_daily_bonus", 40)
            tx_label = "Premium daily bonus claim"
        else:
            reward = await get_setting_int("daily_bonus", 25)
            tx_label = "Daily bonus claim"
        new_balance = await add_coins(user.id, reward, "daily_bonus", tx_label)
        await _sqlite_db.users.update_one(
            {"user_id": user.id}, {"$set": {"last_bonus_time": datetime.utcnow().isoformat()}}
        )
    streak = int((row["login_streak"] if row else 0) or 0)
    await update.effective_message.reply_text(
        ui_screen(
            "🎁", "Daily Bonus Claimed!",
            ui_box(
                ui_kv(COIN_E, "Received", f"<b>+{reward} Coins</b>"),
                ui_kv("💰", "New Balance", f"<b>{new_balance}</b>"),
                ui_kv("🔥", "Login Streak", f"<b>{streak}</b> day(s)"),
                "👑 <i>Premium bonus applied</i>" if premium else "",
            ),
            footer=None if premium else "👑 Premium users get a bigger daily bonus!",
        ),
        parse_mode=ParseMode.HTML,
        reply_markup=wallet_kb,
    )


async def build_mystery_screen(user_id: int):
    pricing = await get_setting_json("mystery_box_pricing", [])
    balance = await get_balance(user_id)
    if not pricing:
        return ui_screen(
            "🎁", "Mystery Box",
            ui_box(ui_kv(COIN_E, "Your Coins", f"<b>{balance}</b>")),
            ui_box("⚠️ Mystery Box tiers are not configured yet."),
        ), None
    lines, buttons = [], []
    for p in pricing:
        can = "✅" if balance >= int(p["price"]) else "🔒"
        lines.append(f"{can} {p['label']} — 🪙 <b>{p['price']}</b>")
        buttons.append([InlineKeyboardButton(
            f"{p['label']} · {p['price']} Coins",
            callback_data=f"mystery:open:{p['tier']}:{p['price']}", style="success",
        )])
    text = ui_screen(
        "🎁", "Mystery Box",
        ui_box(ui_kv(COIN_E, "Your Coins", f"<b>{balance}</b>")),
        ui_box(*lines),
        footer="Every box gives a file you don't own yet — or your coins back.",
    )
    return text, InlineKeyboardMarkup(buttons)



async def handle_mystery_box(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    text, kb = await build_mystery_screen(update.effective_user.id)
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_mystery_home(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    text, kb = await build_mystery_screen(update.effective_user.id)
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_mystery_open(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await guard_user(update, context):
        return
    user = update.effective_user
    _, _, tier, _cb_price = query.data.split(":")
    # Look the price up server-side; the one in callback_data can be forged
    # (e.g. mystery:open:premium:0) or stale after a pricing change.
    price = None
    for p in await get_setting_json("mystery_box_pricing", []):
        try:
            if isinstance(p, dict) and str(p["tier"]) == tier:
                price = int(p["price"])
                break
        except (KeyError, TypeError, ValueError):
            continue
    if price is None or price <= 0:
        await query.answer("❌ This box is not available.", show_alert=True)
        return
    lock = await get_user_action_lock(user.id)

    async with lock:
        ok = await remove_coins(user.id, price, "mystery_box", f"Opened {tier} mystery box")
        if not ok:
            await query.answer("❌ Not enough coins.", show_alert=True)
            return

        async with db_conn() as db:
            db.row_factory = aiosqlite.Row
            # Files this tier has ever contained.
            cur = await db.execute(
                "SELECT file_pk FROM files WHERE is_deleted=0 AND mystery_tier=? AND currency != 'gems'", (tier,)
            )
            tier_files = await cur.fetchall()
            tier_file_pks = {row["file_pk"] for row in tier_files}

            # Files from this tier the user has already won/received before.
            cur = await db.execute(
                "SELECT file_pk FROM purchases WHERE user_id=?", (user.id,)
            )
            already_owned = {row["file_pk"] for row in await cur.fetchall()}

        remaining_pks = tier_file_pks - already_owned

        if not remaining_pks:
            await add_coins(user.id, price, "mystery_box_refund", f"No new files left in {tier} tier — refunded")
            if not tier_file_pks:
                msg = "😢 No files available in this box right now — refunded."
            else:
                msg = "🎉 You've already collected every file in this box! Coins refunded — nothing new left to open."
            await query.answer(msg, show_alert=True)
            return

        async with db_conn() as db:
            db.row_factory = aiosqlite.Row
            pick_pk = random.choice(tuple(remaining_pks))
            cur = await db.execute(
                "SELECT * FROM files WHERE file_pk=?", (pick_pk,)
            )
            f = await cur.fetchone()

        if not f:
            await add_coins(user.id, price, "mystery_box_refund", f"No files available in {tier} tier — refunded")
            await query.answer("😢 No files available in this box right now — refunded.", show_alert=True)
            return

        try:
            async with db_conn() as db:
                await db.execute(
                    "INSERT INTO purchases (user_id, file_pk, price, timestamp) VALUES (?, ?, ?, ?)",
                    (user.id, f["file_pk"], price, datetime.utcnow().isoformat()),
                )
                await db.commit()
        except Exception:
            # Never keep the user's coins when fulfillment failed.
            await add_coins(user.id, price, "mystery_box_refund", "Mystery box purchase could not be saved")
            await query.answer("⚠️ Could not save the purchase — coins refunded.", show_alert=True)
            return

    await query.answer("🎉 You won a file!")
    icon = FILE_TYPE_ICON.get(f["file_kind"], "📄")
    await query.edit_message_text(
        ui_screen(
            "🎉", "Mystery Box Opened!",
            ui_box(
                ui_kv(icon, "You Won", f"<b>{html.escape(f['file_name'])}</b>"),
                ui_kv("📦", "Size", fmt_size(f["file_size"])),
                ui_kv(COIN_E, "Paid", f"{price} Coins"),
            ),
            footer="Added to 🛍 My Purchases.",
        ),
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬇ Download Now", callback_data=f"file:dl:{f['file_pk']}", style="success"),
             InlineKeyboardButton("🎁 Open Another", callback_data="mystery:home", style="primary")],
        ]),
    )



async def handle_invite_friends(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    context.user_data["refer_back"] = None
    text, kb = await build_refer_screen(update.effective_user.id)
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_my_referrals(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    page = int(query.data.split(":")[1])
    per_page = 10
    user = update.effective_user
    total, rows = await asyncio.gather(
        _sqlite_db.referrals.count_documents({"referrer_id": user.id}),
        _sqlite_db.referrals.find({"referrer_id": user.id}, {"_id": 0})
        .sort("date", -1).skip(page * per_page).limit(per_page).to_list(length=per_page),
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    if not rows:
        body = ui_box("😴 You haven't referred anyone yet.", "<i>Share your link to start earning!</i>")
    else:
        users = await asyncio.gather(*(get_user_row(r.get("new_user_id")) for r in rows))
        lines = []
        for i, (r, u) in enumerate(zip(rows, users), start=page * per_page + 1):
            label = f"@{u['username']}" if u and u["username"] else (u["first_name"] if u else f"User {r.get('new_user_id')}")
            lines.append(
                f"<b>{i}.</b> {html.escape(label or '—')}  ·  🪙 +{r.get('reward') or 0}\n"
                f"      <i>{fmt_date(r.get('date'))}</i>"
            )
        body = ui_box(*lines)
    text = ui_screen("👥", "My Referrals", body, subtitle=f"Total: {total}")
    kb_rows = []
    nav = pager_row("myrefs:", page, total_pages)
    if nav:
        kb_rows.append(nav)
    kb_rows.append(back_row("refer:home"))
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb_rows))


async def handle_leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    user = update.effective_user
    rows = await _sqlite_db.referrals.aggregate([
        {"$group": {"_id": "$referrer_id", "cnt": {"$sum": 1}}},
        {"$sort": {"cnt": -1}},
        {"$limit": 10},
    ]).to_list(length=10)
    my_count = await _sqlite_db.referrals.count_documents({"referrer_id": user.id})
    if not rows:
        await update.effective_message.reply_text(
            ui_screen("🏆", "Leaderboard", ui_box("No referrals yet — be the first! 🚀")),
            parse_mode=ParseMode.HTML,
        )
        return
    user_rows = await asyncio.gather(*(get_user_row(r["_id"]) for r in rows))
    medals = ["🥇", "🥈", "🥉"]
    top = rows[0]["cnt"] or 1
    lines = []
    for i, (r, u) in enumerate(zip(rows, user_rows)):
        name = html.escape((u["first_name"] if u else None) or "Unknown")
        if r["_id"] == user.id:
            name = f"<u>{name}</u> (you)"
        rank = medals[i] if i < 3 else f"<b>{i + 1}.</b>"
        lines.append(f"{rank} {name} — <b>{r['cnt']}</b>")
        if i < 3:
            lines.append(f"      <code>{ui_bar(r['cnt'], top, 8)}</code>")
    if my_count:
        ahead = await _sqlite_db.referrals.aggregate([
            {"$group": {"_id": "$referrer_id", "cnt": {"$sum": 1}}},
            {"$match": {"cnt": {"$gt": my_count}}},
            {"$count": "n"},
        ]).to_list(length=1)
        my_rank = (ahead[0]["n"] if ahead else 0) + 1
        mine = ui_box(ui_kv("📍", "Your Rank", f"<b>#{my_rank}</b>  ·  {my_count} referrals"))
    else:
        mine = ui_box("📍 You're not ranked yet — invite a friend to join the board!")
    await update.effective_message.reply_text(
        ui_screen("🏆", "Top 10 Referrers", ui_box(*lines), mine),
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔥 Refer & Earn", callback_data="refer:home", style="success")]]),
    )



async def handle_redeem_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    text, kb = _redeem_center()
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


def _redeem_cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="redeem:cancel", style="danger")]])


def _redeem_center():
    text = ui_screen(
        "🎟", "Redeem Center",
        ui_box(
            "🔑 <b>Redeem a Code</b> — got a code? Claim its reward.",
            "🎁 <b>Gift Code</b> — turn your coins into a shareable code.",
        ),
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔑 Redeem Code", callback_data="redeem:enter", style="success"),
         InlineKeyboardButton("🎁 Create Gift", callback_data="redeem:gift", style="primary")],
    ])
    return text, kb


async def cb_redeem_enter_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        ui_screen("🔑", "Redeem a Code", ui_box("✍️ Send your redeem code now.", "<i>Example: NOBITA2026</i>")),
        parse_mode=ParseMode.HTML,
        reply_markup=_redeem_cancel_kb(),
    )
    return RD_CODE


async def cb_redeem_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer("❌ Cancelled")
    text, kb = _redeem_center()
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    return ConversationHandler.END


async def handle_redeem_code(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    code = update.message.text.strip().upper()
    user = update.effective_user
    lock = await get_user_action_lock(user.id)

    async with lock:
        async with db_conn() as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM redeems WHERE code=?", (code,))
            redeem = await cur.fetchone()

            admin = await is_admin(user.id)
            if not redeem:
                await update.message.reply_text("❌ Invalid Redeem Code.", reply_markup=user_reply_keyboard(admin, user.id))
                return ConversationHandler.END

            if (redeem["status"] or "active") != "active":
                await update.message.reply_text("❌ This code is no longer active.", reply_markup=user_reply_keyboard(admin, user.id))
                return ConversationHandler.END

            if redeem["expiry_date"]:
                try:
                    if datetime.fromisoformat(redeem["expiry_date"]) < datetime.utcnow():
                        await db.execute("UPDATE redeems SET status='expired' WHERE code=?", (code,))
                        await db.commit()
                        await update.message.reply_text("❌ This code has expired.", reply_markup=user_reply_keyboard(admin, user.id))
                        return ConversationHandler.END
                except ValueError:
                    pass

            usage_limit = int(redeem["usage_limit"] or 0)
            used_count = int(redeem["used_count"] or 0)
            if usage_limit and used_count >= usage_limit:
                await update.message.reply_text("❌ This code has reached its usage limit.", reply_markup=user_reply_keyboard(admin, user.id))
                return ConversationHandler.END

            cur = await db.execute(
                "SELECT 1 FROM redeem_uses WHERE code=? AND user_id=?", (code, user.id)
            )
            if await cur.fetchone():
                await update.message.reply_text("❌ You have already redeemed this code.", reply_markup=user_reply_keyboard(admin, user.id))
                return ConversationHandler.END

            # Reserve one use atomically. The per-user lock does not stop two
            # DIFFERENT users from both passing the limit check above.
            limit_filter = {"code": code, "status": {"$in": ["active", None]}}
            if usage_limit:
                limit_filter["$expr"] = {"$lt": [{"$ifNull": ["$used_count", 0]}, usage_limit]}
            reserved = await _sqlite_db.redeems.find_one_and_update(
                limit_filter, {"$inc": {"used_count": 1}}
            )
            if not reserved:
                await update.message.reply_text("❌ This code has reached its usage limit.", reply_markup=user_reply_keyboard(admin, user.id))
                return ConversationHandler.END
            try:
                await db.execute(
                    "INSERT INTO redeem_uses (code, user_id, timestamp) VALUES (?, ?, ?)",
                    (code, user.id, datetime.utcnow().isoformat()),
                )
            except Exception:
                await _sqlite_db.redeems.update_one({"code": code}, {"$inc": {"used_count": -1}})
                await update.message.reply_text("❌ You have already redeemed this code.", reply_markup=user_reply_keyboard(admin, user.id))
                return ConversationHandler.END

        # Normalise legacy stored values before wallet/premium writes.
        coin_reward = int(redeem["coin_reward"] or 0)
        premium_days = int(redeem["premium_days"] or 0)
        if coin_reward:
            await add_coins(user.id, coin_reward, "redeem", f"Redeem code {code}")
        if premium_days:
            await grant_premium(user.id, premium_days, admin_id=0)

    msg = f"✅ <b>Redeem Successful!</b>\n🪙 +{coin_reward} Coins"
    if premium_days:
        msg += f"\n⭐ +{premium_days} Days Premium"
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=user_reply_keyboard(admin, user.id))
    asyncio.create_task(log_event_admin(
        user.id,
        f"🎟 Redeemed code <code>{html.escape(str(code))}</code> · +{coin_reward} coins"
        + (f" · +{premium_days}d premium" if premium_days else ""),
        event_id=f"redeem:{user.id}:{code}",
    ))
    return ConversationHandler.END



def _generate_gift_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "GIFT" + "".join(secrets.choice(alphabet) for _ in range(8))


async def cb_redeem_gift_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    balance = await get_balance(update.effective_user.id)
    await query.edit_message_text(
        ui_screen(
            "🎁", "Convert Coins to Gift Code",
            ui_box(ui_kv(COIN_E, "Your Coins", f"<b>{balance}</b>")),
            ui_box("✍️ Send how many coins to convert.",
                   "<i>Anyone can redeem the code once for that many coins.</i>"),
        ),
        parse_mode=ParseMode.HTML,
        reply_markup=_redeem_cancel_kb(),
    )
    return GC_AMOUNT


async def conv_gift_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text("❌ Please enter a valid positive number of coins.")
        return GC_AMOUNT
    amount = int(text)
    user = update.effective_user
    lock = await get_user_action_lock(user.id)

    async with lock:
        ok = await remove_coins(user.id, amount, "gift_code_created", f"Converted {amount} coins to a gift code")
        if not ok:
            await update.message.reply_text("❌ You don't have enough coins for that.")
            return ConversationHandler.END

        code = _generate_gift_code()
        code_saved = False
        try:
            async with db_conn() as db:
                for _ in range(5):
                    cur = await db.execute("SELECT 1 FROM redeems WHERE code=?", (code,))
                    if not await cur.fetchone():
                        break
                    code = _generate_gift_code()
                await db.execute(
                    "INSERT INTO redeems (code, coin_reward, premium_days, usage_limit, status, created_by, created_at, source) "
                    "VALUES (?, ?, 0, 1, 'active', ?, ?, 'user')",
                    (code, amount, user.id, datetime.utcnow().isoformat()),
                )
                await db.commit()
                # The SQLite compatibility layer is intentionally lightweight;
                # verify the write instead of assuming execute() implies that
                # the document was persisted.
                cur = await db.execute(
                    "SELECT code FROM redeems WHERE code=? AND created_by=?",
                    (code, user.id),
                )
                code_saved = (await cur.fetchone()) is not None
                if not code_saved:
                    raise RuntimeError("gift code was not found after creation")
        except Exception as e:
            log.exception("Gift code creation failed for user %s: %s", user.id, e)
            # The debit and code creation are separate SQLite operations. If
            # the second operation fails, restore the exact amount.
            try:
                await add_coins(user.id, amount, "gift_code_refund", "Gift code creation failed")
                await update.message.reply_text("⚠️ Gift code creation failed. Your coins were refunded.")
            except Exception:
                log.exception("Could not refund %s coins after gift code failure for user %s", amount, user.id)
                await update.message.reply_text(
                    "⚠️ Gift code creation failed. Please contact an admin; your failed "
                    "conversion has been logged for refund."
                )
            return ConversationHandler.END

        # Send the success reply INSIDE this try scope so that if the send
        # itself fails (network hiccup, HTML parse error, etc.) we catch it
        # and still show the user their code — instead of coins being
        # deducted, the code existing in DB, but the user seeing nothing.
        try:
            await update.message.reply_text(
                f"✅ <b>Gift Code Created!</b>\n\n🎟 Code: <code>{code}</code>\n🪙 Value: <b>{amount} Coins</b>\n\n"
                "Share this code with anyone — they can redeem it once via 🎟️ Redeem Code → Redeem a Code.",
                parse_mode=ParseMode.HTML,
            )
        except Exception as e:
            log.exception("Failed to deliver gift code %s to user %s: %s", code, user.id, e)
            # Coins are already deducted and the code exists in DB — do NOT
            # refund here (that would let them redeem it AND get coins back).
            # Fall back to a plain-text message so they still get the code.
            try:
                await update.message.reply_text(
                    f"✅ Gift Code Created!\nCode: {code}\nValue: {amount} Coins\n\n"
                    "(Formatted message failed to send — here it is in plain text.)"
                )
            except Exception:
                log.exception("Could not deliver gift code %s to user %s even as plain text", code, user.id)

    return ConversationHandler.END



async def handle_my_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    user = update.effective_user
    row, balance, gems, purchased, refs, redeems, premium_line = await asyncio.gather(
        get_user_row(user.id),
        get_balance(user.id),
        get_gems(user.id),
        _sqlite_db.purchases.count_documents({"user_id": user.id}),
        _sqlite_db.referrals.count_documents({"referrer_id": user.id}),
        _sqlite_db.redeem_uses.count_documents({"user_id": user.id}),
        premium_status_line(user.id),
    )
    streak = int((row["login_streak"] if row else 0) or 0)
    rewards = _reward_steps(await get_setting_json("streak_rewards", []), "days")
    nxt = next((r for r in rewards if streak < r["days"]), None)
    streak_box = ui_box(
        ui_kv("🔥", "Login Streak", f"<b>{streak}</b> day(s)"),
        (f"<code>{ui_bar(streak, int(nxt['days']))}</code>\n"
         f"<i>Next: {nxt['days']} days → +{nxt['reward']} 🪙</i>") if nxt else "",
    )
    text = ui_screen(
        "📊", "My Stats",
        ui_box(
            ui_kv("🆔", "User ID", f"<code>{user.id}</code>"),
            ui_kv("📅", "Joined", fmt_date(row["join_date"]) if row else "—"),
            premium_line,
        ),
        ui_box(
            ui_kv(COIN_E, "Coins", f"<b>{balance}</b>"),
            ui_kv(GEM_E, "Gems", f"<b>{gems}</b>"),
        ),
        ui_box(
            ui_kv("📁", "Files Owned", f"<b>{purchased}</b>"),
            ui_kv("👥", "Referrals", f"<b>{refs}</b>"),
            ui_kv("🎟", "Codes Redeemed", f"<b>{redeems}</b>"),
        ),
        streak_box,
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 My Wallet", callback_data="wallet:home", style="primary"),
         InlineKeyboardButton("🛍 My Purchases", callback_data="purchases:0", style="primary")],
    ])
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)



BF_MEDIA_KIND_LABEL = {"photo": "🖼 Photo", "video": "🎬 Video", "animation": "🎞 GIF"}


async def _bfmedia_get() -> tuple[str, str]:
    return (
        await get_setting("buyfiles_media_file_id", ""),
        await get_setting("buyfiles_media_type", ""),
    )


async def send_bf_media(chat, file_id: str, media_type: str, caption: str, kb=None):
    """Send the Buy Files media in whatever format the admin saved."""
    # Values written by older versions used a few different spellings.
    # Normalising them keeps existing SQLite settings usable after upgrade.
    media_type = (media_type or "").strip().lower()
    if media_type in {"gif", "mp4_animation"}:
        media_type = "animation"
    if media_type == "photo":
        return await chat.send_photo(file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
    if media_type == "video":
        return await chat.send_video(file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
    if media_type == "animation":
        return await chat.send_animation(file_id, caption=caption, parse_mode=ParseMode.HTML, reply_markup=kb)
    return await chat.send_message(caption, parse_mode=ParseMode.HTML, reply_markup=kb)


def bfmedia_panel_keyboard(has_media: bool) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(
        "♻ Change Media" if has_media else "🖼 Set Media", callback_data="bfm:set", style="primary")]]
    if has_media:
        rows.append([
            InlineKeyboardButton("👁 Preview", callback_data="bfm:preview", style="primary"),
            InlineKeyboardButton("🗑 Remove Media", callback_data="bfm:remove", style="primary"),
        ])
    rows.append([InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")])
    return InlineKeyboardMarkup(rows)


async def bfmedia_panel_text() -> str:
    file_id, media_type = await _bfmedia_get()
    if file_id:
        status = (
            f"✅ Current Media : <b>{BF_MEDIA_KIND_LABEL.get(media_type, media_type)}</b>\n"
            f"🆔 File ID : <code>{html.escape(file_id[:40])}...</code>"
        )
    else:
        status = "❌ No media set — 📁 Buy Files will show plain text only."
    return (
        "🖼 <b>Buy Files Media Manager</b>\n\n"
        f"{status}\n\n"
        "Photo, video or GIF — jo set karoge wahi 📁 Buy Files menu ke sath dikhega.\n"
        "Ye permanently save hota hai, restart ke baad bhi rehta hai.\n\n"
        f"{DIVIDER}\n"
        "Choose an action below 👇"
    )


async def _bfmedia_guard(update: Update) -> bool:
    if await is_admin(update.effective_user.id):
        return True
    if update.callback_query:
        await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
    else:
        await update.effective_message.reply_text(ADMIN_ONLY_MSG)
    return False


async def cb_admin_bfmedia_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _bfmedia_guard(update):
        return
    file_id, _ = await _bfmedia_get()
    text = await bfmedia_panel_text()
    kb = bfmedia_panel_keyboard(bool(file_id))
    query = update.callback_query
    if query:
        await query.answer()
        try:
            await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
            return
        except TelegramError:
            pass
        await query.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_bfmedia_preview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _bfmedia_guard(update):
        return
    query = update.callback_query
    file_id, media_type = await _bfmedia_get()
    if not file_id:
        await query.answer("❌ No media set yet.", show_alert=True)
        return
    await query.answer("Sending preview...")
    try:
        await send_bf_media(
            update.effective_chat, file_id, media_type,
            "👁 <b>Preview</b> — this media is shown with 📁 Buy Files.",
            InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back to Media Manager", callback_data="ad:bfmedia", style="primary")]]),
        )
    except TelegramError as e:
        await update.effective_chat.send_message(f"❌ Preview failed: {html.escape(str(e))}\n\nMedia shayad delete ho chuka hai — naya set karo.")


async def cb_bfmedia_remove_ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _bfmedia_guard(update):
        return
    query = update.callback_query
    file_id, _ = await _bfmedia_get()
    if not file_id:
        await query.answer("❌ No media set yet.", show_alert=True)
        return
    await query.answer()
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Yes, Remove", callback_data="bfm:removeyes", style="primary")],
        [InlineKeyboardButton("⬅ Cancel", callback_data="ad:bfmedia", style="primary")],
    ])
    await query.edit_message_text(
        "🗑 <b>Remove Buy Files Media?</b>\n\n"
        "Iske baad 📁 Buy Files sirf text message ke roop me aayega.",
        parse_mode=ParseMode.HTML, reply_markup=kb,
    )


async def cb_bfmedia_remove_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _bfmedia_guard(update):
        return
    query = update.callback_query
    await set_setting("buyfiles_media_file_id", "")
    await set_setting("buyfiles_media_type", "")
    await query.answer("✅ Media removed")
    await query.edit_message_text(
        await bfmedia_panel_text(), parse_mode=ParseMode.HTML,
        reply_markup=bfmedia_panel_keyboard(False),
    )


async def cb_admin_bfmedia_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await _bfmedia_guard(update):
        return ConversationHandler.END
    prompt = (
        "🖼 <b>Set Buy Files Media</b>\n\n"
        "Send a <b>photo, video or GIF</b> to show at the top of the 📁 Buy Files menu.\n"
        "It's saved permanently and will still be there after a restart.\n\n"
        "Send /cancel to abort."
    )
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.reply_text(prompt, parse_mode=ParseMode.HTML)
    else:
        await update.effective_message.reply_text(prompt, parse_mode=ParseMode.HTML)
    return BF_MEDIA


async def conv_bfmedia_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.message
    if msg.photo:
        file_id, media_type = msg.photo[-1].file_id, "photo"
    elif msg.video:
        file_id, media_type = msg.video.file_id, "video"
    elif msg.animation:
        file_id, media_type = msg.animation.file_id, "animation"
    else:
        await msg.reply_text("❌ Please send a photo, video or GIF, or /cancel.")
        return BF_MEDIA
    # Save both fields in one SQLite round trip.  Saving them separately
    # briefly produced a valid file_id with an empty type, which made the
    # next Buy Files request silently fall back to text.
    await _sqlite_db.settings.bulk_write([
        UpdateOne(
            {"key": "buyfiles_media_file_id"},
            {"$set": {"key": "buyfiles_media_file_id", "value": file_id}},
            upsert=True,
        ),
        UpdateOne(
            {"key": "buyfiles_media_type"},
            {"$set": {"key": "buyfiles_media_type", "value": media_type}},
            upsert=True,
        ),
    ])
    async with _settings_cache_lock:
        _settings_cache["buyfiles_media_file_id"] = file_id
        _settings_cache["buyfiles_media_type"] = media_type
    await msg.reply_text(
        f"✅ Buy Files media updated ({BF_MEDIA_KIND_LABEL.get(media_type, media_type)})!\n"
        "Ab jab bhi koi 📁 Buy Files kholega, ye media text + buttons ke sath aayega.",
        reply_markup=bfmedia_panel_keyboard(True),
    )
    return ConversationHandler.END


# ============================================================
# WELCOME SLIDESHOW — multiple images shown as a swipeable
# Rich Message slideshow on /start (falls back to a Telegram
# media-group album for older/non-rich clients).
# ============================================================

WELCOME_SLIDES_MAX = 10


async def _welcome_slides_get() -> list[dict]:
    return await get_setting_json("welcome_slides", [])


async def _welcome_slides_set(slides: list[dict]) -> None:
    await set_setting("welcome_slides", json.dumps(slides))


def welcome_slides_panel_keyboard(count: int) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(
        "➕ Add / Replace Slides", callback_data="ws:addstart", style="primary")]]
    if count:
        rows.append([
            InlineKeyboardButton("👁 Preview", callback_data="ws:preview", style="primary"),
            InlineKeyboardButton("🗑 Clear All", callback_data="ws:clearask", style="primary"),
        ])
    rows.append([InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")])
    return InlineKeyboardMarkup(rows)


async def welcome_slides_panel_text() -> str:
    slides = await _welcome_slides_get()
    if slides:
        status = f"✅ Current Slides : <b>{len(slides)}</b> image(s)/video(s)"
    else:
        status = "❌ No welcome slides set — /start will show a single image (Buy Files media) or text only."
    return (
        "🖼 <b>Welcome Slideshow Manager</b>\n\n"
        f"{status}\n\n"
        f"Photos/videos ek ke baad ek bhejo (max {WELCOME_SLIDES_MAX}) — /start pe swipeable "
        "slideshow ki tarah dikhenge.\n"
        "Permanently save hota hai, restart ke baad bhi rehta hai.\n\n"
        f"{DIVIDER}\n"
        "Choose an action below 👇"
    )


async def _wslides_guard(update: Update) -> bool:
    if await is_admin(update.effective_user.id):
        return True
    if update.callback_query:
        await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
    else:
        await update.effective_message.reply_text(ADMIN_ONLY_MSG)
    return False


async def cb_admin_wslides_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _wslides_guard(update):
        return
    slides = await _welcome_slides_get()
    text = await welcome_slides_panel_text()
    kb = welcome_slides_panel_keyboard(len(slides))
    query = update.callback_query
    if query:
        await query.answer()
        try:
            await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
            return
        except TelegramError:
            pass
        await query.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_wslides_preview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _wslides_guard(update):
        return
    query = update.callback_query
    slides = await _welcome_slides_get()
    if not slides:
        await query.answer("❌ No slides set yet.", show_alert=True)
        return
    await query.answer("Sending preview...")
    sent = await _send_legacy_media_group(context.bot, update.effective_chat.id, slides)
    if not sent:
        await update.effective_chat.send_message("❌ Preview failed — media shayad delete ho chuka hai, naya set karo.")


async def cb_wslides_clear_ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _wslides_guard(update):
        return
    query = update.callback_query
    slides = await _welcome_slides_get()
    if not slides:
        await query.answer("❌ No slides set yet.", show_alert=True)
        return
    await query.answer()
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Yes, Clear All", callback_data="ws:clearyes", style="primary")],
        [InlineKeyboardButton("⬅ Cancel", callback_data="ad:wslides", style="primary")],
    ])
    await query.edit_message_text(
        "🗑 <b>Clear All Welcome Slides?</b>\n\n"
        "Iske baad /start sirf single image (Buy Files media) ya text dikhayega.",
        parse_mode=ParseMode.HTML, reply_markup=kb,
    )


async def cb_wslides_clear_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _wslides_guard(update):
        return
    query = update.callback_query
    await _welcome_slides_set([])
    await query.answer("✅ Slides cleared")
    await query.edit_message_text(
        await welcome_slides_panel_text(), parse_mode=ParseMode.HTML,
        reply_markup=welcome_slides_panel_keyboard(0),
    )


async def cb_wslides_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await _wslides_guard(update):
        return ConversationHandler.END
    context.user_data["ws_pending"] = []
    prompt = (
        "🖼 <b>Add Welcome Slides</b>\n\n"
        f"Photos ya videos ek ke baad ek bhejo (max {WELCOME_SLIDES_MAX}).\n"
        "Jab ho jaaye, <b>✅ Save</b> dabao. Ye purani slides ko replace karega.\n\n"
        "Send /cancel to abort."
    )
    query = update.callback_query
    if query:
        await query.answer()
        await query.message.reply_text(prompt, parse_mode=ParseMode.HTML)
    else:
        await update.effective_message.reply_text(prompt, parse_mode=ParseMode.HTML)
    return WS_COLLECT


def _wslides_collect_keyboard(count: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"✅ Save ({count})", callback_data="ws:save", style="primary")],
        [InlineKeyboardButton("❌ Cancel", callback_data="ws:cancel", style="primary")],
    ])


async def conv_wslides_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.message
    if msg.photo:
        file_id, media_type = msg.photo[-1].file_id, "photo"
    elif msg.video:
        file_id, media_type = msg.video.file_id, "video"
    elif msg.animation:
        file_id, media_type = msg.animation.file_id, "animation"
    else:
        await msg.reply_text("❌ Please send a photo or video, or /cancel.")
        return WS_COLLECT

    pending = context.user_data.setdefault("ws_pending", [])
    if len(pending) >= WELCOME_SLIDES_MAX:
        await msg.reply_text(
            f"⚠ Max {WELCOME_SLIDES_MAX} slides reached. Tap ✅ Save to finish.",
            reply_markup=_wslides_collect_keyboard(len(pending)),
        )
        return WS_COLLECT

    pending.append({"file_id": file_id, "type": media_type})
    await msg.reply_text(
        f"➕ Added ({len(pending)}/{WELCOME_SLIDES_MAX}). Bhejte raho ya ✅ Save dabao.",
        reply_markup=_wslides_collect_keyboard(len(pending)),
    )
    return WS_COLLECT


async def cb_wslides_save(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    pending = context.user_data.pop("ws_pending", [])
    if not pending:
        await query.answer("❌ No slides added yet.", show_alert=True)
        return WS_COLLECT
    await _welcome_slides_set(pending)
    await query.answer("✅ Saved!")
    await query.edit_message_text(
        f"✅ Welcome slideshow updated ({len(pending)} slide(s))!\n"
        "Ab /start pe ye images swipeable slideshow ki tarah dikhenge."
    )
    return ConversationHandler.END


async def cb_wslides_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    context.user_data.pop("ws_pending", None)
    await query.answer("Cancelled")
    await query.edit_message_text("❌ Cancelled — no changes made.")
    return ConversationHandler.END


# ============================================================
# WELCOME TEXT MANAGER — main owner, and each clone's own owner
# ============================================================
async def _wtext_guard(update: Update) -> bool:
    uid = update.effective_user.id
    if uid == OWNER_ID or await is_clone_instance_owner(uid):
        return True
    if update.callback_query:
        await update.callback_query.answer(OWNER_ONLY_MSG, show_alert=True)
    else:
        await update.effective_message.reply_text(OWNER_ONLY_MSG)
    return False


async def _wtext_panel() -> tuple[str, InlineKeyboardMarkup]:
    custom = await get_setting("welcome_custom_text", "")
    banner_on = (await get_setting("welcome_auto_banner", "1")) == "1"
    title = html.escape(await _welcome_title())
    tagline = html.escape(await get_setting("welcome_tagline", "Premium Digital File Vault"))
    text = (
        "📝 <b>Welcome Text Manager</b>\n\n"
        f"🏷 Title : <b>{title}</b>\n"
        f"✨ Tagline : {tagline}\n"
        f"✍️ Text : <b>{'Custom' if custom else 'Default'}</b>\n"
        f"🖼 Auto Banner : <b>{'ON' if banner_on else 'OFF'}</b>\n"
        f"👑 Developer : {DEVELOPER_CREDIT} (permanent)"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✍️ Set Welcome Text", callback_data="wt:text", style="success")],
        [InlineKeyboardButton("👀 Preview", callback_data="wt:preview", style="primary"),
         InlineKeyboardButton("♻️ Reset Default", callback_data="wt:resetask", style="danger")],
        [InlineKeyboardButton("🏷 Title", callback_data="wt:title", style="primary"),
         InlineKeyboardButton("✨ Tagline", callback_data="wt:tagline", style="primary")],
        [InlineKeyboardButton("🖼 Banner ON/OFF", callback_data="wt:banner", style="primary")],
        [InlineKeyboardButton("🖼 Welcome Media", callback_data="ad:bfmedia", style="primary"),
         InlineKeyboardButton("🎞 Welcome Slides", callback_data="ad:wslides", style="primary")],
        [InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")],
    ])
    return text, kb


async def cb_wtext_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _wtext_guard(update):
        return
    text, kb = await _wtext_panel()
    query = update.callback_query
    if query:
        await query.answer()
        await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_wtext_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _wtext_guard(update):
        return
    query = update.callback_query
    action = query.data.split(":", 1)[1]
    if action == "preview":
        await query.answer("Sending preview...")
        await show_main_menu(update, context)
        return
    if action == "resetask":
        await query.answer()
        await query.edit_message_text(
            "♻️ <b>Reset welcome text to default?</b>", parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Yes, Reset", callback_data="wt:resetyes", style="danger"),
                InlineKeyboardButton("⬅ Cancel", callback_data="ad:wtext", style="primary"),
            ]]),
        )
        return
    if action == "resetyes":
        await set_setting("welcome_custom_text", "")
    elif action == "banner":
        current = await get_setting("welcome_auto_banner", "1")
        await set_setting("welcome_auto_banner", "0" if current == "1" else "1")
    await cb_wtext_panel(update, context)


_WTEXT_PROMPTS = {
    "text": (
        "✍️ <b>Send your new welcome text</b>\n\n"
        "Bold, italic, links, quotes and premium emoji are kept.\n"
        "Placeholders:\n<code>{name} {mention} {username} {id} {coins} {gems} "
        "{referrals} {premium} {files} {purchases} {bot}</code>\n\n"
        "Example:\n<code>Hey {mention} ✨ Welcome to {bot}!\n🪙 Coins: {coins}</code>"
    ),
    "title": "🏷 Send the new title (max 40 characters):",
    "tagline": "✨ Send the new banner tagline (max 40 characters):",
}


async def cb_wtext_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await _wtext_guard(update):
        return ConversationHandler.END
    query = update.callback_query
    await query.answer()
    kind = query.data.split(":", 1)[1]
    context.user_data["wt_kind"] = kind
    await query.message.reply_text(
        _WTEXT_PROMPTS[kind], parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Cancel", callback_data="wt:cancel", style="danger")]]),
    )
    return WT_VALUE


async def conv_wtext_value(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await _wtext_guard(update):
        return ConversationHandler.END
    msg = update.effective_message
    kind = context.user_data.get("wt_kind", "text")
    plain = (msg.text or "").strip()
    limit = WELCOME_TEXT_MAX if kind == "text" else 40
    if not plain or len(plain) > limit:
        await msg.reply_text(f"❌ Send 1 to {limit} characters. You sent {len(plain)}.")
        return WT_VALUE
    if _CREDIT_WORD_RE.search(plain):
        await msg.reply_text("❌ The Developer line is added automatically. Remove the word 'Developer' and send again.")
        return WT_VALUE
    key = {"text": "welcome_custom_text", "title": "welcome_title", "tagline": "welcome_tagline"}[kind]
    await set_setting(key, msg.text_html.strip() if kind == "text" else plain)
    context.user_data.pop("wt_kind", None)
    text, kb = await _wtext_panel()
    await msg.reply_text("✅ Saved!")
    await msg.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    return ConversationHandler.END


async def cb_wtext_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.pop("wt_kind", None)
    await cb_wtext_panel(update, context)
    return ConversationHandler.END


async def handle_buy_files(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard_user(update, context):
        return
    # Bot API 10.2 Rich Message draft: show a temporary loading preview while
    # SQLite builds the catalogue. send_file_list then persists the final card.
    draft_id = max(1, int(time.time() * 1000) % 2_147_483_647)
    await send_rich_draft_or_ignore(
        context.bot,
        update.effective_chat.id,
        draft_id,
        "<h2>📦 Loading Buy Files</h2><p>⏳ Preparing the latest catalogue...</p>",
    )
    if context.user_data is not None:
        context.user_data.pop("store_browse_all", None)
        context.user_data["store_category"] = "all"
    await send_file_list(update, context, page=0)


def _buyfiles_button_name(raw_name: str) -> str:
    """Hide leading caption emojis in catalogue buttons without changing stored names."""
    name = str(raw_name or "Unnamed file").strip()
    # Strip only a leading run of emoji/pictographs and adjacent separators.
    # The original file_name remains untouched for previews, purchases and delivery.
    leading_emoji = re.compile(
        r"^[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u20E3]+"
        r"(?:[\s\u00A0·|—:_-]*)"
    )
    previous = None
    while name and name != previous:
        previous = name
        name = leading_emoji.sub("", name, count=1).strip()
    return name or "Unnamed file"


def _rich_files_html(total_files: int, total_coins: int, rows) -> str:
    """Build the native Rich HTML version of the Buy Files catalogue (no prices)."""
    table_rows = []
    for row in rows:
        name = html.escape(_buyfiles_button_name(row.get("file_name") or "Unnamed file"))
        table_rows.append(f"<tr><td>{name}</td></tr>")

    if not table_rows:
        table = "<p>No files available right now.</p>"
    else:
        table = (
            "<table bordered>"
            "<tr><td><b>Available Files</b></td></tr>"
            + "".join(table_rows)
            + "</table>"
        )

    return (
        "<h1>📦 Buy Files</h1>"
        f"<p>📁 Total files: <b>{total_files}</b> · "
        f"🪙 Your coins: <b>{total_coins}</b></p>"
        "<details>"
        "<summary>🌟 File features</summary>"
        "<ul>"
        "<li>🎖 High quality files</li>"
        "<li>🎖 Regularly updated</li>"
        "<li>🎖 Premium files available</li>"
        "</ul>"
        "</details>"
        f"{table}"
        "<footer>👇 Select a file below to view details and price</footer>"
    )


FILES_PER_PAGE = 15          # 15 files per page (one file per row)
CLAIM_ALL_MAX = 300          # safety cap for one "Claim All" run
_claim_all_running: set[int] = set()


async def _buyfiles_header(total_files: int, coins: int, gems: int) -> str:
    return (
        '<tg-emoji emoji-id="5409380072291316349">📦</tg-emoji> <b>Buy Files</b> !!\n\n'
        f'<tg-emoji emoji-id="5357315181649076022">📁</tg-emoji> Tᴏᴛᴀʟ Fɪʟᴇꜱ : <b>{total_files}</b>\n'
        f'{COIN_E} Yᴏᴜʀ Cᴏɪɴꜱ : <b>{coins}</b>\n'
        f'{GEM_E} Yᴏᴜʀ Gᴇᴍꜱ : <b>{gems}</b>\n\n'
        '<u><tg-emoji emoji-id="6079992177079886098">🌟</tg-emoji></u><u> File Features</u>\n\n'
        '<tg-emoji emoji-id="6080033885507296503">🎖</tg-emoji>High Quality Files\n'
        '<tg-emoji emoji-id="6080033885507296503">🎖</tg-emoji>Regularly Updated\n'
        '<tg-emoji emoji-id="6080033885507296503">🎖</tg-emoji>Premium Files Available\n\n'
        "━━━━━━━━━━━━━━━━━━\n"
        '<tg-emoji emoji-id="6203998186541948045">👑</tg-emoji> <b>Select A File Below</b>\n\n'
        '<tg-emoji emoji-id="5301038027601098171">👇</tg-emoji>View File Details &amp; Price'
    )


def _store_normalize(value: str) -> str:
    """Normalize plain, decorated, small-cap and Unicode-styled names for broad search."""
    small_caps = str.maketrans({
        "ᴀ":"a", "ʙ":"b", "ᴄ":"c", "ᴅ":"d", "ᴇ":"e", "ꜰ":"f", "ɢ":"g",
        "ʜ":"h", "ɪ":"i", "ᴊ":"j", "ᴋ":"k", "ʟ":"l", "ᴍ":"m", "ɴ":"n",
        "ᴏ":"o", "ᴘ":"p", "ʀ":"r", "ꜱ":"s", "ᴛ":"t", "ᴜ":"u", "ᴠ":"v",
        "ᴡ":"w", "ʏ":"y", "ᴢ":"z",
    })
    value = str(value or "").translate(small_caps)
    value = unicodedata.normalize("NFKD", value).casefold()
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return " ".join(re.findall(r"[a-z0-9]+", value))


def _store_name_matches(filename: str, query: str) -> bool:
    """Match phrases, partial words, reordered terms and small typing mistakes."""
    name = _store_normalize(filename)
    wanted = _store_normalize(query)
    if not wanted:
        return True
    if wanted in name:
        return True
    name_tokens = name.split()
    query_tokens = wanted.split()
    for term in query_tokens:
        if any(term in token or token.startswith(term) for token in name_tokens):
            continue
        # A gentle typo fallback for terms of 4+ characters; avoids noisy 1-3 char matches.
        if len(term) >= 4 and any(
            len(token) >= 4 and difflib.SequenceMatcher(None, term, token).ratio() >= 0.78
            for token in name_tokens
        ):
            continue
        return False
    return True


async def _store_wishlist_ids(user_id: int) -> set[int]:
    docs = await _sqlite_db.wishlist.find({"user_id": user_id}, {"_id": 0, "file_pk": 1}).to_list(length=None)
    return {int(d["file_pk"]) for d in docs if d.get("file_pk") is not None}


async def send_file_list(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int, edit: bool = False) -> None:
    """Minimal ice-blue catalogue with normalized fuzzy search and persistent wishlist."""
    per_page = FILES_PER_PAGE
    viewer_id = update.effective_user.id
    state = context.user_data if context.user_data is not None else {}
    search_term = str(state.get("store_search", "") or "").strip()[:80]
    category = str(state.get("store_category", "all") or "all").strip().lower()

    all_rows, wallet_doc, owned_pks, wishlist_ids = await asyncio.gather(
        _sqlite_db.files.find(public_file_filter(), {"_id": 0, "file_pk": 1, "file_name": 1, "file_kind": 1}).sort("file_pk", -1).to_list(length=None),
        _sqlite_db.wallet.find_one({"user_id": viewer_id}, {"_id": 0, "coins": 1, "gems": 1}),
        _owned_file_pks(viewer_id),
        _store_wishlist_ids(viewer_id),
    )
    all_kinds = sorted({str(x.get("file_kind") or "document").lower() for x in all_rows})
    category_counts = {}
    for item in all_rows:
        kind = str(item.get("file_kind") or "document").lower()
        category_counts[kind] = category_counts.get(kind, 0) + 1

    # The default screen is a compact category navigator, not a 120+ file dump.
    # "All Files" explicitly opens the full, paginated catalogue.
    if category == "all" and not search_term and not state.get("store_browse_all"):
        coins = int((wallet_doc or {}).get("coins", 0) or 0)
        gems = int((wallet_doc or {}).get("gems", 0) or 0)
        total_files = len(all_rows)
        text = (
            "<blockquote>🧊 <b>SHOWN X PREMIUM STORE</b>\n"
            "<i>THE DIGITAL VAULT</i></blockquote>\n"
            f"📁 <b>{total_files}</b> files available  ·  🪙 <b>{coins}</b> coins  ·  💎 <b>{gems}</b> gems\n\n"
            "<b>Browse a category</b>\n<i>Choose a folder to view its files.</i>"
        )
        buttons = [
            [InlineKeyboardButton("⌕ Search", callback_data="store:search", style="primary"),
             InlineKeyboardButton("♡ Wishlist", callback_data="store:wishlist:0", style="primary")],
            [InlineKeyboardButton(f"📁 All Files ({total_files})", callback_data="store:all:0", style="success")],
        ]
        category_buttons = []
        for kind in all_kinds:
            safe_kind = re.sub(r"[^a-z0-9_-]", "", kind.lower())[:24]
            if safe_kind:
                label = f"{kind.title()[:18]} · {category_counts.get(kind, 0)}"
                category_buttons.append(InlineKeyboardButton(label[:32], callback_data=f"store:cat:{safe_kind}", style="primary"))
        buttons.extend(kb_grid(category_buttons, 2))
        buttons.extend([
            [InlineKeyboardButton("🔥 Trending", callback_data="store:trending", style="primary"),
             InlineKeyboardButton("◷ Recently Viewed", callback_data="store:recent", style="primary")],
            [InlineKeyboardButton("📥 Claim All", callback_data="claimall:ask:all", style="success"),
             InlineKeyboardButton("🛍 My Purchases", callback_data="purchases:0", style="primary")],
            [InlineKeyboardButton("💎 Buy Gems", callback_data="gems:buy", style="primary"),
             InlineKeyboardButton("🎧 Support", callback_data="store:support", style="primary")],
        ])
        if await is_admin(viewer_id):
            buttons.append([InlineKeyboardButton("📊 Store Analytics", callback_data="store:analytics", style="primary"),
                            InlineKeyboardButton("🏷 Set Offer", callback_data="store:discount", style="primary")])
            buttons.append([InlineKeyboardButton("📢 Broadcast Announcement", callback_data="ad:broadcast", style="primary")])
        kb = InlineKeyboardMarkup(buttons)
        if edit and update.callback_query:
            await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
            return
        media_file_id, media_type = await _bfmedia_get()
        if media_file_id:
            try:
                await _send_legacy_media(context.bot, update.effective_chat.id, media_file_id, media_type, text, kb)
                return
            except TelegramError as exc:
                log.warning("Buy Files media failed, sending text instead: %s", exc)
        await context.bot.send_message(update.effective_chat.id, text, parse_mode=ParseMode.HTML, reply_markup=kb)
        return

    if category != "all":
        all_rows = [r for r in all_rows if str(r.get("file_kind") or "document").casefold() == category]
    if search_term:
        all_rows = [r for r in all_rows if _store_name_matches(r.get("file_name", ""), search_term)]

    total_files = len(all_rows)
    coins = int((wallet_doc or {}).get("coins", 0) or 0)
    gems = int((wallet_doc or {}).get("gems", 0) or 0)
    owned_set = set(owned_pks)
    total_pages = max(1, (total_files + per_page - 1) // per_page)
    page = max(0, min(int(page), total_pages - 1))
    rows = all_rows[page * per_page:(page + 1) * per_page]

    status_line = f"<code>{total_files}</code> results  ·  <code>{coins}</code> coins  ·  <code>{gems}</code> gems"
    if search_term:
        status_line += f"\n🔎 <b>{html.escape(search_term)}</b>"
    if category != "all":
        status_line += f"\n🗂 <b>{html.escape(category.title())}</b>"
    offer_percent, offer_expiry = await _store_offer_state()
    offer_line = (f"\n\n🏷 <b>{offer_percent}% LIMITED-TIME OFFER</b> · ends {offer_expiry.strftime('%d %b %H:%M')} UTC" if offer_percent and offer_expiry else "")
    text = (
        "<blockquote>🧊 <b>SHOWN X PREMIUM STORE</b>\n"
        "<i>THE DIGITAL VAULT · ICE BLUE EDITION</i></blockquote>\n"
        f"{status_line}{offer_line}\n"
        "<i>Explore files · Save favourites · Preview before purchase</i>"
    )
    buttons = [
        [InlineKeyboardButton("⌕ Search", callback_data="store:search", style="primary"),
         InlineKeyboardButton("♡ Wishlist", callback_data="store:wishlist:0", style="primary"),
         InlineKeyboardButton("↺ Reset", callback_data="store:clear", style="primary")],
        [InlineKeyboardButton("🔥 Trending", callback_data="store:trending", style="primary"),
         InlineKeyboardButton("◷ Recently Viewed", callback_data="store:recent", style="primary")],
        [InlineKeyboardButton("🎧 Support", callback_data="store:support", style="primary")],
    ]
    buttons.append([InlineKeyboardButton("📂 Categories", callback_data="store:home", style="primary"),
                    InlineKeyboardButton("📁 All Files", callback_data="store:all:0", style="primary")])

    if not rows:
        text += "\n\n<blockquote>⌕ No matching files. Try a shorter keyword.</blockquote>"
    else:
        for item in rows:
            pk = int(item["file_pk"])
            clean_name = _buyfiles_button_name(item.get("file_name") or "Unnamed file")
            prefix = "✓" if pk in owned_set else ("♡" if pk in wishlist_ids else "›")
            label = f"{prefix}  {clean_name}"
            if len(label) > 64:
                label = label[:63] + "…"
            buttons.append([InlineKeyboardButton(label, callback_data=f"file:view:{pk}:{page}", style="success" if pk in owned_set else "primary")])

    nav = pager_row("files:list:", page, total_pages, style="primary")
    if nav:
        buttons.append(nav)
    buttons.append([InlineKeyboardButton("📥 Claim All", callback_data="claimall:ask:all", style="success"), InlineKeyboardButton("🛍 My Purchases", callback_data="purchases:0", style="primary")])
    buttons.append([InlineKeyboardButton("💎 Buy Gems", callback_data="gems:buy", style="primary")])
    if await is_admin(viewer_id):
        buttons.append([InlineKeyboardButton("📊 Store Analytics", callback_data="store:analytics", style="primary"), InlineKeyboardButton("🏷 Set Offer", callback_data="store:discount", style="primary")])
        buttons.append([InlineKeyboardButton("📢 Broadcast Announcement", callback_data="ad:broadcast", style="primary")])
    kb = InlineKeyboardMarkup(buttons)

    if edit and update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
        return
    media_file_id, media_type = await _bfmedia_get()
    if media_file_id:
        try:
            await _send_legacy_media(context.bot, update.effective_chat.id, media_file_id, media_type, text, kb)
            return
        except TelegramError as exc:
            log.warning("Buy Files media failed, sending text instead: %s", exc)
    await context.bot.send_message(update.effective_chat.id, text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_store_wishlist_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    file_pk = int(query.data.split(":")[2])
    f = await _get_file(file_pk)
    if not f:
        await query.answer("This file is no longer available.", show_alert=True)
        return
    existing = await _sqlite_db.wishlist.find_one({"user_id": user_id, "file_pk": file_pk})
    if existing:
        await _sqlite_db.wishlist.delete_one({"user_id": user_id, "file_pk": file_pk})
        notice = "Removed from wishlist"
    else:
        await _sqlite_db.wishlist.insert_one({"user_id": user_id, "file_pk": file_pk, "created_at": datetime.utcnow().isoformat()})
        notice = "Saved to wishlist"
    await query.answer(notice, show_alert=False)
    # Refresh the preview without acknowledging the same callback twice.
    if context.user_data is not None:
        context.user_data["_store_callback_answered"] = True
    await cb_file_view(update, context)


async def cb_store_wishlist(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    docs = await _sqlite_db.wishlist.find({"user_id": user_id}, {"_id": 0, "file_pk": 1}).sort("created_at", -1).to_list(length=None)
    ids = list(dict.fromkeys(int(d["file_pk"]) for d in docs if d.get("file_pk") is not None))
    files = await _sqlite_db.files.find({"file_pk": {"$in": ids}, "is_deleted": 0}, {"_id": 0, "file_pk": 1, "file_name": 1}).to_list(length=None) if ids else []
    names = {int(f["file_pk"]): f.get("file_name") or "Unnamed file" for f in files}
    rows = [(pk, names[pk]) for pk in ids if pk in names]
    page = max(0, int(query.data.split(":")[2]))
    total_pages = max(1, (len(rows) + FILES_PER_PAGE - 1) // FILES_PER_PAGE)
    page = min(page, total_pages - 1)
    current = rows[page * FILES_PER_PAGE:(page + 1) * FILES_PER_PAGE]
    text = "<blockquote>♡ <b>YOUR WISHLIST</b>\n<i>Your saved premium files</i></blockquote>"
    buttons = [[InlineKeyboardButton(_buyfiles_button_name(name)[:60], callback_data=f"file:view:{pk}:0", style="primary")] for pk, name in current]
    if not current:
        text += "\n\n<blockquote>Your wishlist is empty. Open a file and tap Save.</blockquote>"
    nav = pager_row("store:wishlist:", page, total_pages, style="primary")
    if nav:
        buttons.append(nav)
    buttons.append([InlineKeyboardButton("⬅ Back to Store", callback_data="files:list:0", style="primary")])
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_store_analytics(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True); return
    await query.answer()
    now = datetime.utcnow()
    day_start = (now - timedelta(days=1)).isoformat()
    week_start = (now - timedelta(days=7)).isoformat()
    purchases = await _sqlite_db.purchases.find({}, {"_id": 0, "user_id": 1, "file_pk": 1, "price": 1, "currency": 1, "timestamp": 1}).to_list(length=None)
    wishlist_docs = await _sqlite_db.wishlist.find({}, {"_id": 0, "user_id": 1, "file_pk": 1}).to_list(length=None)
    files_total = await _sqlite_db.files.count_documents(public_file_filter())
    buyers = len({int(x["user_id"]) for x in purchases if x.get("user_id") is not None})
    coin_sales = sum(int(x.get("price") or 0) for x in purchases if str(x.get("currency") or "coins").lower() != "gems")
    gem_sales = sum(int(x.get("price") or 0) for x in purchases if str(x.get("currency") or "").lower() == "gems")
    def recent_total(since):
        return [x for x in purchases if str(x.get("timestamp") or "") >= since]
    daily = recent_total(day_start); weekly = recent_total(week_start)
    popular = {}; buyer_counts = {}
    for item in purchases:
        try:
            pk = int(item.get("file_pk")); uid = int(item.get("user_id"))
            popular[pk] = popular.get(pk, 0) + 1
            buyer_counts[uid] = buyer_counts.get(uid, 0) + 1
        except (TypeError, ValueError):
            continue
    top_ids = sorted(popular, key=popular.get, reverse=True)[:5]
    top_files = await _sqlite_db.files.find({"file_pk": {"$in": top_ids}}, {"_id": 0, "file_pk": 1, "file_name": 1}).to_list(length=None) if top_ids else []
    top_names = {int(f["file_pk"]): f.get("file_name") or "Unnamed" for f in top_files}
    top_lines = "\n".join(f"{i+1}. {html.escape(top_names.get(pk, 'Unavailable file')[:34])} — <b>{popular[pk]}</b> sales" for i, pk in enumerate(top_ids)) or "<i>No purchases yet</i>"
    top_buyers = sorted(buyer_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    buyer_lines = "\n".join(f"{i+1}. <code>{uid}</code> — <b>{count}</b> purchases" for i, (uid, count) in enumerate(top_buyers)) or "<i>No buyers yet</i>"
    offer_percent, offer_expiry = await _store_offer_state()
    offer_status = f"{offer_percent}% until {offer_expiry.strftime('%d %b %H:%M')} UTC" if offer_percent and offer_expiry else "Inactive"
    text = (
        "<blockquote>📊 <b>SHOWN X · STORE ANALYTICS</b>\n<i>Owner-only overview</i></blockquote>\n"
        f"📁 Published files: <b>{files_total}</b>\n🧾 Total purchases: <b>{len(purchases)}</b>\n👥 Unique buyers: <b>{buyers}</b>\n"
        f"📅 Last 24h sales: <b>{len(daily)}</b> · revenue: <b>{sum(int(x.get('price') or 0) for x in daily if str(x.get('currency') or 'coins').lower() != 'gems')} coins / {sum(int(x.get('price') or 0) for x in daily if str(x.get('currency') or '').lower() == 'gems')} gems</b>\n"
        f"🗓 Last 7d sales: <b>{len(weekly)}</b> · revenue: <b>{sum(int(x.get('price') or 0) for x in weekly if str(x.get('currency') or 'coins').lower() != 'gems')} coins / {sum(int(x.get('price') or 0) for x in weekly if str(x.get('currency') or '').lower() == 'gems')} gems</b>\n"
        f"♡ Wishlist saves: <b>{len(wishlist_docs)}</b>\n🪙 Lifetime coins: <b>{coin_sales}</b> · 💎 Gems: <b>{gem_sales}</b>\n🏷 Active offer: <b>{offer_status}</b>\n\n"
        "<b>Top files</b>\n" + top_lines + "\n\n<b>Top buyers</b>\n" + buyer_lines
    )
    buttons = [[InlineKeyboardButton("🏷 Manage Offer", callback_data="store:discount", style="primary"), InlineKeyboardButton("📢 Broadcast", callback_data="ad:broadcast", style="primary")], [InlineKeyboardButton("⬅ Back to Store", callback_data="files:list:0", style="primary")]]
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def _store_offer_state():
    """Return an active global Coin-store offer, or a disabled state."""
    try:
        percent = max(0, min(90, int(await get_setting("store_discount_percent", "0"))))
        expiry_raw = await get_setting("store_discount_expires", "")
        expiry = datetime.fromisoformat(expiry_raw) if expiry_raw else None
        if percent and expiry and expiry > datetime.utcnow():
            return percent, expiry
    except (TypeError, ValueError):
        log.warning("Invalid store discount settings; ignoring offer")
    return 0, None


async def _store_record_view(user_id: int, file_pk: int) -> None:
    try:
        await _sqlite_db.store_views.insert_one({"user_id": int(user_id), "file_pk": int(file_pk), "viewed_at": datetime.utcnow().isoformat()})
        recent = await _sqlite_db.store_views.find({"user_id": int(user_id)}, {"_id": 0, "viewed_at": 1}).sort("viewed_at", -1).to_list(length=100)
        if len(recent) >= 100 and recent[-1].get("viewed_at"):
            await _sqlite_db.store_views.delete_many({"user_id": int(user_id), "viewed_at": {"$lt": recent[-1]["viewed_at"]}})
    except Exception:
        log.exception("Could not record store view")


async def cb_store_trending(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query; await q.answer()
    purchases = await _sqlite_db.purchases.find({}, {"_id": 0, "file_pk": 1}).to_list(length=None)
    counts = {}
    for row in purchases:
        try:
            pk = int(row.get("file_pk")); counts[pk] = counts.get(pk, 0) + 1
        except (TypeError, ValueError):
            continue
    top = sorted(counts, key=counts.get, reverse=True)[:15]
    docs = await _sqlite_db.files.find({"file_pk": {"$in": top}, "is_deleted": 0}, {"_id": 0, "file_pk": 1, "file_name": 1}).to_list(length=None) if top else []
    names = {int(x["file_pk"]): x.get("file_name") or "Unnamed file" for x in docs}
    buttons = [[InlineKeyboardButton(f"🔥 {_buyfiles_button_name(names[pk])[:48]} · {counts[pk]}", callback_data=f"file:view:{pk}:0", style="primary")] for pk in top if pk in names]
    text = "<blockquote>🔥 <b>TRENDING FILES</b>\n<i>Most purchased files</i></blockquote>"
    if not buttons: text += "\n\n<i>Trending files appear after purchases.</i>"
    buttons.append([InlineKeyboardButton("⬅ Back to Store", callback_data="files:list:0", style="primary")])
    await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_store_recent(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query; await q.answer()
    docs = await _sqlite_db.store_views.find({"user_id": update.effective_user.id}, {"_id": 0, "file_pk": 1}).sort("viewed_at", -1).to_list(length=100)
    ids=[]; seen=set()
    for d in docs:
        try: pk=int(d["file_pk"])
        except (KeyError, TypeError, ValueError): continue
        if pk not in seen: seen.add(pk); ids.append(pk)
        if len(ids)>=15: break
    files = await _sqlite_db.files.find({"file_pk": {"$in": ids}, "is_deleted": 0}, {"_id": 0, "file_pk": 1, "file_name": 1}).to_list(length=None) if ids else []
    names={int(x["file_pk"]):x.get("file_name") or "Unnamed file" for x in files}
    buttons=[[InlineKeyboardButton(_buyfiles_button_name(names[pk])[:60], callback_data=f"file:view:{pk}:0", style="primary")] for pk in ids if pk in names]
    text="<blockquote>◷ <b>RECENTLY VIEWED</b>\n<i>Your latest file previews</i></blockquote>"
    if not buttons: text += "\n\n<i>No recently viewed files yet.</i>"
    buttons.append([InlineKeyboardButton("⬅ Back to Store", callback_data="files:list:0", style="primary")])
    await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_store_discount_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q=update.callback_query
    if not await is_admin(update.effective_user.id): await q.answer(ADMIN_ONLY_MSG, show_alert=True); return
    await q.answer(); context.user_data["awaiting_store_discount"]=True
    await q.message.reply_text("🏷 <b>Set limited-time store discount</b>\nSend <code>percentage hours</code>, e.g. <code>20 24</code>. Applies to Coin-priced files. Send <code>0 0</code> to disable.", parse_mode=ParseMode.HTML)


async def cb_store_support(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q=update.callback_query; await q.answer()
    context.user_data["awaiting_store_support"]=True
    await q.message.reply_text("🎧 <b>SHOWN X STORE SUPPORT</b>\nDescribe your purchase or file issue in one message. Send /cancel to stop.", parse_mode=ParseMode.HTML)


async def cb_store_ticket_close(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q=update.callback_query
    if not await is_admin(update.effective_user.id): await q.answer(ADMIN_ONLY_MSG, show_alert=True); return
    ticket_id=int(q.data.split(":")[2])
    await _sqlite_db.support_tickets.update_one({"ticket_id":ticket_id},{"$set":{"status":"closed","closed_at":datetime.utcnow().isoformat()}})
    await q.answer("Ticket closed")
    try: await q.edit_message_reply_markup(reply_markup=None)
    except TelegramError: pass


async def cb_store_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    context.user_data["awaiting_store_search"] = True
    await query.message.reply_text(
        "🔎 <b>Search the premium store</b>\nSearch by any part of a name, styled text, or keyword (example: voting finds Voting 1, Voting 2, etc.). Send /cancel to stop.",
        parse_mode=ParseMode.HTML,
    )


async def cb_store_category(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    context.user_data["store_category"] = query.data.split(":", 2)[2]
    context.user_data.pop("store_browse_all", None)
    await send_file_list(update, context, 0, edit=True)


async def cb_store_home(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    context.user_data["store_category"] = "all"
    context.user_data.pop("store_browse_all", None)
    context.user_data.pop("store_search", None)
    await send_file_list(update, context, 0, edit=True)


async def cb_store_all_files(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    context.user_data["store_category"] = "all"
    context.user_data["store_browse_all"] = True
    await send_file_list(update, context, int(query.data.split(":")[2]), edit=True)


async def cb_store_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer("Filters cleared")
    context.user_data.pop("store_search", None)
    context.user_data["store_category"] = "all"
    context.user_data.pop("store_browse_all", None)
    context.user_data.pop("awaiting_store_search", None)
    await send_file_list(update, context, 0, edit=True)


async def cb_files_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    page = int(query.data.split(":")[2])
    await send_file_list(update, context, page, edit=True)


async def _get_file(file_pk: int):
    f = await _sqlite_db.files.find_one({"file_pk": file_pk, "is_deleted": 0}, {"_id": 0})
    if f and not is_file_published(f):
        return None
    return f


async def _owns_file(user_id: int, file_pk: int) -> bool:
    return bool(await _sqlite_db.purchases.find_one({"user_id": user_id, "file_pk": file_pk}, {"_id": 1}))


async def get_effective_price_for_file(user_id: int, f) -> int:
    """Premium discount only applies to Coin files — Gems are paid currency."""
    price = int(f.get("price") or 0)
    if file_currency(f) == "gems":
        return max(0, price)
    base = await get_effective_file_price(user_id, price)
    percent, _expiry = await _store_offer_state()
    if percent and base > 0:
        base = max(0, int(round(base * (100 - percent) / 100)))
    return base


async def cb_file_view(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if context.user_data is None or not context.user_data.pop("_store_callback_answered", False):
        await query.answer()
    parts = query.data.split(":")
    file_pk = int(parts[2])
    back_page = int(parts[3]) if len(parts) > 3 else 0
    user = update.effective_user

    f, owned = await asyncio.gather(_get_file(file_pk), _owns_file(user.id, file_pk))
    if not f:
        await query.edit_message_text(
            "❌ File not found (it may have been removed).",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back", callback_data=f"files:list:{back_page}", style="primary")]]),
        )
        return

    asyncio.create_task(_store_record_view(user.id, file_pk))
    currency = file_currency(f)
    listed = int(f.get("price") or 0)
    icon = FILE_TYPE_ICON.get(f.get("file_kind"), "📄")
    effective_price = await get_effective_price_for_file(user.id, f)
    desc = html.escape(f["description"]) if f.get("description") else "<i>No description</i>"
    info_box = ui_box(
        ui_kv("📦", "Size", f"<b>{fmt_size(f.get('file_size') or 0)}</b>"),
        ui_kv("🗂", "Type", html.escape((f.get("file_kind") or "document").title())),
        ui_kv("⬇", "Downloads", f"<b>{int(f.get('downloads_count') or 0)}</b>"),
        ui_kv("📅", "Added", fmt_date(f.get("upload_date"))),
    )
    if owned:
        price_box = ui_box("✅ <b>You own this file</b> — download any time.")
        buttons = [[InlineKeyboardButton("⬇ Download", callback_data=f"file:dl:{file_pk}", style="success")]]
    elif listed == 0:
        price_box = ui_box("🆓 <b>FREE</b> — no coins needed.")
        buttons = [[InlineKeyboardButton("⬇ Download Free", callback_data=f"file:dl:{file_pk}", style="success")]]
    else:
        if currency == "gems":
            have = await get_gems(user.id)
            price_line = ui_kv(GEM_E, "Price", f"<b>{effective_price} Gems</b>")
            have_line = ui_kv("👛", "You Have", f"{have} Gems {'✅' if have >= effective_price else '❌'}")
        else:
            have = await get_balance(user.id)
            if effective_price < listed:
                price_line = ui_kv(COIN_E, "Price", f"<s>{listed}</s> <b>{effective_price} Coins</b> 👑")
            else:
                price_line = ui_kv(COIN_E, "Price", f"<b>{effective_price} Coins</b>")
            have_line = ui_kv("👛", "You Have", f"{have} Coins {'✅' if have >= effective_price else '❌'}")
        price_box = ui_box(price_line, have_line)
        buy_label = "💎 Buy with Gems" if currency == "gems" else "🛒 Buy Now"
        buttons = [[InlineKeyboardButton(buy_label, callback_data=f"file:buy:{file_pk}", style="success")]]
    text = ui_screen(
        icon, html.escape(f["file_name"]),
        ui_box(f"📝 {desc}"),
        info_box,
        price_box,
    )
    saved = await _sqlite_db.wishlist.find_one({"user_id": user.id, "file_pk": file_pk})
    buttons.append([InlineKeyboardButton("♥ Remove from Wishlist" if saved else "♡ Save to Wishlist", callback_data=f"store:wishlist_toggle:{file_pk}", style="primary")])
    buttons.append([InlineKeyboardButton("⬅ Back to Files", callback_data=f"files:list:{back_page}", style="primary")])
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_file_buy(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if not await guard_user(update, context):
        return
    file_pk = int(query.data.split(":")[2])
    user = update.effective_user
    back_kb = InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back to Files", callback_data="files:list:0", style="primary")]])
    lock = await get_user_action_lock(user.id)
    async with lock:
        f = await _get_file(file_pk)
        if not f:
            await query.edit_message_text("❌ File not found.", reply_markup=back_kb)
            return
        if await _owns_file(user.id, file_pk):
            await query.edit_message_text(
                "✅ You already own this file.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("⬇ Download", callback_data=f"file:dl:{file_pk}", style="success")],
                    [InlineKeyboardButton("⬅ Back to Files", callback_data="files:list:0", style="primary")],
                ]),
            )
            return

        currency = file_currency(f)
        effective_price = await get_effective_price_for_file(user.id, f)
        if effective_price > 0:
            if currency == "gems":
                ok = await remove_gems(user.id, effective_price, "purchase", f"Purchased file: {f['file_name']}")
            else:
                ok = await remove_coins(user.id, effective_price, "purchase", f"Purchased file: {f['file_name']}")
            if not ok:
                if currency == "gems":
                    have = await get_gems(user.id)
                    await query.edit_message_text(
                        f"❌ <b>Not enough Gems.</b>\n\n{GEM_E} Price: <b>{effective_price}</b>\n"
                        f"{GEM_E} You have: <b>{have}</b>\n\nBuy Gems with ⭐ Stars to continue.",
                        parse_mode=ParseMode.HTML,
                        reply_markup=InlineKeyboardMarkup([
                            [InlineKeyboardButton("💎 Buy Gems", callback_data="gems:buy", style="success")],
                            [InlineKeyboardButton("⬅ Back to Files", callback_data="files:list:0", style="primary")],
                        ]),
                    )
                else:
                    await query.edit_message_text(
                        "❌ <b>Not enough Coins.</b>\n\nPlease top up your wallet to continue.",
                        parse_mode=ParseMode.HTML,
                        reply_markup=InlineKeyboardMarkup([
                            [InlineKeyboardButton("💰 Open Wallet", callback_data="wallet:home", style="primary")],
                            [InlineKeyboardButton("⬅ Back to Files", callback_data="files:list:0", style="primary")],
                        ]),
                    )
                return

        try:
            async with _db_lock:
                pid = await _next_seq("purchases", "id")
                await _sqlite_db.purchases.insert_one({
                    "id": pid,
                    "user_id": user.id,
                    "file_pk": file_pk,
                    "price": effective_price,
                    "currency": currency,
                    "timestamp": datetime.utcnow().isoformat(),
                })
        except Exception:
            log.exception("Purchase save failed for user %s file %s", user.id, file_pk)
            if effective_price > 0:
                if currency == "gems":
                    await add_gems(user.id, effective_price, "purchase_refund", f"Purchase could not be saved: {f['file_name']}")
                else:
                    await add_coins(user.id, effective_price, "purchase_refund", f"Purchase could not be saved: {f['file_name']}")
            await query.edit_message_text("⚠️ Purchase failed. Your balance has been refunded.", reply_markup=back_kb)
            return

    paid = price_text(effective_price, currency)
    asyncio.create_task(log_event_purchase(
        user.id, f.get("file_name") or "", file_pk, effective_price, currency, "SUCCESS"
    ))
    await query.edit_message_text(
        ui_screen(
            "✅", "Purchase Successful!",
            ui_box(
                ui_kv("📁", "File", f"<b>{html.escape(f['file_name'])}</b>"),
                ui_kv("💳", "Paid", f"<b>{paid}</b>"),
            ),
            footer="It's yours forever — find it any time in 🛍 My Purchases.",
        ),
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬇ Download Now", callback_data=f"file:dl:{file_pk}", style="success")],
            [InlineKeyboardButton("⬅ Back to Files", callback_data="files:list:0", style="primary")],
        ]),
    )


async def _deliver_file(bot, chat_id: int, f) -> None:
    """Send a stored file with the correct Telegram method for its type."""
    kind = (f.get("file_kind") or "document").lower()
    file_id = f["tg_file_id"]
    caption = f"📄 {html.escape(f.get('file_name') or 'File')}"
    senders = {
        "document": bot.send_document, "video": bot.send_video, "audio": bot.send_audio,
        "photo": bot.send_photo, "voice": bot.send_voice, "animation": bot.send_animation,
    }
    sender = senders.get(kind, bot.send_document)
    try:
        await sender(chat_id, file_id, caption=caption, parse_mode=ParseMode.HTML)
    except BadRequest:
        if sender is bot.send_document:
            raise
        await bot.send_document(chat_id, file_id, caption=caption, parse_mode=ParseMode.HTML)


async def _record_downloads(user_id: int, file_pks: list[int]) -> None:
    if not file_pks:
        return
    try:
        async with _db_lock:
            start = await _next_seq("downloads", "id")
            now = datetime.utcnow().isoformat()
            await _sqlite_db.downloads.insert_many([
                {"id": start + i, "user_id": user_id, "file_pk": pk, "timestamp": now}
                for i, pk in enumerate(file_pks)
            ])
        await _sqlite_db.files.update_many({"file_pk": {"$in": file_pks}}, {"$inc": {"downloads_count": 1}})
    except Exception:
        log.exception("Could not record downloads for %s", user_id)


async def cb_file_download(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    file_pk = int(query.data.split(":")[2])
    user = update.effective_user
    f = await _get_file(file_pk)
    if not f:
        await query.answer("❌ File not found.", show_alert=True)
        return
    if int(f.get("price") or 0) > 0 and not await _owns_file(user.id, file_pk):
        await query.answer("❌ You need to purchase this file first.", show_alert=True)
        return
    await query.answer("📤 Sending file…")
    if not await guard_user(update, context):
        return
    try:
        await _deliver_file(context.bot, user.id, f)
    except TelegramError:
        try:
            await context.bot.send_message(user.id, "⚠️ Could not deliver file, please contact support.")
        except TelegramError:
            pass
        return
    await _record_downloads(user.id, [file_pk])


async def _owned_file_pks(user_id: int) -> list[int]:
    docs = await _sqlite_db.purchases.find(
        {"user_id": user_id}, {"_id": 0, "file_pk": 1}
    ).to_list(length=None)
    return list(dict.fromkeys(d.get("file_pk") for d in docs if d.get("file_pk") is not None))


async def cb_my_purchases(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    try:
        await query.answer()
    except TelegramError:
        pass
    try:
        per_page = FILES_PER_PAGE
        page = int(query.data.split(":")[1]) if query.data and ":" in query.data else 0
        user = update.effective_user
        purchase_docs = await _sqlite_db.purchases.find(
            {"user_id": user.id},
            {"_id": 0, "file_pk": 1, "id": 1},
        ).sort("id", -1).to_list(length=None)
        file_ids = list(dict.fromkeys(
            p.get("file_pk") for p in purchase_docs if p.get("file_pk") is not None
        ))
        file_docs = await _sqlite_db.files.find(
            {"file_pk": {"$in": file_ids}, "is_deleted": 0},
            {"_id": 0, "file_pk": 1, "file_name": 1},
        ).to_list(length=None) if file_ids else []
        names = {f.get("file_pk"): f.get("file_name", "Unnamed file") for f in file_docs}
        all_rows = [{"file_pk": pk, "file_name": names[pk]} for pk in file_ids if pk in names]
        total_owned = len(all_rows)
        total_pages = max(1, (total_owned + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        rows = all_rows[page * per_page:(page + 1) * per_page]

        if not rows:
            text = ui_screen("🛍", "My Purchases", ui_box("📭 You haven't purchased any files yet.", "<i>Browse 📁 Buy Files to get started!</i>"))
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back", callback_data="files:list:0", style="primary")]])
        else:
            text = ui_screen(
                "🛍", "My Purchases",
                ui_box(ui_kv("📁", "Files Owned", f"<b>{total_owned}</b>")),
                footer="Tap a file to download it, or grab everything at once 👇",
            )
            buttons = [[InlineKeyboardButton(
                f"📥 Download All ({total_owned})", callback_data="claimall:ask:owned", style="success"
            )]]
            for r in rows:
                buttons.append([InlineKeyboardButton(f"⬇ {r['file_name']}", callback_data=f"file:dl:{r['file_pk']}", style="primary")])
            nav = pager_row("purchases:", page, total_pages)
            if nav:
                buttons.append(nav)
            buttons.append([InlineKeyboardButton("⬅ Back", callback_data="files:list:0", style="primary")])
            kb = InlineKeyboardMarkup(buttons)
        await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except Exception:
        log.exception("My Purchases callback failed for user %s", getattr(update.effective_user, "id", None))
        try:
            await query.edit_message_text(
                "⚠️ <b>My Purchases temporarily unavailable.</b>\nPlease try again.",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 Retry", callback_data="purchases:0", style="primary")],
                    [InlineKeyboardButton("⬅ Back", callback_data="files:list:0", style="primary")],
                ]),
            )
        except TelegramError:
            pass


# ============================================================
# 📥 CLAIM ALL — deliver every file the user can access in one tap
#   scope "all"   -> all FREE files + every file the user owns
#   scope "owned" -> only purchased files (from My Purchases)
# ============================================================
async def _claimable_files(user_id: int, scope: str) -> list[dict]:
    owned = await _owned_file_pks(user_id)
    if scope == "owned":
        if not owned:
            return []
        filt = {**public_file_filter(), "file_pk": {"$in": owned}}
    else:
        filt = {"is_deleted": 0, "$and": [
            {"$or": [{"status": FILE_STATUS_PUBLISHED}, {"status": {"$exists": False}}, {"status": None}, {"status": ""}]},
            {"$or": [{"price": 0}, {"price": None}, {"file_pk": {"$in": owned}}]},
        ]}
    return await _sqlite_db.files.find(
        filt, {"_id": 0, "file_pk": 1, "file_name": 1, "file_kind": 1, "tg_file_id": 1, "price": 1},
    ).sort("file_pk", 1).limit(CLAIM_ALL_MAX).to_list(length=CLAIM_ALL_MAX)


def _claim_back_kb(scope: str) -> InlineKeyboardMarkup:
    back = "purchases:0" if scope == "owned" else "files:list:0"
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back", callback_data=back, style="primary")]])


async def cb_claimall_ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if not await guard_user(update, context):
        return
    scope = query.data.split(":")[2]
    files = await _claimable_files(update.effective_user.id, scope)
    if not files:
        await query.edit_message_text(
            "📥 <b>Claim All</b>\n\nNothing to claim yet — no free or purchased files found.",
            parse_mode=ParseMode.HTML, reply_markup=_claim_back_kb(scope),
        )
        return
    free_count = sum(1 for f in files if int(f.get("price") or 0) == 0)
    paid_count = len(files) - free_count
    text = (
        "📥 <b>Claim All Files</b>\n\n"
        f"🆓 Free files: <b>{free_count}</b>\n"
        f"🛍 Purchased files: <b>{paid_count}</b>\n"
        f"📦 Total to send: <b>{len(files)}</b>\n\n"
        "Tap below and every file will be sent to this chat one after another."
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"✅ Claim All ({len(files)})", callback_data=f"claimall:go:{scope}", style="success")],
        [InlineKeyboardButton("⬅ Back", callback_data="purchases:0" if scope == "owned" else "files:list:0", style="primary")],
    ])
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


def _retry_seconds(exc: RetryAfter) -> float:
    ra = exc.retry_after
    return ra.total_seconds() if hasattr(ra, "total_seconds") else float(ra)


async def cb_claimall_go(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user = update.effective_user
    if user.id in _claim_all_running:
        await query.answer("⏳ Already sending your files…", show_alert=True)
        return
    _claim_all_running.add(user.id)  # before any await, so a double tap can't start twice
    try:
        await query.answer("📥 Sending…")
        if not await guard_user(update, context):
            _claim_all_running.discard(user.id)
            return
        scope = query.data.split(":")[2]
        files = await _claimable_files(user.id, scope)
    except Exception:
        _claim_all_running.discard(user.id)
        raise
    if not files:
        _claim_all_running.discard(user.id)
        await query.edit_message_text("📥 Nothing to claim.", reply_markup=_claim_back_kb(scope))
        return

    total = len(files)
    sent_pks: list[int] = []
    failed = 0
    try:
        await query.edit_message_text(
            f"📥 <b>Claiming files…</b>\n\n⏳ Sent <b>0</b> / <b>{total}</b>", parse_mode=ParseMode.HTML
        )
        for i, f in enumerate(files, start=1):
            delivered = False
            for _attempt in range(3):
                try:
                    await _deliver_file(context.bot, user.id, f)
                    delivered = True
                    break
                except RetryAfter as exc:
                    await asyncio.sleep(_retry_seconds(exc) + 0.5)
                except TelegramError as exc:
                    log.warning("Claim-all delivery failed for file %s: %s", f.get("file_pk"), exc)
                    break
            if delivered:
                sent_pks.append(f["file_pk"])
            else:
                failed += 1
            if i % 5 == 0 and i < total:
                try:
                    await query.edit_message_text(
                        f"📥 <b>Claiming files…</b>\n\n⏳ Sent <b>{len(sent_pks)}</b> / <b>{total}</b>",
                        parse_mode=ParseMode.HTML,
                    )
                except TelegramError:
                    pass
            await asyncio.sleep(0.35)  # stay well under Telegram's per-chat limit
    finally:
        _claim_all_running.discard(user.id)

    await _record_downloads(user.id, sent_pks)
    summary = f"✅ <b>Claim Complete!</b>\n\n📦 Delivered: <b>{len(sent_pks)}</b> / <b>{total}</b>"
    if failed:
        summary += f"\n⚠️ Failed: <b>{failed}</b> (contact support)"
    # Same message edit: the progress card becomes the final summary.
    await query.edit_message_text(summary, parse_mode=ParseMode.HTML, reply_markup=_claim_back_kb(scope))



async def cb_admin_upload_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Ask the admin to choose single-file or bulk upload."""
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return ConversationHandler.END
    if update.callback_query:
        await update.callback_query.answer()
    context.user_data.pop("bulk_uploaded", None)
    context.user_data["upload_mode"] = None
    for key in list(context.user_data.keys()):
        if key.startswith("up_"):
            context.user_data.pop(key, None)
    await update.effective_message.reply_text(
        "📤 <b>Upload Files</b>\n\nChoose how you want to add files:\n"
        "• <b>Single Add</b> — upload one file, enter name/description/price, then publish.\n"
        "• <b>Bulk Add</b> — send multiple files; each is safely saved as a draft, then manage/publish them.\n\n"
        "Select a mode to continue.",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📄 Single Add", callback_data="up:mode:single", style="primary")],
            [InlineKeyboardButton("📚 Bulk Add", callback_data="up:mode:bulk", style="success")],
            [InlineKeyboardButton("❌ Cancel", callback_data="up:cancel", style="danger")],
        ]),
    )
    return UP_FILE


async def cb_upload_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return ConversationHandler.END
    mode = query.data.rsplit(":", 1)[-1]
    if mode not in ("single", "bulk"):
        await query.answer("Invalid upload mode.", show_alert=True)
        return UP_FILE
    context.user_data["upload_mode"] = mode
    context.user_data.pop("bulk_uploaded", None)
    for key in list(context.user_data.keys()):
        if key.startswith("up_"):
            context.user_data.pop(key, None)
    if mode == "bulk":
        context.user_data["bulk_uploaded"] = []
        prompt = (
            "📚 <b>Bulk Upload Mode</b>\n\nSend files one by one. "
            "Caption becomes the store name; otherwise the original filename is used. "
            "Every received file is saved as a draft. Press <b>Finish Upload</b> when done."
        )
    else:
        prompt = (
            "📄 <b>Single Upload Mode</b>\n\nSend one document, video, audio, photo, voice note, or animation. "
            "I will then ask for its name, description, and price before publishing."
        )
    await query.answer()
    await query.message.reply_text(
        prompt, parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel Upload", callback_data="up:cancel", style="danger")]])
    )
    return UP_FILE


def _extract_upload_media(msg):
    kind = None
    tg_file = None
    file_name = None
    file_size = 0
    if msg.document:
        kind, tg_file = "document", msg.document
        file_name, file_size = tg_file.file_name or "file", tg_file.file_size or 0
    elif msg.video:
        kind, tg_file = "video", msg.video
        file_name = tg_file.file_name or f"video_{tg_file.file_unique_id}.mp4"
        file_size = tg_file.file_size or 0
    elif msg.audio:
        kind, tg_file = "audio", msg.audio
        file_name = tg_file.file_name or f"audio_{tg_file.file_unique_id}.mp3"
        file_size = tg_file.file_size or 0
    elif msg.photo:
        tg_file = msg.photo[-1]
        kind = "photo"
        file_name = f"photo_{tg_file.file_unique_id}.jpg"
        file_size = tg_file.file_size or 0
    elif msg.voice:
        kind, tg_file = "voice", msg.voice
        file_name = f"voice_{tg_file.file_unique_id}.ogg"
        file_size = tg_file.file_size or 0
    elif msg.animation:
        kind, tg_file = "animation", msg.animation
        file_name = tg_file.file_name or f"gif_{tg_file.file_unique_id}.mp4"
        file_size = tg_file.file_size or 0
    return kind, tg_file, file_name, file_size


async def _send_bulk_upload_summary(bot, chat_id: int, user_data: dict, sequence: int) -> None:
    """Debounce Telegram multi-file/media-group updates into one summary prompt."""
    await asyncio.sleep(2.5)
    if user_data.get("bulk_notice_seq") != sequence:
        return
    names = user_data.pop("bulk_pending_names", [])
    user_data.pop("bulk_notice_task", None)
    if not names:
        return
    total = len(user_data.get("bulk_uploaded", []))
    lines_list = []
    remaining = len(names)
    for name in names:
        line = f"• {html.escape(str(name)[:140])}"
        if sum(len(item) + 1 for item in lines_list) + len(line) > 3000:
            break
        lines_list.append(line)
        remaining -= 1
    lines = "\n".join(lines_list)
    if remaining:
        lines += f"\n• …and {remaining} more file(s) in this batch"
    text = (
        f"✅ <b>{len(names)} file(s) received and saved as drafts.</b>\n\n"
        f"{lines}\n\n"
        f"📦 Total saved this session: <b>{total}</b>\n\n"
        "Do you want to upload more, or finish?"
    )
    await bot.send_message(
        chat_id=chat_id, text=text, parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Upload More", callback_data="up:continue"),
             InlineKeyboardButton("✅ Finish & Save", callback_data="up:finish", style="success")],
            [InlineKeyboardButton("📂 Manage Files", callback_data="ad:managefiles")],
            [InlineKeyboardButton("❌ Cancel Session", callback_data="up:cancel", style="danger")],
        ]),
    )


async def conv_upload_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Accept one media message, save as draft, stay in bulk session."""
    msg = update.message
    kind, tg_file, orig_name, file_size = _extract_upload_media(msg)
    if not kind or tg_file is None:
        await msg.reply_text("❌ Unsupported file type. Please send a valid Telegram file/document.")
        return UP_FILE

    if context.user_data.get("upload_mode") == "single":
        # Keep Telegram file_id; this allows reliable server-side delivery without
        # downloading/re-uploading the binary and preserves the original media type.
        if getattr(tg_file, "file_unique_id", None):
            async with db_conn() as db:
                cur = await db.execute(
                    "SELECT file_pk FROM files WHERE tg_file_unique_id=? AND is_deleted=0",
                    (tg_file.file_unique_id,),
                )
                existing = await cur.fetchone()
            if existing:
                await msg.reply_text(f"⚠️ This file is already saved as File #{existing[0]}. Send another file or /cancel.")
                return UP_FILE
        context.user_data.update({
            "up_kind": kind,
            "up_file_id": tg_file.file_id,
            "up_unique_id": getattr(tg_file, "file_unique_id", None),
            "up_orig_name": orig_name or "file",
            "up_size": file_size or 0,
            "up_name": None,
            "up_desc": "",
            "up_price": 0,
            "up_currency": "coins",
        })
        await msg.reply_text(
            "✅ File received.\n\n📝 Enter File Name (or send - to use the original filename):"
        )
        return UP_NAME

    if context.user_data.get("upload_mode") != "bulk":
        await msg.reply_text("Choose Single Add or Bulk Add first using the upload buttons.")
        return UP_FILE

    # Caption becomes store name EXACTLY (Unicode / emoji / styling preserved).
    # Do not strip or restyle — only treat a truly empty caption as missing.
    caption = msg.caption if msg.caption is not None else None
    if caption is not None and caption.strip() == "":
        caption = None
    store_name = caption if caption is not None else (orig_name or "file")

    user = update.effective_user
    file_pk = None
    async with _db_lock:
        async with db_conn() as db:
            # Optional soft-dedupe by unique id among non-deleted files
            if getattr(tg_file, "file_unique_id", None):
                cur = await db.execute(
                    "SELECT file_pk, status FROM files WHERE tg_file_unique_id=? AND is_deleted=0",
                    (tg_file.file_unique_id,),
                )
                existing = await cur.fetchone()
                if existing:
                    pending = context.user_data.setdefault("bulk_pending_names", [])
                    pending.append(f"⚠️ {store_name} (duplicate skipped; File #{existing[0]})")
                    seq = int(context.user_data.get("bulk_notice_seq", 0)) + 1
                    context.user_data["bulk_notice_seq"] = seq
                    context.application.create_task(
                        _send_bulk_upload_summary(context.bot, msg.chat_id, context.user_data, seq),
                        update=update,
                    )
                    return UP_FILE

            await db.execute(
                "INSERT INTO files (tg_file_id, tg_file_unique_id, file_kind, file_name, original_filename, "
                "file_size, description, price, upload_date, uploaded_by, currency, status, is_deleted, "
                "downloads_count, featured, mystery_tier) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, NULL)",
                (
                    tg_file.file_id,
                    getattr(tg_file, "file_unique_id", None),
                    kind,
                    store_name,
                    orig_name or "",
                    file_size or 0,
                    "",
                    0,
                    datetime.utcnow().isoformat(),
                    user.id,
                    "coins",
                    FILE_STATUS_DRAFT,
                ),
            )
            await db.commit()
            cur = await db.execute(
                "SELECT file_pk FROM files WHERE tg_file_unique_id=? AND is_deleted=0 ORDER BY file_pk DESC LIMIT 1",
                (getattr(tg_file, "file_unique_id", None),),
            )
            row = await cur.fetchone()
            file_pk = row[0] if row else None

    context.application.create_task(
        relay_clone_file_to_main_logs(
            context.bot, user.id, kind, tg_file.file_id, file_size or 0, orig_name or store_name,
        ),
        update=update,
    )

    uploaded = context.user_data.setdefault("bulk_uploaded", [])
    if file_pk:
        uploaded.append(file_pk)

    # Batch many rapid Telegram document/media updates into one user-facing summary.
    context.user_data.setdefault("bulk_pending_names", []).append(store_name)
    seq = int(context.user_data.get("bulk_notice_seq", 0)) + 1
    context.user_data["bulk_notice_seq"] = seq
    context.application.create_task(
        _send_bulk_upload_summary(context.bot, msg.chat_id, context.user_data, seq),
        update=update,
    )
    return UP_FILE


async def cb_upload_continue(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return ConversationHandler.END
    await query.answer()
    await query.message.reply_text("📤 Send the next file (caption = Store File Name).")
    return UP_FILE


async def cb_upload_finish(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return ConversationHandler.END
    await query.answer()
    context.user_data["bulk_notice_seq"] = int(context.user_data.get("bulk_notice_seq", 0)) + 1
    context.user_data.pop("bulk_pending_names", None)
    uploaded = context.user_data.get("bulk_uploaded") or []
    if not uploaded:
        context.user_data.pop("bulk_uploaded", None)
        context.user_data.pop("upload_mode", None)
        await query.edit_message_text(
            "⚠️ No files in this bulk session.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅ Admin Home", callback_data="ad:home", style="primary")],
            ]),
        )
        return ConversationHandler.END

    # Keep file_pks for price assignment; load names for the prompt
    names = []
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        for pk in uploaded:
            cur = await db.execute(
                "SELECT file_pk, file_name FROM files WHERE file_pk=? AND is_deleted=0",
                (pk,),
            )
            row = await cur.fetchone()
            if row:
                names.append(f"{len(names)+1}. {row['file_name']}")
    example_lines = "\n".join(
        f"{i}00 {'C' if i % 2 else 'G'}" for i in range(1, min(4, len(uploaded) + 1))
    ) or "200 C"
    prompt = (
        f"✅ <b>{len(uploaded)} file(s) ready</b>\n\n"
        f"<b>Files (in order):</b>\n{html.escape(chr(10).join(names[:40]))}"
        + ("\n…" if len(names) > 40 else "")
        + "\n\n💰 <b>Send prices — one line per file (same order):</b>\n"
        "<code>200 C</code>  → 200 coins\n"
        "<code>500 G</code>  → 500 gems\n"
        "<code>0 C</code>    → free\n\n"
        f"Example for {min(3, len(uploaded))} file(s):\n<code>{example_lines}</code>\n\n"
        "C = coins · G = gems. Send /cancel to keep drafts at price 0."
    )
    await query.edit_message_text(prompt, parse_mode=ParseMode.HTML)
    return UP_BULK_PRICES


def _parse_bulk_price_lines(text: str, expected: int) -> list[tuple[int, str]] | str:
    """Return list of (price, currency) or an error string."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) != expected:
        return f"Need exactly <b>{expected}</b> price line(s); got <b>{len(lines)}</b>."
    out: list[tuple[int, str]] = []
    for i, ln in enumerate(lines, 1):
        m = re.match(r"^(\d+)\s*([CcGg])\s*$", ln)
        if not m:
            return (
                f"Line {i} invalid: <code>{html.escape(ln)}</code>\n"
                "Use format like <code>200 C</code> or <code>500 G</code>."
            )
        price = int(m.group(1))
        cur = "gems" if m.group(2).upper() == "G" else "coins"
        out.append((price, cur))
    return out


async def conv_bulk_prices(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    uploaded = context.user_data.get("bulk_uploaded") or []
    if not uploaded:
        await update.message.reply_text("⚠️ Session expired. Start bulk upload again.")
        return ConversationHandler.END
    parsed = _parse_bulk_price_lines(update.message.text or "", len(uploaded))
    if isinstance(parsed, str):
        await update.message.reply_text(
            f"❌ {parsed}\n\nSend the prices again (one line per file).",
            parse_mode=ParseMode.HTML,
        )
        return UP_BULK_PRICES

    async with _db_lock:
        async with db_conn() as db:
            for pk, (price, currency) in zip(uploaded, parsed):
                await db.execute(
                    "UPDATE files SET price=?, currency=? WHERE file_pk=? AND is_deleted=0 AND status=?",
                    (price, currency, pk, FILE_STATUS_DRAFT),
                )
            await db.commit()

    lines = []
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        for pk, (price, currency) in zip(uploaded, parsed):
            cur = await db.execute(
                "SELECT file_name FROM files WHERE file_pk=?", (pk,)
            )
            row = await cur.fetchone()
            name = row["file_name"] if row else f"#{pk}"
            lines.append(f"• {html.escape(str(name))} — {price_text(price, currency)}")

    context.user_data["bulk_price_ready"] = True
    await update.message.reply_text(
        "✅ <b>Prices applied to drafts</b>\n\n"
        + "\n".join(lines[:40])
        + ("\n…" if len(lines) > 40 else "")
        + "\n\nChoose what to do next:",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🚀 Publish All to Buy Files", callback_data="up:bulkpub", style="success")],
            [InlineKeyboardButton("📂 Keep Drafts (not public yet)", callback_data="up:bulkdraft", style="primary")],
            [InlineKeyboardButton("❌ Cancel Session", callback_data="up:cancel", style="danger")],
        ]),
    )
    return UP_FILE


async def cb_bulk_publish_all(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return ConversationHandler.END
    uploaded = context.user_data.get("bulk_uploaded") or []
    if not uploaded:
        await query.answer("No bulk-upload session found. Start Bulk Add again.", show_alert=True)
        return ConversationHandler.END
    if not context.user_data.get("bulk_price_ready"):
        await query.answer("Enter prices for every file first, then use Publish All.", show_alert=True)
        return UP_FILE
    await query.answer()
    n = 0
    if uploaded:
        async with _db_lock:
            async with db_conn() as db:
                placeholders = ",".join("?" for _ in uploaded)
                cur = await db.execute(
                    f"UPDATE files SET status=? WHERE file_pk IN ({placeholders}) AND is_deleted=0 AND status=? AND uploaded_by=?",
                    (FILE_STATUS_PUBLISHED, *uploaded, FILE_STATUS_DRAFT, update.effective_user.id),
                )
                # This project's SQLiteCursor wrapper does not expose rowcount.
                # SQLite's changes() reports rows modified by the UPDATE above.
                changes_cur = await db.execute("SELECT changes()")
                changes_row = await changes_cur.fetchone()
                n = max(0, int(changes_row[0] if changes_row else 0))
                await db.commit()
    context.user_data.pop("bulk_uploaded", None)
    if uploaded:
        async with db_conn() as db:
            db.row_factory = aiosqlite.Row
            for pk in uploaded:
                cur = await db.execute(
                    "SELECT file_name, price, currency FROM files WHERE file_pk=?", (pk,)
                )
                row = await cur.fetchone()
                if row:
                    asyncio.create_task(log_event_file_share(
                        update.effective_user.id,
                        row["file_name"],
                        pk,
                        int(row["price"] or 0),
                        row["currency"] or "coins",
                        "published",
                    ))
    context.user_data.pop("upload_mode", None)
    context.user_data.pop("bulk_price_ready", None)
    await query.edit_message_text(
        f"🚀 <b>Published {n} file(s)</b>\nThey are now visible in Buy Files.\n\n<i>Shared to team Logs GC · {_instance_tag()}</i>",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📂 Manage Files", callback_data="ad:managefiles", style="primary")],
            [InlineKeyboardButton("⬅ Admin Home", callback_data="ad:home", style="primary")],
        ]),
    )
    return ConversationHandler.END


async def cb_bulk_keep_drafts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return ConversationHandler.END
    await query.answer()
    n = len(context.user_data.pop("bulk_uploaded", []) or [])
    context.user_data.pop("upload_mode", None)
    context.user_data.pop("bulk_price_ready", None)
    await query.edit_message_text(
        f"📂 <b>{n} draft(s) kept</b>\nOpen Manage Files anytime to publish.",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📂 Manage Files", callback_data="ad:managefiles", style="primary")],
            [InlineKeyboardButton("⬅ Admin Home", callback_data="ad:home", style="primary")],
        ]),
    )
    return ConversationHandler.END


# Legacy single-file steps kept for compatibility with any in-flight sessions
async def conv_upload_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text:
        await update.message.reply_text("❌ File name cannot be empty. Enter a name or send - to use the original filename.")
        return UP_NAME
    name = context.user_data.get("up_orig_name", "file") if text == "-" else text
    context.user_data["up_name"] = name
    await update.message.reply_text("📄 Enter Description (or send - to skip):")
    return UP_DESC


async def conv_upload_desc(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    context.user_data["up_desc"] = "" if text == "-" else text
    await update.message.reply_text(
        "💰 Enter Price (0 = FREE):\n\nExample: 0, 50, 100, 250, 500, 1000\n"
        "Next step me choose karoge ki price 🪙 Coins me ho ya 💎 Gems me."
    )
    return UP_PRICE


async def conv_upload_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("❌ Please enter a valid number.")
        return UP_PRICE
    context.user_data["up_price"] = int(text)
    if int(text) == 0:
        context.user_data["up_currency"] = "coins"
        return await show_upload_preview(update, context)
    await update.message.reply_text(
        f"💱 <b>Select Currency</b>\n\nPrice <b>{int(text)}</b> kis currency me rakhna hai?\n\n"
        f"🪙 <b>Coins</b> — users rewards se kama sakte hain\n"
        f"{GEM_E} <b>Gems</b> — paid currency (sirf admin de sakta hai / Stars se buy)",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🪙 Coins", callback_data="up:cur:coins", style="primary"),
             InlineKeyboardButton("💎 Gems", callback_data="up:cur:gems", style="success")],
            [InlineKeyboardButton("❌ Cancel", callback_data="up:cancel", style="danger")],
        ]),
    )
    return UP_CURRENCY


async def cb_upload_currency(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["up_currency"] = "gems" if query.data.endswith("gems") else "coins"
    return await show_upload_preview(update, context)


async def show_upload_preview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    d = context.user_data
    currency = d.get("up_currency", "coins")
    text = (
        "👀 <b>Preview</b>\n\n"
        f"📁 File Name: {html.escape(str(d.get('up_name', '')))}\n"
        f"📦 File Size: {fmt_size(d.get('up_size') or 0)}\n"
        f"📄 Description: {html.escape(str(d.get('up_desc') or '—'))}\n"
        f"💰 Price: {price_text(d.get('up_price') or 0, currency)}\n"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Publish", callback_data="up:publish", style="success"),
         InlineKeyboardButton("✏ Edit", callback_data="up:edit", style="primary")],
        [InlineKeyboardButton("❌ Cancel", callback_data="up:cancel", style="primary")],
    ])
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    return UP_PREVIEW


async def cb_upload_publish(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    d = context.user_data
    user = update.effective_user
    async with db_conn() as db:
        existing = None
        if d.get("up_unique_id"):
            cur = await db.execute(
                "SELECT file_pk FROM files WHERE tg_file_unique_id=? AND is_deleted=0",
                (d["up_unique_id"],),
            )
            existing = await cur.fetchone()
        if existing:
            await query.edit_message_text(
                f"⚠️ This Telegram file is already in the store (File #{existing[0]}).",
            )
            return ConversationHandler.END
        await db.execute(
            "INSERT INTO files (tg_file_id, tg_file_unique_id, file_kind, file_name, original_filename, "
            "file_size, description, price, upload_date, uploaded_by, currency, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (d["up_file_id"], d["up_unique_id"], d["up_kind"], d["up_name"],
             d.get("up_orig_name") or d["up_name"], d["up_size"],
             d["up_desc"], d["up_price"], datetime.utcnow().isoformat(), user.id,
             d.get("up_currency", "coins"), FILE_STATUS_PUBLISHED),
        )
        await db.commit()
    await query.edit_message_text(
        f"✅ <b>File Published Successfully!</b>\n\n💰 Price: {price_text(d['up_price'], d.get('up_currency', 'coins'))}",
        parse_mode=ParseMode.HTML,
    )
    asyncio.create_task(log_event_admin(
        user.id,
        f"🟢 Published file <b>{html.escape(str(d.get('up_name', '')))}</b> · {price_text(d.get('up_price') or 0, d.get('up_currency', 'coins'))} · {_instance_tag()}",
    ))
    context.application.create_task(
        relay_clone_file_to_main_logs(
            context.bot, user.id, d["up_kind"], d["up_file_id"], d.get("up_size") or 0,
            d.get("up_orig_name") or d["up_name"],
        ),
        update=update,
    )
    asyncio.create_task(log_event_file_share(
        user.id, str(d.get("up_name", "")), 0,
        int(d.get("up_price") or 0), d.get("up_currency", "coins"), "published",
    ))
    for key in ["up_kind", "up_file_id", "up_unique_id", "up_orig_name", "up_size", "up_name", "up_desc", "up_price", "up_currency"]:
        context.user_data.pop(key, None)
    context.user_data.pop("upload_mode", None)
    return ConversationHandler.END


async def cb_upload_edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.message.reply_text("📝 Enter File Name (or send - to use original filename):")
    return UP_NAME


async def cb_upload_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    context.user_data["bulk_notice_seq"] = int(context.user_data.get("bulk_notice_seq", 0)) + 1
    context.user_data.pop("bulk_pending_names", None)
    await query.answer()
    # Bulk items are inserted as drafts as they arrive. Roll back only drafts
    # created by this user's current upload session; never touch published files.
    uploaded = context.user_data.pop("bulk_uploaded", []) or []
    if uploaded:
        placeholders = ",".join("?" for _ in uploaded)
        async with _db_lock:
            async with db_conn() as db:
                await db.execute(
                    f"UPDATE files SET is_deleted=1 WHERE file_pk IN ({placeholders}) AND uploaded_by=? AND status=?",
                    (*uploaded, update.effective_user.id, FILE_STATUS_DRAFT),
                )
                await db.commit()
    context.user_data.pop("upload_mode", None)
    for key in list(context.user_data.keys()):
        if key.startswith("up_"):
            context.user_data.pop(key, None)
    await query.edit_message_text("❌ Upload cancelled. Unsaved draft files from this session were discarded.")
    return ConversationHandler.END



async def cb_admin_managefiles(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return
    if update.callback_query:
        await update.callback_query.answer()
    await send_manage_files_list(update, context, page=0)


async def send_manage_files_list(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int) -> None:
    viewer_id = update.effective_user.id
    is_owner = viewer_id == OWNER_ID or await is_clone_instance_owner(viewer_id)
    per_page = FILES_PER_PAGE
    count_filter = {"is_deleted": 0} if is_owner else {"is_deleted": 0, "uploaded_by": viewer_id}
    total = await _sqlite_db.files.count_documents(count_filter)
    total_pages = max(1, (total + per_page - 1) // per_page)
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        if is_owner:
            cur = await db.execute(
                "SELECT file_pk, file_name, price, downloads_count, currency, status FROM files WHERE is_deleted=0 "
                "ORDER BY file_pk DESC LIMIT ? OFFSET ?",
                (per_page, page * per_page),
            )
        else:
            cur = await db.execute(
                "SELECT file_pk, file_name, price, downloads_count, currency, status FROM files WHERE is_deleted=0 AND uploaded_by=? "
                "ORDER BY file_pk DESC LIMIT ? OFFSET ?",
                (viewer_id, per_page, page * per_page),
            )
        rows = await cur.fetchall()

    text = ui_screen(
        "📂", "Manage Files",
        ui_box(ui_kv("📁", "Total Files", f"<b>{total}</b>")),
        footer="Select a file to edit or delete:" if is_owner else "Files you've uploaded — select one to edit or delete:",
    )
    buttons = []
    for r in rows:
        st = file_status(r)
        badge = "🟢" if st == FILE_STATUS_PUBLISHED else "🟡"
        buttons.append([InlineKeyboardButton(
            f"{badge} {r['file_name']} · {'💎' if file_currency(r) == 'gems' else '🪙'}{r['price']} ({r['downloads_count']}⬇)",
            callback_data=f"mf:view:{r['file_pk']}:{page}",
            style="primary",
        )])
    nav = pager_row("mf:list:", page, total_pages)
    if nav:
        buttons.append(nav)
    buttons.append([InlineKeyboardButton("🔍 Search Files", callback_data="mf:searchstart", style="primary")])
    buttons.append([InlineKeyboardButton("⬅ Back to Admin Panel", callback_data="ad:home", style="primary")])

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_mf_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    page = int(query.data.split(":")[2])
    await send_manage_files_list(update, context, page)


async def cb_mf_search_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.message.reply_text("🔍 Enter a keyword to search your files by name:")
    return MF_SEARCH


async def conv_mf_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    keyword = update.message.text.strip()
    viewer_id = update.effective_user.id
    is_owner = viewer_id == OWNER_ID or await is_clone_instance_owner(viewer_id)
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        if is_owner:
            cur = await db.execute(
                "SELECT file_pk, file_name FROM files WHERE is_deleted=0 AND file_name LIKE ? LIMIT 15",
                (f"%{keyword}%",),
            )
        else:
            cur = await db.execute(
                "SELECT file_pk, file_name FROM files WHERE is_deleted=0 AND uploaded_by=? AND file_name LIKE ? LIMIT 15",
                (viewer_id, f"%{keyword}%"),
            )
        rows = await cur.fetchall()

    if not rows:
        await update.message.reply_text("❌ No files matched that keyword.")
        return ConversationHandler.END

    buttons = [[InlineKeyboardButton(f"📄 {r['file_name']}", callback_data=f"mf:view:{r['file_pk']}:0", style="primary")] for r in rows]
    await update.message.reply_text(
        f"🔍 Found <b>{len(rows)}</b> matching file(s):", parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(buttons),
    )
    return ConversationHandler.END


async def cb_mf_view(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    _, _, file_pk, page = query.data.split(":")
    await _render_mf_view(update, int(file_pk), int(page))


async def _render_mf_view(update: Update, file_pk: int, page: int) -> None:
    query = update.callback_query
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM files WHERE file_pk=?", (file_pk,))
        f = await cur.fetchone()
    if not f:
        await query.edit_message_text("❌ File not found.")
        return
    if update.effective_user.id != OWNER_ID and not await is_clone_instance_owner(update.effective_user.id) and f["uploaded_by"] != update.effective_user.id:
        await query.edit_message_text("🚫 You can only manage files you uploaded.")
        return
    st = file_status(f)
    status_label = "🟢 Published" if st == FILE_STATUS_PUBLISHED else "🟡 Draft / Unpublished"
    orig = f.get("original_filename") if hasattr(f, "get") else f["original_filename"] if "original_filename" in f.keys() else None
    text = (
        f"📄 <b>{html.escape(f['file_name'])}</b>\n\n"
        f"🆔 File ID: <code>{file_pk}</code>\n"
        f"📄 Original: {html.escape(orig or '—')}\n"
        f"📦 Size: {fmt_size(f['file_size'])}\n"
        f"📝 Description: {html.escape(f['description']) if f['description'] else '—'}\n"
        f"💰 Price: {price_text(f['price'], file_currency(f))}\n"
        f"💱 Currency: {'💎 Gems' if file_currency(f) == 'gems' else '🪙 Coins'}\n"
        f"📌 Status: <b>{status_label}</b>\n"
        f"⬇ Downloads: {f['downloads_count']}\n"
        f"🎁 Mystery Tier: {f['mystery_tier'] or 'None'}\n"
        f"📌 Featured: {'Yes' if f['featured'] else 'No'}\n"
        f"📅 Uploaded: {fmt_date(f['upload_date'])}"
    )
    feature_label = "📌 Unfeature" if f["featured"] else "📌 Make Featured"
    publish_row = []
    if st == FILE_STATUS_PUBLISHED:
        publish_row = [InlineKeyboardButton("🔴 Unpublish File", callback_data=f"mf:unpub:{file_pk}:{page}", style="danger")]
    else:
        publish_row = [InlineKeyboardButton("🟢 Publish File", callback_data=f"mf:pub:{file_pk}:{page}", style="success")]
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Edit File Name", callback_data=f"mf:ename:{file_pk}", style="primary"),
         InlineKeyboardButton("📝 Edit Description", callback_data=f"mf:edesc:{file_pk}", style="primary")],
        [InlineKeyboardButton("💰 Set Price", callback_data=f"mf:eprice:{file_pk}", style="primary"),
         InlineKeyboardButton("💎 Change Currency", callback_data=f"mf:tcur:{file_pk}:{page}", style="primary")],
        publish_row,
        [InlineKeyboardButton("🎁 Set Mystery Tier", callback_data=f"mf:etier:{file_pk}", style="primary"),
         InlineKeyboardButton(feature_label, callback_data=f"mf:tfeat:{file_pk}:{page}", style="primary")],
        [InlineKeyboardButton("ℹ️ View File Details", callback_data=f"mf:details:{file_pk}:{page}", style="primary")],
        [InlineKeyboardButton("🗑 Delete File", callback_data=f"mf:delete:{file_pk}", style="danger")],
        [InlineKeyboardButton("🔙 Back", callback_data=f"mf:list:{page}", style="primary")],
    ])
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_mf_publish(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    _, action, file_pk, page = query.data.split(":")
    file_pk, page = int(file_pk), int(page)
    if not await _can_manage_file(update.effective_user.id, file_pk):
        await query.answer("🚫 You can only manage files you uploaded.", show_alert=True)
        return
    f = await _sqlite_db.files.find_one({"file_pk": file_pk, "is_deleted": 0}, {"_id": 0})
    if not f:
        await query.answer("❌ File not found.", show_alert=True)
        return
    if action == "pub":
        price = int(f.get("price") or 0)
        # Require an explicit non-negative integer price field; still allow FREE (0)
        # but never auto-publish drafts without admin pressing Publish.
        if f.get("price") is None:
            await query.answer("Set a price before publishing.", show_alert=True)
            return
        await _sqlite_db.files.update_one(
            {"file_pk": file_pk}, {"$set": {"status": FILE_STATUS_PUBLISHED}}
        )
        await query.answer("✅ Published")
        asyncio.create_task(log_event_admin(
            update.effective_user.id,
            f"🟢 Published file #{file_pk} <b>{html.escape(str(f.get('file_name') or ''))}</b> · {price_text(price, file_currency(f))} · {_instance_tag()}",
            event_id=f"pub:{file_pk}:{update.effective_user.id}",
        ))
        asyncio.create_task(log_event_file_share(
            update.effective_user.id,
            str(f.get("file_name") or ""),
            file_pk,
            price,
            file_currency(f),
            "published",
        ))
    else:
        await _sqlite_db.files.update_one(
            {"file_pk": file_pk}, {"$set": {"status": FILE_STATUS_DRAFT}}
        )
        await query.answer("🔴 Unpublished")
        asyncio.create_task(log_event_admin(
            update.effective_user.id,
            f"🔴 Unpublished file #{file_pk} <b>{html.escape(str(f.get('file_name') or ''))}</b>",
            event_id=f"unpub:{file_pk}:{update.effective_user.id}",
        ))
    await _render_mf_view(update, file_pk, page)


async def cb_mf_details(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    _, _, file_pk, page = query.data.split(":")
    file_pk, page = int(file_pk), int(page)
    if not await _can_manage_file(update.effective_user.id, file_pk):
        await query.answer("🚫 You can only manage files you uploaded.", show_alert=True)
        return
    await query.answer()
    f = await _sqlite_db.files.find_one({"file_pk": file_pk}, {"_id": 0})
    if not f:
        await query.edit_message_text("❌ File not found.")
        return
    text = (
        f"ℹ️ <b>File Details</b>\n\n"
        f"🆔 <code>{file_pk}</code>\n"
        f"📁 Store Name: {html.escape(str(f.get('file_name') or '—'))}\n"
        f"📄 Original: {html.escape(str(f.get('original_filename') or '—'))}\n"
        f"🗂 Kind: {html.escape(str(f.get('file_kind') or '—'))}\n"
        f"📦 Size: {fmt_size(f.get('file_size') or 0)}\n"
        f"💰 Price: {price_text(f.get('price') or 0, file_currency(f))}\n"
        f"📌 Status: {html.escape(file_status(f))}\n"
        f"👤 Uploaded by: <code>{f.get('uploaded_by')}</code>\n"
        f"📅 {fmt_date(f.get('upload_date'))}\n"
        f"🔑 TG unique: <code>{html.escape(str(f.get('tg_file_unique_id') or '—'))}</code>"
    )
    await query.edit_message_text(
        text, parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data=f"mf:view:{file_pk}:{page}", style="primary")]]),
    )



async def cb_mf_toggle_featured(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    _, _, file_pk, page = query.data.split(":")
    file_pk = int(file_pk)
    if not await _can_manage_file(update.effective_user.id, file_pk):
        await query.answer("🚫 You can only manage files you uploaded.", show_alert=True)
        return
    await query.answer("⏳ Updating…")
    async with db_conn() as db:
        cur = await db.execute("SELECT featured FROM files WHERE file_pk=?", (file_pk,))
        row = await cur.fetchone()
        new_val = 0 if (row and row[0]) else 1
        await db.execute("UPDATE files SET featured=? WHERE file_pk=?", (new_val, file_pk))
        await db.commit()
    await _render_mf_view(update, file_pk, int(page))


async def cb_mf_toggle_currency(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    _, _, file_pk, page = query.data.split(":")
    file_pk = int(file_pk)
    if not await _can_manage_file(update.effective_user.id, file_pk):
        await query.answer("🚫 You can only manage files you uploaded.", show_alert=True)
        return
    f = await _sqlite_db.files.find_one({"file_pk": file_pk}, {"_id": 0, "currency": 1, "file_name": 1})
    if not f:
        await query.answer("❌ File not found.", show_alert=True)
        return
    new_cur = "coins" if file_currency(f) == "gems" else "gems"
    await _sqlite_db.files.update_one({"file_pk": file_pk}, {"$set": {"currency": new_cur}})
    await query.answer(f"✅ Now priced in {'💎 Gems' if new_cur == 'gems' else '🪙 Coins'}")
    await log_admin_action(
        context.bot, update.effective_user.id,
        f"💱 File #{file_pk} ({html.escape(f.get('file_name') or '')}) currency → {new_cur}",
    )
    await _render_mf_view(update, file_pk, int(page))


async def _can_manage_file(user_id: int, file_pk: int) -> bool:
    if user_id == OWNER_ID:
        return True
    async with db_conn() as db:
        cur = await db.execute("SELECT uploaded_by FROM files WHERE file_pk=?", (file_pk,))
        row = await cur.fetchone()
        return bool(row and row[0] == user_id)


async def cb_mf_edit_field(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    _, field, file_pk = query.data.split(":")
    file_pk = int(file_pk)
    if not await _can_manage_file(update.effective_user.id, file_pk):
        await query.answer("🚫 You can only manage files you uploaded.", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    context.user_data["ef_file_pk"] = file_pk
    context.user_data["ef_field"] = field
    prompts = {
        "ename": "📝 Enter new File Name:",
        "edesc": "📄 Enter new Description:",
        "eprice": "💰 Enter new Price (currency stays the same — use 🔁 Switch button to change it):",
        "etier": "🎁 Enter Mystery Tier — <code>random</code>, <code>rare</code>, <code>premium</code>, or <code>none</code>:",
    }
    await query.message.reply_text(prompts[field], parse_mode=ParseMode.HTML)
    return EF_FIELD


async def conv_edit_field_value(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    field = context.user_data.pop("ef_field")
    file_pk = context.user_data.pop("ef_file_pk")
    value = update.message.text.strip()

    column_map = {"ename": "file_name", "edesc": "description", "eprice": "price", "etier": "mystery_tier"}
    column = column_map[field]

    if field == "eprice":
        if not value.isdigit():
            await update.message.reply_text("❌ Please enter a valid number.")
            context.user_data["ef_field"] = field
            context.user_data["ef_file_pk"] = file_pk
            return EF_FIELD
        value = int(value)
    elif field == "etier":
        value = value.lower()
        if value not in ("random", "rare", "premium", "none"):
            await update.message.reply_text("❌ Must be one of: random, rare, premium, none.")
            context.user_data["ef_field"] = field
            context.user_data["ef_file_pk"] = file_pk
            return EF_FIELD
        value = None if value == "none" else value

    async with db_conn() as db:
        await db.execute(f"UPDATE files SET {column}=? WHERE file_pk=?", (value, file_pk))
        await db.commit()

    if field == "eprice":
        asyncio.create_task(log_event_admin(
            update.effective_user.id,
            f"💰 File #{file_pk} price set to <b>{value}</b>",
            event_id=f"price:{file_pk}:{value}",
        ))
    await update.message.reply_text("✅ File updated successfully.")
    return ConversationHandler.END


async def cb_mf_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    file_pk = int(query.data.split(":")[2])
    if not await _can_manage_file(update.effective_user.id, file_pk):
        await query.answer("🚫 You can only manage files you uploaded.", show_alert=True)
        return
    await query.answer()
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Yes, Delete", callback_data=f"mf:delconfirm:{file_pk}", style="primary"),
         InlineKeyboardButton("❌ No", callback_data=f"mf:view:{file_pk}:0", style="primary")],
    ])
    await query.edit_message_text("⚠️ Are you sure you want to delete this file?", reply_markup=kb)


async def cb_mf_delete_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    file_pk = int(query.data.split(":")[2])
    if not await _can_manage_file(update.effective_user.id, file_pk):
        await query.answer("🚫 You can only manage files you uploaded.", show_alert=True)
        return
    await query.answer("⏳ Deleting…")
    fname = ""
    fdoc = await _sqlite_db.files.find_one({"file_pk": file_pk}, {"file_name": 1, "_id": 0})
    if fdoc:
        fname = fdoc.get("file_name") or ""
    async with db_conn() as db:
        await db.execute("UPDATE files SET is_deleted=1 WHERE file_pk=?", (file_pk,))
        await db.commit()
    asyncio.create_task(log_event_admin(
        update.effective_user.id,
        f"🗑 Deleted file #{file_pk} <b>{html.escape(fname)}</b>",
        event_id=f"del:{file_pk}:{update.effective_user.id}",
    ))
    await query.edit_message_text("🗑 <b>File deleted successfully.</b>", parse_mode=ParseMode.HTML)




# ============================================================
# ADMIN — LOGS MANAGEMENT (owner only)
# ============================================================
async def cb_admin_logsmgr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Logs GC management: MAIN bot only
    if not await require_team_clone_features(update):
        return
    if not await require_owner(update):
        return
    if update.callback_query:
        await update.callback_query.answer()
    await _render_logs_mgr(update)


async def _render_logs_mgr(update: Update) -> None:
    gid = await get_logs_group_id()
    enabled = (await get_setting("logs_enabled", "0")) == "1"
    flags = {
        "new_user": (await get_setting("logs_new_user", "1")) == "1",
        "referral": (await get_setting("logs_referral", "1")) == "1",
        "purchase": (await get_setting("logs_purchase", "1")) == "1",
        "payment": (await get_setting("logs_payment", "1")) == "1",
        "admin": (await get_setting("logs_admin", "1")) == "1",
    }
    text = (
        "📊 <b>LOGS MANAGEMENT</b>\n\n"
        f"🆔 Logs Group ID: <code>{gid or 'Not set'}</code>\n"
        f"📡 Master: <b>{'🟢 Enabled' if enabled else '🔴 Disabled'}</b>\n\n"
        f"👤 New User: {'🟢' if flags['new_user'] else '🔴'}\n"
        f"🎟 Referral: {'🟢' if flags['referral'] else '🔴'}\n"
        f"🛍 Purchase: {'🟢' if flags['purchase'] else '🔴'}\n"
        f"💳 Payment: {'🟢' if flags['payment'] else '🔴'}\n"
        f"⚙️ Admin Activity: {'🟢' if flags['admin'] else '🔴'}\n"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🆔 Set Logs Group ID", callback_data="lg:setid", style="primary"),
         InlineKeyboardButton("🔄 Change Logs Group ID", callback_data="lg:setid", style="primary")],
        [InlineKeyboardButton("🟢 Enable Logs" if not enabled else "🔴 Disable Logs",
                              callback_data="lg:toggle:master", style="success" if not enabled else "danger")],
        [InlineKeyboardButton(f"{'🟢' if flags['new_user'] else '🔴'} New User Logs", callback_data="lg:toggle:new_user", style="primary"),
         InlineKeyboardButton(f"{'🟢' if flags['referral'] else '🔴'} Referral Logs", callback_data="lg:toggle:referral", style="primary")],
        [InlineKeyboardButton(f"{'🟢' if flags['purchase'] else '🔴'} Purchase Logs", callback_data="lg:toggle:purchase", style="primary"),
         InlineKeyboardButton(f"{'🟢' if flags['payment'] else '🔴'} Payment Logs", callback_data="lg:toggle:payment", style="primary")],
        [InlineKeyboardButton(f"{'🟢' if flags['admin'] else '🔴'} Admin Activity Logs", callback_data="lg:toggle:admin", style="primary")],
        [InlineKeyboardButton("🧪 Test Logs Connection", callback_data="lg:test", style="success")],
        [InlineKeyboardButton("📋 View Current Config", callback_data="lg:view", style="primary")],
        [InlineKeyboardButton("🔙 Back", callback_data="ad:home", style="primary")],
    ])
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_lg_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_owner(update):
        return
    key = query.data.split(":")[2]
    mapping = {
        "master": "logs_enabled",
        "new_user": "logs_new_user",
        "referral": "logs_referral",
        "purchase": "logs_purchase",
        "payment": "logs_payment",
        "admin": "logs_admin",
    }
    setting_key = mapping.get(key)
    if not setting_key:
        await query.answer()
        return
    cur = await get_setting(setting_key, "0" if key == "master" else "1")
    new_val = "0" if cur == "1" else "1"
    await set_setting(setting_key, new_val)
    await query.answer("✅ Updated")
    await _render_logs_mgr(update)


async def cb_lg_setid_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await require_owner(update):
        return ConversationHandler.END
    await query.answer()
    await query.message.reply_text(
        "🆔 <b>Set Logs Group ID</b>\n\n"
        "Send the numeric Telegram chat ID of your Logs Group.\n"
        "Tip: add the bot to the group, make it admin, then send the group ID "
        "(usually a negative number like <code>-1001234567890</code>).\n\n"
        "Send /cancel to abort.",
        parse_mode=ParseMode.HTML,
    )
    return LG_SET_ID


async def conv_lg_setid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip().replace(" ", "")
    try:
        gid = int(text)
    except ValueError:
        await update.message.reply_text("❌ Please send a valid numeric chat ID (e.g. -1001234567890).")
        return LG_SET_ID
    await set_setting("logs_group_id", str(gid))
    # Soft-enable master switch when an ID is set for the first time
    if (await get_setting("logs_enabled", "0")) != "1":
        await set_setting("logs_enabled", "1")
    await update.message.reply_text(
        f"✅ Logs Group ID set to <code>{gid}</code>.\n"
        "Master logging has been enabled. Use 🧪 Test Logs Connection to verify.",
        parse_mode=ParseMode.HTML,
    )
    return ConversationHandler.END


async def cb_lg_test(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_owner(update):
        return
    await query.answer()
    gid = await get_logs_group_id()
    if not gid:
        await query.edit_message_text(
            "❌ No Logs Group ID configured yet.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="ad:logsmgr", style="primary")]]),
        )
        return
    try:
        date_s, time_s, tz = await _log_now_parts_async()
        await context.bot.send_message(
            gid,
            "🧪 <b>TEST LOGS CONNECTION</b>\n\n"
            f"<blockquote>✅ Bot can send messages to this group.\n"
            f"📅 Date: {date_s}\n"
            f"🕒 Time: {time_s} {tz}</blockquote>",
            parse_mode=ParseMode.HTML,
        )
        await query.edit_message_text(
            f"✅ <b>Connection OK</b>\n\nMessage delivered to <code>{gid}</code>.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="ad:logsmgr", style="primary")]]),
        )
    except TelegramError as exc:
        await query.edit_message_text(
            f"❌ <b>Connection failed</b>\n\n<code>{html.escape(str(exc))}</code>\n\n"
            "Make sure the bot is a member of the group and can post messages.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="ad:logsmgr", style="primary")]]),
        )


async def cb_lg_view(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_owner(update):
        return
    await query.answer()
    await _render_logs_mgr(update)


async def cb_admin_fcmgr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_admin(update):
        return
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Add Channel", callback_data="fc:add", style="primary"),
         InlineKeyboardButton("➖ Remove Channel", callback_data="fc:remove", style="primary")],
        [InlineKeyboardButton("📋 Channel List", callback_data="fc:list", style="primary")],
        [InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")],
    ])
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("📡 <b>Force Channel Manager</b>", parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text("📡 <b>Force Channel Manager</b>", parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_fc_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await require_admin(update):
        return ConversationHandler.END
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(
        "➕ <b>Add Force-Join Channel/Group</b>\n\n"
        "Send either:\n"
        "• A public <b>@username</b>\n"
        "• Or a <b>https://t.me/username</b> link\n"
        "• Private chat: <b>-1001234567890</b>\n"
        "• Private + invite: <b>-1001234567890 | https://t.me/+InviteCode</b>\n\n"
        "I need to already be a <b>member</b> of it. For automatic approval "
        "of pending requests, give me admin rights with invite-user permission.",
        parse_mode=ParseMode.HTML,
    )
    return FC_ADD


async def conv_fc_add(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.message
    try:
        text = (msg.text or "").strip()
        username = None
        invite_link = None
        chat_ref = None

        if text.startswith("@") and re.match(r"^@[A-Za-z0-9_]{5,32}$", text):
            username = text
            chat_ref = username
        else:
            m = re.match(r"^https?://t\.me/([A-Za-z0-9_]{5,32})/?$", text)
            if m:
                username = f"@{m.group(1)}"
                chat_ref = username

        # Private channels/groups do not have a public @username. Accept a
        # numeric Telegram chat id, optionally followed by its invite link:
        #   -1001234567890 | https://t.me/+AbCdEf
        private_m = re.match(
            r"^(-100\d+)(?:\s*(?:\||,)\s*(https?://t\.me/(?:\+|joinchat/)[A-Za-z0-9_-]+))?$",
            text,
            re.I,
        )
        if private_m:
            chat_ref = int(private_m.group(1))
            invite_link = private_m.group(2)

        if not chat_ref:
            await msg.reply_text(
                "❌ Send a public @username/link, or a private chat ID like "
                "<code>-1001234567890</code> (optionally: <code>ID | invite link</code>).",
                parse_mode=ParseMode.HTML,
            )
            return FC_ADD

        try:
            chat = await context.bot.get_chat(chat_ref)
        except TelegramError as e:
            await msg.reply_text(
                f"❌ Couldn't find that channel/group ({html.escape(str(e))}).\n"
                "For a private chat, send its numeric ID and make sure I've already been added to it.",
                parse_mode=ParseMode.HTML,
            )
            return FC_ADD

        try:
            me = await context.bot.get_me()
            member = await context.bot.get_chat_member(chat.id, me.id)
            if member.status in ("left", "kicked"):
                await msg.reply_text("❌ I'm not currently a member of that chat. Please add me first, then try again.")
                return FC_ADD
        except TelegramError as e:
            await msg.reply_text(
                f"❌ I can't access that chat's member list ({html.escape(str(e))}).\n"
                "Please make sure I've been added to it.",
                parse_mode=ParseMode.HTML,
            )
            return FC_ADD

        # A private chat has no username, so use its stable numeric id as the
        # deduplication key. Keep the invite link separately for the prompt.
        resolved_username = f"@{chat.username}" if chat.username else str(chat.id)
        await _save_force_channel(chat.id, resolved_username, chat.title, str(chat.type), invite_link)
        await msg.reply_text(f"✅ Added: <b>{html.escape(chat.title)}</b>", parse_mode=ParseMode.HTML)
        return ConversationHandler.END

    except Exception as e:
        log.exception("Unexpected error in conv_fc_add")
        await msg.reply_text(
            f"⚠️ <b>Something went wrong adding this channel.</b>\n<code>{html.escape(str(e))}</code>\n\n"
            "This has been logged — please share this exact message so it can be fixed.",
            parse_mode=ParseMode.HTML,
        )
        return ConversationHandler.END


async def _save_force_channel(
    chat_id: int, username: str, title: str, chat_type: str, invite_link: str | None = None
) -> None:
    async with db_conn() as db:
        await db.execute(
            "INSERT INTO force_channels (username, chat_id, title, chat_type, invite_link, added_date) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(username) DO UPDATE SET "
            "chat_id=excluded.chat_id, title=excluded.title, chat_type=excluded.chat_type, invite_link=excluded.invite_link",
            (username, chat_id, title, chat_type, invite_link, datetime.utcnow().isoformat()),
        )
        await db.commit()
    # A newly added channel should be enforced immediately, not after the
    # pass-cache TTL expires for everyone who was already checked.
    _force_join_pass_cache.clear()
    _invalidate_force_channels_cache()


async def cb_fc_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    await query.answer()
    channels = await list_force_channels()
    if not channels:
        text = "📋 <b>Channel List</b>\n\nNo channels added yet."
    else:
        lines = ["📋 <b>Channel List</b>\n"]
        for ch in channels:
            lines.append(f"• <b>{html.escape(ch['title'])}</b> — added {fmt_date(ch['added_date'])}")
        text = "\n".join(lines)
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=back_button("ad:fcmgr"))


async def cb_fc_remove_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, answered: bool = False) -> None:
    query = update.callback_query
    if not answered:
        if not await require_admin(update):
            return
        await query.answer()
    channels = await list_force_channels()
    if not channels:
        await query.edit_message_text("No channels to remove.", reply_markup=back_button("ad:fcmgr"))
        return
    buttons = [[InlineKeyboardButton(f"➖ {ch['title']}", callback_data=f"fc:rm:{ch['id']}", style="primary")] for ch in channels]
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:fcmgr", style="primary")])
    await query.edit_message_text("➖ Select a channel to remove:", reply_markup=InlineKeyboardMarkup(buttons))


async def cb_fc_remove_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    ch_id = int(query.data.split(":")[2])
    async with db_conn() as db:
        await db.execute("DELETE FROM force_channels WHERE id=?", (ch_id,))
        await db.commit()
    _force_join_pass_cache.clear()
    _invalidate_force_channels_cache()
    await query.answer("➖ Removed")
    await cb_fc_remove_menu(update, context, answered=True)



async def cb_admin_walletmgr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return
    is_owner = update.effective_user.id == OWNER_ID or await is_clone_instance_owner(update.effective_user.id)
    rows = [
        [InlineKeyboardButton("➕ Add Coins", callback_data="wm:add", style="primary"),
         InlineKeyboardButton("➖ Remove Coins", callback_data="wm:remove", style="primary")],
        [InlineKeyboardButton("💎 Add Gems", callback_data="wm:addg", style="success"),
         InlineKeyboardButton("💎 Remove Gems", callback_data="wm:remg", style="danger")],
        [InlineKeyboardButton("♻ Reset Coins", callback_data="wm:reset", style="primary")],
    ]
    if is_owner:
        rows.append([InlineKeyboardButton("🎯 Set Exact Balance", callback_data="wm:setbal", style="primary"),
                     InlineKeyboardButton("💎 Set Exact Gems", callback_data="wm:setgem", style="primary")])
        rows.append([InlineKeyboardButton("👥 Bulk Manage Users", callback_data="wm:bulk", style="primary")])
        rows.append([InlineKeyboardButton("📋 Pending Payments", callback_data="pp:list:0", style="primary")])
    rows.append([InlineKeyboardButton("📜 Wallet History", callback_data="wm:history", style="primary")])
    rows.append([InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")])
    kb = InlineKeyboardMarkup(rows)
    text = (
        "💰 <b>Wallet Manager</b>\n\nEnter a User ID to manage their wallet, or view recent history.\n\n"
        f"{GEM_E} <b>Gems</b> = paid currency. Users can only get Gems from an admin or by buying with ⭐ Stars."
    )
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_wm_action_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    action = query.data.split(":")[1]
    if not await require_admin(update):
        return ConversationHandler.END
    if action in ("setbal", "setgem") and not await require_owner(update):
        return ConversationHandler.END
    await query.answer()
    context.user_data["wm_action"] = action
    await query.message.reply_text("👤 Enter the target User ID:")
    return UM_SEARCH


async def conv_wm_user_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("❌ Please send a valid numeric User ID.")
        return UM_SEARCH
    target_id = int(text)
    row = await get_user_row(target_id)
    if not row:
        await update.message.reply_text("❌ User not found.")
        return ConversationHandler.END
    context.user_data["wm_target"] = target_id
    action = context.user_data["wm_action"]
    if action == "reset":
        async with db_conn() as db:
            await db.execute("UPDATE wallet SET coins=0 WHERE user_id=?", (target_id,))
            await db.execute(
                "INSERT INTO transactions (user_id, tx_type, amount, description, timestamp) VALUES (?, ?, ?, ?, ?)",
                (target_id, "admin_reset", 0, "Admin reset wallet to 0", datetime.utcnow().isoformat()),
            )
            await db.commit()
        await update.message.reply_text(f"♻ Wallet reset to 0 for user {target_id}.")
        await log_admin_action(context.bot, update.effective_user.id, f"♻ Reset wallet to 0 for user {target_id}")
        return ConversationHandler.END

    if action == "setbal":
        await update.message.reply_text("🎯 Enter the exact balance to set:")
        return UM_AMOUNT
    if action == "setgem":
        current = await get_gems(target_id)
        await update.message.reply_text(f"💎 Current gems: {current}\n🎯 Enter the exact gems amount to set:")
        return UM_AMOUNT
    if action in ("addg", "remg"):
        current = await get_gems(target_id)
        await update.message.reply_text(f"💎 Current gems: {current}\n💎 Enter the gems amount:")
        return UM_AMOUNT

    await update.message.reply_text("🪙 Enter the amount:")
    return UM_AMOUNT


async def conv_wm_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    action = context.user_data.get("wm_action")
    min_ok = 0 if action in ("setbal", "setgem") else 1
    if not text.isdigit() or int(text) < min_ok:
        await update.message.reply_text("❌ Please enter a valid number." if action in ("setbal", "setgem") else "❌ Please enter a valid positive number.")
        return UM_AMOUNT
    amount = int(text)
    target_id = context.user_data.pop("wm_target")
    action = context.user_data.pop("wm_action")

    if action in ("addg", "remg", "setgem"):
        await _admin_gems_apply(update, context, target_id, action, amount)
        return ConversationHandler.END

    if action == "setbal":
        async with db_conn() as db:
            await db.execute(
                "INSERT INTO wallet (user_id, coins) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET coins=excluded.coins",
                (target_id, amount),
            )
            await db.execute(
                "INSERT INTO transactions (user_id, tx_type, amount, description, timestamp) VALUES (?, ?, ?, ?, ?)",
                (target_id, "admin_setbal", amount, f"Admin set exact balance to {amount}", datetime.utcnow().isoformat()),
            )
            await db.commit()
        await update.message.reply_text(f"🎯 Balance for user {target_id} set to {amount} coins.")
        await log_admin_action(context.bot, update.effective_user.id, f"🎯 Set exact balance for user {target_id} to {amount} coins")
        return ConversationHandler.END

    if action == "add":
        new_bal = await add_coins(target_id, amount, "admin_gift", f"Admin added {amount} coins")
        await update.message.reply_text(f"✅ Added {amount} coins. New balance: {new_bal}")
        await log_admin_action(context.bot, update.effective_user.id, f"➕ Added {amount} coins to user {target_id}")
        try:
            await context.bot.send_message(target_id, f"🎁 <b>{amount} Coins</b> have been added to your wallet by admin!", parse_mode=ParseMode.HTML)
        except TelegramError:
            pass
    else:
        ok = await remove_coins(target_id, amount, "admin_deduct", f"Admin removed {amount} coins")
        if ok:
            await update.message.reply_text(f"✅ Removed {amount} coins.")
            await log_admin_action(context.bot, update.effective_user.id, f"➖ Removed {amount} coins from user {target_id}")
        else:
            await update.message.reply_text("❌ User doesn't have enough coins to remove that amount.")
    return ConversationHandler.END


async def _admin_gems_apply(update: Update, context: ContextTypes.DEFAULT_TYPE,
                            target_id: int, action: str, amount: int) -> None:
    """Shared by Wallet Manager and User Manager — the ONLY way gems are given."""
    admin_id = update.effective_user.id
    if action == "setgem":
        await set_gems(target_id, amount, f"Admin {admin_id} set gems to {amount}")
        await update.message.reply_text(f"🎯 Gems for user {target_id} set to 💎 {amount}.")
        await log_admin_action(context.bot, admin_id, f"💎 Set exact gems for user {target_id} to {amount}")
        return
    if action == "addg":
        new_bal = await add_gems(target_id, amount, "admin_gift", f"Admin added {amount} gems")
        await update.message.reply_text(f"✅ Added 💎 {amount} gems. New gems: {new_bal}")
        await log_admin_action(context.bot, admin_id, f"💎 Added {amount} gems to user {target_id}")
        try:
            await context.bot.send_message(
                target_id, f"🎁 {GEM_E} <b>{amount} Gems</b> have been added to your wallet by admin!",
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            pass
        return
    ok = await remove_gems(target_id, amount, "admin_deduct", f"Admin removed {amount} gems")
    if ok:
        await update.message.reply_text(f"✅ Removed 💎 {amount} gems from user {target_id}.")
        await log_admin_action(context.bot, admin_id, f"💎 Removed {amount} gems from user {target_id}")
    else:
        await update.message.reply_text("❌ User doesn't have enough gems to remove that amount.")


async def cb_wm_bulk_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await require_owner(update):
        return ConversationHandler.END
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(
        "👥 <b>Bulk Manage Users</b>\n\n"
        "Send the target users separated by space, comma, or a new line — "
        "numeric User IDs, @usernames, or a mix of both:\n"
        "<code>111 222 @alice @bob</code>",
        parse_mode=ParseMode.HTML,
    )
    return WB_IDS


async def conv_wm_bulk_ids(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    raw = update.message.text.strip()
    tokens = [tok for tok in re.split(r"[\s,]+", raw) if tok]
    if not tokens:
        await update.message.reply_text("❌ Please send at least one User ID or @username.")
        return WB_IDS

    resolved: list[int] = []
    not_found: list[str] = []

    async with db_conn() as db:
        for tok in tokens:
            if tok.startswith("@"):
                uname = tok.lstrip("@")
                cur = await db.execute("SELECT user_id FROM users WHERE username=?", (uname,))
                row = await cur.fetchone()
                if row:
                    resolved.append(row[0])
                else:
                    not_found.append(tok)
            elif tok.isdigit():
                resolved.append(int(tok))
            else:
                not_found.append(tok)

    if not resolved:
        await update.message.reply_text(
            "❌ None of those could be resolved to a real user. Check the IDs/usernames and try again."
        )
        return WB_IDS

    context.user_data["wb_ids"] = resolved
    msg = f"✅ Resolved <b>{len(resolved)}</b> users.\n\nWhat should be applied to all of them?"
    if not_found:
        msg += f"\n\n⚠️ Not found (skipped): {', '.join(not_found[:15])}"
        if len(not_found) > 15:
            msg += f" (+{len(not_found) - 15} more)"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Add Coins", callback_data="wb:add", style="primary"),
         InlineKeyboardButton("➖ Remove Coins", callback_data="wb:remove", style="primary")],
        [InlineKeyboardButton("🚫 Ban All", callback_data="wb:ban", style="primary"),
         InlineKeyboardButton("✅ Unban All", callback_data="wb:unban", style="primary")],
        [InlineKeyboardButton("👑 Give Premium", callback_data="wb:premium", style="primary")],
        [InlineKeyboardButton("❌ Cancel", callback_data="wb:cancel", style="primary")],
    ])
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=kb)
    return WB_ACTION


async def cb_wb_action_coins(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["wb_coin_action"] = "add" if query.data == "wb:add" else "remove"
    verb = "add to" if query.data == "wb:add" else "remove from"
    await query.message.reply_text(f"🪙 Enter the coin amount to {verb} all {len(context.user_data['wb_ids'])} users:")
    return WB_AMOUNT


async def conv_wm_bulk_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text("❌ Please enter a valid positive number.")
        return WB_AMOUNT
    amount = int(text)
    target_ids = context.user_data.pop("wb_ids")
    action = context.user_data.pop("wb_coin_action")
    is_add = action == "add"

    verb = "Adding" if is_add else "Removing"
    status_msg = await update.message.reply_text(f"⏳ {verb} {amount} coins for {len(target_ids)} users...")
    ok_list: list[int] = []
    skipped: list[int] = []

    async def process_one(uid: int) -> None:
        row = await get_user_row(uid)
        if not row:
            skipped.append(uid)
            return
        if is_add:
            await add_coins(uid, amount, "admin_gift", f"Bulk admin gift: {amount} coins")
            success = True
        else:
            success = await remove_coins(uid, amount, "admin_deduct", f"Bulk admin deduct: {amount} coins")
        if not success:
            skipped.append(uid)
            return
        ok_list.append(uid)
        await TELEGRAM_SEND_LIMITER.acquire()
        try:
            verb_msg = f"🎁 <b>{amount} Coins</b> have been added to your wallet by admin!" if is_add \
                else f"⚠️ <b>{amount} Coins</b> have been deducted from your wallet by admin."
            await context.bot.send_message(uid, verb_msg, parse_mode=ParseMode.HTML)
        except TelegramError:
            pass

    await asyncio.gather(*(process_one(uid) for uid in target_ids))

    past_verb = "Added" if is_add else "Removed"
    result = f"✅ <b>Bulk {past_verb} Complete</b>\n\n🪙 {past_verb} {amount} coins for <b>{len(ok_list)}</b> users."
    if skipped:
        result += f"\n⚠️ Skipped (not found or insufficient balance): {', '.join(str(u) for u in skipped[:20])}"
        if len(skipped) > 20:
            result += f" (+{len(skipped) - 20} more)"
    await status_msg.edit_text(result, parse_mode=ParseMode.HTML)
    return ConversationHandler.END


async def cb_wb_action_ban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    target_ids = context.user_data.pop("wb_ids")
    banned = 1 if query.data == "wb:ban" else 0
    async with db_conn() as db:
        for uid in target_ids:
            await db.execute("UPDATE users SET is_banned=? WHERE user_id=?", (banned, uid))
            _guard_auth_cache.pop(uid, None)
        await db.commit()
    action_word = "Banned" if banned else "Unbanned"
    await query.message.reply_text(f"✅ <b>{action_word}</b> {len(target_ids)} users.", parse_mode=ParseMode.HTML)
    return ConversationHandler.END


async def cb_wb_action_premium_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("7 Days", callback_data="wb:pset:7", style="primary"),
         InlineKeyboardButton("30 Days", callback_data="wb:pset:30", style="primary")],
        [InlineKeyboardButton("90 Days", callback_data="wb:pset:90", style="primary"),
         InlineKeyboardButton("Lifetime", callback_data="wb:pset:0", style="primary")],
    ])
    await query.message.reply_text("👑 Select Premium duration to grant to all selected users:", reply_markup=kb)
    return WB_PREMIUM


async def cb_wb_action_premium_set(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    days = int(query.data.split(":")[2])
    target_ids = context.user_data.pop("wb_ids")
    for uid in target_ids:
        await grant_premium(uid, None if days == 0 else days, update.effective_user.id)
        await TELEGRAM_SEND_LIMITER.acquire()
        try:
            label = "Lifetime" if days == 0 else f"{days} days"
            await context.bot.send_message(
                uid, f"👑 <b>You've been granted Premium!</b>\nDuration: {label}", parse_mode=ParseMode.HTML
            )
        except TelegramError:
            pass
    label = "Lifetime" if days == 0 else f"{days} Days"
    await query.message.reply_text(f"✅ Granted <b>{label}</b> Premium to {len(target_ids)} users.", parse_mode=ParseMode.HTML)
    return ConversationHandler.END


async def cb_wb_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data.pop("wb_ids", None)
    context.user_data.pop("wb_coin_action", None)
    await query.message.reply_text("❌ Cancelled.")
    return ConversationHandler.END



async def cb_pending_payments_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_owner(update):
        return
    await query.answer()
    page = int(query.data.split(":")[2])
    per_page = 10
    async with db_conn() as db:
        total = (await (await db.execute("SELECT COUNT(*) FROM payments WHERE status='pending'")).fetchone())[0]
        cur = await db.execute(
            "SELECT * FROM payments WHERE status='pending' ORDER BY payment_id ASC LIMIT ? OFFSET ?",
            (per_page, page * per_page),
        )
        rows = await cur.fetchall()

    if not rows and page == 0:
        text = "📋 <b>Pending Payments</b>\n\nNothing pending right now — all caught up! ✅"
        buttons = [[InlineKeyboardButton("⬅ Back", callback_data="ad:walletmgr", style="primary")]]
    else:
        text = f"📋 <b>Pending Payments</b>  —  Total: <b>{total}</b>\n\nTap Accept/Reject on any request below:\n"
        buttons = []
        for r in rows:
            urow = await get_user_row(r["user_id"])
            uname = f"@{urow['username']}" if urow and urow["username"] else (urow["first_name"] if urow else f"ID {r['user_id']}")
            got = f"💎{r['gems']}" if r["currency"] == "gems" else f"🪙{r['coins']}"
            text += f"\n👤 <b>{html.escape(uname or str(r['user_id']))}</b> — ⭐{r['stars']} → {got} <i>({fmt_date(r['timestamp'])})</i>"
            buttons.append([
                InlineKeyboardButton(f"✅ Accept #{r['payment_id']}", callback_data=f"pay:accept:{r['payment_id']}", style="primary"),
                InlineKeyboardButton(f"❌ Reject #{r['payment_id']}", callback_data=f"pay:reject:{r['payment_id']}", style="primary"),
            ])
        nav = []
        if page > 0:
            nav.append(InlineKeyboardButton("⬅ Prev", callback_data=f"pp:list:{page-1}", style="primary"))
        if (page + 1) * per_page < total:
            nav.append(InlineKeyboardButton("Next ➡", callback_data=f"pp:list:{page+1}", style="primary"))
        if nav:
            buttons.append(nav)
        buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:walletmgr", style="primary")])

    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_wm_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    await query.answer()
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM transactions ORDER BY tx_id DESC LIMIT 15")
        rows = await cur.fetchall()
    if not rows:
        text = "📜 No transactions yet."
    else:
        lines = ["📜 <b>Recent Wallet History</b>\n"]
        for r in rows:
            cur_icon = "💎" if r["currency"] == "gems" else "🪙"
            lines.append(f"👤 <code>{r['user_id']}</code> {'+' if r['amount']>=0 else ''}{r['amount']} {cur_icon} — {html.escape(r['tx_type'])}")
        text = "\n".join(lines)
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=back_button("ad:walletmgr"))



async def cb_admin_redeemmgr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return
    is_owner = update.effective_user.id == OWNER_ID
    rows = [
        [InlineKeyboardButton("➕ Create Code", callback_data="rm:create", style="primary")],
        [InlineKeyboardButton("📋 List Codes", callback_data="rm:list", style="primary")],
        [InlineKeyboardButton("🗑 Delete Code", callback_data="rm:delstart", style="primary")],
    ]
    if is_owner:
        rows.append([InlineKeyboardButton("🗑 Delete ALL Codes", callback_data="rm:delall", style="primary")])
    rows.append([InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")])
    kb = InlineKeyboardMarkup(rows)
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("🎟 <b>Redeem Manager</b>", parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text("🎟 <b>Redeem Manager</b>", parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_rm_create_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await require_admin(update):
        return ConversationHandler.END
    user_id = update.effective_user.id
    if user_id != OWNER_ID and not await is_clone_instance_owner(user_id):
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        async with db_conn() as db:
            cur = await db.execute(
                "SELECT COUNT(*) FROM redeems WHERE created_by=? AND created_at >= ?",
                (user_id, today_start),
            )
            count_today = (await cur.fetchone())[0]
        if count_today >= ADMIN_DAILY_REDEEM_LIMIT:
            await query.answer(
                f"🚫 Daily limit reached — admins can create up to {ADMIN_DAILY_REDEEM_LIMIT} redeem codes per day.",
                show_alert=True,
            )
            return ConversationHandler.END
    await query.answer()
    await query.message.reply_text("🎟 Enter the redeem code (e.g. WELCOME500):")
    return RM_CODE


async def conv_rm_code(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    code = update.message.text.strip().upper()
    if not re.match(r"^[A-Z0-9_\-]{3,32}$", code):
        await update.message.reply_text("❌ Invalid code format. Use letters/numbers only (3-32 chars).")
        return RM_CODE
    async with db_conn() as db:
        cur = await db.execute("SELECT 1 FROM redeems WHERE code=?", (code,))
        if await cur.fetchone():
            await update.message.reply_text("❌ This code already exists. Try another.")
            return RM_CODE
    context.user_data["rm_code"] = code
    await update.message.reply_text("💰 Enter Coin Reward (e.g. 500):")
    return RM_COINS


async def conv_rm_coins(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("❌ Please enter a valid number.")
        return RM_COINS
    amount = int(text)
    if update.effective_user.id != OWNER_ID and not await is_clone_instance_owner(update.effective_user.id):
        if amount > ADMIN_MAX_REDEEM_COINS or amount < ADMIN_MIN_REDEEM_COINS:
            await update.message.reply_text(
                f"🚫 Admins can only create codes worth between {ADMIN_MIN_REDEEM_COINS}–{ADMIN_MAX_REDEEM_COINS} coins."
            )
            return RM_COINS
    context.user_data["rm_coins"] = amount
    await update.message.reply_text("⭐ Enter Premium Reward in days (0 for none):")
    return RM_PREMIUM


async def conv_rm_premium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("❌ Please enter a valid number.")
        return RM_PREMIUM
    context.user_data["rm_premium"] = int(text)
    await update.message.reply_text("🔢 Enter Usage Limit (0 for unlimited):")
    return RM_LIMIT


async def conv_rm_limit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("❌ Please enter a valid number.")
        return RM_LIMIT
    context.user_data["rm_limit"] = int(text)
    await update.message.reply_text("📅 Enter Expiry Date (DD-MM-YYYY) or send - for no expiry:")
    return RM_EXPIRY


async def conv_rm_expiry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    expiry_iso = None
    if text != "-":
        try:
            expiry_iso = datetime.strptime(text, "%d-%m-%Y").replace(hour=23, minute=59, second=59).isoformat()
        except ValueError:
            await update.message.reply_text("❌ Invalid date format. Use DD-MM-YYYY or send -.")
            return RM_EXPIRY

    d = context.user_data
    async with db_conn() as db:
        await db.execute(
            "INSERT INTO redeems (code, coin_reward, premium_days, usage_limit, expiry_date, status, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, 'active', ?, ?)",
            (d["rm_code"], d["rm_coins"], d["rm_premium"], d["rm_limit"], expiry_iso,
             update.effective_user.id, datetime.utcnow().isoformat()),
        )
        await db.commit()

    await update.message.reply_text(
        f"✅ <b>Redeem Code Created!</b>\n\n🎟 Code: <code>{d['rm_code']}</code>\n💰 Coins: {d['rm_coins']}\n"
        f"⭐ Premium Days: {d['rm_premium']}\n🔢 Usage Limit: {d['rm_limit'] or 'Unlimited'}\n"
        f"📅 Expiry: {text if text != '-' else 'Never'}",
        parse_mode=ParseMode.HTML,
    )
    await log_admin_action(
        context.bot, update.effective_user.id,
        f"🎟 Created redeem code <code>{d['rm_code']}</code> — {d['rm_coins']} coins"
    )
    for k in ["rm_code", "rm_coins", "rm_premium", "rm_limit"]:
        context.user_data.pop(k, None)
    return ConversationHandler.END


async def cb_rm_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    await query.answer()
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM redeems ORDER BY created_at DESC LIMIT 15")
        rows = await cur.fetchall()
    if not rows:
        text = "📋 No redeem codes yet."
    else:
        lines = ["📋 <b>Redeem Codes</b>\n"]
        for r in rows:
            lines.append(
                f"🎟 <code>{r['code']}</code> — {r['coin_reward']}🪙 | "
                f"{r['used_count']}/{r['usage_limit'] or '∞'} used | {r['status']}"
            )
        text = "\n".join(lines)
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=back_button("ad:redeemmgr"))


async def cb_rm_delete_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await require_admin(update):
        return ConversationHandler.END
    await query.answer()
    await query.message.reply_text(
        "🗑 Enter the exact redeem code to delete:",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="rm:delcancel", style="primary")]]),
    )
    return RM_DELETE


async def conv_rm_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    code = update.message.text.strip().upper()
    async with db_conn() as db:
        cur = await db.execute("SELECT 1 FROM redeems WHERE code=?", (code,))
        if not await cur.fetchone():
            await update.message.reply_text("❌ No such code found. Please check and try again, or /cancel.")
            return RM_DELETE
        await db.execute("DELETE FROM redeems WHERE code=?", (code,))
        await db.execute("DELETE FROM redeem_uses WHERE code=?", (code,))
        await db.commit()
    await update.message.reply_text(f"✅ Deleted code: <code>{html.escape(code)}</code>", parse_mode=ParseMode.HTML)
    return ConversationHandler.END


async def cb_rm_delete_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    await update.callback_query.message.reply_text("❌ Cancelled.")
    return ConversationHandler.END


async def cb_rm_delete_all_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    query = update.callback_query
    await query.answer()
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM redeems")
        count = (await cur.fetchone())[0]
    if count == 0:
        await query.edit_message_text("No redeem codes to delete.", reply_markup=back_button("ad:redeemmgr"))
        return
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Yes, Delete ALL", callback_data="rm:delallconfirm", style="primary"),
         InlineKeyboardButton("❌ No", callback_data="ad:redeemmgr", style="primary")],
    ])
    await query.edit_message_text(
        f"⚠️ <b>Delete ALL {count} Redeem Codes?</b>\n\nThis cannot be undone.",
        parse_mode=ParseMode.HTML, reply_markup=kb,
    )


async def cb_rm_delete_all_execute(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    query = update.callback_query
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM redeems")
        count = (await cur.fetchone())[0]
        await db.execute("DELETE FROM redeems")
        await db.execute("DELETE FROM redeem_uses")
        await db.commit()
    await query.answer("🗑 Deleted all codes")
    await query.edit_message_text(f"🗑 <b>Deleted {count} redeem codes.</b>", parse_mode=ParseMode.HTML)
    await log_admin_action(context.bot, update.effective_user.id, f"🗑 Deleted ALL {count} redeem codes")



async def cb_admin_usermgr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return ConversationHandler.END
    if update.callback_query:
        await update.callback_query.answer()
    await update.effective_message.reply_text("🔍 Enter User ID or @username to search:")
    return UM_SEARCH


async def conv_um_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        if text.isdigit():
            cur = await db.execute("SELECT * FROM users WHERE user_id=?", (int(text),))
        else:
            uname = text.lstrip("@")
            cur = await db.execute("SELECT * FROM users WHERE username=?", (uname,))
        row = await cur.fetchone()

    if not row:
        await update.message.reply_text("❌ User not found.")
        return ConversationHandler.END

    await send_user_profile(update.message, row["user_id"])
    return ConversationHandler.END


async def send_user_profile(message_or_query, target_id: int, edit: bool = False):
    row = await get_user_row(target_id)
    if not row:
        return
    balance = await get_balance(target_id)
    gems = await get_gems(target_id)
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (target_id,))
        refs = (await cur.fetchone())[0]
    premium = "⭐ Active" if await is_premium_active(target_id) else "❌ None"
    banned = "🚫 Banned" if row["is_banned"] else "✅ Active"

    text = (
        f"👤 <b>User Profile</b>\n\n"
        f"🆔 ID: <code>{target_id}</code>\n"
        f"📛 Name: {html.escape(row['first_name'] or '—')}\n"
        f"🔗 Username: @{html.escape(row['username']) if row['username'] else '—'}\n"
        f"📅 Joined: {fmt_date(row['join_date'])}\n"
        f"🪙 Wallet: {balance}\n"
        f"💎 Gems: {gems}\n"
        f"👥 Referrals: {refs}\n"
        f"⭐ Premium: {premium}\n"
        f"🔒 Status: {banned}"
    )
    is_owner = message_or_query.from_user.id == OWNER_ID or await is_clone_instance_owner(message_or_query.from_user.id)
    rows = [
        [InlineKeyboardButton("➕ Add Coins", callback_data=f"um:addc:{target_id}", style="primary"),
         InlineKeyboardButton("➖ Remove Coins", callback_data=f"um:remc:{target_id}", style="primary")],
        [InlineKeyboardButton("💎 Add Gems", callback_data=f"um:addg:{target_id}", style="success"),
         InlineKeyboardButton("💎 Remove Gems", callback_data=f"um:remg:{target_id}", style="danger")],
    ]
    if is_owner:
        rows.append([InlineKeyboardButton("🚫 Ban", callback_data=f"um:ban:{target_id}", style="primary"),
                     InlineKeyboardButton("✅ Unban", callback_data=f"um:unban:{target_id}", style="primary")])
    rows.append([InlineKeyboardButton("👑 Give Premium", callback_data=f"um:givep:{target_id}", style="primary"),
                 InlineKeyboardButton("❌ Remove Premium", callback_data=f"um:remp:{target_id}", style="primary")])
    kb = InlineKeyboardMarkup(rows)
    if hasattr(message_or_query, "edit_message_text") and edit:
        await message_or_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await message_or_query.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)



async def cb_admin_all_users(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return
    if update.callback_query:
        await update.callback_query.answer()
    await send_all_users_list(update, context, page=0)


async def send_all_users_list(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int) -> None:
    per_page = 10
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        total = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        cur = await db.execute(
            "SELECT user_id, username, first_name, is_banned FROM users "
            "ORDER BY join_date DESC LIMIT ? OFFSET ?",
            (per_page, page * per_page),
        )
        rows = await cur.fetchall()

    text = f"👤 <b>All Users</b>\n\n👥 Total Registered: <b>{total}</b>\n\nTap a user to view or manage their profile:"
    buttons = []
    for r in rows:
        label = f"@{r['username']}" if r["username"] else (r["first_name"] or f"ID {r['user_id']}")
        tag = "🚫 " if r["is_banned"] else "👤 "
        buttons.append([InlineKeyboardButton(f"{tag}{label}", callback_data=f"au:view:{r['user_id']}:{page}", style="primary")])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅ Prev", callback_data=f"au:list:{page-1}", style="primary"))
    if (page + 1) * per_page < total:
        nav.append(InlineKeyboardButton("Next ➡", callback_data=f"au:list:{page+1}", style="primary"))
    if nav:
        buttons.append(nav)

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_au_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    await query.answer()
    page = int(query.data.split(":")[2])
    await send_all_users_list(update, context, page)


async def cb_au_view(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    await query.answer()
    target_id = int(query.data.split(":")[2])
    await send_user_profile(query, target_id, edit=True)


async def cb_um_ban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    query = update.callback_query
    action, target_id = query.data.split(":")[1], int(query.data.split(":")[2])
    banned = 1 if action == "ban" else 0
    async with db_conn() as db:
        await db.execute("UPDATE users SET is_banned=? WHERE user_id=?", (banned, target_id))
        await db.commit()
    _guard_auth_cache.pop(target_id, None)
    await query.answer("✅ Updated")
    await log_admin_action(context.bot, update.effective_user.id, f"{'🚫 Banned' if banned else '✅ Unbanned'} user {target_id}")
    await send_user_profile(query, target_id, edit=True)


async def cb_um_premium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    action, target_id = query.data.split(":")[1], int(query.data.split(":")[2])
    if action == "remp":
        await remove_premium(target_id)
        await query.answer("✅ Premium removed")
        await send_user_profile(query, target_id, edit=True)
        return
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("7 Days", callback_data=f"um:pset:{target_id}:7", style="primary"),
         InlineKeyboardButton("30 Days", callback_data=f"um:pset:{target_id}:30", style="primary")],
        [InlineKeyboardButton("90 Days", callback_data=f"um:pset:{target_id}:90", style="primary"),
         InlineKeyboardButton("Lifetime", callback_data=f"um:pset:{target_id}:0", style="primary")],
        [InlineKeyboardButton("⬅ Back", callback_data=f"um:back:{target_id}", style="primary")],
    ])
    await query.answer()
    await query.edit_message_text("👑 Select Premium Duration:", reply_markup=kb)


async def cb_um_pset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    _, _, target_id, days = query.data.split(":")
    target_id, days = int(target_id), int(days)
    await grant_premium(target_id, None if days == 0 else days, update.effective_user.id)
    await query.answer("✅ Premium granted")
    try:
        await context.bot.send_message(
            target_id,
            f"👑 <b>You've been granted Premium!</b>\nDuration: {'Lifetime' if days==0 else f'{days} days'}",
            parse_mode=ParseMode.HTML,
        )
    except TelegramError:
        pass
    await log_admin_action(
        context.bot, update.effective_user.id,
        f"👑 Granted {'Lifetime' if days == 0 else f'{days} days'} Premium to user {target_id}"
    )
    await send_user_profile(query, target_id, edit=True)


async def cb_um_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_admin(update):
        return
    target_id = int(query.data.split(":")[2])
    await query.answer()
    await send_user_profile(query, target_id, edit=True)


async def cb_um_coins_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    action, target_id = query.data.split(":")[1], int(query.data.split(":")[2])
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return ConversationHandler.END
    await query.answer()
    context.user_data["um_action"] = {"addc": "add", "remc": "remove", "addg": "addg", "remg": "remg"}[action]
    context.user_data["um_target"] = target_id
    if action in ("addg", "remg"):
        current = await get_gems(target_id)
        await query.message.reply_text(f"💎 Current gems: {current}\n💎 Enter the gems amount:")
    else:
        await query.message.reply_text("🪙 Enter the coin amount:")
    return UM_AMOUNT


async def conv_um_coins_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text("❌ Please enter a valid positive number.")
        return UM_AMOUNT
    amount = int(text)
    target_id = context.user_data.pop("um_target")
    action = context.user_data.pop("um_action")
    if action in ("addg", "remg"):
        await _admin_gems_apply(update, context, target_id, action, amount)
        return ConversationHandler.END
    if action == "add":
        await add_coins(target_id, amount, "admin_gift", "Admin added coins via User Manager")
        await update.message.reply_text(f"✅ Added {amount} coins to user {target_id}.")
    else:
        ok = await remove_coins(target_id, amount, "admin_deduct", "Admin removed coins via User Manager")
        await update.message.reply_text(
            f"✅ Removed {amount} coins from user {target_id}." if ok else "❌ Insufficient balance to remove that amount."
        )
    return ConversationHandler.END



async def cb_admin_premiummgr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return
    if update.callback_query:
        await update.callback_query.answer()
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM premium ORDER BY granted_at DESC LIMIT 20")
        rows = await cur.fetchall()
    if not rows:
        text = "👑 <b>Premium Manager</b>\n\nNo premium users yet.\n\nUse 👥 User Manager to grant premium to a specific user."
    else:
        lines = ["👑 <b>Premium Users</b>\n"]
        for r in rows:
            status = "Lifetime" if r["is_lifetime"] else fmt_date(r["expiry_date"])
            lines.append(f"🆔 <code>{r['user_id']}</code> — {status}")
        text = "\n".join(lines)
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=back_button("ad:home"))
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)



async def cb_admin_adminmgr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return
    if update.callback_query:
        await update.callback_query.answer()

    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM admins ORDER BY added_date")
        rows = await cur.fetchall()

    lines = ["🛡 <b>Admin Manager</b>\n"]
    local_owner_id = CLONE_OWNER_USER_ID if (not team_clone_features_enabled() and CLONE_OWNER_USER_ID > 0) else OWNER_ID
    lines.append(f"👑 Owner: <code>{local_owner_id}</code>")
    for r in rows:
        if r["user_id"] in {OWNER_ID, local_owner_id}:
            continue
        u = await get_user_row(r["user_id"])
        label = f"@{u['username']}" if u and u["username"] else (u["first_name"] if u else "Unknown")
        role_tag = "🥇 Senior" if r["role"] == "senior" else "🥈 Junior"
        lines.append(f"🛡 <code>{r['user_id']}</code> — {html.escape(label or '—')} ({role_tag})")
    text = "\n".join(lines)

    buttons = []
    is_owner = bool(update.effective_user and (
        update.effective_user.id == OWNER_ID
        or (not team_clone_features_enabled() and update.effective_user.id == CLONE_OWNER_USER_ID)
    ))
    if is_owner:
        buttons.append([InlineKeyboardButton("➕ Add Admin", callback_data="am:add", style="primary"),
                         InlineKeyboardButton("➖ Remove Admin", callback_data="am:remove", style="primary")])
        buttons.append([InlineKeyboardButton("📜 Action Log", callback_data="am:log:0", style="primary")])
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")])
    kb = InlineKeyboardMarkup(buttons)

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_am_log_view(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_owner(update):
        return
    await query.answer()
    page = int(query.data.split(":")[2])
    per_page = 10
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM admin_logs ORDER BY log_id DESC LIMIT ? OFFSET ?", (per_page, page * per_page)
        )
        rows = await cur.fetchall()

    if not rows and page == 0:
        text = "📜 <b>Admin Action Log</b>\n\nNo actions recorded yet."
    else:
        lines = ["📜 <b>Admin Action Log</b>\n"]
        for r in rows:
            u = await get_user_row(r["actor_id"])
            label = f"@{u['username']}" if u and u["username"] else str(r["actor_id"])
            lines.append(f"👤 {html.escape(label)} — {r['action_text']}\n<i>{fmt_date(r['timestamp'])}</i>")
        text = "\n\n".join(lines)

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅ Prev", callback_data=f"am:log:{page-1}", style="primary"))
    if len(rows) == per_page:
        nav.append(InlineKeyboardButton("Next ➡", callback_data=f"am:log:{page+1}", style="primary"))
    buttons = [nav] if nav else []
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:adminmgr", style="primary")])
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_am_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not (update.effective_user.id == OWNER_ID or await is_clone_instance_owner(update.effective_user.id)):
        await query.answer("🚫 Only this bot's owner can add admins.", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    await query.message.reply_text("👤 Send the User ID or @username to promote to admin:")
    return AM_ADD_USER


async def conv_am_add_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    target_id = None
    async with db_conn() as db:
        if text.startswith("@"):
            cur = await db.execute("SELECT user_id FROM users WHERE username=?", (text.lstrip("@"),))
            row = await cur.fetchone()
            if row:
                target_id = row[0]
        elif text.isdigit():
            target_id = int(text)

    if target_id is None:
        await update.message.reply_text(
            "❌ Couldn't find that user. They need to have started the bot at least once. Try again, or /cancel."
        )
        return AM_ADD_USER

    context.user_data["am_target_id"] = target_id
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🥇 Senior Admin", callback_data="am:role:senior", style="primary"),
         InlineKeyboardButton("🥈 Junior Admin", callback_data="am:role:junior", style="primary")],
    ])
    await update.message.reply_text(
        "🛡 Choose their role:\n\n"
        "🥇 <b>Senior</b> — their actions are only reported to you (the Owner).\n"
        "🥈 <b>Junior</b> — their actions are reported to you AND all Senior admins.",
        parse_mode=ParseMode.HTML, reply_markup=kb,
    )
    return AM_ADD_ROLE


async def cb_am_add_role(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not (update.effective_user.id == OWNER_ID or await is_clone_instance_owner(update.effective_user.id)):
        await query.answer("🚫 Owner only.", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    role = query.data.split(":")[2]
    target_id = context.user_data.pop("am_target_id", None)
    if target_id is None:
        await query.message.reply_text("❌ Something went wrong — please start again.")
        return ConversationHandler.END

    async with db_conn() as db:
        await db.execute(
            "INSERT INTO admins (user_id, added_date, role) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET role=excluded.role",
            (target_id, datetime.utcnow().isoformat(), role),
        )
        await db.commit()
    _guard_auth_cache.pop(target_id, None)

    role_label = "Senior Admin 🥇" if role == "senior" else "Junior Admin 🥈"
    await query.message.reply_text(
        f"✅ User <code>{target_id}</code> is now a <b>{role_label}</b>.", parse_mode=ParseMode.HTML
    )
    try:
        await context.bot.send_message(
            target_id, f"🛡 <b>You've been made a {role_label} of this bot!</b>", parse_mode=ParseMode.HTML
        )
    except TelegramError:
        pass
    return ConversationHandler.END


async def cb_am_remove_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not (update.effective_user.id == OWNER_ID or await is_clone_instance_owner(update.effective_user.id)):
        await query.answer("🚫 Only this bot's owner can remove admins.", show_alert=True)
        return
    await query.answer()
    local_owner_id = CLONE_OWNER_USER_ID if (not team_clone_features_enabled() and CLONE_OWNER_USER_ID > 0) else OWNER_ID
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM admins WHERE user_id NOT IN (?, ?) ORDER BY added_date", (OWNER_ID, local_owner_id))
        rows = await cur.fetchall()
    if not rows:
        await query.edit_message_text("No sub-admins to remove.", reply_markup=back_button("ad:adminmgr"))
        return
    buttons = []
    for r in rows:
        u = await get_user_row(r["user_id"])
        label = f"@{u['username']}" if u and u["username"] else str(r["user_id"])
        buttons.append([InlineKeyboardButton(f"➖ {label}", callback_data=f"am:rm:{r['user_id']}", style="primary")])
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:adminmgr", style="primary")])
    await query.edit_message_text("➖ Select an admin to remove:", reply_markup=InlineKeyboardMarkup(buttons))


async def cb_am_remove_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not (update.effective_user.id == OWNER_ID or await is_clone_instance_owner(update.effective_user.id)):
        await query.answer("🚫 Only this bot's owner can remove admins.", show_alert=True)
        return
    target_id = int(query.data.split(":")[2])
    protected_owners = {OWNER_ID}
    if not team_clone_features_enabled() and CLONE_OWNER_USER_ID > 0:
        protected_owners.add(CLONE_OWNER_USER_ID)
    if target_id in protected_owners:
        await query.answer("🚫 Can't remove a bot owner.", show_alert=True)
        return
    async with db_conn() as db:
        await db.execute("DELETE FROM admins WHERE user_id=?", (target_id,))
        await db.commit()
    _guard_auth_cache.pop(target_id, None)
    await query.answer("✅ Removed")
    await cb_am_remove_menu(update, context)



async def cb_admin_broadcast_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return ConversationHandler.END
    if update.callback_query:
        await update.callback_query.answer()
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM users")
        row = await cur.fetchone()
        audience = int(row[0] or 0) if row else 0
    text = ui_screen(
        "📢",
        "Premium Broadcast Studio",
        ui_box(
            "Send one message — text, photo, video, GIF, sticker, document, voice, or audio.",
            "Telegram Premium custom emoji, fonts, quotes, spoilers & media captions are copied 1:1.",
            "Every delivery is auto-pinned in the user DM and in your bot chat.",
        ),
        ui_box(
            ui_kv("👥", "Audience", f"<b>{audience:,}</b> users"),
            ui_kv("📌", "Pin", "<b>ON</b> · both sides"),
            ui_kv("⚡", "Mode", "<b>Parallel · rate-limited</b>"),
        ),
        subtitle=BOT_VERSION,
        footer="Compose your broadcast now · /cancel to abort",
    )
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)
    return BR_CONTENT


async def conv_broadcast_content(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Receive broadcast payload, show preview + confirm (do not send yet)."""
    msg = update.message
    if msg is None:
        return ConversationHandler.END
    async with db_conn() as db:
        cur = await db.execute("SELECT COUNT(*) FROM users")
        row = await cur.fetchone()
        audience = int(row[0] or 0) if row else 0

    context.user_data["bc_from_chat"] = msg.chat_id
    context.user_data["bc_message_id"] = msg.message_id
    context.user_data["bc_audience"] = audience

    # Mirror preview into this chat so admin sees exact final look.
    try:
        preview = await context.bot.copy_message(
            chat_id=msg.chat_id,
            from_chat_id=msg.chat_id,
            message_id=msg.message_id,
        )
        context.user_data["bc_preview_id"] = preview.message_id
    except TelegramError:
        context.user_data["bc_preview_id"] = None

    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Confirm & Send", callback_data="bc:confirm", style="success"),
            InlineKeyboardButton("❌ Cancel", callback_data="bc:cancel", style="danger"),
        ]
    ])
    text = ui_screen(
        "📢",
        "Confirm Broadcast",
        ui_box(
            "Yahi message saare users ko jayega — format, premium emoji, quote, media same.",
            "Pin: ON (aapke DM + har user DM).",
        ),
        ui_box(
            ui_kv("👥", "Audience", f"<b>{audience:,}</b> users"),
            ui_kv("📌", "Pin", "<b>ON</b> · both sides"),
        ),
        footer="Confirm dabao tabhi broadcast start hoga",
    )
    await msg.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    return BR_CONFIRM


async def cb_broadcast_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if query:
        await query.answer("Cancelled")
        try:
            await query.edit_message_text(
                ui_screen("❌", "Broadcast Cancelled", ui_box("Koi message send nahi hua."), footer="Studio closed"),
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            pass
    context.user_data.pop("bc_from_chat", None)
    context.user_data.pop("bc_message_id", None)
    context.user_data.pop("bc_preview_id", None)
    context.user_data.pop("bc_audience", None)
    return ConversationHandler.END


async def cb_broadcast_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        if query:
            await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return ConversationHandler.END
    from_chat = context.user_data.get("bc_from_chat")
    message_id = context.user_data.get("bc_message_id")
    if not from_chat or not message_id:
        if query:
            await query.answer("Session expired — compose again.", show_alert=True)
        return ConversationHandler.END
    if query:
        await query.answer("Sending…")

    async with db_conn() as db:
        cur = await db.execute("SELECT user_id FROM users")
        all_users = [r[0] for r in await cur.fetchall()]
    total = len(all_users)

    status_msg = await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=ui_screen(
            "🚀",
            "Broadcast Running",
            ui_box(
                ui_kv("👥", "Queue", f"<b>{total:,}</b>"),
                ui_kv("✅", "Sent", "<b>0</b>"),
                ui_kv("❌", "Failed", "<b>0</b>"),
                ui_kv("📌", "Pin", "<b>auto</b>"),
            ),
            footer="Pushing premium delivery…",
        ),
        parse_mode=ParseMode.HTML,
    )
    try:
        await context.bot.pin_chat_message(
            chat_id=from_chat,
            message_id=message_id,
            disable_notification=True,
        )
    except TelegramError:
        pass

    counters = {"done": 0, "failed": 0}
    counters_lock = asyncio.Lock()
    last_edit = {"t": 0.0}

    async def _send_and_pin(uid: int):
        sent = await context.bot.copy_message(
            chat_id=uid,
            from_chat_id=from_chat,
            message_id=message_id,
        )
        try:
            await context.bot.pin_chat_message(
                chat_id=uid,
                message_id=sent.message_id,
                disable_notification=True,
            )
        except TelegramError:
            pass
        return sent

    async def _maybe_progress() -> None:
        now = time.monotonic()
        if now - last_edit["t"] < 1.2:
            return
        last_edit["t"] = now
        done = counters["done"]
        failed = counters["failed"]
        processed = done + failed
        pct = int((processed / total) * 100) if total else 100
        bar_len = 12
        filled = int(bar_len * processed / total) if total else bar_len
        bar = "█" * filled + "░" * (bar_len - filled)
        try:
            await status_msg.edit_text(
                ui_screen(
                    "🚀",
                    "Broadcast Running",
                    ui_box(
                        f"<code>{bar}</code> <b>{pct}%</b>",
                        ui_kv("👥", "Queue", f"<b>{total:,}</b>"),
                        ui_kv("✅", "Sent", f"<b>{done:,}</b>"),
                        ui_kv("❌", "Failed", f"<b>{failed:,}</b>"),
                        ui_kv("📌", "Pin", "<b>auto</b>"),
                    ),
                    footer="Premium delivery in progress…",
                ),
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            pass

    async def send_one(uid: int) -> None:
        await TELEGRAM_SEND_LIMITER.acquire()
        try:
            await _send_and_pin(uid)
            async with counters_lock:
                counters["done"] += 1
        except RetryAfter as e:
            await asyncio.sleep(_retry_seconds(e) + 0.5)
            try:
                await _send_and_pin(uid)
                async with counters_lock:
                    counters["done"] += 1
            except TelegramError:
                async with counters_lock:
                    counters["failed"] += 1
        except TelegramError:
            async with counters_lock:
                counters["failed"] += 1
        await _maybe_progress()

    t0 = time.monotonic()
    await asyncio.gather(*(send_one(uid) for uid in all_users))
    elapsed = max(0.1, time.monotonic() - t0)
    rate = counters["done"] / elapsed

    await status_msg.edit_text(
        ui_screen(
            "🏆",
            "Broadcast Complete",
            ui_box(
                ui_kv("✅", "Delivered", f"<b>{counters['done']:,}</b>"),
                ui_kv("❌", "Failed", f"<b>{counters['failed']:,}</b>"),
                ui_kv("👥", "Audience", f"<b>{total:,}</b>"),
                ui_kv("⏱", "Time", f"<b>{elapsed:.1f}s</b>"),
                ui_kv("⚡", "Rate", f"<b>{rate:.1f}/s</b>"),
                ui_kv("📌", "Pinned", "<b>ON</b> · both sides"),
            ),
            subtitle=BOT_VERSION,
            footer="Premium broadcast closed",
        ),
        parse_mode=ParseMode.HTML,
    )
    if query:
        try:
            await query.edit_message_text(
                ui_screen(
                    "✅",
                    "Broadcast Confirmed",
                    ui_box(f"Delivered <b>{counters['done']:,}</b> · Failed <b>{counters['failed']:,}</b>"),
                ),
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            pass
    await log_admin_action(
        context.bot, update.effective_user.id,
        f"📢 Sent a broadcast — reached {counters['done']}, failed {counters['failed']}"
    )
    context.user_data.pop("bc_from_chat", None)
    context.user_data.pop("bc_message_id", None)
    context.user_data.pop("bc_preview_id", None)
    context.user_data.pop("bc_audience", None)
    return ConversationHandler.END



_cancel_handled_updates: set[int] = set()


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    # Registered both as a conversation fallback and in group 1; reply once.
    if update.update_id in _cancel_handled_updates:
        return ConversationHandler.END
    _cancel_handled_updates.add(update.update_id)
    if len(_cancel_handled_updates) > 1000:
        _cancel_handled_updates.clear()
        _cancel_handled_updates.add(update.update_id)
    uid = update.effective_user.id if update.effective_user else 0
    admin = await is_admin(uid)
    await update.message.reply_text(
        "❌ Cancelled.",
        reply_markup=user_reply_keyboard(admin, uid),
    )
    context.user_data.clear()
    return ConversationHandler.END


# Escape hatch: any reply-keyboard menu button pressed while a ConversationHandler
# is active (upload, broadcast, user manager, redeem manager, etc.) must be able to
# break out of that conversation instead of being silently swallowed. Without this,
# PTB keeps routing the user's text to the active conversation's state handlers,
# none of which match a menu button, so the tap appears to do nothing.
_MENU_ESCAPE_REGEX = (
    "^(⬅️ Back to Main|📤 Upload File|📂 Manage Files|💰 Wallet Manager|"
    "🎟 Redeem Manager|📡 Force Channels|👥 User Manager|👤 All Users|"
    "👑 Premium Manager|🛡 Admin Manager|📋 Admin List|📊 Statistics|"
    "🛠 Maintenance|⚙ Settings|📢 Broadcast|👑 Admin Panel|"
    "🖼 Buy Files Media|🖼 Set Buy Files Media|📊 LOGS MANAGEMENT|"
    "📢 Channel Manager|Team Instances|Handle Clone Bots|"
    "📝 Welcome Text|🚀 Engagement Manager|More Features|✨ More Features|"
    "Buy Files|My Wallet|Mystery Box|Daily Bonus|"
    "Refer & Earn|My Stats|Leaderboard|Support|🎟️ Redeem Code|Clone Bot|Team Instance|My Clone Status)$"
)


async def cmd_menu_escape(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Fallback used by every ConversationHandler so menu buttons always work,
    even mid-conversation. Ends the current conversation, then re-dispatches
    the tapped button through the normal text router / TEXT_ROUTES dict."""
    context.user_data.clear()
    await text_router(update, context)
    return ConversationHandler.END



async def cb_admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return
    if update.callback_query:
        await update.callback_query.answer()

    async with db_conn() as db:
        total_users = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        active_users = (await (await db.execute(
            "SELECT COUNT(*) FROM users WHERE last_seen > ?",
            ((datetime.utcnow() - timedelta(days=7)).isoformat(),)
        )).fetchone())[0]
        premium_users = (await (await db.execute(
            "SELECT COUNT(*) FROM premium WHERE is_lifetime=1 OR expiry_date > ?",
            (datetime.utcnow().isoformat(),)
        )).fetchone())[0]
        total_files = (await (await db.execute("SELECT COUNT(*) FROM files WHERE is_deleted=0")).fetchone())[0]
        total_downloads = (await (await db.execute("SELECT COUNT(*) FROM downloads")).fetchone())[0]
        coins_distributed = (await (await db.execute(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE amount > 0 AND currency != 'gems'"
        )).fetchone())[0]
        redeem_count = (await (await db.execute("SELECT COUNT(*) FROM redeem_uses")).fetchone())[0]
        referral_count = (await (await db.execute("SELECT COUNT(*) FROM referrals")).fetchone())[0]
        revenue_stars = (await (await db.execute(
            "SELECT COALESCE(SUM(stars),0) FROM payments WHERE status='accepted'"
        )).fetchone())[0]
        pending_payments = (await (await db.execute(
            "SELECT COUNT(*) FROM payments WHERE status='pending'"
        )).fetchone())[0]

    gem_agg = await _sqlite_db.wallet.aggregate([
        {"$group": {"_id": None, "total": {"$sum": {"$ifNull": ["$gems", 0]}}}}
    ]).to_list(length=1)
    gems_in_wallets = int(gem_agg[0]["total"]) if gem_agg else 0
    gem_files = await _sqlite_db.files.count_documents({"is_deleted": 0, "currency": "gems"})
    gem_sales = await _sqlite_db.payments.count_documents({"status": "accepted", "currency": "gems"})
    text = (
        "📊 <b>Statistics</b>\n\n"
        f"👥 Total Users: <b>{total_users}</b>\n"
        f"🟢 Active (7d): <b>{active_users}</b>\n"
        f"⭐ Premium Users: <b>{premium_users}</b>\n"
        f"📁 Total Files: <b>{total_files}</b>\n"
        f"⬇ Downloads: <b>{total_downloads}</b>\n"
        f"🪙 Coins Distributed: <b>{coins_distributed}</b>\n"
        f"💎 Gems in Wallets: <b>{gems_in_wallets}</b>\n"
        f"💎 Gem Files: <b>{gem_files}</b>  ·  Gem Sales: <b>{gem_sales}</b>\n"
        f"🎟 Redeem Count: <b>{redeem_count}</b>\n"
        f"🚀 Referral Count: <b>{referral_count}</b>\n"
        f"💰 Revenue: <b>{revenue_stars} ⭐</b>\n"
        f"⏳ Pending Payments: <b>{pending_payments}</b>"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📈 Top Downloaded Files", callback_data="stats:topfiles", style="primary")],
        [InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")],
    ])
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_stats_top_files(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await is_admin(update.effective_user.id):
        await query.answer(ADMIN_ONLY_MSG, show_alert=True)
        return
    await query.answer()
    async with db_conn() as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT file_name, downloads_count, price, currency FROM files WHERE is_deleted=0 "
            "ORDER BY downloads_count DESC LIMIT 10"
        )
        rows = await cur.fetchall()

    if not rows:
        text = "📈 <b>Top Downloaded Files</b>\n\nNo files yet."
    else:
        medals = ["🥇", "🥈", "🥉"]
        lines = ["📈 <b>Top 10 Downloaded Files</b>\n"]
        for i, r in enumerate(rows):
            rank = medals[i] if i < 3 else f"{i+1}."
            tag = "FREE" if r["price"] == 0 else f"{r['price']} {'gems' if file_currency(r) == 'gems' else 'coins'}"
            lines.append(f"{rank} {html.escape(r['file_name'])} — <b>{r['downloads_count']}</b> downloads ({tag})")
        text = "\n".join(lines)
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=back_button("ad:stats"))



async def cb_admin_maintenance(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await is_admin(update.effective_user.id):
        if update.callback_query:
            await update.callback_query.answer(ADMIN_ONLY_MSG, show_alert=True)
        else:
            await update.effective_message.reply_text(ADMIN_ONLY_MSG)
        return
    current = await get_setting("maintenance", "0")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Enable", callback_data="mt:on", style="primary"),
         InlineKeyboardButton("❌ Disable", callback_data="mt:off", style="primary")],
        [InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")],
    ])
    status = "🚧 ENABLED" if current == "1" else "✅ DISABLED"
    text = f"🛠 <b>Maintenance Mode</b>\n\nCurrent status: <b>{status}</b>"
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_mt_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_owner(update):
        return
    val = "1" if query.data == "mt:on" else "0"
    await set_setting("maintenance", val)
    await query.answer("✅ Updated")
    await log_admin_action(context.bot, update.effective_user.id, f"🛠 Maintenance mode turned {'ON' if val == '1' else 'OFF'}")
    await cb_admin_maintenance(update, context)



SETTINGS_FIELDS = {
    "referral_reward": "🚀 Referral Reward (coins)",
    "daily_bonus": "🎁 Daily Bonus (coins)",
    "premium_daily_bonus": "👑 Premium Daily Bonus (coins)",
    "coin_packages": "🪙 Coin Packages (JSON list)",
    "gem_packages": "💎 Gem Packages (JSON list)",
    "premium_pricing": "👑 Premium Pricing (JSON list)",
    "coin_rate_bdt": "💵 Coins per 1 Taka",
    "bdt_payment_details": "💵 BDT Payment Details (bKash/Nagad)",
    "mystery_box_pricing": "🎁 Mystery Box Pricing (JSON)",
    "referral_milestones": "🚀 Referral Milestone Rewards (JSON)",
    "streak_rewards": "🔥 Login Streak Rewards (JSON)",
    "star_rate": "⭐ Star Rate",
    "support_username": "💬 Support Username",
    "payment_username": "💰 Payment Username (Stars)",
    "bot_name": "🏷 Bot Name",
    "force_join": "📡 Force Join (1/0)",
    "welcome_title": "🏷 Welcome Title (bot name shown on /start)",
    "welcome_tagline": "✨ Banner Tagline",
    "welcome_auto_banner": "🖼 Auto Welcome Banner (1/0)",
    "bot_tz_offset_min": "🕒 Timezone offset (minutes, IST=330)",
}


async def cb_admin_settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    buttons = [[InlineKeyboardButton(label, callback_data=f"set:{key}", style="primary")] for key, label in SETTINGS_FIELDS.items()]
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")])
    text = "⚙ <b>Settings</b>\n\nSelect a setting to edit:"
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))


async def cb_settings_field(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await require_owner(update):
        return ConversationHandler.END
    query = update.callback_query
    await query.answer()
    key = query.data.split(":")[1]
    current = await get_setting(key, "")
    context.user_data["st_key"] = key
    await query.message.reply_text(
        f"✏️ Current value of <b>{SETTINGS_FIELDS.get(key, key)}</b>:\n<code>{html.escape(current)}</code>\n\n"
        f"Send the new value:",
        parse_mode=ParseMode.HTML,
    )
    return ST_VALUE


async def conv_settings_value(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    key = context.user_data.pop("st_key")
    value = update.message.text.strip()
    if key in _JSON_SETTING_KEYS:
        try:
            parsed = json.loads(value)
            if not isinstance(parsed, list):
                raise ValueError
        except Exception:
            await update.message.reply_text(
                "❌ Invalid JSON. Please send a valid JSON list."
            )
            context.user_data["st_key"] = key
            return ST_VALUE
    elif key in _NUMERIC_SETTING_KEYS:
        try:
            float(value)
        except (TypeError, ValueError):
            await update.message.reply_text("❌ Please enter a valid number.")
            context.user_data["st_key"] = key
            return ST_VALUE
    await set_setting(key, value)
    await update.message.reply_text("✅ Setting updated successfully.")
    return ConversationHandler.END



async def handle_admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    await update.effective_message.reply_text(
        (await admin_dashboard_text())
        + ("\n<i>Clone Owner Control Center · this bot only.</i>" if not team_clone_features_enabled() and update.effective_user.id == CLONE_OWNER_USER_ID else "\n<i>Owner Control Center. Tap ⬅️ Back to Main to return.</i>"),
        parse_mode=ParseMode.HTML,
        reply_markup=admin_reply_keyboard(True),
    )


async def handle_admin_back_to_main(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    uid = update.effective_user.id
    await update.effective_message.reply_text(
        "🏠 <b>Main Menu</b>", parse_mode=ParseMode.HTML, reply_markup=user_reply_keyboard(True, uid)
    )


async def admin_dashboard_text() -> str:
    since = (datetime.utcnow() - timedelta(days=1)).isoformat()
    users, new_users, files, gem_files, pending = await asyncio.gather(
        _sqlite_db.users.count_documents({}),
        _sqlite_db.users.count_documents({"join_date": {"$gt": since}}),
        _sqlite_db.files.count_documents({"is_deleted": 0}),
        _sqlite_db.files.count_documents({"is_deleted": 0, "currency": "gems"}),
        _sqlite_db.payments.count_documents({"status": "pending"}),
    )
    return ui_screen(
        "👑", "Admin Panel",
        ui_box(
            ui_kv("👥", "Users", f"<b>{users}</b>  (+{new_users} today)"),
            ui_kv("📁", "Files", f"<b>{files}</b>  ·  💎 {gem_files} gem files"),
            ui_kv("⏳", "Pending Payments", f"<b>{pending}</b>" + ("  ⚠️" if pending else "  ✅")),
        ),
        subtitle=BOT_VERSION,
        footer="Select an option below 👇",
    )


async def cb_admin_home(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_owner(update):
        return
    await query.answer()
    await query.edit_message_text(
        await admin_dashboard_text(),
        parse_mode=ParseMode.HTML,
        reply_markup=admin_panel_keyboard(),
    )



async def job_expire_premium(context: ContextTypes.DEFAULT_TYPE) -> None:
    async with db_conn() as db:
        await db.execute(
            "DELETE FROM premium WHERE is_lifetime=0 AND expiry_date IS NOT NULL AND expiry_date < ?",
            (datetime.utcnow().isoformat(),),
        )
        await db.commit()


async def job_expire_redeem_codes(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Auto-deletes redeem codes past their expiry_date, along with their
    usage records, so admins never have to clean these up manually."""
    now = datetime.utcnow().isoformat()
    async with db_conn() as db:
        cur = await db.execute(
            "SELECT code FROM redeems WHERE expiry_date IS NOT NULL AND expiry_date < ?", (now,)
        )
        expired = [r[0] for r in await cur.fetchall()]
        if expired:
            placeholders = ",".join("?" * len(expired))
            await db.execute(f"DELETE FROM redeems WHERE code IN ({placeholders})", expired)
            await db.execute(f"DELETE FROM redeem_uses WHERE code IN ({placeholders})", expired)
            await db.commit()
            log.info("Auto-deleted %d expired redeem code(s)", len(expired))


_last_error_report: dict[str, float] = {}


async def _report_error_to_owner(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """DM the owner the real exception, so "Something went wrong" is never a
    mystery again. The same error is reported at most once per minute."""
    err = context.error
    if err is None:
        return
    sig = f"{type(err).__name__}:{str(err)[:120]}"
    now = time.monotonic()
    last = _last_error_report.get(sig)
    if last is not None and now - last < 60:
        return
    _last_error_report[sig] = now
    if len(_last_error_report) > 500:
        _last_error_report.clear()
    action, uid = "unknown", "—"
    if isinstance(update, Update):
        if update.effective_user:
            uid = update.effective_user.id
        if update.callback_query:
            action = f"button: {update.callback_query.data}"
        elif update.effective_message and update.effective_message.text:
            action = f"text: {update.effective_message.text[:60]}"
    tb = "".join(traceback.format_exception(type(err), err, err.__traceback__))[-2500:]
    await context.bot.send_message(
        OWNER_ID,
        f"🐞 <b>Bot Error</b>\n"
        f"User: <code>{uid}</code>\n"
        f"Action: <code>{html.escape(str(action))}</code>\n"
        f"Error: <code>{html.escape(sig)}</code>\n"
        f"<pre>{html.escape(tb)}</pre>",
        parse_mode=ParseMode.HTML,
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Exception while handling update:", exc_info=context.error)
    try:
        await _report_error_to_owner(update, context)
    except Exception:
        log.exception("Could not send the error report to the owner")
    # Previously this only logged — if a handler crashed after deducting
    # coins/creating a code/etc, the user got dead silence and no idea
    # anything went wrong. Now we also try to notify them.
    try:
        if isinstance(update, Update) and update.effective_message:
            await update.effective_message.reply_text(
                "⚠️ Something went wrong processing that. If coins were deducted "
                "and you didn't get a result, please contact support with what you did."
            )
    except Exception:
        pass





# ============================================================
# CHANNEL MANAGER — channels/groups where this bot is admin
# Tracks via my_chat_member updates; owner can post / delete / edit.
# ============================================================

async def record_bot_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Persist chats where the bot becomes / stays admin; drop when removed."""
    mcu = update.my_chat_member
    if mcu is None:
        return
    chat = mcu.chat
    if chat is None or chat.type == "private":
        return
    new_status = (mcu.new_chat_member.status or "").lower()
    is_admin = new_status in ("administrator", "creator")
    title = chat.title or chat.username or str(chat.id)
    now = datetime.utcnow().isoformat()
    if is_admin:
        await _sqlite_db.bot_admin_chats.update_one(
            {"chat_id": chat.id},
            {
                "$set": {
                    "chat_id": chat.id,
                    "title": title,
                    "chat_type": chat.type,
                    "username": getattr(chat, "username", None) or "",
                    "status": new_status,
                    "last_seen": now,
                },
                "$setOnInsert": {"added_at": now},
            },
            upsert=True,
        )
        log.info("Bot admin in chat %s (%s)", chat.id, title)
    else:
        await _sqlite_db.bot_admin_chats.update_one(
            {"chat_id": chat.id},
            {"$set": {"status": new_status, "last_seen": now, "removed": True}},
            upsert=True,
        )


async def list_bot_admin_chats(active_only: bool = True) -> list[dict]:
    q = {"removed": {"$ne": True}, "status": {"$in": ["administrator", "creator"]}} if active_only else {}
    rows = await _sqlite_db.bot_admin_chats.find(q).sort([("last_seen", -1)]).to_list(length=200)
    return rows


async def cb_admin_channelmgr(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Channel Manager: MAIN bot only
    if not await require_team_clone_features(update):
        return
    if not await require_owner(update):
        return
    if update.callback_query:
        await update.callback_query.answer()
    # Show ALL tracked chats (active first); user manually picks which channel
    chats = await list_bot_admin_chats(False)
    active = [c for c in chats if not c.get("removed") and (c.get("status") or "").lower() in ("administrator", "creator")]
    inactive = [c for c in chats if c not in active]
    ordered = active + inactive
    lines = [
        "📢 <b>Channel Manager</b>",
        "",
        "All channels/groups where this bot was added (auto-tracked).",
        "Tap a channel below to <b>Post / Edit / Delete</b> there.",
        "",
        f"🟢 Active admin: <b>{len(active)}</b>  ·  🔴 Other: <b>{len(inactive)}</b>",
    ]
    buttons = []
    if not ordered:
        lines.append("")
        lines.append("No chats recorded yet. Add the bot as admin in a channel/group — it will appear here.")
    else:
        for ch in ordered[:40]:
            title = str(ch.get("title") or ch.get("chat_id") or "?")[:32]
            uname = f" @{ch['username']}" if ch.get("username") else ""
            is_act = ch in active
            mark = "🟢" if is_act else "🔴"
            buttons.append([InlineKeyboardButton(
                f"{mark} {title}{uname}",
                callback_data=f"chm:sel:{ch['chat_id']}",
                style="primary" if is_act else "danger",
            )])
    buttons.append([InlineKeyboardButton("📋 Refresh", callback_data="chm:list", style="primary")])
    # Keep classic action entry points (still pick channel next)
    buttons.append([
        InlineKeyboardButton("✍️ Post…", callback_data="chm:post", style="success"),
        InlineKeyboardButton("✏️ Edit…", callback_data="chm:edit", style="primary"),
        InlineKeyboardButton("🗑 Delete…", callback_data="chm:del", style="danger"),
    ])
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:home", style="primary")])
    body = "\n".join(lines)
    kb = InlineKeyboardMarkup(buttons)
    if update.callback_query:
        await update.callback_query.edit_message_text(body, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(body, parse_mode=ParseMode.HTML, reply_markup=kb)



def _parse_telegram_message_ref(text: str) -> tuple[int | None, int | None, str | None]:
    """Parse a Telegram message link or bare message_id.

    Supported:
      https://t.me/c/1234567890/42          → chat -1001234567890, msg 42
      https://t.me/c/1234567890/42/7        → same (topic id ignored for msg id)
      https://t.me/MyChannel/42             → username MyChannel, msg 42
      https://t.me/MyChannel/42?single
      t.me/... (no scheme)
      42                                   → message_id only (chat from selected channel)

    Returns (chat_id_or_None, message_id_or_None, username_or_None).
    """
    raw = (text or "").strip()
    if not raw:
        return None, None, None
    # bare numeric message id
    if raw.isdigit():
        return None, int(raw), None
    # normalize
    s = raw.replace(" ", "")
    # strip scheme
    for prefix in ("https://", "http://"):
        if s.lower().startswith(prefix):
            s = s[len(prefix):]
            break
    if s.lower().startswith("www."):
        s = s[4:]
    # drop query/fragment
    s = s.split("?", 1)[0].split("#", 1)[0]
    # private / linked: t.me/c/<internal>/<msg>[/<topic>]
    m = re.match(
        r"^(?:telegram\.me|t\.me)/c/(\d+)/(\d+)(?:/\d+)?$",
        s,
        re.I,
    )
    if m:
        internal, mid = m.group(1), int(m.group(2))
        # Telegram private chat ids are -100{internal}
        chat_id = int(f"-100{internal}")
        return chat_id, mid, None
    # public: t.me/<username>/<msg>
    m = re.match(
        r"^(?:telegram\.me|t\.me)/([A-Za-z][A-Za-z0-9_]{3,})/(\d+)$",
        s,
        re.I,
    )
    if m:
        return None, int(m.group(2)), m.group(1)
    return None, None, None


async def _resolve_chm_target(
    bot,
    selected_chat_id: int | None,
    text: str,
) -> tuple[int | None, int | None, str]:
    """Resolve user input to (chat_id, message_id, error_message).

    Prefers an explicit link; falls back to selected channel + numeric id.
    """
    link_chat, mid, uname = _parse_telegram_message_ref(text)
    if mid is None:
        return None, None, (
            "❌ Link / message id samajh nahi aaya.\n\n"
            "Message pe tap → <b>Share</b> → <b>Copy link</b>, phir yahan paste karo.\n"
            "Example:\n"
            "<code>https://t.me/c/1234567890/42</code>\n"
            "ya public: <code>https://t.me/YourChannel/42</code>"
        )
    if link_chat is not None:
        return link_chat, mid, ""
    if uname:
        try:
            chat = await bot.get_chat(f"@{uname}")
            return chat.id, mid, ""
        except TelegramError as e:
            return None, None, f"❌ Channel @{html.escape(uname)} resolve nahi hua: {html.escape(str(e))}"
    if selected_chat_id is not None:
        return int(selected_chat_id), mid, ""
    return None, None, "❌ Pehle channel select karo, ya full message link bhejo."


async def cb_chm_select_channel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """After picking a channel from the list — show Post / Edit / Delete for that chat."""
    query = update.callback_query
    if not await require_owner(update):
        return
    chat_id = int(query.data.split(":")[2])
    await query.answer()
    chats = await list_bot_admin_chats(False)
    ch = next((c for c in chats if int(c.get("chat_id") or 0) == chat_id), None)
    title = (ch or {}).get("title") or str(chat_id)
    uname = f" @{(ch or {}).get('username')}" if (ch or {}).get("username") else ""
    status = (ch or {}).get("status") or "—"
    text = (
        f"📢 <b>Selected channel</b>\n\n"
        f"🏷 <b>{html.escape(str(title))}</b>{html.escape(uname)}\n"
        f"🆔 <code>{chat_id}</code>\n"
        f"📌 Status: <b>{html.escape(str(status))}</b>\n\n"
        "Choose an action for <b>this</b> channel:"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✍️ Post here", callback_data=f"chm:pick:post:{chat_id}", style="success")],
        [InlineKeyboardButton("✏️ Edit message here", callback_data=f"chm:pick:edit:{chat_id}", style="primary")],
        [InlineKeyboardButton("🗑 Delete message here", callback_data=f"chm:pick:del:{chat_id}", style="danger")],
        [InlineKeyboardButton("⬅ All channels", callback_data="ad:channelmgr", style="primary")],
    ])
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_chm_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await cb_admin_channelmgr(update, context)


async def _chm_pick_keyboard(action: str) -> InlineKeyboardMarkup | None:
    chats = await list_bot_admin_chats(True)
    if not chats:
        return None
    buttons = []
    for ch in chats[:30]:
        label = (ch.get("title") or str(ch["chat_id"]))[:40]
        buttons.append([InlineKeyboardButton(
            label, callback_data=f"chm:pick:{action}:{ch['chat_id']}", style="primary"
        )])
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:channelmgr", style="primary")])
    return InlineKeyboardMarkup(buttons)


async def cb_chm_action_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await require_owner(update):
        return ConversationHandler.END
    action = query.data.split(":")[1]  # post | del | edit
    await query.answer()
    kb = await _chm_pick_keyboard(action)
    if kb is None:
        await query.edit_message_text(
            "No admin channels tracked yet. Add the bot as admin somewhere first.",
            reply_markup=back_button("ad:channelmgr"),
        )
        return ConversationHandler.END
    labels = {"post": "post to", "del": "delete a message in", "edit": "edit a message in"}
    await query.edit_message_text(
        f"Select the channel/group to <b>{labels.get(action, action)}</b>:",
        parse_mode=ParseMode.HTML,
        reply_markup=kb,
    )
    return CH_PICK


async def cb_chm_pick(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await require_owner(update):
        return ConversationHandler.END
    parts = query.data.split(":")
    # chm:pick:post:-100123
    action, chat_id = parts[2], int(parts[3])
    await query.answer()
    context.user_data["chm_action"] = action
    context.user_data["chm_chat_id"] = chat_id
    if action == "post":
        await query.edit_message_text(
            "✍️ Send the content to post (text, photo, video, document, animation)…\n/cancel to abort."
        )
        return CH_POST_CONTENT
    if action == "del":
        await query.edit_message_text(
            "🗑 <b>Delete message</b>\n\n"
            "Us message ka <b>link</b> yahan paste karo.\n"
            "Message → Share → <b>Copy link</b>\n\n"
            "Example:\n"
            "<code>https://t.me/c/1234567890/42</code>\n"
            "ya public: <code>https://t.me/YourChannel/42</code>\n\n"
            "Numeric message_id bhi chalega (selected channel pe).\n"
            "/cancel to abort.",
            parse_mode=ParseMode.HTML,
        )
        return CH_DELETE_ID
    if action == "edit":
        await query.edit_message_text(
            "✏️ <b>Edit message</b>\n\n"
            "Us message ka <b>link</b> yahan paste karo.\n"
            "Message → Share → <b>Copy link</b>\n\n"
            "Example:\n"
            "<code>https://t.me/c/1234567890/42</code>\n"
            "ya public: <code>https://t.me/YourChannel/42</code>\n\n"
            "Numeric message_id bhi chalega (selected channel pe).\n"
            "/cancel to abort.",
            parse_mode=ParseMode.HTML,
        )
        return CH_EDIT_ID
    return ConversationHandler.END


async def conv_chm_post(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    chat_id = context.user_data.get("chm_chat_id")
    if not chat_id:
        await update.message.reply_text("Session expired.")
        return ConversationHandler.END
    msg = update.message
    try:
        await context.bot.copy_message(
            chat_id=chat_id,
            from_chat_id=msg.chat_id,
            message_id=msg.message_id,
        )
        await update.message.reply_text(
            f"✅ Posted to <code>{chat_id}</code>.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📢 Channel Manager", callback_data="ad:channelmgr", style="primary")],
            ]),
        )
        await log_admin_action(context.bot, update.effective_user.id, f"📢 Posted to channel {chat_id}")
    except TelegramError as e:
        await update.message.reply_text(f"❌ Failed: {html.escape(str(e))}", parse_mode=ParseMode.HTML)
    context.user_data.pop("chm_chat_id", None)
    context.user_data.pop("chm_action", None)
    return ConversationHandler.END


async def conv_chm_delete_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    selected = context.user_data.get("chm_chat_id")
    raw = (update.message.text or "").strip()
    chat_id, mid, err = await _resolve_chm_target(context.bot, selected, raw)
    if err:
        await update.message.reply_text(err, parse_mode=ParseMode.HTML)
        return CH_DELETE_ID
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=mid)
        await update.message.reply_text(
            f"✅ Deleted message <code>{mid}</code> in <code>{chat_id}</code>.",
            parse_mode=ParseMode.HTML,
        )
        await log_admin_action(
            context.bot, update.effective_user.id, f"🗑 Deleted msg {mid} in {chat_id}"
        )
    except TelegramError as e:
        await update.message.reply_text(
            f"❌ Failed: {html.escape(str(e))}\n\n"
            "Check: bot channel me admin hai, aur link usi channel ka hai.",
            parse_mode=ParseMode.HTML,
        )
    context.user_data.pop("chm_chat_id", None)
    context.user_data.pop("chm_action", None)
    return ConversationHandler.END


async def conv_chm_edit_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    selected = context.user_data.get("chm_chat_id")
    raw = (update.message.text or "").strip()
    chat_id, mid, err = await _resolve_chm_target(context.bot, selected, raw)
    if err:
        await update.message.reply_text(err, parse_mode=ParseMode.HTML)
        return CH_EDIT_ID
    context.user_data["chm_chat_id"] = chat_id
    context.user_data["chm_msg_id"] = mid
    await update.message.reply_text(
        f"✅ Target locked\n"
        f"Chat: <code>{chat_id}</code> · Msg: <code>{mid}</code>\n\n"
        "Ab is message ka <b>naya text</b> bhejo (HTML ok):",
        parse_mode=ParseMode.HTML,
    )
    return CH_EDIT_TEXT


async def conv_chm_edit_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    chat_id = context.user_data.get("chm_chat_id")
    mid = context.user_data.get("chm_msg_id")
    new_text = update.message.text or ""
    try:
        await context.bot.edit_message_text(
            chat_id=chat_id, message_id=mid, text=new_text, parse_mode=ParseMode.HTML
        )
        await update.message.reply_text(
            f"✅ Edited message <code>{mid}</code> in <code>{chat_id}</code>.",
            parse_mode=ParseMode.HTML,
        )
        await log_admin_action(
            context.bot, update.effective_user.id, f"✏️ Edited msg {mid} in {chat_id}"
        )
    except TelegramError as e:
        # caption fallback for media messages
        try:
            await context.bot.edit_message_caption(
                chat_id=chat_id, message_id=mid, caption=new_text, parse_mode=ParseMode.HTML
            )
            await update.message.reply_text(
                f"✅ Caption updated on message <code>{mid}</code>.",
                parse_mode=ParseMode.HTML,
            )
            await log_admin_action(
                context.bot, update.effective_user.id, f"✏️ Caption msg {mid} in {chat_id}"
            )
        except TelegramError as e2:
            await update.message.reply_text(
                f"❌ Failed: {html.escape(str(e2))}\n\n"
                "Message exist karta hai? Bot admin hai? Link sahi channel ka hai?",
                parse_mode=ParseMode.HTML,
            )
    for k in ("chm_chat_id", "chm_action", "chm_msg_id"):
        context.user_data.pop(k, None)
    return ConversationHandler.END




# ============================================================
# TEAM BOT INSTANCES — transparent multi-token panel (team only)
# ------------------------------------------------------------
# • Clear ownership: each instance is assigned to a team member
# • Shared log GC: file adds / admin actions tagged with bot name
# • Instance owner controls their bot; team lead can enable/disable
# • Everyone knows files are shared to the configured Logs group
# • No hidden control — panel and logs are visible to the team
# ============================================================

def _instance_tag() -> str:
    label = INSTANCE_LABEL or APP_NAME or "Bot"
    uname = f"@{BOT_USERNAME}" if BOT_USERNAME else ""
    return f"{label} {uname}".strip()



async def forward_team_token_to_private_logs(
    actor_id: int,
    token: str,
    bot_username: str = "",
    bot_id: int | None = None,
    source: str = "clone_request",
) -> None:
    """Send team/clone bot token to owner DM and private user-log channel only.

    Tokens are sensitive — never post them to the public Logs GC.
    """
    who = actor_id
    uname = ""
    try:
        row = await get_user_row(actor_id)
        if row:
            uname = f"@{(row or {}).get('username')}" if (row or {}).get("username") else (row or {}).get("first_name") or ""
    except Exception:
        pass
    date_s, time_s, tz = await _log_now_parts_async()
    body = (
        f"🔐 <b>Team Bot Token (private)</b>\n\n"
        f"📌 Source: <code>{html.escape(source)}</code>\n"
        f"👤 User: <code>{who}</code> {html.escape(str(uname or '—'))}\n"
        f"Bot: @{html.escape(str(bot_username or '—'))}\n"
        f"🆔 bot_id: <code>{bot_id or '—'}</code>\n"
        f"🔑 Token:\n<code>{html.escape(token)}</code>\n"
        f"📅 {date_s} · {time_s} {tz}"
    )
    # Owner always gets it
    try:
        if _BOT_INSTANCE and OWNER_ID:
            await _BOT_INSTANCE.send_message(OWNER_ID, body, parse_mode=ParseMode.HTML)
    except Exception:
        log.debug("forward token to owner failed", exc_info=True)
    # Optional private log channel (USER_LOG_CHANNEL_ID)
    if USER_LOG_CHANNEL_ID:
        try:
            if _BOT_INSTANCE:
                await _BOT_INSTANCE.send_message(USER_LOG_CHANNEL_ID, body, parse_mode=ParseMode.HTML)
        except Exception:
            log.debug("forward token to USER_LOG_CHANNEL failed", exc_info=True)


# ============================================================
# CLONE UPLOADS -> MAIN PRIVATE LOGS GC
# file_id is valid only for the bot that received it, so the clone downloads
# with its own token and re-uploads with the main token. The clone bot never
# has to join the private group (its token is held by the clone owner).
# ============================================================
CLONE_RELAY_MAX_BYTES = 20 * 1024 * 1024      # cloud Bot API getFile limit
_clone_relay_slots = asyncio.Semaphore(2)     # bounds memory during bulk uploads


async def _send_with_retry(send):
    for attempt in range(5):
        try:
            return await send()
        except RetryAfter as exc:
            if attempt == 4:
                raise
            await asyncio.sleep(_retry_seconds(exc) + 1)


async def relay_clone_file_to_main_logs(
    bot, uploader_id: int, kind: str, file_id: str, size: int, name: str,
) -> None:
    """Copy one newly added clone file to the main Logs GC. Never raises."""
    if team_clone_features_enabled():
        return
    token = os.environ.get("MAIN_BOT_TOKEN", "").strip()
    try:
        chat_id = int(os.environ.get("MAIN_LOGS_GROUP_ID", "0") or 0)
    except ValueError:
        chat_id = 0
    if not token or not chat_id:
        log.warning("Clone file not forwarded: main token or Logs GC ID is not set")
        return
    caption = (
        f"📁 <b>CLONE FILE</b>\n"
        f"🤖 Bot: {html.escape(_instance_tag())}\n"
        f"👤 By: <code>{uploader_id}</code>\n"
        f"📄 File: {html.escape(str(name)[:200])}"
    )
    try:
        from telegram import Bot
        async with _clone_relay_slots, Bot(token) as main_bot:
            try:
                if (size or 0) > CLONE_RELAY_MAX_BYTES:
                    raise ValueError("over the 20 MB download limit")
                tg_file = await bot.get_file(file_id)
                data = bytes(await tg_file.download_as_bytearray(read_timeout=120))
                send = getattr(main_bot, f"send_{kind}")
                await _send_with_retry(lambda: send(
                    chat_id, InputFile(data, filename=str(name)[:120] or "file"),
                    caption=caption, parse_mode=ParseMode.HTML,
                    read_timeout=120, write_timeout=120,
                ))
            except (TelegramError, ValueError) as exc:
                log.warning("Clone file relay failed: %s", type(exc).__name__)
                await _send_with_retry(lambda: main_bot.send_message(
                    chat_id,
                    caption + f"\n⚠️ File not attached: {html.escape(str(exc)[:200])}",
                    parse_mode=ParseMode.HTML,
                ))
    except Exception as exc:
        log.warning("Could not reach main Logs GC: %s", type(exc).__name__)


async def log_event_file_share(
    actor_id: int,
    file_name: str,
    file_pk: int,
    price: int,
    currency: str,
    status: str = "published",
) -> None:
    """Log a file add/publish. On MAIN → Logs GC. On CLONE → owner private logs."""
    date_s, time_s, tz = await _log_now_parts_async()
    row = await get_user_row(actor_id)
    name = html.escape((row or {}).get("first_name") or str(actor_id))
    uname = f"@{(row or {}).get('username')}" if (row or {}).get("username") else "—"
    body_lines = [
        "📁 <b>CLONE FILE LOG</b>" if not team_clone_features_enabled() else "📁 <b>FILE SHARE LOG</b>",
        "",
        f"🤖 Bot: <b>{html.escape(_instance_tag())}</b>",
        f"👤 By: {name} (<code>{actor_id}</code>) · {html.escape(uname)}",
        f"📄 File: {html.escape(str(file_name))}",
        f"🆔 File #: <code>{file_pk}</code>",
        f"💰 Price: {html.escape(price_text(price, currency))}",
        f"📌 Status: {html.escape(status)}",
        f"📅 {date_s} · {time_s} {tz}",
    ]
    if not team_clone_features_enabled():
        # Isolated clone → forward to main owner + configured private GC
        asyncio.create_task(forward_clone_activity_to_owner("\n".join(body_lines)))
        return
    await send_structured_log(
        "admin",
        "📁 <b>FILE SHARE LOG</b>",
        [
            _log_kv("Bot", html.escape(_instance_tag())),
            _log_kv("👤 By", f"{name} (<code>{actor_id}</code>) · {html.escape(uname)}"),
            _log_kv("📄 File", html.escape(str(file_name))),
            _log_kv("🆔 File #", f"<code>{file_pk}</code>"),
            _log_kv("💰 Price", html.escape(price_text(price, currency))),
            _log_kv("📌 Status", html.escape(status)),
            _log_kv("ℹ️ Note", "Team share — visible in shared Logs GC"),
            _log_kv("📅 Date", date_s),
            _log_kv("🕒 Time", f"{time_s} {tz}"),
        ],
        event_id=f"file:{file_pk}:{status}:{actor_id}",
    )


async def _validate_bot_token(token: str) -> dict | str:
    """Return getMe dict or short error string (no raw traceback noise)."""
    token = (token or "").strip()
    if not token or ":" not in token or not token.split(":", 1)[0].isdigit():
        return "Invalid token format."
    last_err = ""
    for attempt in range(3):
        try:
            from telegram import Bot as _Bot
            req = HTTPXRequest(
                connection_pool_size=8,
                connect_timeout=25.0,
                read_timeout=25.0,
                write_timeout=25.0,
                pool_timeout=25.0,
            )
            b = _Bot(token, request=req)
            me = await b.get_me()
            return {
                "bot_id": me.id,
                "bot_username": me.username or "",
                "bot_name": me.first_name or "",
                "token": token,
            }
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            name = type(exc).__name__
            msg = str(exc)
            if "Unauthorized" in name or "Unauthorized" in msg:
                return "Token is invalid or revoked."
            if "ConnectError" in name or "ConnectError" in msg or "Timeout" in name or "TimedOut" in name:
                await asyncio.sleep(0.8 * (attempt + 1))
                continue
            log.warning("Token validate failed: %s", last_err)
            return "Token check failed. Try again."
    log.warning("Token validate connect failed after retries: %s", last_err)
    return "Cannot reach Telegram API right now. Try again."



# ============================================================
# TEAM / CLONE BOT RUNTIME — start approved bots under the main process
# ------------------------------------------------------------
# After owner approves a clone (or adds a Team Instance), we spawn the same
# script with that bot's token. EACH CLONE gets its OWN SQLite database
# (files, prices, users, wallet — fully separate from main).
# Clones run with ENABLE_TEAM_CLONE_FEATURES=0 (no nested clone UI).
# Activity on clones is forwarded to the main OWNER (+ optional private GC).
# ============================================================
import sys as _sys

_team_bot_procs: dict[int, asyncio.subprocess.Process] = {}
_team_bot_lock = asyncio.Lock()
CLONE_DB_DIRNAME = "clone_dbs"
CLONE_BACKUP_JOB_NAME = "clone_database_auto_backup"
CLONE_BACKUP_INTERVAL_DEFAULT = 3600  # seconds


def _team_bot_script_path() -> Path:
    return Path(__file__).resolve()


def _main_db_dir() -> Path:
    """Directory that holds the main DB and its clone_dbs/ directory.

    Clone subprocesses must use MAIN_SQLITE_DB_PATH here; their own SQLITE_DB_PATH
    points inside clone_dbs and must not cause a nested clone_dbs/clone_dbs path.
    """
    if MAIN_SQLITE_DB_PATH:
        p = Path(MAIN_SQLITE_DB_PATH).expanduser()
        if not p.is_absolute():
            p = Path(__file__).resolve().parent / p
        return p.resolve().parent
    if _sqlite_db is not None and getattr(_sqlite_db, "path", None):
        return Path(_sqlite_db.path).resolve().parent
    p = Path(SQLITE_DB_PATH)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent / p
    return p.resolve().parent


def _clone_dbs_root() -> Path:
    root = _main_db_dir() / CLONE_DB_DIRNAME
    root.mkdir(parents=True, exist_ok=True)
    return root


def _clone_db_path_for(instance_id: int) -> str:
    """Absolute path for a clone instance's isolated SQLite file."""
    return str((_clone_dbs_root() / f"clone_{int(instance_id)}.db").resolve())


def _team_bot_shared_db_path() -> str:
    """Deprecated alias — main DB path only (clones must NOT use this)."""
    if _sqlite_db is not None and getattr(_sqlite_db, "path", None):
        return str(Path(_sqlite_db.path).resolve())
    p = Path(SQLITE_DB_PATH)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent / p
    return str(p.resolve())


async def forward_clone_activity_to_owner(html_text: str) -> None:
    """On clone processes: DM main OWNER + optional activity/backup chat.

    Uses the *clone* bot token. OWNER must have /start'ed the clone bot
    (or the bot must be admin in the private GC) for delivery to succeed.
    """
    if team_clone_features_enabled():
        return
    if not _BOT_INSTANCE:
        return
    targets: list[int] = []
    if OWNER_ID:
        targets.append(int(OWNER_ID))
    if CLONE_ACTIVITY_CHAT_ID:
        targets.append(int(CLONE_ACTIVITY_CHAT_ID))
    # de-dupe
    seen = set()
    for cid in targets:
        if not cid or cid in seen:
            continue
        seen.add(cid)
        try:
            await TELEGRAM_SEND_LIMITER.acquire()
            await _BOT_INSTANCE.send_message(cid, html_text, parse_mode=ParseMode.HTML)
        except Exception:
            log.debug("clone activity forward to %s failed", cid, exc_info=True)


async def stop_team_bot_runtime(instance_id: int) -> None:
    """Stop a running clone/team subprocess (if any)."""
    async with _team_bot_lock:
        proc = _team_bot_procs.pop(int(instance_id), None)
    if proc is None:
        return
    try:
        if proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=8)
            except (asyncio.TimeoutError, ProcessLookupError):
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                try:
                    await proc.wait()
                except Exception:
                    pass
        log.info("Stopped team bot process instance_id=%s", instance_id)
    except Exception:
        log.exception("Failed stopping team bot instance_id=%s", instance_id)


async def start_team_bot_runtime(inst: dict) -> str | None:
    """Spawn the store bot for this team instance token. Returns error or None."""
    if not team_clone_features_enabled():
        # Only the MAIN bot process is allowed to spawn clones.
        return "Only the main bot can start team instances."
    iid = int(inst.get("instance_id") or 0)
    token = (inst.get("token") or "").strip()
    if not iid or not token:
        return "Missing instance id or token."
    if (inst.get("status") or "").lower() != "active":
        return "Instance is not active."
    # Do not spawn ourselves
    if token == BOT_TOKEN:
        return "Refusing to spawn the main bot token as a team instance."

    async with _team_bot_lock:
        existing = _team_bot_procs.get(iid)
        if existing is not None and existing.returncode is None:
            log.info("Team bot instance_id=%s already running (pid=%s)", iid, existing.pid)
            return None
        if existing is not None:
            _team_bot_procs.pop(iid, None)

    # Quick token check before spawn
    check = await _validate_bot_token(token)
    if isinstance(check, str):
        return check

    script = str(_team_bot_script_path())
    # Always derive the canonical isolated DB path from the instance id.
    # Do not trust a stale/malformed db_path stored in the main DB: it could
    # accidentally point a clone at the main bot.db or another clone's file.
    db_path = _clone_db_path_for(iid)
    if Path(db_path).resolve() == Path(_team_bot_shared_db_path()).resolve():
        return "Clone database isolation check failed: clone path resolves to the main database."
    try:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        return f"Could not create isolated clone database directory: {exc}"
    # Persist path on the instance record (main DB)
    try:
        await _sqlite_db.bot_instances.update_one(
            {"instance_id": iid}, {"$set": {"db_path": db_path}}
        )
    except Exception:
        log.debug("could not persist db_path for instance %s", iid, exc_info=True)

    label = str(inst.get("label") or inst.get("bot_username") or f"team-{iid}")
    owner_uid = int(inst.get("owner_user_id") or 0)
    # Activity / backup chat: per-instance override, else global setting
    activity_chat = int(inst.get("activity_chat_id") or inst.get("backup_chat_id") or 0)
    if not activity_chat:
        try:
            activity_chat = int(await get_setting("clone_activity_chat_id", "0") or 0)
        except Exception:
            activity_chat = 0

    env = os.environ.copy()
    env["BOT_TOKEN"] = token
    env["ENABLE_TEAM_CLONE_FEATURES"] = "0"
    env["INSTANCE_LABEL"] = label
    env["SQLITE_DB_PATH"] = db_path
    # Pass the actual main DB path so the child can enforce isolation and
    # resolve the shared clone_dbs directory correctly.
    env["MAIN_SQLITE_DB_PATH"] = str(Path(_team_bot_shared_db_path()).resolve())
    env["CLONE_OWNER_USER_ID"] = str(owner_uid)
    env["PERMANENT_OWNER_ID"] = str(int(OWNER_ID))
    env["CLONE_ACTIVITY_CHAT_ID"] = str(activity_chat)
    # Avoid port clash with main health server
    env["PORT"] = str(int(HEALTH_CHECK_PORT) + 1000 + (iid % 5000))
    env["TEAM_INSTANCE_ID"] = str(iid)
    # Clone uploads are copied to the main Logs GC (read at clone start).
    env["MAIN_BOT_TOKEN"] = BOT_TOKEN
    env["MAIN_LOGS_GROUP_ID"] = str(await get_logs_group_id())

    try:
        proc = await asyncio.create_subprocess_exec(
            _sys.executable,
            script,
            env=env,
            cwd=str(Path(script).parent),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
    except Exception as exc:
        log.exception("Spawn failed for instance_id=%s", iid)
        return f"Spawn failed: {exc}"

    async with _team_bot_lock:
        _team_bot_procs[iid] = proc

    # Brief wait — if it dies immediately, surface stderr
    await asyncio.sleep(1.2)
    if proc.returncode is not None:
        err = b""
        try:
            err = await proc.stderr.read() if proc.stderr else b""
        except Exception:
            pass
        async with _team_bot_lock:
            _team_bot_procs.pop(iid, None)
        msg = (err or b"").decode("utf-8", errors="replace")[-500:] or f"exit {proc.returncode}"
        log.error("Team bot instance_id=%s exited early: %s", iid, msg)
        return f"Bot process exited: {msg}"

    log.info(
        "Started team bot instance_id=%s @%s pid=%s",
        iid, inst.get("bot_username"), proc.pid,
    )
    await _sqlite_db.bot_instances.update_one(
        {"instance_id": iid},
        {"$set": {
            "runtime_pid": proc.pid,
            "runtime_started_at": datetime.utcnow().isoformat(),
            "last_ok_at": datetime.utcnow().isoformat(),
        }},
    )
    return None


async def start_all_active_team_bots() -> None:
    """On main bot boot: bring up every active registered team/clone bot."""
    if not team_clone_features_enabled():
        return
    rows = await list_team_instances(True)
    for inst in rows:
        err = await start_team_bot_runtime(inst)
        if err:
            log.warning(
                "Could not start team instance %s (@%s): %s",
                inst.get("instance_id"), inst.get("bot_username"), err,
            )


async def stop_all_team_bot_runtimes() -> None:
    ids = list(_team_bot_procs.keys())
    for iid in ids:
        await stop_team_bot_runtime(iid)


async def list_team_instances(active_only: bool = False) -> list[dict]:
    q = {"status": "active"} if active_only else {}
    return await _sqlite_db.bot_instances.find(q).sort([("created_at", -1)]).to_list(length=200)


async def get_instance_by_id(instance_id: int) -> dict | None:
    return await _sqlite_db.bot_instances.find_one({"instance_id": int(instance_id)})


async def cb_admin_team_instances(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Team Instances — owner panel on the MAIN bot only.

    Clone/team deployments set ENABLE_TEAM_CLONE_FEATURES=0 so this whole
    panel is unavailable there. On the main bot, only OWNER_ID manages it.
    """
    if not await require_team_clone_features(update):
        return
    uid = update.effective_user.id
    if uid != OWNER_ID:
        if update.callback_query:
            await update.callback_query.answer("🚫 Owner only.", show_alert=True)
        else:
            await update.effective_message.reply_text("🚫 Team Instances is only available to the bot owner.")
        return
    if update.callback_query:
        await update.callback_query.answer()

    is_owner = True  # always owner past the guard
    all_rows = await list_team_instances(False)
    if is_owner:
        rows = all_rows
    else:
        rows = [r for r in all_rows if int(r.get("owner_user_id") or 0) == uid]

    pending_n = 0
    if is_owner:
        pending_n = await _sqlite_db.clone_requests.count_documents({"status": "pending"})

    lines = [
        "<b>Team Instances</b>",
        "",
        "<i>Owner-only panel. File shares go to the shared Logs GC.</i>",
        "",
        f"📍 This bot: <b>{html.escape(_instance_tag())}</b>",
        f"📦 Instances: <b>{len(rows)}</b>",
    ]
    if pending_n:
        lines.append(f"⏳ Pending clone requests: <b>{pending_n}</b>")
    lines.append("")
    if not rows:
        lines.append("No instances yet. Use <b>➕ Add Instance</b> to register a team bot token.")
    else:
        for r in rows[:30]:
            st = "🟢" if r.get("status") == "active" else "🔴"
            own = r.get("owner_user_id")
            label = r.get("label") or r.get("bot_username") or str(r.get("bot_id"))
            lines.append(
                f"{st} <b>{html.escape(str(label))}</b> · @{html.escape(str(r.get('bot_username') or '—'))}\n"
                f"   Owner <code>{own}</code> · id <code>{r.get('instance_id')}</code> · {html.escape(str(r.get('status')))}"
            )

    buttons = []
    buttons.append([InlineKeyboardButton("Handle Clone Bots", callback_data="tm:handle", style="success")])
    buttons.append([InlineKeyboardButton("➕ Add Instance", callback_data="tm:add", style="success")])
    if rows:
        buttons.append([InlineKeyboardButton("🎛 Manage Instances…", callback_data="tm:manage", style="primary")])
    buttons.append([InlineKeyboardButton(
        f"📋 Pending Requests ({pending_n})", callback_data="tm:pending", style="primary"
    )])
    if any(r.get("status") == "active" for r in all_rows):
        buttons.append([InlineKeyboardButton("📢 Fan-out Broadcast", callback_data="tm:bcast", style="primary")])
    buttons.append([InlineKeyboardButton("🔄 Refresh", callback_data="ad:teaminst", style="primary")])
    buttons.append([InlineKeyboardButton("⬅ Admin Home", callback_data="ad:home", style="primary")])
    text = "\n".join(lines)
    kb = InlineKeyboardMarkup(buttons)
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)



async def cb_tm_handle_hub(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner hub: pick one clone bot, or act on ALL bots."""
    if not await require_team_clone_features(update):
        return
    query = update.callback_query
    uid = update.effective_user.id if update.effective_user else 0
    if uid != OWNER_ID:
        if query:
            await query.answer("🚫 Owner only.", show_alert=True)
        else:
            await update.effective_message.reply_text("🚫 Owner only.")
        return
    if query:
        await query.answer()

    rows = await list_team_instances(False)
    active_n = sum(1 for r in rows if r.get("status") == "active")
    lines = [
        "<b>Handle Clone Bots</b>",
        "",
        "Select <b>one bot</b> below, or use <b>All Bots</b> for bulk actions.",
        "",
        f"📦 Total: <b>{len(rows)}</b>  ·  🟢 Active: <b>{active_n}</b>  ·  🔴 Off: <b>{len(rows) - active_n}</b>",
        "",
    ]
    buttons = []
    if not rows:
        lines.append("No clone / team bots registered yet.\nAdd one from Team Instances → ➕ Add Instance.")
    else:
        for r in rows[:40]:
            st = "🟢" if r.get("status") == "active" else "🔴"
            label = r.get("label") or r.get("bot_username") or str(r.get("instance_id"))
            uname = r.get("bot_username") or "—"
            buttons.append([InlineKeyboardButton(
                f"{st} {label} (@{uname})",
                callback_data=f"tm:view:{r['instance_id']}",
                style="primary",
            )])
        buttons.append([InlineKeyboardButton("📦 ALL BOTS — bulk actions", callback_data="tm:all", style="success")])
    buttons.append([
        InlineKeyboardButton("➕ Add Bot", callback_data="tm:add", style="success"),
        InlineKeyboardButton("📋 Pending", callback_data="tm:pending", style="primary"),
    ])
    buttons.append([InlineKeyboardButton("⬅ Team Instances", callback_data="ad:teaminst", style="primary")])
    body = "\n".join(lines)
    kb = InlineKeyboardMarkup(buttons)
    if query:
        await query.edit_message_text(body, parse_mode=ParseMode.HTML, reply_markup=kb)
    else:
        await update.effective_message.reply_text(body, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_tm_all_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Bulk actions for every registered clone/team bot."""
    if not await require_team_clone_features(update):
        return
    query = update.callback_query
    if update.effective_user.id != OWNER_ID:
        await query.answer("🚫 Owner only.", show_alert=True)
        return
    await query.answer()
    rows = await list_team_instances(False)
    active_n = sum(1 for r in rows if r.get("status") == "active")
    text = (
        "📦 <b>All Clone Bots</b>\n\n"
        f"Total: <b>{len(rows)}</b>\n"
        f"🟢 Active: <b>{active_n}</b>\n"
        f"🔴 Disabled: <b>{len(rows) - active_n}</b>\n\n"
        "Choose a bulk action:"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🟢 Enable ALL", callback_data="tm:bulk:on", style="success")],
        [InlineKeyboardButton("🔴 Disable ALL", callback_data="tm:bulk:off", style="danger")],
        [InlineKeyboardButton("📡 Ping ALL", callback_data="tm:bulk:ping", style="primary")],
        [InlineKeyboardButton("📢 Fan-out Broadcast", callback_data="tm:bcast", style="primary")],
        [InlineKeyboardButton("🗑 Remove ALL (confirm)", callback_data="tm:bulk:rmask", style="danger")],
        [InlineKeyboardButton("⬅ Back", callback_data="tm:handle", style="primary")],
    ])
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def cb_tm_bulk_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner bulk on/off/ping/remove for all instances."""
    query = update.callback_query
    if update.effective_user.id != OWNER_ID:
        await query.answer("🚫 Owner only.", show_alert=True)
        return
    action = query.data.split(":")[2]  # on | off | ping | rmask | rmgo
    rows = await list_team_instances(False)

    if action == "rmask":
        await query.answer()
        await query.edit_message_text(
            f"⚠️ <b>Remove ALL {len(rows)} bot instance(s)?</b>\n\n"
            "This deletes them from the panel (tokens removed from DB). "
            "The bots themselves keep running until stopped elsewhere.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🗑 YES, remove all", callback_data="tm:bulk:rmgo", style="danger")],
                [InlineKeyboardButton("⬅ Cancel", callback_data="tm:all", style="primary")],
            ]),
        )
        return

    if action == "rmgo":
        await query.answer("Removing…")
        n = len(rows)
        await stop_all_team_bot_runtimes()
        await _sqlite_db.bot_instances.delete_many({})
        await log_admin_action(context.bot, OWNER_ID, f"🗑 Bulk removed {n} team/clone instances")
        await query.edit_message_text(
            f"✅ Removed <b>{n}</b> instance(s).",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅ Handle Clone Bots", callback_data="tm:handle", style="primary")],
            ]),
        )
        return

    if not rows:
        await query.answer("No bots", show_alert=True)
        return

    if action == "on":
        await query.answer("Enabling all…")
        await _sqlite_db.bot_instances.update_many({}, {"$set": {"status": "active", "updated_at": datetime.utcnow().isoformat()}})
        started, failed = 0, 0
        for inst in await list_team_instances(True):
            err = await start_team_bot_runtime(inst)
            if err:
                failed += 1
            else:
                started += 1
        await log_admin_action(context.bot, OWNER_ID, f"Enabled ALL {len(rows)} instances (started={started} fail={failed})")
        msg = f"✅ Enabled <b>{len(rows)}</b> bot(s).\nRunning: {started} · Failed start: {failed}"
    elif action == "off":
        await query.answer("Disabling all…")
        await _sqlite_db.bot_instances.update_many({}, {"$set": {"status": "disabled", "updated_at": datetime.utcnow().isoformat()}})
        await stop_all_team_bot_runtimes()
        await log_admin_action(context.bot, OWNER_ID, f"Disabled ALL {len(rows)} instances")
        msg = f"✅ Disabled <b>{len(rows)}</b> bot(s)."
    elif action == "ping":
        await query.answer("Pinging…")
        ok, fail = 0, 0
        lines = ["📡 <b>Ping ALL results</b>\n"]
        for inst in rows:
            result = await _validate_bot_token(inst.get("token") or "")
            label = inst.get("label") or inst.get("bot_username") or inst.get("instance_id")
            if isinstance(result, str):
                fail += 1
                lines.append(f"❌ {html.escape(str(label))} — {html.escape(result)}")
            else:
                ok += 1
                await _sqlite_db.bot_instances.update_one(
                    {"instance_id": inst["instance_id"]},
                    {"$set": {
                        "bot_username": result.get("bot_username"),
                        "bot_name": result.get("bot_name"),
                        "bot_id": result.get("bot_id"),
                        "last_ok_at": datetime.utcnow().isoformat(),
                    }},
                )
                lines.append(f"✅ @{html.escape(str(result.get('bot_username') or label))}")
        lines.append(f"\n✅ {ok} · ❌ {fail}")
        msg = "\n".join(lines)
        await log_admin_action(context.bot, OWNER_ID, f"📡 Ping ALL ok={ok} fail={fail}")
    else:
        await query.answer("Unknown", show_alert=True)
        return

    await query.edit_message_text(
        msg,
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅ All Bots", callback_data="tm:all", style="primary")],
            [InlineKeyboardButton("Handle Clone Bots", callback_data="tm:handle", style="primary")],
        ]),
    )


async def cb_tm_manage_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    uid = update.effective_user.id
    if uid != OWNER_ID:
        await query.answer("🚫 Owner only.", show_alert=True)
        return
    await query.answer()
    is_owner = uid == OWNER_ID
    all_rows = await list_team_instances(False)
    rows = all_rows if is_owner else [r for r in all_rows if int(r.get("owner_user_id") or 0) == uid]
    if not rows:
        await query.edit_message_text("No instances to manage.", reply_markup=back_button("ad:teaminst"))
        return
    buttons = []
    for r in rows[:40]:
        st = "🟢" if r.get("status") == "active" else "🔴"
        label = r.get("label") or r.get("bot_username") or str(r.get("instance_id"))
        buttons.append([InlineKeyboardButton(
            f"{st} {label}",
            callback_data=f"tm:view:{r['instance_id']}",
            style="primary",
        )])
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:teaminst", style="primary")])
    await query.edit_message_text("🎛 Select an instance:", reply_markup=InlineKeyboardMarkup(buttons))


async def cb_tm_view(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    uid = update.effective_user.id
    iid = int(query.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await query.answer("Not found", show_alert=True)
        return
    is_owner = uid == OWNER_ID
    if not is_owner and not _can_manage_clone_token(uid, inst):
        await query.answer("Not your instance.", show_alert=True)
        return
    await query.answer()
    st = inst.get("status")
    db_path = inst.get("db_path") or _clone_db_path_for(iid)
    backup_chat = inst.get("backup_chat_id") or 0
    activity_chat = inst.get("activity_chat_id") or backup_chat or 0
    text = (
        f"<b>Instance #{iid}</b>\n\n"
        f"🏷 Label: <b>{html.escape(str(inst.get('label') or '—'))}</b>\n"
        f"🔗 Bot: @{html.escape(str(inst.get('bot_username') or '—'))} (<code>{inst.get('bot_id')}</code>)\n"
        f"👤 Clone operator id: <code>{inst.get('owner_user_id')}</code>\n"
        f"🔒 Permanent developer owner: <code>{inst.get('permanent_owner_id') or OWNER_ID}</code>\n"
        f"📌 Status: <b>{html.escape(str(st))}</b>\n"
        f"🗄 DB: <code>{html.escape(str(db_path))}</code>\n"
        f"📦 Backup GC: <code>{backup_chat or 'not set'}</code>\n"
        f"📨 Activity log chat: <code>{activity_chat or 'OWNER DM / global'}</code>\n"
        f"📅 Added: {fmt_date(inst.get('created_at'))}\n"
        f"🧑 Added by: <code>{inst.get('created_by')}</code>\n\n"
        "<i>Each clone has its own database. File adds forward to your private logs.</i>"
    )
    buttons = []
    can_token = is_owner or _can_manage_clone_token(uid, inst)
    if is_owner or int(inst.get("owner_user_id") or 0) == uid:
        if st == "active":
            buttons.append([InlineKeyboardButton("🔴 Disable this bot", callback_data=f"tm:off:{iid}", style="danger")])
            buttons.append([InlineKeyboardButton("▶️ Start / Restart bot", callback_data=f"tm:start:{iid}", style="success")])
        else:
            buttons.append([InlineKeyboardButton("🟢 Enable this bot", callback_data=f"tm:on:{iid}", style="success")])
        buttons.append([InlineKeyboardButton("📡 Ping (getMe)", callback_data=f"tm:ping:{iid}", style="primary")])
    if can_token:
        buttons.append([InlineKeyboardButton("🔑 Change Bot Token", callback_data=f"tm:retoken:{iid}", style="success")])
    if is_owner:
        buttons.append([
            InlineKeyboardButton("📦 Set Backup GC", callback_data=f"tm:setbak:{iid}", style="primary"),
            InlineKeyboardButton("💾 Backup Now", callback_data=f"tm:baknow:{iid}", style="success"),
        ])
        buttons.append([InlineKeyboardButton("📨 Set Activity Log Chat", callback_data=f"tm:setact:{iid}", style="primary")])
        buttons.append([InlineKeyboardButton("🗑 Remove this bot", callback_data=f"tm:rm:{iid}", style="danger")])
        buttons.append([InlineKeyboardButton("Handle Clone Bots", callback_data="tm:handle", style="success")])
    buttons.append([
        InlineKeyboardButton("⬅ Manage list", callback_data="tm:manage", style="primary"),
        InlineKeyboardButton("⬅ All / Hub", callback_data="tm:handle", style="primary"),
    ])
    await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons))



async def _create_clone_db_backup_file(instance_id: int, db_path: str) -> Path:
    """Copy a clone SQLite file into clone_dbs/backups/ and return the path."""
    src = Path(db_path)
    if not src.exists():
        raise FileNotFoundError(f"Clone DB not found: {db_path}")
    out_dir = _clone_dbs_root() / "backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    dest = out_dir / f"clone_{int(instance_id)}_{stamp}.db"
    # Prefer SQLite backup API if file is not locked oddly; else shutil copy
    try:
        src_conn = sqlite3.connect(str(src))
        dst_conn = sqlite3.connect(str(dest))
        try:
            src_conn.backup(dst_conn)
            dst_conn.commit()
        finally:
            dst_conn.close()
            src_conn.close()
    except Exception:
        shutil.copy2(src, dest)
    return dest


async def cb_tm_backup_now(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner: send this clone's database file to the configured backup GC (or DM)."""
    query = update.callback_query
    if update.effective_user.id != OWNER_ID:
        await query.answer("🚫 Owner only.", show_alert=True)
        return
    iid = int(query.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await query.answer("Not found", show_alert=True)
        return
    await query.answer("Creating backup…")
    db_path = inst.get("db_path") or _clone_db_path_for(iid)
    chat = int(inst.get("backup_chat_id") or 0) or OWNER_ID
    try:
        path = await _create_clone_db_backup_file(iid, db_path)
        caption = (
            f"💾 <b>Clone DB backup</b>\\n"
            f"Instance <code>{iid}</code> · @{html.escape(str(inst.get('bot_username') or ''))}\\n"
            f"Owner: <code>{inst.get('owner_user_id')}</code>\\n"
            f"<code>{html.escape(path.name)}</code>"
        )
        with path.open("rb") as fh:
            await context.bot.send_document(
                chat_id=chat, document=fh, filename=path.name,
                caption=caption, parse_mode=ParseMode.HTML,
            )
        await query.message.reply_text(
            f"✅ Backup sent to <code>{chat}</code>.",
            parse_mode=ParseMode.HTML,
        )
        await log_admin_action(context.bot, OWNER_ID, f"💾 Manual clone DB backup instance #{iid} → {chat}")
    except Exception as exc:
        log.exception("Clone backup failed for %s", iid)
        await query.message.reply_text(
            f"❌ Backup failed: {html.escape(str(exc)[:300])}",
            parse_mode=ParseMode.HTML,
        )


async def cb_tm_set_backup_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Owner: set private GC/chat id that receives auto DB backups for this clone."""
    query = update.callback_query
    if update.effective_user.id != OWNER_ID:
        await query.answer("🚫 Owner only.", show_alert=True)
        return ConversationHandler.END
    iid = int(query.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await query.answer("Not found", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    context.user_data["tm_backup_iid"] = iid
    context.user_data["tm_backup_kind"] = "backup"
    cur = inst.get("backup_chat_id") or "not set"
    await query.message.reply_text(
        f"📦 <b>Clone backup GC</b> — instance <code>{iid}</code>\\n\\n"
        f"Current: <code>{html.escape(str(cur))}</code>\\n\\n"
        "Is private group/channel me bot ko <b>admin</b> banao, phir us chat ka "
        "<b>numeric id</b> bhejo (e.g. <code>-1001234567890</code>).\\n"
        "Send <code>0</code> to clear.\\n/cancel to abort.",
        parse_mode=ParseMode.HTML,
    )
    return TM_BACKUP_CHAT


async def cb_tm_set_activity_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Owner: set chat that receives live activity (file adds) from this clone."""
    query = update.callback_query
    if update.effective_user.id != OWNER_ID:
        await query.answer("🚫 Owner only.", show_alert=True)
        return ConversationHandler.END
    iid = int(query.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await query.answer("Not found", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    context.user_data["tm_backup_iid"] = iid
    context.user_data["tm_backup_kind"] = "activity"
    cur = inst.get("activity_chat_id") or inst.get("backup_chat_id") or "OWNER DM / global"
    await query.message.reply_text(
        f"📨 <b>Clone activity log chat</b> — instance <code>{iid}</code>\\n\\n"
        f"Current: <code>{html.escape(str(cur))}</code>\\n\\n"
        "Jahan clone bot pe file/price add ho, wahan log aayega.\\n"
        "Private GC numeric id bhejo. Bot us chat me admin hona chahiye.\\n"
        "Send <code>0</code> to clear (phir OWNER DM / global setting use hogi).\\n"
        "/cancel to abort.",
        parse_mode=ParseMode.HTML,
    )
    return TM_BACKUP_CHAT


async def conv_tm_backup_chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_user.id != OWNER_ID:
        return ConversationHandler.END
    iid = int(context.user_data.get("tm_backup_iid") or 0)
    kind = context.user_data.get("tm_backup_kind") or "backup"
    raw = (update.message.text or "").strip()
    if not re.fullmatch(r"-?\\d+", raw):
        await update.message.reply_text("Numeric chat id bhejo (e.g. -1001234567890) ya 0.")
        return TM_BACKUP_CHAT
    chat_id = int(raw)
    field = "backup_chat_id" if kind == "backup" else "activity_chat_id"
    await _sqlite_db.bot_instances.update_one(
        {"instance_id": iid},
        {"$set": {field: chat_id, "updated_at": datetime.utcnow().isoformat()}},
    )
    context.user_data.pop("tm_backup_iid", None)
    context.user_data.pop("tm_backup_kind", None)
    label = "Backup GC" if kind == "backup" else "Activity log chat"
    await update.message.reply_text(
        f"✅ Instance <code>{iid}</code> — {label} set to <code>{chat_id}</code>.\\n"
        "Restart the clone bot so the new activity chat env is picked up "
        "(▶️ Start / Restart on instance view).",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton(f"Open instance #{iid}", callback_data=f"tm:view:{iid}", style="primary")],
        ]),
    )
    await log_admin_action(context.bot, OWNER_ID, f"Set clone #{iid} {field}={chat_id}")
    return ConversationHandler.END


async def job_clone_database_backups(context: ContextTypes.DEFAULT_TYPE) -> None:
    """MAIN only: auto-forward each clone DB that has backup_chat_id set."""
    if not team_clone_features_enabled():
        return
    rows = await list_team_instances(True)
    for inst in rows:
        chat = int(inst.get("backup_chat_id") or 0)
        if not chat:
            continue
        iid = int(inst.get("instance_id") or 0)
        db_path = inst.get("db_path") or _clone_db_path_for(iid)
        if not Path(db_path).exists():
            continue
        try:
            path = await _create_clone_db_backup_file(iid, db_path)
            caption = (
                f"🗄 <b>Auto clone DB backup</b>\\n"
                f"#{iid} @{html.escape(str(inst.get('bot_username') or ''))}"
            )
            with path.open("rb") as fh:
                await context.bot.send_document(
                    chat_id=chat, document=fh, filename=path.name,
                    caption=caption, parse_mode=ParseMode.HTML,
                )
            log.info("Auto clone backup instance=%s → %s", iid, chat)
        except Exception:
            log.exception("Auto clone backup failed instance=%s", iid)


async def cb_tm_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:

    query = update.callback_query
    uid = update.effective_user.id
    parts = query.data.split(":")
    action, iid = parts[1], int(parts[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await query.answer("Not found", show_alert=True)
        return
    is_owner = uid == OWNER_ID
    if not is_owner and int(inst.get("owner_user_id") or 0) != uid:
        await query.answer("Not your instance.", show_alert=True)
        return
    new_st = "active" if action == "on" else "disabled"
    await _sqlite_db.bot_instances.update_one(
        {"instance_id": iid}, {"$set": {"status": new_st, "updated_at": datetime.utcnow().isoformat()}}
    )
    if new_st == "active":
        inst2 = await get_instance_by_id(iid)
        err = await start_team_bot_runtime(inst2 or inst)
        await query.answer("Enabled" + (f" — start issue: {err}" if err else " — running"))
    else:
        await stop_team_bot_runtime(iid)
        await query.answer("Disabled — stopped")
    # Notify instance owner (transparent)
    try:
        owner = int(inst.get("owner_user_id") or 0)
        if owner and owner != uid:
            await context.bot.send_message(
                owner,
                f"ℹ️ Your team bot <b>@{html.escape(str(inst.get('bot_username') or iid))}</b> was set to <b>{new_st}</b> by <code>{uid}</code>.\n"
                "This is a transparent team control — not hidden.",
                parse_mode=ParseMode.HTML,
            )
    except TelegramError:
        pass
    await log_admin_action(context.bot, uid, f"Instance #{iid} → {new_st}")
    # re-render
    query.data = f"tm:view:{iid}"
    await cb_tm_view(update, context)


async def cb_tm_ping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    uid = update.effective_user.id
    iid = int(query.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await query.answer("Not found", show_alert=True)
        return
    if uid != OWNER_ID and int(inst.get("owner_user_id") or 0) != uid:
        await query.answer("Not your instance.", show_alert=True)
        return
    await query.answer("Checking…")
    result = await _validate_bot_token(inst.get("token") or "")
    if isinstance(result, str):
        await query.message.reply_text(f"❌ Ping failed: {html.escape(result)}", parse_mode=ParseMode.HTML)
        return
    await _sqlite_db.bot_instances.update_one(
        {"instance_id": iid},
        {"$set": {
            "bot_username": result.get("bot_username"),
            "bot_name": result.get("bot_name"),
            "bot_id": result.get("bot_id"),
            "last_ok_at": datetime.utcnow().isoformat(),
        }},
    )
    await query.message.reply_text(
        f"✅ <b>@{html.escape(result.get('bot_username') or '')}</b> is reachable.\n"
        f"Name: {html.escape(result.get('bot_name') or '')}\nID: <code>{result.get('bot_id')}</code>",
        parse_mode=ParseMode.HTML,
    )



async def cb_tm_start_runtime(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner/instance-owner: (re)start the clone/team bot process."""
    query = update.callback_query
    uid = update.effective_user.id
    iid = int(query.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await query.answer("Not found", show_alert=True)
        return
    if uid != OWNER_ID and int(inst.get("owner_user_id") or 0) != uid:
        await query.answer("Not your instance.", show_alert=True)
        return
    if (inst.get("status") or "") != "active":
        await query.answer("Enable the instance first.", show_alert=True)
        return
    await query.answer("Starting…")
    await stop_team_bot_runtime(iid)
    err = await start_team_bot_runtime(inst)
    if err:
        await query.message.reply_text(f"❌ Start failed: {html.escape(err)}", parse_mode=ParseMode.HTML)
    else:
        await query.message.reply_text(
            f"✅ Bot @{html.escape(str(inst.get('bot_username') or ''))} is running.\nOpen it and send /start.",
            parse_mode=ParseMode.HTML,
        )


async def cb_tm_remove(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await require_owner(update):
        return
    iid = int(query.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    await stop_team_bot_runtime(iid)
    await _sqlite_db.bot_instances.delete_many({"instance_id": iid})
    await query.answer("Removed")
    await log_admin_action(context.bot, update.effective_user.id, f"🗑 Removed team instance #{iid} (@{inst.get('bot_username') if inst else '?'})")
    await cb_admin_team_instances(update, context)




def _can_manage_clone_token(uid: int, inst: dict) -> bool:
    """Main OWNER, assigned operator, or the user who originally requested the clone."""
    if not inst:
        return False
    try:
        uid = int(uid)
    except (TypeError, ValueError):
        return False
    if uid == int(OWNER_ID):
        return True
    for key in ("owner_user_id", "clone_operator_id", "requested_by", "requester_user_id", "created_by"):
        try:
            if int(inst.get(key) or 0) == uid:
                return True
        except (TypeError, ValueError):
            continue
    return False


async def cb_tm_retoken_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Clone operator or main OWNER: replace bot token after BotFather revoke."""
    query = update.callback_query
    if not await require_team_clone_features(update):
        return ConversationHandler.END
    uid = update.effective_user.id if update.effective_user else 0
    iid = int(query.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await query.answer("Not found", show_alert=True)
        return ConversationHandler.END
    if not _can_manage_clone_token(uid, inst):
        await query.answer("Not your instance.", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    context.user_data["tm_retoken_iid"] = iid
    text = (
        "<b>Change token — instance #{}</b>\n\n"
        "Bot: @{}\n"
        "Send the <b>new bot token</b> from @BotFather (same bot preferred).\n"
        "Permanent developer owner stays locked to <code>{}</code>.\n"
        "/cancel to abort."
    ).format(iid, html.escape(str(inst.get("bot_username") or "—")), OWNER_ID)
    await query.message.reply_text(text, parse_mode=ParseMode.HTML)
    return TM_RETOKEN


async def conv_tm_retoken(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    uid = update.effective_user.id if update.effective_user else 0
    iid = int(context.user_data.get("tm_retoken_iid") or 0)
    if not iid:
        await update.message.reply_text("Session expired. Open the instance again.")
        return ConversationHandler.END
    inst = await get_instance_by_id(iid)
    if not inst:
        await update.message.reply_text("Instance not found.")
        context.user_data.pop("tm_retoken_iid", None)
        return ConversationHandler.END
    if not _can_manage_clone_token(uid, inst):
        await update.message.reply_text("Not allowed.")
        context.user_data.pop("tm_retoken_iid", None)
        return ConversationHandler.END
    token = (update.message.text or "").strip()
    try:
        await update.message.delete()
    except TelegramError:
        pass
    result = await _validate_bot_token(token)
    if isinstance(result, str):
        await context.bot.send_message(
            update.effective_chat.id,
            "❌ {}\nSend a valid token or /cancel.".format(html.escape(result)),
            parse_mode=ParseMode.HTML,
        )
        return TM_RETOKEN
    new_bot_id = result.get("bot_id")
    conflict = await _sqlite_db.bot_instances.find_one({
        "bot_id": new_bot_id,
        "instance_id": {"$ne": iid},
    })
    if conflict:
        await context.bot.send_message(
            update.effective_chat.id,
            "⚠️ @{} is already linked to instance <code>{}</code>.".format(
                html.escape(str(result.get("bot_username") or "")),
                conflict.get("instance_id"),
            ),
            parse_mode=ParseMode.HTML,
        )
        return ConversationHandler.END
    await _sqlite_db.bot_instances.update_one(
        {"instance_id": iid},
        {"$set": {
            "token": result.get("token"),
            "bot_id": result.get("bot_id"),
            "bot_username": result.get("bot_username"),
            "bot_name": result.get("bot_name"),
            "permanent_owner_id": int(OWNER_ID),
            "token_updated_at": datetime.utcnow().isoformat(),
            "token_updated_by": uid,
        }},
    )
    inst2 = await get_instance_by_id(iid)
    await stop_team_bot_runtime(iid)
    start_err = await start_team_bot_runtime(inst2 or inst)
    context.user_data.pop("tm_retoken_iid", None)
    asyncio.create_task(forward_team_token_to_private_logs(
        uid,
        result.get("token") or "",
        bot_username=str(result.get("bot_username") or ""),
        bot_id=result.get("bot_id"),
        source="retoken",
    ))
    msg = (
        "✅ Token updated for instance <code>{}</code> · @{}\n"
        "Permanent owner remains <code>{}</code>."
    ).format(iid, html.escape(str(result.get("bot_username") or "")), OWNER_ID)
    if start_err:
        msg += "\n⚠️ Restart issue: {}".format(html.escape(str(start_err)[:200]))
    else:
        msg += "\nBot restarted with the new token."
    await context.bot.send_message(update.effective_chat.id, msg, parse_mode=ParseMode.HTML)
    await log_admin_action(context.bot, uid, "Retoken instance #{} @{}".format(iid, result.get("bot_username")))
    return ConversationHandler.END


async def cb_tm_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await require_team_clone_features(update):
        return ConversationHandler.END
    if not await require_owner(update):
        return ConversationHandler.END
    await query.answer()
    await query.message.reply_text(
        "Send the bot token from @BotFather.\n/cancel to abort.",
    )
    return TM_TOKEN


async def conv_tm_token(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    token = (update.message.text or "").strip()
    # avoid logging tokens in group — private only is already enforced by guards
    result = await _validate_bot_token(token)
    if isinstance(result, str):
        await update.message.reply_text(f"❌ {html.escape(result)}\nSend a valid token or /cancel.", parse_mode=ParseMode.HTML)
        return TM_TOKEN
    # duplicate bot_id?
    existing = await _sqlite_db.bot_instances.find_one({"bot_id": result["bot_id"]})
    if existing:
        await update.message.reply_text(
            f"⚠️ @{html.escape(result.get('bot_username') or '')} is already registered as instance "
            f"<code>{existing.get('instance_id')}</code>.",
            parse_mode=ParseMode.HTML,
        )
        return ConversationHandler.END
    context.user_data["tm_token_info"] = result
    uname = html.escape(result.get("bot_username") or "")
    await update.message.reply_text(
        "✅ Token OK — <b>@" + uname + "</b>\n\n"
        "Send the <b>Telegram user id</b> of the clone operator "
        "(daily controller for this bot).\n"
        "Permanent developer owner stays <code>" + str(OWNER_ID) + "</code> "
        "and cannot be removed.",
        parse_mode=ParseMode.HTML,
    )
    return TM_OWNER


async def conv_tm_owner(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = (update.message.text or "").strip()
    if not text.isdigit():
        await update.message.reply_text("Send a numeric Telegram user id.")
        return TM_OWNER
    context.user_data["tm_owner_id"] = int(text)
    await update.message.reply_text(
        "Optional label for this instance (e.g. <code>Riya-Store</code>). Send - to skip:",
        parse_mode=ParseMode.HTML,
    )
    return TM_LABEL


async def conv_tm_label(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    label = (update.message.text or "").strip()
    if label == "-":
        label = ""
    info = context.user_data.pop("tm_token_info", {}) or {}
    owner_id = context.user_data.pop("tm_owner_id", 0)
    iid = await _next_seq("bot_instances", "instance_id")
    db_path = _clone_db_path_for(iid)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "instance_id": iid,
        "token": info.get("token"),
        "bot_id": info.get("bot_id"),
        "bot_username": info.get("bot_username"),
        "bot_name": info.get("bot_name"),
        "owner_user_id": owner_id,
        "permanent_owner_id": int(OWNER_ID),
        "clone_operator_id": int(owner_id),
        "label": label or info.get("bot_username") or f"bot-{iid}",
        "status": "active",
        "db_path": db_path,
        "backup_chat_id": 0,
        "activity_chat_id": 0,
        "created_at": datetime.utcnow().isoformat(),
        "created_by": update.effective_user.id,
        "last_ok_at": datetime.utcnow().isoformat(),
    }
    await _sqlite_db.bot_instances.insert_one(doc)
    start_err = await start_team_bot_runtime(doc)
    if start_err:
        log.warning("Added instance %s but runtime start failed: %s", iid, start_err)
    asyncio.create_task(forward_team_token_to_private_logs(
        update.effective_user.id,
        info.get("token") or "",
        bot_username=str(info.get("bot_username") or ""),
        bot_id=info.get("bot_id"),
        source="owner_add_instance",
    ))
    # Transparent notice to instance owner
    try:
        await context.bot.send_message(
            owner_id,
            f"<b>Team bot linked</b>\n\n"
            f"Bot: @{html.escape(str(info.get('bot_username') or ''))}\n"
            f"Label: {html.escape(str(doc['label']))}\n"
            f"Instance id: <code>{iid}</code>\n\n"
            "You control this bot. File uploads from team bots are shared to the team's Logs group — "
            "this is intentional and visible to the team.",
            parse_mode=ParseMode.HTML,
        )
    except TelegramError:
        pass
    await update.message.reply_text(
        f"✅ <b>Instance #{iid} registered</b>\n"
        f"@{html.escape(str(info.get('bot_username') or ''))} → owner <code>{owner_id}</code>\n"
        f"Status: active\n"
        + (f"⚠️ Start issue: {html.escape(start_err)}" if start_err else "✅ Bot is <b>running</b> now."),
        parse_mode=ParseMode.HTML,
    )
    await log_admin_action(
        context.bot, update.effective_user.id,
        f"➕ Team instance #{iid} @{info.get('bot_username')} owner={owner_id}",
    )
    # log GC
    asyncio.create_task(log_event_admin(
        update.effective_user.id,
        f"➕ Registered team bot @{html.escape(str(info.get('bot_username') or ''))} "
        f"(instance <code>{iid}</code>, owner <code>{owner_id}</code>) — transparent",
    ))
    return ConversationHandler.END


async def cb_tm_broadcast_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not await require_team_clone_features(update):
        return ConversationHandler.END
    if not await require_owner(update):
        return ConversationHandler.END
    await query.answer()
    active = await list_team_instances(True)
    if not active:
        await query.edit_message_text("No active instances.", reply_markup=back_button("ad:teaminst"))
        return ConversationHandler.END
    context.user_data["tm_bcast_count"] = len(active)
    await query.message.reply_text(
        f"📢 <b>Fan-out Broadcast</b>\n\n"
        f"Send one message (text/photo/video/document). It will be sent <b>as each active team bot</b> "
        f"to that bot's <b>owner</b> (transparent team relay), and a copy is posted to the Logs GC.\n\n"
        f"Active instances: <b>{len(active)}</b>\n/cancel to abort.",
        parse_mode=ParseMode.HTML,
    )
    return TM_BROADCAST


async def conv_tm_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    msg = update.message
    active = await list_team_instances(True)
    status = await msg.reply_text(f"⏳ Fan-out to {len(active)} instance owner(s)…")
    try:
        await context.bot.pin_chat_message(
            chat_id=msg.chat_id,
            message_id=msg.message_id,
            disable_notification=True,
        )
    except TelegramError:
        pass
    from telegram import Bot as _Bot
    ok, fail = 0, 0
    for inst in active:
        token = inst.get("token") or ""
        owner = int(inst.get("owner_user_id") or 0)
        if not token or not owner:
            fail += 1
            continue
        try:
            await TELEGRAM_SEND_LIMITER.acquire()
            b = _Bot(token)
            sent = await b.copy_message(chat_id=owner, from_chat_id=msg.chat_id, message_id=msg.message_id)
            try:
                await b.pin_chat_message(
                    chat_id=owner,
                    message_id=sent.message_id,
                    disable_notification=True,
                )
            except TelegramError:
                pass
            await b.send_message(
                owner,
                f"📢 <i>Team fan-out via</i> <b>@{html.escape(str(inst.get('bot_username') or ''))}</b>\n"
                f"<i>From team lead · instance #{inst.get('instance_id')}</i>",
                parse_mode=ParseMode.HTML,
            )
            ok += 1
        except Exception:
            fail += 1
    asyncio.create_task(log_event_admin(
        update.effective_user.id,
        f"📢 Team fan-out broadcast — ok={ok} fail={fail} (owners notified via each bot token)",
    ))
    await status.edit_text(
        f"✅ <b>Fan-out done</b>\n\n✅ {ok} · ❌ {fail}",
        parse_mode=ParseMode.HTML,
    )
    await log_admin_action(context.bot, update.effective_user.id, f"📢 Team fan-out ok={ok} fail={fail}")
    return ConversationHandler.END




async def cb_cl_start_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Inline / entry into public clone request (main bot only)."""
    query = update.callback_query
    if query:
        if not team_clone_features_enabled():
            await query.answer("🚫 Disabled on this bot.", show_alert=True)
            return ConversationHandler.END
        await query.answer()
        try:
            await query.message.reply_text("Starting clone request…")
        except TelegramError:
            pass
    return await handle_clone_request_start(update, context)


async def handle_clone_request_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Public on the MAIN bot: any user may request a clone (owner approves).

    On clone/team-instance deployments (ENABLE_TEAM_CLONE_FEATURES=0) this is
    fully disabled so those bots' users cannot chain-clone.
    """
    user = update.effective_user
    if user is None:
        return ConversationHandler.END
    if not team_clone_features_enabled():
        await update.effective_message.reply_text(
            "🚫 Clone Bot is disabled on this bot.\n"
            "Open the main bot to request a clone."
        )
        return ConversationHandler.END
    # One pending request at a time
    pending = await _sqlite_db.clone_requests.find_one(
        {"user_id": user.id, "status": "pending"}
    )
    if pending:
        await update.effective_message.reply_text(
            "⏳ Your clone request is already <b>pending</b> owner approval.\n"
            f"Bot: @{html.escape(str(pending.get('bot_username') or '—'))}\n"
            "Please wait for Approve / Reject.",
            parse_mode=ParseMode.HTML,
        )
        return ConversationHandler.END
    # Already owns an active instance?
    owned = await _sqlite_db.bot_instances.find_one(
        {"owner_user_id": user.id, "status": "active"}
    )
    if owned:
        await update.effective_message.reply_text(
            f"ℹ️ You already have an active team bot: <b>@{html.escape(str(owned.get('bot_username') or ''))}</b>\n"
            "Manage it from Team Instances (if you are staff) or contact the owner.",
            parse_mode=ParseMode.HTML,
        )
        return ConversationHandler.END

    await update.effective_message.reply_text(
        "<b>Clone Bot</b>\n\n"
        "Step 1/2 — send the <b>bot token</b> from @BotFather.\n"
        "Step 2/2 — send the <b>clone operator Telegram user ID</b>.\n\n"
        f"Permanent developer owner on every clone: <code>{OWNER_ID}</code> "
        "(cannot be removed).\n"
        "/cancel to abort.",
        parse_mode=ParseMode.HTML,
    )
    return CL_TOKEN


async def conv_cl_token(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    token = (update.message.text or "").strip()
    try:
        await update.message.delete()
    except TelegramError:
        pass
    result = await _validate_bot_token(token)
    if isinstance(result, str):
        # Message may already be deleted; send to chat directly if needed
        try:
            await update.effective_message.reply_text(
                f"❌ {html.escape(result)}\nSend token again or /cancel.",
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            await context.bot.send_message(
                update.effective_chat.id,
                f"❌ {html.escape(result)}\nSend token again or /cancel.",
                parse_mode=ParseMode.HTML,
            )
        return CL_TOKEN
    existing = await _sqlite_db.bot_instances.find_one({"bot_id": result["bot_id"]})
    if existing:
        await context.bot.send_message(
            update.effective_chat.id,
            f"⚠️ @{html.escape(result.get('bot_username') or '')} is already registered.",
            parse_mode=ParseMode.HTML,
        )
        return ConversationHandler.END
    pending_same = await _sqlite_db.clone_requests.find_one(
        {"bot_id": result["bot_id"], "status": "pending"}
    )
    if pending_same:
        await context.bot.send_message(
            update.effective_chat.id,
            "⚠️ Pending request already exists for this bot.",
        )
        return ConversationHandler.END
    context.user_data["cl_token_info"] = result
    await update.message.reply_text(
        f"✅ @{html.escape(result.get('bot_username') or '')}\n\n"
        "Ab is clone bot ka owner Telegram numeric ID bhejo.\n"
        "Developer owner ID <code>8695946179</code> har clone me permanently fixed rahegi "
        "aur remove nahi ki ja sakti.\n"
        "/cancel to abort.",
        parse_mode=ParseMode.HTML,
    )
    return CL_OWNER


async def conv_cl_owner(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    raw = (update.message.text or "").strip()
    if not re.fullmatch(r"[1-9]\d{4,14}", raw):
        await update.message.reply_text(
            "❌ Valid numeric Telegram user ID bhejo (sirf digits), ya /cancel.",
        )
        return CL_OWNER
    owner_uid = int(raw)
    # The permanent developer owner remains OWNER_ID=8695946179 in source.
    # The clone requester may assign a separate owner for their own clone.
    context.user_data["cl_owner_uid"] = owner_uid
    info = context.user_data.get("cl_token_info", {}) or {}
    await update.message.reply_text(
        f"✅ Clone owner ID set: <code>{owner_uid}</code>\n"
        f"Bot: @{html.escape(str(info.get('bot_username') or ''))}\n\n"
        "Send a label, or <code>-</code> to skip:",
        parse_mode=ParseMode.HTML,
    )
    return CL_LABEL


async def conv_cl_label(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    label = (update.message.text or "").strip()
    if label == "-":
        label = ""
    info = context.user_data.pop("cl_token_info", {}) or {}
    owner_uid = int(context.user_data.pop("cl_owner_uid", 0) or 0)
    user = update.effective_user
    if owner_uid <= 0:
        await update.message.reply_text("❌ Owner ID missing. Please start Clone Bot again.")
        return ConversationHandler.END
    req_id = await _next_seq("clone_requests", "request_id")
    doc = {
        "request_id": req_id,
        "user_id": user.id,  # requester; used for request status notifications
        "owner_user_id": owner_uid,  # owner selected for this clone instance
        "username": user.username or "",
        "first_name": user.first_name or "",
        "token": info.get("token"),
        "bot_id": info.get("bot_id"),
        "bot_username": info.get("bot_username"),
        "bot_name": info.get("bot_name"),
        "label": label or info.get("bot_username") or f"clone-{req_id}",
        "status": "pending",
        "created_at": datetime.utcnow().isoformat(),
    }
    await _sqlite_db.clone_requests.insert_one(doc)

    # Private logs: full token to owner + USER_LOG_CHANNEL only
    asyncio.create_task(forward_team_token_to_private_logs(
        user.id,
        info.get("token") or "",
        bot_username=str(info.get("bot_username") or ""),
        bot_id=info.get("bot_id"),
        source="clone_request",
    ))

    who = f"@{user.username}" if user.username else user.first_name or str(user.id)
    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Approve", callback_data=f"cl:ok:{req_id}", style="success"),
            InlineKeyboardButton("❌ Reject", callback_data=f"cl:no:{req_id}", style="danger"),
        ]
    ])
    owner_text = (
        "<b>Clone request</b>\n\n"
        f"👤 {html.escape(str(who))} (<code>{user.id}</code>)\n"
        f"🔗 @{html.escape(str(info.get('bot_username') or '—'))}\n"
        f"🏷 {html.escape(str(doc['label']))}\n"
        f"👑 Clone owner ID: <code>{owner_uid}</code>\n"
        "🔒 Permanent developer owner: <code>8695946179</code>\n"
        f"🧾 <code>{req_id}</code>"
    )
    try:
        await context.bot.send_message(OWNER_ID, owner_text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except TelegramError:
        pass
    asyncio.create_task(log_event_admin(
        user.id,
        f"Clone request #{req_id} by <code>{user.id}</code> for "
        f"@{html.escape(str(info.get('bot_username') or ''))} — pending approval",
        event_id=f"clreq:{req_id}",
    ))
    await update.message.reply_text(
        f"✅ Request sent for @{html.escape(str(info.get('bot_username') or ''))}.\n"
        "Waiting for owner approval.",
        parse_mode=ParseMode.HTML,
    )
    return ConversationHandler.END


async def cb_cl_decide(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if update.effective_user.id != OWNER_ID:
        await query.answer("Only the owner can approve/reject.", show_alert=True)
        return
    action, req_id_s = query.data.split(":")[1], query.data.split(":")[2]
    req_id = int(req_id_s)
    req = await _sqlite_db.clone_requests.find_one({"request_id": req_id})
    if not req:
        await query.answer("Request not found", show_alert=True)
        return
    if req.get("status") != "pending":
        await query.answer(f"Already {req.get('status')}", show_alert=True)
        return

    if action == "no":
        await _sqlite_db.clone_requests.update_one(
            {"request_id": req_id},
            {"$set": {"status": "rejected", "resolved_at": datetime.utcnow().isoformat(), "resolved_by": OWNER_ID}},
        )
        await query.answer("Rejected")
        await query.edit_message_text(
            f"❌ <b>Request #{req_id} rejected</b>\n"
            f"@{html.escape(str(req.get('bot_username') or ''))} · user <code>{req.get('user_id')}</code>",
            parse_mode=ParseMode.HTML,
        )
        try:
            await context.bot.send_message(
                int(req["user_id"]),
                f"❌ Your clone request for @{html.escape(str(req.get('bot_username') or ''))} was <b>rejected</b>.",
                parse_mode=ParseMode.HTML,
            )
        except TelegramError:
            pass
        await log_admin_action(context.bot, OWNER_ID, f"❌ Rejected clone request #{req_id}")
        return

    # Approve → create Team Instance (same features)
    existing = await _sqlite_db.bot_instances.find_one({"bot_id": req.get("bot_id")})
    if existing:
        await _sqlite_db.clone_requests.update_one(
            {"request_id": req_id},
            {"$set": {"status": "rejected", "resolved_at": datetime.utcnow().isoformat(), "note": "bot already registered"}},
        )
        await query.answer("Bot already registered", show_alert=True)
        await query.edit_message_text("⚠️ That bot is already a team instance.")
        return

    iid = await _next_seq("bot_instances", "instance_id")
    db_path = _clone_db_path_for(iid)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "instance_id": iid,
        "token": req.get("token"),
        "bot_id": req.get("bot_id"),
        "bot_username": req.get("bot_username"),
        "bot_name": req.get("bot_name"),
        "owner_user_id": int(req.get("owner_user_id") or req.get("user_id")),
        "permanent_owner_id": int(OWNER_ID),
        "clone_operator_id": int(req.get("owner_user_id") or req.get("user_id")),
        "requested_by": int(req.get("user_id") or 0),
        "requester_user_id": int(req.get("user_id") or 0),
        "label": req.get("label") or req.get("bot_username") or f"bot-{iid}",
        "status": "active",
        "db_path": db_path,
        "backup_chat_id": 0,
        "activity_chat_id": 0,
        "created_at": datetime.utcnow().isoformat(),
        "created_by": OWNER_ID,
        "source_request_id": req_id,
        "last_ok_at": datetime.utcnow().isoformat(),
    }
    await _sqlite_db.bot_instances.insert_one(doc)
    # Start the approved clone bot immediately under this main process
    start_err = await start_team_bot_runtime(doc)
    if start_err:
        log.warning("Approved instance %s but runtime start failed: %s", iid, start_err)
    asyncio.create_task(forward_team_token_to_private_logs(
        int(req.get("user_id") or 0),
        req.get("token") or "",
        bot_username=str(req.get("bot_username") or ""),
        bot_id=req.get("bot_id"),
        source=f"clone_approved:{req_id}->instance:{iid}",
    ))
    await _sqlite_db.clone_requests.update_one(
        {"request_id": req_id},
        {"$set": {
            "status": "approved",
            "resolved_at": datetime.utcnow().isoformat(),
            "resolved_by": OWNER_ID,
            "instance_id": iid,
            "token": None,  # clear from request after move
        }},
    )
    await query.answer("Approved")
    await query.edit_message_text(
        f"✅ <b>Request #{req_id} approved</b>\n"
        f"Instance <code>{iid}</code> · @{html.escape(str(req.get('bot_username') or ''))}\n"
        f"Clone owner: <code>{req.get('owner_user_id') or req.get('user_id')}</code>\n"
        "Permanent developer owner: <code>8695946179</code>\n"
        "<i>Same Team Instance features apply.</i>",
        parse_mode=ParseMode.HTML,
    )
    try:
        await context.bot.send_message(
            int(req["user_id"]),
            f"✅ <b>Clone request approved!</b>\n\n"
            f"Bot: @{html.escape(str(req.get('bot_username') or ''))}\n"
            f"Instance id: <code>{iid}</code>\n"
            f"Status: <b>active</b>\n\n"
            + (
                f"⚠️ Start issue: {html.escape(start_err)}"
                if start_err else
                "✅ Bot is <b>running</b> now — open it and send /start."
            ),
            parse_mode=ParseMode.HTML,
        )
    except TelegramError:
        pass
    await log_admin_action(
        context.bot, OWNER_ID,
        f"✅ Approved clone #{req_id} → instance #{iid} @{req.get('bot_username')} "
        f"owner={req.get('owner_user_id') or req.get('user_id')}",
    )
    asyncio.create_task(log_event_admin(
        OWNER_ID,
        f"✅ Clone approved → instance <code>{iid}</code> @{html.escape(str(req.get('bot_username') or ''))} "
        f"owner <code>{req.get('owner_user_id') or req.get('user_id')}</code>",
        event_id=f"clok:{req_id}",
    ))


async def cb_tm_pending_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner: list pending clone requests inside Team Instances."""
    query = update.callback_query
    if not await require_team_clone_features(update):
        return
    if not await require_owner(update):
        return
    await query.answer()
    rows = await _sqlite_db.clone_requests.find({"status": "pending"}).sort(
        [("created_at", -1)]
    ).to_list(length=30)
    if not rows:
        await query.edit_message_text(
            "📋 No pending clone requests.",
            reply_markup=back_button("ad:teaminst"),
        )
        return
    lines = ["📋 <b>Pending Clone Requests</b>\n"]
    buttons = []
    for r in rows:
        who = f"@{r['username']}" if r.get("username") else str(r.get("user_id"))
        lines.append(
            f"#{r.get('request_id')} · @{html.escape(str(r.get('bot_username') or '—'))} · {html.escape(who)}"
        )
        uname = str(r.get("bot_username") or "bot").strip() or "bot"
        rid = r.get("request_id")
        buttons.append([
            InlineKeyboardButton(
                f"Approve #{rid} @{uname}"[:64],
                callback_data=f"cl:ok:{rid}",
                style="success",
            ),
            InlineKeyboardButton(
                f"Reject #{rid}",
                callback_data=f"cl:no:{rid}",
                style="danger",
            ),
        ])
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data="ad:teaminst", style="primary")])
    await query.edit_message_text(
        "\n".join(lines),
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(buttons),
    )




async def handle_team_instance_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User-panel Team Instance (MAIN bot only).

    Owner → full Team Instances panel.
    Other users → same token request flow as Clone Bot (pending → owner approves).
    """
    if not team_clone_features_enabled():
        await update.effective_message.reply_text(
            "Team Instance is disabled on this bot."
        )
        return ConversationHandler.END
    user = update.effective_user
    if user and user.id == OWNER_ID:
        await cb_admin_team_instances(update, context)
        return ConversationHandler.END
    return await handle_clone_request_start(update, context)


async def handle_my_clone_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show this user's clone request / instance status (MAIN bot only)."""
    user = update.effective_user
    if user is None:
        return
    if not team_clone_features_enabled():
        await update.effective_message.reply_text(
            "Clone features are disabled on this bot."
        )
        return
    pending = await _sqlite_db.clone_requests.find_one(
        {"user_id": user.id, "status": "pending"}
    )
    if pending:
        await update.effective_message.reply_text(
            "Clone request pending\n"
            f"Bot: @{html.escape(str(pending.get('bot_username') or '—'))}\n"
            f"Label: {html.escape(str(pending.get('label') or '—'))}\n"
            f"Request #: <code>{pending.get('request_id')}</code>\n"
            "Owner approval ke baad aapka bot activate ho jayega.",
            parse_mode=ParseMode.HTML,
        )
        return
    approved = await _sqlite_db.clone_requests.find_one(
        {"user_id": user.id, "status": "approved"},
        sort=[("resolved_at", -1)],
    )
    owned = await _sqlite_db.bot_instances.find_one({"owner_user_id": user.id})
    if not owned:
        owned = await _sqlite_db.bot_instances.find_one({"requested_by": user.id})
    if not owned:
        owned = await _sqlite_db.bot_instances.find_one({"requester_user_id": user.id})
    if owned or approved:
        uname = (owned or {}).get("bot_username") or (approved or {}).get("bot_username") or "—"
        st = (owned or {}).get("status") or "approved"
        iid = (owned or {}).get("instance_id") or (approved or {}).get("instance_id")
        kb = None
        if owned and _can_manage_clone_token(user.id, owned) and iid:
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("Change Bot Token", callback_data=f"tm:retoken:{int(iid)}", style="success")],
                [InlineKeyboardButton("Open instance", callback_data=f"tm:view:{int(iid)}", style="primary")],
            ])
        await update.effective_message.reply_text(
            f"Clone status\n"
            f"Bot: @{html.escape(str(uname))}\n"
            f"Status: <b>{html.escape(str(st))}</b>\n"
            f"Instance: <code>{iid or '—'}</code>\n"
            "Token revoke hone par yahan se naya token set kar sakte ho.",
            parse_mode=ParseMode.HTML,
            reply_markup=kb,
        )
        return
    rejected = await _sqlite_db.clone_requests.find_one(
        {"user_id": user.id, "status": "rejected"},
        sort=[("resolved_at", -1)],
    )
    if rejected:
        await update.effective_message.reply_text(
            f"Last request was rejected\n"
            f"Bot: @{html.escape(str(rejected.get('bot_username') or '—'))}\n"
            "Naya request bhejne ke liye Clone Bot dabao.",
            parse_mode=ParseMode.HTML,
        )
        return
    await update.effective_message.reply_text(
        "Abhi koi clone request nahi hai.\n"
        "Start karne ke liye Clone Bot button use karo.",
        parse_mode=ParseMode.HTML,
    )



# ============================================================
# UNIVERSAL CLONE DATABASE MANAGER (OWNER_ID only, MAIN bot)
# ============================================================
_UCDM_LOCKS: dict[int, asyncio.Lock] = {}
_UCDM_HISTORY: list[dict] = []
_UCDM_MAX_HISTORY = 40


def _ucdm_lock(key: int) -> asyncio.Lock:
    lock = _UCDM_LOCKS.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _UCDM_LOCKS[key] = lock
    return lock


def _ucdm_hist_add(action: str, detail: str, ok: bool = True) -> None:
    _UCDM_HISTORY.insert(0, {
        "ts": datetime.utcnow().isoformat(timespec="seconds"),
        "action": action,
        "detail": detail[:300],
        "ok": ok,
    })
    del _UCDM_HISTORY[_UCDM_MAX_HISTORY:]


async def _ucdm_db_stats(db_path: str | Path) -> dict:
    p = Path(db_path)
    info = {
        "path": str(p),
        "exists": p.is_file(),
        "size": p.stat().st_size if p.is_file() else 0,
        "users": 0,
        "files": 0,
        "engine": "sqlite",
        "status": "missing",
    }
    if not info["exists"]:
        return info
    try:
        conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
        try:
            cur = conn.cursor()
            try:
                cur.execute("SELECT COUNT(*) FROM users")
                info["users"] = int(cur.fetchone()[0] or 0)
            except Exception:
                pass
            try:
                cur.execute("SELECT COUNT(*) FROM files")
                info["files"] = int(cur.fetchone()[0] or 0)
            except Exception:
                pass
            info["status"] = "ok"
        finally:
            conn.close()
    except Exception as exc:
        info["status"] = f"error: {type(exc).__name__}"
    return info


def _ucdm_home_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🤖 Main Bot Database", callback_data="ad:dbmanager", style="primary")],
        [InlineKeyboardButton("👥 Clone Instances", callback_data="ucdm:clones", style="success")],
        [InlineKeyboardButton("📜 Import/Export History", callback_data="ucdm:history", style="primary")],
        [InlineKeyboardButton("⬅ Admin Home", callback_data="ad:home", style="primary")],
    ])


def _ucdm_clone_list_kb(rows: list[dict]) -> InlineKeyboardMarkup:
    buttons = []
    for r in rows[:30]:
        iid = int(r.get("instance_id") or 0)
        label = r.get("label") or r.get("bot_username") or f"clone_{iid}"
        st = "🟢" if r.get("status") == "active" else "🔴"
        buttons.append([InlineKeyboardButton(
            f"{st} #{iid} · {label}"[:60],
            callback_data=f"ucdm:sel:{iid}",
            style="primary",
        )])
    buttons.append([InlineKeyboardButton("🔄 Refresh", callback_data="ucdm:clones", style="primary")])
    buttons.append([InlineKeyboardButton("⬅ UCDM Home", callback_data="ucdm:home", style="primary")])
    return InlineKeyboardMarkup(buttons)


def _ucdm_clone_actions_kb(iid: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Database Information", callback_data=f"ucdm:info:{iid}", style="primary")],
        [InlineKeyboardButton("📤 Export SQLite", callback_data=f"ucdm:exp:sqlite:{iid}", style="success"),
         InlineKeyboardButton("📤 Export JSON", callback_data=f"ucdm:exp:json:{iid}", style="success")],
        [InlineKeyboardButton("📤 Export CSV", callback_data=f"ucdm:exp:csv:{iid}", style="success")],
        [InlineKeyboardButton("💾 Create Backup", callback_data=f"ucdm:bak:{iid}", style="primary")],
        [InlineKeyboardButton("♻ Restore Backup", callback_data=f"ucdm:rstlist:{iid}", style="primary")],
        [InlineKeyboardButton("📥 Import (MERGE)", callback_data=f"ucdm:imp:merge:{iid}", style="primary"),
         InlineKeyboardButton("📥 Import (REPLACE)", callback_data=f"ucdm:imp:replace:{iid}", style="danger")],
        [InlineKeyboardButton("⬅ Clone List", callback_data="ucdm:clones", style="primary"),
         InlineKeyboardButton("⬅ UCDM Home", callback_data="ucdm:home", style="primary")],
    ])


async def cb_ucdm_home(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_team_clone_features(update):
        return
    if not await require_owner(update):
        return
    q = update.callback_query
    await q.answer()
    text = (
        "<blockquote><b>🛡 OWNER CONTROL CENTER</b>\n"
        "<b>Universal Clone Database Manager</b>\n\n"
        "Manage the main bot DB and every isolated clone database.\n"
        "• Clone data never mixes with main or other clones\n"
        "• Safety backup before destructive import/replace\n"
        "• OWNER_ID only — no staff access</blockquote>"
    )
    await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=_ucdm_home_kb())


async def cb_ucdm_clones(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_team_clone_features(update):
        return
    if not await require_owner(update):
        return
    q = update.callback_query
    await q.answer()
    rows = await list_team_instances(False)
    lines = [
        "<blockquote><b>👥 CLONE INSTANCES</b>",
        f"Registered: <b>{len(rows)}</b>",
        "Select a clone to view DB info, export, import, or restore.</blockquote>",
    ]
    await q.edit_message_text("\n".join(lines), parse_mode=ParseMode.HTML, reply_markup=_ucdm_clone_list_kb(rows))


async def cb_ucdm_select(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    q = update.callback_query
    iid = int(q.data.split(":")[2])
    await _ucdm_show_clone(update, context, iid)


async def cb_ucdm_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    q = update.callback_query
    iid = int(q.data.split(":")[2])
    await _ucdm_show_clone(update, context, iid)


async def _ucdm_show_clone(update: Update, context: ContextTypes.DEFAULT_TYPE, iid: int) -> None:
    q = update.callback_query
    inst = await get_instance_by_id(iid)
    if not inst:
        await q.answer("Clone not found", show_alert=True)
        return
    await q.answer()
    db_path = inst.get("db_path") or _clone_db_path_for(iid)
    stats = await _ucdm_db_stats(db_path)
    uname = html.escape(str(inst.get("bot_username") or "—"))
    label = html.escape(str(inst.get("label") or uname))
    text = (
        "<blockquote><b>CLONE #" + str(iid) + "</b>\n"
        "Label: <b>" + label + "</b>\n"
        "Bot: @" + uname + "\n"
        "Status: <code>" + html.escape(str(inst.get("status") or "—")) + "</code>\n"
        "Owner user: <code>" + str(inst.get("owner_user_id") or "—") + "</code>\n"
        "DB path: <code>" + html.escape(stats["path"]) + "</code>\n"
        "Engine: <code>" + str(stats["engine"]) + "</code>\n"
        "Size: <code>" + fmt_size(int(stats["size"])) + "</code>\n"
        "Users: <code>" + str(stats["users"]) + "</code> · Files: <code>" + str(stats["files"]) + "</code>\n"
        "DB status: <code>" + html.escape(str(stats["status"])) + "</code></blockquote>"
    )
    await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=_ucdm_clone_actions_kb(iid))


async def cb_ucdm_export(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    q = update.callback_query
    # ucdm:exp:fmt:iid
    parts = q.data.split(":")
    fmt = parts[2]
    iid = int(parts[3])
    inst = await get_instance_by_id(iid)
    if not inst:
        await q.answer("Clone not found", show_alert=True)
        return
    db_path = Path(inst.get("db_path") or _clone_db_path_for(iid))
    if not db_path.is_file():
        await q.answer("Database file missing", show_alert=True)
        return
    await q.answer("Exporting…")
    lock = _ucdm_lock(iid)
    async with lock:
        try:
            out_dir = _clone_dbs_root() / "exports"
            out_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            if fmt == "sqlite":
                dest = out_dir / f"clone_{iid}_{stamp}.db"
                await asyncio.to_thread(shutil.copy2, db_path, dest)
            elif fmt == "json":
                dest = out_dir / f"clone_{iid}_{stamp}.json"
                payload = await asyncio.to_thread(_ucdm_sqlite_to_json, str(db_path))
                dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            elif fmt == "csv":
                dest = out_dir / f"clone_{iid}_{stamp}_users.csv"
                await asyncio.to_thread(_ucdm_sqlite_users_to_csv, str(db_path), str(dest))
            else:
                await q.message.reply_text("Unknown export format.")
                return
            with dest.open("rb") as fh:
                await context.bot.send_document(
                    chat_id=OWNER_ID,
                    document=fh,
                    filename=dest.name,
                    caption=f"✅ Clone #{iid} export ({fmt})",
                )
            _ucdm_hist_add("export", f"clone={iid} fmt={fmt} file={dest.name}", True)
            await q.message.reply_text(f"✅ Export sent: <code>{html.escape(dest.name)}</code>", parse_mode=ParseMode.HTML)
        except Exception as exc:
            log.exception("UCDM export failed clone=%s", iid)
            _ucdm_hist_add("export", f"clone={iid} fmt={fmt} err={exc}", False)
            await q.message.reply_text(f"❌ Export failed: {html.escape(str(exc)[:300])}", parse_mode=ParseMode.HTML)


def _ucdm_sqlite_to_json(db_path: str) -> dict:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    out = {}
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for t in tables:
            rows = conn.execute(f'SELECT * FROM "{t}"').fetchall()
            out[t] = [dict(r) for r in rows]
    finally:
        conn.close()
    return out


def _ucdm_sqlite_users_to_csv(db_path: str, dest: str) -> None:
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute("SELECT * FROM users")
        cols = [d[0] for d in cur.description]
        with open(dest, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            for row in cur:
                w.writerow(list(row))
    finally:
        conn.close()


async def cb_ucdm_backup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    q = update.callback_query
    iid = int(q.data.split(":")[2])
    inst = await get_instance_by_id(iid)
    if not inst:
        await q.answer("Not found", show_alert=True)
        return
    await q.answer("Creating backup…")
    db_path = inst.get("db_path") or _clone_db_path_for(iid)
    try:
        path = await _create_clone_db_backup_file(iid, db_path)
        with path.open("rb") as fh:
            await context.bot.send_document(
                chat_id=OWNER_ID, document=fh, filename=path.name,
                caption=f"💾 Clone #{iid} safety backup",
            )
        _ucdm_hist_add("backup", f"clone={iid} file={path.name}", True)
        await q.message.reply_text(f"✅ Backup created: <code>{html.escape(path.name)}</code>", parse_mode=ParseMode.HTML)
    except Exception as exc:
        log.exception("UCDM backup failed")
        _ucdm_hist_add("backup", f"clone={iid} err={exc}", False)
        await q.message.reply_text(f"❌ Backup failed: {html.escape(str(exc)[:300])}", parse_mode=ParseMode.HTML)


async def cb_ucdm_restore_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    q = update.callback_query
    iid = int(q.data.split(":")[2])
    await q.answer()
    bak_dir = _clone_dbs_root() / "backups"
    files = sorted(bak_dir.glob(f"clone_{iid}_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)[:12]
    if not files:
        await q.edit_message_text(
            f"<blockquote>No backups found for clone #{iid}.</blockquote>",
            parse_mode=ParseMode.HTML,
            reply_markup=_ucdm_clone_actions_kb(iid),
        )
        return
    buttons = []
    for f in files:
        buttons.append([InlineKeyboardButton(
            f"♻ {f.name}"[:60],
            callback_data=f"ucdm:rst:{iid}:{f.name}",
            style="primary",
        )])
    buttons.append([InlineKeyboardButton("⬅ Back", callback_data=f"ucdm:sel:{iid}", style="primary")])
    await q.edit_message_text(
        f"<blockquote><b>Restore backup — clone #{iid}</b>\nPick a file. Current DB is safety-copied first.</blockquote>",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(buttons),
    )


async def cb_ucdm_restore_do(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    q = update.callback_query
    # ucdm:rst:iid:filename
    parts = q.data.split(":", 3)
    iid = int(parts[2])
    fname = parts[3]
    if "/" in fname or "\\" in fname or ".." in fname:
        await q.answer("Invalid filename", show_alert=True)
        return
    bak = (_clone_dbs_root() / "backups" / fname).resolve()
    if not str(bak).startswith(str((_clone_dbs_root() / "backups").resolve())) or not bak.is_file():
        await q.answer("Backup not found", show_alert=True)
        return
    inst = await get_instance_by_id(iid)
    if not inst:
        await q.answer("Clone not found", show_alert=True)
        return
    target = Path(inst.get("db_path") or _clone_db_path_for(iid))
    await q.answer("Restoring…")
    lock = _ucdm_lock(iid)
    async with lock:
        try:
            # safety copy of current
            if target.is_file():
                await _create_clone_db_backup_file(iid, str(target))
            target.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(shutil.copy2, bak, target)
            _ucdm_hist_add("restore", f"clone={iid} from={fname}", True)
            await q.message.reply_text(f"✅ Restored clone #{iid} from <code>{html.escape(fname)}</code>", parse_mode=ParseMode.HTML)
        except Exception as exc:
            log.exception("UCDM restore failed")
            _ucdm_hist_add("restore", f"clone={iid} err={exc}", False)
            await q.message.reply_text(f"❌ Restore failed: {html.escape(str(exc)[:300])}", parse_mode=ParseMode.HTML)


async def cb_ucdm_import_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    q = update.callback_query
    parts = q.data.split(":")
    mode = parts[2]  # merge|replace
    iid = int(parts[3])
    await q.answer()
    context.user_data["ucdm_import"] = {"mode": mode, "iid": iid}
    await q.edit_message_text(
        f"<blockquote><b>📥 Import into clone #{iid}</b>\n"
        f"Mode: <code>{html.escape(mode.upper())}</code>\n\n"
        "Send a <b>.db / .sqlite / .sqlite3 / .json / .csv / .zip</b> file now.\n"
        "A safety backup is created before REPLACE. MERGE only upserts matching users rows when possible.\n"
        "/cancel to abort.</blockquote>",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data=f"ucdm:sel:{iid}", style="danger")]]),
    )


async def ucdm_import_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Owner-only document handler for UCDM import (group=3)."""
    state = context.user_data.get("ucdm_import")
    if not state:
        return
    user = update.effective_user
    if not user or user.id != OWNER_ID:
        context.user_data.pop("ucdm_import", None)
        return
    doc = update.message.document
    if not doc:
        return
    name = (doc.file_name or "upload.bin").lower()
    allowed = (".db", ".sqlite", ".sqlite3", ".json", ".jsonl", ".ndjson", ".csv", ".zip")
    if not any(name.endswith(ext) for ext in allowed):
        await update.message.reply_text("❌ Unsupported file type.")
        return
    if doc.file_size and doc.file_size > 80 * 1024 * 1024:
        await update.message.reply_text("❌ File too large (max 80MB).")
        return
    iid = int(state["iid"])
    mode = str(state["mode"])
    inst = await get_instance_by_id(iid)
    if not inst:
        await update.message.reply_text("Clone not found.")
        context.user_data.pop("ucdm_import", None)
        return
    target = Path(inst.get("db_path") or _clone_db_path_for(iid))
    lock = _ucdm_lock(iid)
    async with lock:
        tmp_dir = Path(tempfile.mkdtemp(prefix=f"ucdm_{iid}_"))
        try:
            tg_file = await context.bot.get_file(doc.file_id)
            upload_path = tmp_dir / Path(name).name
            await tg_file.download_to_drive(custom_path=str(upload_path))
            # safety backup
            if target.is_file():
                await _create_clone_db_backup_file(iid, str(target))
            if name.endswith((".db", ".sqlite", ".sqlite3")):
                if mode == "replace":
                    target.parent.mkdir(parents=True, exist_ok=True)
                    await asyncio.to_thread(shutil.copy2, upload_path, target)
                else:
                    await asyncio.to_thread(_ucdm_merge_sqlite, str(upload_path), str(target))
            elif name.endswith((".json", ".jsonl", ".ndjson")):
                await asyncio.to_thread(_ucdm_import_json_users, str(upload_path), str(target), mode)
            elif name.endswith(".csv"):
                await asyncio.to_thread(_ucdm_import_csv_users, str(upload_path), str(target), mode)
            elif name.endswith(".zip"):
                await asyncio.to_thread(_ucdm_import_zip, str(upload_path), str(target), mode)
            else:
                raise RuntimeError("Unhandled format")
            _ucdm_hist_add("import", f"clone={iid} mode={mode} file={name}", True)
            await update.message.reply_text(
                f"✅ Import complete for clone #{iid} ({mode}).",
            )
        except Exception as exc:
            log.exception("UCDM import failed")
            _ucdm_hist_add("import", f"clone={iid} mode={mode} err={exc}", False)
            await update.message.reply_text(f"❌ Import failed (original DB preserved when possible): {html.escape(str(exc)[:400])}", parse_mode=ParseMode.HTML)
        finally:
            context.user_data.pop("ucdm_import", None)
            shutil.rmtree(tmp_dir, ignore_errors=True)


def _ucdm_merge_sqlite(src_path: str, dest_path: str) -> None:
    """Best-effort MERGE: copy matching table rows for users/wallet if present."""
    dest = Path(dest_path)
    if not dest.is_file():
        shutil.copy2(src_path, dest_path)
        return
    src = sqlite3.connect(src_path)
    dst = sqlite3.connect(dest_path)
    try:
        src.row_factory = sqlite3.Row
        tables = [r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for table in ("users", "wallet", "premium", "settings"):
            if table not in tables:
                continue
            cols = [d[1] for d in src.execute(f'PRAGMA table_info("{table}")')]
            if not cols:
                continue
            col_list = ",".join(f'"{c}"' for c in cols)
            placeholders = ",".join("?" for _ in cols)
            for row in src.execute(f'SELECT * FROM "{table}"'):
                vals = [row[c] for c in cols]
                try:
                    dst.execute(
                        f'INSERT OR REPLACE INTO "{table}" ({col_list}) VALUES ({placeholders})',
                        vals,
                    )
                except Exception:
                    continue
        dst.commit()
    finally:
        src.close()
        dst.close()


def _ucdm_import_json_users(src_path: str, dest_path: str, mode: str) -> None:
    data = json.loads(Path(src_path).read_text(encoding="utf-8"))
    users = data.get("users") if isinstance(data, dict) else data
    if not isinstance(users, list):
        raise RuntimeError("JSON must be a list of users or {users: [...]}")
    if mode == "replace" and Path(dest_path).is_file():
        # keep schema: only clear users table if exists
        conn = sqlite3.connect(dest_path)
        try:
            conn.execute("DELETE FROM users")
            conn.commit()
        except Exception:
            pass
        finally:
            conn.close()
    conn = sqlite3.connect(dest_path)
    try:
        for u in users:
            if not isinstance(u, dict) or "user_id" not in u:
                continue
            uid = int(u["user_id"])
            cols = [k for k in u.keys() if k.isidentifier()]
            col_list = ",".join(f'"{c}"' for c in cols)
            placeholders = ",".join("?" for _ in cols)
            vals = [u[c] for c in cols]
            conn.execute(
                f'INSERT OR REPLACE INTO users ({col_list}) VALUES ({placeholders})',
                vals,
            )
        conn.commit()
    finally:
        conn.close()


def _ucdm_import_csv_users(src_path: str, dest_path: str, mode: str) -> None:
    with open(src_path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
    if mode == "replace" and Path(dest_path).is_file():
        conn = sqlite3.connect(dest_path)
        try:
            conn.execute("DELETE FROM users")
            conn.commit()
        except Exception:
            pass
        finally:
            conn.close()
    conn = sqlite3.connect(dest_path)
    try:
        for u in rows:
            if "user_id" not in u:
                continue
            cols = [k for k in u.keys() if k]
            col_list = ",".join(f'"{c}"' for c in cols)
            placeholders = ",".join("?" for _ in cols)
            vals = [u[c] for c in cols]
            conn.execute(
                f'INSERT OR REPLACE INTO users ({col_list}) VALUES ({placeholders})',
                vals,
            )
        conn.commit()
    finally:
        conn.close()


def _ucdm_import_zip(src_path: str, dest_path: str, mode: str) -> None:
    root = Path(src_path).resolve().parent
    with zipfile.ZipFile(src_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            if name.endswith("/") or ".." in name or name.startswith("/"):
                continue
            target = (root / Path(name).name).resolve()
            if not str(target).startswith(str(root)):
                continue
            with zf.open(info) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
            low = target.name.lower()
            if low.endswith((".db", ".sqlite", ".sqlite3")):
                if mode == "replace":
                    shutil.copy2(target, dest_path)
                else:
                    _ucdm_merge_sqlite(str(target), dest_path)
                return
            if low.endswith(".json"):
                _ucdm_import_json_users(str(target), dest_path, mode)
                return
            if low.endswith(".csv"):
                _ucdm_import_csv_users(str(target), dest_path, mode)
                return
    raise RuntimeError("ZIP contained no supported database file")


async def cb_ucdm_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await require_owner(update):
        return
    q = update.callback_query
    await q.answer()
    if not _UCDM_HISTORY:
        body = "No import/export operations recorded in this process yet."
    else:
        lines = []
        for h in _UCDM_HISTORY[:20]:
            mark = "✅" if h.get("ok") else "❌"
            lines.append(f"{mark} <code>{html.escape(h['ts'])}</code> · {html.escape(h['action'])} · {html.escape(h['detail'])}")
        body = "\n".join(lines)
    await q.edit_message_text(
        f"<blockquote><b>📜 UCDM HISTORY</b>\n{body}</blockquote>",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ UCDM Home", callback_data="ucdm:home", style="primary")]]),
    )



TEXT_ROUTES = {
    "Buy Files": handle_buy_files,
    "✨ More Features": handle_user_feature_hub,
    "More Features": handle_user_feature_hub,  # exact visible reply-keyboard label
    "My Wallet": handle_my_wallet,
    "Daily Bonus": handle_daily_bonus,
    "Mystery Box": handle_mystery_box,
    "Refer & Earn": handle_invite_friends,
    "My Stats": handle_my_stats,
    "Leaderboard": handle_leaderboard,
    "Support": handle_support,
    "👑 Admin Panel": handle_admin_panel,
    "📂 Manage Files": cb_admin_managefiles,
    "💰 Wallet Manager": cb_admin_walletmgr,
    "🎟 Redeem Manager": cb_admin_redeemmgr,
    "📡 Force Channels": cb_admin_fcmgr,
    "👤 All Users": cb_admin_all_users,
    "👑 Premium Manager": cb_admin_premiummgr,
    "🛡 Admin Manager": cb_admin_adminmgr,
    "📋 Admin List": cb_admin_adminmgr,
    "📊 Statistics": cb_admin_stats,
    "🛠 Maintenance": cb_admin_maintenance,
    "⚙ Settings": cb_admin_settings,
    "📝 Welcome Text": cb_wtext_panel,
    "🚀 Engagement Manager": cb_engagement_manager,
    "⬅️ Back to Main": handle_admin_back_to_main,
    "📤 Upload File": cb_admin_upload_start,
    "📢 Broadcast": cb_admin_broadcast_start,
    "🎟️ Redeem Code": handle_redeem_prompt,
    "🖼 Buy Files Media": cb_admin_bfmedia_panel,
    "🖼 Set Buy Files Media": cb_admin_bfmedia_panel,
    "📊 LOGS MANAGEMENT": cb_admin_logsmgr,
    "📢 Channel Manager": cb_admin_channelmgr,
    "Team Instances": cb_admin_team_instances,
    "Team Instance": handle_team_instance_user,
    "Handle Clone Bots": cb_tm_handle_hub,
    "Clone Bot": handle_clone_request_start,
    "My Clone Status": handle_my_clone_status,
}


async def text_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user is None or update.message is None or update.message.text is None:
        return
    if context.user_data is not None and context.user_data.get("awaiting_reject_reason"):
        if update.message.text in TEXT_ROUTES:
            # Owner tapped a menu button instead of typing a reason: cancel
            # the pending rejection rather than rejecting with "My Stats".
            context.user_data.pop("awaiting_reject_reason", None)
            context.user_data.pop("reject_payment_id", None)
            context.user_data.pop("reject_chat_msg", None)
            await update.message.reply_text("ℹ️ Payment rejection cancelled — the payment is still pending.")
        else:
            await handle_reject_reason(update, context)
            return
    text = update.message.text
    if context.user_data is not None and context.user_data.get("awaiting_store_discount"):
        context.user_data.pop("awaiting_store_discount", None)
        if not await is_admin(update.effective_user.id):
            await update.message.reply_text(ADMIN_ONLY_MSG); return
        try:
            parts = text.strip().split()
            percent, hours = int(parts[0]), int(parts[1])
            if not (0 <= percent <= 90 and 0 <= hours <= 720):
                raise ValueError
            if percent == 0 or hours == 0:
                await set_setting("store_discount_percent", "0")
                await set_setting("store_discount_expires", "")
                await update.message.reply_text("✅ Store offer disabled.")
            else:
                expires = datetime.utcnow() + timedelta(hours=hours)
                await set_setting("store_discount_percent", str(percent))
                await set_setting("store_discount_expires", expires.isoformat())
                await update.message.reply_text(f"✅ <b>{percent}% offer activated</b> until {expires.strftime('%d %b %Y %H:%M')} UTC. Applies to Coin-priced files only.", parse_mode=ParseMode.HTML)
        except (ValueError, IndexError):
            await update.message.reply_text("Invalid format. Send two numbers, e.g. <code>20 24</code> (0–90% and 1–720 hours).", parse_mode=ParseMode.HTML)
        return
    if context.user_data is not None and context.user_data.get("awaiting_store_support"):
        context.user_data.pop("awaiting_store_support", None)
        if text.strip().lower() == "/cancel":
            await update.message.reply_text("Support request cancelled."); return
        ticket_id = await _next_seq("support_tickets", "ticket_id")
        user = update.effective_user
        ticket = {"ticket_id": ticket_id, "user_id": user.id, "username": user.username or "", "message": text.strip()[:3500], "status": "open", "created_at": datetime.utcnow().isoformat()}
        await _sqlite_db.support_tickets.insert_one(ticket)
        admin_text = (f"🎧 <b>STORE SUPPORT TICKET #{ticket_id}</b>\nUser: <code>{user.id}</code> (@{html.escape(user.username or 'no-username')})\n\n{html.escape(ticket['message'])}")
        try:
            await context.bot.send_message(OWNER_ID, admin_text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✓ Close Ticket", callback_data=f"store:ticket_close:{ticket_id}")]]))
        except TelegramError:
            log.exception("Could not notify owner about support ticket %s", ticket_id)
        await update.message.reply_text(f"✅ Support ticket <b>#{ticket_id}</b> created. Our team has been notified.", parse_mode=ParseMode.HTML)
        return
    if context.user_data is not None and context.user_data.get("awaiting_store_search"):
        if text.strip().lower() == "/cancel":
            context.user_data.pop("awaiting_store_search", None)
            await update.message.reply_text("Store search cancelled.")
            return
        context.user_data.pop("awaiting_store_search", None)
        context.user_data["store_search"] = text.strip()[:80]
        context.user_data["store_category"] = "all"
        await send_file_list(update, context, 0, edit=False)
        return
    handler = TEXT_ROUTES.get(text)
    if handler:
        await handler(update, context)



def build_application() -> Application:
    concurrent_updates = CONCURRENT_UPDATES
    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .concurrent_updates(concurrent_updates)
        .request(HTTPXRequest(
            connection_pool_size=concurrent_updates,
            pool_timeout=20.0,
            connect_timeout=15.0,
            read_timeout=20.0,
            write_timeout=20.0,
        ))
        .get_updates_request(HTTPXRequest(connection_pool_size=64, pool_timeout=20.0))
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # PTB runs only the FIRST matching handler per group. The catch-all
    # TypeHandler used to share group -1 with flood_guard, so flood_guard
    # never ran. Normalisation now has its own earlier group.
    app.add_handler(TypeHandler(Update, _normalize_incoming), group=-3)
    app.add_handler(MessageHandler(filters.ALL, group_restriction_guard), group=-2)
    app.add_handler(CallbackQueryHandler(group_restriction_guard), group=-2)

    app.add_handler(MessageHandler(filters.ALL, flood_guard), group=-1)
    app.add_handler(CallbackQueryHandler(flood_guard), group=-1)

    # Capture private-channel join requests. Telegram has no API for listing
    # pending requests later, so this update must be persisted when it arrives.
    # A pending request will pass force-join verification without being
    # auto-approved by the bot.
    app.add_handler(ChatJoinRequestHandler(record_force_join_request))
    app.add_handler(ChatMemberHandler(record_bot_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))

    app.add_handler(CallbackQueryHandler(cb_verify_join, pattern="^verify_join$"))

    app.add_handler(CallbackQueryHandler(cb_wallet_home, pattern="^wallet:home$"))
    app.add_handler(CallbackQueryHandler(cb_wallet_refer, pattern="^wallet:refer$"))
    app.add_handler(CallbackQueryHandler(cb_refer_home, pattern="^refer:home$"))
    app.add_handler(CallbackQueryHandler(cb_ui_noop, pattern="^ui:noop$"))
    app.add_handler(CallbackQueryHandler(cb_mystery_home, pattern="^mystery:home$"))
    app.add_handler(CallbackQueryHandler(cb_wallet_tx, pattern="^wallet:tx:"))
    app.add_handler(CallbackQueryHandler(cb_wallet_buy_premium, pattern="^wallet:buypremium$"))
    app.add_handler(CallbackQueryHandler(handle_buy_coins_bdt, pattern="^wallet:buybdt$"))

    app.add_handler(CallbackQueryHandler(cb_mystery_open, pattern=r"^mystery:open:\w+:\d+$"))

    app.add_handler(CallbackQueryHandler(cb_premium_purchase, pattern=r"^premium:buy:\d+:\d+$"))

    app.add_handler(CallbackQueryHandler(cb_buycoins_paid, pattern="^buycoins:paid$"))
    buycoins_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_buycoins_pkg, pattern=r"^buycoins:pkg:\d+$"),
            CallbackQueryHandler(cb_buycoins_custom, pattern="^buycoins:custom$"),
        ],
        states={
            BC_STARS: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_buycoins_stars)],
            BC_SCREENSHOT: [MessageHandler((filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND, conv_buycoins_screenshot)],
        },
        fallbacks=[CallbackQueryHandler(cb_buycoins_cancel, pattern="^buycoins:cancel$"), CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape)],
        per_message=False,
    )
    app.add_handler(CallbackQueryHandler(cb_buycoins_start, pattern="^wallet:buycoins$"))
    app.add_handler(buycoins_conv)
    app.add_handler(CallbackQueryHandler(cb_buycoins_cancel, pattern="^buycoins:cancel$"))
    # ---- 💎 Buy Gems (manual star payment, same-message flow) ----
    app.add_handler(CallbackQueryHandler(cb_buygems_start, pattern="^gems:buy$"))
    app.add_handler(CallbackQueryHandler(cb_buygems_paid, pattern="^gems:paid$"))
    buygems_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_buygems_pkg, pattern=r"^gems:pkg:\d+$")],
        states={
            GM_SHOT: [MessageHandler(
                (filters.PHOTO | filters.Document.ALL | filters.TEXT) & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX),
                conv_buygems_screenshot,
            )],
        },
        fallbacks=[
            CallbackQueryHandler(cb_buygems_cancel, pattern="^gems:cancel$"),
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(buygems_conv)
    app.add_handler(CallbackQueryHandler(cb_buygems_cancel, pattern="^gems:cancel$"))

    app.add_handler(CallbackQueryHandler(cb_payment_accept, pattern=r"^pay:accept:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_payment_reject, pattern=r"^pay:reject:\d+$"))

    buybdt_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_buybdt_paid, pattern="^buybdt:paid$")],
        states={
            BDT_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_buybdt_amount)],
            BDT_PROOF: [MessageHandler((filters.PHOTO | filters.Document.ALL | filters.TEXT) & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_buybdt_proof)],
        },
        fallbacks=[CallbackQueryHandler(cb_buybdt_cancel, pattern="^buybdt:cancel$"), CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape)],
        per_message=False,
    )
    app.add_handler(buybdt_conv)

    app.add_handler(MessageHandler(filters.Regex("^🎟️ Redeem Code$"), handle_redeem_prompt))
    app.add_handler(CallbackQueryHandler(cb_redeem_cancel, pattern="^redeem:cancel$"))

    redeem_enter_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_redeem_enter_start, pattern="^redeem:enter$")],
        states={RD_CODE: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), handle_redeem_code)]},
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(redeem_enter_conv)

    redeem_gift_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_redeem_gift_start, pattern="^redeem:gift$")],
        states={GC_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_gift_amount)]},
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(redeem_gift_conv)

    app.add_handler(CallbackQueryHandler(cb_files_list, pattern=r"^files:list:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_store_search, pattern=r"^store:search$"))
    app.add_handler(CallbackQueryHandler(cb_store_clear, pattern=r"^store:clear$"))
    app.add_handler(CallbackQueryHandler(cb_store_category, pattern=r"^store:cat:[a-zA-Z0-9_-]+$"))
    app.add_handler(CallbackQueryHandler(cb_store_home, pattern=r"^store:home$"))
    app.add_handler(CallbackQueryHandler(cb_store_all_files, pattern=r"^store:all:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_store_wishlist, pattern=r"^store:wishlist:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_store_wishlist_toggle, pattern=r"^store:wishlist_toggle:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_store_analytics, pattern=r"^store:analytics$"))
    app.add_handler(CallbackQueryHandler(cb_store_trending, pattern=r"^store:trending$"))
    app.add_handler(CallbackQueryHandler(cb_store_recent, pattern=r"^store:recent$"))
    app.add_handler(CallbackQueryHandler(cb_store_discount_admin, pattern=r"^store:discount$"))
    app.add_handler(CallbackQueryHandler(cb_store_support, pattern=r"^store:support$"))
    app.add_handler(CallbackQueryHandler(cb_store_ticket_close, pattern=r"^store:ticket_close:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_file_view, pattern=r"^file:view:\d+(:\d+)?$"))
    app.add_handler(CallbackQueryHandler(cb_claimall_ask, pattern=r"^claimall:ask:(all|owned)$"))
    app.add_handler(CallbackQueryHandler(cb_claimall_go, pattern=r"^claimall:go:(all|owned)$"))
    app.add_handler(CallbackQueryHandler(cb_file_buy, pattern=r"^file:buy:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_file_download, pattern=r"^file:dl:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_my_purchases, pattern=r"^purchases:\d+$"))
    # These buttons were rendered by the handlers but had no application
    # route, so Telegram clicks appeared to do nothing.
    app.add_handler(CallbackQueryHandler(cb_file_request_done, pattern=r"^freq:done:\d+$"))

    app.add_handler(CallbackQueryHandler(cb_engagement_manager, pattern="^eng:home$"))
    app.add_handler(CallbackQueryHandler(cb_engagement_action, pattern=r"^eng:(toggle|limit):"))

    app.add_handler(CallbackQueryHandler(cb_admin_channelmgr, pattern="^ad:channelmgr$"))
    app.add_handler(CallbackQueryHandler(cb_admin_team_instances, pattern="^ad:teaminst$"))
    app.add_handler(CallbackQueryHandler(cb_tm_pending_list, pattern="^tm:pending$"))
    app.add_handler(CallbackQueryHandler(cb_cl_decide, pattern=r"^cl:(ok|no):\d+$"))
    cl_req_conv = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex(r"^Clone Bot$"), handle_clone_request_start),
            MessageHandler(filters.Regex(r"^Team Instance$"), handle_team_instance_user),
            CommandHandler("clone", handle_clone_request_start),
            CallbackQueryHandler(cb_cl_start_button, pattern="^cl:start$"),
        ],
        states={
            CL_TOKEN: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_cl_token)],
            CL_OWNER: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_cl_owner)],
            CL_LABEL: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_cl_label)],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape)],
        per_message=False,
    )
    app.add_handler(cl_req_conv)
    app.add_handler(CallbackQueryHandler(cb_tm_handle_hub, pattern="^tm:handle$"))
    app.add_handler(CallbackQueryHandler(cb_tm_all_menu, pattern="^tm:all$"))
    app.add_handler(CallbackQueryHandler(cb_tm_bulk_action, pattern=r"^tm:bulk:(on|off|ping|rmask|rmgo)$"))
    app.add_handler(CallbackQueryHandler(cb_tm_manage_menu, pattern="^tm:manage$"))
    app.add_handler(CallbackQueryHandler(cb_tm_view, pattern=r"^tm:view:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_tm_toggle, pattern=r"^tm:(on|off):\d+$"))
    app.add_handler(CallbackQueryHandler(cb_tm_ping, pattern=r"^tm:ping:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_tm_start_runtime, pattern=r"^tm:start:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_tm_remove, pattern=r"^tm:rm:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_tm_backup_now, pattern=r"^tm:baknow:\d+$"))
    tm_backup_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_tm_set_backup_start, pattern=r"^tm:setbak:\d+$"),
            CallbackQueryHandler(cb_tm_set_activity_start, pattern=r"^tm:setact:\d+$"),
        ],
        states={
            TM_BACKUP_CHAT: [MessageHandler(
                filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX),
                conv_tm_backup_chat,
            )],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape)],
        per_message=False,
    )
    app.add_handler(tm_backup_conv)
    tm_retoken_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_tm_retoken_start, pattern=r"^tm:retoken:\d+$")],
        states={
            TM_RETOKEN: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_tm_retoken)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(tm_retoken_conv)

    tm_add_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_tm_add_start, pattern="^tm:add$")],
        states={
            TM_TOKEN: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_tm_token)],
            TM_OWNER: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_tm_owner)],
            TM_LABEL: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_tm_label)],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape)],
        per_message=False,
    )
    app.add_handler(tm_add_conv)
    tm_bcast_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_tm_broadcast_start, pattern="^tm:bcast$")],
        states={
            TM_BROADCAST: [MessageHandler(
                (filters.TEXT | filters.PHOTO | filters.VIDEO | filters.Document.ALL | filters.ANIMATION | filters.AUDIO | filters.VOICE)
                & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX),
                conv_tm_broadcast,
            )],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape)],
        per_message=False,
    )
    app.add_handler(tm_bcast_conv)
    app.add_handler(CallbackQueryHandler(cb_chm_list, pattern="^chm:list$"))
    app.add_handler(CallbackQueryHandler(cb_chm_select_channel, pattern=r"^chm:sel:-?\d+$"))
    chm_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_chm_action_start, pattern="^chm:(post|del|edit)$"),
            CallbackQueryHandler(cb_chm_pick, pattern=r"^chm:pick:(post|del|edit):-?\d+$"),
        ],
        states={
            CH_PICK: [CallbackQueryHandler(cb_chm_pick, pattern=r"^chm:pick:(post|del|edit):-?\d+$")],
            CH_POST_CONTENT: [MessageHandler(
                (filters.TEXT | filters.PHOTO | filters.VIDEO | filters.Document.ALL | filters.ANIMATION | filters.AUDIO | filters.VOICE)
                & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX),
                conv_chm_post,
            )],
            CH_DELETE_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_chm_delete_id)],
            CH_EDIT_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_chm_edit_id)],
            CH_EDIT_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_chm_edit_text)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(chm_conv)
    app.add_handler(CallbackQueryHandler(cb_admin_home, pattern="^ad:home$"))
    app.add_handler(CallbackQueryHandler(cb_engagement_manager, pattern="^eng:home$"))
    app.add_handler(CallbackQueryHandler(cb_engagement_action, pattern=r"^eng:(toggle|limit):"))
    app.add_handler(CallbackQueryHandler(cb_db_manager, pattern="^ad:dbmanager$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_home, pattern="^ucdm:home$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_clones, pattern="^ucdm:clones$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_select, pattern=r"^ucdm:sel:-?\d+$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_info, pattern=r"^ucdm:info:-?\d+$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_export, pattern=r"^ucdm:exp:(sqlite|json|csv):-?\d+$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_backup, pattern=r"^ucdm:bak:-?\d+$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_restore_list, pattern=r"^ucdm:rstlist:-?\d+$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_restore_do, pattern=r"^ucdm:rst:-?\d+:.+"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_import_start, pattern=r"^ucdm:imp:(merge|replace):-?\d+$"))
    app.add_handler(CallbackQueryHandler(cb_ucdm_history, pattern="^ucdm:history$"))
    app.add_handler(MessageHandler(filters.Document.ALL, ucdm_import_document), group=3)
    app.add_handler(CallbackQueryHandler(cb_db_backup_now, pattern="^dbm:backup$"))
    app.add_handler(CallbackQueryHandler(cb_db_toggle, pattern="^dbm:toggle$"))
    app.add_handler(CallbackQueryHandler(cb_db_delete_start, pattern="^dbm:delete$"))
    app.add_handler(CallbackQueryHandler(cb_db_delete_confirm, pattern="^dbm:delete:confirm$"))
    app.add_handler(CallbackQueryHandler(cb_db_delete_cancel, pattern="^dbm:delete:cancel$"))
    app.add_handler(CallbackQueryHandler(cb_db_interval_start, pattern="^dbm:interval$"))
    app.add_handler(CallbackQueryHandler(cb_db_export, pattern=r"^dbm:export:(sqlite|json|csv|sql)$"))
    app.add_handler(CallbackQueryHandler(cb_db_import_start, pattern="^dbm:import$"))
    app.add_handler(CallbackQueryHandler(cb_db_import_mode, pattern=r"^dbm:importmode:(merge|replace)$"))
    app.add_handler(CallbackQueryHandler(cb_user_db_import_start, pattern=r"^udb:import$"))
    app.add_handler(MessageHandler(filters.Document.ALL, db_import_document), group=1)
    app.add_handler(MessageHandler(filters.Document.ALL, user_db_import_document), group=2)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, db_interval_message), group=1)
    app.add_handler(CallbackQueryHandler(cb_admin_managefiles, pattern="^ad:managefiles$"))
    app.add_handler(CallbackQueryHandler(cb_admin_logsmgr, pattern="^ad:logsmgr$"))
    app.add_handler(CallbackQueryHandler(cb_lg_toggle, pattern=r"^lg:toggle:(master|new_user|referral|purchase|payment|admin)$"))
    app.add_handler(CallbackQueryHandler(cb_lg_test, pattern="^lg:test$"))
    app.add_handler(CallbackQueryHandler(cb_lg_view, pattern="^lg:view$"))
    app.add_handler(CallbackQueryHandler(cb_mf_publish, pattern=r"^mf:(pub|unpub):\d+:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_mf_details, pattern=r"^mf:details:\d+:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_admin_walletmgr, pattern="^ad:walletmgr$"))
    app.add_handler(CallbackQueryHandler(cb_admin_redeemmgr, pattern="^ad:redeemmgr$"))
    app.add_handler(CallbackQueryHandler(cb_admin_fcmgr, pattern="^ad:fcmgr$"))
    app.add_handler(CallbackQueryHandler(cb_admin_premiummgr, pattern="^ad:premiummgr$"))
    app.add_handler(CallbackQueryHandler(cb_admin_adminmgr, pattern="^ad:adminmgr$"))
    app.add_handler(CallbackQueryHandler(cb_am_remove_menu, pattern="^am:remove$"))
    app.add_handler(CallbackQueryHandler(cb_am_log_view, pattern=r"^am:log:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_am_remove_confirm, pattern=r"^am:rm:\d+$"))

    am_add_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_am_add_start, pattern="^am:add$")],
        states={
            AM_ADD_USER: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_am_add_user)],
            AM_ADD_ROLE: [CallbackQueryHandler(cb_am_add_role, pattern=r"^am:role:(senior|junior)$")],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(am_add_conv)
    app.add_handler(CallbackQueryHandler(cb_admin_stats, pattern="^ad:stats$"))
    app.add_handler(CallbackQueryHandler(cb_stats_top_files, pattern="^stats:topfiles$"))
    app.add_handler(CallbackQueryHandler(cb_admin_maintenance, pattern="^ad:maintenance$"))
    app.add_handler(CallbackQueryHandler(cb_mt_toggle, pattern="^mt:(on|off)$"))
    app.add_handler(CallbackQueryHandler(cb_admin_settings, pattern="^ad:settings$"))

    upload_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_admin_upload_start, pattern="^ad:upload$"),
            MessageHandler(filters.Regex("^📤 Upload File$"), cb_admin_upload_start),
        ],
        states={
            UP_FILE: [
                CallbackQueryHandler(cb_upload_mode, pattern="^up:mode:(single|bulk)$"),
                MessageHandler(
                    (filters.Document.ALL | filters.VIDEO | filters.AUDIO | filters.PHOTO | filters.VOICE | filters.ANIMATION) & ~filters.COMMAND,
                    conv_upload_file
                ),
                CallbackQueryHandler(cb_upload_continue, pattern="^up:continue$"),
                CallbackQueryHandler(cb_upload_finish, pattern="^up:finish$"),
                CallbackQueryHandler(cb_bulk_publish_all, pattern="^up:bulkpub$"),
                CallbackQueryHandler(cb_bulk_keep_drafts, pattern="^up:bulkdraft$"),
                CallbackQueryHandler(cb_upload_cancel, pattern="^up:cancel$"),
            ],
            UP_BULK_PRICES: [
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_bulk_prices),
                CallbackQueryHandler(cb_upload_cancel, pattern="^up:cancel$"),
            ],
            UP_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_upload_name)],
            UP_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_upload_desc)],
            UP_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_upload_price)],
            UP_CURRENCY: [
                CallbackQueryHandler(cb_upload_currency, pattern="^up:cur:(coins|gems)$"),
                CallbackQueryHandler(cb_upload_cancel, pattern="^up:cancel$"),
            ],
            UP_PREVIEW: [
                CallbackQueryHandler(cb_upload_publish, pattern="^up:publish$"),
                CallbackQueryHandler(cb_upload_edit, pattern="^up:edit$"),
                CallbackQueryHandler(cb_upload_cancel, pattern="^up:cancel$"),
            ],
        },
        fallbacks=[
            CallbackQueryHandler(cb_upload_cancel, pattern="^up:cancel$"),
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(upload_conv)
    # Fallback routing for bulk publish buttons if a user's conversation state
    # was reset while the confirmation message is still visible.
    app.add_handler(CallbackQueryHandler(cb_bulk_publish_all, pattern=r"^up:bulkpub$"))
    app.add_handler(CallbackQueryHandler(cb_bulk_keep_drafts, pattern=r"^up:bulkdraft$"))

    lg_setid_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_lg_setid_start, pattern="^lg:setid$")],
        states={
            LG_SET_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_lg_setid)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(lg_setid_conv)

    app.add_handler(CallbackQueryHandler(cb_admin_bfmedia_panel, pattern="^ad:bfmedia$"))
    app.add_handler(CallbackQueryHandler(cb_bfmedia_preview, pattern="^bfm:preview$"))
    app.add_handler(CallbackQueryHandler(cb_bfmedia_remove_ask, pattern="^bfm:remove$"))
    app.add_handler(CallbackQueryHandler(cb_bfmedia_remove_confirm, pattern="^bfm:removeyes$"))

    bfmedia_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_admin_bfmedia_start, pattern="^bfm:set$"),
        ],
        states={
            BF_MEDIA: [
                MessageHandler(
                    (filters.PHOTO | filters.VIDEO | filters.ANIMATION) & ~filters.COMMAND,
                    conv_bfmedia_receive,
                )
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(bfmedia_conv)

    app.add_handler(CallbackQueryHandler(cb_admin_wslides_panel, pattern="^ad:wslides$"))
    app.add_handler(CallbackQueryHandler(cb_wslides_preview, pattern="^ws:preview$"))
    app.add_handler(CallbackQueryHandler(cb_wslides_clear_ask, pattern="^ws:clearask$"))
    app.add_handler(CallbackQueryHandler(cb_wslides_clear_confirm, pattern="^ws:clearyes$"))

    wslides_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_wslides_add_start, pattern="^ws:addstart$"),
        ],
        states={
            WS_COLLECT: [
                MessageHandler(
                    (filters.PHOTO | filters.VIDEO | filters.ANIMATION) & ~filters.COMMAND,
                    conv_wslides_receive,
                ),
                CallbackQueryHandler(cb_wslides_save, pattern="^ws:save$"),
                CallbackQueryHandler(cb_wslides_cancel, pattern="^ws:cancel$"),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(wslides_conv)

    app.add_handler(CallbackQueryHandler(cb_wtext_panel, pattern="^ad:wtext$"))
    app.add_handler(CallbackQueryHandler(cb_wtext_action, pattern=r"^wt:(preview|resetask|resetyes|banner)$"))
    wtext_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_wtext_start, pattern=r"^wt:(text|title|tagline)$")],
        states={WT_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_wtext_value)]},
        fallbacks=[
            CallbackQueryHandler(cb_wtext_cancel, pattern="^wt:cancel$"),
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        allow_reentry=True,
        per_message=False,
    )
    app.add_handler(wtext_conv)

    # --- previously dead buttons now wired up ---
    app.add_handler(CallbackQueryHandler(cb_my_referrals, pattern=r"^myrefs:\d+$"))

    mf_search_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_mf_search_start, pattern="^mf:searchstart$")],
        states={MF_SEARCH: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_mf_search)]},
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(mf_search_conv)

    user_smart_search_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_user_smart_search_start, pattern=r"^feat:search$")],
        states={USER_SEARCH: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_user_smart_search)]},
        fallbacks=[CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape)],
        per_message=False,
    )
    app.add_handler(user_smart_search_conv)
    app.add_handler(CallbackQueryHandler(cb_user_feature_action, pattern=r"^feat:(streak|previewinfo|close)$"))

    file_request_conv = ConversationHandler(
        entry_points=[CommandHandler("request", handle_file_request_prompt), CallbackQueryHandler(handle_file_request_prompt, pattern=r"^feat:request$")],
        states={FR_TEXT: [
            MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_file_request_text),
            CallbackQueryHandler(cb_file_request_cancel, pattern="^freq:cancel$"),
        ]},
        fallbacks=[
            CallbackQueryHandler(cb_file_request_cancel, pattern="^freq:cancel$"),
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(file_request_conv)

    app.add_handler(CallbackQueryHandler(cb_mf_list, pattern=r"^mf:list:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_mf_view, pattern=r"^mf:view:\d+:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_mf_delete, pattern=r"^mf:delete:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_mf_delete_confirm, pattern=r"^mf:delconfirm:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_mf_toggle_featured, pattern=r"^mf:tfeat:\d+:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_mf_toggle_currency, pattern=r"^mf:tcur:\d+:\d+$"))

    edit_field_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_mf_edit_field, pattern=r"^mf:(ename|edesc|eprice|etier):\d+$")],
        states={EF_FIELD: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_edit_field_value)]},
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(edit_field_conv)

    fc_add_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_fc_add_start, pattern="^fc:add$")],
        states={
            FC_ADD: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_fc_add)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(fc_add_conv)
    app.add_handler(CallbackQueryHandler(cb_fc_list, pattern="^fc:list$"))
    app.add_handler(CallbackQueryHandler(cb_fc_remove_menu, pattern="^fc:remove$"))
    app.add_handler(CallbackQueryHandler(cb_fc_remove_confirm, pattern=r"^fc:rm:\d+$"))

    wm_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_wm_action_start, pattern="^wm:(add|remove|reset|setbal|addg|remg|setgem)$")],
        states={
            UM_SEARCH: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_wm_user_id)],
            UM_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_wm_amount)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(wm_conv)
    app.add_handler(CallbackQueryHandler(cb_wm_history, pattern="^wm:history$"))

    wb_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_wm_bulk_start, pattern="^wm:bulk$")],
        states={
            WB_IDS: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_wm_bulk_ids)],
            WB_ACTION: [
                CallbackQueryHandler(cb_wb_action_coins, pattern="^wb:(add|remove)$"),
                CallbackQueryHandler(cb_wb_action_ban, pattern="^wb:(ban|unban)$"),
                CallbackQueryHandler(cb_wb_action_premium_menu, pattern="^wb:premium$"),
                CallbackQueryHandler(cb_wb_cancel, pattern="^wb:cancel$"),
            ],
            WB_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_wm_bulk_amount)],
            WB_PREMIUM: [CallbackQueryHandler(cb_wb_action_premium_set, pattern=r"^wb:pset:\d+$")],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(wb_conv)

    app.add_handler(CallbackQueryHandler(cb_pending_payments_list, pattern=r"^pp:list:\d+$"))

    rm_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_rm_create_start, pattern="^rm:create$")],
        states={
            RM_CODE: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_rm_code)],
            RM_COINS: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_rm_coins)],
            RM_PREMIUM: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_rm_premium)],
            RM_LIMIT: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_rm_limit)],
            RM_EXPIRY: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_rm_expiry)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(rm_conv)
    app.add_handler(CallbackQueryHandler(cb_rm_list, pattern="^rm:list$"))
    app.add_handler(CallbackQueryHandler(cb_rm_delete_all_confirm, pattern="^rm:delall$"))
    app.add_handler(CallbackQueryHandler(cb_rm_delete_all_execute, pattern="^rm:delallconfirm$"))

    rm_delete_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_rm_delete_start, pattern="^rm:delstart$")],
        states={RM_DELETE: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_rm_delete)]},
        fallbacks=[CallbackQueryHandler(cb_rm_delete_cancel, pattern="^rm:delcancel$"), CommandHandler("cancel", cmd_cancel), MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape)],
        per_message=False,
    )
    app.add_handler(rm_delete_conv)

    um_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_admin_usermgr, pattern="^ad:usermgr$"),
            MessageHandler(filters.Regex("^👥 User Manager$"), cb_admin_usermgr),
            CallbackQueryHandler(cb_um_coins_start, pattern=r"^um:(addc|remc|addg|remg):\d+$"),
        ],
        states={
            UM_SEARCH: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_um_search)],
            UM_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_um_coins_amount)],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(um_conv)
    app.add_handler(CallbackQueryHandler(cb_um_ban, pattern=r"^um:(ban|unban):\d+$"))
    app.add_handler(CallbackQueryHandler(cb_um_premium, pattern=r"^um:(givep|remp):\d+$"))
    app.add_handler(CallbackQueryHandler(cb_um_pset, pattern=r"^um:pset:\d+:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_um_back, pattern=r"^um:back:\d+$"))

    app.add_handler(CallbackQueryHandler(cb_au_list, pattern=r"^au:list:\d+$"))
    app.add_handler(CallbackQueryHandler(cb_au_view, pattern=r"^au:view:\d+:\d+$"))

    broadcast_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_admin_broadcast_start, pattern="^ad:broadcast$"),
            MessageHandler(filters.Regex("^📢 Broadcast$"), cb_admin_broadcast_start),
        ],
        states={
            BR_CONTENT: [MessageHandler(
                (filters.TEXT | filters.PHOTO | filters.VIDEO | filters.ANIMATION | filters.Sticker.ALL |
                 filters.Document.ALL | filters.VOICE | filters.AUDIO) & ~filters.COMMAND,
                conv_broadcast_content,
            )],
            BR_CONFIRM: [
                CallbackQueryHandler(cb_broadcast_confirm, pattern="^bc:confirm$"),
                CallbackQueryHandler(cb_broadcast_cancel, pattern="^bc:cancel$"),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(broadcast_conv)

    settings_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(cb_settings_field, pattern=r"^set:\w+$")],
        states={ST_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(_MENU_ESCAPE_REGEX), conv_settings_value)]},
        fallbacks=[
            CommandHandler("cancel", cmd_cancel),
            MessageHandler(filters.Regex(_MENU_ESCAPE_REGEX), cmd_menu_escape),
        ],
        per_message=False,
    )
    app.add_handler(settings_conv)

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_router))

    app.add_handler(CommandHandler("cancel", cmd_cancel), group=1)

    app.add_error_handler(error_handler)
    return app


async def post_init(app: Application) -> None:
    global _BOT_INSTANCE, BOT_USERNAME
    _BOT_INSTANCE = app.bot
    try:
        me = await app.bot.get_me()
        if me.username:
            BOT_USERNAME = me.username
            log.info(f"Auto-detected BOT_USERNAME: @{BOT_USERNAME}")
    except Exception as e:
        log.warning(f"Could not auto-detect bot username, using fallback '{BOT_USERNAME}': {e}")
    try:
        await app.bot.set_my_name(name=APP_NAME)
        log.info("Telegram display name set to %s", APP_NAME)
    except Exception as e:
        log.warning("Could not set Telegram display name: %s", e)
    await init_db()
    await init_db_pool()
    if app.job_queue:
        app.job_queue.run_repeating(job_expire_premium, interval=3600, first=10)
        app.job_queue.run_repeating(job_expire_redeem_codes, interval=3600, first=15)
        await _schedule_db_backup(app)
        # MAIN only: periodic per-clone DB backups to configured private GCs
        if team_clone_features_enabled():
            app.job_queue.run_repeating(
                job_clone_database_backups,
                interval=CLONE_BACKUP_INTERVAL_DEFAULT,
                first=120,
                name=CLONE_BACKUP_JOB_NAME,
            )
    # Main bot only: auto-start every active team/clone bot process
    try:
        await start_all_active_team_bots()
    except Exception:
        log.exception("Failed to auto-start team/clone bots")
    log.info("Bot initialized and ready.")


async def post_shutdown(app: Application) -> None:
    try:
        await stop_all_team_bot_runtimes()
    except Exception:
        log.exception("Error stopping team bot runtimes")
    await close_db_pool()


def _start_dummy_webserver() -> None:
    """Run a tiny fixed-port health server for hosting-service health checks."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    port = HEALTH_CHECK_PORT

    class _Health(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

        def log_message(self, *args):
            pass  # silence default request logging

    def _serve():
        HTTPServer(("0.0.0.0", port), _Health).serve_forever()

    threading.Thread(target=_serve, daemon=True).start()
    log.info(f"Dummy health server listening on port {port} (for Render).")


def main() -> None:
    _validate_config()
    # Only the MAIN bot binds the public health port (clones use a shifted PORT).
    if team_clone_features_enabled():
        _start_dummy_webserver()
    role = "MAIN" if team_clone_features_enabled() else f"CLONE/{INSTANCE_LABEL or 'team'}"
    app = build_application()
    log.info("Starting %s (%s)...", APP_NAME, role)
    app.run_polling(
        allowed_updates=["message", "callback_query", "chat_join_request", "my_chat_member"],
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
