#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import importlib.util
import os
import subprocess
import sys


def _ensure_runtime_dependencies():
    """تثبيت المكتبات المطلوبة تلقائياً ثم إعادة تشغيل الملف مرة واحدة."""
    dependencies = {
        "telebot": "pyTelegramBotAPI",
        "telethon": "telethon",
        "dotenv": "python-dotenv",
        "PIL": "Pillow",
        "requests": "requests",
        "flask": "Flask",
        "jinja2": "Jinja2",
        "jwt": "PyJWT",
        "cryptography": "cryptography",
    }
    missing = [package for module, package in dependencies.items()
               if importlib.util.find_spec(module) is None]
    if not missing or os.environ.get("BOT_DEPENDENCIES_RESTARTED") == "1":
        return
    print("[AutoFix] مكتبات ناقصة، جاري تثبيتها تلقائياً: " + ", ".join(missing), flush=True)
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
            "--no-input", *missing
        ])
    except Exception as exc:
        raise RuntimeError(
            "تعذر تثبيت المكتبات تلقائياً. تحقق من اتصال الإنترنت وصلاحية pip: "
            + str(exc)
        ) from exc
    env = os.environ.copy()
    env["BOT_DEPENDENCIES_RESTARTED"] = "1"
    print("[AutoFix] اكتمل التثبيت، جاري إعادة تشغيل البوت...", flush=True)
    os.execve(sys.executable, [sys.executable, os.path.abspath(__file__), *sys.argv[1:]], env)


_ensure_runtime_dependencies()

import sqlite3
from werkzeug.middleware.proxy_fix import ProxyFix as _DashboardProxyFix
import urllib.parse as _how_urlparse
import re as _how_re
import telebot
from telebot import types
import time
import os
import glob
import re
import asyncio
import threading
import requests
import jwt
import math
import secrets
import string
import random
import zipfile
import shutil
import base64
import binascii
import json
import hashlib
import hmac
import signal
from dotenv import load_dotenv
from io import BytesIO
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_FLOOR
from html import escape as html_escape, unescape as html_unescape
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from telethon import TelegramClient, events, errors, functions
from telethon.sessions import SQLiteSession

# اسم الجلسة الذي يظهر في Telegram > الأجهزة لجميع جلسات هذا البوت.
_TELEGRAM_DEVICE_MODEL = "𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"
_TELEGRAM_APP_VERSION = "NUMS Seller Bot"
_OriginalTelegramClient = TelegramClient

class TelegramClient(_OriginalTelegramClient):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("device_model", _TELEGRAM_DEVICE_MODEL)
        kwargs.setdefault("app_version", _TELEGRAM_APP_VERSION)
        super().__init__(*args, **kwargs)
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# بعض إصدارات Telethon قد ترفع خطأ SQLite من داخل disconnect نفسه.
# نضع الحماية هنا حتى تشمل الاستدعاءات المباشرة ومهام الخلفية أيضاً.
_telethon_original_disconnect = TelegramClient.disconnect


async def _telethon_disconnect_without_closed_db_crash(client, *args, **kwargs):
    try:
        return await _telethon_original_disconnect(client, *args, **kwargs)
    except sqlite3.ProgrammingError as exc:
        if "closed database" not in str(exc).lower():
            raise
        print(f"تم تجاوز إغلاق جلسة SQLite المغلقة: {exc}")
        try:
            client._sender = None
        except Exception:
            pass
        return None


TelegramClient.disconnect = _telethon_disconnect_without_closed_db_crash


def format_money(value, min_decimals=2):
    """عرض الدولار بصيغة ثابتة تحفظ الأسعار الصغيرة ولا تستخدم الصيغة العلمية."""
    try:
        amount = Decimal(str(value if value is not None else 0).strip())
    except (InvalidOperation, ValueError, TypeError):
        amount = Decimal("0")
    if not amount.is_finite():
        amount = Decimal("0")
    rendered = format(amount, "f")
    if "." in rendered:
        whole, fraction = rendered.split(".", 1)
        fraction = fraction.rstrip("0")
        if len(fraction) < min_decimals:
            fraction += "0" * (min_decimals - len(fraction))
        rendered = f"{whole}.{fraction}"
    elif min_decimals:
        rendered += "." + ("0" * min_decimals)
    return rendered

# يجب توفير بيانات Telegram عبر متغيرات البيئة/Secrets فقط، ولا تُحفظ داخل المصدر.
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN غير موجود في متغيرات البيئة/Secrets")
OWNER_ID = int(os.environ.get("OWNER_ID", "0") or 0)
if OWNER_ID <= 0:
    raise RuntimeError("OWNER_ID غير مضبوط أو غير صالح")
OWNER_IDS = {OWNER_ID}
for _admin_id in os.environ.get("ADMIN_IDS", "").split(","):
    _admin_id = _admin_id.strip()
    if _admin_id:
        try:
            OWNER_IDS.add(int(_admin_id))
        except ValueError:
            raise RuntimeError("ADMIN_IDS يجب أن يحتوي أرقام Telegram مفصولة بفواصل")
# يجب وضع بيانات تطبيق Telegram في Secrets باسم MT_API_ID و MT_API_HASH.
try:
    api_id_raw = os.environ.get("MT_API_ID") or os.environ.get("API_ID")
    if not api_id_raw:
        raise ValueError
    API_ID = int(api_id_raw)
except (TypeError, ValueError):
    raise RuntimeError("MT_API_ID يجب أن يكون رقماً صحيحاً")
API_HASH = (
    os.environ.get("MT_API_HASH")
    or os.environ.get("API_HASH")
).strip()
if not API_HASH:
    raise RuntimeError("MT_API_HASH غير موجود في متغيرات البيئة/Secrets")
PROOF_GROUP = os.environ.get("PROOF_GROUP", "").strip()
SELLER_LISTING_NOTIFY_CHAT_ID = int(os.environ.get("SELLER_LISTING_NOTIFY_CHAT_ID", "0") or 0)
RICH_MESSAGE_API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendRichMessage"
TON_RECEIVE_ADDRESS = os.environ.get("TON_RECEIVE_ADDRESS", "").strip()
if not TON_RECEIVE_ADDRESS:
    raise RuntimeError("TON_RECEIVE_ADDRESS مطلوب قبل تشغيل الإيداعات")
TON_CENTER_TRANSACTIONS_URL = "https://toncenter.com/api/v2/getTransactions"
TON_PRICE_API_URL = "https://tonapi.io/v2/rates"
PRICES_MINI_APP_URL = os.environ.get("PRICES_MINI_APP_URL", "").strip()
OWNER_PANEL_MINI_APP_URL = os.environ.get("OWNER_PANEL_MINI_APP_URL", "").strip()
SELLER_PAGES_BASE_URL = os.environ.get("SELLER_PAGES_BASE_URL", "").strip()
SELLER_PAGE_SECRET = (
    os.environ.get("SELLER_PAGE_SECRET", "").strip()
    or os.environ.get("SELL_BOT_TOKEN", "").strip()
    or BOT_TOKEN
)
SELL_BOT_TOKEN = os.environ.get("SELL_BOT_TOKEN", "").strip()
STORE_LOGIN_BOT_TOKEN = os.environ.get("STORE_LOGIN_BOT_TOKEN", "").strip() or BOT_TOKEN
STORE_LOGIN_BOT_USERNAME = os.environ.get("STORE_LOGIN_BOT_USERNAME", "").strip().lstrip("@")
TELEGRAM_LOGIN_CLIENT_ID = os.environ.get("TELEGRAM_LOGIN_CLIENT_ID", "8715348001").strip()
TELEGRAM_LOGIN_CLIENT_SECRET = os.environ.get("TELEGRAM_LOGIN_CLIENT_SECRET", "").strip()
TELEGRAM_OIDC_ISSUER = "https://oauth.telegram.org"
TON_DEPOSIT_EXPIRY_MINUTES = 30
TON_PRICE_CACHE_SECONDS = 60

def seller_page_token(user_id):
    """توقيع غير قابل للتخمين يربط صفحة الأرقام بحساب Telegram محدد."""
    return hmac.new(
        SELLER_PAGE_SECRET.encode("utf-8"),
        str(int(user_id)).encode("utf-8"),
        hashlib.sha256).hexdigest()

def seller_page_url(user_id):
    return f"{SELLER_PAGES_BASE_URL}/seller/{int(user_id)}/{seller_page_token(user_id)}"

# ================== إعدادات شحن Telegram Stars و Gift NFT ==================
PAYMENT_ACCOUNT_USERNAME = os.environ.get("PAYMENT_ACCOUNT_USERNAME", "").strip()
WHATSAPP_SUPPORT_USERNAME = os.environ.get("WHATSAPP_SUPPORT_USERNAME", "").strip()
PAYMENT_ACCOUNT_SESSION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sessions", "payment_account")
PAYMENT_CHECK_INTERVAL_SECONDS = 1
MTPROTO_PRESENCE_INTERVAL_SECONDS = 25
LISTED_MONITOR_INTERVAL_SECONDS = 20
LISTED_MONITOR_MAX_CONCURRENT_REQUESTS = 20
LISTED_MONITOR_START_SPACING_SECONDS = 0.25
PAYMENT_DEPOSIT_EXPIRY_MINUTES = 30
VODAFONE_DEFAULT_NUMBER = os.environ.get("VODAFONE_DEFAULT_NUMBER", "").strip()
VODAFONE_REVIEW_CHAT_ID = int(os.environ.get("VODAFONE_REVIEW_CHAT_ID", "0") or 0)
VODAFONE_DEFAULT_EGP_PER_USD = 50.0
DEFAULT_STARS_USD_RATE = 0.013
DEFAULT_MAX_STARS_PER_TRANSFER = 10000
MIN_STARS_PER_PAYMENT = 15
FIRE_EFFECT = "5104841245755180586"

# ===== السعر الثابت لبيع الأرقام =====
SELL_NUMBER_FIXED_PRICE = 0.3


def get_sell_number_price():
    """سعر بيع الرقم الذي يحدده المالك من إحدى لوحتي التحكم."""
    raw = get_setting("sell_number_price", str(SELL_NUMBER_FIXED_PRICE))
    try:
        value = Decimal(str(raw).strip().replace(",", "."))
        if not value.is_finite() or value <= 0:
            raise ValueError
        return value
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(str(SELL_NUMBER_FIXED_PRICE))


def get_country_sell_prices():
    """يعيد أسعار البيع الخاصة بالدول المحفوظة من لوحة الموقع."""
    raw = get_setting("country_sell_prices", "{}")
    try:
        data = json.loads(raw or "{}")
        result = {}
        for code, value in data.items() if isinstance(data, dict) else []:
            code = str(code).strip()
            price = Decimal(str(value).replace(",", "."))
            if re.fullmatch(r"\+\d{1,4}", code) and price.is_finite() and price > 0:
                result[code] = price
        return result
    except (TypeError, ValueError, InvalidOperation, json.JSONDecodeError):
        return {}


def get_number_sell_price(phone):
    """يختار سعر الدولة الأطول تطابقاً، وإلا يعود للسعر العام."""
    normalized = str(phone or "").strip().replace(" ", "")
    prices = get_country_sell_prices()
    matches = [code for code in prices if normalized.startswith(code)]
    return prices[max(matches, key=len)] if matches else get_sell_number_price()

bot = telebot.TeleBot(BOT_TOKEN, parse_mode='HTML')
_seller_notification_bot = None

def notify_seller_of_sale(seller_id, phone, price):
    """إرسال إشعار البيع من بوت البائع، مع بديل آمن عند الحاجة."""
    global _seller_notification_bot
    if not seller_id:
        return False
    text = (
        "<b>تم بيع رقمك واستلام أرباحك</b>\n\n"
        f"<b>الرقم:</b> <code>{html_escape(str(phone))}</code>\n"
        f"<b>المبلغ المستلم:</b> <code>{format_user_money(seller_id, price)}</code>"
    )
    target_bots = []
    if SELL_BOT_TOKEN and SELL_BOT_TOKEN != BOT_TOKEN:
        if _seller_notification_bot is None:
            _seller_notification_bot = telebot.TeleBot(SELL_BOT_TOKEN, parse_mode='HTML')
        target_bots.append(_seller_notification_bot)
    target_bots.append(bot)
    last_error = None
    for target_bot in target_bots:
        try:
            target_bot.send_message(
                seller_id, text, reply_markup=main_menu())
            return True
        except Exception as exc:
            last_error = exc
    print(f"تعذر إشعار البائع {seller_id}: {last_error}")
    return False
_bot_purchase_url = None


def get_bot_purchase_url():
    """جلب رابط البوت الحقيقي من Telegram عبر Bot API getMe."""
    global _bot_purchase_url
    if _bot_purchase_url:
        return _bot_purchase_url
    try:
        bot_info = bot.get_me()
        username = str(getattr(bot_info, "username", "") or "").strip().lstrip("@")
        if not username:
            raise RuntimeError("Telegram لم يرجع username للبوت")
        _bot_purchase_url = f"https://t.me/{username}"
        return _bot_purchase_url
    except Exception as exc:
        print(f"تعذر جلب رابط البوت تلقائياً: {exc}")
        return None


def get_sell_bot_chat_url():
    """إنشاء رابط محادثة مباشر للبوت الثاني من توكنه الحالي دون تثبيت username."""
    token = SELL_BOT_TOKEN
    if not token:
        print("SELL_BOT_TOKEN غير مضبوط؛ تعذر إنشاء رابط Mini App للبيع")
        return None
    try:
        response = requests.get(
            f"https://api.telegram.org/bot{token}/getMe", timeout=5)
        response.raise_for_status()
        data = response.json()
        username = str((data.get("result") or {}).get("username") or "").strip().lstrip("@")
        if not username:
            raise RuntimeError("Telegram لم يرجع username للبوت الثاني")
        return f"https://t.me/{username}"
    except Exception as exc:
        print(f"تعذر جلب رابط Mini App للبوت الثاني: {exc}")
        return None

_original_send_message = bot.send_message
_original_send_photo = bot.send_photo
_original_edit_message_text = bot.edit_message_text
_original_edit_message_caption = bot.edit_message_caption
_original_edit_message_media = bot.edit_message_media
_original_edit_message_reply_markup = bot.edit_message_reply_markup

def _edit_target_chat_id(args, kwargs, position=1):
    return kwargs.get("chat_id") if kwargs.get("chat_id") is not None else (
        args[position] if len(args) > position else None)

def _send_with_fire_effect(sender, *args, **kwargs):
    if sender is _original_send_message:
        # pyTelegramBotAPI يسمح بإرسال النص موضعياً أو باسم text=؛ يجب اعتراض الحالتين.
        if len(args) >= 2:
            chat_id, text = args[0], args[1]
            args = (chat_id, apply_message_override(text, "text", chat_id), *args[2:])
        elif "text" in kwargs:
            chat_id = args[0] if args else kwargs.get("chat_id")
            kwargs["text"] = apply_message_override(kwargs.get("text", ""), "text", chat_id)
        kwargs["reply_markup"] = apply_button_overrides(kwargs.get("reply_markup"))
    elif sender is _original_send_photo:
        # photo قد يكون موضعياً، بينما caption غالباً يكون وسيطاً مسمّياً.
        if len(args) >= 2:
            chat_id, photo = args[0], args[1]
            caption_is_positional = len(args) >= 3
            caption = args[2] if caption_is_positional else kwargs.get("caption", "")
            photo, caption = apply_photo_override(photo, caption, chat_id)
            if caption_is_positional:
                args = (chat_id, photo, caption, *args[3:])
                kwargs.pop("caption", None)
            else:
                args = (chat_id, photo, *args[2:])
                kwargs["caption"] = caption
        elif "photo" in kwargs:
            chat_id = kwargs.get("chat_id")
            photo, caption = apply_photo_override(kwargs.get("photo"), kwargs.get("caption", ""), chat_id)
            kwargs["photo"], kwargs["caption"] = photo, caption
        kwargs["reply_markup"] = apply_button_overrides(kwargs.get("reply_markup"))
    kwargs.setdefault("message_effect_id", FIRE_EFFECT)
    try:
        return sender(*args, **kwargs)
    except Exception:
        kwargs.pop("message_effect_id", None)
        return sender(*args, **kwargs)

def _edit_message_text_with_overrides(*args, **kwargs):
    target_user_id = _edit_target_chat_id(args, kwargs)
    if "text" in kwargs:
        kwargs["text"] = apply_message_override(kwargs.get("text", ""), "text", target_user_id)
    elif args:
        args = (apply_message_override(args[0], "text", target_user_id), *args[1:])
    kwargs["reply_markup"] = apply_button_overrides(kwargs.get("reply_markup"))
    return _original_edit_message_text(*args, **kwargs)

def _edit_message_caption_with_overrides(*args, **kwargs):
    target_user_id = _edit_target_chat_id(args, kwargs)
    if "caption" in kwargs:
        kwargs["caption"] = apply_message_override(kwargs.get("caption", ""), "photo", target_user_id)
    elif args:
        args = (apply_message_override(args[0], "photo", target_user_id), *args[1:])
    kwargs["reply_markup"] = apply_button_overrides(kwargs.get("reply_markup"))
    return _original_edit_message_caption(*args, **kwargs)

def _edit_message_media_with_overrides(*args, **kwargs):
    target_user_id = _edit_target_chat_id(args, kwargs)
    media = kwargs.get("media") if "media" in kwargs else (args[0] if args else None)
    caption = getattr(media, "caption", None)
    if caption is not None:
        overridden_photo, overridden_caption = apply_photo_override(
            getattr(media, "media", None), caption, target_user_id)
        try:
            media.caption = overridden_caption
            if overridden_photo:
                media.media = overridden_photo
        except Exception:
            pass
    kwargs["reply_markup"] = apply_button_overrides(kwargs.get("reply_markup"))
    return _original_edit_message_media(*args, **kwargs)

def _edit_message_reply_markup_with_overrides(*args, **kwargs):
    markup = kwargs.get("reply_markup")
    if markup is None and len(args) >= 3:
        markup = args[2]
    markup = apply_button_overrides(markup)
    if "reply_markup" in kwargs:
        kwargs["reply_markup"] = markup
    elif len(args) >= 3:
        args = (*args[:2], markup, *args[3:])
    else:
        kwargs["reply_markup"] = markup
    return _original_edit_message_reply_markup(*args, **kwargs)

def _send_message_with_fire_effect(*args, **kwargs):
    return _send_with_fire_effect(_original_send_message, *args, **kwargs)

def _send_photo_with_fire_effect(*args, **kwargs):
    return _send_with_fire_effect(_original_send_photo, *args, **kwargs)

bot.send_message = _send_message_with_fire_effect
bot.send_photo = _send_photo_with_fire_effect
bot.edit_message_text = _edit_message_text_with_overrides
bot.edit_message_caption = _edit_message_caption_with_overrides
bot.edit_message_media = _edit_message_media_with_overrides
bot.edit_message_reply_markup = _edit_message_reply_markup_with_overrides

def notify_inventory_admins(phone, reason, action="تمت إزالته من العرض"):
    """إشعار المالكين والمديرين بقرار الإخفاء التلقائي دون تعطيل البوت."""
    try:
        admin_ids = set(OWNER_IDS)
        rows = db_exec("SELECT user_id FROM bot_managers_primary", fetch="all") or []
        admin_ids.update(int(row[0]) for row in rows if row and row[0])
    except Exception as exc:
        print(f"تعذر جلب قائمة مديري تنبيهات المخزون: {exc}")
        admin_ids = set(OWNER_IDS)
    message = (
        "<b>تنبيه تلقائي للمخزون</b>\n\n"
        f"<b>الرقم:</b> <code>{html_escape(str(phone or 'غير معروف'))}</code>\n"
        f"<b>السبب:</b> {html_escape(str(reason))}\n"
        f"<b>الإجراء:</b> {html_escape(str(action))}"
    )
    for admin_id in admin_ids:
        try:
            bot.send_message(admin_id, message)
        except Exception as exc:
            print(f"تعذر إرسال تنبيه المخزون إلى {admin_id}: {exc}")


def notify_seller_listing_channel(number_id, seller_id):
    """إرسال بيانات العرض التشغيلية للقناة دون إرسال ملف الجلسة أو كلمة المرور."""
    row = db_exec(
        "SELECT n.phone, n.country_code, n.platform, n.price, n.status, "
        "n.details, n.created_at, c.name, u.first_name, u.username "
        "FROM numbers n LEFT JOIN number_categories c ON c.id = n.category_id "
        "LEFT JOIN users u ON u.user_id = n.seller_id "
        "WHERE n.id = ? AND n.seller_id = ?", (number_id, seller_id), "one")
    if not row:
        print(f"تعذر تجهيز إشعار الرقم المباع #{number_id}: السجل غير موجود")
        return False
    phone, country, platform, price, status, details, created_at, category, first_name, username = row
    platform_label = "Telegram" if platform == "telegram" else str(platform or "غير معروف")
    seller_name = str(first_name or "غير معروف")
    seller_username = f"@{username}" if username and username != "لا يوجد" else "لا يوجد"
    text = (
        "<b>تم إدراج رقم جديد للبيع</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>معرف الرقم:</b> <code>{number_id}</code>\n"
        f"<b>رقم الهاتف:</b> <code>{html_escape(str(phone or 'غير معروف'))}</code>\n"
        f"<b>الدولة:</b> {html_escape(str(country or 'غير معروف'))}\n"
        f"<b>المنصة:</b> <code>{html_escape(platform_label)}</code>\n"
        f"<b>القسم:</b> {html_escape(str(category or 'غير محدد'))}\n"
        f"<b>السعر:</b> <code>{format_money(price)}$</code>\n"
        f"<b>الحالة:</b> <code>{html_escape(str(status or 'available'))}</code>\n"
        f"<b>تاريخ الإدراج:</b> <code>{html_escape(str(created_at or 'غير معروف'))}</code>\n"
        f"<b>التفاصيل:</b> {html_escape(str(details or 'لا توجد تفاصيل'))}\n\n"
        "<b>بيانات البائع</b>\n"
        f"<b>الاسم:</b> {html_escape(seller_name)}\n"
        f"<b>Username:</b> {html_escape(seller_username)}\n"
        f"<b>Telegram ID:</b> <code>{seller_id}</code>\n\n"
        "<i>لم يتم إرسال ملف الجلسة أو كلمة المرور حفاظاً على أمان الحساب.</i>"
    )
    try:
        bot.send_message(SELLER_LISTING_NOTIFY_CHAT_ID, text)
        return True
    except Exception as exc:
        print(f"تعذر إرسال إشعار إدراج الرقم #{number_id} للقناة: {exc}")
        return False

# ===== معرفات الإيموجيات المميزة =====
CUSTOM_EMOJI_BUY_NUMBER = "5431492767249342908"
CUSTOM_EMOJI_BUY_BALANCE = "5397916757333654639"
CUSTOM_EMOJI_TRANSFER = "5402186569006210455"
CUSTOM_EMOJI_TELEGRAM = "5330237710655306682"
CUSTOM_EMOJI_WHATSAPP = "5334998226636390258"
CUSTOM_EMOJI_ACCOUNT = "5334544901428229844"
CUSTOM_EMOJI_VODAFONE = "5350503913273436070"
CUSTOM_EMOJI_STARS = "5951940205345771959"
CUSTOM_EMOJI_TON = "5078343973303485905"
CUSTOM_EMOJI_NFT = "5872748889672522856"
CUSTOM_EMOJI_INVITE = "5271604874419647061"
CUSTOM_EMOJI_SELL_NUMBER = "5406683434124859552"
CUSTOM_EMOJI_REWARD = "5325547803936572038"
CUSTOM_EMOJI_SUCCESS = "5805233236435015267"
CUSTOM_EMOJI_FAILURE = "5807721719011482122"
CUSTOM_EMOJI_PROOF_TYPE = "6050617594367449332"
CUSTOM_EMOJI_PROOF_PHONE = "5447398693298782759"
CUSTOM_EMOJI_PROOF_PRICE = "5956224894785035269"
CUSTOM_EMOJI_PROOF_BUYER = "5337080053119336309"
CUSTOM_EMOJI_PROOF_DATE = "5445120234623092340"
CUSTOM_EMOJI_PROOF_THANKS = "5958651701631129526"
CUSTOM_EMOJI_PROOF_BOT = "5314391089514291948"

# ================== قاعدة بيانات الدول ==================
COUNTRY_CODES = {
    "+1": [("أمريكا", "5976694588658686266"), ("كندا", "5976521604555872910")],
    "+7": [("روسيا", "5976725997754521724"), ("كازاخستان", "5976819202839812519")],
    "+20": [("مصر", "5976310790381115423")],
    "+27": [("جنوب أفريقيا", "5976697079739718234")],
    "+30": [("اليونان", "5976335971774372579")],
    "+31": [("هولندا", "5976438003017456076")],
    "+32": [("بلجيكا", "5976300439509932178")],
    "+33": [("فرنسا", "5976706494308030299")],
    "+34": [("إسبانيا", "5976424031488843687")],
    "+36": [("هنغاريا", "5976789975587363092")],
    "+39": [("إيطاليا", "5976298085867854649")],
    "+40": [("رومانيا", "5976646540859546652")],
    "+41": [("سويسرا", "5976561599291333244")],
    "+43": [("النمسا", "5976586982548051976")],
    "+44": [("بريطانيا", "5976531856642807659")],
    "+45": [("الدنمارك", "5976380446160723453")],
    "+46": [("السويد", "5976775179425028923")],
    "+47": [("النرويج", "5976327557933439693")],
    "+48": [("بولندا", "5976482692152170488")],
    "+49": [("ألمانيا", "5976493356555968244")],
    "+51": [("بيرو", "5976420350701869282")],
    "+52": [("المكسيك", "5976658300480002579")],
    "+54": [("الأرجنتين", "5976803839741799351")],
    "+55": [("البرازيل", "5976287034917001256")],
    "+56": [("تشيلي", "5978610156957603801")],
    "+57": [("كولومبيا", "5976555951409339416")],
    "+60": [("ماليزيا", "5976838031976437927")],
    "+61": [("أستراليا", "5976552377996548545")],
    "+63": [("الفلبين", "5976772181537858123")],
    "+64": [("نيوزيلندا", "5976512722563503846")],
    "+65": [("سنغافورة", "5976545437329399582")],
    "+66": [("تايلاند", "5976342573139106020")],
    "+81": [("اليابان", "5976688764683033429")],
    "+82": [("كوريا الجنوبية", "5976617773168597444")],
    "+84": [("فيتنام", "5976537109387810524")],
    "+86": [("الصين", "5976702693261975275")],
    "+90": [("تركيا", "5976491638569048813")],
    "+91": [("الهند", "5976491823252642237")],
    "+92": [("باكستان", "5976723210320748190")],
    "+93": [("أفغانستان", "5976277263866403415")],
    "+94": [("سريلانكا", "5976302702957697673")],
    "+98": [("إيران", "5976430585608935514")],
    "+211": [("جنوب السودان", "5976604952691218010")],
    "+212": [("المغرب", "5976435580655901165")],
    "+213": [("الجزائر", "5976325273010837563")],
    "+216": [("تونس", "5976645965333929511")],
    "+218": [("ليبيا", "5976334146413272193")],
    "+220": [("غامبيا", "5976483297742559352")],
    "+221": [("السنغال", "5976483722944320690")],
    "+223": [("مالي", "5976768376196831695")],
    "+224": [("غينيا", "5976350888195791241")],
    "+226": [("بوركينا فاسو", "5976557308619003946")],
    "+227": [("النيجر", "5976647932428950438")],
    "+228": [("توغو", "5976576434108372678")],
    "+229": [("بنين", "5976420385061608425")],
    "+230": [("موريشيوس", "5976482670677333747")],
    "+231": [("ليبيريا", "5976577718303595873")],
    "+232": [("سيراليون", "5976596925397342449")],
    "+233": [("غانا", "5976787188153588017")],
    "+234": [("نيجيريا", "5976523777809323703")],
    "+235": [("تشاد", "5979044524180117852")],
    "+236": [("أفريقيا الوسطى", "5976451437675156826")],
    "+237": [("الكاميرون", "5976324706075154689")],
    "+238": [("الرأس الأخضر", "5976548697209575812")],
    "+239": [("ساو تومي", "5976699343187482779")],
    "+240": [("غينيا الاستوائية", "5976814525620426462")],
    "+241": [("الغابون", "5976396341834684925")],
    "+242": [("الكونغو", "5976332205088054604")],
    "+243": [("الكونغو الديمقراطية", "5976337234494757335")],
    "+244": [("أنغولا", "5976833878743063435")],
    "+245": [("غينيا بيساو", "5976526294660159661")],
    "+246": [("جزر القمر", "5976698870741083962")],
    "+248": [("سيشل", "5978929268732729465")],
    "+249": [("السودان", "5976733342148598412")],
    "+250": [("رواندا", "5976558287871547862")],
    "+251": [("إثيوبيا", "5976492471792703601")],
    "+252": [("الصومال", "5976732113787966649")],
    "+253": [("جيبوتي", "5976613946352736850")],
    "+254": [("كينيا", "5976486566212671760")],
    "+255": [("تنزانيا", "5976297192514656545")],
    "+256": [("أوغندا", "5976539578994006362")],
    "+257": [("بوروندي", "5976742099586914503")],
    "+258": [("موزمبيق", "5976389130584594356")],
    "+260": [("زامبيا", "5976750457593272380")],
    "+261": [("مدغشقر", "5976827191478983649")],
    "+263": [("زيمبابوي", "5976829738394589975")],
    "+264": [("ناميبيا", "5976603874654426417")],
    "+266": [("ليسوتو", "5976620972919232666")],
    "+267": [("بوتسوانا", "5976363541169445780")],
    "+268": [("إسواتيني", "5976741725924759442")],
    "+269": [("جزر القمر", "5976698870741083962")],
    "+351": [("البرتغال", "5976327106961873123")],
    "+352": [("لوكسمبورغ", "5976285484433807436")],
    "+353": [("أيرلندا", "5978894629821487879")],
    "+354": [("آيسلندا", "5976698802021604508")],
    "+355": [("ألبانيا", "5976498841229203219")],
    "+356": [("مالطا", "5976479762984475758")],
    "+357": [("قبرص", "5976803616403495510")],
    "+358": [("فنلندا", "5976510158468028132")],
    "+359": [("بلغاريا", "5976616970009712457")],
    "+370": [("ليتوانيا", "5976837881652582376")],
    "+371": [("لاتفيا", "5976740978600451694")],
    "+372": [("إستونيا", "5976277392715423938")],
    "+373": [("مولدوفا", "5976792247625064355")],
    "+374": [("أرمينيا", "5976638015349463422")],
    "+375": [("بيلاروسيا", "5976363304946245889")],
    "+376": [("أندورا", "5978725575613749734")],
    "+377": [("موناكو", "5976425521842494767")],
    "+378": [("سان مارينو", "5976790357839452073")],
    "+380": [("أوكرانيا", "5976654508023880370")],
    "+381": [("صربيا", "5976463012612020480")],
    "+382": [("الجبل الأسود", "5976333948844776590")],
    "+383": [("كوسوفو", "5976633286590470030")],
    "+385": [("كرواتيا", "5976744921380428432")],
    "+386": [("سلوفينيا", "5978926704637253502")],
    "+387": [("البوسنة", "5976670657100913091")],
    "+389": [("مقدونيا", "5976441816948417573")],
    "+420": [("التشيك", "5976659369926859099")],
    "+421": [("سلوفاكيا", "5976365662883290025")],
    "+423": [("ليختنشتاين", "5976793342841725198")],
    "+501": [("بليز", "5976828144961722583")],
    "+502": [("غواتيمالا", "5976766731224358097")],
    "+504": [("هندوراس", "5976436602858116747")],
    "+506": [("كوستاريكا", "5976659120818755766")],
    "+507": [("بنما", "5976690366705834196")],
    "+509": [("هايتي", "5976439987292346381")],
    "+591": [("بوليفيا", "5976750775420852685")],
    "+592": [("غيانا", "5978986473402144429")],
    "+593": [("الإكوادور", "5976442048876648469")],
    "+595": [("باراغواي", "5976609745874721028")],
    "+596": [("مارتينيك", "5976284878843418502")],
    "+597": [("سورينام", "5976300113092417676")],
    "+598": [("أوروغواي", "5976387133424803250")],
    "+670": [("تيمور الشرقية", "5976365791732310085")],
    "+673": [("بروناي", "5976686076033506746")],
    "+675": [("بابوا غينيا", "5976504321607475018")],
    "+677": [("جزر سليمان", "5976631860661329134")],
    "+678": [("فانواتو", "5978614254356404774")],
    "+679": [("فيجي", "5978868701103920957")],
    "+680": [("بالاو", "5976497857681693092")],
    "+685": [("ساموا", "5976637886500444833")],
    "+686": [("كيريباتي", "5976401719133739607")],
    "+691": [("ميكرونيزيا", "5976430375155538302")],
    "+692": [("جزر مارشال", "5976820856402222820")],
    "+855": [("كمبوديا", "5976742700882335535")],
    "+856": [("لاوس", "5976399640369568284")],
    "+880": [("بنغلاديش", "5976473818749737592")],
    "+960": [("المالديف", "5976363386550622337")],
    "+961": [("لبنان", "5976529279662430823")],
    "+962": [("الأردن", "5976421677846764717")],
    "+964": [("العراق", "5976458232313420307")],
    "+965": [("الكويت", "5976679732366809576")],
    "+966": [("السعودية", "5976726495970729818")],
    "+967": [("اليمن", "5976685311529327157")],
    "+968": [("عمان", "5976284621145381432")],
    "+970": [("فلسطين", "5976410742860027765")],
    "+971": [("الإمارات", "5976594713489185156")],
    "+973": [("البحرين", "5976668522502166844")],
    "+974": [("قطر", "5976723966234991338")],
    "+975": [("بوتان", "5976318160544994744")],
    "+976": [("منغوليا", "5976560392405522726")],
    "+977": [("نيبال", "5976563609336026965")],
    "+992": [("طاجيكستان", "5976597573937404746")],
    "+993": [("تركمانستان", "5978875276698851977")],
    "+994": [("أذربيجان", "5976582940983827573")],
    "+995": [("جورجيا", "5976431775314876794")],
    "+996": [("قيرغيزستان", "5976533712068679686")],
    "+998": [("أوزبكستان", "5976637328154696110")],
}

# رموز اتصال دولية إضافية حتى تكون قائمة اختيار الدولة شاملة.
_EXTRA_COUNTRIES = {
    "+47": "النرويج", "+48": "بولندا", "+49": "ألمانيا", "+52": "المكسيك",
    "+53": "كوبا", "+54": "الأرجنتين", "+55": "البرازيل", "+56": "تشيلي",
    "+57": "كولومبيا", "+58": "فنزويلا", "+60": "ماليزيا", "+61": "أستراليا",
    "+62": "إندونيسيا", "+63": "الفلبين", "+64": "نيوزيلندا", "+65": "سنغافورة",
    "+66": "تايلاند", "+81": "اليابان", "+82": "كوريا الجنوبية", "+84": "فيتنام",
    "+86": "الصين", "+90": "تركيا", "+91": "الهند", "+92": "باكستان",
    "+93": "أفغانستان", "+94": "سريلانكا", "+95": "ميانمار", "+98": "إيران",
    "+211": "جنوب السودان", "+212": "المغرب", "+213": "الجزائر", "+216": "تونس",
    "+218": "ليبيا", "+220": "غامبيا", "+221": "السنغال", "+222": "موريتانيا",
    "+223": "مالي", "+224": "غينيا", "+225": "ساحل العاج", "+226": "بوركينا فاسو",
    "+227": "النيجر", "+228": "توغو", "+229": "بنين", "+230": "موريشيوس",
    "+231": "ليبيريا", "+232": "سيراليون", "+233": "غانا", "+234": "نيجيريا",
    "+235": "تشاد", "+236": "أفريقيا الوسطى", "+237": "الكاميرون", "+238": "الرأس الأخضر",
    "+239": "ساو تومي وبرينسيبي", "+240": "غينيا الاستوائية", "+241": "الغابون",
    "+242": "الكونغو", "+243": "الكونغو الديمقراطية", "+244": "أنغولا",
    "+245": "غينيا بيساو", "+246": "إقليم المحيط الهندي البريطاني", "+247": "أسينشين",
    "+248": "سيشل", "+249": "السودان", "+250": "رواندا", "+251": "إثيوبيا",
    "+252": "الصومال", "+253": "جيبوتي", "+254": "كينيا", "+255": "تنزانيا",
    "+256": "أوغندا", "+257": "بوروندي", "+258": "موزمبيق", "+260": "زامبيا",
    "+261": "مدغشقر", "+262": "ريونيون ومايوت", "+263": "زيمبابوي", "+264": "ناميبيا",
    "+265": "ملاوي", "+266": "ليسوتو", "+267": "بوتسوانا", "+290": "سانت هيلينا",
    "+297": "أروبا", "+298": "جزر فارو", "+299": "جرينلاند", "+500": "جزر فوكلاند",
    "+508": "سان بيير وميكلون", "+590": "جوادلوب وسان بارتليمي", "+599": "كوراساو",
    "+672": "الأقاليم الأسترالية", "+674": "ناورو", "+676": "تونغا", "+677": "جزر سليمان",
    "+678": "فانواتو", "+688": "توفالو", "+689": "بولينيزيا الفرنسية", "+690": "توكلاو",
    "+850": "كوريا الشمالية", "+852": "هونغ كونغ", "+853": "ماكاو", "+886": "تايوان",
}
for _code, _name in _EXTRA_COUNTRIES.items():
    COUNTRY_CODES.setdefault(_code, [(_name, "")])

DB_NAME = os.environ.get("BOT_DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot_database.db"))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SESSIONS_DIR = os.path.abspath(os.environ.get(
    "TELETHON_SESSIONS_DIR", os.path.join(BASE_DIR, "sessions")))
SESSION_BACKUPS_DIR = os.path.join(SESSIONS_DIR, "backups")
os.makedirs(SESSIONS_DIR, exist_ok=True)
os.makedirs(SESSION_BACKUPS_DIR, exist_ok=True)
try:
    os.chmod(SESSIONS_DIR, 0o700)
    os.chmod(SESSION_BACKUPS_DIR, 0o700)
except OSError:
    pass
buyer_sessions = {}
listed_number_monitors = {}
_listed_monitor_semaphore = None
user_states = {}
captcha_challenges = {}
pending_referrals = {}
stars_mismatch_notifications = set()
ton_price_cache = {"value": None, "fetched_at": 0}
imported_session_monitors = {}
def resolve_session_name(session_name):
    if not session_name:
        return session_name
    session_name = str(session_name)
    return session_name if os.path.isabs(session_name) else os.path.join(BASE_DIR, session_name)
def cleanup_session_files(session_name):
    """حذف ملفات الجلسة المؤقتة فقط من مجلد sessions وبشكل آمن."""
    if not session_name:
        return True
    base = os.path.abspath(resolve_session_name(session_name))
    sessions_root = os.path.abspath(SESSIONS_DIR)
    try:
        if os.path.commonpath((base, sessions_root)) != sessions_root:
            return False
    except ValueError:
        return False
    success = True
    for filename in (base, base + ".session", base + "-journal", base + "-wal", base + "-shm"):
        try:
            if os.path.isfile(filename):
                os.remove(filename)
        except OSError as exc:
            success = False
            print(f"تعذر حذف ملف جلسة مؤقتة: {exc}")
    backup = session_backup_path(base)
    try:
        if os.path.isfile(backup):
            os.remove(backup)
    except OSError as exc:
        success = False
        print(f"تعذر حذف النسخة الاحتياطية للجلسة: {exc}")
    return success

def _cleanup_import_source(source_path):
    """حذف ملف/مجلد المصدر المستورد داخل مجلد sessions بأمان."""
    if not source_path:
        return True
    source = os.path.abspath(resolve_session_name(source_path))
    sessions_root = os.path.abspath(SESSIONS_DIR)
    try:
        if os.path.commonpath((source, sessions_root)) != sessions_root:
            return False
    except ValueError:
        return False
    success = True
    try:
        if os.path.isdir(source):
            shutil.rmtree(source)
        elif os.path.isfile(source):
            os.remove(source)
    except OSError as exc:
        success = False
        print(f"تعذر حذف مصدر الجلسة المستوردة: {exc}")
    parent = os.path.dirname(source)
    while parent and os.path.abspath(parent) != sessions_root:
        if not os.path.basename(parent).startswith("import_"):
            break
        try:
            os.rmdir(parent)
        except OSError:
            break
        parent = os.path.dirname(parent)
    return success

def cleanup_imported_session_files(session_file, source_path=None):
    """حذف جلسة مستوردة ومصدرها الأصلي (JSON/TData/ملف ZIP المستخرج)."""
    success = cleanup_session_files(session_file)
    if source_path:
        session_resolved = os.path.abspath(resolve_session_name(session_file)) if session_file else None
        source_resolved = os.path.abspath(resolve_session_name(source_path))
        if source_resolved != session_resolved:
            success = _cleanup_import_source(source_path) and success
        else:
            success = _cleanup_import_source(source_path) and success
    return success

def session_backup_path(session_name):
    """مسار ثابت وآمن لنسخة جلسة منفصل عن الملف الأصلي."""
    resolved = os.path.abspath(resolve_session_name(session_name))
    if resolved.endswith(".session"):
        resolved = resolved[:-8]
    digest = hashlib.sha256(resolved.encode("utf-8")).hexdigest()[:24]
    return os.path.join(SESSION_BACKUPS_DIR, f"session_{digest}.session")
def backup_session_file(session_name):
    """نسخ SQLite session بطريقة آمنة عبر SQLite backup API، دون حذف الأصل."""
    if not session_name:
        return False
    source = os.path.abspath(resolve_session_name(session_name))
    if not os.path.isfile(source) and os.path.isfile(source + ".session"):
        source += ".session"
    if not os.path.isfile(source):
        return False
    target = session_backup_path(source)
    temporary = target + f".tmp.{os.getpid()}"
    try:
        src = sqlite3.connect(source, timeout=10)
        dst = sqlite3.connect(temporary, timeout=10)
        try:
            src.backup(dst)
            dst.commit()
        finally:
            dst.close()
            src.close()
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
        os.chmod(target, 0o600)
        return True
    except Exception as exc:
        print(f"تعذر إنشاء نسخة احتياطية للجلسة {source}: {exc}")
        try:
            if os.path.exists(temporary):
                os.remove(temporary)
        except OSError:
            pass
        return False
def restore_session_backup(session_name):
    """استعادة نسخة الجلسة فقط عند فقدان الأصل، دون الكتابة فوقه."""
    if not session_name:
        return None
    source = os.path.abspath(resolve_session_name(session_name))
    if os.path.isfile(source):
        return source
    if os.path.isfile(source + ".session"):
        return source + ".session"
    backup = session_backup_path(source)
    if not os.path.isfile(backup):
        return None
    restored = source if source.endswith(".session") else source + ".session"
    temporary = restored + f".restore.{os.getpid()}"
    try:
        shutil.copy2(backup, temporary)
        os.chmod(temporary, 0o600)
        os.replace(temporary, restored)
        return restored
    except Exception as exc:
        print(f"تعذر استعادة نسخة الجلسة {source}: {exc}")
        try:
            if os.path.exists(temporary):
                os.remove(temporary)
        except OSError:
            pass
        return None
def secure_session_file(session_name):
    """تقييد ملفات Telethon حتى لا يقرأها مستخدم النظام الآخرون."""
    if not session_name:
        return
    session_name = resolve_session_name(session_name)
    backup_session_file(session_name)
    for filename in (str(session_name), str(session_name) + ".session"):
        try:
            if os.path.isfile(filename):
                os.chmod(filename, 0o600)
        except OSError as exc:
            print(f"تعذر تقييد صلاحيات ملف الجلسة: {exc}")
def backup_all_managed_sessions():
    """إنشاء نسخ احتياطية يدوية لكل ملفات الجلسات التي يديرها البوت."""
    rows = db_exec(
        "SELECT session_file FROM numbers WHERE session_file IS NOT NULL AND session_file != ''",
        fetch="all") or []
    rows += db_exec(
        "SELECT session_file FROM imported_sessions WHERE session_file IS NOT NULL AND session_file != ''",
        fetch="all") or []
    paths = {str(row[0]) for row in rows if row and row[0]}
    success = sum(1 for path in paths if backup_session_file(path))
    return success, len(paths) - success, len(paths)

async def _shutdown_telethon_loop():
    """إغلاق مهام Telethon واتصالاته قبل إيقاف حلقة asyncio."""
    global payment_monitor_client, payment_monitor_supervisor

    for state in list(listed_number_monitors.values()):
        state["active"] = False
    for state in list(imported_session_monitors.values()):
        if isinstance(state, dict):
            state["active"] = False
    for sessions in list(buyer_sessions.values()):
        for state in sessions.values():
            state["active"] = False
    # لا نغيّر monitor_active هنا: هذه العلامة هي سجل الاستمرارية الذي تستخدمه
    # restore_imported_sessions_monitors لإعادة تشغيل المراقبة بعد الإقلاع.
    # يتم تصفيرها فقط عند إيقاف المراقبة يدوياً أو عند فقدان الجلسة فعلاً.

    clients = []
    clients.extend(state.get("client") for state in listed_number_monitors.values()
                   if state.get("client"))
    clients.extend(client for client in imported_session_monitors.values() if client)
    for sessions in list(buyer_sessions.values()):
        clients.extend(state.get("client") for state in sessions.values()
                       if state.get("client"))
    if payment_monitor_client:
        clients.append(payment_monitor_client)

    unique_clients = []
    seen_clients = set()
    for client in clients:
        if id(client) not in seen_clients:
            seen_clients.add(id(client))
            unique_clients.append(client)
    for client in unique_clients:
        try:
            if client.is_connected():
                await safe_telethon_disconnect(client)
        except Exception as exc:
            print(f"تعذر فصل اتصال Telethon أثناء الإغلاق: {exc}")

    if payment_monitor_supervisor and not payment_monitor_supervisor.done():
        payment_monitor_supervisor.cancel()

    current = asyncio.current_task()
    pending = [task for task in asyncio.all_tasks()
               if task is not current and not task.done()]
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)


def graceful_shutdown(signum=None, frame=None):
    """حفظ الجلسات وإغلاق مهام Telethon قبل إنهاء العملية."""
    global _shutdown_started
    if _shutdown_started:
        return
    _shutdown_started = True
    try:
        success, failed, total = backup_all_managed_sessions()
        print(f"تم حفظ نسخ {success}/{total} جلسة قبل الإيقاف؛ الفاشل: {failed}")
    except Exception as exc:
        print(f"تعذر حفظ نسخ الجلسات قبل الإيقاف: {exc}")
    if _telethon_loop and _telethon_loop.is_running():
        try:
            future = asyncio.run_coroutine_threadsafe(_shutdown_telethon_loop(), _telethon_loop)
            future.result(timeout=20)
            _telethon_loop.call_soon_threadsafe(_telethon_loop.stop)
            print("تم إغلاق مهام واتصالات Telethon بشكل منظم.")
        except Exception as exc:
            print(f"تعذر إكمال الإغلاق المنظم لـ Telethon: {exc}")
    raise SystemExit(0)

# ================== دالة اكتشاف الدولة ==================
def normalize_phone_input(value):
    # Local numbers need their country calling code.
    raw = str(value or "").strip().translate(str.maketrans(
        "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    raw = re.sub(r"[\s().\-‐‑‒–—]+", "", raw)
    if raw.startswith("00"):
        raw = "+" + raw[2:]
    elif raw.startswith("011"):
        raw = "+" + raw[3:]
    elif not raw.startswith("+") and raw.isdigit():
        raw = "+" + raw
    if not re.fullmatch(r"\+[1-9]\d{6,14}", raw):
        return ""
    return raw


def detect_country(phone):
    phone = phone.strip()
    if not phone.startswith("+"):
        phone = "+" + phone
    for length in [4, 3, 2, 1]:
        prefix = phone[:length+1]
        if prefix in COUNTRY_CODES:
            return COUNTRY_CODES[prefix]
    return None

# ================== قاعدة البيانات ==================
def init_db():
    conn = sqlite3.connect(DB_NAME, timeout=10)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY, first_name TEXT, username TEXT,
        balance REAL DEFAULT 0, is_banned INTEGER DEFAULT 0,
        captcha_verified INTEGER DEFAULT 0,
        seller_earnings REAL DEFAULT 0,
        seller_earnings_reserved REAL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS user_preferences (
        user_id INTEGER PRIMARY KEY, currency TEXT DEFAULT 'USD')''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS transfers (
        id INTEGER PRIMARY KEY AUTOINCREMENT, sender_id INTEGER, receiver_id INTEGER,
        amount REAL, commission REAL, status TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS numbers (
        id INTEGER PRIMARY KEY AUTOINCREMENT, country_code TEXT, phone TEXT,
        platform TEXT, price REAL, session_file TEXT, password TEXT,
        details TEXT DEFAULT '', status TEXT DEFAULT 'available', buyer_id INTEGER,
        category_id INTEGER, seller_id INTEGER,
        sold_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS number_categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT NOT NULL,
        name TEXT NOT NULL, emoji_id TEXT DEFAULT '', is_visible INTEGER DEFAULT 1,
        sort_order INTEGER DEFAULT 0, button_full_row INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(platform, name))''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS referrals (
        id INTEGER PRIMARY KEY AUTOINCREMENT, referrer_id INTEGER, referred_id INTEGER UNIQUE,
        reward REAL DEFAULT 0.001, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS bot_settings_primary (
        key TEXT PRIMARY KEY, value TEXT NOT NULL)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS ui_button_overrides_primary (
        button_key TEXT PRIMARY KEY, button_text TEXT, button_style TEXT DEFAULT 'primary',
        icon_custom_emoji_id TEXT, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS ui_message_overrides_primary (
        source_hash TEXT PRIMARY KEY, content TEXT NOT NULL, message_kind TEXT DEFAULT 'text',
        photo_file_id TEXT, source_content TEXT, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    message_override_columns = {row[1] for row in cursor.execute("PRAGMA table_info(ui_message_overrides_primary)").fetchall()}
    if "source_content" not in message_override_columns:
        cursor.execute("ALTER TABLE ui_message_overrides_primary ADD COLUMN source_content TEXT")
    cursor.execute('''CREATE TABLE IF NOT EXISTS mandatory_channels_primary (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS bot_managers_primary (
        user_id INTEGER PRIMARY KEY, role TEXT NOT NULL DEFAULT 'full',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS ton_deposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        comment TEXT NOT NULL UNIQUE,
        requested_usd REAL NOT NULL,
        expected_ton REAL NOT NULL,
        quote_price REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        received_ton REAL,
        credited_usd REAL,
        tx_hash TEXT UNIQUE,
        tx_lt TEXT,
        sender_address TEXT,
        paid_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS payment_deposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        method TEXT NOT NULL,
        requested_usd REAL DEFAULT 0,
        expected_stars REAL DEFAULT 0,
        status TEXT DEFAULT 'pending',
        received_stars REAL,
        credited_usd REAL,
        external_id TEXT UNIQUE,
        sender_id INTEGER,
        gift_title TEXT,
        gift_value_stars REAL,
        gift_reference TEXT,
        paid_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS vodafone_deposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount_egp REAL NOT NULL,
        amount_usd REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        proof_file_id TEXT,
        review_message_id INTEGER,
        reviewed_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS sell_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        phone TEXT NOT NULL,
        country TEXT,
        analysis_data TEXT,
        suggested_price REAL,
        status TEXT DEFAULT 'pending',
        number_id INTEGER,
        session_file TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS earnings_withdrawals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        method TEXT NOT NULL,
        amount_usd REAL NOT NULL,
        stars INTEGER DEFAULT 0,
        vodafone_phone TEXT,
        status TEXT DEFAULT 'pending',
        review_message_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        reviewed_at TIMESTAMP)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS imported_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
        session_name TEXT NOT NULL, session_file TEXT NOT NULL,
        json_file TEXT, phone TEXT, country TEXT, country_emoji TEXT,
        account_name TEXT, account_username TEXT, account_id INTEGER,
        platform TEXT DEFAULT 'telegram', is_authorized INTEGER DEFAULT 0,
        monitor_active INTEGER DEFAULT 0, listed_number_id INTEGER,
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    imported_session_columns = {row[1] for row in cursor.execute("PRAGMA table_info(imported_sessions)").fetchall()}
    imported_session_migrations = {
        "json_file": "TEXT", "phone": "TEXT", "country": "TEXT", "country_emoji": "TEXT",
        "account_name": "TEXT", "account_username": "TEXT", "account_id": "INTEGER",
        "platform": "TEXT DEFAULT 'telegram'", "is_authorized": "INTEGER DEFAULT 0",
        "monitor_active": "INTEGER DEFAULT 0", "listed_number_id": "INTEGER",
        "source_path": "TEXT",
        "status": "TEXT DEFAULT 'active'"
    }
    for column, definition in imported_session_migrations.items():
        if column not in imported_session_columns:
            cursor.execute(f"ALTER TABLE imported_sessions ADD COLUMN {column} {definition}")
    number_columns = {row[1] for row in cursor.execute("PRAGMA table_info(numbers)").fetchall()}
    user_columns = {row[1] for row in cursor.execute("PRAGMA table_info(users)").fetchall()}
    if "captcha_verified" not in user_columns:
        cursor.execute("ALTER TABLE users ADD COLUMN captcha_verified INTEGER DEFAULT 0")
        cursor.execute("UPDATE users SET captcha_verified = 1")
    if "seller_earnings" not in user_columns:
        cursor.execute("ALTER TABLE users ADD COLUMN seller_earnings REAL DEFAULT 0")
    if "seller_earnings_reserved" not in user_columns:
        cursor.execute("ALTER TABLE users ADD COLUMN seller_earnings_reserved REAL DEFAULT 0")
    if "details" not in number_columns:
        cursor.execute("ALTER TABLE numbers ADD COLUMN details TEXT DEFAULT ''")
    if "sold_at" not in number_columns:
        cursor.execute("ALTER TABLE numbers ADD COLUMN sold_at TIMESTAMP")
    if "category_id" not in number_columns:
        cursor.execute("ALTER TABLE numbers ADD COLUMN category_id INTEGER")
    if "seller_id" not in number_columns:
        cursor.execute("ALTER TABLE numbers ADD COLUMN seller_id INTEGER")

    category_columns = {row[1] for row in cursor.execute("PRAGMA table_info(number_categories)").fetchall()}
    if "button_full_row" not in category_columns:
        cursor.execute("ALTER TABLE number_categories ADD COLUMN button_full_row INTEGER DEFAULT 0")

    sell_request_columns = {row[1] for row in cursor.execute("PRAGMA table_info(sell_requests)").fetchall()}
    if "session_file" not in sell_request_columns:
        cursor.execute("ALTER TABLE sell_requests ADD COLUMN session_file TEXT")

    vodafone_columns = {row[1] for row in cursor.execute("PRAGMA table_info(vodafone_deposits)").fetchall()}
    if "sender_phone" not in vodafone_columns:
        cursor.execute("ALTER TABLE vodafone_deposits ADD COLUMN sender_phone TEXT")

    default_categories = [
        ("telegram", "مجمد", CUSTOM_EMOJI_TELEGRAM, 1),
        ("telegram", "سبام", CUSTOM_EMOJI_ACCOUNT, 2),
        ("telegram", "عادي", CUSTOM_EMOJI_REWARD, 3),
        ("telegram", "مميز", CUSTOM_EMOJI_STARS, 4),
        ("whatsapp", "تأجـير رقـم", CUSTOM_EMOJI_WHATSAPP, 1),
        ("whatsapp", "شـراء رقـم", CUSTOM_EMOJI_BUY_NUMBER, 2),
    ]
    categories_initialized = cursor.execute(
        "SELECT value FROM bot_settings_primary WHERE key = 'category_defaults_initialized'"
    ).fetchone()
    category_count = cursor.execute("SELECT COUNT(*) FROM number_categories").fetchone()[0]
    if not categories_initialized:
        if category_count == 0:
            for platform, name, emoji_id, sort_order in default_categories:
                cursor.execute(
                    "INSERT INTO number_categories "
                    "(platform, name, emoji_id, is_visible, sort_order) VALUES (?, ?, ?, 1, ?)",
                    (platform, name, emoji_id, sort_order))
        cursor.execute(
            "INSERT INTO bot_settings_primary (key, value) VALUES "
            "('category_defaults_initialized', '1')"
        )
    for channel in ("@VIP_C20", "@T4_4C", ""):
        cursor.execute(
            "INSERT OR IGNORE INTO mandatory_channels_primary (username) VALUES (?)",
            (channel,))
    cursor.execute(
        "INSERT OR IGNORE INTO bot_settings_primary (key, value) VALUES (?, ?)",
        ("force_sub_message", "عـذراً عـزيزي #Name\nعلـيك الإشتـراك فـي القنـوات الـتـاليـة أولاً"))
    cursor.execute("INSERT OR IGNORE INTO bot_settings_primary (key, value) VALUES (?, ?)", ("referral_reward", "0.001"))
    cursor.execute("INSERT OR IGNORE INTO bot_settings_primary (key, value) VALUES (?, ?)", ("vodafone_egp_per_usd", str(VODAFONE_DEFAULT_EGP_PER_USD)))
    cursor.execute("UPDATE bot_settings_primary SET value = '0.001' WHERE key = 'referral_reward' AND value = '0.01'")
    for platform, name in (("telegram", "عادي"), ("whatsapp", "شـراء رقـم")):
        default_row = cursor.execute(
            "SELECT id FROM number_categories WHERE platform = ? AND name = ?",
            (platform, name)).fetchone()
        if default_row:
            cursor.execute(
                "UPDATE numbers SET category_id = ? "
                "WHERE lower(platform) = ? AND category_id IS NULL",
                (default_row[0], platform))
    cursor.execute(
        "INSERT OR IGNORE INTO number_categories "
        "(platform, name, emoji_id, is_visible, sort_order, button_full_row) "
        "VALUES ('telegram', 'مختـلط', ?, 1, 0, 0)",
        (CUSTOM_EMOJI_TELEGRAM,))

    # تنظيف التكرارات القديمة: نحتفظ بالسجل المعروض للبيع أولاً، وإلا بالأحدث.
    duplicate_rows = cursor.execute(
        "SELECT id, account_id, phone, status, listed_number_id "
        "FROM imported_sessions ORDER BY id DESC").fetchall()
    seen_import_keys = set()
    for row_id, account_id, phone, status, listed_number_id in duplicate_rows:
        key = ("id", str(account_id)) if account_id else ("phone", str(phone or "").strip())
        if key[1] in ("", "None"):
            continue
        if key in seen_import_keys:
            # لا نحذف سجلاً مرتبطاً برقم معروض؛ يُزال التكرار غير المرتبط فقط.
            if not listed_number_id and status != "listed":
                cursor.execute("DELETE FROM imported_sessions WHERE id = ?", (row_id,))
        else:
            seen_import_keys.add(key)
    # لا نسمح بوجود نفس الرقم أكثر من مرة في قائمة البيع، حتى مع اختلاف التنسيق.
    duplicate_notifications = []
    listed_rows = cursor.execute(
        "SELECT id, platform, phone FROM numbers "
        "WHERE status = 'available' ORDER BY id ASC").fetchall()
    seen_listed_numbers = set()
    for number_id, platform, phone in listed_rows:
        normalized_phone = re.sub(r"\D+", "", str(phone or "")) or str(phone or "").strip()
        key = (str(platform or "").strip().lower(), normalized_phone)
        if key in seen_listed_numbers:
            cursor.execute(
                "UPDATE numbers SET status = 'hidden' WHERE id = ? AND status = 'available'",
                (number_id,))
            duplicate_notifications.append(phone)
        else:
            seen_listed_numbers.add(key)
    # قيد إضافي على SQLite لمنع تكرار الرقم المتاح في سباق بين عمليتي إضافة.
    cursor.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_numbers_available_phone "
        "ON numbers(lower(platform), "
        "replace(replace(replace(replace(replace(phone, '+', ''), ' ', ''), '-', ''), '(', ''), ')', '')) "
        "WHERE status = 'available'")
    conn.commit()
    conn.close()
    for duplicate_phone in duplicate_notifications:
        notify_inventory_admins(duplicate_phone, "رقم مكرر معروض للبيع أكثر من مرة")
    print("قاعدة البيانات جاهزة.")

def db_exec(query, params=(), fetch=None):
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        c = conn.cursor()
        c.execute(query, params)
        result = None
        if fetch == "one": result = c.fetchone()
        elif fetch == "all": result = c.fetchall()
        elif fetch == "count":
            row = c.fetchone(); result = row[0] if row else 0
        else: conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def listed_number_duplicate(phone, platform):
    """يرجع True إذا كان الرقم نفسه معروضاً بالفعل مع توحيد تنسيقه."""
    normalized = re.sub(r"\D+", "", str(phone or "")) or str(phone or "").strip()
    rows = db_exec(
        "SELECT phone FROM numbers WHERE platform = ? AND status = 'available'",
        (str(platform or "").strip().lower(),), "all") or []
    return any(
        (re.sub(r"\D+", "", str(row[0] or "")) or str(row[0] or "").strip()) == normalized
        for row in rows)

def repair_historical_sales():
    """إعادة تثبيت البيع المؤكد إذا توقف البوت قبل حفظ الحالة النهائية."""
    rows = db_exec(
        "SELECT id FROM numbers WHERE buyer_id IS NOT NULL "
        "AND status NOT IN ('sold', 'rented')",
        fetch="all") or []
    if rows:
        db_exec(
            "UPDATE numbers SET status = 'sold', "
            "sold_at = COALESCE(sold_at, CURRENT_TIMESTAMP) "
            "WHERE buyer_id IS NOT NULL AND status NOT IN ('sold', 'rented')")
    unassigned = db_exec(
        "SELECT COUNT(*) FROM numbers "
        "WHERE status IN ('sold', 'rented') AND seller_id IS NULL",
        fetch="count") or 0
    if unassigned:
        db_exec(
            "UPDATE numbers SET seller_id = ? "
            "WHERE status IN ('sold', 'rented') AND seller_id IS NULL",
            (OWNER_ID,))
        print(f"تم ربط {unassigned} سجل مبيعات قديم بالمالك")
    print(f"تم إصلاح {len(rows)} سجل بيع قديم")
    return len(rows) + int(unassigned)

def get_setting(key, default=None):
    row = db_exec("SELECT value FROM bot_settings_primary WHERE key = ?", (key,), "one")
    return row[0] if row and row[0] is not None else default

def set_setting(key, value):
    db_exec(
        "INSERT INTO bot_settings_primary (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)))

def manager_role(user_id):
    if user_id in OWNER_IDS:
        return "owner"
    row = db_exec("SELECT role FROM bot_managers_primary WHERE user_id = ?", (user_id,), "one")
    return row[0] if row else None


def is_admin(user_id):
    return manager_role(user_id) is not None


def admin_can(user_id, permission):
    role = manager_role(user_id)
    if role == "owner" or role == "full":
        return True
    return role == permission

MANAGER_ROLE_LABELS = {
    "users": "إدارة المستخدمين",
    "inventory": "إدارة المخزون",
    "reports": "التقارير",
    "sessions": "إضافة وإدارة الجلسات عبر الملفات",
    "full": "كل الصلاحيات",
}

def manager_role_markup(user_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        types.InlineKeyboardButton(
            label, callback_data=f"owner_manager_role_{user_id}_{role}",
            style="success" if role == "sessions" else "primary")
        for role, label in MANAGER_ROLE_LABELS.items()
    ]
    for index in range(0, len(buttons), 2):
        markup.row(*buttons[index:index + 2])
    markup.row(owner_back_button("owner_managers"))
    return markup


def setting_enabled(key, default="1"):
    return str(get_setting(key, default)).strip().lower() in ("1", "true", "yes", "on")


def toggle_setting(key):
    set_setting(key, "0" if setting_enabled(key) else "1")

def get_stars_usd_rate():
    return float(get_stars_usd_rate_decimal())

def get_stars_usd_rate_decimal():
    raw = get_setting("stars_usd_rate", str(DEFAULT_STARS_USD_RATE))
    try:
        value = Decimal(str(raw).strip().replace(",", "."))
        if not value.is_finite() or value <= 0:
            raise ValueError
        return value
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(str(DEFAULT_STARS_USD_RATE))

def format_stars_usd_rate():
    return format(get_stars_usd_rate_decimal().normalize(), "f")

def stars_to_usd(stars):
    stars_value = Decimal(str(stars))
    return (stars_value * get_stars_usd_rate_decimal()).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)

def get_stars_max_single_transfer():
    raw = get_setting(
        "stars_max_single_transfer", DEFAULT_MAX_STARS_PER_TRANSFER)
    try:
        value = int(raw)
        if value <= 0:
            raise ValueError
        return value
    except (TypeError, ValueError):
        return DEFAULT_MAX_STARS_PER_TRANSFER

def split_stars_transfers(total_stars, max_per_transfer=None):
    total_stars = int(total_stars)
    max_per_transfer = max_per_transfer or get_stars_max_single_transfer()
    if total_stars < MIN_STARS_PER_PAYMENT:
        raise ValueError("عدد النجوم أقل من الحد الأدنى")
    if max_per_transfer < MIN_STARS_PER_PAYMENT:
        raise ValueError("حد التحويل أقل من الحد الأدنى")

    parts = []
    remaining = total_stars
    while remaining > max_per_transfer:
        part = max_per_transfer
        remainder = remaining - part
        if 0 < remainder < MIN_STARS_PER_PAYMENT:
            part -= MIN_STARS_PER_PAYMENT - remainder
        parts.append(part)
        remaining -= part
    parts.append(remaining)
    return parts

def payment_account_username():
    configured = str(get_setting("mtproto_payment_username", "") or "").strip()
    return configured or PAYMENT_ACCOUNT_USERNAME


def get_ton_receive_address():
    configured = str(get_setting("ton_receive_address", "") or "").strip()
    return configured or TON_RECEIVE_ADDRESS

def payment_account_is_configured():
    session_path = get_setting("mtproto_payment_session", "")
    session_path = resolve_session_name(session_path)
    return bool(session_path and os.path.exists(f"{session_path}.session"))

def expire_payment_deposits():
    db_exec(
        "UPDATE payment_deposits SET status = 'expired' "
        "WHERE status = 'pending' AND created_at < datetime('now', ?)",
        (f"-{PAYMENT_DEPOSIT_EXPIRY_MINUTES} minutes",))

def create_payment_deposit(
    user_id,
    method,
    requested_usd=0,
    expected_stars=0,
    cancel_existing=True,
):
    expire_payment_deposits()
    if cancel_existing:
        db_exec(
            "UPDATE payment_deposits SET status = 'cancelled' "
            "WHERE user_id = ? AND method = ? AND status = 'pending'",
            (user_id, method))
    db_exec(
        "INSERT INTO payment_deposits "
        "(user_id, method, requested_usd, expected_stars, status) "
        "VALUES (?, ?, ?, ?, 'pending')",
        (user_id, method, requested_usd, expected_stars))
    return db_exec(
        "SELECT id, created_at FROM payment_deposits "
        "WHERE user_id = ? AND method = ? AND status = 'pending' "
        "ORDER BY id DESC LIMIT 1",
        (user_id, method), "one")

def settle_payment_deposit(
    deposit_id,
    external_id,
    sender_id,
    credited_usd,
    received_stars=0,
    gift_title=None,
    gift_value_stars=None,
    gift_reference=None,
):
    if not external_id or credited_usd <= 0:
        return None
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE payment_deposits SET status = 'paid', received_stars = ?, "
            "credited_usd = ?, external_id = ?, sender_id = ?, gift_title = ?, "
            "gift_value_stars = ?, gift_reference = ?, paid_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status = 'pending'",
            (
                received_stars,
                credited_usd,
                external_id,
                sender_id,
                gift_title,
                gift_value_stars,
                gift_reference,
                deposit_id,
            ))
        if cursor.rowcount != 1:
            conn.rollback()
            return None
        row = cursor.execute(
            "SELECT user_id FROM payment_deposits WHERE id = ?",
            (deposit_id,)).fetchone()
        if not row:
            conn.rollback()
            return None
        cursor.execute(
            "UPDATE users SET balance = balance + ? WHERE user_id = ?",
            (credited_usd, row[0]))
        conn.commit()
        return row[0]
    except sqlite3.IntegrityError:
        conn.rollback()
        return None
    finally:
        conn.close()

def get_ton_usd_rate(force=False):
    now = time.time()
    cached_value = ton_price_cache.get("value")
    if not force and cached_value and now - ton_price_cache.get("fetched_at", 0) < TON_PRICE_CACHE_SECONDS:
        return float(cached_value)
    response = requests.get(
        TON_PRICE_API_URL,
        params={"currencies": "usd", "tokens": "ton"},
        timeout=15)
    response.raise_for_status()
    payload = response.json()
    ton_data = payload.get("rates", {}).get("TON") or payload.get("rates", {}).get("ton") or {}
    prices = ton_data.get("prices", {})
    price = prices.get("USD") or prices.get("usd")
    price = float(price)
    if not math.isfinite(price) or price <= 0:
        raise ValueError("سعر TON/USD غير صالح")
    ton_price_cache["value"] = price
    ton_price_cache["fetched_at"] = now
    return price

def generate_ton_payment_comment():
    alphabet = string.ascii_letters + string.digits
    while True:
        comment = "".join(secrets.choice(alphabet) for _ in range(33))
        if not db_exec("SELECT id FROM ton_deposits WHERE comment = ?", (comment,), "one"):
            return comment

def extract_ton_comment(message):
    if not isinstance(message, dict):
        return ""
    direct_message = message.get("message")
    if isinstance(direct_message, str) and direct_message.strip():
        return direct_message.strip()
    msg_data = message.get("msg_data") or {}
    if isinstance(msg_data, dict):
        for key in ("text", "message", "comment"):
            value = msg_data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ""

def settle_ton_deposit(deposit_id, tx_hash, tx_lt, sender_address, received_ton, credited_usd):
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE ton_deposits SET status = 'paid', received_ton = ?, credited_usd = ?, "
            "tx_hash = ?, tx_lt = ?, sender_address = ?, paid_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status = 'pending'",
            (received_ton, credited_usd, tx_hash, tx_lt, sender_address, deposit_id))
        if cursor.rowcount != 1:
            conn.rollback()
            return False
        row = cursor.execute(
            "SELECT user_id FROM ton_deposits WHERE id = ?", (deposit_id,)).fetchone()
        if not row:
            conn.rollback()
            return False
        cursor.execute(
            "UPDATE users SET balance = balance + ? WHERE user_id = ?",
            (credited_usd, row[0]))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        conn.rollback()
        return False
    finally:
        conn.close()

def ton_payment_monitor_once():
    db_exec(
        "UPDATE ton_deposits SET status = 'expired' "
        "WHERE status = 'pending' AND created_at < datetime('now', ?)",
        (f"-{TON_DEPOSIT_EXPIRY_MINUTES} minutes",))
    pending = db_exec(
        "SELECT id, user_id, comment, requested_usd, expected_ton "
        "FROM ton_deposits WHERE status = 'pending'",
        fetch="all") or []
    if not pending:
        return

    response = requests.get(
        TON_CENTER_TRANSACTIONS_URL,
        params={"address": get_ton_receive_address(), "limit": 100},
        timeout=20)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(payload.get("error") or "TON Center rejected the request")
    transactions = payload.get("result") or []
    pending_by_comment = {row[2]: row for row in pending}
    current_price = get_ton_usd_rate(force=True)

    for transaction in transactions:
        in_message = transaction.get("in_msg") or {}
        comment = extract_ton_comment(in_message)
        deposit = pending_by_comment.get(comment)
        if not deposit:
            continue
        try:
            received_nanotons = int(in_message.get("value") or 0)
            received_ton = received_nanotons / 1_000_000_000
        except (TypeError, ValueError):
            continue
        if received_ton <= 0 or received_ton + 1e-9 < float(deposit[4]):
            continue

        credited_usd = round(received_ton * current_price, 2)
        transaction_id = transaction.get("transaction_id") or {}
        tx_hash = str(transaction_id.get("hash") or "").strip()
        tx_lt = str(transaction_id.get("lt") or "").strip()
        if not tx_hash:
            continue
        settled = settle_ton_deposit(
            deposit[0],
            tx_hash,
            tx_lt,
            str(in_message.get("source") or ""),
            received_ton,
            credited_usd)
        if not settled:
            continue
        try:
            bot.send_message(
                deposit[1],
                f"<b>تم تأكيد دفع TON بنجاح <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\n"
                f"المستلم: <code>{received_ton:.9f} TON</code>\n"
                f"السعر العالمي: <code>{current_price:.4f}$</code>\n"
                f"تمت إضافة: <code>{format_money(credited_usd)}$</code>\n"
                f"رقم العملية: <code>{tx_hash[:16]}...</code>")
        except Exception as exc:
            print(f"تعذر إرسال إشعار إيداع TON للمستخدم {deposit[1]}: {exc}")

def ton_payment_monitor_loop():
    while True:
        try:
            ton_payment_monitor_once()
        except Exception as exc:
            print(f"خطأ في مراقبة إيداعات TON: {exc}")
        time.sleep(20)

def start_ton_payment_monitor():
    threading.Thread(target=ton_payment_monitor_loop, daemon=True).start()

def proof_chat_id():
    return PROOF_GROUP

def country_custom_emoji_id(country_name):
    for countries in COUNTRY_CODES.values():
        for name, emoji_id in countries:
            if name == country_name:
                return emoji_id
    return None

def get_categories(platform, visible_only=False):
    query = (
        "SELECT id, platform, name, emoji_id, is_visible, sort_order, button_full_row "
        "FROM number_categories WHERE platform = ? "
    )
    params = [platform]
    if visible_only:
        query += "AND is_visible = 1 "
    query += "ORDER BY sort_order ASC, id ASC"
    return db_exec(query, tuple(params), "all") or []

def ensure_mixed_telegram_category():
    """يضمن أن قسم مختـلط موجود وظاهر قبل إدراج الرقم المباع فيه."""
    category = db_exec(
        "SELECT id, is_visible FROM number_categories "
        "WHERE platform = 'telegram' AND REPLACE(name, 'ـ', '') = 'مختلط' "
        "ORDER BY id ASC LIMIT 1",
        fetch="one")
    if category:
        if not category[1]:
            db_exec("UPDATE number_categories SET is_visible = 1 WHERE id = ?", (category[0],))
        return category[0]
    next_order = db_exec(
        "SELECT COALESCE(MAX(sort_order), 0) + 1 FROM number_categories "
        "WHERE platform = 'telegram'", fetch="one")
    db_exec(
        "INSERT OR IGNORE INTO number_categories "
        "(platform, name, emoji_id, is_visible, sort_order, button_full_row) "
        "VALUES ('telegram', 'مختـلط', ?, 1, ?, 1)",
        (CUSTOM_EMOJI_TELEGRAM, int(next_order[0] or 1)))
    category = db_exec(
        "SELECT id FROM number_categories "
        "WHERE platform = 'telegram' AND REPLACE(name, 'ـ', '') = 'مختلط' "
        "ORDER BY id ASC LIMIT 1", fetch="one")
    if not category:
        raise RuntimeError("تعذر إنشاء قسم مختـلط تلقائيًا")
    return category[0]

def get_category(category_id):
    return db_exec(
        "SELECT id, platform, name, emoji_id, is_visible, sort_order, button_full_row "
        "FROM number_categories WHERE id = ?",
        (category_id,), "one")

def category_button(label, callback_data, category_emoji_id=None, style="primary"):
    kwargs = {"style": style}
    if category_emoji_id and re.fullmatch(r"\d{8,25}", str(category_emoji_id)):
        kwargs["icon_custom_emoji_id"] = str(category_emoji_id)
    return types.InlineKeyboardButton(label, callback_data=callback_data, **kwargs)

def add_category_button_rows(markup, buttons, category_rows):
    """عرض زر القسم في سطر مستقل أو ضمن صف ثنائي حسب إعداد القسم."""
    index = 0
    while index < len(buttons):
        if index < len(category_rows) and bool(category_rows[index][6]):
            markup.row(buttons[index])
            index += 1
        else:
            markup.row(*buttons[index:index + 2])
            index += 2

def show_category_menu(call, platform):
    rows = get_categories(platform, visible_only=True)
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        category_button(row[2], f"category_{row[0]}", row[3], "success")
        for row in rows
    ]
    add_category_button_rows(markup, buttons, rows)
    markup.row(types.InlineKeyboardButton("رجـوع", callback_data="buy_number", style="danger"))
    platform_label = "تيـليـجـرام" if platform == "telegram" else "واتـسـاب"
    text = f"<b>أقـسـام {platform_label}</b>\n\n<b>إخـتر القـسم المـطلـوب:</b>"
    if not rows:
        text = f"<b>لا توجد أقسام متاحة في {platform_label} حالياً.</b>"
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=text, reply_markup=markup)

def owner_categories_panel():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("أقسام تيليجرام", callback_data="owner_categories_telegram", style="primary"),
        types.InlineKeyboardButton("أقسام واتساب", callback_data="owner_categories_whatsapp", style="success"))
    markup.row(types.InlineKeyboardButton("إضافة قسم جديد", callback_data="owner_add_category", style="success"))
    markup.row(owner_back_button())
    return markup

def owner_category_list(call, platform):
    rows = get_categories(platform)
    markup = types.InlineKeyboardMarkup(row_width=1)
    buttons = []
    for row in rows:
        visibility = "ظاهر" if row[4] else "مخفي"
        buttons.append(category_button(
            f"{visibility} {row[2]}",
            f"owner_category_{row[0]}",
            row[3],
            "primary" if row[4] else "danger"))
    add_category_button_rows(markup, buttons, rows)
    markup.row(
        types.InlineKeyboardButton("إضافة قسم", callback_data="owner_add_category", style="success"),
        types.InlineKeyboardButton("رجوع", callback_data="owner_categories"))
    platform_label = "تيليجرام" if platform == "telegram" else "واتساب"
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=f"<b>إدارة أقسام {platform_label}</b>\n\n"
             "<i>ظاهر للمستخدمين — مخفي عن المستخدمين</i>",
        reply_markup=markup)

def owner_category_details(call, category_id):
    row = get_category(category_id)
    if not row:
        safe_answer_callback_query(call.id, "القسم غير موجود", show_alert=True)
        return
    platform_label = "تيليجرام" if row[1] == "telegram" else "واتساب"
    visibility = "ظاهر للمستخدمين" if row[4] else "مخفي عن المستخدمين"
    button_layout = "سطر مستقل" if row[6] else "ضمن صف"
    text = (
        "<b>تفاصيل القسم</b>\n\n"
        f"المنصة: <b>{platform_label}</b>\n"
        f"الاسم: <b>{html_escape(row[2])}</b>\n"
        f"الإيموجي: <code>{html_escape(row[3] or 'بدون')}</code>\n"
        f"الحالة: <b>{visibility}</b>\n"
        f"تخطيط الزر: <b>{button_layout}</b>"
    )
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("تغيير الاسم", callback_data=f"owner_category_rename_{category_id}", style="primary"),
        types.InlineKeyboardButton("تغيير الإيموجي", callback_data=f"owner_category_emoji_{category_id}", style="primary"))
    markup.row(types.InlineKeyboardButton(
        "إخفاء القسم" if row[4] else "إظهار القسم",
        callback_data=f"owner_category_toggle_{category_id}",
        style="danger" if row[4] else "success"))
    markup.row(types.InlineKeyboardButton(
        "اجعل الزر ضمن صف" if row[6] else "اجعل الزر في سطر مستقل",
        callback_data=f"owner_category_layout_{category_id}",
        style="primary"))
    markup.row(types.InlineKeyboardButton(
        "حذف القسم نهائياً", callback_data=f"owner_category_delete_{category_id}", style="danger"))
    markup.row(types.InlineKeyboardButton(
        "رجوع", callback_data=f"owner_categories_{row[1]}"))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=text, reply_markup=markup)

def category_platform_markup(callback_prefix="owner_new_category_platform_"):
    return types.InlineKeyboardMarkup(row_width=2).row(
        types.InlineKeyboardButton("تيليجرام", callback_data=f"{callback_prefix}telegram", style="primary"),
        types.InlineKeyboardButton("واتساب", callback_data=f"{callback_prefix}whatsapp", style="success")
    ).row(types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_categories"))

def parse_category_emoji(value):
    value = (value or "").strip()
    if value.lower() in ("", "-", "بدون", "لا يوجد", "لا"):
        return ""
    if not re.fullmatch(r"\d{8,25}", value):
        return None
    return value

def parse_custom_emoji_from_message(message):
    for entity in (getattr(message, "entities", None) or []):
        entity_type = entity.get("type") if isinstance(entity, dict) else getattr(entity, "type", "")
        entity_class = type(entity).__name__.lower()
        if entity_type != "custom_emoji" and "customemoji" not in entity_class:
            continue
        emoji_id = (
            entity.get("custom_emoji_id")
            if isinstance(entity, dict)
            else getattr(entity, "custom_emoji_id", None) or getattr(entity, "document_id", None)
        )
        if emoji_id and re.fullmatch(r"\d{8,25}", str(emoji_id)):
            return str(emoji_id)
    return None

CAPTCHA_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CAPTCHA_TTL_SECONDS = 5 * 60

def is_captcha_verified(user_id):
    row = db_exec(
        "SELECT captcha_verified FROM users WHERE user_id = ?",
        (user_id,), "one")
    return bool(row and int(row[0] or 0) == 1)

def captcha_font(size):
    font_paths = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    )
    for path in font_paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()

def create_captcha_image(answer):
    width, height = 520, 190
    image = Image.new("RGB", (width, height), (247, 249, 252))
    draw = ImageDraw.Draw(image)

    for _ in range(8):
        color = (
            random.randint(170, 215),
            random.randint(180, 220),
            random.randint(195, 230),
        )
        draw.line(
            (
                random.randint(0, width // 4),
                random.randint(0, height),
                random.randint(width * 3 // 4, width),
                random.randint(0, height),
            ),
            fill=color,
            width=random.choice((1, 2, 2)),
        )
    for _ in range(12):
        radius = random.randint(2, 5)
        x = random.randint(radius, width - radius)
        y = random.randint(radius, height - radius)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                     fill=(205, 216, 226))

    font = captcha_font(82)
    slot_width = width // len(answer)
    for index, character in enumerate(answer):
        layer = Image.new("RGBA", (slot_width + 30, height), (0, 0, 0, 0))
        layer_draw = ImageDraw.Draw(layer)
        fill = random.choice((
            (27, 74, 112, 255),
            (38, 88, 103, 255),
            (55, 67, 112, 255),
        ))
        x = layer.width // 2 + random.randint(-5, 5)
        y = height // 2 + random.randint(-7, 7)
        layer_draw.text((x, y), character, font=font, fill=fill, anchor="mm")
        angle = random.randint(-10, 10)
        layer = layer.rotate(angle, resample=getattr(getattr(Image, "Resampling", Image), "BICUBIC"),
                             expand=False)
        image.paste(layer, (index * slot_width - 15, 0), layer)

    image = image.filter(ImageFilter.GaussianBlur(radius=0.25))
    output = BytesIO()
    output.name = "captcha.png"
    image.save(output, format="PNG", optimize=True)
    output.seek(0)
    return output

def send_captcha(chat_id, referrer_id=None):
    answer = "".join(secrets.choice(CAPTCHA_ALPHABET) for _ in range(5))
    options = {answer}
    while len(options) < 4:
        options.add("".join(secrets.choice(CAPTCHA_ALPHABET) for _ in range(5)))
    options = list(options)
    random.shuffle(options)
    token = secrets.token_urlsafe(8).replace("-", "").replace("_", "")[:12]
    pending = pending_referrals.get(chat_id) or {}
    referrer_id = referrer_id or pending.get("referrer_id")
    challenge = {
        "token": token, "answer": answer, "options": options,
        "expires_at": time.time() + CAPTCHA_TTL_SECONDS,
        "referrer_id": referrer_id,
    }
    captcha_challenges[chat_id] = challenge
    markup = types.InlineKeyboardMarkup(row_width=2)
    for start in range(0, len(options), 2):
        markup.row(*[
            types.InlineKeyboardButton(
                options[index], callback_data=f"captcha_{token}_{index}"
            ) for index in range(start, min(start + 2, len(options)))
        ])
    nl = chr(10)
    caption = (
        "<b>تحقق سريع قبل الدخول</b>" + nl + nl
        + "اختر الرمز المطابق للصورة من الأزرار الموجودة أسفلها." + nl
        + "لديك عدة دقائق لإتمام التحقق."
    )
    photo_message = None
    try:
        photo_message = bot.send_photo(
            chat_id, create_captcha_image(answer),
            caption=caption, reply_markup=markup)
    except Exception as exc:
        print(f"تعذر إرسال صورة CAPTCHA للمستخدم {chat_id}: {exc}")
        try:
            photo_message = bot.send_message(
                chat_id,
                caption + nl + nl
                + "تعذر تحميل الصورة حالياً، اختر الرمز الصحيح من الأزرار:",
                reply_markup=markup)
        except Exception as fallback_exc:
            print(f"تعذر إرسال بديل CAPTCHA للمستخدم {chat_id}: {fallback_exc}")
    challenge["photo_message_id"] = getattr(photo_message, "message_id", None)


def get_user(user_id, first_name=None, username=None):
    u = db_exec("SELECT user_id, first_name, username, balance FROM users WHERE user_id = ?", (user_id,), "one")
    if u:
        if first_name and u[1] != first_name:
            db_exec("UPDATE users SET first_name = ? WHERE user_id = ?", (first_name, user_id))
        if username and u[2] != username:
            db_exec("UPDATE users SET username = ? WHERE user_id = ?", (username, user_id))
        return (u[0], first_name or u[1], username or u[2], u[3])
    db_exec("INSERT INTO users (user_id, first_name, username, balance) VALUES (?, ?, ?, ?)",
            (user_id, first_name or "غير معروف", username or "لا يوجد", 0))
    return (user_id, first_name or "غير معروف", username or "لا يوجد", 0)

def get_user_by_username(username):
    return db_exec("SELECT user_id, first_name, username, balance FROM users WHERE username = ?", (username,), "one")

def update_balance(user_id, amount):
    db_exec("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))

def get_balance(user_id):
    r = db_exec("SELECT balance FROM users WHERE user_id = ?", (user_id,), "one")
    return r[0] if r else 0

MIN_EARNINGS_WITHDRAWAL_USD = Decimal("5.00")

def get_min_earnings_withdrawal_usd():
    raw = get_setting(
        "earnings_min_withdrawal_usd",
        format(MIN_EARNINGS_WITHDRAWAL_USD, "f"))
    try:
        value = Decimal(str(raw).strip().replace(",", "."))
        if not value.is_finite() or value <= 0:
            raise ValueError
        return value
    except (InvalidOperation, TypeError, ValueError):
        return MIN_EARNINGS_WITHDRAWAL_USD

def get_seller_earnings(user_id):
    row = db_exec(
        "SELECT seller_earnings, seller_earnings_reserved FROM users WHERE user_id = ?",
        (user_id,), "one")
    if not row:
        return Decimal("0"), Decimal("0")
    total = Decimal(str(row[0] if row[0] is not None else 0))
    reserved = Decimal(str(row[1] if row[1] is not None else 0))
    available = max(Decimal("0"), total - reserved)
    return total, available

def create_earnings_withdrawal(user_id, method, vodafone_phone=None):
    if method not in ("vodafone", "stars"):
        return None, "طريقة السحب غير صالحة"
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")
        row = cursor.execute(
            "SELECT seller_earnings, seller_earnings_reserved FROM users WHERE user_id = ?",
            (user_id,)).fetchone()
        if not row:
            conn.rollback()
            return None, "المستخدم غير موجود"
        total = Decimal(str(row[0] if row[0] is not None else 0))
        reserved = Decimal(str(row[1] if row[1] is not None else 0))
        available = max(Decimal("0"), total - reserved)
        minimum = get_min_earnings_withdrawal_usd()
        if available < minimum:
            conn.rollback()
            return None, f"الحد الأدنى للسحب هو {format_money(minimum)}$"
        if method == "vodafone":
            amount_usd = available.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            stars = 0
        else:
            rate = get_stars_usd_rate_decimal()
            stars = int((available / rate).to_integral_value(rounding=ROUND_FLOOR))
            if stars < MIN_STARS_PER_PAYMENT:
                conn.rollback()
                return None, "الرصيد لا يكفي لعدد Stars صالح للسحب"
            amount_usd = Decimal(stars) * rate
        if amount_usd <= 0 or amount_usd > available:
            conn.rollback()
            return None, "تعذر تحديد قيمة السحب بدقة"
        cursor.execute(
            "UPDATE users SET seller_earnings_reserved = COALESCE(seller_earnings_reserved, 0) + ? "
            "WHERE user_id = ? AND COALESCE(seller_earnings, 0) - COALESCE(seller_earnings_reserved, 0) >= ? - 0.000001",
            (format(amount_usd, "f"), user_id, format(amount_usd, "f")))
        if cursor.rowcount != 1:
            conn.rollback()
            return None, "تغير الرصيد، أعد المحاولة"
        cursor.execute(
            "INSERT INTO earnings_withdrawals "
            "(user_id, method, amount_usd, stars, vodafone_phone) VALUES (?, ?, ?, ?, ?)",
            (user_id, method, format(amount_usd, "f"), stars, vodafone_phone))
        withdrawal_id = cursor.lastrowid
        conn.commit()
        return {
            "id": withdrawal_id,
            "amount_usd": amount_usd,
            "stars": stars,
            "method": method,
            "vodafone_phone": vodafone_phone,
        }, None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def settle_earnings_withdrawal(withdrawal_id, accepted):
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")
        row = cursor.execute(
            "SELECT user_id, amount_usd, status FROM earnings_withdrawals WHERE id = ?",
            (withdrawal_id,)).fetchone()
        if not row or row[2] != "pending":
            conn.rollback()
            return None
        user_id, amount_usd, _ = row
        amount = Decimal(str(amount_usd or 0))
        if accepted:
            cursor.execute(
                "UPDATE users SET seller_earnings = MAX(0, COALESCE(seller_earnings, 0) - ?), "
                "seller_earnings_reserved = MAX(0, COALESCE(seller_earnings_reserved, 0) - ?) "
                "WHERE user_id = ? AND COALESCE(seller_earnings, 0) >= ? - 0.000001 "
                "AND COALESCE(seller_earnings_reserved, 0) >= ? - 0.000001",
                (format(amount, "f"), format(amount, "f"), user_id,
                 format(amount, "f"), format(amount, "f")))
            if cursor.rowcount != 1:
                conn.rollback()
                return None
            status = "approved"
        else:
            cursor.execute(
                "UPDATE users SET seller_earnings_reserved = "
                "MAX(0, COALESCE(seller_earnings_reserved, 0) - ?) WHERE user_id = ?",
                (format(amount, "f"), user_id))
            status = "rejected"
        cursor.execute(
            "UPDATE earnings_withdrawals SET status = ?, reviewed_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status = 'pending'",
            (status, withdrawal_id))
        if cursor.rowcount != 1:
            conn.rollback()
            return None
        conn.commit()
        return user_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def cancel_earnings_withdrawal(withdrawal_id):
    return settle_earnings_withdrawal(withdrawal_id, False)

def earnings_withdrawal_confirmation_text(method, amount_usd, stars=0, vodafone_phone=None, user_id=None):
    if method == "vodafone":
        amount_egp = (Decimal(str(amount_usd)) * get_vodafone_egp_per_usd_decimal()).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP)
        return (
            "<b>مراجعة طلب سحب الأرباح</b>\n\n"
            "<b>طريقة السحب:</b> Vodafone Cash\n"
            f"<b>المبلغ:</b> <code>{format_user_money(user_id, amount_usd) if user_id else format_money(amount_usd) + '$'}</code>\n"
            f"<b>المبلغ المتوقع بالجنيه:</b> <code>{format(amount_egp, 'f')} EGP</code>\n"
            f"<b>رقم Vodafone Cash:</b> <code>{html_escape(str(vodafone_phone or ''))}</code>\n\n"
            "سيتم إرسال الطلب للمراجعة بعد التأكيد.")
    return (
        "<b>مراجعة طلب سحب الأرباح</b>\n\n"
        "<b>طريقة السحب:</b> Telegram Stars\n"
        f"<b>النجوم التي ستحصل عليها:</b> <code>{int(stars):,}</code> Stars\n"
        f"<b>القيمة المحتسبة:</b> <code>{format_user_money(user_id, amount_usd) if user_id else format_money(amount_usd, min_decimals=3) + '$'}</code>\n"
        f"<b>سعر النجمة:</b> <code>{format_stars_usd_rate()}$</code>\n\n"
        "سيتم إرسال الطلب للمراجعة بعد التأكيد.")

def send_earnings_withdrawal_request(withdrawal_id):
    row = db_exec(
        "SELECT w.user_id, w.method, w.amount_usd, w.stars, w.vodafone_phone, "
        "u.first_name, u.username FROM earnings_withdrawals w "
        "LEFT JOIN users u ON u.user_id = w.user_id "
        "WHERE w.id = ? AND w.status = 'pending'", (withdrawal_id,), "one")
    if not row:
        return None
    user_id, method, amount_usd, stars, vodafone_phone, first_name, username = row
    method_label = "Vodafone Cash" if method == "vodafone" else "Telegram Stars"
    username_label = f"@{username}" if username and username != "لا يوجد" else "لا يوجد"
    amount_egp = (
        Decimal(str(amount_usd)) * get_vodafone_egp_per_usd_decimal()
        if method == "vodafone" else Decimal("0"))
    text = (
        "<b>طلب سحب أرباح جديد</b>\n\n"
        f"<b>رقم الطلب:</b> <code>{withdrawal_id}</code>\n"
        f"<b>المستخدم:</b> {html_escape(str(first_name or 'غير معروف'))}\n"
        f"<b>Username:</b> {html_escape(username_label)}\n"
        f"<b>معرف المستخدم:</b> <code>{user_id}</code>\n"
        f"<b>الطريقة:</b> {method_label}\n"
        f"<b>القيمة:</b> <code>{format_money(amount_usd)}$</code>\n")
    if method == "vodafone":
        text += (
            f"<b>المبلغ بالجنيه:</b> <code>{format(amount_egp.quantize(Decimal('0.01')), 'f')} EGP</code>\n"
            f"<b>رقم Vodafone Cash:</b> <code>{html_escape(str(vodafone_phone or ''))}</code>\n"
            f"<b>سعر التحويل:</b> <code>{get_vodafone_egp_per_usd_decimal():.4f} EGP/$</code>\n")
    else:
        text += (
            f"<b>النجوم:</b> <code>{int(stars):,}</code> Stars\n"
            f"<b>القيمة الدقيقة:</b> <code>{format_money(amount_usd, min_decimals=3)}$</code>\n"
            f"<b>سعر النجمة:</b> <code>{format_stars_usd_rate()}$</code>\n")
    markup = types.InlineKeyboardMarkup(row_width=2).row(
        types.InlineKeyboardButton(
            "قبول", callback_data=f"earnings_withdraw_approve_{withdrawal_id}",
            style="success", icon_custom_emoji_id=CUSTOM_EMOJI_SUCCESS),
        types.InlineKeyboardButton(
            "رفض", callback_data=f"earnings_withdraw_reject_{withdrawal_id}",
            style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_FAILURE))
    review = bot.send_message(VODAFONE_REVIEW_CHAT_ID, text, reply_markup=markup)
    if review:
        db_exec(
            "UPDATE earnings_withdrawals SET review_message_id = ? "
            "WHERE id = ? AND status = 'pending'",
            (getattr(review, "message_id", None), withdrawal_id))
    return review

def reserve_number_and_charge(number_id, buyer_id, final_status):
    """حجز الرقم وخصم الرصيد داخل معاملة واحدة، وإضافة المبلغ للبائع إن وجد."""
    if final_status not in ("sold", "rented"):
        return False, "invalid_status", Decimal("0"), None
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")
        number = cursor.execute(
            "SELECT n.price, n.status, n.seller_id, n.platform, c.name "
            "FROM numbers n LEFT JOIN number_categories c ON c.id = n.category_id "
            "WHERE n.id = ?",
            (number_id,)).fetchone()
        if not number or number[1] != "available":
            conn.rollback()
            return False, "unavailable", 0, None
        price = Decimal(str(number[0] or 0))
        seller_id = number[2]
        if not seller_id:
            seller_row = cursor.execute(
                "SELECT user_id FROM sell_requests WHERE number_id = ? "
                "ORDER BY id DESC LIMIT 1",
                (number_id,)).fetchone()
            seller_id = seller_row[0] if seller_row else None
            if seller_id:
                cursor.execute(
                    "UPDATE numbers SET seller_id = ? "
                    "WHERE id = ? AND seller_id IS NULL",
                    (seller_id, number_id))
        user = cursor.execute(
            "SELECT balance FROM users WHERE user_id = ?", (buyer_id,)).fetchone()
        balance = Decimal(str(user[0] or 0)) if user else Decimal("0")
        if balance < price:
            conn.rollback()
            return False, "insufficient", price, seller_id
        cursor.execute(
            "UPDATE numbers SET status = ?, buyer_id = ?, sold_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND status = 'available'",
            (final_status, buyer_id, number_id))
        if cursor.rowcount != 1:
            conn.rollback()
            return False, "unavailable", price, seller_id
        cursor.execute(
            "UPDATE users SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
            (format(price, "f"), buyer_id, format(price, "f")))
        if cursor.rowcount != 1:
            conn.rollback()
            return False, "insufficient", price, seller_id
        if seller_id and seller_id != buyer_id:
            cursor.execute(
                "UPDATE users SET seller_earnings = COALESCE(seller_earnings, 0) + ? "
                "WHERE user_id = ?",
                (format(price, "f"), seller_id))
        conn.commit()
        return True, "ok", price, seller_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def settle_balance_transfer(sender_id, receiver_id, amount, commission):
    amount_value = Decimal(str(amount))
    commission_value = Decimal(str(commission))
    final_amount = amount_value - commission_value
    if final_amount <= 0:
        return False, "amount"
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")
        sender = cursor.execute(
            "SELECT balance FROM users WHERE user_id = ?", (sender_id,)).fetchone()
        receiver = cursor.execute(
            "SELECT user_id FROM users WHERE user_id = ?", (receiver_id,)).fetchone()
        if not sender or not receiver:
            conn.rollback()
            return False, "user"
        sender_balance = Decimal(str(sender[0] or 0))
        if sender_balance < amount_value:
            conn.rollback()
            return False, "insufficient"
        cursor.execute(
            "UPDATE users SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
            (format(amount_value, "f"), sender_id, format(amount_value, "f")))
        if cursor.rowcount != 1:
            conn.rollback()
            return False, "insufficient"
        cursor.execute(
            "UPDATE users SET balance = balance + ? WHERE user_id = ?",
            (format(final_amount, "f"), receiver_id))
        if cursor.rowcount != 1:
            conn.rollback()
            return False, "user"
        cursor.execute(
            "INSERT INTO transfers (sender_id, receiver_id, amount, commission, status) "
            "VALUES (?, ?, ?, ?, 'completed')",
            (sender_id, receiver_id, format(amount_value, "f"), format(commission_value, "f")))
        conn.commit()
        return True, "ok"
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def add_transfer(s, r, a, c, status="completed"):
    db_exec("INSERT INTO transfers (sender_id, receiver_id, amount, commission, status) VALUES (?, ?, ?, ?, ?)", (s, r, a, c, status))

def is_banned(user_id):
    r = db_exec("SELECT is_banned FROM users WHERE user_id = ?", (user_id,), "one")
    return bool(r and r[0] == 1)

def get_referral_reward():
    raw = get_setting("referral_reward", "0.001")
    try:
        value = Decimal(str(raw).replace(",", "."))
        return float(value) if value.is_finite() and value >= 0 else 0.001
    except (InvalidOperation, TypeError, ValueError):
        return 0.001


def get_referral_link(user_id):
    base_url = get_bot_purchase_url()
    return f"{base_url}?start=ref{int(user_id)}" if base_url and user_id is not None else ""


def get_my_sold_numbers(user_id, platform=None):
    if user_id is None:
        return []
    query = (
        "SELECT phone FROM numbers WHERE seller_id = ? AND status IN ('sold', 'rented') "
    )
    params = [int(user_id)]
    if platform:
        query += "AND lower(platform) = ? "
        params.append(str(platform).lower())
    query += "ORDER BY sold_at DESC, id DESC"
    rows = db_exec(query, tuple(params), "all") or []
    return [str(row[0]) for row in rows if row and row[0]]


def get_referral_earned(user_id):
    if user_id is None:
        return 0.0
    row = db_exec(
        "SELECT COALESCE(SUM(reward), 0) FROM referrals WHERE referrer_id = ?",
        (int(user_id),), "one")
    try:
        return float(row[0] or 0) if row else 0.0
    except (TypeError, ValueError):
        return 0.0


def get_my_sales_stats(user_id):
    if user_id is None:
        return 0, 0.0, None
    row = db_exec(
        "SELECT COUNT(*), COALESCE(SUM(price), 0), MAX(sold_at) "
        "FROM numbers WHERE seller_id = ? AND status IN ('sold', 'rented')",
        (int(user_id),), "one")
    if not row:
        return 0, 0.0, None
    try:
        return int(row[0] or 0), float(row[1] or 0), row[2]
    except (TypeError, ValueError):
        return int(row[0] or 0), 0.0, row[2]


def mask_phone_number(phone):
    value = str(phone or "")
    if len(value) <= 6:
        return "*" * len(value) if value else "غير معروف"
    return f"{value[:3]}{'*' * (len(value) - 6)}{value[-3:]}"


def get_transfer_commission():
    raw = get_setting("transfer_commission", "0.50")
    try:
        value = Decimal(str(raw).replace(",", "."))
        return float(value) if value.is_finite() and value >= 0 else 0.50
    except (InvalidOperation, TypeError, ValueError):
        return 0.50


def get_vodafone_number():
    return get_setting("vodafone_transfer_number", VODAFONE_DEFAULT_NUMBER)


def get_vodafone_egp_per_usd():
    raw = get_setting("vodafone_egp_per_usd", str(VODAFONE_DEFAULT_EGP_PER_USD))
    try:
        value = float(raw)
        return value if math.isfinite(value) and value > 0 else VODAFONE_DEFAULT_EGP_PER_USD
    except (TypeError, ValueError):
        return VODAFONE_DEFAULT_EGP_PER_USD


def get_vodafone_egp_per_usd_decimal():
    raw = get_setting("vodafone_egp_per_usd", str(VODAFONE_DEFAULT_EGP_PER_USD))
    try:
        value = Decimal(str(raw).strip().replace(",", "."))
        if not value.is_finite() or value <= 0:
            raise ValueError
        return value
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(str(VODAFONE_DEFAULT_EGP_PER_USD))

def get_eur_per_usd_decimal():
    raw = get_setting("eur_per_usd", "0.92")
    try:
        value = Decimal(str(raw).strip().replace(",", "."))
        if not value.is_finite() or value <= 0:
            raise ValueError
        return value
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0.92")

def convert_usd_to_currency(amount_usd, currency):
    amount = Decimal(str(amount_usd or 0))
    currency = str(currency or "USD").upper()
    if currency == "EGP":
        return (amount * get_vodafone_egp_per_usd_decimal()).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if currency == "EUR":
        return (amount * get_eur_per_usd_decimal()).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def get_user_currency(user_id):
    row = db_exec("SELECT currency FROM user_preferences WHERE user_id = ?", (user_id,), "one")
    return str(row[0]).upper() if row and row[0] in ("USD", "EGP", "EUR") else "USD"

def set_user_currency(user_id, currency):
    currency = str(currency).upper()
    if currency not in ("USD", "EGP", "EUR"):
        return
    db_exec(
        "INSERT INTO user_preferences (user_id, currency) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET currency = excluded.currency",
        (user_id, currency))

def currency_label(currency):
    return {"USD": "الدولار الأمريكي ($)", "EGP": "الجنيه المصري (جنيه)", "EUR": "اليورو (€)"}.get(currency, "الدولار الأمريكي ($)")

def currency_code_label(currency):
    return {"USD": "USD", "EGP": "EGP", "EUR": "EUR"}.get(str(currency).upper(), "USD")

def format_user_money(user_id, amount_usd):
    currency = get_user_currency(user_id)
    value = convert_usd_to_currency(amount_usd, currency)
    return f"{format(value, 'f')} {currency_code_label(currency)}"


def calculate_vodafone_usd(amount_egp):
    egp = Decimal(str(amount_egp)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    usd = egp / get_vodafone_egp_per_usd_decimal()
    return egp, usd.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def process_referral(referrer_id, referred_id, referred_name, allow_existing_referred=False):
    try:
        referrer_id = int(referrer_id)
        referred_id = int(referred_id)
    except (TypeError, ValueError):
        return False
    if referrer_id == referred_id:
        return False
    if not allow_existing_referred and db_exec(
        "SELECT user_id FROM users WHERE user_id = ?", (referred_id,), "one"
    ):
        return False
    if is_banned(referrer_id) or is_banned(referred_id):
        return False
    if (
        setting_enabled("captcha_enabled")
        and referrer_id not in OWNER_IDS
        and not is_captcha_verified(referrer_id)
    ):
        return False
    if db_exec("SELECT id FROM referrals WHERE referred_id = ?", (referred_id,), "one"):
        return False
    if not db_exec("SELECT user_id FROM users WHERE user_id = ?", (referrer_id,), "one"):
        return False
    reward = get_referral_reward()
    try:
        db_exec(
            "INSERT INTO referrals (referrer_id, referred_id, reward) VALUES (?, ?, ?)",
            (referrer_id, referred_id, reward))
    except sqlite3.IntegrityError:
        return False
    update_balance(referrer_id, reward)
    return True


REFERRAL_PENDING_TTL_SECONDS = 24 * 60 * 60


def queue_referral_candidate(chat_id, referrer_id):
    try:
        chat_id = int(chat_id)
        referrer_id = int(referrer_id)
    except (TypeError, ValueError):
        return False
    if chat_id == referrer_id or is_banned(referrer_id):
        return False
    if db_exec("SELECT user_id FROM users WHERE user_id = ?", (chat_id,), "one"):
        return False
    if db_exec("SELECT id FROM referrals WHERE referred_id = ?", (chat_id,), "one"):
        return False
    pending_referrals[chat_id] = {
        "referrer_id": referrer_id,
        "created_at": time.time(),
    }
    return True


def settle_referral(chat_id, referred_id, referred_name, referrer_id=None):
    pending = pending_referrals.pop(chat_id, None)
    if pending:
        if time.time() - pending.get("created_at", 0) > REFERRAL_PENDING_TTL_SECONDS:
            return False
        referrer_id = pending.get("referrer_id")
    if referrer_id is None:
        return False
    if not process_referral(
        referrer_id, referred_id, referred_name, allow_existing_referred=True
    ):
        return False
    try:
        nl = chr(10)
        bot.send_message(
            int(referrer_id),
            f"<b>تهـانيـنـا  !</b>" + nl
            + f"<b>لقـد إنضـم {html_escape(str(referred_name or 'مستخدم'))} للـبوت "
            f"عبـر رابط دعـوتك و تـم إضـافـة {get_referral_reward():.3f} $ لحـسابـك</b> "
            f"<tg-emoji emoji-id='{CUSTOM_EMOJI_REWARD}'></tg-emoji>")
    except Exception as exc:
        print(f"فشل إشعار المحيل: {exc}")
    return True

# ================== Telethon Loop ==================
_telethon_loop = None
_started = False
_shutdown_started = False

def _start_loop():
    global _telethon_loop, _started
    if _started: return
    _telethon_loop = asyncio.new_event_loop()
    def runner():
        asyncio.set_event_loop(_telethon_loop)
        _telethon_loop.run_forever()
    threading.Thread(target=runner, daemon=True).start()
    _started = True
    print("Telethon loop يعمل.")

def run_async(coro):
    if coro is None or not asyncio.iscoroutine(coro):
        return None
    if _telethon_loop is None: _start_loop()
    return asyncio.run_coroutine_threadsafe(coro, _telethon_loop)

# ================== مراقبة حساب الدفع MTProto ==================
payment_monitor_client = None
payment_monitor_supervisor = None
payment_monitor_enabled = True
async def _keep_mtproto_online(client):
    while client.is_connected():
        try:
            await client(functions.account.UpdateStatusRequest(offline=False))
        except Exception as exc:
            print(f"تعذر تحديث حالة حساب MTProto النشط: {exc}")
        await asyncio.sleep(MTPROTO_PRESENCE_INTERVAL_SECONDS)

def _object_value(value, names=()):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, dict):
        for name in names:
            if name in value and value[name] is not None:
                return value[name]
        return None
    for name in names:
        result = getattr(value, name, None)
        if result is not None:
            return result
    return None

def _numeric_value(value, names=("amount", "value", "stars", "convert_stars")):
    value = _object_value(value, names)
    try:
        value = float(value)
        return value if math.isfinite(value) and value > 0 else None
    except (TypeError, ValueError):
        return None

def _peer_user_id(peer):
    wrapped_peer = _object_value(peer, ("peer",))
    if wrapped_peer is not None:
        peer = wrapped_peer
    if isinstance(peer, int):
        return peer if peer > 0 else None
    value = _object_value(peer, ("user_id", "id"))
    try:
        value = int(value)
        return value if value > 0 else None
    except (TypeError, ValueError):
        return None

def _transaction_id(transaction):
    value = _object_value(transaction, ("id", "transaction_id", "hash"))
    if isinstance(value, dict):
        value = value.get("id") or value.get("hash")
    return str(value).strip() if value is not None else ""

def _transaction_date_is_valid(transaction, created_at):
    if not created_at:
        return True
    tx_date = getattr(transaction, "date", None)
    if not tx_date:
        return True
    try:
        created = datetime.strptime(
            str(created_at), "%Y-%m-%d %H:%M:%S"
        ).replace(tzinfo=timezone.utc)
        if isinstance(tx_date, (int, float)):
            tx_timestamp = float(tx_date)
        else:
            if getattr(tx_date, "tzinfo", None) is None:
                tx_date = tx_date.replace(tzinfo=timezone.utc)
            tx_timestamp = tx_date.timestamp()
        return tx_timestamp >= created.timestamp() - 5
    except (TypeError, ValueError, AttributeError, OverflowError):
        return True

def _gift_payment_data(action):
    if not action:
        return None
    action_name = type(action).__name__.lower()
    gift = _object_value(action, ("gift", "star_gift"))
    if not gift and "gift" not in action_name:
        return None

    unique = (
        "unique" in action_name
        or "unique" in type(gift).__name__.lower()
        or _object_value(gift, ("num", "owner_id", "attributes"))
    )
    value_usd = None
    if unique:
        for candidate in (
            _object_value(action, ("value_usd_amount",)),
            _object_value(gift, ("value_usd_amount",)),
        ):
            value_usd_cents = _numeric_value(candidate)
            if value_usd_cents:
                value_usd = value_usd_cents / 100.0
                break
        if not value_usd or not math.isfinite(value_usd) or value_usd <= 0:
            return None
    if unique:
        value_candidates = [
            _object_value(action, ("resale_amount", "value", "convert_stars")),
            _object_value(gift, ("resale_amount", "value", "convert_stars", "stars")),
        ]
    else:
        value_candidates = [
            _object_value(action, ("stars", "amount", "value")),
            _object_value(gift, ("stars", "amount", "value")),
        ]
    gift_stars = None
    for candidate in value_candidates:
        gift_stars = _numeric_value(candidate)
        if gift_stars:
            break
    if not gift_stars and not unique:
        return None

    paid_stars = None
    for candidate in (
        _object_value(gift, ("stars", "amount")),
        _object_value(action, ("stars", "amount")),
    ):
        paid_stars = _numeric_value(candidate, ("amount", "value", "stars"))
        if paid_stars:
            break

    title = _object_value(gift, ("title", "name")) or _object_value(action, ("title",))
    reference = (
        _object_value(gift, ("slug", "id", "gift_id"))
        or _object_value(action, ("slug", "id"))
    )
    return {
        "stars": gift_stars,
        "paid_stars": paid_stars or gift_stars,
        "title": str(title or ("Gift NFT" if unique else "Telegram Gift")),
        "reference": str(reference or ""),
        "unique": bool(unique),
        "value_usd": value_usd,
    }

async def _notify_paid_deposit(client, user_id, received_stars, credited_usd):
    try:
        text = (
            "<b>عمـليـة دفـع ناجـحة</b>\n\n"
            f"<b>تـم إستلام {received_stars:g} نجـمة و تم ايداع "
            f"{format_money(credited_usd)}$ رصـيد فـي حسابـك</b>\n\n"
            "<b>شكـراً لتـعاملـكم معـنـا</b>"
        )
        try:
            await client.send_message(user_id, text, parse_mode="html")
        except Exception as exc:
            print(f"تعذر إرسال إشعار الدفع من حساب MTProto للمستخدم {user_id}: {exc}")
        try:
            bot.send_message(user_id, text)
        except Exception as exc:
            print(f"تعذر إرسال إشعار الدفع من البوت للمستخدم {user_id}: {exc}")
    except Exception as exc:
        print(f"تعذر تجهيز إشعار الدفع للمستخدم {user_id}: {exc}")

def _find_gift_deposit(sender_id, gift_stars):
    deposit = db_exec(
        "SELECT id, created_at, method FROM payment_deposits "
        "WHERE user_id = ? AND method = 'stars' AND status = 'pending' "
        "AND ABS(expected_stars - ?) < 1e-9 "
        "ORDER BY id DESC LIMIT 1",
        (sender_id, gift_stars), "one")
    if deposit:
        return deposit
    return db_exec(
        "SELECT id, created_at, method FROM payment_deposits "
        "WHERE user_id = ? AND method = 'gift_nft' AND status = 'pending' "
        "ORDER BY id DESC LIMIT 1",
        (sender_id,), "one")

async def process_gift_message(message, client, sender_id=None):
    action = getattr(message, "action", None)
    gift = _gift_payment_data(action)
    sender_id = (
        sender_id
        or _peer_user_id(getattr(message, "sender_id", None))
        or _peer_user_id(getattr(message, "from_id", None))
        or _peer_user_id(_object_value(action, ("from_id",)))
    )
    if not gift or not sender_id:
        return

    expire_payment_deposits()
    deposit = _find_gift_deposit(sender_id, gift["paid_stars"])
    if not deposit:
        return
    if deposit[2] == "gift_nft" and not gift["unique"]:
        print(f"تم تجاهل هدية غير مطورة من المستخدم {sender_id} ضمن طلب Gift NFT")
        return

    credited_stars = gift["paid_stars"] if deposit[2] == "stars" else 0
    external_id = (
        f"gift:{getattr(message, 'chat_id', None)}:"
        f"{getattr(message, 'id', None)}"
    )
    credited_usd = (
        float(stars_to_usd(credited_stars))
        if deposit[2] == "stars" else float(gift["value_usd"])
    )
    settled_user = settle_payment_deposit(
        deposit_id=deposit[0],
        external_id=external_id,
        sender_id=sender_id,
        credited_usd=credited_usd,
        received_stars=credited_stars,
        gift_title=gift["title"],
        gift_value_stars=gift["stars"],
        gift_reference=gift["reference"],
    )
    if settled_user:
        await _notify_paid_deposit(
            client,
            settled_user,
            credited_stars,
            credited_usd,
        )

async def process_stars_transactions(client):
    expire_payment_deposits()
    pending = db_exec(
        "SELECT id, user_id, expected_stars, created_at FROM payment_deposits "
        "WHERE method = 'stars' AND status = 'pending'",
        fetch="all") or []
    if not pending:
        return

    result = await client(functions.payments.GetStarsTransactionsRequest(
        peer="me",
        offset="",
        limit=100,
        inbound=True,
    ))
    history = getattr(result, "history", None) or []
    for transaction in history:
        sender_id = _peer_user_id(_object_value(transaction, ("peer", "from_id")))
        transaction_id = _transaction_id(transaction)
        amount = _numeric_value(
            _object_value(transaction, ("stars", "amount")),
            ("amount", "value", "stars"))
        if not sender_id or not transaction_id or not amount:
            continue

        deposit = None
        for candidate in pending:
            if (
                candidate[1] == sender_id
                and abs(float(amount) - float(candidate[2] or 0)) < 1e-9
                and _transaction_date_is_valid(transaction, candidate[3])
            ):
                deposit = candidate
                break
        if not deposit:
            sender_pending = [
                candidate for candidate in pending
                if candidate[1] == sender_id
                and _transaction_date_is_valid(transaction, candidate[3])
            ]
            mismatch_key = f"stars:{transaction_id}"
            if sender_pending and mismatch_key not in stars_mismatch_notifications:
                stars_mismatch_notifications.add(mismatch_key)
                expected_values = sorted({
                    int(float(candidate[2] or 0))
                    for candidate in sender_pending
                })
                expected_text = " أو ".join(
                    f"{value:,}" for value in expected_values)
                try:
                    bot.send_message(
                        sender_id,
                        "<b>تنبيه: لم تتم مطابقة تحويل Stars تنبيه:</b>\n\n"
                        f"تم رصد: <code>{amount:g}</code> Stars\n"
                        f"المطلوب في الطلب: <code>{expected_text}</code> Stars\n\n"
                        "لا ترسل فرقاً أو زيادة من تلقاء نفسك. "
                        "التحويلات الخاطئة لا تُسترد، وقد لا تُحتسب تلقائياً."
                    )
                except Exception as exc:
                    print(f"تعذر إرسال تنبيه تحويل Stars غير مطابق: {exc}")
            continue

        credited_usd = float(stars_to_usd(amount))
        settled_user = settle_payment_deposit(
            deposit_id=deposit[0],
            external_id=f"stars:{transaction_id}",
            sender_id=sender_id,
            credited_usd=credited_usd,
            received_stars=amount,
        )
        if settled_user:
            await _notify_paid_deposit(client, settled_user, amount, credited_usd)
            pending.remove(deposit)

async def _payment_account_monitor_once():
    global payment_monitor_client
    session_name = resolve_session_name(get_setting("mtproto_payment_session", PAYMENT_ACCOUNT_SESSION))
    if not session_name or not os.path.exists(f"{session_name}.session"):
        return
    if payment_monitor_client and payment_monitor_client.is_connected():
        return

    client = TelegramClient(session_name, API_ID, API_HASH, loop=_telethon_loop)
    presence_task = None
    try:
        await ensure_telethon_connected(client)
        if not await client.is_user_authorized():
            print("جلسة حساب الدفع غير مصادق عليها.")
            await safe_telethon_disconnect(client)
            return
        me = await client.get_me()
        username = (getattr(me, "username", "") or "").strip()
        if username and username.lower() != payment_account_username().lstrip("@").lower():
            print(f"جلسة الدفع مرتبطة بالحساب @{username} بدلاً من {payment_account_username()}.")
            await safe_telethon_disconnect(client)
            return
        presence_task = asyncio.create_task(_keep_mtproto_online(client))

        @client.on(events.NewMessage(incoming=True))
        async def gift_handler(event):
            try:
                await process_gift_message(
                    event.message,
                    client,
                    sender_id=_peer_user_id(getattr(event, "sender_id", None)),
                )
            except Exception as exc:
                print(f"خطأ في معالجة الهدية الواردة: {exc}")

        @client.on(events.Raw)
        async def raw_gift_handler(update):
            try:
                raw_message = getattr(update, "message", None)
                action = getattr(raw_message, "action", None)
                if action and "stargift" in type(action).__name__.lower():
                    await process_gift_message(
                        raw_message,
                        client,
                        sender_id=_peer_user_id(getattr(raw_message, "from_id", None)),
                    )
            except Exception as exc:
                print(f"خطأ في مراقب تحديثات الهدية الفورية: {exc}")

        try:
            pending_gift_users = db_exec(
                "SELECT DISTINCT user_id FROM payment_deposits "
                "WHERE status = 'pending' "
                "AND method IN ('stars', 'gift_nft')",
                fetch="all") or []
            for (pending_user_id,) in pending_gift_users:
                recent_messages = await client.get_messages(
                    pending_user_id, limit=100)
                for recent_message in reversed(recent_messages or []):
                    await process_gift_message(recent_message, client)
        except Exception as exc:
            print(f"تعذر فحص الهدايا السابقة: {exc}")

        payment_monitor_client = client
        print(f"بدأت مراقبة المدفوعات على {payment_account_username()}.")
        while client.is_connected():
            try:
                await process_stars_transactions(client)
            except Exception as exc:
                print(f"خطأ في فحص Telegram Stars: {exc}")
            await asyncio.sleep(PAYMENT_CHECK_INTERVAL_SECONDS)
    except Exception as exc:
        print(f"فشل تشغيل مراقبة حساب الدفع: {exc}")
    finally:
        if presence_task:
            presence_task.cancel()
        if payment_monitor_client is client:
            payment_monitor_client = None
        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass

async def payment_account_monitor():
    global payment_monitor_enabled
    while payment_monitor_enabled:
        try:
            if payment_account_is_configured():
                await _payment_account_monitor_once()
            else:
                await asyncio.sleep(5)
        except Exception as exc:
            print(f"مشرف مراقبة الدفع سيعيد المحاولة: {exc}")
        if payment_monitor_enabled:
            await asyncio.sleep(3)

def start_payment_account_monitor():
    global payment_monitor_supervisor, payment_monitor_enabled
    payment_monitor_enabled = True
    if payment_monitor_supervisor is None or payment_monitor_supervisor.done():
        payment_monitor_supervisor = run_async(payment_account_monitor())

def stop_payment_account_monitor():
    global payment_monitor_client, payment_monitor_enabled, payment_monitor_supervisor
    payment_monitor_enabled = False
    if payment_monitor_supervisor and not payment_monitor_supervisor.done():
        payment_monitor_supervisor.cancel()
    payment_monitor_supervisor = None
    if payment_monitor_client:
        run_async(safe_telethon_disconnect(payment_monitor_client))
        payment_monitor_client = None

async def start_payment_account_login(chat_id, phone):
    session_name = PAYMENT_ACCOUNT_SESSION
    client = TelegramClient(session_name, API_ID, API_HASH, loop=_telethon_loop)
    try:
        sent = await send_login_code_with_retry(client, phone)
        state = user_states.get(chat_id, {})
        state.update({
            "step": "owner_mtproto_code",
            "phone": phone,
            "phone_code_hash": sent.phone_code_hash,
            "client": client,
            "session_name": session_name,
        })
        user_states[chat_id] = state
        bot.send_message(
            chat_id,
            f"<b>تم إرسال كود الدخول إلى {phone}</b>\n"
            "<b>أرسل الكود هنا لإكمال ربط الحساب:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back")))
    except Exception as exc:
        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass
        bot.send_message(
            chat_id,
            f"<b>فشل بدء ربط حساب MTProto:</b>\n<code>{html_escape(str(exc))}</code>",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))

async def finish_payment_account_login(chat_id):
    global payment_monitor_client
    state = user_states.get(chat_id, {})
    client = state.get("client")
    try:
        me = await client.get_me()
        username = (getattr(me, "username", "") or "").strip()
        if username.lower() != payment_account_username().lstrip("@").lower():
            bot.send_message(
                chat_id,
                f"<b>تم تسجيل الدخول، لكن الحساب هو @{html_escape(username or 'بدون username')}</b>\n\n"
                f"يجب ربط الحساب {payment_account_username()} تحديداً، لذلك لم يتم حفظ الجلسة.",
                reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
            await safe_telethon_disconnect(client)
            user_states.pop(chat_id, None)
            return
        set_setting("mtproto_payment_session", state.get("session_name", PAYMENT_ACCOUNT_SESSION))
        set_setting("mtproto_payment_username", f"@{username}")
        await safe_telethon_disconnect(client)
        user_states.pop(chat_id, None)
        start_payment_account_monitor()
        bot.send_message(
            chat_id,
            f"<b>تم ربط حساب MTProto بنجاح <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\n"
            f"حساب الدفع: <code>@{html_escape(username)}</code>\n"
            f"سيتم فحص Stars و Gift NFT تلقائياً كل {PAYMENT_CHECK_INTERVAL_SECONDS} ثانية، "
            f"وتنتهي الفاتورة بعد {PAYMENT_DEPOSIT_EXPIRY_MINUTES} دقيقة.",
            reply_markup=owner_panel())
    except Exception as exc:
        bot.send_message(
            chat_id,
            f"<b>فشل حفظ حساب MTProto:</b>\n<code>{html_escape(str(exc))}</code>",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        user_states.pop(chat_id, None)

async def sign_in_payment_code(chat_id, code):
    state = user_states.get(chat_id, {})
    try:
        await ensure_telethon_connected(state["client"])
        await state["client"].sign_in(
            phone=state.get("phone"),
            code=code,
            phone_code_hash=state["phone_code_hash"])
    except errors.SessionPasswordNeededError:
        state["step"] = "owner_mtproto_2fa"
        user_states[chat_id] = state
        bot.send_message(
            chat_id,
            "<b>الحساب محمي بخطوتين.</b>\nأرسل كلمة مرور التحقق بخطوتين:",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back")))
        return
    except Exception as exc:
        try:
            await safe_telethon_disconnect(state.get("client"))
        except Exception:
            pass
        bot.send_message(
            chat_id,
            f"<b>فشل كود الدخول:</b>\n<code>{html_escape(str(exc))}</code>",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        user_states.pop(chat_id, None)
        return
    await finish_payment_account_login(chat_id)

async def sign_in_payment_2fa(chat_id, password):
    state = user_states.get(chat_id, {})
    try:
        await ensure_telethon_connected(state["client"])
        await state["client"].sign_in(password=password)
        await finish_payment_account_login(chat_id)
    except Exception as exc:
        try:
            await safe_telethon_disconnect(state.get("client"))
        except Exception:
            pass
        bot.send_message(
            chat_id,
            f"<b>فشل التحقق بخطوتين:</b>\n<code>{html_escape(str(exc))}</code>",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        user_states.pop(chat_id, None)

# ================== مراقبة OTP ==================
def hide_invalid_telegram_number(phone):
    """حذف نهائي للجلسة الفاسدة وملفاتها وسجلها غير المباع."""
    rows = db_exec(
        "SELECT id, session_file, status FROM numbers "
        "WHERE phone = ? AND platform = 'telegram'", (phone,), "all") or []
    imported = db_exec(
        "SELECT id, session_file, source_path FROM imported_sessions WHERE phone = ?",
        (phone,), "all") or []
    for number_id, session_file, status in rows:
        cleanup_session_files(session_file)
        if status == "sold":
            db_exec("UPDATE numbers SET session_file = NULL WHERE id = ?", (number_id,))
        else:
            db_exec("DELETE FROM numbers WHERE id = ?", (number_id,))
    for session_id, session_file, source_path in imported:
        cleanup_imported_session_files(session_file, source_path)
        db_exec("DELETE FROM imported_sessions WHERE id = ?", (session_id,))
    if rows or imported:
        notify_inventory_admins(phone, "جلسة Telegram فاشلة؛ تم حذفها نهائياً")
def purge_failed_session_record(source, record_id, phone, session_file, reason):
    """تنظيف نهائي من أي مصدر بعد فشل الفحص الشامل."""
    if source == "imported":
        source_row = db_exec(
            "SELECT source_path FROM imported_sessions WHERE id = ?", (record_id,), "one")
        cleanup_imported_session_files(
            session_file, source_row[0] if source_row else None)
        db_exec("DELETE FROM imported_sessions WHERE id = ?", (record_id,))
    elif source == "numbers":
        cleanup_session_files(session_file)
        row = db_exec("SELECT status FROM numbers WHERE id = ?", (record_id,), "one")
        if row and row[0] == "sold":
            db_exec("UPDATE numbers SET session_file = NULL WHERE id = ?", (record_id,))
        else:
            db_exec("DELETE FROM numbers WHERE id = ?", (record_id,))
    notify_inventory_admins(phone, reason, "حذف نهائي للملف والسجل")

def _buyer_monitor_key(session_name, phone):
    return f"{os.path.abspath(resolve_session_name(session_name))}|{str(phone or '')}"

async def monitor_otp_for_buyer(buyer_id, session_name, phone, verification_password=""):
    client = None
    state_key = _buyer_monitor_key(session_name, phone)
    try:
        session_name = resolve_session_name(session_name)
        client = TelegramClient(session_name, API_ID, API_HASH, loop=_telethon_loop)
        await client.connect()
        if not await client.is_user_authorized():
            if await confirm_session_failure(session_name):
                hide_invalid_telegram_number(phone)
            bot.send_message(buyer_id, f"<b>تنبيه: الجلسة غير صالحة للرقم {phone}</b>")
            return

        @client.on(events.NewMessage(incoming=True))
        async def otp_handler(event):
            try:
                text = event.message.text or ""
                if not text: return
                sender = await event.get_sender()
                if not sender: return
                sender_name = (getattr(sender, 'first_name', '') or '').strip()
                sender_username = (getattr(sender, 'username', '') or '').strip().lower()
                sender_id = int(getattr(sender, 'id', 0) or 0)
                sender_phone = str(getattr(sender, 'phone', '') or '').replace(' ', '').strip()
                is_telegram = (sender_id in (777000, 42777) or
                               sender_phone in ('42777', '+42777') or
                               sender_name.lower() in ["telegram", "telegram messenger"] or
                               sender_username in ["telegram", "telegrambot"])
                if not is_telegram: return
                codes = re.findall(r'\b\d{5,6}\b', text)
                if not codes: return
                code = codes[0]
                password_line = (
                    f"\n<b>كلمة مرور التحقق:</b> <code>{html_escape(str(verification_password))}</code>"
                    if verification_password else ""
                )
                bot.send_message(
                    buyer_id,
                    "<b>تم استلام كود تسجيل الدخول</b>\n\n"
                    f"<b>الرقم:</b> <code>{html_escape(str(phone))}</code>\n"
                    f"<b>الكود:</b> <code>{html_escape(str(code))}</code>"
                    f"{password_line}\n\n"
                    "أدخل الكود في تطبيق Telegram، ثم أكمل تسجيل الدخول."
                )
                print(f"تم إرسال رمز تسجيل دخول للمشتري {buyer_id} دون تسجيل الرمز في السجل")
            except Exception as e:
                print(f"خطأ: {e}")

        @client.on(events.MessageEdited(incoming=True))
        async def edited_handler(event):
            await otp_handler(event)

        buyer_sessions.setdefault(buyer_id, {})[state_key] = {
            'client': client, 'session': session_name, 'phone': phone, 'active': True}
        print(f"بدء مراقبة OTP للرقم {phone}")
        await client.run_until_disconnected()
    except Exception as e:
        state = buyer_sessions.get(buyer_id, {}).get(state_key)
        if not state or not state.get("active", True):
            return
        print(f"فشل: {e}")
        bot.send_message(buyer_id, f"<b>تنبيه: فشل بدء المراقبة: {html_escape(str(e))}</b>")
    finally:
        state = buyer_sessions.get(buyer_id, {}).get(state_key)
        if state and state.get("client") is client:
            state["active"] = False
            buyer_sessions[buyer_id].pop(state_key, None)
            if not buyer_sessions[buyer_id]:
                buyer_sessions.pop(buyer_id, None)
        if client:
            try:
                if client.is_connected():
                    await safe_telethon_disconnect(client)
            except Exception as exc:
                print(f"تعذر فصل جلسة مراقبة OTP للرقم {phone}: {exc}")


def start_otp_monitor(buyer_id, session_name, phone, verification_password=""):
    run_async(monitor_otp_for_buyer(buyer_id, session_name, phone, verification_password))

def stop_otp_monitor(buyer_id, session_name=None, phone=None, logout=True):
    sessions = buyer_sessions.get(buyer_id, {})
    if not sessions:
        return False
    if session_name is None:
        targets = list(sessions.items())
    else:
        wanted = os.path.abspath(resolve_session_name(session_name))
        targets = [
            (key, data) for key, data in sessions.items()
            if os.path.abspath(resolve_session_name(data.get("session"))) == wanted
            and (phone is None or str(data.get("phone") or "") == str(phone))
        ]
    if not targets:
        return False
    logout_succeeded = True
    for state_key, data in targets:
        data["active"] = False
        client = data.get("client")
        if client:
            try:
                async def close_client():
                    try:
                        if logout and client.is_connected() and await client.is_user_authorized():
                            await client.log_out()
                            return True
                        return False
                    finally:
                        if client.is_connected():
                            await safe_telethon_disconnect(client)
                future = run_async(close_client())
                logout_succeeded = bool(future and future.result(timeout=15)) if logout else True
            except Exception as exc:
                logout_succeeded = False
                print(f"تعذر إنهاء جلسة Telegram للمستخدم {buyer_id}: {exc}")
        if sessions.get(state_key) is data:
            sessions.pop(state_key, None)
    if not sessions:
        buyer_sessions.pop(buyer_id, None)
    return logout_succeeded


async def monitor_listed_number(number_id, session_name, phone, client):
    """مراقبة الرقم المعروض وطرد أي جلسة غير جلسة البوت فور ظهورها."""
    global _listed_monitor_semaphore
    if client is None or not hasattr(client, "connect"):
        session_name = resolve_session_name(session_name)
        if not (os.path.isfile(str(session_name)) or os.path.isfile(str(session_name) + ".session")):
            raise RuntimeError("ملف جلسة الرقم غير موجود")
        client = TelegramClient(session_name, API_ID, API_HASH, loop=_telethon_loop)
    if _listed_monitor_semaphore is None:
        _listed_monitor_semaphore = asyncio.Semaphore(
            LISTED_MONITOR_MAX_CONCURRENT_REQUESTS)
    listed_number_monitors[number_id] = {
        "client": client, "session": session_name, "phone": phone, "active": True}
    consecutive_failures = 0
    try:
        from telethon.tl.functions.account import GetAuthorizationsRequest, ResetAuthorizationRequest
        try:
            await ensure_telethon_connected(client)
            if not await client.is_user_authorized():
                print(f"الجلسة غير مصرح بها؛ تم إخفاء الرقم {phone}")
                db_exec(
                    "UPDATE numbers SET status = 'hidden' "
                    "WHERE id = ? AND status = 'available'", (number_id,))
                notify_inventory_admins(phone, "جلسة Telegram غير مصادق عليها")
                return
        except Exception as exc:
            print(f"الجلسة غير صالحة للرقم {phone}؛ تم إخفاؤه: {exc}")
            db_exec(
                "UPDATE numbers SET status = 'hidden' "
                "WHERE id = ? AND status = 'available'", (number_id,))
            notify_inventory_admins(phone, f"تعذر فحص جلسة Telegram: {exc}")
            return
        while listed_number_monitors.get(number_id, {}).get("active"):
            backup_session_file(session_name)
            row = db_exec("SELECT status FROM numbers WHERE id = ?", (number_id,), "one")
            if not row or row[0] != "available":
                break
            try:
                async with _listed_monitor_semaphore:
                    await ensure_telethon_connected(client)
                    auths = await client(GetAuthorizationsRequest())
                    current = [a for a in auths.authorizations if getattr(a, "current", False)]
                    if len(current) != 1:
                        print(f"تعذر تحديد جلسة البوت للرقم {phone}؛ أوقفنا المراقبة للحماية")
                    else:
                        for authorization in auths.authorizations:
                            if getattr(authorization, "current", False):
                                continue
                            session_hash = getattr(authorization, "hash", None)
                            if session_hash is None:
                                continue
                            try:
                                await client(ResetAuthorizationRequest(hash=session_hash))
                                print(f"تم طرد جلسة جديدة للرقم {phone}")
                            except Exception as exc:
                                print(f"تعذر طرد جلسة للرقم {phone}: {exc}")
                consecutive_failures = 0
            except Exception as exc:
                consecutive_failures += 1
                print(f"خطأ في مراقبة جلسات الرقم {phone}: {exc}")
                error_name = type(exc).__name__.lower()
                error_text = str(exc).lower()
                invalid_session = (
                    any(token in error_name for token in ("authkey", "sessionrevoked", "unauthorized"))
                    or any(token in error_text for token in ("auth key", "session revoked", "not authorized", "unauthorized"))
                )
                if invalid_session:
                    hide_invalid_telegram_number(phone)
                    break
            delay = LISTED_MONITOR_INTERVAL_SECONDS
            if consecutive_failures:
                delay = min(120, delay * (2 ** min(consecutive_failures, 3)))
            delay += random.uniform(0, 3)
            await asyncio.sleep(delay)
    finally:
        try:
            if client.is_connected():
                await safe_telethon_disconnect(client)
        except Exception as exc:
            print(f"تعذر فصل جلسة مراقبة الرقم {phone}: {exc}")
        listed_number_monitors.pop(number_id, None)


def start_listed_number_monitor(number_id, session_name, phone, client):
    return run_async(monitor_listed_number(number_id, session_name, phone, client))


def stop_listed_number_monitor(number_id):
    state = listed_number_monitors.pop(number_id, None)
    if not state:
        return False
    state["active"] = False
    client = state.get("client")
    if client:
        try:
            run_async(safe_telethon_disconnect(client))
        except Exception as exc:
            print(f"تعذر فصل مراقب الرقم {number_id}: {exc}")
    return True


async def restore_listed_number_monitors():
    """إعادة تشغيل مراقبة الأرقام المتاحة بعد إعادة تشغيل البوت."""
    rows = db_exec(
        "SELECT id, phone, session_file FROM numbers "
        "WHERE platform = 'telegram' AND status = 'available' "
        "AND session_file IS NOT NULL AND session_file != ''",
        fetch="all") or []
    for number_id, phone, session_name in rows:
        session_name = resolve_session_name(session_name)
        if not (os.path.exists(str(session_name)) or os.path.exists(f"{session_name}.session")):
            recovered = restore_session_backup(session_name)
            if recovered:
                session_name = recovered
                db_exec("UPDATE numbers SET session_file = ? WHERE id = ?", (session_name, number_id))
            else:
                print(f"ملف جلسة الرقم {phone} غير موجود؛ أبقينا السجل دون حذف أو تغيير")
                notify_inventory_admins(phone, "ملف جلسة Telegram غير موجود؛ لم يتم حذف السجل")
                continue
        client = TelegramClient(session_name, API_ID, API_HASH, loop=_telethon_loop)
        start_listed_number_monitor(number_id, session_name, phone, client)
        await asyncio.sleep(LISTED_MONITOR_START_SPACING_SECONDS)
    if rows:
        print(f"تمت استعادة مراقبة {len(rows)} رقم معروض للبيع")

def release_purchased_telegram_session(call, number_id):
    """إنهاء مراقبة المشتري وحذف جلسة الرقم نهائياً بعد التسليم."""
    row = db_exec(
        "SELECT n.phone, n.session_file, c.name FROM numbers n "
        "LEFT JOIN number_categories c ON c.id = n.category_id "
        "WHERE n.id = ? AND n.buyer_id = ? AND n.platform = 'telegram' AND n.status = 'sold'",
        (number_id, call.from_user.id), "one")
    if not row:
        safe_answer_callback_query(call.id, "لا يمكن تسليم هذه الجلسة", show_alert=True)
        return

    phone, session_name, category_name = row
    imported_row = db_exec(
        "SELECT id, source_path FROM imported_sessions "
        "WHERE listed_number_id = ? OR session_file = ? LIMIT 1",
        (number_id, session_name), "one")
    try:
        stop_otp_monitor(call.from_user.id, session_name=session_name, phone=phone)
    except Exception as exc:
        bot.answer_callback_query(
            call.id,
            "تعذر فصل جلسة البوت، لم يتم تسليم الرقم بعد.",
            show_alert=True)
        print(f"تعذر إيقاف مراقبة الجلسة قبل التسليم: {exc}")
        return
    cleanup_succeeded = cleanup_imported_session_files(
        session_name, imported_row[1] if imported_row else None)
    if not cleanup_succeeded:
        print(
            f"تعذر حذف بعض ملفات جلسة الرقم {phone} بعد التسليم؛ "
            "سيتم إكمال التسليم وإزالة ارتباط الجلسة من قاعدة البيانات.")
    db_exec("UPDATE numbers SET session_file = NULL WHERE id = ?", (number_id,))
    if imported_row:
        db_exec("DELETE FROM imported_sessions WHERE id = ?", (imported_row[0],))
    safe_answer_callback_query(call.id, "تم تسجيل الخروج وحذف جلسة البوت فوراً")
    safe_edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=("<b>تم تسليم الرقم بنجاح</b>\n\n"
              f"<b>الرقم:</b> <code>{html_escape(str(phone))}</code>\n\n"
              + "تم فصل الجلسة وحذف ملفاتها من البوت.\n"
              + "أصبحت الجلسة تحت مسؤوليتك الآن."))

# ================== فحص الرقم الشامل ==================
async def check_official_spambot(client):
    """فحص حالة تقييد الرسائل عبر SpamBot الرسمي، مع رفض النتائج غير المفهومة."""
    try:
        async with client.conversation("@SpamBot", timeout=20) as conversation:
            await conversation.send_message("/start")
            response = await conversation.get_response()
        text = (response.raw_text or "").strip().lower()
        if not text:
            return None, False
        # نطابق عبارات الحالة نفسها فقط؛ لا نستخدم كلمات عامة مثل spam أو limited
        # لأنها قد تظهر في شرح SpamBot حتى عندما يكون الحساب سليماً.
        unrestricted_markers = (
            "good news", "no limits", "no limitations", "no restrictions",
            "your account is free", "account is not limited", "account isn't limited",
            "لا توجد قيود", "لا يوجد أي قيد", "لا توجد أي قيود",
            "حسابك غير مقيّد", "حسابك غير مقيد", "لا قيود على حسابك",
        )
        restricted_markers = (
            "unfortunately", "your account is limited", "your account is restricted",
            "your account has been limited", "account is currently limited",
            "للأسف", "حسابك مقيّد", "حسابك مقيد", "تم تقييد حسابك",
            "حسابك محدود", "تم وضع قيود على حسابك",
        )
        if any(marker in text for marker in unrestricted_markers):
            return False, True
        if any(marker in text for marker in restricted_markers):
            return True, True
        print(f"رد SpamBot غير معروف: {response.raw_text[:500]}")
        return None, False
    except Exception as exc:
        print(f"تعذر فحص SpamBot الرسمي: {exc}")
        return None, False


async def analyze_telegram_account(client, phone):
    """فحص شامل ودقيق لحساب Telegram"""
    result = {
        "phone": phone,
        "country": "غير معروف",
        "country_emoji": None,
        "is_scam": False,
        "is_fake_badge": False,
        "is_restricted": False,
        "is_premium": False,
        "has_2fa": False,
        "is_fresh": False,
        "is_used": False,
        "is_spam": False,
        "spam_checked": False,
        "first_name": "",
        "last_name": "",
        "username": "",
        "user_id": None,
        "dc_id": None,
        "photo_count": 0,
        "session_count": 0,
        "current_session_count": 0,
        "current_session_ok": False,
        "authorized": False,
        "account_phone": "",
        "session_check_ok": False,
        "can_sell": False,
        "blockers": [],
        "estimated_price": SELL_NUMBER_FIXED_PRICE,
        "price_breakdown": ["السعر الثابت لجميع الأرقام: 0.3$"],
        "warnings": [],
        "positives": []
    }

    try:
        me = await client.get_me()
        if not me:
            raise RuntimeError("تعذر الحصول على بيانات الحساب")
        result["authorized"] = True
        result["account_phone"] = f"+{getattr(me, 'phone', '')}" if getattr(me, "phone", None) else ""
        result["user_id"] = me.id
        result["first_name"] = me.first_name or ""
        result["last_name"] = me.last_name or ""
        result["username"] = me.username or ""
        result["is_premium"] = bool(getattr(me, "premium", False))
        result["is_scam"] = bool(getattr(me, "scam", False))
        result["is_fake_badge"] = bool(getattr(me, "fake", False))
        result["is_restricted"] = bool(getattr(me, "restricted", False))

        countries = detect_country(phone)
        if len(countries or []) == 1:
            result["country"] = countries[0][0]
            result["country_emoji"] = countries[0][1]
        elif countries:
            result["country"] = " / ".join(country[0] for country in countries)
            result["warnings"].append("مقدمة الرقم مشتركة بين أكثر من دولة")

        # 2FA
        try:
            from telethon.tl.functions.account import GetPasswordRequest
            pwd = await client(GetPasswordRequest())
            result["has_2fa"] = bool(getattr(pwd, "has_password", False))
        except Exception:
            pass

        # DC
        try:
            from telethon.tl.functions.help import GetConfigRequest
            config = await client(GetConfigRequest())
            result["dc_id"] = getattr(config, "this_dc", None)
        except Exception:
            pass

        # الصور الشخصية
        try:
            photos = await client.get_profile_photos("me", limit=10)
            result["photo_count"] = len(photos)
        except Exception:
            pass

        # الجلسات النشطة
        try:
            from telethon.tl.functions.account import GetAuthorizationsRequest
            auths = await client(GetAuthorizationsRequest())
            # يجب أن تكون جلسة البوت الحالية هي الجلسة الوحيدة في الحساب.
            authorizations = list(getattr(auths, "authorizations", []) or [])
            current = [a for a in authorizations if bool(getattr(a, "current", False))]
            result["session_count"] = len(authorizations)
            result["current_session_count"] = len(current)
            result["current_session_ok"] = len(current) == 1
            result["session_check_ok"] = True
        except Exception as exc:
            # عدم القدرة على التحقق لا يعني عدم وجود جلسات؛ لذلك نمنع البيع لاحقاً.
            result["warnings"].append("تعذر التحقق من جميع جلسات الحساب")
            print(f"تعذر فحص جلسات الحساب: {exc}")

        spam_result, spam_checked = await check_official_spambot(client)
        result["spam_checked"] = spam_checked
        if spam_checked:
            result["is_spam"] = bool(spam_result)
        else:
            result["warnings"].append("تعذر الحصول على نتيجة مؤكدة من SpamBot الرسمي")

        normalized_input = re.sub(r"[^0-9]", "", str(phone or ""))
        normalized_account = re.sub(r"[^0-9]", "", result["account_phone"])
        phone_matches = bool(normalized_input and normalized_account and normalized_input == normalized_account)
        if not phone_matches:
            result["blockers"].append("رقم الحساب لا يطابق الرقم المُدخل")
        if not result["authorized"]:
            result["blockers"].append("الجلسة غير مصادق عليها")
        if not result["session_check_ok"]:
            result["blockers"].append("تعذر التحقق من الجلسات")
        elif result["session_count"] != 1 or not result["current_session_ok"]:
            result["blockers"].append("يجب أن تكون جلسة البوت هي الجلسة الوحيدة النشطة")
        if result["is_scam"] or result["is_fake_badge"] or result["is_restricted"]:
            result["blockers"].append("الحساب يحمل حالة غير مقبولة للبيع")
        # نتيجة SpamBot تحذيرية فقط حسب إعدادات المتجر، ولا تمنع العرض للبيع.
        # تبقى حالة الجلسة والرقم والمصادقة والجلسات الأخرى شروطاً مانعة.
        if not result["spam_checked"]:
            result["warnings"].append("تعذر التحقق من SpamBot؛ تم السماح بالعرض مع تحذير")
        elif result["is_spam"]:
            result["warnings"].append("SpamBot يذكر وجود تقييد على الرسائل؛ تم السماح بالعرض")
        result["can_sell"] = not result["blockers"]
        if result["can_sell"] and result["photo_count"] == 0 and not result["username"]:
            result["is_fresh"] = True
            result["positives"].append("حساب جديد ونظيف")
        elif result["session_check_ok"] and result["session_count"] > 1:
            result["is_used"] = True
            result["warnings"].append(
                f"الحساب لديه {result['session_count']} جلسات؛ يجب إبقاء جلسة البوت فقط")

        if result["is_scam"]:
            result["warnings"].append("الحساب مصنف كمحتال (Scam)")
        if result["is_fake_badge"]:
            result["warnings"].append("الحساب لديه شارة مزيفة")
        if result["is_restricted"]:
            result["warnings"].append("الحساب مقيد")
        if result["is_spam"]:
            result["warnings"].append("الحساب مصنف كـ سبام (لا يمكنه إرسال الرسائل)")
        if result["is_premium"]:
            result["positives"].append("حساب Premium")
        if result["has_2fa"]:
            result["positives"].append("يحتوي على تحقق بخطوتين")
        if result["username"]:
            result["positives"].append(f"لديه معرف: @{result['username']}")
        if result["photo_count"] > 0:
            result["positives"].append(f"لديه {result['photo_count']} صورة شخصية")
        if result["spam_checked"] and not result["is_spam"]:
            result["positives"].append("تم التحقق: الحساب غير سبام")

        # السعر الثابت للجميع
        result["estimated_price"] = SELL_NUMBER_FIXED_PRICE
        result["price_breakdown"] = ["السعر الثابت لجميع الأرقام: 0.3$"]

    except Exception as e:
        result["warnings"].append(f"خطأ في الفحص: {str(e)}")

    return result


def format_analysis_report(analysis, user_id=None):
    """تنسيق تقرير الفحص الشامل في رسالة واحدة"""
    lines = []
    lines.append("<b>تقرير فحص الرقم الشامل</b>")
    lines.append("━━━━━━━━━━━━━━━━━━━━")
    lines.append("")

    country_emoji = ""
    if analysis.get("country_emoji"):
        country_emoji = f"<tg-emoji emoji-id='{analysis['country_emoji']}'></tg-emoji> "

    lines.append(f"<b>الرقم:</b> <code>{html_escape(analysis['phone'])}</code>")
    lines.append(f"<b>الدولة:</b> {country_emoji}{html_escape(analysis['country'])}")
    lines.append(f"<b>الأيدي:</b> <code>{analysis.get('user_id', 'غير معروف')}</code>")

    if analysis.get("first_name"):
        full_name = html_escape(analysis['first_name'])
        if analysis.get("last_name"):
            full_name += f" {html_escape(analysis['last_name'])}"
        lines.append(f"<b>الاسم:</b> {full_name}")
    if analysis.get("username"):
        lines.append(f"<b>المعرف:</b> @{html_escape(analysis['username'])}")

    lines.append("")
    lines.append("<b>الفحص الأمني:</b>")
    lines.append(f"├ Premium: {'نعم' if analysis['is_premium'] else 'لا'}")
    lines.append(f"├ 2FA: {'نعم' if analysis['has_2fa'] else 'لا'}")
    lines.append(f"├ صورة شخصية: {'نعم' if analysis['photo_count'] > 0 else 'لا'}")
    spam_label = "مرفوض في اختبار الإرسال" if analysis["is_spam"] else "اجتاز اختبار الإرسال"
    if not analysis.get("spam_checked"):
        spam_label = "تعذر التحقق"
    lines.append(f"├ سبام/اختبار الإرسال: {spam_label}")
    lines.append(f"├ شارة مزيفة: {'نعم' if analysis['is_fake_badge'] else 'لا'}")
    lines.append(f"├ مقيد: {'نعم' if analysis['is_restricted'] else 'لا'}")
    lines.append(f"└ جلسات نشطة: <code>{analysis['session_count']}</code>")

    if analysis.get("positives"):
        lines.append("")
        lines.append("<b>المميزات:</b>")
        for pos in analysis["positives"]:
            lines.append(f"✓ {html_escape(pos)}")

    if analysis.get("warnings"):
        lines.append("")
        lines.append("<b>التحذيرات:</b>")
        for warn in analysis["warnings"]:
            lines.append(f"! {html_escape(warn)}")

    lines.append("")
    shown_price = format_user_money(user_id, analysis['estimated_price']) if user_id else f"{format_money(analysis['estimated_price'])}$"
    lines.append(f"<b>السعر:</b> <code>{shown_price}</code>")

    lines.append("")
    lines.append("━━━━━━━━━━━━━━━━━━━━")
    lines.append("<b>قبل تأكيد البيع يجب عليك:</b>")
    lines.append("1. الخروج من جميع الجلسات النشطة على الرقم")
    lines.append("2. إبقاء جلسة البوت فقط")
    lines.append("3. عدم تسجيل الدخول للرقم مرة أخرى بعد البيع")
    lines.append("")

    return "\n".join(lines)


# ================== تسجيل دخول رقم البيع ==================
async def start_sell_session(chat_id, phone):
    """بدء تسجيل دخول رقم للبيع"""
    session_name = os.path.join(SESSIONS_DIR, f"sell_{phone.replace('+','').replace(' ','')}")
    client = TelegramClient(session_name, API_ID, API_HASH, loop=_telethon_loop)
    try:
        sent = await send_login_code_with_retry(client, phone)
        secure_session_file(session_name)
        st = user_states.get(chat_id, {})
        st["client"] = client
        st["session_name"] = session_name
        st["phone_code_hash"] = sent.phone_code_hash
        user_states[chat_id] = st
        db_exec(
            "UPDATE sell_requests SET status = 'cancelled' "
            "WHERE user_id = ? AND phone = ? AND status IN ('pending', 'review')",
            (chat_id, phone))
        db_exec(
            "INSERT INTO sell_requests "
            "(user_id, phone, suggested_price, status, session_file) "
            "VALUES (?, ?, ?, 'pending', ?)",
            (chat_id, phone, SELL_NUMBER_FIXED_PRICE, session_name))
        bot.send_message(
            chat_id,
            f"<b>تم إرسال الكود إلى {phone}</b>\n\n"
            "<b>أرسل الكود هنا:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء", callback_data="back_main", style="danger")))
    except Exception as e:
        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass
        cleanup_session_files(session_name)
        user_states.pop(chat_id, None)
        bot.send_message(
            chat_id,
            f"<b>فشل تسجيل الدخول: {html_escape(str(e))}</b>\n\n"
            "تأكد من صحة الرقم وحاول مرة أخرى.",
            reply_markup=main_menu())


async def sell_sign_in_code(chat_id, code):
    """تأكيد كود الدخول لرقم البيع"""
    st = user_states.get(chat_id, {})
    if (st.get("step") != "sell_number_code" or not st.get("client") or
            not st.get("phone") or not st.get("phone_code_hash")):
        user_states.pop(chat_id, None)
        bot.send_message(
            chat_id,
            "<b>انتهت جلسة بيع الرقم.</b> اضغط «بيع رقم» وابدأ من جديد.",
            reply_markup=main_menu())
        return
    try:
        await ensure_telethon_connected(st["client"])
        await st["client"].sign_in(
            phone=st.get("phone"),
            code=code,
            phone_code_hash=st["phone_code_hash"])
    except errors.SessionPasswordNeededError:
        st["step"] = "sell_number_2fa"
        user_states[chat_id] = st
        bot.send_message(
            chat_id,
            "<b>الرقم محمي بتحقق بخطوتين.</b>\n\n"
            "<b>أرسل كلمة المرور:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء", callback_data="back_main", style="danger")))
        return
    except Exception as e:
        cleanup_session_files(st.get("session_name"))
        try:
            await safe_telethon_disconnect(st.get("client"))
        except Exception:
            pass
        user_states.pop(chat_id, None)
        bot.send_message(
            chat_id,
            f"<b>فشل تسجيل الدخول: {html_escape(str(e))}</b>",
            reply_markup=main_menu())
        return
    await sell_finish_signin(chat_id)


async def sell_sign_in_2fa(chat_id, password):
    """تأكيد التحقق بخطوتين لرقم البيع"""
    st = user_states.get(chat_id, {})
    if (st.get("step") != "sell_number_2fa" or not st.get("client") or
            not str(password or "").strip()):
        user_states.pop(chat_id, None)
        bot.send_message(
            chat_id,
            "<b>انتهت جلسة التحقق.</b> اضغط «بيع رقم» وابدأ من جديد.",
            reply_markup=main_menu())
        return
    try:
        await ensure_telethon_connected(st["client"])
        await st["client"].sign_in(password=password)
        st["password"] = password
        user_states[chat_id] = st
        await sell_finish_signin(chat_id)
    except Exception as e:
        cleanup_session_files(st.get("session_name"))
        try:
            await safe_telethon_disconnect(st.get("client"))
        except Exception:
            pass
        user_states.pop(chat_id, None)
        bot.send_message(
            chat_id,
            f"<b>فشل التحقق بخطوتين: {html_escape(str(e))}</b>",
            reply_markup=main_menu())


async def sell_finish_signin(chat_id):
    """إكمال تسجيل الدخول وفحص الحساب ثم عرضه للبيع تلقائياً."""
    st = user_states.get(chat_id, {})
    client = st.get("client")
    phone = st.get("phone")
    if not client or not phone:
        user_states.pop(chat_id, None)
        bot.send_message(
            chat_id,
            "<b>تعذر إكمال بيع الرقم لأن جلسة الدخول انتهت.</b> حاول من زر «بيع رقم» مرة أخرى.",
            reply_markup=main_menu())
        return

    bot.send_message(
        chat_id,
        "<b>جاري فحص الرقم بالكامل...</b>\n\n"
        "قد يستغرق الفحص دقيقة واحدة...",
        reply_markup=None)

    try:
        analysis = await analyze_telegram_account(client, phone)
        st["analysis"] = analysis
        st["step"] = "sell_number_final"
        st["chat_id"] = chat_id
        st["user_id"] = chat_id
        user_states[chat_id] = st

        bot.send_message(
            chat_id,
            "<b>تم فحص الرقم بنجاح.</b>\n\n"
            "جاري التأكد من خروج كل الجلسات الأخرى، وبعدها سيتم عرضه للبيع تلقائياً "
            "في قسم Telegram → مختـلط.")
        await complete_sell_confirmation(None, phone, st, automatic=True)

    except Exception as e:
        cleanup_session_files(st.get("session_name"))
        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass
        user_states.pop(chat_id, None)
        bot.send_message(
            chat_id,
            f"<b>فشل فحص الرقم: {html_escape(str(e))}</b>",
            reply_markup=main_menu())


async def complete_sell_confirmation(call, phone, state, automatic=False):
    """إعادة فحص الجلسات ثم إدراج الرقم فقط إذا كانت جلسة البوت هي الوحيدة."""
    client = state.get("client")
    try:
        if not client:
            raise RuntimeError("جلسة البوت غير متاحة")
        await ensure_telethon_connected(client)
        from telethon.tl.functions.account import GetAuthorizationsRequest
        auths = await client(GetAuthorizationsRequest())
        session_count = len(auths.authorizations)
    except Exception as exc:
        print(f"تعذر إعادة التحقق من جلسات البيع: {exc}")
        if call:
            bot.answer_callback_query(
                call.id,
                "تعذر التحقق من الجلسات، لم يتم عرض الرقم للبيع. حاول مرة أخرى.",
                show_alert=True)
        else:
            bot.send_message(
                state.get("chat_id"),
                "<b>تعذر التحقق من الجلسات.</b> لم يتم عرض الرقم للبيع، حاول مرة أخرى.",
                reply_markup=main_menu())
        return

    if session_count != 1:
        text = (
            "<b>لم يتم عرض الرقم للبيع</b>\n\n"
            f"تم العثور على <code>{session_count}</code> جلسات نشطة.\n"
            "أغلق جميع الجلسات الأخرى من إعدادات Telegram، واترك جلسة البوت فقط، "
            "ثم أعد المحاولة.")
        if call:
            bot.answer_callback_query(
                call.id,
                f"لا يمكن عرض الرقم: يجب أن تكون جلسة واحدة فقط، والموجود حالياً {session_count}.",
                show_alert=True)
            safe_edit_message_text(
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                text=text,
                reply_markup=sell_recheck_markup(phone))
        else:
            bot.send_message(state.get("chat_id"), text, reply_markup=main_menu())
        return

    analysis = state.get("analysis", {})
    price = get_number_sell_price(phone)
    session_name = state.get("session_name")
    user_id = call.from_user.id if call else state.get("user_id")
    chat_id = call.message.chat.id if call else state.get("chat_id")
    if not session_name:
        if call:
            bot.answer_callback_query(
                call.id, "ملف جلسة الرقم غير موجود، لم يتم عرضه للبيع.", show_alert=True)
        else:
            bot.send_message(chat_id, "<b>ملف جلسة الرقم غير موجود، لم يتم عرضه للبيع.</b>", reply_markup=main_menu())
        return

    # Telethon ينشئ الملف بامتداد .session، بينما اسم الجلسة المخزن قد يكون
    # الاسم الأساسي فقط. نحتفظ بالمسار الأساسي حتى يستطيع Telethon فتحه بعد
    # إعادة تشغيل البوت، ونتأكد في نفس الوقت أن الملف موجود فعلاً.
    session_name = os.path.abspath(resolve_session_name(session_name))
    if not (os.path.isfile(session_name) or os.path.isfile(session_name + ".session")):
        if call:
            bot.answer_callback_query(
                call.id, "ملف جلسة الرقم غير موجود على الخادم، لم يتم عرضه للبيع.", show_alert=True)
        else:
            bot.send_message(chat_id, "<b>ملف جلسة الرقم غير موجود على الخادم، لم يتم عرضه للبيع.</b>", reply_markup=main_menu())
        return

    if listed_number_duplicate(phone, "telegram"):
        if call:
            bot.answer_callback_query(
                call.id,
                "هذا الرقم معروض للبيع بالفعل ولا يمكن تكراره.",
                show_alert=True)
        else:
            bot.send_message(chat_id, "<b>هذا الرقم معروض للبيع بالفعل ولا يمكن تكراره.</b>", reply_markup=main_menu())
        return

    try:
        category_id = ensure_mixed_telegram_category()
        # تأكيد أن القسم الذي سيُحفظ عليه الرقم هو قسم Telegram ظاهر للمستخدم.
        category_row = db_exec(
            "SELECT platform, is_visible FROM number_categories WHERE id = ?",
            (category_id,), "one")
        if not category_row or category_row[0] != "telegram":
            raise RuntimeError("قسم مختـلط غير صالح")
        if not category_row[1]:
            db_exec("UPDATE number_categories SET is_visible = 1 WHERE id = ?", (category_id,))

        db_exec(
            "INSERT INTO numbers "
            "(country_code, phone, platform, price, session_file, password, details, status, category_id, seller_id) "
            "VALUES (?, ?, 'telegram', ?, ?, ?, ?, 'available', ?, ?)",
            (
                analysis.get("country", "غير معروف"), phone, price,
                session_name, state.get("password", ""),
                "رقم مباع من مستخدم - تم اجتياز فحص الحساب",
                category_id, user_id))
    except Exception as exc:
        print(f"تعذر حفظ الرقم المباع {phone} في قسم مختـلط: {exc}")
        if call:
            bot.answer_callback_query(
                call.id,
                "تعذر حفظ الرقم في قسم مختـلط، لم يتم إكمال البيع.",
                show_alert=True)
        else:
            bot.send_message(chat_id, "<b>تعذر حفظ الرقم في قسم مختـلط، لم يتم إكمال البيع.</b>", reply_markup=main_menu())
        return

    number_row = db_exec(
        "SELECT id FROM numbers WHERE phone = ? AND seller_id = ? AND status = 'available' "
        "ORDER BY id DESC LIMIT 1",
        (phone, user_id), "one")
    if not number_row:
        raise RuntimeError("تعذر تحديد الرقم بعد إضافته إلى المخزون")
    start_listed_number_monitor(
        number_row[0], session_name, phone, state.get("client"))
    db_exec(
        "UPDATE sell_requests SET status = 'listed', number_id = ?, session_file = ? "
        "WHERE user_id = ? AND phone = ? AND status = 'pending' "
        "ORDER BY id DESC LIMIT 1",
        (number_row[0], session_name, user_id, phone))
    notify_seller_listing_channel(number_row[0], user_id)

    user_states.pop(chat_id, None)
    success_text = (
            "<b>تم عرض الرقم للبيع بنجاح</b>\n\n"
            f"<b>الرقم:</b> <code>{html_escape(phone)}</code>\n"
            f"<b>السعر:</b> <code>{format_user_money(user_id, price)}</code>\n"
            "<b>القسم:</b> Telegram → مختـلط\n"
            f"<b>ملف الجلسة:</b> <code>{html_escape(session_name)}</code>\n"
            "<b>الحالة:</b> متاح للبيع\n\n"
            "سيتم إشعارك فوراً عند بيع الرقم، وسيتم إضافة المبلغ إلى أرباحك المنفصلة.")
    if call:
        safe_answer_callback_query(call.id, "تم التأكد من الجلسات وتجهيز الرقم للبيع")
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=success_text,
            reply_markup=types.InlineKeyboardMarkup(row_width=1).row(
                types.InlineKeyboardButton(
                    "أرقامي المُباعة",
                    url=seller_page_url(user_id),
                    style="primary"),
                types.InlineKeyboardButton(
                    "العودة للقائمة الرئيسية",
                    callback_data="back_main",
                    style="primary",
                    icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)))
    else:
        bot.send_message(
            chat_id,
            success_text,
            reply_markup=types.InlineKeyboardMarkup(row_width=1).row(
                types.InlineKeyboardButton(
                    "أرقامي المُباعة",
                    url=seller_page_url(user_id),
                    style="primary"),
                types.InlineKeyboardButton(
                    "العودة للقائمة الرئيسية",
                    callback_data="back_main",
                    style="primary",
                    icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)))


def sell_recheck_markup(phone):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton(
            "إعاده التحقق", callback_data=f"sell_recheck_{phone}", style="primary"),
        types.InlineKeyboardButton(
            "إلغاء البيع", callback_data=f"sell_final_cancel_{phone}", style="danger"))
    return markup


def sell_final_markup(phone):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton(
            "تأكيد البيع", callback_data=f"sell_final_confirm_{phone}", style="success"),
        types.InlineKeyboardButton(
            "إلغاء البيع", callback_data=f"sell_final_cancel_{phone}", style="danger"))
    markup.row(
        types.InlineKeyboardButton(
            "إعاده التحقق", callback_data=f"sell_recheck_{phone}", style="primary"))
    return markup


async def recheck_sell_account(call, phone, state):
    """إعادة فحص الحساب نفسه دون حذفه أو إنشاء رقم جديد عند حدوث خطأ مؤقت."""
    client = state.get("client")
    try:
        if not client:
            raise RuntimeError("جلسة البوت غير متاحة")
        await ensure_telethon_connected(client)
        analysis = await analyze_telegram_account(client, phone)
        state["analysis"] = analysis
        state["step"] = "sell_number_final"
        user_states[call.message.chat.id] = state
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=format_analysis_report(analysis, call.from_user.id),
            reply_markup=sell_final_markup(phone))
        safe_answer_callback_query(call.id, "تمت إعادة التحقق من الحساب")
    except Exception as exc:
        print(f"تعذر إعادة فحص الحساب {phone}: {exc}")
        bot.answer_callback_query(
            call.id,
            "تعذر إعادة التحقق مؤقتاً، لم يتم حذف الحساب. حاول مرة أخرى.",
            show_alert=True)


# ================== القائمة الرئيسية ==================
# ================== دوال الجلسات المستوردة ==================

def _safe_session_name(path, fallback="session"):
    name = os.path.basename(str(path).rstrip(os.sep))
    name = os.path.splitext(name)[0] or fallback
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)[:80] or fallback


def _session_entry(path, fmt=None):
    path = os.path.abspath(str(path))
    return {
        "session_name": _safe_session_name(path),
        "session_path": path,
        "json_path": path if str(path).lower().endswith(".json") else None,
        "format": fmt or "auto",
    }

def _materialize_zip_session(session_path, extract_dir):
    """نقل ملف session الخام خارج مجلد الاستخراج قبل حذفه."""
    source = os.path.abspath(str(session_path))
    root = os.path.abspath(str(extract_dir))
    try:
        if os.path.commonpath((source, root)) != root:
            return session_path
    except ValueError:
        return session_path
    actual = source if os.path.isfile(source) else (
        source + ".session" if os.path.isfile(source + ".session") else None)
    if not actual:
        return session_path
    managed = os.path.join(SESSIONS_DIR, f"imported_session_{secrets.token_hex(8)}.session")
    shutil.copy2(actual, managed)
    return managed


def extract_zip_sessions(zip_path, extract_dir):
    """استخراج آمن واكتشاف Telethon/Pyrogram/JSON/String Session/TData داخل ZIP."""
    sessions = []
    seen = set()
    try:
        extract_root = os.path.abspath(extract_dir)
        os.makedirs(extract_root, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            for member in zip_ref.infolist():
                member_name = member.filename.replace("\\", "/")
                if not member_name or member_name.startswith("__MACOSX/"):
                    continue
                member_path = os.path.abspath(os.path.join(extract_root, member_name))
                if os.path.commonpath((extract_root, member_path)) != extract_root:
                    raise ValueError("مسار غير آمن داخل ملف ZIP")
                if member.is_dir():
                    os.makedirs(member_path, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(member_path), exist_ok=True)
                with zip_ref.open(member, "r") as source, open(member_path, "wb") as target:
                    shutil.copyfileobj(source, target)

        for root, dirs, files in os.walk(extract_root):
            dirs[:] = [d for d in dirs if d not in ("__MACOSX", ".git") and not d.startswith(".")]
            if os.path.basename(root).lower() in ("tdata", "telegram tdata", "telegram_desktop_tdata") and files:
                key = os.path.realpath(root)
                if key not in seen:
                    sessions.append(_session_entry(root, "tdata")); seen.add(key)
            for filename in files:
                if filename.startswith(".") or filename.startswith("__MACOSX"):
                    continue
                full = os.path.join(root, filename)
                lower = filename.lower()
                if lower.endswith((".session", ".sqlite", ".db", ".json", ".txt", ".string", ".sessionstring")):
                    if lower.endswith(".json") and os.path.isfile(os.path.splitext(full)[0] + ".session"):
                        continue
                    key = os.path.realpath(full)
                    if key not in seen:
                        sessions.append(_session_entry(full)); seen.add(key)
        return sessions
    except Exception as exc:
        print(f"خطأ في استخراج ZIP: {exc}")
        return []


async def convert_tdata_to_session(tdata_path):
    output_path = os.path.join(SESSIONS_DIR, f"tdata_import_{secrets.token_hex(8)}")
    try:
        from opentele.td import TDesktop
        from opentele.api import API, CreateNewSession
        tdesktop = TDesktop(basePath=tdata_path)
        if not tdesktop.isLoaded() or not tdesktop.accountsCount:
            raise RuntimeError("ملف TData فارغ أو غير صالح")
        await tdesktop.ToTelethon(session=output_path, flag=CreateNewSession,
                                  api=API.TelegramDesktop)
        return output_path
    except ImportError as exc:
        raise RuntimeError("دعم TData يحتاج مكتبة opentele") from exc


def _decode_auth_key(value):
    if isinstance(value, list):
        value = bytes(int(x) & 255 for x in value)
    elif isinstance(value, dict):
        value = value.get("data") or value.get("bytes") or value.get("value")
    if isinstance(value, str):
        raw = value.strip()
        try:
            value = base64.b64decode(raw, validate=True)
        except (ValueError, binascii.Error):
            try:
                value = bytes.fromhex(raw.replace(" ", ""))
            except ValueError:
                value = raw.encode("latin1")
    if not isinstance(value, (bytes, bytearray)) or len(value) != 256:
        raise RuntimeError("auth_key غير صالح: يجب أن يكون 256 بايت")
    return bytes(value)


def _create_telethon_session_from_auth(output_path, dc_id, auth_key, api_id=None):
    from telethon.sessions import SQLiteSession
    from telethon.crypto import AuthKey
    dc_id = int(dc_id or 2)
    dc_addresses = {1: "149.154.175.53", 2: "149.154.167.51",
                    3: "149.154.175.100", 4: "149.154.167.91",
                    5: "91.108.56.130"}
    session = SQLiteSession(output_path)
    session.set_dc(dc_id, dc_addresses.get(dc_id, dc_addresses[2]), 443)
    session.auth_key = AuthKey(_decode_auth_key(auth_key))
    session.save()
    return output_path


def _json_session_to_file(json_path):
    with open(json_path, "r", encoding="utf-8-sig") as stream:
        metadata = json.load(stream)
    string_value = (metadata.get("string_session") or metadata.get("session_string")
                    or metadata.get("telethon_string") or metadata.get("string"))
    if isinstance(string_value, str) and len(string_value.strip()) >= 20:
        from telethon.sessions import StringSession
        from telethon.sessions import SQLiteSession
        from telethon.crypto import AuthKey
        source = StringSession(string_value.strip())
        output = os.path.join(SESSIONS_DIR, f"json_import_{secrets.token_hex(8)}")
        target = SQLiteSession(output)
        target.set_dc(source.dc_id, source.server_address, source.port)
        if source.auth_key:
            target.auth_key = AuthKey(source.auth_key.key)
        target.save()
        return output
    auth_key = metadata.get("auth_key") or metadata.get("authKey")
    if auth_key is None:
        raise RuntimeError("JSON لا يحتوي string_session أو auth_key")
    output = os.path.join(SESSIONS_DIR, f"json_import_{secrets.token_hex(8)}")
    return _create_telethon_session_from_auth(output, metadata.get("dc_id") or metadata.get("dc") or 2, auth_key)


def _text_to_session(text_path):
    with open(text_path, "r", encoding="utf-8-sig") as stream:
        value = stream.read().strip()
    if not value:
        raise RuntimeError("ملف String Session فارغ")
    from telethon.sessions import StringSession, SQLiteSession
    from telethon.crypto import AuthKey
    source = StringSession(value)
    output = os.path.join(SESSIONS_DIR, f"string_import_{secrets.token_hex(8)}")
    target = SQLiteSession(output)
    target.set_dc(source.dc_id, source.server_address, source.port)
    if source.auth_key:
        target.auth_key = AuthKey(source.auth_key.key)
    target.save()
    return output


def repair_telethon_session_file(session_path):
    """تحقق/تحويل غير هدّام: يعيد مسار جلسة Telethon قابلة للفتح أو يرفع سبباً واضحاً."""
    path = str(session_path)
    if os.path.isdir(path):
        raise RuntimeError("المسار مجلد TData ويجب تحويله أولاً")
    if not os.path.isfile(path):
        if os.path.isfile(path + ".session"):
            path += ".session"
        else:
            raise RuntimeError("ملف الجلسة غير موجود")
    with open(path, "rb") as stream:
        if stream.read(16) != b"SQLite format 3\x00":
            raise RuntimeError("الملف ليس SQLite session صالحاً")
    conn = sqlite3.connect(path, timeout=10)
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        columns = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
        if "sessions" not in tables:
            raise RuntimeError("قاعدة الجلسة لا تحتوي جدول sessions")
        if {"dc_id", "server_address", "auth_key"}.issubset(columns):
            row = conn.execute("SELECT auth_key FROM sessions LIMIT 1").fetchone()
            if not row or not row[0]:
                raise RuntimeError("جلسة Telethon بلا auth_key")
            return path
        if {"dc_id", "auth_key"}.issubset(columns):
            row = conn.execute("SELECT dc_id, auth_key FROM sessions LIMIT 1").fetchone()
            if not row or not row[1]:
                raise RuntimeError("جلسة Pyrogram بلا auth_key")
            output = os.path.join(SESSIONS_DIR, f"pyrogram_import_{secrets.token_hex(8)}")
            return _create_telethon_session_from_auth(output, row[0], row[1])
        raise RuntimeError("مخطط SQLite غير معروف (ليست Telethon أو Pyrogram)")
    finally:
        conn.close()


async def import_session_account(session_path, json_path=None):
    result = {"phone": None, "country": "غير معروف", "country_emoji": None,
              "account_name": None, "account_username": None, "account_id": None,
              "is_authorized": False, "session_client": None, "session_path": session_path,
              "source_path": json_path or session_path, "error": None}
    try:
        effective_path = str(session_path)
        lower = effective_path.lower()
        if os.path.isdir(effective_path):
            effective_path = await convert_tdata_to_session(effective_path)
        elif lower.endswith(".json"):
            sibling = os.path.splitext(effective_path)[0] + ".session"
            effective_path = repair_telethon_session_file(sibling) if os.path.isfile(sibling) else _json_session_to_file(effective_path)
        elif lower.endswith((".txt", ".string", ".sessionstring")):
            effective_path = _text_to_session(effective_path)
        else:
            effective_path = repair_telethon_session_file(effective_path)
        result["session_path"] = effective_path
        client = TelegramClient(effective_path, API_ID, API_HASH, loop=_telethon_loop)
        await ensure_telethon_connected(client)
        if not await client.is_user_authorized():
            await safe_telethon_disconnect(client)
            raise RuntimeError("الجلسة غير مصادق عليها أو منتهية")
        me = await client.get_me()
        result.update({"is_authorized": True, "account_id": me.id,
                       "account_name": f"{me.first_name or ''} {me.last_name or ''}".strip() or "غير معروف",
                       "account_username": me.username or "لا يوجد",
                       "phone": f"+{me.phone}" if getattr(me, "phone", None) else None,
                       "session_path": effective_path, "session_client": client})
        if result["phone"]:
            countries = detect_country(result["phone"])
            if countries:
                result["country"], result["country_emoji"] = countries[0][0], countries[0][1]
        return result
    except Exception as exc:
        result["error"] = str(exc)
        print(f"خطأ في استيراد الجلسة {session_path}: {exc}")
        return result


async def monitor_imported_session(session_id, session_path):
    """مراقبة قوية ومستمرة لجلسة مستوردة والتقاط أكواد Telegram فوراً."""
    last_code = None
    retry_delay = 2
    while True:
        state_row = db_exec(
            "SELECT user_id, phone, status, monitor_active FROM imported_sessions WHERE id = ?",
            (session_id,), "one")
        if not state_row or state_row[2] != "active":
            break
        client = None
        try:
            recovered = restore_session_backup(session_path)
            if recovered:
                session_path = recovered
                db_exec("UPDATE imported_sessions SET session_file = ? WHERE id = ?",
                        (session_path, session_id))
            elif not (os.path.isfile(str(resolve_session_name(session_path)))
                      or os.path.isfile(f"{resolve_session_name(session_path)}.session")):
                db_exec("UPDATE imported_sessions SET monitor_active = 0 WHERE id = ?", (session_id,))
                break
            client = TelegramClient(session_path, API_ID, API_HASH, loop=_telethon_loop)
            await ensure_telethon_connected(client, attempts=5)
            if not await client.is_user_authorized():
                db_exec("UPDATE imported_sessions SET monitor_active = 0 WHERE id = ?", (session_id,))
                break

            @client.on(events.NewMessage(incoming=True))
            async def otp_handler(event):
                nonlocal last_code
                try:
                    text = (getattr(event.message, "raw_text", None)
                            or getattr(event.message, "message", None)
                            or getattr(event.message, "text", None) or "")
                    text = str(text).strip()
                    if not text:
                        return
                    sender = await event.get_sender()
                    event_sender_id = int(getattr(event, "sender_id", 0) or 0)
                    sender_id = int(getattr(sender, "id", 0) or 0) if sender else event_sender_id
                    sender_username = str(getattr(sender, "username", "") or "").lower().strip()
                    sender_name = str(getattr(sender, "first_name", "") or "").lower().strip()
                    sender_phone = str(getattr(sender, "phone", "") or "").replace(" ", "").strip()
                    # Telegram الرسمي: الحساب 777000، وتظهر بعض إشعاراته برقم الخدمة +42777.
                    is_telegram = (
                        event_sender_id == 777000
                        or sender_id == 777000
                        or sender_phone in {"42777", "+42777"}
                        or sender_username in {"telegram", "telegrambot"}
                        or sender_name in {"telegram", "telegram messenger"})
                    if not is_telegram:
                        return
                    normalized = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
                    # يدعم 12345 و123456 وكذلك الصيغة المفصولة بمسافة مثل 123 45.
                    compact = re.sub(r"(?<=\d)[ .-]+(?=\d)", "", normalized)
                    codes = re.findall(r"(?<!\d)\d{5,6}(?!\d)", compact)
                    if not codes:
                        return
                    code = codes[0]
                    code_key = f"{event.chat_id}:{code}"
                    if code_key == last_code:
                        return
                    last_code = code_key
                    row = db_exec(
                        "SELECT user_id, phone FROM imported_sessions WHERE id = ?",
                        (session_id,), "one")
                    if not row:
                        return
                    owner_id, phone = row
                    bot.send_message(
                        owner_id,
                        "<b>🔐 كود تسجيل دخول جديد</b>\n\n"
                        f"<b>الرقم:</b> <code>{html_escape(str(phone or 'غير معروف'))}</code>\n"
                        f"<b>🔢 الكود:</b> <code>{html_escape(code)}</code>\n"
                        f"<b>🆔 الجلسة:</b> <code>{session_id}</code>\n\n"
                        "<i>تم التقاطه فوراً من Telegram الرسمي.</i>")
                except Exception as exc:
                    print(f"خطأ في التقاط كود الجلسة {session_id}: {exc}")

            imported_session_monitors[session_id] = client
            db_exec("UPDATE imported_sessions SET monitor_active = 1 WHERE id = ?", (session_id,))
            backup_session_file(session_path)
            retry_delay = 2
            print(f"بدء مراقبة الجلسة المستوردة #{session_id}")
            await client.run_until_disconnected()
        except Exception as exc:
            print(f"فشل اتصال مراقبة الجلسة {session_id}: {exc}")
        finally:
            if imported_session_monitors.get(session_id) is client:
                imported_session_monitors.pop(session_id, None)
            if client:
                try:
                    await safe_telethon_disconnect(client)
                except Exception:
                    pass
        state_row = db_exec(
            "SELECT status, monitor_active FROM imported_sessions WHERE id = ?",
            (session_id,), "one")
        if not state_row or state_row[0] != "active" or not state_row[1]:
            break
        await asyncio.sleep(retry_delay)
        retry_delay = min(retry_delay * 2, 30)
    db_exec("UPDATE imported_sessions SET monitor_active = 0 WHERE id = ?", (session_id,))


def start_imported_session_monitor(session_id, session_path):
    session_path = resolve_session_name(session_path)
    if not (os.path.isfile(str(session_path)) or os.path.isfile(f"{session_path}.session")):
        recovered = restore_session_backup(session_path)
        if recovered:
            session_path = recovered
            db_exec("UPDATE imported_sessions SET session_file = ? WHERE id = ?",
                    (session_path, session_id))
        else:
            db_exec("UPDATE imported_sessions SET monitor_active = 0 WHERE id = ?", (session_id,))
            return False
    existing = imported_session_monitors.get(session_id)
    if existing and existing.is_connected():
        return False
    run_async(monitor_imported_session(session_id, session_path))
    return True


async def stop_imported_session_monitor(session_id):
    client = imported_session_monitors.pop(session_id, None)
    if client:
        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass
    db_exec("UPDATE imported_sessions SET monitor_active = 0 WHERE id = ?", (session_id,))
    return True


async def restore_imported_sessions_monitors():
    rows = db_exec("SELECT id, session_file FROM imported_sessions WHERE status = 'active' AND monitor_active = 1", fetch="all") or []
    for session_id, session_path in rows:
        session_path = resolve_session_name(session_path)
        if not (os.path.isfile(str(session_path)) or os.path.isfile(f"{session_path}.session")):
            recovered = restore_session_backup(session_path)
            if recovered:
                session_path = recovered
                db_exec("UPDATE imported_sessions SET session_file = ? WHERE id = ?",
                        (session_path, session_id))
            else:
                db_exec("UPDATE imported_sessions SET monitor_active = 0 WHERE id = ?", (session_id,))
                print(f"ملف الجلسة المستوردة #{session_id} غير موجود ولا توجد نسخة احتياطية")
                continue
        start_imported_session_monitor(session_id, session_path)
    if rows:
        print(f"تمت استعادة مراقبة {len(rows)} جلسة مستوردة")


def imported_sessions_panel():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("إضافة ملفات الجلسات", callback_data="owner_sessions_add", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT),
        types.InlineKeyboardButton("الجلسات المضافة", callback_data="owner_sessions_list", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    markup.row(types.InlineKeyboardButton(
        "إنشاء نسخة احتياطية لكل الجلسات", callback_data="owner_sessions_backup_all", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    markup.row(types.InlineKeyboardButton(
        "رجوع إلى لوحة المالك", callback_data="owner_panel", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    return markup

COUNTRY_FLAGS = {
    "أمريكا": "🇺🇸", "كندا": "🇨🇦", "روسيا": "🇷🇺", "كازاخستان": "🇰🇿",
    "مصر": "🇪🇬", "بريطانيا": "🇬🇧", "ألمانيا": "🇩🇪", "فرنسا": "🇫🇷",
    "إيطاليا": "🇮🇹", "إسبانيا": "🇪🇸", "هولندا": "🇳🇱", "بلجيكا": "🇧🇪",
    "تركيا": "🇹🇷", "الهند": "🇮🇳", "الصين": "🇨🇳", "اليابان": "🇯🇵",
    "البرازيل": "🇧🇷", "المكسيك": "🇲🇽", "أستراليا": "🇦🇺", "جنوب أفريقيا": "🇿🇦",
    "السعودية": "🇸🇦", "الإمارات": "🇦🇪", "الكويت": "🇰🇼", "قطر": "🇶🇦",
    "الأردن": "🇯🇴", "العراق": "🇮🇶", "لبنان": "🇱🇧", "المغرب": "🇲🇦",
    "الجزائر": "🇩🇿", "تونس": "🇹🇳", "ليبيا": "🇱🇾", "السودان": "🇸🇩",
    "اليمن": "🇾🇪", "عمان": "🇴🇲", "البحرين": "🇧🇭", "فلسطين": "🇵🇸",
}


def session_country_flag(country):
    return COUNTRY_FLAGS.get(str(country or ""), "")


def session_country_badge(country):
    # النص داخل أزرار Telegram لا يدعم وسوم tg-emoji؛ استخدم Unicode هنا.
    return session_country_flag(country)


def session_country_custom_badge(country):
    emoji_id = country_custom_emoji_id(str(country or ""))
    return f"<tg-emoji emoji-id=\"{emoji_id}\"></tg-emoji>" if emoji_id else ""


def session_status_badge(status, monitor_active):
    if status == "listed":
        return "معروضة للبيع"
    if monitor_active:
        return "مراقبة نشطة"
    return "المراقبة متوقفة"


def imported_session_exists(account_id=None, phone=None):
    """فحص الحساب قبل الإدراج لمنع التكرار حتى مع اختلاف اسم/مسار الملف."""
    if account_id:
        return db_exec(
            "SELECT id FROM imported_sessions WHERE account_id = ? LIMIT 1",
            (account_id,), "one")
    normalized = str(phone or "").strip()
    if normalized:
        return db_exec(
            "SELECT id FROM imported_sessions WHERE phone = ? LIMIT 1",
            (normalized,), "one")
    return None


def existing_session_or_listing(account_id=None, phone=None):
    """يعيد سبب وجود الحساب مسبقاً: جلسة مستوردة أو رقم معروض للبيع."""
    imported = imported_session_exists(account_id, phone)
    if imported:
        return "imported", imported[0]
    normalized = str(phone or "").strip()
    if normalized:
        listed = db_exec(
            "SELECT id FROM numbers WHERE phone = ? AND status IN ('available', 'reserved') LIMIT 1",
            (normalized,), "one")
        if listed:
            return "listed", listed[0]
    return None


def imported_sessions_list(call, page=0):
    page = max(0, int(page))
    PAGE = 10
    total = db_exec("SELECT COUNT(*) FROM imported_sessions", fetch="count") or 0
    rows = db_exec(
        "SELECT id, phone, country, account_name, status, monitor_active "
        "FROM imported_sessions ORDER BY id DESC LIMIT ? OFFSET ?",
        (PAGE, page * PAGE), "all") or []
    if not rows:
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>لا توجد جلسات مضافة حالياً.</b>\n\n"
                 "استخدم زر «إضافة ملفات جلسات» لرفع ملف ZIP يحتوي على الجلسات.",
            reply_markup=imported_sessions_panel())
        return
    markup = types.InlineKeyboardMarkup(row_width=1)
    for row in rows:
        session_id, phone, country, account_name, status, monitor_active = row
        country_badge = session_country_badge(country)
        country_custom_id = country_custom_emoji_id(country) if country else None
        status_label = session_status_badge(status, monitor_active)
        account_label = html_escape(str(account_name or "حساب Telegram"))[:24]
        # الدولة تظهر كإيموجي مميز في خاصية الزر فقط، بلا تكرار Unicode داخل النص.
        label = f"{phone or 'رقم غير معروف'} | {account_label} | {status_label}"
        button_style = "success" if status == "listed" else ("primary" if monitor_active else "danger")
        markup.row(types.InlineKeyboardButton(
            label,
            callback_data=f"owner_session_view_{session_id}",
            style=button_style,
            icon_custom_emoji_id=country_custom_id or CUSTOM_EMOJI_ACCOUNT))
    total_pages = max(1, (total + PAGE - 1) // PAGE)
    nav = []
    if page > 0:
        nav.append(types.InlineKeyboardButton("السابق", callback_data=f"owner_sessions_list_{page-1}"))
    nav.append(types.InlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="owner_noop"))
    if (page + 1) * PAGE < total:
        nav.append(types.InlineKeyboardButton("التالي", callback_data=f"owner_sessions_list_{page+1}"))
    if nav:
        markup.row(*nav)
    markup.row(owner_back_button("owner_sessions_menu"))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=(f"<b>الجلسات المضافة ({total})</b>\n\n"
              "اضغط على أي جلسة لعرض تفاصيلها.\n"
              "مراقبة نشطة  •  معروضة للبيع  •  متوقفة"),
        reply_markup=markup)


def backup_imported_session_now(call, session_id):
    row = db_exec("SELECT phone, session_file FROM imported_sessions WHERE id = ?", (session_id,), "one")
    if not row:
        safe_answer_callback_query(call.id, "الجلسة غير موجودة", show_alert=True)
        return
    phone, session_file = row
    if backup_session_file(session_file):
        safe_answer_callback_query(call.id, "تم تحديث النسخة الاحتياطية")
    else:
        safe_answer_callback_query(call.id, "تعذر إنشاء النسخة الاحتياطية", show_alert=True)
        notify_inventory_admins(phone, "فشل إنشاء نسخة احتياطية يدوية للجلسة")
    imported_session_details(call, session_id)
def imported_session_details(call, session_id):
    row = db_exec(
        "SELECT id, phone, country, account_name, account_username, account_id, "
        "status, monitor_active, session_file, json_file, created_at "
        "FROM imported_sessions WHERE id = ?", (session_id,), "one")
    if not row:
        safe_answer_callback_query(call.id, "الجلسة غير موجودة", show_alert=True)
        return
    (sid, phone, country, account_name, account_username, account_id,
     status, monitor_active, session_file, json_file, created_at) = row
    country_emoji_id = country_custom_emoji_id(country) if country else None
    country_emoji = f"<tg-emoji emoji-id='{country_emoji_id}'></tg-emoji> " if country_emoji_id else ""
    monitor_label = "🟢 نشطة" if monitor_active else "⚪ متوقفة"
    status_label = session_status_badge(status, monitor_active)
    country_badge = session_country_custom_badge(country)
    file_exists = bool(session_file and (os.path.isfile(str(resolve_session_name(session_file))) or os.path.isfile(f"{resolve_session_name(session_file)}.session")))
    backup_exists = bool(session_file and os.path.isfile(session_backup_path(session_file)))
    file_label = "سليم" if file_exists else "مفقود"
    backup_label = "موجودة" if backup_exists else "غير موجودة"
    text = (
        f"<b>تفاصيل الجلسة #{sid}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>📞 الرقم:</b> <code>{html_escape(str(phone or 'غير معروف'))}</code>\n"
        f"<b>{country_badge} الدولة:</b> {html_escape(str(country or 'غير معروف'))}\n"
        f"<b>اسم الحساب:</b> {html_escape(str(account_name or 'غير معروف'))}\n"
        f"<b>المعرف:</b> @{html_escape(str(account_username or 'لا يوجد'))}\n"
        f"<b>الأيدي:</b> <code>{account_id or 'غير معروف'}</code>\n"
        f"<b>الحالة:</b> {status_label}\n"
        f"<b>المراقبة:</b> {monitor_label}\n"
        f"<b>ملف الجلسة:</b> {file_label}\n"
        f"<b>النسخة الاحتياطية:</b> {backup_label}\n"
        f"<b>تاريخ الإضافة:</b> <code>{created_at or 'غير معروف'}</code>"
    )
    markup = types.InlineKeyboardMarkup(row_width=2)
    if monitor_active:
        markup.row(types.InlineKeyboardButton(
            "إيقاف المراقبة فوراً", callback_data=f"owner_session_stop_{sid}", style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_FAILURE))
    else:
        markup.row(types.InlineKeyboardButton(
            "تشغيل المراقبة فوراً", callback_data=f"owner_session_start_{sid}", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_SUCCESS))
    markup.row(types.InlineKeyboardButton(
        "تحديث النسخة الاحتياطية", callback_data=f"owner_session_backup_{sid}", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    if status != "listed":
        markup.row(types.InlineKeyboardButton(
            "عرض للبيع", callback_data=f"owner_session_sell_{sid}", style="success"))
    markup.row(types.InlineKeyboardButton(
        "حذف الجلسة نهائياً", callback_data=f"owner_session_delete_{sid}", style="danger"))
    markup.row(owner_back_button("owner_sessions_list"))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=text, reply_markup=markup)


def imported_session_sell_menu(call, session_id):
    row = db_exec(
        "SELECT phone, country, platform FROM imported_sessions WHERE id = ?",
        (session_id,), "one")
    if not row:
        safe_answer_callback_query(call.id, "الجلسة غير موجودة", show_alert=True)
        return
    phone, country, platform = row
    platform = platform or "telegram"
    categories = get_categories(platform, visible_only=True)
    if not categories:
        safe_answer_callback_query(call.id, "لا توجد أقسام متاحة", show_alert=True)
        return
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        category_button(row_cat[2], f"owner_session_sellcat_{session_id}_{row_cat[0]}", row_cat[3], "success")
        for row_cat in categories
    ]
    for index in range(0, len(buttons), 2):
        markup.row(*buttons[index:index + 2])
    markup.row(owner_back_button(f"owner_session_view_{session_id}"))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=(f"<b>عرض الجلسة #{session_id} للبيع</b>\n\n"
              f"<b>الرقم:</b> <code>{html_escape(str(phone or 'غير معروف'))}</code>\n"
              f"<b>الدولة:</b> {html_escape(str(country or 'غير معروف'))}\n\n"
              "<b>اختر القسم:</b>"),
        reply_markup=markup)


def imported_session_ask_price(call, session_id, category_id):
    user_states[call.message.chat.id] = {
        "step": "owner_session_price",
        "session_id": session_id,
        "category_id": category_id
    }
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text="<b>أرسل سعر البيع بالدولار:</b>\n\nمثال: <code>0.3</code>",
        reply_markup=types.InlineKeyboardMarkup().row(
            owner_back_button(f"owner_session_view_{session_id}")))


async def complete_imported_session_listing(call, session_id, category_id, price):
    row = db_exec(
        "SELECT phone, country, session_file, account_name "
        "FROM imported_sessions WHERE id = ?", (session_id,), "one")
    if not row:
        safe_answer_callback_query(call.id, "الجلسة غير موجودة", show_alert=True)
        return
    phone, country, session_file, account_name = row
    if listed_number_duplicate(phone, "telegram"):
        safe_answer_callback_query(call.id, "هذا الرقم معروض للبيع بالفعل ولا يمكن تكراره.", show_alert=True)
        return
    await stop_imported_session_monitor(session_id)
    repair_telethon_session_file(session_file)
    client = TelegramClient(session_file, API_ID, API_HASH, loop=_telethon_loop)
    try:
        await ensure_telethon_connected(client)
        if not await client.is_user_authorized():
            safe_answer_callback_query(call.id, "الجلسة غير مصادق عليها", show_alert=True)
            await safe_telethon_disconnect(client)
            return
        from telethon.tl.functions.account import GetAuthorizationsRequest
        auths = await client(GetAuthorizationsRequest())
        if len(auths.authorizations) > 1:
            bot.answer_callback_query(
                call.id,
                f"لا يمكن عرض الجلسة: يجب أن تكون جلسة واحدة فقط، والموجود {len(auths.authorizations)}.",
                show_alert=True)
            await safe_telethon_disconnect(client)
            return
        db_exec(
            "INSERT INTO numbers "
            "(country_code, phone, platform, price, session_file, password, details, status, category_id, seller_id) "
            "VALUES (?, ?, 'telegram', ?, ?, ?, ?, 'available', ?, ?)",
            (country or "غير معروف", phone, price, session_file, "",
             f"جلسة مستوردة - {account_name or 'غير معروف'}",
             category_id, call.from_user.id))
        number_row = db_exec(
            "SELECT id FROM numbers WHERE phone = ? AND seller_id = ? AND status = 'available' "
            "ORDER BY id DESC LIMIT 1",
            (phone, call.from_user.id), "one")
        if number_row:
            db_exec(
                "UPDATE imported_sessions SET status = 'listed', listed_number_id = ? WHERE id = ?",
                (number_row[0], session_id))
            start_listed_number_monitor(number_row[0], session_file, phone, client)
        else:
            await safe_telethon_disconnect(client)
        safe_answer_callback_query(call.id, "تم عرض الجلسة للبيع")
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(f"<b>تم عرض الجلسة #{session_id} للبيع بنجاح</b>\n\n"
                  f"<b>الرقم:</b> <code>{html_escape(str(phone or 'غير معروف'))}</code>\n"
                  f"<b>السعر:</b> <code>{format_user_money(call.from_user.id, price)}</code>"),
            reply_markup=types.InlineKeyboardMarkup().row(
                owner_back_button("owner_sessions_list")))
    except Exception as exc:
        print(f"فشل عرض الجلسة {session_id}: {exc}")
        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass
        safe_answer_callback_query(call.id, "فشل عرض الجلسة", show_alert=True)


async def handle_zip_upload(message, state):
    zip_path = None
    extract_dir = None
    try:
        file_info = bot.get_file(message.document.file_id)
        upload_token = secrets.token_hex(8)
        zip_path = os.path.join(
            SESSIONS_DIR,
            f"import_{message.chat.id}_{message.message_id}_{upload_token}.zip")
        downloaded = bot.download_file(file_info.file_path)
        with open(zip_path, 'wb') as f:
            f.write(downloaded)
        extract_dir = os.path.join(
            SESSIONS_DIR,
            f"import_{message.chat.id}_{message.message_id}_{upload_token}")
        os.makedirs(extract_dir, exist_ok=True)
        sessions = extract_zip_sessions(zip_path, extract_dir)
        if not sessions:
            bot.send_message(message.chat.id, "<b>لم يتم العثور على أي ملفات جلسات في الملف.</b>")
            user_states.pop(message.chat.id, None)
            return
        bot.send_message(
            message.chat.id,
            f"<b>تم العثور على {len(sessions)} جلسة.</b>\n\nجاري فحص الجلسات وإضافتها...")
        success = 0
        failed = 0
        duplicate_count = 0
        already_listed_count = 0
        failure_reasons = []
        batch_keys = set()
        for session in sessions:
            try:
                info = await import_session_account(session["session_path"], session.get("json_path"))
                if not info["is_authorized"]:
                    cleanup_imported_session_files(
                        info.get("session_path") or session["session_path"],
                        info.get("source_path") or session["session_path"])
                    failed += 1
                    failure_reasons.append(f"❌ {session['session_name']}: {info.get('error') or 'الجلسة غير مصادق عليها'}")
                    continue
                stored_session_path = info.get("session_path") or session["session_path"]
                if os.path.abspath(str(stored_session_path)) == os.path.abspath(str(session["session_path"])):
                    stored_session_path = _materialize_zip_session(stored_session_path, extract_dir)
                dedupe_key = ("id", str(info.get("account_id"))) if info.get("account_id") else ("phone", str(info.get("phone") or "").strip())
                existing = existing_session_or_listing(info.get("account_id"), info.get("phone"))
                if (dedupe_key[1] and dedupe_key[1] in batch_keys) or existing:
                    if existing and existing[0] == "listed":
                        already_listed_count += 1
                    else:
                        duplicate_count += 1
                    if info.get("session_client"):
                        await safe_telethon_disconnect(info.get("session_client"))
                    cleanup_imported_session_files(
                        info.get("session_path") or session["session_path"],
                        info.get("source_path") or session["session_path"])
                    continue
                if dedupe_key[1]:
                    batch_keys.add(dedupe_key[1])
                db_exec(
                    "INSERT INTO imported_sessions "
                    "(user_id, session_name, session_file, json_file, source_path, phone, country, country_emoji, "
                    "account_name, account_username, account_id, is_authorized, monitor_active, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, 'active')",
                    (message.from_user.id, session["session_name"], stored_session_path,
                     session.get("json_path"), info.get("source_path") or session["session_path"],
                     info["phone"], info["country"], info["country_emoji"],
                     info["account_name"], info["account_username"], info["account_id"]))
                session_id_row = db_exec(
                    "SELECT id FROM imported_sessions WHERE session_file = ? ORDER BY id DESC LIMIT 1",
                    (stored_session_path,), "one")
                if session_id_row:
                    session_id = session_id_row[0]
                    start_imported_session_monitor(session_id, stored_session_path)
                if info.get("session_client"):
                    try:
                        await safe_telethon_disconnect(info.get("session_client"))
                    except Exception:
                        pass
                secure_session_file(stored_session_path)
                success += 1
            except Exception as exc:
                print(f"فشل استيراد الجلسة {session['session_name']}: {exc}")
                failure_reasons.append(f"❌ {session['session_name']}: {exc}")
                failed += 1
        try:
            if zip_path and os.path.exists(zip_path):
                os.remove(zip_path)
        except Exception:
            pass
        bot.send_message(
            message.chat.id,
            f"<b>اكتمل الاستيراد</b>\n\n"
            f"<b>نجح:</b> <code>{success}</code>\n"
            f"<b>فشل:</b> <code>{failed}</code>\n"
            f"<b>مكرر تم تجاهله:</b> <code>{duplicate_count}</code>\n"
            f"<b>معروض للبيع مسبقاً:</b> <code>{already_listed_count}</code>" +
            ("\n\n<b>⚠️ تفاصيل الفشل:</b>\n" + "\n".join(html_escape(x) for x in failure_reasons[:20]) if failure_reasons else ""),
            reply_markup=imported_sessions_panel())
    except Exception as exc:
        print(f"فشل استيراد ZIP: {exc}")
        bot.send_message(message.chat.id, f"<b>فشل الاستيراد: {html_escape(str(exc))}</b>")
    finally:
        try:
            if zip_path and os.path.exists(zip_path):
                os.remove(zip_path)
        except Exception:
            pass
        try:
            if extract_dir and os.path.isdir(extract_dir):
                shutil.rmtree(extract_dir)
        except Exception as exc:
            print(f"تعذر حذف مجلد الاستيراد المؤقت: {exc}")
        user_states.pop(message.chat.id, None)




def main_menu():
    sell_bot_url = get_sell_bot_chat_url()
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(types.InlineKeyboardButton("شـراء رقـم", callback_data="buy_number", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER))
    markup.row(
        _balance_payment_button(),
        types.InlineKeyboardButton("تحويل رصيد", callback_data="transfer_balance", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_TRANSFER))
    markup.row(types.InlineKeyboardButton(
        "بيـع رقـم", url=sell_bot_url or "https://t.me/Q4_5BOT", style="success",
        icon_custom_emoji_id=CUSTOM_EMOJI_SELL_NUMBER))
    markup.row(
        types.InlineKeyboardButton("دعـوة صـديق", callback_data="invite", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_INVITE),
        types.InlineKeyboardButton("حسـابـي", callback_data="account", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))

    markup.row(types.InlineKeyboardButton("قـناة الإثـباتـات", url="https://t.me/jzaav", style="success"))
    return markup

def mandatory_channels():
    return db_exec("SELECT id, username FROM mandatory_channels_primary ORDER BY id", fetch="all") or []

def force_subscription_message(user_id):
    row = db_exec("SELECT first_name FROM users WHERE user_id = ?", (user_id,), "one")
    name = html_escape(str(row[0] if row and row[0] else "عزيزي"))
    text = get_setting(
        "force_sub_message",
        "عـذراً عـزيزي #Name\nعلـيك الإشتـراك فـي القنـوات الـتـاليـة أولاً")
    return str(text).replace("#Name", name)

def force_subscription_markup():
    markup = types.InlineKeyboardMarkup(row_width=1)
    for _, username in mandatory_channels():
        try:
            title = getattr(bot.get_chat(username), "title", None) or username
        except Exception:
            title = username
        markup.row(types.InlineKeyboardButton(
            str(title), url=f"https://t.me/{str(username).lstrip('@')}", style="success"))
    markup.row(types.InlineKeyboardButton(
        "تحـقق من الإشتـراك", callback_data="force_sub_check", style="primary"))
    return markup

def user_subscribed_to_required_channels(user_id):
    for _, username in mandatory_channels():
        try:
            member = bot.get_chat_member(username, user_id)
            status = str(getattr(member, "status", "")).lower()
            if status not in ("creator", "administrator", "member"):
                return False
        except Exception:
            return False
    return True

def send_force_subscription(chat_id):
    message = force_subscription_message(chat_id)
    message = (
        f"<tg-emoji emoji-id='{CUSTOM_EMOJI_ACCOUNT}'></tg-emoji> "
        f"<b>{message}</b>\n\n"
        f"<tg-emoji emoji-id='{CUSTOM_EMOJI_TELEGRAM}'></tg-emoji>"
    )
    bot.send_message(
        chat_id,
        message,
        parse_mode="HTML",
        reply_markup=force_subscription_markup())

def require_force_subscription(chat_id):
    if chat_id in OWNER_IDS or user_subscribed_to_required_channels(chat_id):
        return True
    send_force_subscription(chat_id)
    return False

def send_configured_start_message(chat_id, default_message):
    start_message = get_setting("start_message", "").strip()
    if not start_message:
        start_message = default_message
    user = db_exec(
        "SELECT user_id, first_name, username, balance FROM users WHERE user_id = ?",
        (chat_id,), "one")
    first_name = (user[1] if user and user[1] else "مستخدم")
    username = (user[2] if user and user[2] else "لا يوجد")
    balance = user[3] if user and user[3] is not None else 0
    referrals = db_exec(
        "SELECT COUNT(*) FROM referrals WHERE referrer_id = ?",
        (chat_id,), "count") or 0
    variables = {
        "#Name": html_escape(str(first_name)),
        "#id": str(chat_id),
        "#user": html_escape(str(username)),
        "#B": html_escape(format_user_money(chat_id, balance)),
        "#CURRENCY": currency_code_label(get_user_currency(chat_id)),
        "#S": str(referrals),
    }
    for variable, value in variables.items():
        start_message = start_message.replace(variable, value)
    bot.send_message(
        chat_id,
        start_message,
        parse_mode="HTML",
        reply_markup=main_menu())

def category_variable_catalog():
    """إرجاع متغيرات كل الأقسام الموجودة فعليًا مع معرفاتها الثابتة."""
    rows = db_exec(
        "SELECT id, platform, name FROM number_categories ORDER BY platform, sort_order, id",
        fetch="all") or []
    catalog = []
    for category_id, platform, name in rows:
        platform_key = "TG" if str(platform).lower() == "telegram" else "WA"
        catalog.append({
            "id": int(category_id), "platform": str(platform).lower(), "platform_key": platform_key,
            "name": str(name or ""), "variable": f"#CAT_{platform_key}_{int(category_id)}"
        })
    return catalog

def replace_message_variables(text, target_user_id=None):
    """استبدال متغيرات الإحصاءات مع إبقاء النص المنسق كما هو."""
    telegram_count = db_exec("SELECT COUNT(*) FROM numbers WHERE lower(platform) = 'telegram'", fetch="count") or 0
    whatsapp_count = db_exec("SELECT COUNT(*) FROM numbers WHERE lower(platform) = 'whatsapp'", fetch="count") or 0
    telegram_available = db_exec("SELECT COUNT(*) FROM numbers WHERE lower(platform) = 'telegram' AND status = 'available'", fetch="count") or 0
    whatsapp_available = db_exec("SELECT COUNT(*) FROM numbers WHERE lower(platform) = 'whatsapp' AND status = 'available'", fetch="count") or 0
    total_count = int(telegram_count) + int(whatsapp_count)
    available_count = int(telegram_available) + int(whatsapp_available)
    values = {
        "#TG": str(telegram_count), "#WA": str(whatsapp_count),
        "#ALL": str(total_count), "#TG_AVAILABLE": str(telegram_available),
        "#WA_AVAILABLE": str(whatsapp_available), "#AVAILABLE": str(available_count),
        "{TG_COUNT}": str(telegram_count),
        "{WHATSAPP_COUNT}": str(whatsapp_count), "{NUMBERS_COUNT}": str(total_count),
    }
    referral_count = 0
    if target_user_id is not None:
        referral_count = db_exec(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id = ?",
            (int(target_user_id),), "count") or 0
    values.update({
        "#REFERRALS": str(referral_count),
        "#S": str(referral_count),
        "{USER_REFERRALS}": str(referral_count),
    })
    sold_numbers = get_my_sold_numbers(target_user_id)
    sold_telegram = get_my_sold_numbers(target_user_id, "telegram")
    sold_whatsapp = get_my_sold_numbers(target_user_id, "whatsapp")
    sold_numbers_text = "\n".join(sold_numbers) or "لا توجد أرقام مباعة"
    masked_sold_numbers = [mask_phone_number(phone) for phone in sold_numbers]
    masked_sold_numbers_text = "\n".join(masked_sold_numbers) or "لا توجد أرقام مباعة"
    masked_last_sold_numbers_text = "\n".join(masked_sold_numbers[:5]) or "لا توجد أرقام مباعة"
    sold_count, sales_total, last_sale_at = get_my_sales_stats(target_user_id)
    user_row = (
        db_exec(
            "SELECT first_name, username, balance FROM users WHERE user_id = ?",
            (int(target_user_id),), "one")
        if target_user_id is not None else None)
    user_name = html_escape(str(user_row[0] or "مستخدم")) if user_row else "مستخدم"
    username = html_escape(str(user_row[1] or "لا يوجد")) if user_row else "لا يوجد"
    balance = format_user_money(target_user_id, user_row[2] if user_row and user_row[2] is not None else 0)
    referral_link = get_referral_link(target_user_id)
    referral_value = format_user_money(target_user_id, get_referral_reward())
    referral_earned = format_user_money(target_user_id, get_referral_earned(target_user_id))
    bot_link = get_bot_purchase_url() or ""
    account_summary = (
        f"<b>الرصيد:</b> {balance}\n"
        f"<b>الإحالات:</b> {referral_count}\n"
        f"<b>أرباح الإحالات:</b> {referral_earned}\n"
        f"<b>الأرقام المباعة:</b> {sold_count}\n"
        f"<b>إجمالي المبيعات:</b> {format_user_money(target_user_id, sales_total)}")
    values.update({
        "#MY_SOLD": str(sold_count),
        "#SOLD": str(sold_count),
        "{MY_SOLD}": str(sold_count),
        "#MY_SOLD_TG": str(len(sold_telegram)),
        "#SOLD_TG": str(len(sold_telegram)),
        "{MY_SOLD_TG}": str(len(sold_telegram)),
        "#MY_SOLD_WA": str(len(sold_whatsapp)),
        "#SOLD_WA": str(len(sold_whatsapp)),
        "{MY_SOLD_WA}": str(len(sold_whatsapp)),
        "#MY_SOLD_NUMBERS": sold_numbers_text,
        "#SOLD_NUMBERS": sold_numbers_text,
        "{MY_SOLD_NUMBERS}": sold_numbers_text,
        "#MY_SOLD_MASKED": masked_sold_numbers_text,
        "{MY_SOLD_MASKED}": masked_sold_numbers_text,
        "#MY_SOLD_LAST_5": masked_last_sold_numbers_text,
        "{MY_SOLD_LAST_5}": masked_last_sold_numbers_text,
        "#MY_SOLD_LAST": masked_sold_numbers[0] if masked_sold_numbers else "لا توجد أرقام مباعة",
        "{MY_SOLD_LAST}": masked_sold_numbers[0] if masked_sold_numbers else "لا توجد أرقام مباعة",
        "#MY_SALES_COUNT": str(sold_count),
        "{MY_SALES_COUNT}": str(sold_count),
        "#MY_SALES_TOTAL": format_user_money(target_user_id, sales_total),
        "#MY_SALES_VALUE": format_user_money(target_user_id, sales_total),
        "{MY_SALES_TOTAL}": format_user_money(target_user_id, sales_total),
        "{MY_SALES_VALUE}": format_user_money(target_user_id, sales_total),
        "#MY_LAST_SALE": html_escape(str(last_sale_at or "لا توجد مبيعات")),
        "{MY_LAST_SALE}": html_escape(str(last_sale_at or "لا توجد مبيعات")),
        "#REFERRAL_LINK": referral_link,
        "{REFERRAL_LINK}": referral_link,
        "#REFERRAL_VALUE": referral_value,
        "#REFERRAL_REWARD": referral_value,
        "{REFERRAL_VALUE}": referral_value,
        "{REFERRAL_REWARD}": referral_value,
        "#REFERRAL_EARNED": referral_earned,
        "{REFERRAL_EARNED}": referral_earned,
        "#BALANCE": balance,
        "#CURRENCY": currency_code_label(get_user_currency(target_user_id)),
        "{CURRENCY}": currency_code_label(get_user_currency(target_user_id)),
        "{BALANCE}": balance,
        "#NAME": user_name,
        "{NAME}": user_name,
        "#USERNAME": username,
        "{USERNAME}": username,
        "#USER_ID": str(target_user_id or ""),
        "{USER_ID}": str(target_user_id or ""),
        "#BOT_LINK": bot_link,
        "{BOT_LINK}": bot_link,
        "#ACCOUNT_SUMMARY": account_summary,
        "{ACCOUNT_SUMMARY}": account_summary,
    })
    rendered = str(text or "")
    for key in sorted(values, key=len, reverse=True):
        value = values[key]
        rendered = rendered.replace(key, value)

    # هذه المتغيرات تُبنى من الأقسام الموجودة فعليًا، لا من قائمة ثابتة.
    for item in category_variable_catalog():
        row = db_exec(
            "SELECT COUNT(*) FROM numbers WHERE category_id = ? AND lower(platform) = ?",
            (item["id"], item["platform"]), "one")
        rendered = rendered.replace(item["variable"], str(int(row[0] or 0) if row else 0))

    def category_count(match):
        value = match.group(1).strip()
        parts = value.split(":", 1)
        if len(parts) == 2 and parts[0].strip().lower() in ("telegram", "whatsapp"):
            platform, category_name = parts[0].strip().lower(), parts[1].strip()
            row = db_exec(
                "SELECT COUNT(*) FROM numbers n JOIN number_categories c ON c.id = n.category_id "
                "WHERE lower(n.platform) = ? AND c.name = ?", (platform, category_name), "one")
        else:
            row = db_exec(
                "SELECT COUNT(*) FROM numbers n JOIN number_categories c ON c.id = n.category_id WHERE c.name = ?",
                (value,), "one")
        return str(int(row[0] or 0) if row else 0)

    rendered = re.sub(r"#CAT\s*:\s*([^#\n]+)", category_count, rendered)
    return re.sub(r"\{CATEGORY_COUNT\s*:\s*([^}]+?)\}", category_count, rendered)

@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name or "مستخدم"
    parts = (message.text or "").split()
    if len(parts) > 1 and setting_enabled("referrals_enabled"):
        referral_match = re.fullmatch(r"ref([0-9]{1,20})", parts[1], re.IGNORECASE)
        if referral_match:
            queue_referral_candidate(message.chat.id, referral_match.group(1))

    get_user(user_id, message.from_user.first_name, message.from_user.username)
    if is_banned(user_id):
        bot.send_message(message.chat.id, "<b>أنت محظور.</b>")
        return
    if user_id not in OWNER_IDS and setting_enabled("maintenance_mode", "0"):
        bot.send_message(message.chat.id, get_setting("maintenance_message", "<b>البوت تحت الصيانة حالياً، حاول لاحقاً.</b>"))
        return
    if not require_force_subscription(user_id):
        return
    if setting_enabled("captcha_enabled") and not is_captcha_verified(user_id):
        user_states.pop(message.chat.id, None)
        send_captcha(message.chat.id)
        return
    settle_referral(message.chat.id, user_id, user_name)
    user_states.pop(message.chat.id, None)
    name = message.from_user.first_name
    nl = chr(10)
    send_configured_start_message(
        message.chat.id,
        f"<b>القائمة الرئيسية</b>" + nl + nl + nl
        + "<b>استخدم الأزرار أدناه</b>")

@bot.message_handler(commands=['stop_monitor'])
def cmd_stop_monitor(message):
    if stop_otp_monitor(message.from_user.id):
        bot.send_message(message.chat.id, "<b>تم إيقاف المراقبة</b>")
    else:
        bot.send_message(message.chat.id, "<b>لا توجد مراقبة</b>")

@bot.message_handler(commands=['my_monitors'])
def cmd_my_monitors(message):
    sessions = buyer_sessions.get(message.from_user.id, {})
    if sessions:
        lines = [
            f"<b>الهاتف:</b> {html_escape(str(data['phone']))}\n"
            f"<b>الجلسة:</b> <code>{html_escape(str(data['session']))}</code>"
            for data in sessions.values() if data.get("active", True)
        ]
        bot.send_message(message.chat.id, "<b>المراقبات النشطة</b>\n\n" + "\n\n".join(lines))
    else:
        bot.send_message(message.chat.id, "<b>لا توجد مراقبة</b>")

def safe_answer_callback_query(callback_query_id, *args, **kwargs):
    """الرد على الزر دون إسقاط البوت إذا انتهت صلاحية callback القديمة."""
    try:
        return bot.answer_callback_query(callback_query_id, *args, **kwargs)
    except Exception as exc:
        message = str(exc).lower()
        if "query is too old" in message or "query id is invalid" in message or "response timeout" in message:
            print(f"تم تجاهل callback منتهية الصلاحية: {callback_query_id}")
            return None
        print(f"تعذر الرد على callback: {exc}")
        return None

def safe_edit_message_text(*args, **kwargs):
    try:
        return bot.edit_message_text(*args, **kwargs)
    except Exception as exc:
        if "message is not modified" in str(exc).lower():
            return None
        raise

def _editor_target(state):
    """إرجاع هدف التحرير بعد التحقق من اكتمال الجلسة."""
    if not state or not state.get("target_chat_id") or not state.get("target_message_id"):
        raise ValueError("جلسة تحرير غير صالحة")
    return int(state["target_chat_id"]), int(state["target_message_id"])


def _editor_session_valid(state, max_age=86400):
    """منع استخدام جلسة /Re قديمة أو ناقصة بعد إعادة تشغيل البوت."""
    if not state or state.get("step") not in {
        "re_editor", "re_editor_text", "re_editor_photo", "re_editor_button",
        "re_editor_name", "re_editor_emoji", "re_editor_color"
    }:
        return False
    opened_at = state.get("opened_at")
    return not opened_at or (time.time() - float(opened_at) <= max_age)

def _ui_source_hash(content, kind="text"):
    return hashlib.sha256(f"{kind}:".encode() + str(content or "").encode("utf-8")).hexdigest()

def _button_key(button):
    if isinstance(button, dict):
        value = (button.get("callback_data") or button.get("url") or button.get("copy_text")
                 or button.get("text", ""))
    else:
        value = (getattr(button, "callback_data", None) or getattr(button, "url", None)
                 or getattr(button, "copy_text", None) or getattr(button, "text", ""))
    if isinstance(value, bytes):
        try:
            value = value.decode("utf-8")
        except UnicodeDecodeError:
            value = value.decode("utf-8", errors="replace")
    return str(value or "").strip()

def _button_key_candidates(button):
    """المفتاح الحالي مع مفتاح bytes القديم للتوافق مع التعديلات السابقة."""
    if isinstance(button, dict):
        value = (button.get("callback_data") or button.get("url") or button.get("copy_text")
                 or button.get("text", ""))
    else:
        value = (getattr(button, "callback_data", None) or getattr(button, "url", None)
                 or getattr(button, "copy_text", None) or getattr(button, "text", ""))
    normalized = _button_key(button)
    candidates = [normalized]
    if isinstance(value, bytes):
        candidates.append(str(value))
    return tuple(dict.fromkeys(candidates))

def save_button_override(button):
    db_exec(
        "INSERT INTO ui_button_overrides_primary (button_key, button_text, button_style, icon_custom_emoji_id, updated_at) "
        "VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP) ON CONFLICT(button_key) DO UPDATE SET "
        "button_text=excluded.button_text, button_style=excluded.button_style, "
        "icon_custom_emoji_id=excluded.icon_custom_emoji_id, updated_at=CURRENT_TIMESTAMP",
        (_button_key(button), str(button.get("text") or "زر"), button.get("style") or "primary",
         button.get("icon_custom_emoji_id")))

def _editor_visible_text(value):
    """توحيد النص الظاهر حتى تتطابق رسالة Telegram مع مصدر HTML."""
    raw = html_unescape(str(value or ""))
    raw = re.sub(r"<[^>]+>", "", raw)
    return re.sub(r"\s+", " ", raw).strip()


def save_message_override(source_content, rendered_content, kind="text", photo_file_id=None):
    source_content = _canonical_message_override_source(source_content, kind)
    db_exec(
        "INSERT INTO ui_message_overrides_primary "
        "(source_hash, content, message_kind, photo_file_id, source_content, updated_at) "
        "VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP) ON CONFLICT(source_hash) DO UPDATE SET "
        "content=excluded.content, message_kind=excluded.message_kind, photo_file_id=excluded.photo_file_id, "
        "source_content=excluded.source_content, updated_at=CURRENT_TIMESTAMP",
        (_ui_source_hash(source_content, kind), str(rendered_content or ""), kind, photo_file_id,
         str(source_content or "")))


def _editor_template_signature(value):
    """توقيع ثابت للرسالة يتجاهل القيم المتغيرة مثل الأرقام والمعرفات."""
    visible = _editor_visible_text(value).lower()
    visible = re.sub(
        r"https?://\S+|t\.me/\S+|#(?:referral_link|bot_link)\b|"
        r"\{(?:referral_link|bot_link)\}",
        "<url>", visible)
    visible = re.sub(
        r"#(?:tg_available|wa_available|available|referrals|tg|wa|all|s|"
        r"my_sold|sold|my_sold_tg|sold_tg|my_sold_wa|sold_wa|"
        r"my_sold_numbers|sold_numbers|my_sold_masked|my_sold_last_5|"
        r"my_sold_last|my_sales_count|my_sales_total|my_sales_value|"
        r"my_last_sale|referral_value|referral_reward|referral_earned|"
        r"balance|user_id)\b"
        r"|\{(?:tg_count|whatsapp_count|numbers_count|user_referrals|"
        r"my_sold|my_sold_tg|my_sold_wa|my_sold_numbers|my_sold_masked|"
        r"my_sold_last_5|my_sold_last|my_sales_count|my_sales_total|"
        r"my_sales_value|my_last_sale|referral_value|referral_reward|"
        r"referral_earned|balance|user_id)\}",
        "<num>", visible)
    visible = re.sub(r"\b\d+\b", "<num>", visible)
    visible = re.sub(r"\s+", " ", visible).strip()
    return visible


def _template_similarity(left, right):
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    left_tokens, right_tokens = left.split(), right.split()
    common = sum(1 for token in left_tokens if token in right_tokens)
    return common / max(len(left_tokens), len(right_tokens), 1)


def _find_message_override_record(source, kind):
    exact = db_exec("SELECT content, photo_file_id, source_content FROM ui_message_overrides_primary WHERE source_hash = ?",
                    (_ui_source_hash(source, kind),), "one")
    if exact:
        return exact
    visible = _editor_visible_text(source)
    signature = _editor_template_signature(source)
    if not visible or not signature:
        return None
    rows = db_exec("SELECT content, photo_file_id, source_content FROM ui_message_overrides_primary "
                   "WHERE message_kind = ? AND source_content IS NOT NULL ORDER BY updated_at DESC",
                   (kind,), "all") or []
    best = None
    best_score = 0.0
    for content, photo_file_id, saved_source in rows:
        saved_visible = _editor_visible_text(saved_source)
        saved_signature = _editor_template_signature(saved_source)
        if saved_visible == visible or saved_signature == signature:
            return content, photo_file_id, saved_source
        score = _template_similarity(signature, saved_signature)
        if score > best_score:
            best_score = score
            best = (content, photo_file_id, saved_source)
    return best if best_score >= 0.78 else None

def _find_message_override(source, kind):
    row = _find_message_override_record(source, kind)
    return row[:2] if row else None

def _canonical_message_override_source(source, kind):
    row = _find_message_override_record(source, kind)
    return row[2] if row and row[2] else source

def apply_button_overrides(markup):
    if not markup:
        return markup
    for row in (getattr(markup, "keyboard", None) or []):
        for button in row:
            keys = _button_key_candidates(button)
            override = db_exec(
                "SELECT button_text, button_style, icon_custom_emoji_id FROM ui_button_overrides_primary "
                "WHERE button_key IN (?, ?) ORDER BY CASE WHEN button_key = ? THEN 0 ELSE 1 END LIMIT 1",
                (keys[0], keys[-1], keys[0]), "one")
            if not override:
                continue
            button.text = override[0] or button.text
            button.style = override[1] or getattr(button, "style", None) or "primary"
            button.icon_custom_emoji_id = override[2] or None
    return markup

def apply_message_override(text, kind="text", target_user_id=None):
    row = _find_message_override(text, kind)
    content = row[0] if row and row[0] else text
    return replace_message_variables(content, target_user_id) if row else text


def apply_photo_override(photo, caption, target_user_id=None):
    row = _find_message_override(caption, "photo")
    if not row:
        return photo, caption
    return row[1] or photo, replace_message_variables(row[0] or caption, target_user_id)

def _editor_buttons_from_message(message):
    result = []
    markup = getattr(message, "reply_markup", None)
    for row_index, row in enumerate(getattr(markup, "keyboard", None) or []):
        for button in row:
            result.append({
                "text": str(getattr(button, "text", "") or "زر"),
                "callback_data": getattr(button, "callback_data", None),
                "url": getattr(button, "url", None),
                "copy_text": getattr(button, "copy_text", None),
                "web_app": getattr(button, "web_app", None),
                "login_url": getattr(button, "login_url", None),
                "switch_inline_query": getattr(button, "switch_inline_query", None),
                "switch_inline_query_current_chat": getattr(button, "switch_inline_query_current_chat", None),
                "row": row_index,
                "style": getattr(button, "style", None) or "primary",
                "icon_custom_emoji_id": getattr(button, "icon_custom_emoji_id", None),
            })
    return result

def _editor_markup(buttons):
    markup = types.InlineKeyboardMarkup(row_width=2)
    for index, button in enumerate(buttons):
        label = f"{index + 1}. {button['text']}"
        markup.row(types.InlineKeyboardButton(
            label, callback_data=f"re_editor_button_{index}", style="primary"))
    markup.row(
        types.InlineKeyboardButton("رجوع", callback_data="re_editor_menu", style="primary"))
    return markup

def editor_button_panel(index, button):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("تغيير الاسم", callback_data=f"re_editor_name_{index}", style="primary"),
        types.InlineKeyboardButton("تغيير اللون", callback_data=f"re_editor_color_{index}", style="success"))
    markup.row(types.InlineKeyboardButton("تغيير الإيموجي المميز", callback_data=f"re_editor_emoji_{index}", style="primary"))
    markup.row(types.InlineKeyboardButton("رجوع للأزرار", callback_data="re_editor_buttons", style="primary"))
    return markup

def _editor_final_markup(buttons):
    markup = types.InlineKeyboardMarkup(row_width=2)
    grouped = {}
    for button in buttons:
        grouped.setdefault(int(button.get("row", 0)), []).append(button)
    for row_index in sorted(grouped):
        row_buttons = []
        for button in grouped[row_index]:
            kwargs = {"style": button.get("style") or "primary"}
            if button.get("callback_data"):
                kwargs["callback_data"] = button["callback_data"]
            elif button.get("url"):
                kwargs["url"] = button["url"]
            elif button.get("copy_text"):
                kwargs["copy_text"] = button["copy_text"]
            elif button.get("web_app"):
                kwargs["web_app"] = button["web_app"]
            elif button.get("login_url"):
                kwargs["login_url"] = button["login_url"]
            elif button.get("switch_inline_query") is not None:
                kwargs["switch_inline_query"] = button["switch_inline_query"]
            elif button.get("switch_inline_query_current_chat") is not None:
                kwargs["switch_inline_query_current_chat"] = button["switch_inline_query_current_chat"]
            else:
                continue
            emoji_id = str(button.get("icon_custom_emoji_id") or "")
            if re.fullmatch(r"\d{8,25}", emoji_id):
                kwargs["icon_custom_emoji_id"] = emoji_id
            row_buttons.append(types.InlineKeyboardButton(str(button.get("text") or "زر"), **kwargs))
        if row_buttons:
            markup.row(*row_buttons)
    return markup

def editor_menu_text(state):
    kind = "صورة" if state.get("target_kind") == "photo" else "رسالة نصية"
    categories = category_variable_catalog()
    category_lines = "\n".join(
        f"<code>{item['variable']}</code> = {html_escape(item['platform'])} / {html_escape(item['name'])}"
        for item in categories) or "لا توجد أقسام مسجلة حاليًا."
    return (
        "<b>محرر رسالة البوت</b>\n\n"
        f"النوع: <code>{kind}</code>\n"
        "اختر العملية المطلوبة:\n\n"
        "• النص: أرسل رسالة جديدة باستخدام تنسيقات Telegram الأصلية.\n"
        "• الصورة: أرسل صورة مع وصفها لتبديل الصورة والوصف.\n"
        "• الأزرار: عدّل الاسم واللون والإيموجي المميز مع بقاء الوظيفة كما هي.\n\n"
        "<b>المتغيرات:</b> <code>#TG</code> تيليجرام، <code>#WA</code> واتساب، "
        "<code>#ALL</code> الإجمالي، <code>#TG_AVAILABLE</code> و<code>#WA_AVAILABLE</code> للمتاح.\n"
        "<code>#MY_SOLD</code> عدد أرقامك المباعة، "
        "<code>#MY_SOLD_NUMBERS</code> قائمة أرقامك المباعة، "
        "<code>#MY_SOLD_MASKED</code> القائمة المخفية، "
        "<code>#MY_SOLD_LAST_5</code> آخر خمسة أرقام مخفية.\n"
        "<code>#MY_SALES_TOTAL</code> قيمة مبيعاتك، "
        "<code>#MY_LAST_SALE</code> تاريخ آخر بيع.\n"
        "<code>#REFERRAL_LINK</code> رابط إحالتك، "
        "<code>#REFERRAL_VALUE</code> قيمة الإحالة الحالية، "
        "<code>#REFERRAL_EARNED</code> أرباح الإحالات.\n"
        "<code>#BALANCE</code> الرصيد، <code>#NAME</code> الاسم، "
        "<code>#USERNAME</code> المعرف، <code>#BOT_LINK</code> رابط البوت، "
        "<code>#ACCOUNT_SUMMARY</code> ملخص الحساب.\n\n"
        "<b>متغيرات الأقسام الموجودة حاليًا:</b>\n"
        f"{category_lines}\n\n"
        "يتغير الرقم تلقائيًا حسب عدد أرقام القسم الحالي.")

def editor_panel():
    return types.InlineKeyboardMarkup(row_width=2).row(
        types.InlineKeyboardButton("تعديل النص", callback_data="re_editor_text", style="primary"),
        types.InlineKeyboardButton("تغيير الصورة", callback_data="re_editor_photo", style="success")
    ).row(
        types.InlineKeyboardButton("إدارة الأزرار", callback_data="re_editor_buttons", style="primary"),
        types.InlineKeyboardButton("إغلاق", callback_data="re_editor_close", style="danger")
    ).row(types.InlineKeyboardButton("إعادة تعيين كل التعديلات", callback_data="re_editor_reset", style="danger"))

def editor_apply_text(message, state):
    source = message.text or ""
    if not source.strip() or len(source) > 4096:
        bot.send_message(message.chat.id, "<b>النص غير صالح أو أطول من 4096 حرفاً.</b>")
        return
    chat_id, message_id = _editor_target(state)
    source_html = telegram_rich_text_to_html(source, getattr(message, "entities", None))
    rendered = replace_message_variables(source_html, chat_id)
    markup = _editor_final_markup(state.get("buttons", []))
    try:
        if state.get("target_kind") == "photo":
            bot.edit_message_caption(chat_id, message_id, caption=rendered, parse_mode="HTML", reply_markup=markup)
        else:
            safe_edit_message_text(chat_id=chat_id, message_id=message_id, text=rendered, parse_mode="HTML", reply_markup=markup)
        original_content = state.get("original_content", "")
        save_message_override(original_content, source_html, "photo" if state.get("target_kind") == "photo" else "text")
        bot.send_message(message.chat.id, "<b>تم تعديل النص بنجاح.</b>", reply_markup=editor_panel())
        state["step"] = "re_editor"
    except Exception as exc:
        bot.send_message(message.chat.id, f"<b>تعذر تعديل الرسالة:</b> <code>{html_escape(str(exc)[:300])}</code>")

def editor_apply_button(message, state):
    parts = [part.strip() for part in (message.text or "").split("|", 2)]
    index = int(state.get("editor_button_index", -1))
    buttons = state.get("buttons", [])
    if len(parts) != 3 or not (0 <= index < len(buttons)):
        bot.send_message(message.chat.id, "<b>الصيغة:</b> <code>اسم الزر | primary/success/danger | emoji_id أو -</code>")
        return
    if parts[1] not in ("primary", "success", "danger"):
        bot.send_message(message.chat.id, "<b>اللون يجب أن يكون:</b> <code>primary</code> أو <code>success</code> أو <code>danger</code>")
        return
    if not parts[0] or (parts[2] != "-" and not re.fullmatch(r"\d{8,25}", parts[2])):
        bot.send_message(message.chat.id, "<b>اسم الزر أو معرف الإيموجي غير صالح.</b>")
        return
    buttons[index]["text"] = parts[0]
    buttons[index]["style"] = parts[1]
    buttons[index]["icon_custom_emoji_id"] = None if parts[2] == "-" else parts[2]
    save_button_override(buttons[index])
    chat_id, message_id = _editor_target(state)
    markup = _editor_final_markup(buttons)
    try:
        if state.get("target_kind") == "photo":
            bot.edit_message_reply_markup(chat_id, message_id, reply_markup=markup)
        else:
            bot.edit_message_reply_markup(chat_id, message_id, reply_markup=markup)
        state["step"] = "re_editor"
        bot.send_message(message.chat.id, "<b>تم تعديل الزر مع الحفاظ على وظيفته.</b>", reply_markup=editor_panel())
    except Exception as exc:
        bot.send_message(message.chat.id, f"<b>تعذر تعديل الزر:</b> <code>{html_escape(str(exc)[:300])}</code>")

def start_message_editor(message):
    """فتح محرر /Re على رسالة بوت مع جلسة آمنة ومحددة للمالك."""
    if not message.from_user or message.from_user.id not in OWNER_IDS:
        return
    target = getattr(message, "reply_to_message", None)
    target_sender = getattr(target, "from_user", None) if target else None
    bot_user_id = None
    try:
        bot_user_id = int(getattr(bot.get_me(), "id", 0) or 0)
    except Exception:
        pass
    if (not target or not getattr(target_sender, "is_bot", False) or
            (bot_user_id and int(getattr(target_sender, "id", 0) or 0) != bot_user_id)):
        bot.send_message(message.chat.id, "<b>استخدم /Re كردّ مباشر على رسالة أرسلها البوت.</b>")
        return

    target_kind = "photo" if getattr(target, "photo", None) else "text"
    original_content = (
        getattr(target, "caption", None) if target_kind == "photo"
        else getattr(target, "text", None)
    ) or ""
    buttons = _editor_buttons_from_message(target)
    state = {
        "step": "re_editor",
        "target_chat_id": target.chat.id,
        "target_message_id": target.message_id,
        "target_kind": target_kind,
        "buttons": buttons,
        "original_content": original_content,
        "editor_button_index": None,
        "opened_at": time.time(),
    }
    user_states[message.chat.id] = state
    bot.send_message(message.chat.id, editor_menu_text(state), reply_markup=editor_panel())

@bot.message_handler(commands=["Re", "re"])
def cmd_message_editor(message):
    start_message_editor(message)


# ================== لوحة المالك ==================
owner_otp_sessions = {}
async def monitor_owner_session_codes(owner_id, session_name, phone):
    """مراقبة أكواد Telegram للمالك فقط، دون تسجيل خروج أو حذف الجلسة."""
    session_name = resolve_session_name(session_name)
    client = TelegramClient(session_name, API_ID, API_HASH, loop=_telethon_loop)
    try:
        await ensure_telethon_connected(client)
        if not await client.is_user_authorized():
            bot.send_message(owner_id, f"<b>الجلسة غير صالحة:</b> <code>{html_escape(str(phone))}</code>")
            return
        @client.on(events.NewMessage(incoming=True))
        async def owner_code_handler(event):
            text = event.message.text or ""
            sender = await event.get_sender()
            sender_id = int(getattr(sender, "id", 0) or 0) if sender else 0
            sender_name = str(getattr(sender, "first_name", "") or "").lower() if sender else ""
            if sender_id not in (777000, 42777) and "telegram" not in sender_name:
                return
            codes = re.findall(r"\b\d{5,6}\b", text)
            if codes:
                bot.send_message(
                    owner_id,
                    "<b>كود Telegram وارد</b>\n\n"
                    f"الرقم: <code>{html_escape(str(phone))}</code>\n"
                    f"الكود: <code>{html_escape(codes[0])}</code>")
        owner_otp_sessions[owner_id] = {"client": client, "phone": phone, "active": True}
        await client.run_until_disconnected()
    except Exception as exc:
        if owner_otp_sessions.get(owner_id, {}).get("active"):
            bot.send_message(owner_id, f"<b>توقف فحص الأكواد:</b> <code>{html_escape(str(exc))}</code>")
    finally:
        owner_otp_sessions.pop(owner_id, None)
        try:
            if client.is_connected():
                await safe_telethon_disconnect(client)
        except Exception:
            pass
def stop_owner_session_codes(owner_id):
    state = owner_otp_sessions.pop(owner_id, None)
    if not state:
        return False
    state["active"] = False
    client = state.get("client")
    if client:
        run_async(safe_telethon_disconnect(client))
    return True
async def confirm_session_failure(session_name, attempts=3):
    """لا يعتبر الفشل مؤكداً إلا بعد فشل فتح الجلسة في كل المحاولات."""
    effective = resolve_session_name(session_name)
    if not os.path.isfile(effective) and os.path.isfile(effective + ".session"):
        effective += ".session"
    for attempt in range(attempts):
        client = None
        try:
            if not os.path.isfile(effective):
                return True
            client = TelegramClient(effective, API_ID, API_HASH, loop=_telethon_loop)
            await ensure_telethon_connected(client, attempts=2)
            if await client.is_user_authorized():
                await client.get_me()
                return False
        except Exception:
            pass
        finally:
            try:
                if client and client.is_connected():
                    await safe_telethon_disconnect(client)
            except Exception:
                pass
        if attempt + 1 < attempts:
            await asyncio.sleep(2)
    return True
async def audit_all_sessions(owner_id):
    entries = []
    for source, rows in (
        ("numbers", db_exec("SELECT id, phone, session_file FROM numbers WHERE platform = 'telegram' AND session_file IS NOT NULL AND session_file != ''", fetch="all") or []),
        ("imported", db_exec("SELECT id, phone, session_file FROM imported_sessions WHERE session_file IS NOT NULL AND session_file != ''", fetch="all") or [])):
        for record_id, phone, session_file in rows:
            entries.append((source, record_id, phone, session_file))
    known = {os.path.abspath(resolve_session_name(item[3])) for item in entries}
    for filename in glob.glob(os.path.join(SESSIONS_DIR, "*.session")):
        if os.path.abspath(filename) not in known:
            entries.append(("filesystem", "-", "غير مسجل", filename))
    report = ["<b>تقرير اختبار كل جلسات النظام</b>", "━━━━━━━━━━━━━━━━━━━━", f"الإجمالي: <code>{len(entries)}</code>", ""]
    for index, (source, record_id, phone, session_file) in enumerate(entries, 1):
        original = resolve_session_name(session_file)
        effective = original if os.path.isfile(original) else (original + ".session" if os.path.isfile(original + ".session") else None)
        restored = False
        if not effective:
            effective = restore_session_backup(original)
            restored = bool(effective)
        result = "فشل"
        details = []
        if not effective:
            details.append("الملف مفقود ولا توجد نسخة احتياطية")
            purge_failed_session_record(source, record_id, phone, session_file, "ملف الجلسة مفقود ولا توجد نسخة احتياطية")
        else:
            try:
                repair_telethon_session_file(effective)
                client = TelegramClient(effective, API_ID, API_HASH, loop=_telethon_loop)
                await ensure_telethon_connected(client)
                if not await client.is_user_authorized():
                    details.append("غير مصادق عليها")
                    await safe_telethon_disconnect(client)
                    if await confirm_session_failure(session_file):
                        purge_failed_session_record(source, record_id, phone, session_file, "فشل التحقق المتكرر: الجلسة غير مصادق عليها")
                    else:
                        details.append("فشل مؤقت؛ لم يتم الحذف")
                else:
                    me = await client.get_me()
                    from telethon.tl.functions.account import GetAuthorizationsRequest
                    auths = await client(GetAuthorizationsRequest())
                    backup_ok = backup_session_file(effective)
                    result = "سليم" if backup_ok else "سليم دون نسخة محدثة"
                    details.extend([f"الحساب {getattr(me, 'id', 'غير معروف')}", f"الجلسات النشطة {len(auths.authorizations)}", "نسخة احتياطية موجودة" if backup_ok else "فشل تحديث النسخة"])
                await safe_telethon_disconnect(client)
            except Exception as exc:
                details.append(str(exc)[:180])
                if await confirm_session_failure(session_file):
                    purge_failed_session_record(source, record_id, phone, session_file, f"فشل التحقق المتكرر: {exc}")
                else:
                    details.append("فشل مؤقت؛ لم يتم الحذف")
        report.append(f"<b>#{index} {html_escape(str(phone))}</b> | {result}")
        report.append(f"المصدر: {source} #{record_id} | الملف: {html_escape(str(session_file))}")
        report.append("؛ ".join(html_escape(str(detail)) for detail in details) or "لا توجد معلومات")
        report.append("")
    report.append("<i>لم يتم تسجيل الخروج أو حذف أي جلسة أثناء الاختبار.</i>")
    text = "\n".join(report)
    for start in range(0, len(text), 3800):
        bot.send_message(owner_id, text[start:start + 3800], reply_markup=owner_session_audit_panel() if start + 3800 >= len(text) else None)
def owner_session_audit_panel():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton("بدء فحص الأكواد", callback_data="owner_session_codes_start", style="success"),
        types.InlineKeyboardButton("إيقاف فحص الأكواد", callback_data="owner_session_codes_stop", style="danger"))
    markup.row(types.InlineKeyboardButton("إعادة الاختبار", callback_data="owner_audit_sessions", style="primary"), types.InlineKeyboardButton("لوحة المالك", callback_data="owner_panel", style="primary"))
    return markup
def owner_panel():
    m = types.InlineKeyboardMarkup(row_width=2)
    m.row(types.InlineKeyboardButton(
        "𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥",
        url=OWNER_PANEL_MINI_APP_URL,
        style="success"))
    m.row(
        types.InlineKeyboardButton("الملخص العام", callback_data="owner_dashboard", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT),
        types.InlineKeyboardButton("إدارة المستخدمين", callback_data="owner_users_menu", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    m.row(
        types.InlineKeyboardButton("المخزون والأرقام", callback_data="owner_inventory_menu", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER),
        types.InlineKeyboardButton("التقارير المتقدمة", callback_data="owner_reports_menu", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_STARS))
    m.row(
        types.InlineKeyboardButton("مركز الإشعارات", callback_data="owner_broadcast", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_REWARD),
        types.InlineKeyboardButton("إعدادات البوت", callback_data="owner_settings_menu", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_TRANSFER))
    m.row(
        types.InlineKeyboardButton("الجلسات المستوردة", callback_data="owner_sessions_menu", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT),
        types.InlineKeyboardButton("المديرون والصلاحيات", callback_data="owner_managers", style="primary"))
    m.row(types.InlineKeyboardButton(
        "اختبار كل الجلسات التي في النظام", callback_data="owner_audit_sessions", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    m.row(
        types.InlineKeyboardButton("تصفير كل الأرصدة", callback_data="owner_reset_balances", style="danger"),
        types.InlineKeyboardButton("تصفير عدد كل الأرقام", callback_data="owner_reset_numbers", style="danger"))
    m.row(types.InlineKeyboardButton("تصفير كل شيء عدا المستخدمين", callback_data="owner_reset_all_except_users", style="danger"))
    return m

def reset_all_user_balances():
    """تصفير أرصدة جميع المستخدمين دون حذف حساباتهم أو سجل العمليات."""
    row = db_exec(
        "SELECT COUNT(*) FROM users WHERE COALESCE(balance, 0) != 0 "
        "OR COALESCE(seller_earnings, 0) != 0 "
        "OR COALESCE(seller_earnings_reserved, 0) != 0",
        fetch="one")
    affected = int(row[0] or 0) if row else 0
    db_exec(
        "UPDATE users SET balance = 0, seller_earnings = 0, "
        "seller_earnings_reserved = 0 "
        "WHERE COALESCE(balance, 0) != 0 "
        "OR COALESCE(seller_earnings, 0) != 0 "
        "OR COALESCE(seller_earnings_reserved, 0) != 0")
    return affected

def reset_all_numbers():
    """حذف أرقام المخزون فقط، مع إبقاء الجلسات المستوردة وملفاتها محفوظة."""
    rows = db_exec("SELECT id FROM numbers", fetch="all") or []
    number_ids = [int(row[0]) for row in rows if row and row[0] is not None]
    for number_id in number_ids:
        stop_listed_number_monitor(number_id)
    db_exec("UPDATE imported_sessions SET listed_number_id = NULL, status = 'active' WHERE listed_number_id IS NOT NULL")
    db_exec("DELETE FROM numbers")
    return len(number_ids)

def reset_all_except_users():
    """تصفير بيانات التشغيل مع إبقاء سجلات المستخدمين وإعدادات البوت."""
    imported_rows = db_exec(
        "SELECT id, session_file FROM imported_sessions WHERE session_file IS NOT NULL AND session_file != ''",
        fetch="all") or []
    number_rows = db_exec("SELECT id FROM numbers", fetch="all") or []

    for row in number_rows:
        if row and row[0] is not None:
            stop_listed_number_monitor(int(row[0]))
    for row in imported_rows:
        if row and row[0] is not None:
            run_async(stop_imported_session_monitor(int(row[0])))
        if row and row[1]:
            cleanup_session_files(row[1])
    for owner_id in list(owner_otp_sessions):
        stop_owner_session_codes(owner_id)

    # الإبقاء على المستخدمين أنفسهم، مع تصفير أرصدتهم فقط.
    db_exec(
        "UPDATE users SET balance = 0, seller_earnings = 0, "
        "seller_earnings_reserved = 0")
    # حذف كل بيانات العمليات والمخزون دون حذف إعدادات البوت أو المستخدمين.
    for table in (
        "numbers", "imported_sessions", "transfers", "referrals",
        "payment_deposits", "ton_deposits", "vodafone_deposits",
        "sell_requests", "earnings_withdrawals"
    ):
        db_exec(f"DELETE FROM {table}")
    return len(number_rows), len(imported_rows)

def owner_section_panel(rows):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [button for row in rows for button in row]
    for index in range(0, len(buttons), 2):
        markup.row(*buttons[index:index + 2])
    markup.row(owner_back_button())
    return markup

def owner_users_panel():
    return owner_section_panel([
        [types.InlineKeyboardButton("كل المستخدمين", callback_data="owner_users_0", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)],
        [types.InlineKeyboardButton("المحظورون", callback_data="owner_banned_0", style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)],
        [types.InlineKeyboardButton("بحث عن مستخدم", callback_data="owner_search", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)],
    ])

def owner_inventory_menu_panel():
    return owner_section_panel([
        [types.InlineKeyboardButton("عرض المخزون", callback_data="owner_inventory", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER), types.InlineKeyboardButton("إضافة رقم", callback_data="owner_add_number", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER)],
        [types.InlineKeyboardButton("بحث في المخزون", callback_data="owner_inventory_search", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)],
        [types.InlineKeyboardButton("إدارة الأقسام", callback_data="owner_categories", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)],
    ])

def owner_reports_panel():
    return owner_section_panel([
        [types.InlineKeyboardButton("التقرير المالي", callback_data="owner_finance", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_STARS), types.InlineKeyboardButton("الأرباح اليومية", callback_data="owner_profit_report", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_STARS)],
        [types.InlineKeyboardButton("أكثر الدول والأقسام مبيعاً", callback_data="owner_sales_report", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_REWARD)],
        [types.InlineKeyboardButton("النشاط الأخير", callback_data="owner_activity", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_REWARD), types.InlineKeyboardButton("الإحالات", callback_data="owner_referrals", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_INVITE)],
    ])

def owner_settings_panel():
    return owner_section_panel([
        [types.InlineKeyboardButton("رسالة البدء", callback_data="owner_start_message", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_REWARD)],
        [types.InlineKeyboardButton("الاشتراك الإجباري", callback_data="owner_force_subscription", style="success")],
        [types.InlineKeyboardButton("إعدادات عامة", callback_data="owner_general_settings", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)],
        [types.InlineKeyboardButton("رقم تحويل Vodafone Cash", callback_data="owner_vodafone_number", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_VODAFONE)],
        [types.InlineKeyboardButton("سعر الجنيه مقابل الدولار", callback_data="owner_vodafone_rate", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_VODAFONE)],
        [types.InlineKeyboardButton("سعر اليورو مقابل الدولار", callback_data="owner_eur_rate", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_TRANSFER)],
        [types.InlineKeyboardButton("الحد الأدنى لسحب الأرباح", callback_data="owner_earnings_minimum", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_REWARD)],
        [types.InlineKeyboardButton("مبلغ مكافأة الإحالة", callback_data="owner_referral_reward", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_INVITE)],
        [types.InlineKeyboardButton("سعر بيع الرقم للمستخدم", callback_data="owner_sell_number_price", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_SELL_NUMBER)],
        [types.InlineKeyboardButton("قناة الإثباتات", callback_data="owner_proof_channel", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_PROOF_TYPE), types.InlineKeyboardButton("الدفع و MTProto", callback_data="owner_mtproto", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_TRANSFER)],
    ])

def owner_force_subscription_text():
    channels = mandatory_channels()
    names = "\n".join(f"• <code>{html_escape(str(username))}</code>" for _, username in channels) or "لا توجد قنوات"
    message = html_escape(str(get_setting("force_sub_message", "")))
    return f"<b>إدارة الاشتراك الإجباري</b>\n\n<b>القنوات الحالية:</b>\n{names}\n\n<b>الرسالة الحالية:</b>\n{message}"

def owner_force_subscription_panel():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton("إضافة قناة", callback_data="owner_force_add", style="success"))
    for channel_id, username in mandatory_channels():
        markup.row(types.InlineKeyboardButton(
            f"حذف {username}", callback_data=f"owner_force_delete_{channel_id}", style="danger"))
    markup.row(types.InlineKeyboardButton("تغيير رسالة الاشتراك", callback_data="owner_force_message", style="primary"))
    markup.row(owner_back_button("owner_settings_menu"))
    return markup

def owner_general_settings_text():
    return ("<b>الإعدادات العامة</b>\n\n"
            f"وضع الصيانة: <b>{'مفعل' if setting_enabled('maintenance_mode', '0') else 'متوقف'}</b>\n"
            f"CAPTCHA: <b>{'مفعل' if setting_enabled('captcha_enabled') else 'متوقف'}</b>\n"
            f"الإحالات: <b>{'مفعلة' if setting_enabled('referrals_enabled') else 'متوقفة'}</b>\n\n"
            f"عمولة التحويل الحالية: <code>{get_transfer_commission():.2f}$</code>\n\n"
            "يمكن تعديل رسالة الصيانة بإرسال نص جديد بعد اختيارها.")

def owner_general_settings_panel():
    maintenance_enabled = setting_enabled("maintenance_mode", "0")
    captcha_enabled = setting_enabled("captcha_enabled")
    referrals_enabled = setting_enabled("referrals_enabled")
    return owner_section_panel([
        [types.InlineKeyboardButton(
            "إيقاف الصيانة" if maintenance_enabled else "تشغيل الصيانة",
            callback_data="owner_toggle_maintenance",
            style="danger" if maintenance_enabled else "success")],
        [types.InlineKeyboardButton(
            "إيقاف CAPTCHA" if captcha_enabled else "تشغيل CAPTCHA",
            callback_data="owner_toggle_captcha",
            style="danger" if captcha_enabled else "success")],
        [types.InlineKeyboardButton(
            "إيقاف الإحالات" if referrals_enabled else "تشغيل الإحالات",
            callback_data="owner_toggle_referrals",
            style="danger" if referrals_enabled else "success")],
        [types.InlineKeyboardButton("تغيير عمولة التحويل", callback_data="owner_transfer_commission", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_TRANSFER)],
        [types.InlineKeyboardButton("تغيير رسالة الصيانة", callback_data="owner_maintenance_message", style="success")],
    ])

@bot.message_handler(commands=['m'])
def cmd_owner(message):
    if not is_admin(message.from_user.id):
        bot.send_message(message.chat.id, "<b>للمالك والمديرين فقط.</b>")
        return
    bot.send_message(message.chat.id, owner_dashboard_text(), reply_markup=owner_panel())

PAGE_SIZE = 21

def owner_profit_for_day(day_offset=0):
    modifier = f"{int(day_offset)} day" if day_offset else "0 day"
    sales = db_exec(
        "SELECT COALESCE(SUM(price), 0) FROM numbers "
        "WHERE status = 'sold' AND sold_at IS NOT NULL "
        f"AND date(sold_at, '+3 hours') = date('now', '+3 hours', ?)",
        (modifier,), "one")
    commissions = db_exec(
        "SELECT COALESCE(SUM(commission), 0) FROM transfers "
        "WHERE status = 'completed' "
        f"AND date(created_at, '+3 hours') = date('now', '+3 hours', ?)",
        (modifier,), "one")
    sales_value = float(sales[0] or 0) if sales else 0
    commission_value = float(commissions[0] or 0) if commissions else 0
    return sales_value + commission_value

def owner_dashboard_text():
    users = db_exec("SELECT COUNT(*) FROM users", fetch="count") or 0
    active_users = db_exec("SELECT COUNT(*) FROM users WHERE is_banned = 0", fetch="count") or 0
    banned_users = db_exec("SELECT COUNT(*) FROM users WHERE is_banned = 1", fetch="count") or 0
    new_users = db_exec("SELECT COUNT(*) FROM users WHERE created_at >= datetime('now', '-1 day')", fetch="count") or 0

    total_numbers = db_exec("SELECT COUNT(*) FROM numbers", fetch="count") or 0
    available_numbers = db_exec("SELECT COUNT(*) FROM numbers WHERE status = 'available'", fetch="count") or 0
    sold_numbers = db_exec("SELECT COUNT(*) FROM numbers WHERE status = 'sold'", fetch="count") or 0
    telegram_total = db_exec("SELECT COUNT(*) FROM numbers WHERE lower(platform) = 'telegram'", fetch="count") or 0
    whatsapp_total = db_exec("SELECT COUNT(*) FROM numbers WHERE lower(platform) = 'whatsapp'", fetch="count") or 0
    telegram_available = db_exec(
        "SELECT COUNT(*) FROM numbers WHERE lower(platform) = 'telegram' AND status = 'available'",
        fetch="count") or 0
    whatsapp_available = db_exec(
        "SELECT COUNT(*) FROM numbers WHERE lower(platform) = 'whatsapp' AND status = 'available'",
        fetch="count") or 0
    sold_value_row = db_exec("SELECT COALESCE(SUM(price), 0) FROM numbers WHERE status = 'sold'", fetch="one")
    sold_value = float(sold_value_row[0] or 0) if sold_value_row else 0

    balance_row = db_exec("SELECT COALESCE(SUM(balance), 0) FROM users", fetch="one")
    total_balance = float(balance_row[0] or 0) if balance_row else 0
    transfer_count = db_exec("SELECT COUNT(*) FROM transfers WHERE status = 'completed'", fetch="count") or 0
    transfer_row = db_exec("SELECT COALESCE(SUM(amount), 0), COALESCE(SUM(commission), 0) FROM transfers WHERE status = 'completed'", fetch="one")
    transfer_volume = float(transfer_row[0] or 0) if transfer_row else 0
    commissions = float(transfer_row[1] or 0) if transfer_row else 0
    referrals = db_exec("SELECT COUNT(*) FROM referrals", fetch="count") or 0
    today_profit = owner_profit_for_day(0)
    yesterday_profit = owner_profit_for_day(-1)

    return (
        "<b>الملخص العام</b>\n"
        "<i>بيانات مباشرة من قاعدة البيانات</i>\n\n"
        f"<b>المستخدمون</b>\n"
        f"├ الإجمالي: <code>{users}</code>\n"
        f"├ النشطون: <code>{active_users}</code>\n"
        f"├ المحظورون: <code>{banned_users}</code>\n"
        f"└ الجدد خلال 24 ساعة: <code>{new_users}</code>\n\n"
        f"<b>الأرقام</b>\n"
        f"├ تيليجرام: <code>{telegram_total}</code> (المتاح: <code>{telegram_available}</code>)\n"
        f"├ واتساب: <code>{whatsapp_total}</code> (المتاح: <code>{whatsapp_available}</code>)\n"
        f"├ الإجمالي: <code>{total_numbers}</code>\n"
        f"├ المتاحة: <code>{available_numbers}</code>\n"
        f"└ المباعة: <code>{sold_numbers}</code> بقيمة <code>{format_money(sold_value)}$</code>\n\n"
        f"<b>الأرباح</b>\n"
        f"├ اليوم: <code>{format_money(today_profit)}$</code>\n"
        f"└ أمس: <code>{format_money(yesterday_profit)}$</code>\n\n"
        f"<b>الحركة المالية</b>\n"
        f"├ أرصدة المستخدمين: <code>{format_money(total_balance)}$</code>\n"
        f"├ التحويلات المكتملة: <code>{transfer_count}</code>\n"
        f"├ حجم التحويلات: <code>{format_money(transfer_volume)}$</code>\n"
        f"├ العمولات: <code>{format_money(commissions)}$</code>\n"
        f"└ الإحالات: <code>{referrals}</code>"
    )

def owner_proof_channel_text():
    current = html_escape(str(proof_chat_id()))
    return (
        "<b>إعداد قناة الإثباتات</b>\n\n"
        f"القناة الحالية: <code>{current}</code>\n\n"
        "<b>أرسل معرف القناة أو الجروب الجديد:</b>\n"
        "مثال: <code></code>\n"
        "أو أرسل Chat ID مثل: <code>-1001234567890</code>\n\n"
        "<i>يجب أن يكون البوت مضافاً إلى الوجهة ولديه صلاحية إرسال الرسائل.</i>"
    )

def owner_mtproto_text():
    configured = payment_account_is_configured()
    status = (
        f"<b>مرتبط ويعمل</b>\nالحساب: <code>{html_escape(str(payment_account_username()))}</code>"
        if configured
        else "<b>غير مرتبط</b>\nلم يتم ربط حساب MTProto بعد."
    )
    return (
        "<b>إعدادات الدفع التلقائي</b>\n\n"
        f"{status}\n\n"
        f"حساب الاستلام الثابت: <code>{payment_account_username()}</code>\n"
        f"سعر النجمة المحتسب: <code>{format_stars_usd_rate()}$</code>\n"
        f"مدة الفاتورة: <code>{PAYMENT_DEPOSIT_EXPIRY_MINUTES} دقيقة</code>\n\n"
        "الحساب المرتبط يجب أن يكون حساب مستخدم MTProto وليس Bot. "
        "بعد الربط سيقرأ البوت Stars الواردة ورسائل Gift تلقائياً."
    )

def owner_mtproto_panel():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton(
        "ربط أو إعادة ربط حساب MTProto",
        callback_data="owner_mtproto_connect",
        style="success"))
    markup.row(types.InlineKeyboardButton(
        "تعديل سعر النجمة بالدولار",
        callback_data="owner_stars_rate",
        style="primary"))
    if payment_account_is_configured():
        markup.row(types.InlineKeyboardButton(
            "إيقاف مراقبة الدفع",
            callback_data="owner_mtproto_stop",
            style="danger"))
    markup.row(owner_back_button())
    return markup

def owner_back_button(callback_data="owner_back"):
    return types.InlineKeyboardButton("رجوع إلى لوحة المالك", callback_data=callback_data, style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT)

def users_page(page, banned_only=False):
    page = max(0, int(page))
    where = " WHERE is_banned = 1" if banned_only else ""
    total = db_exec(f"SELECT COUNT(*) FROM users{where}", fetch="count") or 0
    rows = db_exec(
        f"SELECT user_id, first_name, username, balance, is_banned FROM users{where} "
        "ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (PAGE_SIZE, page * PAGE_SIZE), "all")
    m = types.InlineKeyboardMarkup(row_width=3)
    btns = []
    for u in rows:
        label = (u[1] or str(u[0]))[:10]
        mark = "محظور" if u[4] else "نشط"
        btns.append(types.InlineKeyboardButton(f"{label} - {mark}", callback_data=f"owner_user_{u[0]}"))
    for i in range(0, len(btns), 3): m.row(*btns[i:i+3])
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    nav = []
    prefix = "owner_banned_" if banned_only else "owner_users_"
    if page > 0: nav.append(types.InlineKeyboardButton("السابق", callback_data=f"{prefix}{page-1}"))
    nav.append(types.InlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="owner_noop", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    if (page + 1) * PAGE_SIZE < total: nav.append(types.InlineKeyboardButton("التالي", callback_data=f"{prefix}{page+1}"))
    if nav: m.row(*nav)
    m.row(
        types.InlineKeyboardButton("بحث", callback_data="owner_search"),
        types.InlineKeyboardButton("المحظورون" if not banned_only else "الكل",
                                    callback_data="owner_banned_0" if not banned_only else "owner_users_0"))
    m.row(owner_back_button())
    return m, total

def show_user_details(call, uid):
    u = db_exec(
        "SELECT user_id, first_name, username, balance, is_banned, created_at "
        "FROM users WHERE user_id = ?", (uid,), "one")
    if not u: return
    status = "محظور" if u[4] else "نشط"
    sent_count = db_exec(
        "SELECT COUNT(*) FROM transfers WHERE sender_id = ? AND status = 'completed'", (uid,), "count") or 0
    received_count = db_exec(
        "SELECT COUNT(*) FROM transfers WHERE receiver_id = ? AND status = 'completed'", (uid,), "count") or 0
    purchased_count = db_exec(
        "SELECT COUNT(*) FROM numbers WHERE buyer_id = ?", (uid,), "count") or 0
    referrals_count = db_exec(
        "SELECT COUNT(*) FROM referrals WHERE referrer_id = ?", (uid,), "count") or 0
    username = f"@{u[2]}" if u[2] and u[2] != "لا يوجد" else "لا يوجد"
    text = (
        "<b>ملف المستخدم</b>\n\n"
        f"الأيدي: <code>{u[0]}</code>\n"
        f"الاسم: {u[1] or 'غير معروف'}\n"
        f"المستخدم: {username}\n"
        f"الرصيد: <code>{format_money(float(u[3] or 0))}$</code>\n"
        f"الحالة: {status}\n"
        f"الانضمام: <code>{u[5] or 'غير معروف'}</code>\n\n"
        f"<b>النشاط</b>\n"
        f"├ تحويلات مرسلة: <code>{sent_count}</code>\n"
        f"├ تحويلات مستلمة: <code>{received_count}</code>\n"
        f"├ أرقام مشتراة: <code>{purchased_count}</code>\n"
        f"└ إحالات: <code>{referrals_count}</code>"
    )
    m = types.InlineKeyboardMarkup(row_width=2)
    m.row(
        types.InlineKeyboardButton("إضافة رصيد", callback_data=f"owner_addbal_{uid}"),
        types.InlineKeyboardButton("خصم رصيد", callback_data=f"owner_subbal_{uid}"))
    m.row(types.InlineKeyboardButton("فك الحظر" if u[4] else "حظر", callback_data=f"owner_{'unban' if u[4] else 'ban'}_{uid}"))
    m.row(
        types.InlineKeyboardButton("رسالة", callback_data=f"owner_msg_{uid}"),
        types.InlineKeyboardButton("سجل النشاط", callback_data=f"owner_user_activity_{uid}"))
    m.row(types.InlineKeyboardButton("رجوع إلى المستخدمين", callback_data="owner_users_0"))
    try:
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=m)
    except: pass

def show_user_activity(call, uid):
    u = db_exec("SELECT first_name, username FROM users WHERE user_id = ?", (uid,), "one")
    if not u:
        safe_answer_callback_query(call.id, "المستخدم غير موجود", show_alert=True)
        return
    transfers = db_exec(
        "SELECT sender_id, receiver_id, amount, commission, status, created_at "
        "FROM transfers WHERE sender_id = ? OR receiver_id = ? ORDER BY id DESC LIMIT 8",
        (uid, uid), "all")
    numbers = db_exec(
        "SELECT phone, platform, price, status, created_at FROM numbers "
        "WHERE buyer_id = ? ORDER BY id DESC LIMIT 5", (uid,), "all")
    text = f"<b>سجل نشاط {u[0] or uid}</b>\nالأيدي: <code>{uid}</code>\n\n"
    text += "<b>آخر التحويلات</b>\n"
    if transfers:
        for row in transfers:
            direction = "إرسال" if row[0] == uid else "استلام"
            text += f"• {direction} | {format_money(float(row[2] or 0))}$ | {row[5] or '-'}\n"
    else:
        text += "• لا توجد تحويلات\n"
    text += "\n<b>آخر الأرقام المشتراة</b>\n"
    if numbers:
        for row in numbers:
            text += f"• {row[0]} | {row[1]} | {format_money(float(row[2] or 0))}$ | {row[4] or '-'}\n"
    else:
        text += "• لا توجد أرقام مشتراة\n"
    m = types.InlineKeyboardMarkup().row(
        types.InlineKeyboardButton("ملف المستخدم", callback_data=f"owner_user_{uid}"),
        owner_back_button("owner_users_0"))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=m)

def owner_inventory_panel(call):
    telegram_count = db_exec("SELECT COUNT(*) FROM numbers WHERE platform = 'telegram' AND status != 'sold'", fetch="count") or 0
    whatsapp_count = db_exec("SELECT COUNT(*) FROM numbers WHERE platform = 'whatsapp' AND status != 'sold'", fetch="count") or 0
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton(f"تيليجرام ({telegram_count})", callback_data="owner_numbers_telegram_0", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_TELEGRAM),
        types.InlineKeyboardButton(f"واتساب ({whatsapp_count})", callback_data="owner_numbers_whatsapp_0", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_WHATSAPP))
    markup.row(
        types.InlineKeyboardButton("كل الأرقام", callback_data="owner_numbers_all_0", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT),
        types.InlineKeyboardButton("إضافة رقم", callback_data="owner_add_number", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER))
    markup.row(owner_back_button())
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=("<b>مخزون الأرقام</b>\n\n"
              "اختر المنصة لعرض الأرقام وإدارتها."),
        reply_markup=markup)

def numbers_page(call, page, platform=None):
    page = max(0, int(page))
    if platform in ("telegram", "whatsapp"):
        where = " WHERE platform = ? AND status != 'sold'"
    else:
        where = " WHERE status != 'sold'"
    params = (platform,) if where else ()
    total = db_exec("SELECT COUNT(*) FROM numbers" + where, params, fetch="count") or 0
    rows = db_exec(
        "SELECT id, country_code, phone, platform, price, status FROM numbers" + where +
        " ORDER BY id DESC LIMIT ? OFFSET ?", params + (15, page * 15), "all")
    markup = types.InlineKeyboardMarkup(row_width=1)
    for row in rows:
        status_label = {"available": "متاح", "rented": "مؤجر", "sold": "مباع", "hidden": "مخفي"}.get(row[5], row[5] or "غير معروف")
        platform_label = "تليجرام" if row[3] == "telegram" else "واتساب"
        label = f"#{row[0]} | {row[2]} | {format_money(float(row[4] or 0))}$ | {platform_label} | {status_label}"
        markup.row(types.InlineKeyboardButton(label, callback_data=f"owner_number_{row[0]}", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER))
    total_pages = max(1, (total + 14) // 15)
    nav = []
    prefix = platform or "all"
    if page > 0: nav.append(types.InlineKeyboardButton("السابق", callback_data=f"owner_numbers_{prefix}_{page-1}", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    nav.append(types.InlineKeyboardButton(f"{page+1}/{total_pages}", callback_data="owner_noop", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    if (page + 1) * 15 < total: nav.append(types.InlineKeyboardButton("التالي", callback_data=f"owner_numbers_{prefix}_{page+1}", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    if nav: markup.row(*nav)
    markup.row(
        types.InlineKeyboardButton("تيليجرام", callback_data="owner_numbers_telegram_0", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_TELEGRAM),
        types.InlineKeyboardButton("واتساب", callback_data="owner_numbers_whatsapp_0", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_WHATSAPP))
    markup.row(types.InlineKeyboardButton("إضافة رقم", callback_data="owner_add_number", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER), owner_back_button("owner_inventory"))
    title = "كل الأرقام" if not platform else ("مخزون تيليجرام" if platform == "telegram" else "مخزون واتساب")
    extra = " AND status = 'available'"
    available = db_exec("SELECT COUNT(*) FROM numbers" + where + extra, params, fetch="count") or 0
    hidden = db_exec("SELECT COUNT(*) FROM numbers" + where + " AND status = 'hidden'", params, fetch="count") or 0
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=(f"<b>{title}</b>\n\n"
              f"الإجمالي: <code>{total}</code>   المتاح: <code>{available}</code>   المخفي: <code>{hidden}</code>\n"
              "اضغط على أي رقم لعرض التفاصيل والتحكمات."),
        reply_markup=markup)

def show_number_details(call, number_id):
    row = db_exec(
        "SELECT n.id, n.country_code, n.phone, n.platform, n.price, n.session_file, n.password, n.status, n.buyer_id, n.created_at, n.details, c.name, n.seller_id "
        "FROM numbers n LEFT JOIN number_categories c ON c.id = n.category_id WHERE n.id = ?", (number_id,), "one")
    if not row:
        safe_answer_callback_query(call.id, "الرقم غير موجود أو تم حذفه مسبقاً", show_alert=True)
        owner_inventory_panel(call)
        return
    buyer = db_exec("SELECT first_name, username FROM users WHERE user_id = ?", (row[8],), "one") if row[8] else None
    buyer_text = f"{html_escape(str(buyer[0] or row[8]))} (<code>{row[8]}</code>)" if buyer else "لم يتم التخصيص"
    seller = db_exec("SELECT first_name, username FROM users WHERE user_id = ?", (row[12],), "one") if row[12] else None
    seller_text = f"{html_escape(str(seller[0] or row[12]))} (<code>{row[12]}</code>)" if seller else "البوت"
    status = {"available":"متاح للبيع", "rented":"مؤجر", "sold":"مباع", "hidden":"مخفي عن المستخدمين"}.get(row[7], row[7] or "غير معروف")
    platform_label = "تليجرام" if row[3] == "telegram" else "واتساب"
    text = (f"<b>إدارة الرقم #{row[0]}</b>\n" "━━━━━━━━━━━━━━\n\n"
            f"<b>الرقم:</b> <code>{html_escape(str(row[2]))}</code>\n"
            f"<b>المنصة:</b> {platform_label}\n"
            f"<b>الدولة:</b> {html_escape(str(row[1] or 'غير معروف'))}\n"
            f"<b>السعر:</b> <code>{format_money(float(row[4] or 0))}$</code>\n"
            f"<b>القسم:</b> {html_escape(str(row[11] or 'غير محدد'))}\n"
            f"<b>الحالة:</b> {status}\n"
            f"<b>البائع:</b> {seller_text}\n"
            f"<b>المشتري:</b> {buyer_text}\n"
            f"<b>تاريخ الإضافة:</b> <code>{row[9] or 'غير معروف'}</code>\n"
            f"<b>التفاصيل:</b>\n{row[10] or '<i>لا توجد تفاصيل</i>'}")
    markup = types.InlineKeyboardMarkup(row_width=2)
    if row[7] == "hidden":
        markup.row(types.InlineKeyboardButton("إظهار للمستخدمين", callback_data=f"owner_number_show_{number_id}", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_REWARD))
    elif row[7] == "available":
        markup.row(types.InlineKeyboardButton("إخفاء من البيع", callback_data=f"owner_number_hide_{number_id}", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    markup.row(
        types.InlineKeyboardButton("تعديل السعر", callback_data=f"owner_number_price_{number_id}", style="primary"),
        types.InlineKeyboardButton("نقل إلى قسم", callback_data=f"owner_number_move_{number_id}", style="success"))
    markup.row(types.InlineKeyboardButton("حذف الرقم نهائياً", callback_data=f"owner_number_delete_{number_id}", style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_SELL_NUMBER))
    platform_key = row[3] if row[3] in ("telegram", "whatsapp") else "all"
    markup.row(types.InlineKeyboardButton("رجوع للمخزون", callback_data=f"owner_numbers_{platform_key}_0", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT), owner_back_button("owner_inventory"))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=markup)

def owner_finance_text():
    balance = db_exec("SELECT COALESCE(SUM(balance), 0) FROM users", fetch="one")
    transfers = db_exec(
        "SELECT COUNT(*), COALESCE(SUM(amount), 0), COALESCE(SUM(commission), 0) "
        "FROM transfers WHERE status = 'completed'", fetch="one")
    sales = db_exec(
        "SELECT COUNT(*), COALESCE(SUM(price), 0) FROM numbers WHERE status = 'sold'", fetch="one")
    available = db_exec("SELECT COALESCE(SUM(price), 0) FROM numbers WHERE status = 'available'", fetch="one")
    return (
        "<b>التقرير المالي</b>\n\n"
        f"<b>الأرصدة الحالية</b>\n└ إجمالي أرصدة المستخدمين: <code>{format_money(float((balance or [0])[0] or 0))}$</code>\n\n"
        f"<b>التحويلات</b>\n"
        f"├ العدد: <code>{(transfers or [0])[0]}</code>\n"
        f"├ الحجم: <code>{format_money(float((transfers or [0, 0])[1] or 0))}$</code>\n"
        f"└ العمولات: <code>{format_money(float((transfers or [0, 0, 0])[2] or 0))}$</code>\n\n"
        f"<b>المبيعات</b>\n"
        f"├ الأرقام المباعة: <code>{(sales or [0])[0]}</code>\n"
        f"├ قيمة المبيعات: <code>{format_money(float((sales or [0, 0])[1] or 0))}$</code>\n"
        f"└ قيمة المخزون المتاح: <code>{format_money(float((available or [0])[0] or 0))}$</code>"
    )

def owner_activity_text():
    users = db_exec(
        "SELECT user_id, first_name, username, created_at FROM users ORDER BY created_at DESC LIMIT 5", fetch="all")
    transfers = db_exec(
        "SELECT sender_id, receiver_id, amount, created_at FROM transfers ORDER BY id DESC LIMIT 5", fetch="all")
    numbers = db_exec(
        "SELECT phone, platform, price, status, created_at FROM numbers ORDER BY id DESC LIMIT 5", fetch="all")
    text = "<b>النشاط الأخير</b>\n\n<b>آخر المستخدمين</b>\n"
    text += "".join(f"• {r[1] or r[0]} | <code>{r[0]}</code> | {r[3] or '-'}\n" for r in users) or "• لا يوجد\n"
    text += "\n<b>آخر التحويلات</b>\n"
    text += "".join(f"• {r[0]} إلى {r[1]} | {format_money(float(r[2] or 0))}$ | {r[3] or '-'}\n" for r in transfers) or "• لا يوجد\n"
    text += "\n<b>آخر الأرقام</b>\n"
    text += "".join(f"• {r[0]} | {r[1]} | {format_money(float(r[2] or 0))}$ | {r[3]}\n" for r in numbers) or "• لا يوجد\n"
    return text

def owner_referrals_text():
    total = db_exec("SELECT COUNT(*) FROM referrals", fetch="count") or 0
    rewards = db_exec("SELECT COALESCE(SUM(reward), 0) FROM referrals", fetch="one")
    top = db_exec(
        "SELECT referrer_id, COUNT(*) AS total FROM referrals GROUP BY referrer_id "
        "ORDER BY total DESC LIMIT 8", fetch="all")
    text = (
        "<b>تقرير الإحالات</b>\n\n"
        f"إجمالي الإحالات: <code>{total}</code>\n"
        f"إجمالي المكافآت المسجلة: <code>{format_money(float((rewards or [0])[0] or 0))}$</code>\n\n"
        "<b>الأكثر إحالة</b>\n"
    )
    text += "".join(f"• <code>{r[0]}</code> — {r[1]} إحالة\n" for r in top) or "• لا توجد إحالات بعد\n"
    return text

def _entity_attr(entity, name, default=None):
    if isinstance(entity, dict):
        value = entity.get(name, default)
    else:
        value = getattr(entity, name, default)
    if value is not None and value != default:
        return value
    class_name = type(entity).__name__.lower()
    if name == "type":
        type_map = {
            "messageentitybold": "bold",
            "messageentityitalic": "italic",
            "messageentityunderline": "underline",
            "messageentitystrike": "strikethrough",
            "messageentityspoiler": "spoiler",
            "messageentitycode": "code",
            "messageentitypre": "pre",
            "messageentityblockquote": "blockquote",
            "messageentityexpandableblockquote": "expandable_blockquote",
            "messageentitytexturl": "text_link",
            "messageentitytextmention": "text_mention",
            "messageentitycustomemoji": "custom_emoji",
        }
        return type_map.get(class_name, default)
    if name == "custom_emoji_id" and "customemoji" in class_name:
        return getattr(entity, "document_id", default)
    return value

def telegram_rich_text_to_html(text, entities=None):
    if not text:
        return ""
    entities = entities or []
    utf16_positions = [0]
    for char in text:
        utf16_positions.append(utf16_positions[-1] + (2 if ord(char) > 0xFFFF else 1))

    spans = []
    for entity_index, entity in enumerate(entities):
        entity_type = _entity_attr(entity, "type", "")
        offset = _entity_attr(entity, "offset", 0)
        length = _entity_attr(entity, "length", 0)
        try:
            start = next((i for i, value in enumerate(utf16_positions) if value >= offset), 0)
            end_target = offset + length
            end = next((i for i, value in enumerate(utf16_positions) if value >= end_target), len(text))
        except (TypeError, ValueError):
            continue
        if start >= end or end > len(text):
            continue
        custom_id = _entity_attr(entity, "custom_emoji_id")
        url = _entity_attr(entity, "url")
        if entity_type == "bold":
            tag = ("<b>", "</b>")
        elif entity_type == "italic":
            tag = ("<i>", "</i>")
        elif entity_type == "underline":
            tag = ("<u>", "</u>")
        elif entity_type in ("strikethrough", "strike"):
            tag = ("<s>", "</s>")
        elif entity_type == "spoiler":
            tag = ("<tg-spoiler>", "</tg-spoiler>")
        elif entity_type == "code":
            tag = ("<code>", "</code>")
        elif entity_type == "pre":
            language = _entity_attr(entity, "language")
            if language:
                safe_language = html_escape(str(language), quote=True)
                tag = (f'<pre><code class="language-{safe_language}">', "</code></pre>")
            else:
                tag = ("<pre>", "</pre>")
        elif entity_type == "blockquote":
            tag = ("<blockquote>", "</blockquote>")
        elif entity_type == "expandable_blockquote":
            tag = ("<blockquote expandable>", "</blockquote>")
        elif entity_type == "text_link" and url:
            tag = (f'<a href="{html_escape(str(url), quote=True)}">', "</a>")
        elif entity_type == "text_mention":
            user = _entity_attr(entity, "user")
            user_id = _entity_attr(user, "id") if user else None
            tag = (f'<a href="tg://user?id={user_id}">', "</a>") if user_id else None
        elif entity_type == "custom_emoji" and custom_id:
            tag = (f'<tg-emoji emoji-id="{html_escape(str(custom_id), quote=True)}">', "</tg-emoji>")
        else:
            tag = None
        if tag:
            spans.append((start, end, entity_index, tag[0], tag[1]))

    starts = {}
    ends = {}
    for start, end, entity_index, open_tag, close_tag in spans:
        starts.setdefault(start, []).append((end, entity_index, open_tag, close_tag))
        ends.setdefault(end, []).append((start, entity_index, open_tag, close_tag))

    output = []
    for position in range(len(text) + 1):
        for start, entity_index, open_tag, close_tag in sorted(
            ends.get(position, []), key=lambda item: (item[0], item[1]), reverse=True):
            output.append(close_tag)
        for end, entity_index, open_tag, close_tag in sorted(
            starts.get(position, []), key=lambda item: (-item[0], item[1])):
            output.append(open_tag)
        if position < len(text):
            output.append(html_escape(text[position]))
    rendered = "".join(output)
    return re.sub(
        r"\[\s*(\d{8,25})\s*\]",
        lambda match: f'<tg-emoji emoji-id="{match.group(1)}">🙂</tg-emoji>',
        rendered)

# ================== Telethon Session ==================
async def safe_telethon_disconnect(client):
    """إغلاق Telethon بأمان حتى لا يتوقف البوت إذا كانت SQLite مغلقة مسبقاً."""
    if client is None:
        return
    try:
        await client.disconnect()
    except Exception as exc:
        # يحدث هذا أحياناً عندما تكون جلسة Telethon أغلقت قاعدة SQLite مسبقاً.
        print(f"تم تجاوز خطأ إغلاق جلسة Telethon: {exc}")
        try:
            sender = getattr(client, "_sender", None)
            if sender is not None:
                client._sender = None
        except Exception:
            pass


def _reopen_closed_telethon_session(client):
    """إعادة فتح قاعدة جلسة Telethon إذا أُغلقت بالخطأ أثناء إعادة الاستخدام."""
    session = getattr(client, "session", None)
    connection = getattr(session, "_conn", None)
    try:
        if connection is not None:
            connection.execute("SELECT 1")
        return False
    except Exception as exc:
        if not isinstance(exc, sqlite3.ProgrammingError):
            return False
    filename = getattr(session, "filename", None)
    if not filename or filename == ":memory:":
        return False
    try:
        client.session = SQLiteSession(filename)
        client._sender = None
        print(f"تمت إعادة فتح جلسة Telethon: {filename}")
        return True
    except Exception as exc:
        print(f"تعذر إعادة فتح جلسة Telethon: {exc}")
        return False


async def ensure_telethon_connected(client, attempts=3):
    if client is None or not hasattr(client, "connect"):
        raise RuntimeError("عميل Telethon غير موجود لمراقبة الجلسة")
    last_error = None
    for attempt in range(attempts):
        try:
            _reopen_closed_telethon_session(client)
            if client.is_connected():
                return True
            await client.connect()
            if client.is_connected():
                return True
            last_error = ConnectionError("Telethon لم يحافظ على الاتصال")
        except Exception as exc:
            last_error = exc

        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass
        if attempt < attempts - 1:
            await asyncio.sleep(1.5)

    if last_error:
        raise last_error
    return False

async def send_login_code_with_retry(client, phone, attempts=3):
    last_error = None
    for attempt in range(attempts):
        try:
            await ensure_telethon_connected(client)
            return await client.send_code_request(phone)
        except Exception as exc:
            last_error = exc
            try:
                await safe_telethon_disconnect(client)
            except Exception:
                pass
            if attempt < attempts - 1:
                await asyncio.sleep(1.5)
    raise last_error

async def start_telegram_session(chat_id, phone):
    state = user_states.get(chat_id, {})
    if str(state.get("platform", "")).strip().lower() != "telegram":
        print(f"تم منع تسجيل Telegram لمنصة {state.get('platform')!r}: {phone}")
        return
    session_name = os.path.join(SESSIONS_DIR, phone.replace('+','').replace(' ',''))
    client = TelegramClient(session_name, API_ID, API_HASH, loop=_telethon_loop)
    try:
        sent = await send_login_code_with_retry(client, phone)
        secure_session_file(session_name)
        st = user_states.get(chat_id, {})
        st["step"] = "add_number_code"
        st["phone_code_hash"] = sent.phone_code_hash
        st["client"] = client
        st["session_name"] = session_name
        user_states[chat_id] = st
        bot.send_message(
            chat_id, f"<b>تم إرسال الكود إلى {phone}</b>\n<b>أرسل الكود:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel")))
    except Exception as e:
        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass
        cleanup_session_files(session_name)
        user_states.pop(chat_id, None)
        bot.send_message(
            chat_id, f"<b>فشل تسجيل الدخول: {e}</b>",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))

async def finish_signin(chat_id):
    st = user_states.get(chat_id, {})
    try: await safe_telethon_disconnect(st.get("client"))
    except: pass
    if listed_number_duplicate(st.get("phone"), st.get("platform")):
        bot.send_message(
            chat_id,
            "<b>هذا الرقم معروض للبيع بالفعل ولا يمكن إضافته مرة أخرى.</b>",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        user_states.pop(chat_id, None)
        return
    db_exec(
        "INSERT INTO numbers "
        "(country_code, phone, platform, price, session_file, password, details, status, category_id, seller_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, 'available', ?, ?)",
        (st.get("country", ""), st.get("phone"), st.get("platform"), st.get("price"),
         st.get("session_name"), st.get("password", ""), st.get("details", ""),
         st.get("category_id"), chat_id))
    bot.send_message(
        chat_id,
        f"<b>تم تسجيل الجلسة</b>\nالرقم: {st.get('phone')}\nالمنصة: {st.get('platform')}\nالسعر: {st.get('price')}$",
        reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
    user_states.pop(chat_id, None)

async def sign_in_code(chat_id, code):
    st = user_states.get(chat_id, {})
    if str(st.get("platform", "")).strip().lower() != "telegram":
        print(f"تم منع كود Telegram لمنصة {st.get('platform')!r}")
        user_states.pop(chat_id, None)
        return
    try:
        await ensure_telethon_connected(st["client"])
        await st["client"].sign_in(phone=st.get("phone"), code=code, phone_code_hash=st["phone_code_hash"])
    except errors.SessionPasswordNeededError:
        st["step"] = "add_number_2fa"
        user_states[chat_id] = st
        bot.send_message(
            chat_id, "<b>أرسل كلمة المرور:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel")))
        return
    except Exception as e:
        cleanup_session_files(st.get("session_name"))
        try:
            await safe_telethon_disconnect(st.get("client"))
        except Exception:
            pass
        bot.send_message(
            chat_id, f"<b>فشل تسجيل الدخول: {e}</b>",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        user_states.pop(chat_id, None)
        return
    await finish_signin(chat_id)

async def sign_in_2fa(chat_id, password):
    st = user_states.get(chat_id, {})
    if str(st.get("platform", "")).strip().lower() != "telegram":
        print(f"تم منع 2FA Telegram لمنصة {st.get('platform')!r}")
        user_states.pop(chat_id, None)
        return
    try:
        await ensure_telethon_connected(st["client"])
        await st["client"].sign_in(password=password)
        await finish_signin(chat_id)
    except Exception as e:
        cleanup_session_files(st.get("session_name"))
        try:
            await safe_telethon_disconnect(st.get("client"))
        except Exception:
            pass
        bot.send_message(
            chat_id, f"<b>فشل تسجيل الدخول: {e}</b>",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        user_states.pop(chat_id, None)


def sell_number_menu(call):
    user_id = call.from_user.id
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton(
        "بيع رقم", callback_data="sell_number_start", style="danger",
        icon_custom_emoji_id=CUSTOM_EMOJI_SELL_NUMBER))
    markup.row(types.InlineKeyboardButton(
        "أرقامي المُباعة", url=seller_page_url(user_id), style="primary"))
    markup.row(types.InlineKeyboardButton(
        "الأرباح", callback_data="seller_earnings", style="success",
        icon_custom_emoji_id=CUSTOM_EMOJI_REWARD))
    markup.row(types.InlineKeyboardButton(
        "رجوع", callback_data="back_main", style="primary",
        icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text="<b>إدارة أرقامك</b>\n\nاختر العملية التي تريد تنفيذها:",
        reply_markup=markup)

def seller_earnings_menu(call):
    total, available = get_seller_earnings(call.from_user.id)
    text = (
        "<b>أرباح بيع الأرقام</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>إجمالي الأرباح:</b> <code>{format_user_money(call.from_user.id, total)}</code>\n"
        f"<b>المبلغ المحجوز لطلبات معلقة:</b> <code>{format_user_money(call.from_user.id, total - available)}</code>\n"
        f"<b>المتاح للسحب:</b> <code>{format_user_money(call.from_user.id, available)}</code>\n\n"
        "هذه الأرباح منفصلة تماماً عن رصيدك العادي، ولا يمكن استخدامها للشراء أو التحويل.\n"
        f"الحد الأدنى للسحب: <code>{format_user_money(call.from_user.id, get_min_earnings_withdrawal_usd())}</code>")
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton(
        "سحب الأربـاح", callback_data="earnings_withdraw_start",
        style="success", icon_custom_emoji_id=CUSTOM_EMOJI_REWARD))
    markup.row(types.InlineKeyboardButton(
        "رجوع", callback_data="sell_number", style="primary",
        icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=text, reply_markup=markup)

def earnings_withdraw_method_menu(call):
    _, available = get_seller_earnings(call.from_user.id)
    if available < get_min_earnings_withdrawal_usd():
        bot.answer_callback_query(
            call.id,
            f"الحد الأدنى للسحب هو {format_user_money(call.from_user.id, get_min_earnings_withdrawal_usd())}",
            show_alert=True)
        return
    safe_answer_callback_query(call.id)
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton(
        "Vodafone Cash", callback_data="earnings_withdraw_vodafone",
        style="success", icon_custom_emoji_id=CUSTOM_EMOJI_VODAFONE))
    markup.row(types.InlineKeyboardButton(
        "Telegram Stars", callback_data="earnings_withdraw_stars",
        style="success", icon_custom_emoji_id=CUSTOM_EMOJI_STARS))
    markup.row(types.InlineKeyboardButton(
        "رجوع", callback_data="seller_earnings", style="primary"))
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=(
            "<b>اختيار طريقة سحب الأرباح</b>\n\n"
            f"المتاح للسحب: <code>{format_user_money(call.from_user.id, available)}</code>\n"
            "اختر الطريقة التي تريد استلام أرباحك بها:"),
        reply_markup=markup)

def prepare_earnings_stars_withdrawal(call):
    _, available = get_seller_earnings(call.from_user.id)
    if available < get_min_earnings_withdrawal_usd():
        bot.answer_callback_query(
            call.id,
            f"الحد الأدنى للسحب هو {format_user_money(call.from_user.id, get_min_earnings_withdrawal_usd())}",
            show_alert=True)
        return
    rate = get_stars_usd_rate_decimal()
    stars = int((available / rate).to_integral_value(rounding=ROUND_FLOOR))
    amount_usd = Decimal(stars) * rate
    if stars < MIN_STARS_PER_PAYMENT or amount_usd <= 0:
        safe_answer_callback_query(call.id, "تعذر حساب عدد النجوم للسحب", show_alert=True)
        return
    user_states[call.message.chat.id] = {
        "step": "earnings_withdraw_confirm",
        "withdraw_method": "stars",
        "stars": stars,
        "amount_usd": format(amount_usd, "f"),
    }
    safe_answer_callback_query(call.id)
    markup = types.InlineKeyboardMarkup(row_width=2).row(
        types.InlineKeyboardButton(
            "تأكيد", callback_data="earnings_withdraw_confirm",
            style="success", icon_custom_emoji_id=CUSTOM_EMOJI_SUCCESS),
        types.InlineKeyboardButton(
            "رفض", callback_data="earnings_withdraw_cancel",
            style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_FAILURE))
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=earnings_withdrawal_confirmation_text("stars", amount_usd, stars=stars, user_id=call.from_user.id),
        reply_markup=markup)

def prepare_earnings_vodafone_withdrawal(call):
    _, available = get_seller_earnings(call.from_user.id)
    if available < get_min_earnings_withdrawal_usd():
        bot.answer_callback_query(
            call.id,
            f"الحد الأدنى للسحب هو {format_user_money(call.from_user.id, get_min_earnings_withdrawal_usd())}",
            show_alert=True)
        return
    user_states[call.message.chat.id] = {
        "step": "earnings_withdraw_vodafone_phone"}
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=(
            "<b>سحب الأرباح عبر Vodafone Cash</b>\n\n"
            f"المبلغ المتاح للسحب: <code>{format_user_money(call.from_user.id, available)}</code>\n"
            "أرسل الآن رقم Vodafone Cash الذي تريد استلام المبلغ عليه:"),
        reply_markup=types.InlineKeyboardMarkup().row(
            types.InlineKeyboardButton(
                "رفض", callback_data="earnings_withdraw_cancel",
                style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_FAILURE)))

def prepare_earnings_vodafone_confirmation(message, phone):
    _, available = get_seller_earnings(message.from_user.id)
    if available < get_min_earnings_withdrawal_usd():
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>الحد الأدنى للسحب هو {format_user_money(message.from_user.id, get_min_earnings_withdrawal_usd())}.</b>",
            reply_markup=main_menu())
        return
    user_states[message.chat.id] = {
        "step": "earnings_withdraw_confirm",
        "withdraw_method": "vodafone",
        "vodafone_phone": phone,
        "amount_usd": format(available.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f"),
    }
    markup = types.InlineKeyboardMarkup(row_width=2).row(
        types.InlineKeyboardButton(
            "تأكيد", callback_data="earnings_withdraw_confirm",
            style="success", icon_custom_emoji_id=CUSTOM_EMOJI_SUCCESS),
        types.InlineKeyboardButton(
            "رفض", callback_data="earnings_withdraw_cancel",
            style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_FAILURE))
    bot.send_message(
        message.chat.id,
        earnings_withdrawal_confirmation_text(
            "vodafone", available, vodafone_phone=phone, user_id=message.from_user.id),
        reply_markup=markup)

def confirm_earnings_withdrawal(call):
    state = user_states.get(call.message.chat.id, {})
    if state.get("step") != "earnings_withdraw_confirm":
        safe_answer_callback_query(call.id, "انتهت صلاحية الطلب", show_alert=True)
        return
    method = state.get("withdraw_method")
    withdrawal, reason = create_earnings_withdrawal(
        call.from_user.id, method, state.get("vodafone_phone"))
    if not withdrawal:
        safe_answer_callback_query(call.id, reason or "تعذر إنشاء طلب السحب", show_alert=True)
        user_states.pop(call.message.chat.id, None)
        return
    try:
        review_message = send_earnings_withdrawal_request(withdrawal["id"])
        if not review_message:
            raise RuntimeError("لم يتم إنشاء رسالة المراجعة")
    except Exception as exc:
        print(f"تعذر إرسال طلب سحب الأرباح #{withdrawal['id']}: {exc}")
        cancel_earnings_withdrawal(withdrawal["id"])
        user_states.pop(call.message.chat.id, None)
        bot.answer_callback_query(
            call.id, "تعذر إرسال الطلب للقناة، لم يتم خصم الأرباح",
            show_alert=True)
        return
    user_states.pop(call.message.chat.id, None)
    safe_answer_callback_query(call.id, "تم إرسال طلب السحب للمراجعة")
    details = (
        f"<b>تم إرسال طلب سحب الأرباح</b>\n\n"
        f"<b>رقم الطلب:</b> <code>{withdrawal['id']}</code>\n"
        f"<b>القيمة:</b> <code>{format_user_money(call.from_user.id, withdrawal['amount_usd'])}</code>\n"
        f"<b>الطريقة:</b> {'Vodafone Cash' if method == 'vodafone' else 'Telegram Stars'}\n"
        "<b>الحالة:</b> قيد المراجعة")
    if method == "vodafone":
        details += f"\n<b>الرقم:</b> <code>{html_escape(str(withdrawal['vodafone_phone']))}</code>"
    else:
        details += (
            f"\n<b>النجوم:</b> <code>{withdrawal['stars']:,}</code>"
            f"\n<b>القيمة الدقيقة:</b> <code>{format_user_money(call.from_user.id, withdrawal['amount_usd'])}</code>")
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=details,
        reply_markup=types.InlineKeyboardMarkup().row(
            types.InlineKeyboardButton("الأرباح", callback_data="seller_earnings", style="primary")))

def handle_earnings_withdrawal_review(call, accepted):
    if call.from_user.id not in OWNER_IDS and not is_admin(call.from_user.id):
        safe_answer_callback_query(call.id, "غير مصرح", show_alert=True)
        return
    withdrawal_id = int(call.data.rsplit("_", 1)[-1])
    row = db_exec(
        "SELECT user_id, method, amount_usd, stars, vodafone_phone "
        "FROM earnings_withdrawals WHERE id = ? AND status = 'pending'",
        (withdrawal_id,), "one")
    if not row:
        safe_answer_callback_query(call.id, "الطلب غير موجود أو تمت معالجته", show_alert=True)
        return
    user_id, method, amount_usd, stars, vodafone_phone = row
    settled_user = settle_earnings_withdrawal(withdrawal_id, accepted)
    if settled_user is None:
        safe_answer_callback_query(call.id, "تعذر تحديث الطلب، أعد المحاولة", show_alert=True)
        return
    if accepted:
        message = (
            "<b>تم قبول طلب سحب أرباحك</b>\n\n"
            f"<b>القيمة:</b> <code>{format_user_money(user_id, amount_usd)}</code>\n"
            f"<b>الطريقة:</b> {'Vodafone Cash' if method == 'vodafone' else 'Telegram Stars'}")
        if method == "vodafone":
            message += (
                f"\n<b>رقم Vodafone Cash:</b> <code>{html_escape(str(vodafone_phone or ''))}</code>")
        else:
            message += f"\n<b>النجوم:</b> <code>{int(stars):,}</code>"
    else:
        message = (
            "<b>تم رفض طلب سحب أرباحك.</b>\n\n"
            "تمت إعادة المبلغ إلى الأرباح المتاحة للسحب.")
    try:
        bot.send_message(user_id, message)
    except Exception as exc:
        print(f"تعذر إشعار مستخدم طلب الأرباح {user_id}: {exc}")
    safe_answer_callback_query(call.id, "تم قبول الطلب" if accepted else "تم رفض الطلب")
    try:
        result_markup = types.InlineKeyboardMarkup().row(
            types.InlineKeyboardButton(
                "تم القبول" if accepted else "تم الرفض",
                callback_data="owner_noop",
                style="success" if accepted else "danger",
                icon_custom_emoji_id=(
                    CUSTOM_EMOJI_SUCCESS if accepted else CUSTOM_EMOJI_FAILURE)))
        bot.edit_message_reply_markup(
            call.message.chat.id, call.message.message_id,
            reply_markup=result_markup)
    except Exception:
        pass

def my_sold_numbers(call):
    user_id = call.from_user.id
    stats = db_exec(
        "SELECT COUNT(*), "
        "SUM(CASE WHEN status IN ('sold', 'rented') THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN status IN ('available', 'reserved', 'hidden') THEN 1 ELSE 0 END), "
        "COALESCE(SUM(CASE WHEN status IN ('sold', 'rented') THEN price ELSE 0 END), 0) "
        "FROM numbers WHERE seller_id = ?",
        (user_id,), "one") or (0, 0, 0, 0)
    total_count, sold_count, pending_count, earnings = stats
    rows = db_exec(
        "SELECT id, phone, country_code, price, status FROM numbers "
        "WHERE seller_id = ? AND status IN ('sold', 'rented') "
        "ORDER BY COALESCE(sold_at, created_at) DESC, id DESC LIMIT 50",
        (user_id,), "all") or []

    markup = types.InlineKeyboardMarkup(row_width=2)
    for number_id, phone, country, price, status in rows:
        country_emoji_id = country_custom_emoji_id(str(country or "")) or CUSTOM_EMOJI_TELEGRAM
        if status in ("sold", "rented"):
            status_label, status_style, status_icon = "تم البيع", "success", CUSTOM_EMOJI_SUCCESS
        elif status == "available":
            status_label, status_style, status_icon = "في انتظار البيع", "danger", CUSTOM_EMOJI_FAILURE
        elif status == "reserved":
            status_label, status_style, status_icon = "محجوز", "primary", CUSTOM_EMOJI_ACCOUNT
        elif status == "hidden":
            status_label, status_style, status_icon = "مخفي", "danger", CUSTOM_EMOJI_FAILURE
        else:
            status_label, status_style, status_icon = str(status or "غير معروف"), "primary", CUSTOM_EMOJI_ACCOUNT
        markup.row(
            types.InlineKeyboardButton(
                str(phone or "رقم غير معروف"),
                callback_data=f"my_sold_number_{number_id}",
                style="primary",
                icon_custom_emoji_id=country_emoji_id),
            types.InlineKeyboardButton(
                status_label,
                callback_data=f"my_sold_number_{number_id}",
                style=status_style,
                icon_custom_emoji_id=status_icon))

    if not rows:
        text = (
            "<b>أرقامي المُباعة</b>\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            "لم تُسجّل أي أرقام مبيعة لحسابك حتى الآن.\n\n"
            "ستظهر الأرقام هنا تلقائياً بعد إتمام البيع.")
    else:
        text = (
            "<b>أرقامي المُباعة</b>\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            f"عدد الأرقام المبيعة: <code>{sold_count}</code>\n"
            f"إجمالي قيمة المبيعات: <code>{format_user_money(call.from_user.id, earnings)}</code>\n\n"
            "اضغط على الرقم أو حالته لعرض تفاصيله.")
    markup.row(types.InlineKeyboardButton(
        "رجوع", callback_data="sell_number", style="primary",
        icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=text,
        reply_markup=markup)


def my_sold_number_details(call, number_id):
    row = db_exec(
        "SELECT phone, country_code, platform, price, status, created_at, sold_at "
        "FROM numbers WHERE id = ? AND seller_id = ?",
        (number_id, call.from_user.id), "one")
    if not row:
        safe_answer_callback_query(call.id, "الرقم غير موجود ضمن أرقامك", show_alert=True)
        return
    phone, country, platform, price, status, created_at, sold_at = row
    status_label = "تم البيع" if status in ("sold", "rented") else "في انتظار البيع" if status == "available" else str(status)
    text = (
        "<b>تفاصيل الرقم</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"الرقم: <code>{html_escape(str(phone or 'غير معروف'))}</code>\n"
        f"الدولة: {html_escape(str(country or 'غير معروف'))}\n"
        f"المنصة: {html_escape(str(platform or 'غير معروف'))}\n"
        f"السعر: <code>{format_user_money(call.from_user.id, price)}</code>\n"
        f"الحالة: <b>{status_label}</b>\n"
        f"تاريخ الإضافة: <code>{created_at or 'غير معروف'}</code>\n"
        f"تاريخ البيع: <code>{sold_at or 'لم يُبع بعد'}</code>")
    markup = types.InlineKeyboardMarkup().row(types.InlineKeyboardButton(
        "رجوع إلى أرقامي", callback_data="my_sold_numbers", style="primary",
        icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=text,
        reply_markup=markup)

# ================== عرض الأرقام ==================
def is_normal_telegram_category(category):
    """يحدد قسم Telegram العادي الذي يسمح بإعادة عرض الأرقام المباعة."""
    if not category:
        return False
    return (
        str(category[1] or '').strip().lower() == 'telegram'
        and str(category[2] or '').strip() in ('سلـيم', 'سليم', 'عادي', 'عادي تيليجرام', 'normal')
    )

def show_platform_numbers(call, platform, category_id=None, sort_by=None):
    category = get_category(category_id) if category_id else None
    status_condition = "n.status = 'available'"
    conditions = ["n.platform = ?", status_condition]
    params = [platform]
    if category_id:
        conditions.append("n.category_id = ?")
        params.append(category_id)
    where = " AND ".join(conditions)
    if sort_by == "country":
        order_by = "n.country_code ASC, n.price ASC"
    elif sort_by == "price":
        order_by = "n.price ASC, n.country_code ASC"
    elif sort_by == "quantity":
        order_by = "quantity DESC, n.country_code ASC, n.price ASC"
    else:
        order_by = "group_id DESC"
    rows = db_exec(
        f"SELECT MIN(n.id) AS group_id, n.country_code, n.price, COUNT(*) AS quantity "
        f"FROM numbers n WHERE {where} "
        f"GROUP BY n.country_code, n.price ORDER BY {order_by}",
        tuple(params), "all")

    if not rows:
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>لا توجد أرقام {category[2] if category else platform} متاحة حالياً.</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton(
                    "رجـوع",
                    callback_data=f"categories_{platform}",
                    style="danger")))
        return

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.row(
        types.InlineKeyboardButton(
            "الـدولــة",
            callback_data=f"sort_country_{platform}_{category_id or 0}",
            style="primary"),
        types.InlineKeyboardButton(
            "الكـميـة المتـاحـة",
            callback_data=f"sort_quantity_{platform}_{category_id or 0}",
            style="primary"),
        types.InlineKeyboardButton(
            "السـعـر",
            callback_data=f"sort_price_{platform}_{category_id or 0}",
            style="primary"))

    for r in rows[:20]:
        group_id, country_name, price, quantity = r
        emoji_id = None
        for code, countries in COUNTRY_CODES.items():
            for name, eid in countries:
                if name == country_name:
                    emoji_id = eid
                    break
            if emoji_id: break

        if emoji_id:
            country_btn = types.InlineKeyboardButton(
                country_name,
                callback_data=f"group_numbers_{group_id}",
                style="success",
                icon_custom_emoji_id=emoji_id)
        else:
            country_btn = types.InlineKeyboardButton(
                country_name,
                callback_data=f"group_numbers_{group_id}",
                style="success")

        quantity_btn = types.InlineKeyboardButton(
            str(quantity),
            callback_data=f"group_numbers_{group_id}",
            style="success")
        price_btn = types.InlineKeyboardButton(
            format_user_money(call.from_user.id, price),
            callback_data=f"group_numbers_{group_id}",
            style="success")
        markup.row(country_btn, quantity_btn, price_btn)

    markup.row(types.InlineKeyboardButton(
        "رجـوع", callback_data=f"categories_{platform}", style="danger"))
    title = category[2] if category else platform
    safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=f"<b>أرقـام {title}</b>\n\n<b>إليـك قـائمـة الأرقـام المتوفـره.. إخـتر ما تريـد</b>",
        reply_markup=markup)

def show_number_group(call, group_id):
    group = db_exec(
        "SELECT id, country_code, platform, price, category_id "
        "FROM numbers WHERE id = ? AND status = 'available'",
        (group_id,), "one")
    if not group:
        safe_answer_callback_query(call.id, "المجموعة لم تعد متاحة", show_alert=True)
        return

    _, country_name, platform, price, category_id = group
    category = get_category(category_id) if category_id else None
    status_condition = "status = 'available'"
    conditions = [
        status_condition,
        "platform = ?",
        "country_code = ?",
        "price = ?"
    ]
    params = [platform, country_name, price]
    if category_id is None:
        conditions.append("category_id IS NULL")
    else:
        conditions.append("category_id = ?")
        params.append(category_id)
    rows = db_exec(
        "SELECT id FROM numbers WHERE " + " AND ".join(conditions) + " ORDER BY id DESC",
        tuple(params), "all")
    if not rows:
        safe_answer_callback_query(call.id, "لا توجد أرقام متاحة في هذه المجموعة", show_alert=True)
        return

    category = get_category(category_id) if category_id else None
    category_name = category[2] if category else ""
    is_rental = platform == "whatsapp" and is_whatsapp_rental(category_name)
    action_label = "تأكيد الاستئجار" if is_rental else "تأكيد الشراء"
    balance = float(get_balance(call.from_user.id) or 0)
    country_emoji_id = country_custom_emoji_id(str(country_name))
    country_emoji = (
        f"<tg-emoji emoji-id='{country_emoji_id}'>🌍</tg-emoji>"
        if country_emoji_id else "🌍"
    )

    # نختار الرقم الآن حتى تظهر تفاصيله في نفس رسالة الاختيار، بدلاً من تأجيلها للرسالة التالية.
    available_count = len(rows)
    selected_row = random.choice(rows)
    selected_details_row = db_exec(
        "SELECT details FROM numbers WHERE id = ? AND status = 'available'",
        (selected_row[0],), "one")
    selected_details = str((selected_details_row or [None])[0] or "").strip()
    details_text = render_number_details(selected_details)

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton(
        action_label,
        callback_data=f"buynum_{selected_row[0]}",
        style="success",
        icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER))
    back_callback = f"category_{category_id}" if category_id else f"categories_{platform}"
    markup.row(types.InlineKeyboardButton(
        "رجوع",
        callback_data=back_callback,
        style="danger",
        icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))

    title = "استئجار الرقم" if is_rental else "شراء الرقم"
    title_icon = CUSTOM_EMOJI_WHATSAPP if is_rental else CUSTOM_EMOJI_BUY_NUMBER
    details_icon = CUSTOM_EMOJI_REWARD
    availability_icon = CUSTOM_EMOJI_ACCOUNT
    balance_icon = CUSTOM_EMOJI_BUY_BALANCE
    price_icon = CUSTOM_EMOJI_PROOF_PRICE
    text = (
        f"<b><tg-emoji emoji-id='{title_icon}'>🛒</tg-emoji> {title}</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"{country_emoji} <b>الدولة:</b> {html_escape(str(country_name))}\n"
        f"<tg-emoji emoji-id='{price_icon}'>💵</tg-emoji> <b>السعر:</b> <code>{format_user_money(call.from_user.id, price)}</code>\n"
        f"<tg-emoji emoji-id='{balance_icon}'>💰</tg-emoji> <b>رصيدك الحالي:</b> <code>{format_user_money(call.from_user.id, balance)}</code>\n\n"
        "<tg-emoji emoji-id='5233309979640875951'>🌿</tg-emoji>"
        "<tg-emoji emoji-id='5233310164324469218'>🌿</tg-emoji>"
        "<tg-emoji emoji-id='5231458926045709234'>🌿</tg-emoji>"
        "<tg-emoji emoji-id='5233347792532949784'>🌿</tg-emoji>"
        "<tg-emoji emoji-id='5233217646433944685'>🌿</tg-emoji>"
        "<tg-emoji emoji-id='5233405735936739379'>🌿</tg-emoji>"
        "<tg-emoji emoji-id='5233196407820666348'>🌿</tg-emoji>"
        "<tg-emoji emoji-id='5233376774972261937'>🌿</tg-emoji>\n"
        f"<b>تفاصيل الرقم</b>\n"
        f"<blockquote>{details_text}</blockquote>\n\n"
        f"<i>اضغط «{action_label}» لإكمال الطلب.</i>"
    )
    safe_edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=text,
        reply_markup=markup)

def send_purchase_proof(call, country, phone, platform, price):
    proof_destination = proof_chat_id()
    bot_purchase_url = get_bot_purchase_url()
    if not bot_purchase_url:
        print("تعذر إنشاء زر شراء الحساب: رابط البوت غير متاح")
        return False
    country_name = str(country or "غير معروف")
    country = html_escape(country_name)
    phone = html_escape(str(phone or "غير معروف"))
    platform_label = "تيليجرام" if platform == "telegram" else "واتساب" if platform == "whatsapp" else html_escape(str(platform))
    buyer_name = html_escape(str(call.from_user.first_name or "غير معروف"))
    buyer_link = f'<a href="tg://user?id={call.from_user.id}">{buyer_name}</a>'
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    masked_phone = mask_phone_middle_four(phone)
    country_emoji_id = country_custom_emoji_id(country_name)
    country_emoji = (
        f"<tg-emoji emoji-id='{country_emoji_id}'></tg-emoji>"
        if country_emoji_id else ""
    )
    rich_html = f"""
<h1>Account purchased <tg-emoji emoji-id='{CUSTOM_EMOJI_BUY_NUMBER}'></tg-emoji></h1><p>
<b>{country_emoji} الـدولـة: {country}</b><br>
<b><tg-emoji emoji-id='{CUSTOM_EMOJI_PROOF_TYPE}'></tg-emoji> الـنـوع: {platform_label}</b><br>
<b><tg-emoji emoji-id='{CUSTOM_EMOJI_PROOF_PHONE}'></tg-emoji> الـرقـم: {masked_phone}</b><br>
<b><tg-emoji emoji-id='{CUSTOM_EMOJI_PROOF_PRICE}'></tg-emoji> السـعـر: {format_user_money(call.from_user.id, price)}</b><br>
<b><tg-emoji emoji-id='{CUSTOM_EMOJI_PROOF_BUYER}'></tg-emoji> الـمشـتري: {buyer_link}</b><br>
<b><tg-emoji emoji-id='{CUSTOM_EMOJI_PROOF_DATE}'></tg-emoji> التـاريـخ: {timestamp}</b><br><br>

<b>شـكراً لثـقتـكم و تعـاملـكم معـنا <tg-emoji emoji-id="{CUSTOM_EMOJI_PROOF_THANKS}"></tg-emoji></b>

</p><tg-button-row align="center"><tg-button type="url" url="{html_escape(bot_purchase_url, quote=True)}" style="primary"><tg-emoji emoji-id='{CUSTOM_EMOJI_PROOF_BOT}'></tg-emoji> دخول البوت</tg-button></tg-button-row>
"""

    rich_payload = {
        "chat_id": proof_destination,
        "rich_message": {
            "html": rich_html,
            "is_rtl": False
        }
    }

    proof_html = (
        "<b>تم شراء رقم "
        f"<tg-emoji emoji-id=\"{CUSTOM_EMOJI_BUY_NUMBER}\"></tg-emoji></b>\n\n"
        f"<b>الدولة:</b> {country}\n"
        f"<b>النوع:</b> {platform_label}\n"
        f"<b>الرقم:</b> {masked_phone}\n"
        f"<b>السعر:</b> {format_user_money(call.from_user.id, price)}\n"
        f"<b>المشتري:</b> {buyer_link}\n"
        f"<b>التاريخ:</b> {timestamp}\n\n"
        "<b>تم استلام طلب الشراء بنجاح.</b>"
    )
    try:
        response = requests.post(RICH_MESSAGE_API_URL, json=rich_payload, timeout=15)
        response_data = response.json()
        if response.status_code != 200 or not response_data.get("ok"):
            raise RuntimeError(f"sendRichMessage failed: {response_data}")
        return True
    except Exception as exc:
        try:
            fallback_markup = types.InlineKeyboardMarkup()
            fallback_markup.row(
                types.InlineKeyboardButton(
                    "دخول البوت",
                    url=bot_purchase_url,
                    style="primary"
                )
            )
            bot.send_message(
                proof_destination,
                proof_html,
                parse_mode="HTML",
                reply_markup=fallback_markup
            )
            return True
        except Exception as fallback_exc:
            print(f"تعذر إرسال Rich Message وإثبات الشراء إلى {proof_destination}: {exc}; {fallback_exc}")
            return False

def render_number_details(value):
    """حفظ وسوم Telegram الأصلية داخل تفاصيل الرقم، ومنها tg-emoji."""
    raw = str(value or "").strip()
    if not raw:
        return "لا توجد تفاصيل إضافية لهذا الرقم."

    # نُرمّز النص أولاً، ثم نعيد فقط وسوم Telegram الآمنة والمعروفة.
    rendered = html_escape(raw, quote=True)
    rendered = re.sub(
        r"&lt;(b|i|u|s|code|pre|blockquote|tg-spoiler)&gt;",
        lambda m: f"<{m.group(1)}>", rendered, flags=re.IGNORECASE)
    rendered = re.sub(
        r"&lt;/(b|i|u|s|code|pre|blockquote|tg-spoiler)&gt;",
        lambda m: f"</{m.group(1)}>", rendered, flags=re.IGNORECASE)
    # وسم Telegram المميز بصيغتي الاقتباس المفرد والمزدوج.
    rendered = re.sub(
        r"&lt;tg-emoji\s+emoji-id=(?:&quot;|&#x27;)(\d{8,25})(?:&quot;|&#x27;)&gt;&lt;/tg-emoji&gt;",
        lambda m: f"<tg-emoji emoji-id=\"{m.group(1)}\"></tg-emoji>",
        rendered, flags=re.IGNORECASE)
    # السماح أيضاً بالوسم الفارغ الشائع في Telegram.
    rendered = re.sub(
        r"&lt;tg-emoji\s+emoji-id=(\d{8,25})&gt;&lt;/tg-emoji&gt;",
        lambda m: f"<tg-emoji emoji-id=\"{m.group(1)}\"></tg-emoji>",
        rendered, flags=re.IGNORECASE)
    return rendered


def mask_phone_middle_four(phone):
    value = str(phone or "غير معروف")
    digits = [index for index, char in enumerate(value) if char.isdigit()]
    if len(digits) < 8:
        return value
    # إخفاء أربعة أرقام بعد أول خمسة أرقام، مع إبقاء آخر رقمين ظاهرين
    # مثل: +17800XXXX85
    start = min(5, len(digits) - 4)
    chars = list(value)
    for index in digits[start:start + 4]:
        chars[index] = "X"
    return "".join(chars)

def is_whatsapp_rental(category_name):
    return str(category_name or "").strip().startswith("تأج")

def buy_number_flow(call, num_id):
    row = db_exec(
        "SELECT n.id, n.country_code, n.phone, n.platform, n.price, n.status, "
        "n.password, n.session_file, n.details, c.name "
        "FROM numbers n LEFT JOIN number_categories c ON c.id = n.category_id "
        "WHERE n.id = ?", (num_id,), "one")
    if not row:
        safe_answer_callback_query(call.id, "الرقم غير موجود أو تم حذفه", show_alert=True)
        return
    category = get_category(row[9]) if row[9] else None
    if row[5] != 'available':
        safe_answer_callback_query(call.id, "غير متاح", show_alert=True); return
    _, country, phone, platform, price, _, password, session_file, details, category_name = row
    is_rental = platform == "whatsapp" and is_whatsapp_rental(category_name)
    final_status = "rented" if is_rental else "sold"
    purchased, reason, charged_price, seller_id = reserve_number_and_charge(
        num_id, call.from_user.id, final_status)
    if not purchased:
        if reason == "insufficient":
            safe_answer_callback_query(call.id, f"تحتاج {format_user_money(call.from_user.id, charged_price)}", show_alert=True)
        else:
            safe_answer_callback_query(call.id, "تم شراء الرقم من مستخدم آخر أو لم يعد متاحاً", show_alert=True)
        return
    stop_listed_number_monitor(num_id)
    price = float(charged_price)
    send_purchase_proof(call, country, phone, platform, price)

    if seller_id and seller_id != call.from_user.id:
        try:
            notify_seller_of_sale(seller_id, phone, price)
        except Exception as exc:
            print(f"تعذر إشعار البائع {seller_id}: {exc}")

    if platform == "whatsapp":
        heading = "تم تأكيد استئجار الرقم" if is_rental else "تم تأكيد شراء الرقم"
        text = (
            f"<b>{heading}</b>\n\n"
            f"الرقم: <code>{html_escape(str(phone))}</code>\n"
            f"السعر: <code>{format_user_money(call.from_user.id, price)}</code>\n\n"
            f"<b>التسليم يتم يدوياً عبر حساب الدعم:</b>\n"
            f"<a href=\"https://t.me/{WHATSAPP_SUPPORT_USERNAME.lstrip('@')}\">{WHATSAPP_SUPPORT_USERNAME}</a>\n\n"
            "<i>تم تسجيل طلبك، تواصل مع الدعم لإتمام التسليم.</i>"
        )
    else:
        text = (
            "<b>تم شراء رقم Telegram بنجاح</b>\n\n"
            f"<b>الرقم:</b> <code>{html_escape(str(phone))}</code>\n"
            f"<b>السعر:</b> <code>{format_user_money(call.from_user.id, price)}</code>\n"
        )
        if details:
            text += f"\n<b>تفاصيل الرقم:</b>\n{render_number_details(details)}\n"
        if password:
            text += f"\n<b>كلمة المرور الإضافية:</b> <code>{html_escape(str(password))}</code>\n"
        text += (
            "\n<b>طريقة الاستخدام</b>\n"
            "1. افتح تطبيق Telegram على جهازك.\n"
            "2. أضف الرقم وسجّل الدخول به.\n"
            "3. استخدم الكود الذي سيصلك هنا لإكمال الدخول.\n\n"
            "بعد نجاح تسجيل الدخول وعدم ظهور أي خطأ، اضغط زر «سجّلت الدخول بنجاح».\n"
            "عند الضغط على الزر سيقوم البوت بفصل الجلسة وحذف ملفاتها من الخادم، "
            "حتى تبقى الجلسة تحت مسؤوليتك وحدك."
        )
    if platform == "telegram":
        m = types.InlineKeyboardMarkup().row(
            types.InlineKeyboardButton(
                "سجـلت الـدخول بنـجاح",
                callback_data=f"telegram_login_done_{int(row[0])}",
                style="success",
                icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
    else:
        m = types.InlineKeyboardMarkup().row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger"))
    safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=m)
    if platform == "telegram" and session_file:
        start_otp_monitor(call.from_user.id, session_file, phone, password)

def show_number_preview(call, num_id):
    row = db_exec(
        "SELECT n.id, n.country_code, n.phone, n.platform, n.price, n.details, "
        "n.status, c.name "
        "FROM numbers n LEFT JOIN number_categories c ON c.id = n.category_id "
        "WHERE n.id = ?", (num_id,), "one")
    preview_category = get_category(row[7]) if row and row[7] else None
    if not row or row[6] != "available":
        safe_answer_callback_query(call.id, "الرقم لم يعد متاحاً", show_alert=True)
        return
    details = row[5] or "<i>لا توجد تفاصيل إضافية لهذا الرقم.</i>"
    back_callback = f"platform_{row[3]}" if row[3] in ("telegram", "whatsapp") else "back_main"
    is_rental = row[3] == "whatsapp" and is_whatsapp_rental(row[7])
    operation_label = "استئجار الرقم" if is_rental else "شراء الرقم"
    delivery_note = (
        f"<b>التسليم:</b> يدوياً عبر حساب الدعم "
        f"<a href=\"https://t.me/{WHATSAPP_SUPPORT_USERNAME.lstrip('@')}\">{WHATSAPP_SUPPORT_USERNAME}</a>"
        if row[3] == "whatsapp" else ""
    )
    text = (
        "<b>مراجعة الطلب</b>\n"
        "━━━━━━━━━━━━━━\n\n"
        f"{html_escape(str(row[1] or 'غير معروف'))}  •  {html_escape(str(row[3]))}\n"
        f"الرقم: <code>{html_escape(mask_phone_middle_four(row[2]))}</code>\n"
        f"السعر: <b>{format_user_money(call.from_user.id, row[4])}</b>\n"
        f"{delivery_note}\n"
        f"<b>التفاصيل</b>\n{details}\n\n"
        f"<blockquote>اضغط الزر بالأسفل لتأكيد {operation_label}.</blockquote>"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton(
        "تأكيد الاستئجار" if is_rental else "تأكيد الشراء",
        callback_data=f"confirm_buynum_{num_id}", style="success"))
    markup.row(types.InlineKeyboardButton("رجوع", callback_data=back_callback, style="danger"))
    safe_answer_callback_query(call.id)
    safe_edit_message_text(
        chat_id=call.message.chat.id, message_id=call.message.message_id,
        text=text, reply_markup=markup)

def show_numbers_list(call):
    rows = db_exec("SELECT id, phone, platform, price, status FROM numbers ORDER BY id DESC LIMIT 20", fetch="all")
    text = "<b>الأرقام</b>\n\n" if rows else "<b>لا توجد أرقام</b>"
    for r in rows: text += f"#{r[0]} | {r[1]} | {r[2]} | {r[3]}$ | {r[4]}\n"
    m = types.InlineKeyboardMarkup().row(owner_back_button())
    safe_answer_callback_query(call.id)
    safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=m)

def owner_profit_report_text():
    rows = []
    for offset, label in ((0, "اليوم"), (-1, "أمس"), (-7, "قبل 7 أيام"), (-30, "قبل 30 يوماً")):
        rows.append(f"├ {label}: <code>{format_money(owner_profit_for_day(offset))}$</code>")
    deposits = db_exec("SELECT COALESCE(SUM(credited_usd), 0) FROM payment_deposits WHERE status = 'paid'", fetch="one")
    ton_deposits = db_exec("SELECT COALESCE(SUM(credited_usd), 0) FROM ton_deposits WHERE status = 'paid'", fetch="one")
    return "<b>تقرير الأرباح والإيداعات</b>\n\n" + "\n".join(rows) + "\n\n" + f"إيداعات Stars/Gift: <code>{format_money((deposits or [0])[0])}$</code>\nإيداعات TON: <code>{format_money((ton_deposits or [0])[0])}$</code>"

def owner_sales_report_text():
    countries = db_exec("SELECT country_code, COUNT(*) FROM numbers WHERE status = 'sold' GROUP BY country_code ORDER BY COUNT(*) DESC LIMIT 10", fetch="all") or []
    categories = db_exec("SELECT COALESCE(c.name, 'بدون قسم'), COUNT(*) FROM numbers n LEFT JOIN number_categories c ON c.id = n.category_id WHERE n.status = 'sold' GROUP BY n.category_id ORDER BY COUNT(*) DESC LIMIT 10", fetch="all") or []
    text = "<b>أكثر الدول والأقسام مبيعاً</b>\n\n<b>الدول</b>\n"
    text += "".join(f"• {html_escape(str(row[0] or 'غير معروف'))}: <code>{row[1]}</code>\n" for row in countries) or "• لا توجد مبيعات\n"
    text += "\n<b>الأقسام</b>\n"
    text += "".join(f"• {html_escape(str(row[0]))}: <code>{row[1]}</code>\n" for row in categories) or "• لا توجد مبيعات\n"
    new_users = db_exec("SELECT date(created_at), COUNT(*) FROM users GROUP BY date(created_at) ORDER BY date(created_at) DESC LIMIT 7", fetch="all") or []
    text += "\n<b>المستخدمون الجدد</b>\n" + ("".join(f"• {row[0]}: <code>{row[1]}</code>\n" for row in new_users) or "• لا توجد بيانات\n")
    return text

def owner_managers_text():
    rows = db_exec("SELECT user_id, role, created_at FROM bot_managers_primary ORDER BY created_at DESC", fetch="all") or []
    text = "<b>المديرون والصلاحيات</b>\n\n"
    text += "".join(
        f"• <code>{row[0]}</code> — <b>{html_escape(MANAGER_ROLE_LABELS.get(row[1], row[1]))}</b> — {row[2] or '-'}\n"
        for row in rows) or "لا يوجد مديرون إضافيون.\n"
    return text

def owner_managers_panel():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.row(types.InlineKeyboardButton("إضافة مدير", callback_data="owner_add_manager", style="success"))
    for row in (db_exec("SELECT user_id, role FROM bot_managers_primary ORDER BY created_at DESC", fetch="all") or []):
        markup.row(
            types.InlineKeyboardButton(
                f"تعديل {row[0]} — {MANAGER_ROLE_LABELS.get(row[1], row[1])}",
                callback_data=f"owner_manager_role_{row[0]}", style="primary"),
            types.InlineKeyboardButton(
                "حذف", callback_data=f"owner_remove_manager_{row[0]}", style="danger"))
    markup.row(owner_back_button())
    return markup

# ================== Callbacks ==================
@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    data = call.data
    if data.startswith("re_editor_"):
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "للمالكين الأساسيين فقط", show_alert=True)
            return
        state = user_states.get(call.message.chat.id, {})
        if not _editor_session_valid(state):
            user_states.pop(call.message.chat.id, None)
            safe_answer_callback_query(call.id, "انتهت جلسة التحرير، أرسل /Re من جديد", show_alert=True)
            return
        if data == "re_editor_close":
            user_states.pop(call.message.chat.id, None)
            safe_answer_callback_query(call.id, "تم الإغلاق")
            return
        if data == "re_editor_menu":
            state["step"] = "re_editor"
            safe_answer_callback_query(call.id)
            safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                   text=editor_menu_text(state), reply_markup=editor_panel())
            return
        if data == "re_editor_text":
            state["step"] = "re_editor_text"
            safe_answer_callback_query(call.id)
            bot.send_message(call.message.chat.id, "<b>أرسل النص الجديد الآن.</b>\nيمكنك استخدام تنسيق Telegram من التطبيق مباشرة، والمتغيرات موضحة في الرسالة السابقة.", reply_markup=types.InlineKeyboardMarkup().row(types.InlineKeyboardButton("إلغاء", callback_data="re_editor_menu")))
            return
        if data == "re_editor_photo":
            state["step"] = "re_editor_photo"
            safe_answer_callback_query(call.id)
            bot.send_message(call.message.chat.id, "<b>أرسل الصورة الآن.</b>\nيمكن إرفاق وصف منسق معها.", reply_markup=types.InlineKeyboardMarkup().row(types.InlineKeyboardButton("إلغاء", callback_data="re_editor_menu")))
            return
        if data == "re_editor_reset":
            safe_answer_callback_query(call.id)
            markup = types.InlineKeyboardMarkup(row_width=2).row(
                types.InlineKeyboardButton("نعم، إعادة التعيين", callback_data="re_editor_reset_confirm", style="danger"),
                types.InlineKeyboardButton("إلغاء", callback_data="re_editor_menu", style="primary"))
            safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                   text="<b>إعادة تعيين كل التعديلات</b>\n\nسيتم حذف تخصيصات الرسائل والأزرار المحفوظة، وستعود الرسائل لشكل الكود الأصلي.", reply_markup=markup)
            return
        if data == "re_editor_reset_confirm":
            db_exec("DELETE FROM ui_button_overrides_primary")
            db_exec("DELETE FROM ui_message_overrides_primary")
            safe_answer_callback_query(call.id, "تمت إعادة التعيين")
            safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                   text="<b>تمت إعادة تعيين كل تعديلات الرسائل والأزرار.</b>", reply_markup=editor_panel())
            return
        if data == "re_editor_buttons":
            state["step"] = "re_editor"
            safe_answer_callback_query(call.id)
            safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                   text="<b>إدارة الأزرار</b>\n\nاختر الزر لتعديل اسمه ولونه وإيموجيه المميز.\nلا يتم تغيير وظيفته أو callback الخاص به.",
                                   reply_markup=_editor_markup(state.get("buttons", [])))
            return
        if data.startswith("re_editor_button_"):
            index = int(data.rsplit("_", 1)[-1])
            buttons = state.get("buttons", [])
            if not (0 <= index < len(buttons)):
                safe_answer_callback_query(call.id, "الزر غير موجود", show_alert=True)
                return
            state["step"] = "re_editor"
            state["editor_button_index"] = index
            button = buttons[index]
            safe_answer_callback_query(call.id)
            safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                   text=f"<b>التحكم في الزر:</b> {html_escape(button.get('text', 'زر'))}\n\nاختر التعديل المطلوب.",
                                   reply_markup=editor_button_panel(index, button))
            return
        if data.startswith(("re_editor_name_", "re_editor_emoji_", "re_editor_color_")):
            index = int(data.rsplit("_", 1)[-1])
            buttons = state.get("buttons", [])
            if not (0 <= index < len(buttons)):
                safe_answer_callback_query(call.id, "الزر غير موجود", show_alert=True)
                return
            state["editor_button_index"] = index
            if data.startswith("re_editor_name_"):
                state["step"] = "re_editor_name"
                prompt = "<b>أرسل اسم الزر الجديد:</b>"
            elif data.startswith("re_editor_emoji_"):
                state["step"] = "re_editor_emoji"
                prompt = "<b>أرسل الإيموجي المميز الجديد الآن.</b>\nأرسل الإيموجي نفسه من Telegram أو اكتب المعرف بين أقواس مثل: <code>[5431492767249342908]</code>\nلإزالة الإيموجي أرسل: <code>-</code>"
            else:
                state["step"] = "re_editor_color"
                markup = types.InlineKeyboardMarkup(row_width=3).row(
                    types.InlineKeyboardButton("أزرق", callback_data=f"re_editor_setcolor_{index}_primary", style="primary"),
                    types.InlineKeyboardButton("أخضر", callback_data=f"re_editor_setcolor_{index}_success", style="success"),
                    types.InlineKeyboardButton("أحمر", callback_data=f"re_editor_setcolor_{index}_danger", style="danger"))
                markup.row(types.InlineKeyboardButton("رجوع", callback_data=f"re_editor_button_{index}", style="primary"))
                safe_answer_callback_query(call.id)
                safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                       text="<b>اختر لون الزر:</b>", reply_markup=markup)
                return
            safe_answer_callback_query(call.id)
            bot.send_message(call.message.chat.id, prompt, reply_markup=types.InlineKeyboardMarkup().row(types.InlineKeyboardButton("إلغاء", callback_data=f"re_editor_button_{index}")))
            return
        if data.startswith("re_editor_setcolor_"):
            parts = data.split("_")
            index, color = int(parts[3]), parts[4]
            buttons = state.get("buttons", [])
            if 0 <= index < len(buttons) and color in ("primary", "success", "danger"):
                buttons[index]["style"] = color
                save_button_override(buttons[index])
                chat_id, message_id = _editor_target(state)
                bot.edit_message_reply_markup(chat_id, message_id, reply_markup=_editor_final_markup(buttons))
            safe_answer_callback_query(call.id, "تم تغيير لون الزر")
            safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                   text="<b>تم حفظ لون الزر.</b>", reply_markup=editor_button_panel(index, buttons[index]))
            return
        safe_answer_callback_query(call.id, "أمر غير معروف", show_alert=True)
        return
    if data == "force_sub_check":
        if user_subscribed_to_required_channels(call.from_user.id):
            safe_answer_callback_query(call.id, "تم التحقق من اشتراكك")
            if (
                call.from_user.id not in OWNER_IDS
                and setting_enabled("captcha_enabled")
                and not is_captcha_verified(call.from_user.id)
            ):
                send_captcha(call.message.chat.id)
            else:
                name = call.from_user.first_name or "مستخدم"
                settle_referral(call.message.chat.id, call.from_user.id, name)
                send_configured_start_message(call.message.chat.id, "<b>أهلا بك</b>")
        else:
            safe_answer_callback_query(call.id, "اشترك في كل القنوات أولاً", show_alert=True)
            send_force_subscription(call.message.chat.id)
        return
    if call.from_user.id not in OWNER_IDS and not user_subscribed_to_required_channels(call.from_user.id):
        safe_answer_callback_query(call.id, "يجب الاشتراك في القنوات أولاً", show_alert=True)
        send_force_subscription(call.message.chat.id)
        return
    if data.startswith("captcha_"):
        parts = data.split("_")
        if len(parts) != 3:
            safe_answer_callback_query(call.id, "طلب غير صالح", show_alert=True)
            return
        token = parts[1]
        try:
            option_index = int(parts[2])
        except (TypeError, ValueError):
            safe_answer_callback_query(call.id, "طلب غير صالح", show_alert=True)
            return

        chat_id = call.message.chat.id
        challenge = captcha_challenges.get(chat_id)
        if (
            not challenge
            or challenge.get("token") != token
            or time.time() > challenge.get("expires_at", 0)
        ):
            captcha_challenges.pop(chat_id, None)
            bot.answer_callback_query(
                call.id,
                "انتهت صلاحية الصورة، أرسل /start للحصول على صورة جديدة.",
                show_alert=True)
            return

        options = challenge.get("options", [])
        if option_index < 0 or option_index >= len(options):
            safe_answer_callback_query(call.id, "اختيار غير صالح", show_alert=True)
            return
        if options[option_index] != challenge.get("answer"):
            captcha_challenges.pop(chat_id, None)
            bot.answer_callback_query(
                call.id,
                "إجابة غير صحيحة، سيتم إرسال صورة جديدة.",
                show_alert=True)
            send_captcha(chat_id)
            return

        completed_challenge = captcha_challenges.pop(chat_id, None)
        if (
            completed_challenge
            and completed_challenge.get("referrer_id") is not None
            and chat_id not in pending_referrals
        ):
            pending_referrals[chat_id] = {
                "referrer_id": completed_challenge.get("referrer_id"),
                "created_at": time.time(),
            }
        db_exec(
            "UPDATE users SET captcha_verified = 1 WHERE user_id = ?",
            (call.from_user.id,))
        if completed_challenge and completed_challenge.get("photo_message_id"):
            try:
                bot.delete_message(chat_id, completed_challenge["photo_message_id"])
            except Exception as exc:
                print(f"تعذر حذف رسالة CAPTCHA: {exc}")
        safe_answer_callback_query(call.id, "تم التحقق بنجاح <tg-emoji emoji-id='5805233236435015267'></tg-emoji>")
        name = call.from_user.first_name or "مستخدم"
        settle_referral(chat_id, call.from_user.id, name)
        name = html_escape(name)
        send_configured_start_message(
            chat_id,
            f"<b>القائمة الرئيسية</b>\n\n\n"
            "<b>استخدم الأزرار أدناه</b>")
        return

    if call.from_user.id not in OWNER_IDS and setting_enabled("captcha_enabled") and not is_captcha_verified(call.from_user.id):
        safe_answer_callback_query(call.id, "أرسلنا لك صورة تحقق جديدة.", show_alert=True)
        send_captcha(call.message.chat.id)
        return
    if data.startswith("owner_") and not is_admin(call.from_user.id):
        safe_answer_callback_query(call.id, "غير مصرح", show_alert=True); return
    if data.startswith(("owner_users", "owner_banned", "owner_user", "owner_search", "owner_addbal", "owner_subbal", "owner_ban", "owner_unban", "owner_msg")) and not admin_can(call.from_user.id, "users"):
        safe_answer_callback_query(call.id, "لا تملك صلاحية إدارة المستخدمين", show_alert=True); return
    if data.startswith(("owner_inventory", "owner_numbers", "owner_number", "owner_add_number", "owner_addnum", "owner_category", "owner_categories")) and not admin_can(call.from_user.id, "inventory"):
        safe_answer_callback_query(call.id, "لا تملك صلاحية إدارة المخزون", show_alert=True); return
    if data.startswith("owner_sessions") and not admin_can(call.from_user.id, "sessions"):
        safe_answer_callback_query(call.id, "لا تملك صلاحية إدارة الجلسات عبر الملفات", show_alert=True); return
    if data.startswith(("owner_finance", "owner_activity", "owner_referrals", "owner_profit_report", "owner_sales_report", "owner_reports")) and not admin_can(call.from_user.id, "reports"):
        safe_answer_callback_query(call.id, "لا تملك صلاحية عرض التقارير", show_alert=True); return
    if data.startswith(("owner_broadcast", "owner_settings", "owner_general", "owner_toggle", "owner_maintenance", "owner_start_message", "owner_proof", "owner_force", "owner_mtproto", "owner_stars_rate", "owner_vodafone", "owner_earnings_minimum", "owner_referral_reward", "owner_sell_number_price", "owner_transfer_commission")) and not admin_can(call.from_user.id, "full"):
        safe_answer_callback_query(call.id, "لا تملك صلاحية الإعدادات", show_alert=True); return
    # ===== اختبار كل جلسات النظام =====
    if data == "owner_audit_sessions":
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "هذه الوظيفة للمالك فقط", show_alert=True)
            return
        safe_answer_callback_query(call.id, "بدأ اختبار كل الجلسات...")
        bot.send_message(call.message.chat.id, "<b>جاري اختبار كل جلسات النظام، سيصل التقرير هنا عند الانتهاء...</b>")
        run_async(audit_all_sessions(call.message.chat.id))
        return
    if data == "owner_session_codes_start":
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "هذه الوظيفة للمالك فقط", show_alert=True)
            return
        markup = types.InlineKeyboardMarkup(row_width=1)
        number_rows = db_exec("SELECT id, phone FROM numbers WHERE platform = 'telegram' AND session_file IS NOT NULL AND session_file != '' ORDER BY id DESC", fetch="all") or []
        imported_rows = db_exec("SELECT id, phone FROM imported_sessions WHERE session_file IS NOT NULL AND session_file != '' ORDER BY id DESC", fetch="all") or []
        for session_id, phone in number_rows:
            markup.row(types.InlineKeyboardButton(f"مخزون #{session_id} | {phone}", callback_data=f"owner_session_codes_number_{session_id}", style="primary"))
        for session_id, phone in imported_rows:
            markup.row(types.InlineKeyboardButton(f"مستوردة #{session_id} | {phone}", callback_data=f"owner_session_codes_imported_{session_id}", style="primary"))
        markup.row(types.InlineKeyboardButton("إلغاء", callback_data="owner_panel", style="danger"))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>اختر الجلسة التي تريد استقبال أكوادها لدى المالك:</b>", reply_markup=markup)
        return
    if data.startswith("owner_session_codes_number_") or data.startswith("owner_session_codes_imported_"):
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "هذه الوظيفة للمالك فقط", show_alert=True)
            return
        imported = data.startswith("owner_session_codes_imported_")
        session_id = int(data.rsplit("_", 1)[-1])
        table = "imported_sessions" if imported else "numbers"
        row = db_exec(f"SELECT phone, session_file FROM {table} WHERE id = ?", (session_id,), "one")
        if not row or not row[1]:
            safe_answer_callback_query(call.id, "الجلسة غير موجودة", show_alert=True)
            return
        stop_owner_session_codes(call.from_user.id)
        run_async(monitor_owner_session_codes(call.from_user.id, row[1], row[0]))
        safe_answer_callback_query(call.id, "بدأ استقبال أكواد الجلسة للمالك")
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=f"<b>مراقبة الأكواد مفعلة</b>\n\nالرقم: <code>{html_escape(str(row[0]))}</code>\nستصل أكواد Telegram إلى هذا الحساب فقط أثناء المراقبة.", reply_markup=owner_session_audit_panel())
        return
    if data == "owner_session_codes_stop":
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "هذه الوظيفة للمالك فقط", show_alert=True)
            return
        stopped = stop_owner_session_codes(call.from_user.id)
        safe_answer_callback_query(call.id, "تم إيقاف فحص الأكواد" if stopped else "لا توجد مراقبة أكواد نشطة")
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>فحص أكواد Telegram متوقف</b>", reply_markup=owner_session_audit_panel())
        return
    # ===== الجلسات المستوردة =====
    if data == "owner_sessions_menu":
        user_states.pop(call.message.chat.id, None)
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>إدارة الجلسات المستوردة</b>\n\nيمكنك استيراد ملفات جلسات جديدة أو عرض وإدارة الجلسات المضافة.", reply_markup=imported_sessions_panel())
        return
    if data == "owner_sessions_backup_all":
        safe_answer_callback_query(call.id, "جاري إنشاء النسخ الاحتياطية...")
        success, failed, total = backup_all_managed_sessions()
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=("<b>تقرير النسخ الاحتياطي</b>\n\n"
                  f"إجمالي الجلسات: <code>{total}</code>\n"
                  f"تم نسخها بنجاح: <code>{success}</code>\n"
                  f"تعذر نسخها: <code>{failed}</code>\n\n"
                  "النسخ محفوظة في مجلد نسخ احتياطي منفصل ومحمي."),
            reply_markup=imported_sessions_panel())
        return
    if data == "owner_sessions_add":
        user_states[call.message.chat.id] = {"step": "owner_sessions_zip"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=("<b>إضافة ملفات جلسات</b>\n\nأرسل الآن ملف ZIP يحتوي على ملفات الجلسات.\n\n<b>ملاحظات:</b>\n• يجب أن يحتوي الملف على ملفات <code>.session</code> (ويمكن وجود <code>.json</code> بنفس الاسم)\n• سيتم استيراد الجلسات الصالحة تلقائياً\n• سيتم تشغيل المراقبة لكل جلسة تلقائياً"), reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_sessions_menu")))
        return
    if data == "owner_sessions_list":
        imported_sessions_list(call, 0)
        return
    if data.startswith("owner_sessions_list_"):
        page = int(data.rsplit("_", 1)[-1])
        imported_sessions_list(call, page)
        return
    if data.startswith("owner_session_view_"):
        imported_session_details(call, int(data.rsplit("_", 1)[-1]))
        return
    if data.startswith("owner_session_stop_"):
        session_id = int(data.rsplit("_", 1)[-1])
        run_async(stop_imported_session_monitor(session_id))
        safe_answer_callback_query(call.id, "تم إيقاف المراقبة")
        imported_session_details(call, session_id)
        return
    if data.startswith("owner_session_start_"):
        session_id = int(data.rsplit("_", 1)[-1])
        row = db_exec("SELECT session_file FROM imported_sessions WHERE id = ?", (session_id,), "one")
        if row:
            started = start_imported_session_monitor(session_id, row[0])
            safe_answer_callback_query(call.id, "⚡ بدأت المراقبة الفورية" if started else "🟢 المراقبة تعمل بالفعل")
            imported_session_details(call, session_id)
        return
    if data.startswith("owner_session_backup_"):
        backup_imported_session_now(call, int(data.rsplit("_", 1)[-1]))
        return
    if data.startswith("owner_session_sell_"):
        imported_session_sell_menu(call, int(data.rsplit("_", 1)[-1]))
        return
    if data.startswith("owner_session_sellcat_"):
        parts = data.replace("owner_session_sellcat_", "").rsplit("_", 1)
        if len(parts) == 2:
            imported_session_ask_price(call, int(parts[0]), int(parts[1]))
        return
    if data.startswith("owner_session_delete_confirm_"):
        session_id = int(data.rsplit("_", 1)[-1])
        row = db_exec("SELECT session_file, status FROM imported_sessions WHERE id = ?", (session_id,), "one")
        if not row:
            safe_answer_callback_query(call.id, "الجلسة غير موجودة", show_alert=True)
            return
        session_file, status = row
        source_row = db_exec(
            "SELECT source_path FROM imported_sessions WHERE id = ?", (session_id,), "one")
        if status == "listed":
            safe_answer_callback_query(call.id, "لا يمكن حذف جلسة معروضة للبيع. أخفها من المخزون أولاً.", show_alert=True)
            return
        run_async(stop_imported_session_monitor(session_id))
        cleanup_imported_session_files(session_file, source_row[0] if source_row else None)
        db_exec("DELETE FROM imported_sessions WHERE id = ?", (session_id,))
        safe_answer_callback_query(call.id, "تم حذف الجلسة نهائياً")
        imported_sessions_list(call, 0)
        return
    if data.startswith("owner_session_delete_"):
        session_id = int(data.rsplit("_", 1)[-1])
        row = db_exec("SELECT phone FROM imported_sessions WHERE id = ?", (session_id,), "one")
        if not row:
            safe_answer_callback_query(call.id, "الجلسة غير موجودة", show_alert=True)
            return
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton("نعم، احذف نهائياً", callback_data=f"owner_session_delete_confirm_{session_id}", style="danger"),
            types.InlineKeyboardButton("إلغاء", callback_data=f"owner_session_view_{session_id}"))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=f"<b>تأكيد الحذف النهائي</b>\n\nسيتم حذف الجلسة <code>{html_escape(str(row[0] or 'غير معروف'))}</code> نهائياً مع ملفاتها.\nلا يمكن التراجع.", reply_markup=markup)
        return


    if data == "owner_noop": safe_answer_callback_query(call.id); return
    if data == "owner_dashboard":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_dashboard_text(), reply_markup=owner_panel())
        return
    if data in ("owner_reset_balances", "owner_reset_numbers"):
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "للمالك الأساسي فقط", show_alert=True)
            return
        is_balance_reset = data == "owner_reset_balances"
        title = "تصفير كل أرصدة المستخدمين" if is_balance_reset else "تصفير عدد كل الأرقام"
        details = (
            "سيتم جعل رصيد جميع المستخدمين 0$ مع إبقاء الحسابات وسجل العمليات."
            if is_balance_reset else
            "سيتم حذف جميع سجلات الأرقام من المخزون، مع إبقاء الجلسات المستوردة وملفاتها محفوظة."
        )
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton(
                "نعم، تنفيذ",
                callback_data=f"owner_reset_confirm_{'balances' if is_balance_reset else 'numbers'}",
                style="danger"),
            types.InlineKeyboardButton("إلغاء", callback_data="owner_panel", style="primary"))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>{title}</b>\n\n{details}\n\n<b>هل تريد المتابعة؟</b>",
            reply_markup=markup)
        return
    if data in ("owner_reset_confirm_balances", "owner_reset_confirm_numbers"):
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "للمالك الأساسي فقط", show_alert=True)
            return
        if data == "owner_reset_confirm_balances":
            affected = reset_all_user_balances()
            result_text = f"تم تصفير أرصدة <code>{affected}</code> مستخدم."
        else:
            affected = reset_all_numbers()
            result_text = f"تم تصفير عدد الأرقام وحذف <code>{affected}</code> رقم من المخزون."
        safe_answer_callback_query(call.id, "تم التنفيذ")
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>تم بنجاح</b>\n\n{result_text}", reply_markup=owner_panel())
        return
    if data == "owner_reset_all_except_users":
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "للمالك الأساسي فقط", show_alert=True)
            return
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton(
                "نعم، تصفير الكل",
                callback_data="owner_reset_confirm_all_except_users",
                style="danger"),
            types.InlineKeyboardButton("إلغاء", callback_data="owner_panel", style="primary"))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(
                "<b>تصفير كل شيء عدا المستخدمين</b>\n\n"
                "سيتم إبقاء حسابات المستخدمين فقط مع تصفير أرصدتهم، وحذف المخزون والسجلات المالية والإحالات والجلسات المستوردة.\n\n"
                "إعدادات البوت وصلاحيات المدراء ستبقى محفوظة.\n\n"
                "<b>هذا الإجراء لا يمكن التراجع عنه، هل تريد المتابعة؟</b>"),
            reply_markup=markup)
        return
    if data == "owner_reset_confirm_all_except_users":
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "للمالك الأساسي فقط", show_alert=True)
            return
        numbers_count, sessions_count = reset_all_except_users()
        safe_answer_callback_query(call.id, "تم تصفير كل البيانات")
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(
                "<b>تم التصفير بنجاح</b>\n\n"
                "تم الإبقاء على المستخدمين وتصفير أرصدتهم.\n"
                f"تم حذف الأرقام: <code>{numbers_count}</code>\n"
                f"تم حذف الجلسات المستوردة: <code>{sessions_count}</code>"),
            reply_markup=owner_panel())
        return
    if data == "owner_add_cancel":
        state = user_states.pop(call.message.chat.id, None)
        if state and state.get("client"):
            run_async(safe_telethon_disconnect(state.get("client")))
        if state:
            cleanup_session_files(state.get("session_name"))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_dashboard_text(), reply_markup=owner_panel())
        return
    if data == "owner_back":
        state = user_states.pop(call.message.chat.id, None)
        if state and state.get("client"):
            run_async(safe_telethon_disconnect(state.get("client")))
        if state:
            cleanup_session_files(state.get("session_name"))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_dashboard_text(), reply_markup=owner_panel()); return
    if data == "owner_users_menu":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>إدارة المستخدمين</b>\n\nاختر العملية المطلوبة.", reply_markup=owner_users_panel())
        return
    if data == "owner_inventory_menu":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>المخزون والأرقام</b>\n\nإدارة المخزون والأقسام والبحث.", reply_markup=owner_inventory_menu_panel())
        return
    if data == "owner_reports_menu":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>التقارير المتقدمة</b>\n\nاختر التقرير المطلوب.", reply_markup=owner_reports_panel())
        return
    if data == "owner_settings_menu":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>إعدادات البوت</b>\n\nإعدادات الرسائل، الصيانة، الإثباتات، والدفع.", reply_markup=owner_settings_panel())
        return
    if data == "owner_general_settings":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=owner_general_settings_text(), reply_markup=owner_general_settings_panel())
        return
    if data in ("owner_toggle_maintenance", "owner_toggle_captcha", "owner_toggle_referrals"):
        key = {"owner_toggle_maintenance": "maintenance_mode", "owner_toggle_captcha": "captcha_enabled", "owner_toggle_referrals": "referrals_enabled"}[data]
        toggle_setting(key)
        safe_answer_callback_query(call.id, "تم تحديث الإعداد")
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=owner_general_settings_text(), reply_markup=owner_general_settings_panel())
        return
    if data == "owner_maintenance_message":
        user_states[call.message.chat.id] = {"step": "owner_maintenance_message"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>أرسل رسالة الصيانة الجديدة:</b>", reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_general_settings")))
        return
    if data == "owner_profit_report":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=owner_profit_report_text(), reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_reports_menu")))
        return
    if data == "owner_sales_report":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=owner_sales_report_text(), reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_reports_menu")))
        return
    if data == "owner_managers":
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "للمالك الأساسي فقط", show_alert=True)
            return
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=owner_managers_text(), reply_markup=owner_managers_panel())
        return
    if data == "owner_add_manager":
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "للمالك الأساسي فقط", show_alert=True)
            return
        user_states[call.message.chat.id] = {"step": "owner_add_manager_id"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>إضافة مشرف جديد</b>\n\nأرسل أيدي Telegram للمشرف فقط، وبعدها اختر الصلاحية من الأزرار.", reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_managers")))
        return
    if data.startswith("owner_manager_role_"):
        parts = data.split("_")
        try:
            manager_id = int(parts[3])
        except (ValueError, IndexError):
            safe_answer_callback_query(call.id, "أيدي غير صالح", show_alert=True)
            return
        if len(parts) == 5:
            role = parts[4]
            if role not in MANAGER_ROLE_LABELS:
                safe_answer_callback_query(call.id, "صلاحية غير صالحة", show_alert=True)
                return
            db_exec(
                "INSERT INTO bot_managers_primary (user_id, role) VALUES (?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET role = excluded.role",
                (manager_id, role))
            safe_answer_callback_query(call.id, "تم حفظ الصلاحية")
            safe_edit_message_text(
                chat_id=call.message.chat.id, message_id=call.message.message_id,
                text=owner_managers_text(), reply_markup=owner_managers_panel())
        else:
            safe_answer_callback_query(call.id)
            safe_edit_message_text(
                chat_id=call.message.chat.id, message_id=call.message.message_id,
                text=f"<b>اختر صلاحية المشرف</b>\n\nالأيدي: <code>{manager_id}</code>",
                reply_markup=manager_role_markup(manager_id))
        return
    if data.startswith("owner_remove_manager_"):
        if call.from_user.id not in OWNER_IDS:
            safe_answer_callback_query(call.id, "للمالك الأساسي فقط", show_alert=True)
            return
        manager_id = int(data.rsplit("_", 1)[-1])
        db_exec("DELETE FROM bot_managers_primary WHERE user_id = ?", (manager_id,))
        safe_answer_callback_query(call.id, "تم حذف المدير")
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=owner_managers_text(), reply_markup=owner_managers_panel())
        return
    if data == "owner_broadcast":
        user_states[call.message.chat.id] = {"step": "owner_broadcast"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>مركز الإشعارات</b>\n\nأرسل الإعلان الآن. سيتم الحفاظ على تنسيقات تيليجرام والإيموجي المميز.\n\nلا تكتب HTML أو Markdown.", reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        return
    if data == "owner_inventory_search":
        user_states[call.message.chat.id] = {"step": "owner_inventory_search"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>بحث في المخزون</b>\n\nأرسل جزءاً من الرقم أو الدولة أو المنصة:", reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_inventory_menu")))
        return
    if data.startswith("owner_users_"):
        page = int(data.split("_")[-1]); m, total = users_page(page, banned_only=False)
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                              text=f"<b>المستخدمون ({total})</b>\n<i>اضغط على أي مستخدم لعرض ملفه</i>",
                              reply_markup=m); return
    if data.startswith("owner_banned_"):
        page = int(data.split("_")[-1]); m, total = users_page(page, banned_only=True)
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                              text=f"<b>المستخدمون المحظورون ({total})</b>", reply_markup=m); return
    if data == "owner_search":
        user_states[call.message.chat.id] = {"step": "owner_search"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>البحث عن مستخدم</b>\n\nأرسل الأيدي أو اسم المستخدم أو جزءاً من الاسم:",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back")))
        return
    if data.startswith("owner_user_activity_"):
        show_user_activity(call, int(data.split("_")[-1])); return
    if data.startswith("owner_user_") and not data.startswith("owner_users_"):
        show_user_details(call, int(data.split("_")[-1])); return
    if data.startswith("owner_addbal_"):
        uid = int(data.split("_")[-1]); user_states[call.message.chat.id] = {"step": "owner_addbal", "target": uid}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>أرسل مبلغ الإضافة:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back"))); return
    if data.startswith("owner_subbal_"):
        uid = int(data.split("_")[-1]); user_states[call.message.chat.id] = {"step": "owner_subbal", "target": uid}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>أرسل مبلغ الخصم:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back"))); return
    if data.startswith("owner_ban_"):
        uid = int(data.split("_")[-1]); db_exec("UPDATE users SET is_banned = 1 WHERE user_id = ?", (uid,))
        safe_answer_callback_query(call.id, "تم الحظر"); show_user_details(call, uid); return
    if data.startswith("owner_unban_"):
        uid = int(data.split("_")[-1]); db_exec("UPDATE users SET is_banned = 0 WHERE user_id = ?", (uid,))
        safe_answer_callback_query(call.id, "تم فك الحظر"); show_user_details(call, uid); return
    if data.startswith("owner_msg_"):
        uid = int(data.split("_")[-1]); user_states[call.message.chat.id] = {"step": "owner_msg", "target": uid}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>أرسل الرسالة:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back"))); return
    if data == "owner_categories":
        user_states.pop(call.message.chat.id, None)
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>إدارة أقسام الأرقام</b>\n\n"
                 "يمكنك إضافة الأقسام وتعديل أسمائها وإيموجياتها أو إخفاؤها وحذفها.",
            reply_markup=owner_categories_panel())
        return
    if data in ("owner_categories_telegram", "owner_categories_whatsapp"):
        owner_category_list(call, data.rsplit("_", 1)[-1])
        return
    if data == "owner_add_category":
        user_states[call.message.chat.id] = {"step": "owner_add_category_platform"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>إضافة قسم جديد</b>\n\nاختر المنصة:",
            reply_markup=category_platform_markup())
        return
    if data.startswith("owner_new_category_platform_"):
        platform = data.replace("owner_new_category_platform_", "", 1)
        user_states[call.message.chat.id] = {
            "step": "owner_add_category_name",
            "category_platform": platform
        }
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>أرسل اسم القسم الجديد:</b>\n\n"
                 "مثال: <code>مميز جداً</code>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_categories")))
        return
    if data.startswith("owner_category_rename_"):
        category_id = int(data.rsplit("_", 1)[-1])
        row = get_category(category_id)
        if not row:
            safe_answer_callback_query(call.id, "القسم غير موجود", show_alert=True)
            return
        user_states[call.message.chat.id] = {
            "step": "owner_category_rename",
            "category_id": category_id
        }
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>تغيير اسم القسم الحالي:</b>\n\n<code>{html_escape(row[2])}</code>\n\n"
                 "أرسل الاسم الجديد:",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton(
                    "إلغاء",
                    callback_data=f"owner_category_{category_id}")))
        return
    if data.startswith("owner_category_emoji_"):
        category_id = int(data.rsplit("_", 1)[-1])
        if not get_category(category_id):
            safe_answer_callback_query(call.id, "القسم غير موجود", show_alert=True)
            return
        user_states[call.message.chat.id] = {
            "step": "owner_category_emoji",
            "category_id": category_id
        }
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>أرسل معرف الإيموجي المميز الجديد:</b>\n\n"
                 "أرسل <code>بدون</code> لإزالة الإيموجي.",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton(
                    "إلغاء",
                    callback_data=f"owner_category_{category_id}")))
        return
    if data.startswith("owner_category_toggle_"):
        category_id = int(data.rsplit("_", 1)[-1])
        row = get_category(category_id)
        if not row:
            safe_answer_callback_query(call.id, "القسم غير موجود", show_alert=True)
            return
        db_exec(
            "UPDATE number_categories SET is_visible = ? WHERE id = ?",
            (0 if row[4] else 1, category_id))
        safe_answer_callback_query(call.id, "تم تحديث حالة القسم")
        owner_category_details(call, category_id)
        return
    if data.startswith("owner_category_layout_"):
        category_id = int(data.rsplit("_", 1)[-1])
        row = get_category(category_id)
        if not row:
            safe_answer_callback_query(call.id, "القسم غير موجود", show_alert=True)
            return
        db_exec(
            "UPDATE number_categories SET button_full_row = ? WHERE id = ?",
            (0 if row[6] else 1, category_id))
        safe_answer_callback_query(call.id, "تم تحديث تخطيط زر القسم")
        owner_category_details(call, category_id)
        return
    if data.startswith("owner_category_delete_") and not data.startswith("owner_category_delete_confirm_"):
        category_id = int(data.rsplit("_", 1)[-1])
        row = get_category(category_id)
        if not row:
            safe_answer_callback_query(call.id, "القسم غير موجود", show_alert=True)
            return
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton(
                "نعم، احذف نهائياً",
                callback_data=f"owner_category_delete_confirm_{category_id}",
                style="danger"),
            types.InlineKeyboardButton(
                "إلغاء", callback_data=f"owner_category_{category_id}"))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>تأكيد حذف القسم</b>\n\n"
                 f"سيتم حذف قسم <b>{html_escape(row[2])}</b> نهائياً، "
                 "وستصبح الأرقام التابعة له غير مصنفة.",
            reply_markup=markup)
        return
    if data.startswith("owner_category_delete_confirm_"):
        category_id = int(data.rsplit("_", 1)[-1])
        row = get_category(category_id)
        if not row:
            safe_answer_callback_query(call.id, "القسم غير موجود", show_alert=True)
            return
        db_exec("UPDATE numbers SET category_id = NULL WHERE category_id = ?", (category_id,))
        db_exec("DELETE FROM number_categories WHERE id = ?", (category_id,))
        safe_answer_callback_query(call.id, "تم حذف القسم")
        owner_category_list(call, row[1])
        return
    if data.startswith("owner_category_") and data.count("_") == 2:
        owner_category_details(call, int(data.rsplit("_", 1)[-1]))
        return
    if data == "owner_inventory":
        owner_inventory_panel(call); return
    if data == "owner_numbers_0":
        owner_inventory_panel(call); return
    if data.startswith("owner_numbers_"):
        parts = data.split("_")
        if len(parts) == 3:
            numbers_page(call, int(parts[-1]), None)
        else:
            key = parts[2]
            numbers_page(call, int(parts[3]), None if key == "all" else key)
        return
    if data.startswith("owner_number_hide_"):
        number_id = int(data.rsplit("_", 1)[-1])
        db_exec("UPDATE numbers SET status = 'hidden' WHERE id = ? AND status = 'available'", (number_id,))
        stop_listed_number_monitor(number_id)
        safe_answer_callback_query(call.id, "تم إخفاء الرقم عن المستخدمين")
        show_number_details(call, number_id); return
    if data.startswith("owner_number_show_"):
        number_id = int(data.rsplit("_", 1)[-1])
        db_exec("UPDATE numbers SET status = 'available' WHERE id = ? AND status = 'hidden'", (number_id,))
        safe_answer_callback_query(call.id, "تم إظهار الرقم للمستخدمين")
        show_number_details(call, number_id); return
    if data.startswith("owner_number_delete_confirm_"):
        number_id = int(data.rsplit("_", 1)[-1])
        row = db_exec(
            "SELECT session_file FROM numbers WHERE id = ?", (number_id,), "one")
        if not row:
            safe_answer_callback_query(call.id, "الرقم غير موجود أو تم حذفه مسبقاً", show_alert=True)
            owner_inventory_panel(call)
            return
        stop_listed_number_monitor(number_id)
        if not cleanup_session_files(row[0]):
            bot.answer_callback_query(
                call.id,
                "تعذر حذف ملف الجلسة، لم يتم حذف الرقم من قاعدة البيانات",
                show_alert=True)
            return
        db_exec("DELETE FROM numbers WHERE id = ?", (number_id,))
        safe_answer_callback_query(call.id, "تم حذف الرقم نهائياً")
        owner_inventory_panel(call); return
    if data.startswith("owner_number_delete_"):
        number_id = int(data.rsplit("_", 1)[-1])
        row = db_exec("SELECT phone FROM numbers WHERE id = ?", (number_id,), "one")
        if not row:
            safe_answer_callback_query(call.id, "الرقم غير موجود أو تم حذفه مسبقاً", show_alert=True)
            owner_inventory_panel(call)
            return
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(types.InlineKeyboardButton("نعم، حذف نهائي", callback_data=f"owner_number_delete_confirm_{number_id}", style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_SELL_NUMBER), types.InlineKeyboardButton("إلغاء", callback_data=f"owner_number_{number_id}", icon_custom_emoji_id=CUSTOM_EMOJI_ACCOUNT))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=("<b>تنبيه: تأكيد الحذف النهائي</b>" + "\n\n"
                  f"هل تريد حذف الرقم <code>{html_escape(str(row[0]))}</code> نهائياً؟" + "\n"
                  "لا يمكن التراجع عن هذا الإجراء."), reply_markup=markup)
        return
    if data == "owner_add_number":
        user_states[call.message.chat.id] = {"step": "add_number_phone"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text="<b>إضافة رقم جديد</b>\n\n<b>أرسل الرقم كاملاً مع رمز الدولة (مثال: +201097128245):</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel")))
        return
    if data.startswith("owner_addnum_platform_"):
        platform = data.replace("owner_addnum_platform_", ""); st = user_states.get(call.message.chat.id, {})
        st["platform"] = platform; st["step"] = "add_number_category"; user_states[call.message.chat.id] = st
        safe_answer_callback_query(call.id)
        categories = get_categories(platform)
        markup = types.InlineKeyboardMarkup(row_width=2)
        buttons = [
            category_button(
                f"{'مخفي: ' if not row[4] else ''}{row[2]}",
                f"owner_addnum_category_{row[0]}",
                row[3],
                "success" if row[4] else "primary")
            for row in categories
        ]
        for index in range(0, len(buttons), 2):
            markup.row(*buttons[index:index + 2])
        markup.row(types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel"))
        platform_label = "تيليجرام" if platform == "telegram" else "واتساب"
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>المنصة: {platform_label}</b>\n<b>اختر قسم الرقم:</b>",
            reply_markup=markup); return
    if data.startswith("owner_addnum_category_"):
        category_id = int(data.rsplit("_", 1)[-1])
        category = get_category(category_id)
        if not category:
            safe_answer_callback_query(call.id, "القسم غير متاح", show_alert=True)
            return
        st = user_states.get(call.message.chat.id, {})
        st["category_id"] = category_id
        st["category_name"] = category[2]
        st["step"] = "add_number_price"
        user_states[call.message.chat.id] = st
        safe_answer_callback_query(call.id, f"تم اختيار: {category[2]}")
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>القسم: {html_escape(category[2])}</b>\n<b>أرسل السعر:</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel"))); return
    if data.startswith("owner_number_price_"):
        number_id = int(data.rsplit("_", 1)[-1])
        row = db_exec("SELECT phone, price FROM numbers WHERE id = ?", (number_id,), "one")
        if not row:
            safe_answer_callback_query(call.id, "الرقم غير موجود", show_alert=True)
            return
        user_states[call.message.chat.id] = {"step": "owner_number_price", "number_id": number_id}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(f"<b>تعديل سعر الرقم</b>\n\nالرقم: <code>{html_escape(str(row[0]))}</code>\n"
                  f"السعر الحالي: <code>{format_money(row[1])}$</code>\n\nأرسل السعر الجديد بالدولار:"),
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء", callback_data=f"owner_number_{number_id}")))
        return
    if data.startswith("owner_number_move_to_"):
        parts = data.split("_")
        number_id, category_id = int(parts[-2]), int(parts[-1])
        category = db_exec("SELECT platform, name FROM number_categories WHERE id = ?", (category_id,), "one")
        number = db_exec("SELECT platform FROM numbers WHERE id = ?", (number_id,), "one")
        if not category or not number or category[0] != number[0]:
            safe_answer_callback_query(call.id, "القسم غير صالح لهذا الرقم", show_alert=True)
            return
        db_exec("UPDATE numbers SET category_id = ? WHERE id = ?", (category_id, number_id))
        safe_answer_callback_query(call.id, f"تم نقل الرقم إلى قسم {category[1]}")
        show_number_details(call, number_id)
        return
    if data.startswith("owner_number_move_"):
        number_id = int(data.rsplit("_", 1)[-1])
        row = db_exec("SELECT phone, platform, category_id FROM numbers WHERE id = ?", (number_id,), "one")
        if not row:
            safe_answer_callback_query(call.id, "الرقم غير موجود", show_alert=True)
            return
        categories = db_exec(
            "SELECT id, name FROM number_categories WHERE platform = ? AND is_visible = 1 ORDER BY sort_order, id",
            (row[1],), "all") or []
        markup = types.InlineKeyboardMarkup(row_width=2)
        for category_id, category_name in categories:
            if category_id == row[2]:
                continue
            markup.row(types.InlineKeyboardButton(
                str(category_name), callback_data=f"owner_number_move_to_{number_id}_{category_id}", style="success"))
        markup.row(types.InlineKeyboardButton("إلغاء", callback_data=f"owner_number_{number_id}"))
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>نقل الرقم إلى قسم آخر</b>\n\nالرقم: <code>{html_escape(str(row[0]))}</code>\nاختر القسم الجديد:",
            reply_markup=markup)
        return
    if data == "owner_list_numbers":
        numbers_page(call, 0); return
    if data.startswith("owner_numbers_"):
        numbers_page(call, int(data.split("_")[-1])); return
    if data.startswith("owner_number_"):
        show_number_details(call, int(data.split("_")[-1])); return
    if data == "owner_finance":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_finance_text(),
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        return
    if data == "owner_activity":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_activity_text(),
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        return
    if data == "owner_referrals":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_referrals_text(),
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button()))
        return
    if data == "owner_start_message":
        user_states[call.message.chat.id] = {"step": "owner_start_message"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(
                "<b>تغيير رسالة البدء</b>\n\n"
                "أرسل رسالة البدء الجديدة الآن بعد تطبيق تنسيقات تيليجرام "
                "المدمجة عليها من أدوات التطبيق.\n\n"
                "المتغيرات التي يستبدلها البوت تلقائياً لكل مستخدم:\n"
                "<code>#Name</code> الاسم الأول\n"
                "<code>#id</code> أيدي الحساب\n"
                "<code>#user</code> يوزر الحساب\n"
                "<code>#B</code> رصيد المستخدم\n"
                "<code>#CURRENCY</code> رمز عملة المستخدم الحالية\n"
                "<code>#S</code> عدد الإحالات الناجحة\n\n"
                "لا تكتب HTML أو Markdown. الحد الأقصى للرسالة 4096 حرفاً."
            ),
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back")))
        return
    if data == "owner_vodafone_number":
        user_states[call.message.chat.id] = {"step": "owner_vodafone_number"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>رقم تحويل Vodafone Cash الحالي:</b> <code>{html_escape(get_vodafone_number())}</code>\n\nأرسل الرقم الجديد:",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_settings_menu")))
        return
    if data == "owner_vodafone_rate":
        user_states[call.message.chat.id] = {"step": "owner_vodafone_rate"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(f"<b>سعر التحويل الحالي:</b> <code>{get_vodafone_egp_per_usd_decimal():.4f}</code> جنيه = 1 دولار\n\n"
                  "أرسل عدد الجنيهات التي تساوي دولاراً واحداً، مثال: <code>50</code>"),
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_settings_menu")))
        return
    if data == "owner_eur_rate":
        user_states[call.message.chat.id] = {"step": "owner_eur_rate"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(f"<b>سعر اليورو الحالي:</b> <code>{get_eur_per_usd_decimal():.6f}</code> EUR = 1 USD\n\n"
                  "أرسل عدد اليوروهات التي تساوي دولاراً واحداً، مثال: <code>0.92</code>"),
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_settings_menu")))
        return
    if data == "owner_referral_reward":
        user_states[call.message.chat.id] = {"step": "owner_referral_reward"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>مكافأة الإحالة الحالية:</b> <code>{get_referral_reward():.3f}$</code>\n\nأرسل المبلغ الجديد بالدولار:",
            reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_settings_menu")))
        return
    if data == "owner_sell_number_price":
        user_states[call.message.chat.id] = {"step": "owner_sell_number_price"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(f"<b>سعر بيع الرقم الحالي:</b> <code>{format(get_sell_number_price(), 'f')}$</code>\n\n"
                  "أرسل السعر الجديد بالدولار، مثال: <code>0.30</code>"),
            reply_markup=types.InlineKeyboardMarkup().row(
                owner_back_button("owner_settings_menu")))
        return
    if data == "owner_transfer_commission":
        user_states[call.message.chat.id] = {"step": "owner_transfer_commission"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(f"<b>عمولة التحويل الحالية:</b> <code>{get_transfer_commission():.2f}$</code>\n\n"
                  "أرسل العمولة الجديدة بالدولار، أو أرسل <code>0</code> لإلغاء العمولة."),
            reply_markup=types.InlineKeyboardMarkup().row(
                owner_back_button("owner_general_settings")))
        return
    if data == "owner_proof_channel":
        user_states[call.message.chat.id] = {"step": "owner_proof_channel"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_proof_channel_text(),
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back")))
        return
    if data == "owner_force_subscription":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_force_subscription_text(),
            reply_markup=owner_force_subscription_panel())
        return
    if data == "owner_force_add":
        user_states[call.message.chat.id] = {"step": "owner_force_add"}
        safe_answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "<b>أرسل معرف القناة مثل:</b> <code>@channel</code>")
        return
    if data.startswith("owner_force_delete_"):
        channel_id = int(data.rsplit("_", 1)[-1])
        db_exec("DELETE FROM mandatory_channels_primary WHERE id = ?", (channel_id,))
        safe_answer_callback_query(call.id, "تم حذف القناة")
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_force_subscription_text(),
            reply_markup=owner_force_subscription_panel())
        return
    if data == "owner_force_message":
        user_states[call.message.chat.id] = {"step": "owner_force_message"}
        safe_answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "<b>أرسل رسالة الاشتراك الجديدة.</b> استخدم <code>#Name</code> لاسم المستخدم.")
        return
    if data == "owner_mtproto":
        user_states.pop(call.message.chat.id, None)
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=owner_mtproto_text(),
            reply_markup=owner_mtproto_panel())
        return
    if data == "owner_mtproto_connect":
        stop_payment_account_monitor()
        user_states[call.message.chat.id] = {"step": "owner_mtproto_phone"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                "<b>ربط حساب الدفع عبر MTProto</b>\n\n"
                f"أرسل رقم الهاتف المرتبط بالحساب {payment_account_username()} "
                "بصيغة دولية، مثال: <code>+9665xxxxxxxx</code>\n\n"
                "سيصل كود Telegram إلى الحساب، ثم قد يطلب البوت كلمة مرور التحقق بخطوتين."
            ),
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_mtproto")))
        return
    if data == "owner_stars_rate":
        user_states[call.message.chat.id] = {"step": "owner_stars_rate"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                "<b>تعديل سعر Telegram Star</b>\n\n"
                f"السعر الحالي: <code>{format_stars_usd_rate()}$</code>\n"
                "أرسل قيمة النجمة الواحدة بالدولار، مثال: <code>0.013</code>.\n"
                "سيُستخدم السعر نفسه لحساب Stars وقيمة Gift NFT."
            ),
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_mtproto")))
        return
    if data == "owner_mtproto_stop":
        stop_payment_account_monitor()
        safe_answer_callback_query(call.id, "تم إيقاف المراقبة")
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=owner_mtproto_text(),
            reply_markup=owner_mtproto_panel())
        return
    if data == "owner_stats":
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=owner_dashboard_text(), reply_markup=owner_panel()); return

    # ===== أزرار المستخدم =====
    if data == "buy_number":
        safe_answer_callback_query(call.id)
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton("تيـليـجـرام", callback_data="platform_telegram", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_TELEGRAM),
            types.InlineKeyboardButton("واتـسـاب", callback_data="platform_whatsapp", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_WHATSAPP))
        markup.row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger"))
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>شـراء رقـم</b>\n\n<b>يـرجى إختـيار المنصـه المـطلـوبة للمـتـابعـة  :</b>", reply_markup=markup)
    elif data == "buy_balance":
        safe_answer_callback_query(call.id)
        markup = types.InlineKeyboardMarkup(row_width=2)

        markup.row(
            types.InlineKeyboardButton("Telegram Stars", callback_data="pay_stars", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_STARS),
            types.InlineKeyboardButton("Ton Coin", callback_data="pay_ton", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_TON))
        markup.row(
            types.InlineKeyboardButton("Vodafone Cash", callback_data="pay_vodafone", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_VODAFONE),
            types.InlineKeyboardButton("Gift Nft", callback_data="pay_nft", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_NFT))
        markup.row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger"))
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>شـراء رصـيد</b>\n\n<b>لشـراء رصـيد قـم بإخـتيـار طـريقـه الـدفـع التـي تـريدهـا  :</b>", reply_markup=markup)
    elif data == "transfer_balance":
        safe_answer_callback_query(call.id)
        user_states[call.message.chat.id] = {"step": "awaiting_target"}
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger"))
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>تحـويـل رصـيد</b>\n\n<b>لتـحويـل رصـيد قـم بارسـال User أو ID المستـخدم الـذي تـود إرسـال الـرصـيد له  :</b>", reply_markup=markup)
    elif data == "my_sold_numbers":
        my_sold_numbers(call)
    elif data.startswith("my_sold_number_"):
        my_sold_number_details(call, int(data.rsplit("_", 1)[-1]))
    elif data == "sell_number":
        sell_number_menu(call)
    elif data == "seller_earnings":
        seller_earnings_menu(call)
    elif data == "earnings_withdraw_start":
        earnings_withdraw_method_menu(call)
    elif data == "earnings_withdraw_vodafone":
        prepare_earnings_vodafone_withdrawal(call)
    elif data == "earnings_withdraw_stars":
        prepare_earnings_stars_withdrawal(call)
    elif data == "earnings_withdraw_confirm":
        confirm_earnings_withdrawal(call)
    elif data == "earnings_withdraw_cancel":
        user_states.pop(call.message.chat.id, None)
        seller_earnings_menu(call)
    elif data.startswith("earnings_withdraw_approve_"):
        handle_earnings_withdrawal_review(call, True)
    elif data.startswith("earnings_withdraw_reject_"):
        handle_earnings_withdrawal_review(call, False)
    elif data == "sell_number_start":
        safe_answer_callback_query(call.id)
        user_states[call.message.chat.id] = {"step": "sell_number_phone"}
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.row(types.InlineKeyboardButton(
            "أسـعار الأرقـام",
            url=PRICES_MINI_APP_URL,
            style="success"))
        markup.row(types.InlineKeyboardButton("إلغاء", callback_data="back_main", style="danger"))
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                "<b>بيع رقم Telegram</b>\n\n"
                "قم بإرسال الرقم الذي تريد بيعه بالصيغة الدولية.\n"
                "مثال: <code>+201097128245</code>\n\n"
                "<b>ملاحظات مهمة:</b>\n"
                "• سيتم تسجيل دخول البوت للرقم لفحصه بالكامل\n"
                "• سيتم عرض تقرير شامل بحالة الرقم\n"
                "• بعد الموافقة، سيتم عرض الرقم للبيع في البوت\n"
                "• عند بيعه، سيتم إضافة المبلغ إلى أرباحك المنفصلة\n\n"
                "<i>بإرسالك للـرقم.. فـأنت توافق على هذه الشروط.</i>"
            ),
            reply_markup=markup)
    elif data.startswith("sell_confirm_"):
        phone = data.replace("sell_confirm_", "")
        state = user_states.get(call.message.chat.id, {})
        if state.get("step") != "sell_number_confirm" or state.get("phone") != phone:
            safe_answer_callback_query(call.id, "انتهت صلاحية الطلب", show_alert=True)
            return
        safe_answer_callback_query(call.id, "جاري تسجيل الدخول للرقم...")
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text="<b>جاري إرسال كود الدخول للرقم...</b>\n\nسيصلك الكود هنا.",
            reply_markup=None)
        user_states[call.message.chat.id] = {
            "step": "sell_number_code",
            "phone": phone,
            "sell_mode": True
        }
        run_async(start_sell_session(call.message.chat.id, phone))
    elif data.startswith("sell_cancel_"):
        phone = data.replace("sell_cancel_", "")
        state = user_states.pop(call.message.chat.id, None) or {}
        db_exec(
            "UPDATE sell_requests SET status = 'cancelled' "
            "WHERE user_id = ? AND phone = ? AND status IN ('pending', 'review')",
            (call.from_user.id, phone))
        if state.get("client"):
            run_async(safe_telethon_disconnect(state.get("client")))
        cleanup_session_files(state.get("session_name"))
        safe_answer_callback_query(call.id, "تم إلغاء البيع")
        name = call.from_user.first_name
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=f"<b>القائمة الرئيسية</b>\n\n\n<b>استخدم الأزرار أدناه</b>",
            reply_markup=main_menu())
    elif data.startswith("sell_recheck_"):
        phone = data.replace("sell_recheck_", "")
        state = user_states.get(call.message.chat.id, {})
        if state.get("step") != "sell_number_final" or state.get("phone") != phone:
            safe_answer_callback_query(call.id, "انتهت صلاحية الطلب", show_alert=True)
            return
        safe_answer_callback_query(call.id, "جاري إعادة فحص الحساب...")
        run_async(recheck_sell_account(call, phone, state))
    elif data.startswith("sell_final_confirm_"):
        phone = data.replace("sell_final_confirm_", "")
        state = user_states.get(call.message.chat.id, {})
        if state.get("step") != "sell_number_final" or state.get("phone") != phone:
            safe_answer_callback_query(call.id, "انتهت صلاحية الطلب", show_alert=True)
            return
        safe_answer_callback_query(call.id, "جاري إعادة التحقق من الجلسات...")
        run_async(complete_sell_confirmation(call, phone, state))
    elif data.startswith("sell_final_cancel_"):
        phone = data.replace("sell_final_cancel_", "")
        state = user_states.get(call.message.chat.id, {})
        db_exec(
            "UPDATE sell_requests SET status = 'cancelled' "
            "WHERE user_id = ? AND phone = ? AND status IN ('pending', 'review')",
            (call.from_user.id, phone))
        if state.get("session_name"):
            cleanup_session_files(state["session_name"])
        if state.get("client"):
            run_async(safe_telethon_disconnect(state.get("client")))
        user_states.pop(call.message.chat.id, None)
        safe_answer_callback_query(call.id, "تم إلغاء البيع وحذف الجلسة")
        name = call.from_user.first_name
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=f"<b>القائمة الرئيسية</b>\n\n\n<b>استخدم الأزرار أدناه</b>",
            reply_markup=main_menu())
    elif data == "platform_telegram":
        show_category_menu(call, "telegram")
    elif data == "platform_whatsapp":
        show_category_menu(call, "whatsapp")
    elif data.startswith("categories_"):
        show_category_menu(call, data.rsplit("_", 1)[-1])
    elif data.startswith("category_"):
        category_id = int(data.rsplit("_", 1)[-1])
        category = get_category(category_id)
        if not category or not category[4]:
            safe_answer_callback_query(call.id, "القسم غير متاح", show_alert=True)
        else:
            show_platform_numbers(call, category[1], category_id=category_id)
    elif data.startswith("sort_country_"):
        parts = data.split("_")
        platform = parts[2] if len(parts) > 2 else "telegram"
        category_id = int(parts[3]) if len(parts) > 3 and parts[3] != "0" else None
        safe_answer_callback_query(call.id)
        show_platform_numbers(call, platform, category_id=category_id, sort_by="country")
    elif data.startswith("sort_price_"):
        parts = data.split("_")
        platform = parts[2] if len(parts) > 2 else "telegram"
        category_id = int(parts[3]) if len(parts) > 3 and parts[3] != "0" else None
        safe_answer_callback_query(call.id)
        show_platform_numbers(call, platform, category_id=category_id, sort_by="price")
    elif data.startswith("sort_quantity_"):
        parts = data.split("_")
        platform = parts[2] if len(parts) > 2 else "telegram"
        category_id = int(parts[3]) if len(parts) > 3 and parts[3] != "0" else None
        safe_answer_callback_query(call.id)
        show_platform_numbers(call, platform, category_id=category_id, sort_by="quantity")
    elif data.startswith("group_numbers_"):
        show_number_group(call, int(data.rsplit("_", 1)[-1]))
    elif data == "pay_stars":
        if not payment_account_is_configured():
            bot.answer_callback_query(
                call.id,
                "طريقة Stars غير مفعلة حالياً",
                show_alert=True)
            return
        user_states[call.message.chat.id] = {"step": "stars_amount"}
        start_payment_account_monitor()
        safe_answer_callback_query(call.id)
        max_stars = get_stars_max_single_transfer()
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                "<b>شحن الرصيد عبر Telegram Stars</b>\n\n"
                "أرسل <b>عدد النجوم الذي ستقوم بتحويله</b>، مثال: "
                "<code>500</code>.\n"
                "سيحسب البوت الرصيد بالدولار تلقائياً، ثم أرسل العدد المطلوب "
                "من نفس حسابك إلى:\n"
                f"<code>{payment_account_username()}</code>\n\n"
                f"الحد الأدنى للطلب: <code>{MIN_STARS_PER_PAYMENT}</code> Stars.\n"
                f"الحد الآمن للتحويل الواحد: <code>{max_stars:,}</code> Stars.\n"
                "إذا كان العدد أكبر، سيقسمه البوت إلى تحويلات منفصلة.\n\n"
                f"سعر الاحتساب الحالي: <code>{format_stars_usd_rate()}$</code> "
                f"لكل نجمة.\n"
                f"صلاحية الطلب: <code>{PAYMENT_DEPOSIT_EXPIRY_MINUTES} دقيقة</code>."
            ))
    elif data == "pay_ton":
        user_states[call.message.chat.id] = {"step": "ton_usd_amount"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                "<b>شـراء رصـيد عـبر TON</b>\n\n"
                "أرسل قيمة الرصيد المطلوبة بالدولار، مثال: <code>10</code>\n"
                "سيتم جلب سعر TON/USD تلقائياً من TonAPI، "
                "ثم إنشاء فاتورة وتعليق دفع فريد لك."
            ),
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger")))
    elif data.startswith("ton_cancel_"):
        deposit_id = int(data.rsplit("_", 1)[-1])
        db_exec(
            "UPDATE ton_deposits SET status = 'cancelled' "
            "WHERE id = ? AND user_id = ? AND status = 'pending'",
            (deposit_id, call.from_user.id))
        user_states.pop(call.message.chat.id, None)
        safe_answer_callback_query(call.id, "تم إلغاء الفاتورة")
        name = call.from_user.first_name or "مستخدم"
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=f"<b>القائمة الرئيسية</b>\n\n\n<b>استخدم الأزرار أدناه</b>",
            reply_markup=main_menu())
    elif data == "payment_cancel_current":
        db_exec(
            "UPDATE payment_deposits SET status = 'cancelled' "
            "WHERE user_id = ? AND status = 'pending'",
            (call.from_user.id,))
        user_states.pop(call.message.chat.id, None)
        safe_answer_callback_query(call.id, "تم إلغاء طلب الدفع")
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text="<b>تم إلغاء طلب الدفع.</b>",
            reply_markup=main_menu())
    elif data == "pay_vodafone":
        user_states[call.message.chat.id] = {"step": "vodafone_amount"}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=("<b>شـراء رصـيد عـبر Vodafone Cash</b>\n\n"
                  "<b>يـرجى إرسال المبلـغ الذي تود شحـنه <u>بالجـنيـه المصـري</u></b>"),
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("رجوع", callback_data="back_main", style="danger")))
    elif data == "vodafone_continue":
        state = user_states.get(call.message.chat.id, {})
        if state.get("step") != "vodafone_confirm":
            safe_answer_callback_query(call.id, "انتهت صلاحية الطلب", show_alert=True)
            return
        amount_egp = Decimal(str(state["amount_egp"]))
        amount_usd = Decimal(str(state["amount_usd"]))
        db_exec(
            "INSERT INTO vodafone_deposits (user_id, amount_egp, amount_usd) VALUES (?, ?, ?)",
            (call.from_user.id, format(amount_egp, "f"), format(amount_usd, "f")))
        deposit = db_exec("SELECT id FROM vodafone_deposits WHERE user_id = ? ORDER BY id DESC LIMIT 1", (call.from_user.id,), "one")
        user_states[call.message.chat.id] = {"step": "vodafone_proof", "deposit_id": deposit[0] if deposit else None}
        safe_answer_callback_query(call.id)
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(f"<b>الآن قـم بالـتحـويل لهـذا الرقـم:</b> <code>{html_escape(get_vodafone_number())}</code>\n\n"
                  "<b>ثـم قـم بـارسال صـوره التحـويل هنـا</b>\n\n"
                  "<b>علـماً بأن:</b>\n"
                  "- أي زياده أو نقصان في المبلغ لن يتم قبول طلبك و لن يتم استرداد رصيدك\n"
                  "- أي عملية احتيال بصور مزيفة سيتم حظرك فوراً\n"
                  "- أي عبث في الدفع بإرسال صور عشوائية ليس لها علاقة بالدفع سيتم حظرك فوراً\n\n"
                  "يرجى الالتزام بالقوانين لعدم اتخاذ أي إجراء ضدك\n"
                  "عملية التحقق من الدفع قد تستغرق من 1 دقيقة إلى 12 ساعة"),
            reply_markup=types.InlineKeyboardMarkup().row(types.InlineKeyboardButton("رجوع", callback_data="vodafone_cancel", style="danger")))
        return
    elif data == "vodafone_cancel":
        state = user_states.pop(call.message.chat.id, {})
        if state.get("deposit_id"):
            db_exec("UPDATE vodafone_deposits SET status = 'cancelled' WHERE id = ? AND user_id = ? AND status = 'pending'", (state["deposit_id"], call.from_user.id))
        safe_answer_callback_query(call.id, "تم إلغاء الدفع")
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text="<b>تم إلغاء الدفع.</b>", reply_markup=main_menu())
        return
    elif data.startswith("vodafone_accept_") or data.startswith("vodafone_reject_"):
        if call.from_user.id not in OWNER_IDS and not is_admin(call.from_user.id):
            safe_answer_callback_query(call.id, "غير مصرح", show_alert=True)
            return
        deposit_id = int(data.rsplit("_", 1)[-1])
        accepted = data.startswith("vodafone_accept_")
        status = "approved" if accepted else "rejected"
        if accepted:
            row = db_exec("SELECT user_id, amount_usd FROM vodafone_deposits WHERE id = ? AND status = 'pending'", (deposit_id,), "one")
            if row:
                db_exec("UPDATE vodafone_deposits SET status = ?, reviewed_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'pending'", (status, deposit_id))
                update_balance(row[0], row[1])
                bot.send_message(row[0], f"<b>تم قبول طلب Vodafone Cash وإضافة <code>{format_user_money(row[0], row[1])}</code> إلى رصيدك.</b>")
        else:
            row = db_exec("SELECT user_id FROM vodafone_deposits WHERE id = ? AND status = 'pending'", (deposit_id,), "one")
            if row:
                db_exec("UPDATE vodafone_deposits SET status = ?, reviewed_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'pending'", (status, deposit_id))
                bot.send_message(row[0], "<b>تم رفض طلب Vodafone Cash.</b>")
        safe_answer_callback_query(call.id, "تم قبول الطلب" if accepted else "تم رفض الطلب")
        try:
            result_markup = types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton(
                    "تم القبول" if accepted else "تم الرفض",
                    callback_data="owner_noop",
                    style="success" if accepted else "danger",
                    icon_custom_emoji_id=(
                        CUSTOM_EMOJI_SUCCESS if accepted else CUSTOM_EMOJI_FAILURE)))
            bot.edit_message_reply_markup(
                call.message.chat.id,
                call.message.message_id,
                reply_markup=result_markup)
        except Exception:
            pass
        return
    elif data == "pay_nft":
        if not payment_account_is_configured():
            bot.answer_callback_query(
                call.id,
                "طريقة Gift NFT غير مفعلة حالياً",
                show_alert=True)
            return
        try:
            deposit = create_payment_deposit(
                call.from_user.id,
                "gift_nft",
                requested_usd=0,
                expected_stars=0)
        except sqlite3.Error as exc:
            print(f"تعذر إنشاء طلب Gift NFT: {exc}")
            safe_answer_callback_query(call.id, "تعذر إنشاء الطلب", show_alert=True)
            return
        user_states.pop(call.message.chat.id, None)
        start_payment_account_monitor()
        safe_answer_callback_query(call.id)
        safe_edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=(
                "<b>شحن الرصيد عبر Gift NFT</b>\n\n"
                f"أرسل الهدية المطوّرة إلى الحساب <code>{payment_account_username()}</code>.\n"
                "سيقرأ البوت قيمة الهدية الرسمية من بيانات Telegram، "
                "ويحوّل قيمة النجوم إلى الدولار بالسعر الحالي ثم يضيفها لرصيدك.\n\n"
                f"سعر الاحتساب: <code>{format_stars_usd_rate()}$</code> لكل نجمة\n"
                f"صلاحية طلب الاستلام: <code>{PAYMENT_DEPOSIT_EXPIRY_MINUTES} دقيقة</code>\n\n"
                "مهم: أرسل الهدية من نفس حساب Telegram المستخدم في هذا البوت، "
                "ولا ترسلها من حساب آخر."
            ),
            reply_markup=types.InlineKeyboardMarkup(row_width=1).row(
                types.InlineKeyboardButton(
                    f"فتح حساب {payment_account_username()}",
                    url=f"https://t.me/{payment_account_username().lstrip('@')}",
                    style="primary"),
                types.InlineKeyboardButton(
                    "إلغاء الطلب",
                    callback_data="payment_cancel_current",
                    style="danger")))
    elif data == "back_main":
        safe_answer_callback_query(call.id)
        state = user_states.pop(call.message.chat.id, None) or {}
        if state.get("client"):
            run_async(safe_telethon_disconnect(state.get("client")))
        cleanup_session_files(state.get("session_name"))
        name = call.from_user.first_name
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=f"<b>القائمة الرئيسية</b>\n\n\n<b>استخدم الأزرار أدناه</b>", reply_markup=main_menu())
    elif data == "invite":
        safe_answer_callback_query(call.id)
        bot_info = bot.get_me()
        invite_link = f"https://t.me/{bot_info.username}?start=ref{call.from_user.id}"
        markup = types.InlineKeyboardMarkup(row_width=1)
        btn_copy = types.InlineKeyboardButton("Copy link", copy_text=types.CopyTextButton(invite_link), style="success")
        btn_back = types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger")
        markup.row(btn_copy)
        markup.row(btn_back)
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=(f"<b>دعوة صـديق</b>\n\n"
                  "<tg-emoji emoji-id='5233375413467629494'>⚡️</tg-emoji>"
                  "<tg-emoji emoji-id='5233262253964281609'>⚡️</tg-emoji>"
                  "<tg-emoji emoji-id='5233490230828353538'>⚡️</tg-emoji>"
                  "<tg-emoji emoji-id='5233310452087278900'>⚡️</tg-emoji>"
                  "<tg-emoji emoji-id='5233239482047678477'>⚡️</tg-emoji>"
                  "<tg-emoji emoji-id='5233196154417596568'>⚡️</tg-emoji>"
                  "<tg-emoji emoji-id='5233448170213624726'>⚡️</tg-emoji>"
                  "<tg-emoji emoji-id='5233722665868477898'>⚡️</tg-emoji>\n\n"
                  f"<b>قـم بمشـاركـة رابـط الدعـوه التـالـي لكـي تحصـل علـى {get_referral_reward():.3f} $ "
                  f"على كل مسـتخـدم ينضـم للبـوت مـن خلالـك  !</b>\n\n"
                  f"<code>{invite_link}</code>"),
            reply_markup=markup)
    elif data == "currency_menu":
        safe_answer_callback_query(call.id)
        current = get_user_currency(call.from_user.id)
        markup = types.InlineKeyboardMarkup(row_width=1)
        for code, label in (("USD", "الدولار الأمريكي ($)"), ("EGP", "الجنيه المصري (جنيه)"), ("EUR", "اليورو (€)")):
            mark = " ✓" if code == current else ""
            markup.row(types.InlineKeyboardButton(
                label + mark, callback_data=f"currency_set_{code}", style="success" if code == current else "primary"))
        markup.row(types.InlineKeyboardButton("رجوع للملف الشخصي", callback_data="account", style="danger"))
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=("<b>تغـيير الـعمـلـة</b>\n\n"
                  "اختر العملة التي تريد عرض رصيدك وأسعارك بها.\n"
                  f"سعر الجنيه: <code>{get_vodafone_egp_per_usd_decimal():.4f}</code> EGP/USD\n"
                  f"سعر اليورو: <code>{get_eur_per_usd_decimal():.6f}</code> EUR/USD"),
            reply_markup=markup)
    elif data.startswith("currency_set_"):
        currency = data.rsplit("_", 1)[-1].upper()
        if currency not in ("USD", "EGP", "EUR"):
            safe_answer_callback_query(call.id, "عملة غير صالحة", show_alert=True)
            return
        set_user_currency(call.from_user.id, currency)
        safe_answer_callback_query(call.id, f"تم اختيار {currency_label(currency)}")
        data = "account"
        user = get_user(call.from_user.id, call.from_user.first_name, call.from_user.username)
        balance = user[3] if user else 0
        converted = convert_usd_to_currency(balance, currency)
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.row(types.InlineKeyboardButton("تغـيير الـعمـلـة", callback_data="currency_menu", style="primary", icon_custom_emoji_id="5341715473882955310"))
        markup.row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger"))
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>حسـابـي</b>\n\n<b>الاسـم  :  <a href='tg://user?id={user[0]}'>{user[1]}</a></b>\n"
                 f"<b>اليـوزر  :  {user[2] if user[2] != 'لا يوجد' else 'لا يوجد'}</b>\n"
                 f"<b>الأيـدي  :  {user[0]}</b>\n"
                 f"<b>الـرصـيـد  :  <code>{format(converted, 'f')} {currency}</code></b>\n"
                 f"<b>العملة الحالية  :  {currency_label(currency)}</b>", reply_markup=markup)
    elif data == "account":
        safe_answer_callback_query(call.id)
        user = get_user(call.from_user.id, call.from_user.first_name, call.from_user.username)
        balance = user[3] if user else 0
        currency = get_user_currency(call.from_user.id)
        converted = convert_usd_to_currency(balance, currency)
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.row(types.InlineKeyboardButton("تغـيير الـعمـلـة", callback_data="currency_menu", style="primary", icon_custom_emoji_id="5341715473882955310"))
        markup.row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger"))
        user_link = f'<a href="tg://user?id={user[0]}">{user[1]}</a>'
        safe_edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>حسـابـي</b>\n\n<b>الاسـم  :  {user_link}</b>\n"
                 f"<b>اليـوزر  :  {user[2] if user[2] != 'لا يوجد' else 'لا يوجد'}</b>\n"
                 f"<b>الأيـدي  :  {user[0]}</b>\n"
                 f"<b>الـرصـيـد  :  <code>{format(converted, 'f')} {currency}</code></b>\n"
                 f"<b>العملة الحالية  :  {currency_label(currency)}</b>",
            reply_markup=markup)
    elif data.startswith("telegram_login_done_"):
        release_purchased_telegram_session(call, int(data.rsplit("_", 1)[-1]))
    elif data.startswith("confirm_buynum_"):
        buy_number_flow(call, int(data.split("_")[-1]))
    elif data.startswith("buynum_"):
        show_number_preview(call, int(data.split("_")[-1]))
    elif data.startswith("select_country_"):
        parts = data.replace("select_country_", "").rsplit("_", 1)
        country_name = parts[0]
        emoji_id = parts[1] if len(parts) > 1 else "none"
        st = user_states.get(call.message.chat.id, {})
        st["country"] = country_name
        st["country_emoji"] = emoji_id if emoji_id != "none" else None
        st["step"] = "add_number_platform"
        user_states[call.message.chat.id] = st
        safe_answer_callback_query(call.id, f"تم اختيار: {country_name}")
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton("تيليجرام", callback_data="owner_addnum_platform_telegram"),
            types.InlineKeyboardButton("واتساب", callback_data="owner_addnum_platform_whatsapp"))
        markup.row(types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel"))
        safe_edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=f"<b>الدولة: {country_name}</b>\n<b>اختر المنصة:</b>", reply_markup=markup)

# ================== استقبال إثبات Vodafone Cash ==================
def submit_vodafone_review(message, state, sender_phone):
    deposit_id = state.get("deposit_id")
    row = db_exec(
        "SELECT amount_egp, amount_usd, proof_file_id FROM vodafone_deposits "
        "WHERE id = ? AND user_id = ? AND status = 'pending'",
        (deposit_id, message.from_user.id), "one")
    if not row or not row[2]:
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, "<b>انتهت صلاحية طلب الدفع أو لم يتم حفظ الصورة.</b>")
        return
    db_exec(
        "UPDATE vodafone_deposits SET sender_phone = ? "
        "WHERE id = ? AND user_id = ? AND status = 'pending'",
        (sender_phone, deposit_id, message.from_user.id))
    photo_file_id = row[2]
    user = get_user(message.from_user.id, message.from_user.first_name, message.from_user.username)
    username = f"@{user[2]}" if user and user[2] and user[2] != "لا يوجد" else "لا يوجد"
    last_name = message.from_user.last_name or "لا يوجد"
    created = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    caption = ("<b>طلب Vodafone Cash جديد</b>\n\n"
               f"المعرف: <code>{message.from_user.id}</code>\n"
               f"الاسم الأول: {html_escape(message.from_user.first_name or 'غير معروف')}\n"
               f"المستخدم: {html_escape(username)}\n"
               f"المبلغ بالجنيه: <code>{row[0]:.2f}</code>\n"
               f"المبلغ بالدولار: <code>{row[1]:.2f}$</code>\n"
               f"سعر التحويل: <code>{get_vodafone_egp_per_usd_decimal():.4f}</code> جنيه/دولار\n"
               f"الرقم المحول منه: <code>{html_escape(sender_phone)}</code>\n"
               f"وقت إرسال الرقم: <code>{created}</code>")
    markup = types.InlineKeyboardMarkup(row_width=2).row(
        types.InlineKeyboardButton("قبول", callback_data=f"vodafone_accept_{deposit_id}", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_SUCCESS),
        types.InlineKeyboardButton("رفض", callback_data=f"vodafone_reject_{deposit_id}", style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_FAILURE))
    try:
        review = bot.send_photo(VODAFONE_REVIEW_CHAT_ID, photo_file_id, caption=caption, reply_markup=markup)
    except Exception as exc:
        print(f"تعذر إرسال صورة مراجعة Vodafone إلى {VODAFONE_REVIEW_CHAT_ID}: {exc}")
        try:
            review = bot.send_message(VODAFONE_REVIEW_CHAT_ID, caption, reply_markup=markup)
        except Exception as fallback_exc:
            print(f"تعذر إرسال طلب مراجعة Vodafone حتى كنص: {fallback_exc}")
            review = None
    if review:
        db_exec(
            "UPDATE vodafone_deposits SET review_message_id = ? "
            "WHERE id = ? AND status = 'pending'",
            (getattr(review, "message_id", None), deposit_id))
    user_states.pop(message.chat.id, None)
    bot.send_message(
        message.chat.id,
        "<b>تـم إستـلام الصـوره والرقم</b>\n"
        "سيـتم مراجعـتها الآن و سيتـم إخبـارك بالنـتيـجة\n"
        "عمـليـة التحـقق من الدفـع قـد تستـغرق من 1 دقـيـقـة إلى 12 سـاعـة",
        reply_markup=types.InlineKeyboardMarkup().row(
            types.InlineKeyboardButton("رجوع", callback_data="back_main", style="danger")))


@bot.message_handler(content_types=['photo'])
def handle_vodafone_proof(message):
    state = user_states.get(message.chat.id, {})
    if state.get("step") == "re_editor_photo":
        if message.from_user.id not in OWNER_IDS:
            return
        if not _editor_session_valid(state):
            user_states.pop(message.chat.id, None)
            bot.send_message(message.chat.id, "<b>انتهت جلسة /Re، أرسل الأمر كردّ على الرسالة مرة أخرى.</b>")
            return
        caption_source = message.caption or ""
        if len(caption_source) > 1024:
            bot.send_message(message.chat.id, "<b>الوصف طويل جداً.</b> الحد الأقصى لوصف الصورة 1024 حرفاً.")
            return
        chat_id, message_id = _editor_target(state)
        caption = replace_message_variables(
            telegram_rich_text_to_html(caption_source, getattr(message, "caption_entities", None)), chat_id)
        source_caption = telegram_rich_text_to_html(caption_source, getattr(message, "caption_entities", None))
        markup = _editor_final_markup(state.get("buttons", []))
        try:
            if state.get("target_kind") == "photo":
                media = types.InputMediaPhoto(message.photo[-1].file_id, caption=caption, parse_mode="HTML")
                bot.edit_message_media(media, chat_id=chat_id, message_id=message_id, reply_markup=markup)
            else:
                bot.delete_message(chat_id, message_id)
                sent = bot.send_photo(chat_id, message.photo[-1].file_id, caption=caption, parse_mode="HTML", reply_markup=markup)
                state["target_message_id"] = sent.message_id
                state["target_kind"] = "photo"
            save_message_override(state.get("original_content", ""), source_caption, "photo", message.photo[-1].file_id)
            state["step"] = "re_editor"
            bot.send_message(message.chat.id, "<b>تم وضع الصورة والوصف بنجاح.</b>", reply_markup=editor_panel())
        except Exception as exc:
            bot.send_message(message.chat.id, f"<b>تعذر وضع الصورة:</b> <code>{html_escape(str(exc)[:300])}</code>")
        return
    if message.from_user.id not in OWNER_IDS and not user_subscribed_to_required_channels(message.from_user.id):
        send_force_subscription(message.chat.id)
        return
    if state.get("step") != "vodafone_proof":
        return
    deposit_id = state.get("deposit_id")
    if not deposit_id:
        bot.send_message(message.chat.id, "<b>لا يوجد طلب دفع فعال.</b>")
        return
    row = db_exec(
        "SELECT amount_egp, amount_usd, status FROM vodafone_deposits "
        "WHERE id = ? AND user_id = ? AND status = 'pending'",
        (deposit_id, message.from_user.id), "one")
    if not row:
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, "<b>انتهت صلاحية طلب الدفع.</b>")
        return
    photo = message.photo[-1]
    db_exec(
        "UPDATE vodafone_deposits SET proof_file_id = ? "
        "WHERE id = ? AND user_id = ? AND status = 'pending'",
        (photo.file_id, deposit_id, message.from_user.id))
    user_states[message.chat.id] = {
        "step": "vodafone_sender_phone",
        "deposit_id": deposit_id,
        "proof_file_id": photo.file_id,
        "proof_message_id": message.message_id}
    bot.send_message(
        message.chat.id,
        "<b>تـم إستـلام صـورة التحـويل</b>\n\n"
        "الآن أرسل رقم الهاتف الذي قمت بالتحويل منه:",
        reply_markup=types.InlineKeyboardMarkup().row(
            types.InlineKeyboardButton("رجوع", callback_data="vodafone_cancel", style="danger")))

async def handle_single_session_upload(message, state):
    session_base = os.path.join(
        SESSIONS_DIR, f"import_{message.chat.id}_{message.message_id}")
    original_name = str(getattr(message.document, "file_name", "") or "").lower()
    suffix = ".json" if original_name.endswith(".json") else (".txt" if original_name.endswith(".txt") else (".string" if original_name.endswith(".string") else ".session"))
    session_file = session_base + suffix
    source_path = session_file
    info = {}
    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded = bot.download_file(file_info.file_path)
        with open(session_file, "wb") as session_stream:
            session_stream.write(downloaded)
        info = await import_session_account(session_file)
        if not info["is_authorized"]:
            cleanup_imported_session_files(info.get("session_path") or session_base, source_path)
            bot.send_message(message.chat.id, f"<b>❌ فشل استيراد الجلسة.</b>\n\n{html_escape(info.get('error') or 'الجلسة غير مصادق عليها')}")
            return
        existing = existing_session_or_listing(info.get("account_id"), info.get("phone"))
        if existing:
            if info.get("session_client"):
                await safe_telethon_disconnect(info.get("session_client"))
            cleanup_imported_session_files(info.get("session_path") or session_base, source_path)
            if existing[0] == "listed":
                message_text = "<b>⚠️ الجلسة موجودة مسبقاً والرقم معروض للبيع.</b>"
            else:
                message_text = "<b>⚠️ الجلسة مضافة مسبقاً.</b>"
            bot.send_message(message.chat.id, message_text, reply_markup=imported_sessions_panel())
            return
        db_exec(
            "INSERT INTO imported_sessions "
            "(user_id, session_name, session_file, json_file, source_path, phone, country, country_emoji, "
            "account_name, account_username, account_id, is_authorized, monitor_active, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, 'active')",
            (message.from_user.id, os.path.basename(session_base), info.get("session_path") or session_file, None,
             info.get("source_path") or source_path,
             info["phone"], info["country"], info["country_emoji"],
             info["account_name"], info["account_username"], info["account_id"]))
        session_id_row = db_exec(
            "SELECT id FROM imported_sessions WHERE session_file = ? "
            "ORDER BY id DESC LIMIT 1", (info.get("session_path") or session_file,), "one")
        if session_id_row:
            start_imported_session_monitor(session_id_row[0], info.get("session_path") or session_file)
        if info.get("session_client"):
            await safe_telethon_disconnect(info.get("session_client"))
        secure_session_file(info.get("session_path") or session_file)
        bot.send_message(message.chat.id, "<b>تم استيراد الجلسة بنجاح.</b>",
                         reply_markup=imported_sessions_panel())
    except Exception as exc:
        print(f"فشل استيراد ملف session: {exc}")
        cleanup_imported_session_files(info.get("session_path") or session_base, source_path)
        bot.send_message(message.chat.id, "<b>فشل استيراد الجلسة.</b>")
    finally:
        user_states.pop(message.chat.id, None)


@bot.message_handler(content_types=['document'])
def handle_document_upload(message):
    state = user_states.get(message.chat.id, {})
    if state.get("step") != "owner_sessions_zip":
        return
    if message.from_user.id not in OWNER_IDS and not admin_can(message.from_user.id, "sessions"):
        bot.send_message(message.chat.id, "<b>غير مصرح</b>")
        return
    doc = message.document
    if not doc:
        return
    fname = (doc.file_name or "").lower()
    supported_archive = fname.endswith((".zip", ".tdata", ".tdesktop", ".tgdata"))
    supported_session = fname.endswith((".session", ".sqlite", ".db", ".json", ".txt", ".string", ".sessionstring"))
    if not (supported_archive or supported_session):
        bot.send_message(
            message.chat.id,
            "<b>الصيغة غير مدعومة.</b> أرسل ZIP/TData أو Telethon/Pyrogram SQLite "
            "أو JSON أو String Session.")
        return
    bot.send_message(message.chat.id, "<b>جاري استيراد الجلسات...</b>")
    if supported_session:
        run_async(handle_single_session_upload(message, state))
    else:
        run_async(handle_zip_upload(message, state))


@bot.message_handler(func=lambda message: message.chat.id in user_states, content_types=['text'])
def handle_steps(message):
    if message.from_user.id not in OWNER_IDS and not user_subscribed_to_required_channels(message.from_user.id):
        send_force_subscription(message.chat.id)
        return
    state = user_states.get(message.chat.id)
    if not state: return
    if state.get("step", "").startswith("re_editor") and not _editor_session_valid(state):
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, "<b>انتهت جلسة /Re، أرسل الأمر كردّ على الرسالة مرة أخرى.</b>")
        return
    step = state.get("step")
    if message.from_user.id in OWNER_IDS and step == "re_editor_text":
        editor_apply_text(message, state)
        return
    if message.from_user.id in OWNER_IDS and step == "re_editor_button":
        try:
            editor_apply_button(message, state)
        except (TypeError, ValueError):
            bot.send_message(message.chat.id, "<b>بيانات الزر غير صالحة.</b>")
        return
    if message.from_user.id in OWNER_IDS and step in ("re_editor_name", "re_editor_emoji"):
        index = int(state.get("editor_button_index", -1))
        buttons = state.get("buttons", [])
        if not (0 <= index < len(buttons)):
            bot.send_message(message.chat.id, "<b>الزر غير موجود.</b>")
            return
        if step == "re_editor_name":
            value = (message.text or "").strip()
            if not value or len(value) > 64:
                bot.send_message(message.chat.id, "<b>اسم الزر غير صالح.</b>")
                return
            buttons[index]["text"] = value
        else:
            value = (message.text or "").strip()
            if value == "-":
                buttons[index]["icon_custom_emoji_id"] = None
            else:
                emoji_id = parse_custom_emoji_from_message(message)
                bracket = re.fullmatch(r"\[\s*(\d{8,25})\s*\]", value)
                emoji_id = emoji_id or (bracket.group(1) if bracket else None)
                if not emoji_id:
                    bot.send_message(message.chat.id, "<b>أرسل إيموجيًا مميزًا من Telegram أو معرفًا صحيحًا.</b>")
                    return
                buttons[index]["icon_custom_emoji_id"] = str(emoji_id)
        save_button_override(buttons[index])
        chat_id, message_id = _editor_target(state)
        bot.edit_message_reply_markup(chat_id, message_id, reply_markup=_editor_final_markup(buttons))
        state["step"] = "re_editor"
        bot.send_message(message.chat.id, "<b>تم حفظ التعديل وسيبقى محفوظًا دائمًا.</b>", reply_markup=editor_panel())
        return

    if step == "owner_session_price":
        try:
            price = float(message.text.strip().replace(",", "."))
            if price <= 0:
                raise ValueError
        except Exception:
            bot.send_message(message.chat.id, "<b>أرسل سعراً صحيحاً أكبر من صفر.</b>")
            return
        session_id = state.get("session_id")
        category_id = state.get("category_id")
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, "<b>جاري عرض الجلسة للبيع...</b>")
        # نحتاج كائن call مشابه، لكننا نستدعي الدالة مباشرة بـ message
        class _FakeCall:
            def __init__(self, msg, uid):
                self.message = msg
                self.from_user = msg.from_user
                self.id = "internal"
            def answer(self, *args, **kwargs):
                pass
        # نستدعي الدالة بشكل غير مباشر
        run_async(complete_imported_session_listing_direct(message, session_id, category_id, price))
        return


    if step == "owner_force_add":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        username = (message.text or "").strip()
        if not re.fullmatch(r"@[A-Za-z0-9_]{4,32}", username):
            bot.send_message(message.chat.id, "<b>معرف القناة غير صالح.</b> أرسله مثل: <code>@channel</code>")
            return
        try:
            bot.get_chat(username)
            db_exec("INSERT OR IGNORE INTO mandatory_channels_primary (username) VALUES (?)", (username,))
        except Exception as exc:
            bot.send_message(message.chat.id, f"<b>تعذر إضافة القناة:</b> <code>{html_escape(str(exc))}</code>")
            return
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, owner_force_subscription_text(), reply_markup=owner_force_subscription_panel())
        return

    if step == "owner_force_message":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        value = (message.text or "").strip()
        if not value or len(value) > 4000:
            bot.send_message(message.chat.id, "<b>الرسالة غير صالحة أو طويلة.</b>")
            return
        set_setting("force_sub_message", value)
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, owner_force_subscription_text(), reply_markup=owner_force_subscription_panel())
        return

    if step == "earnings_withdraw_vodafone_phone":
        phone = re.sub(r"[\s\-()]+", "", str(message.text or ""))
        if phone.startswith("+20"):
            phone = "0" + phone[3:]
        elif phone.startswith("20") and len(phone) == 12:
            phone = "0" + phone[2:]
        if not re.fullmatch(r"01[0125]\d{8}", phone):
            bot.send_message(
                message.chat.id,
                "<b>رقم Vodafone Cash غير صالح.</b>\n"
                "أرسل رقم Vodafone مصرياً من 11 رقماً، مثال: <code>01012345678</code>.")
            return
        prepare_earnings_vodafone_confirmation(message, phone)
        return

    if step == "sell_number_phone":
        phone = normalize_phone_input(message.text)
        if not phone:
            bot.send_message(
                message.chat.id,
                "<b>الرقم غير صالح.</b>\n\n"
                "أرسل الرقم بالصيغة الدولية، مثال: <code>+201097128245</code>")
            return
        state["phone"] = phone
        state["step"] = "sell_number_confirm"
        user_states[message.chat.id] = state

        countries = detect_country(phone)
        country_name = countries[0][0] if countries else "غير معروف"

        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton(
                "تأكيد ومتابعة",
                callback_data=f"sell_confirm_{phone}",
                style="success"),
            types.InlineKeyboardButton(
                "إلغاء",
                callback_data="back_main",
                style="danger"))

        bot.send_message(
            message.chat.id,
            f"<b>تأكيد رقم البيع</b>\n\n"
            f"<b>الرقم:</b> <code>{html_escape(phone)}</code>\n"
            f"<b>الدولة:</b> {country_name}\n\n"
            "<b>ماذا سيحدث بعد التأكيد؟</b>\n"
            "1. سيتم تسجيل دخول البوت للرقم\n"
            "2. سيتم فحص الرقم بالكامل\n"
            "3. سيتم عرض تقرير شامل + السعر (0.3$)\n"
            "4. بعد موافقتك، سيتم عرض الرقم للبيع",
            reply_markup=markup)
        return

    if step == "sell_number_code":
        run_async(sell_sign_in_code(message.chat.id, message.text.strip()))
        return

    if step == "sell_number_2fa":
        state["password"] = message.text.strip()
        user_states[message.chat.id] = state
        run_async(sell_sign_in_2fa(message.chat.id, state["password"]))
        return

    if step in ("stars_amount", "stars_usd_amount"):
        try:
            raw_stars = (message.text or "").strip().replace(",", "").replace(" ", "")
            if not re.fullmatch(r"\d+", raw_stars):
                raise ValueError
            requested_stars = int(raw_stars)
            if requested_stars <= 0:
                raise ValueError
            if requested_stars < MIN_STARS_PER_PAYMENT:
                bot.send_message(
                    message.chat.id,
                    f"<b>الحد الأدنى لشحن Stars هو {MIN_STARS_PER_PAYMENT} نجمة.</b>\n"
                    "أرسل عدداً أكبر أو يساوي الحد الأدنى.")
                return
        except (TypeError, ValueError):
            bot.send_message(
                message.chat.id,
                "<b>أرسل عدداً صحيحاً من النجوم أكبر من صفر.</b>\n"
                "مثال: <code>500</code>")
            return

        max_stars = get_stars_max_single_transfer()
        transfer_parts = split_stars_transfers(requested_stars, max_stars)
        requested_usd = float(stars_to_usd(requested_stars))
        try:
            for index, transfer_stars in enumerate(transfer_parts):
                create_payment_deposit(
                    message.from_user.id,
                    "stars",
                    requested_usd=float(stars_to_usd(transfer_stars)),
                    expected_stars=transfer_stars,
                    cancel_existing=(index == 0))
        except sqlite3.Error as exc:
            print(f"تعذر إنشاء طلب Telegram Stars: {exc}")
            bot.send_message(
                message.chat.id,
                "<b>تعذر إنشاء طلب الدفع حالياً، حاول مرة أخرى.</b>",
                reply_markup=types.InlineKeyboardMarkup().row(
                    types.InlineKeyboardButton("رجوع", callback_data="back_main")))
            return

        user_states.pop(message.chat.id, None)
        if len(transfer_parts) == 1:
            transfer_text = (
                f"أرسل تحويلة واحدة بالضبط: "
                f"<code>{requested_stars:,}</code> Stars"
            )
        else:
            parts_text = " + ".join(
                f"<code>{part:,}</code>" for part in transfer_parts)
            transfer_text = (
                f"هذا العدد غير مدعوم في تحويل واحد لأنه أكبر من الحد الآمن، "
                f"لذلك يجب تقسيمه وإرسال <b>{len(transfer_parts)} تحويلات "
                f"منفصلة</b>:\n"
                f"{parts_text}\n\n"
                "أرسل كل جزء كتحويل مستقل إلى الحساب نفسه، ولا تجمعها في "
                "تحويل واحد."
            )
        bot.send_message(
            message.chat.id,
            "<b>طلب Telegram Stars جاهز <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\n"
            f"الرصيد المتوقع إضافته: <code>{format_user_money(message.from_user.id, requested_usd)}</code>\n"
            f"إجمالي النجوم: <code>{requested_stars:,}</code>\n\n"
            f"{transfer_text}\n\n"
            f"سعر الاحتساب: <code>{format_stars_usd_rate()}$</code> لكل نجمة\n\n"
            f"<b>أرسل النجوم من نفس حسابك إلى:</b>\n"
            f"<code>{payment_account_username()}</code>\n\n"
            "سيتم التحقق من كل تحويل تلقائياً خلال دقائق، ثم يضاف الرصيد "
            "إلى حسابك في البوت.\n\n"
            f"<i>صلاحية الطلب: {PAYMENT_DEPOSIT_EXPIRY_MINUTES} دقيقة.</i>",
            reply_markup=types.InlineKeyboardMarkup(row_width=1).row(
                types.InlineKeyboardButton(
                    f"فتح حساب {payment_account_username()}",
                    url=f"https://t.me/{payment_account_username().lstrip('@')}",
                    style="primary"),
                types.InlineKeyboardButton(
                    "إلغاء الطلب",
                    callback_data="payment_cancel_current",
                    style="danger")))
        return

    if step == "owner_start_message":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        source_text = message.text or ""
        if not source_text.strip():
            bot.send_message(message.chat.id, "<b>أرسل رسالة نصية غير فارغة.</b>")
            return
        if len(source_text) > 4096:
            bot.send_message(
                message.chat.id,
                "<b>الرسالة طويلة جداً.</b> الحد الأقصى هو <code>4096</code> حرفاً.")
            return
        start_message = telegram_rich_text_to_html(
            source_text, getattr(message, "entities", None))
        if not start_message:
            bot.send_message(message.chat.id, "<b>تعذر قراءة الرسالة. أرسلها مرة أخرى.</b>")
            return
        set_setting("start_message", start_message)
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            "<b>تم تغيير رسالة البدء بنجاح <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\n"
            "سيتم إرسالها للمستخدمين عند استخدام <code>/start</code>.",
            reply_markup=owner_panel())
        return

    if step == "owner_maintenance_message":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        value = message.text or ""
        if not value.strip() or len(value) > 4096:
            bot.send_message(message.chat.id, "<b>الرسالة غير صالحة أو أطول من 4096 حرفاً.</b>")
            return
        set_setting("maintenance_message", telegram_rich_text_to_html(value, getattr(message, "entities", None)))
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, "<b>تم تحديث رسالة الصيانة <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>", reply_markup=owner_general_settings_panel())
        return

    if step == "owner_add_manager_id":
        if message.from_user.id not in OWNER_IDS:
            user_states.pop(message.chat.id, None)
            return
        raw_id = (message.text or "").strip()
        if not raw_id.isdigit():
            bot.send_message(message.chat.id, "<b>الأيدي غير صالح.</b> أرسل أرقام الأيدي فقط.")
            return
        manager_id = int(raw_id)
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>اختر صلاحية الأيدي:</b> <code>{manager_id}</code>",
            reply_markup=manager_role_markup(manager_id))
        return

    if step == "owner_number_price":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        try:
            price = Decimal((message.text or "").strip().replace(",", "."))
            if not price.is_finite() or price <= 0:
                raise ValueError
        except (InvalidOperation, ValueError):
            bot.send_message(message.chat.id, "<b>أرسل سعراً صحيحاً أكبر من صفر.</b>")
            return
        number_id = state.get("number_id")
        updated = db_exec(
            "UPDATE numbers SET price = ? WHERE id = ?",
            (format(price, "f"), number_id))
        user_states.pop(message.chat.id, None)
        if updated is False:
            bot.send_message(message.chat.id, "<b>تعذر تحديث السعر.</b>")
            return
        bot.send_message(message.chat.id, "<b>تم تعديل سعر الرقم بنجاح.</b>", reply_markup=owner_panel())
        return
    if step == "owner_inventory_search":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        query = (message.text or "").strip()
        pattern = f"%{query}%"
        rows = db_exec("SELECT id, phone, country_code, platform, price, status FROM numbers WHERE status != 'sold' AND (phone LIKE ? OR country_code LIKE ? OR platform LIKE ?) ORDER BY id DESC LIMIT 30", (pattern, pattern, pattern), "all") or []
        markup = types.InlineKeyboardMarkup(row_width=1)
        for row in rows:
            markup.row(types.InlineKeyboardButton(f"#{row[0]} {row[1]} | {row[2]} | {row[3]} | {row[5]}", callback_data=f"owner_number_{row[0]}", style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_NUMBER))
        markup.row(owner_back_button("owner_inventory_menu"))
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, f"<b>نتائج البحث:</b> <code>{html_escape(query)}</code>\nعدد النتائج: <code>{len(rows)}</code>", reply_markup=markup)
        return

    if step == "owner_broadcast":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        value = message.text or ""
        if not value.strip() or len(value) > 4096:
            bot.send_message(message.chat.id, "<b>الإعلان غير صالح أو أطول من 4096 حرفاً.</b>")
            return
        rendered = telegram_rich_text_to_html(value, getattr(message, "entities", None))
        users = db_exec("SELECT user_id FROM users WHERE is_banned = 0", fetch="all") or []
        success = failed = 0
        for (user_id,) in users:
            try:
                bot.send_message(user_id, rendered, parse_mode="HTML")
                success += 1
            except Exception:
                failed += 1
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, f"<b>انتهى الإرسال <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\nتم الإرسال: <code>{success}</code>\nفشل الإرسال: <code>{failed}</code>", reply_markup=owner_panel())
        return

    if step == "vodafone_sender_phone":
        sender_phone = (message.text or "").strip().replace(" ", "").replace("-", "")
        if not re.fullmatch(r"01[0125]\d{8}", sender_phone):
            bot.send_message(
                message.chat.id,
                "<b>أرسل رقم الهاتف المصري الذي تم التحويل منه بشكل صحيح.</b>\n"
                "مثال: <code>01000000000</code>")
            return
        submit_vodafone_review(message, state, sender_phone)
        return

    if step == "vodafone_amount":
        try:
            amount_egp = Decimal((message.text or "").strip().replace(",", "."))
            if not amount_egp.is_finite() or amount_egp <= 0:
                raise ValueError
        except (InvalidOperation, TypeError, ValueError):
            bot.send_message(message.chat.id, "<b>يرجى إرسال مبلغ صحيح بالجنيه المصري.</b>")
            return
        amount_egp, amount_usd = calculate_vodafone_usd(amount_egp)
        user_states[message.chat.id] = {
            "step": "vodafone_confirm",
            "amount_egp": format(amount_egp, "f"),
            "amount_usd": format(amount_usd, "f")}
        bot.send_message(message.chat.id,
            f"<b>المـبلغ الـذي تود شحـنه هـو:</b> <code>{amount_egp:.2f}</code> <b>جنيه مصري</b>\n"
            f"<b>ويقابله بالدولار:</b> <code>{amount_usd:.2f}$</code>\n\n"
            "<b>هـل أنت متأكـد من إكمال الدفـع؟</b>",
            reply_markup=types.InlineKeyboardMarkup(row_width=2).row(
                types.InlineKeyboardButton("مـتابعـة الدفـع", callback_data="vodafone_continue", style="success"),
                types.InlineKeyboardButton("إلغاء الدفـع", callback_data="vodafone_cancel", style="danger")))
        return

    if step == "owner_vodafone_number":
        value = (message.text or "").strip().replace(" ", "").replace("-", "")
        if not re.fullmatch(r"01[0125]\d{8}", value):
            bot.send_message(message.chat.id, "<b>أرسل رقم Vodafone Cash مصرياً صحيحاً.</b>")
            return
        set_setting("vodafone_transfer_number", value)
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, "<b>تم تحديث رقم التحويل بنجاح.</b>", reply_markup=owner_settings_panel())
        return

    if step == "owner_transfer_commission":
        try:
            value = Decimal((message.text or "").strip().replace(",", "."))
            if not value.is_finite() or value < 0 or value > Decimal("1000000"):
                raise ValueError
        except (InvalidOperation, TypeError, ValueError):
            bot.send_message(
                message.chat.id,
                "<b>أرسل عمولة صحيحة من صفر أو أكثر.</b>\nمثال: <code>0.50</code>")
            return
        set_setting("transfer_commission", format(value, "f"))
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>تم تحديث عمولة التحويل.</b>\n"
            f"العمولة الجديدة: <code>{value:.2f}$</code>",
            reply_markup=owner_general_settings_panel())
        return

    if step == "owner_sell_number_price":
        try:
            value = Decimal((message.text or "").strip().replace(",", "."))
            if not value.is_finite() or value <= 0 or value > Decimal("1000000"):
                raise ValueError
        except (InvalidOperation, TypeError, ValueError):
            bot.send_message(
                message.chat.id,
                "<b>أرسل سعراً صحيحاً أكبر من صفر.</b>\nمثال: <code>0.30</code>")
            return
        set_setting("sell_number_price", format(value, "f"))
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>تم تحديث سعر بيع الرقم.</b>\nالسعر الجديد: <code>{format(value, 'f')}$</code>",
            reply_markup=owner_settings_panel())
        return

    if step == "owner_vodafone_rate":
        try:
            value = Decimal((message.text or "").strip().replace(",", "."))
            if not value.is_finite() or value <= 0 or value > Decimal("1000000"):
                raise ValueError
        except (InvalidOperation, TypeError, ValueError):
            bot.send_message(
                message.chat.id,
                "<b>أرسل سعراً صحيحاً أكبر من صفر.</b>\nمثال: <code>50</code>")
            return
        set_setting("vodafone_egp_per_usd", format(value, "f"))
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>تم تحديث سعر التحويل.</b>\n"
            f"<code>{value:.4f}</code> جنيه مصري = <code>1</code> دولار",
            reply_markup=owner_settings_panel())
        return

    if step == "owner_eur_rate":
        try:
            value = Decimal((message.text or "").strip().replace(",", "."))
            if not value.is_finite() or value <= 0 or value > Decimal("100"):
                raise ValueError
        except (InvalidOperation, TypeError, ValueError):
            bot.send_message(message.chat.id, "<b>أرسل سعر يورو صحيحاً أكبر من صفر.</b>\nمثال: <code>0.92</code>")
            return
        set_setting("eur_per_usd", format(value, "f"))
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>تم تحديث سعر اليورو.</b>\n<code>{value:.6f}</code> يورو = <code>1</code> دولار",
            reply_markup=owner_settings_panel())
        return

    if step == "owner_referral_reward":
        try:
            value = Decimal((message.text or "").strip().replace(",", "."))
            if not value.is_finite() or value < 0 or value > 100:
                raise ValueError
        except (InvalidOperation, TypeError, ValueError):
            bot.send_message(message.chat.id, "<b>أرسل مبلغاً صحيحاً من 0 إلى 100 دولار.</b>")
            return
        set_setting("referral_reward", format(value, "f"))
        user_states.pop(message.chat.id, None)
        bot.send_message(message.chat.id, "<b>تم تحديث مكافأة الإحالة بنجاح.</b>", reply_markup=owner_settings_panel())
        return
    if step == "owner_mtproto_phone":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        phone = normalize_phone_input(message.text)
        if not phone:
            bot.send_message(
                message.chat.id,
                "<b>رقم الهاتف غير صالح.</b>\nأرسله بصيغة دولية مثل: <code>+9665xxxxxxxx</code>")
            return
        bot.send_message(message.chat.id, "<b>جارٍ إرسال كود Telegram...</b>")
        run_async(start_payment_account_login(message.chat.id, phone))
        return

    if step == "owner_mtproto_code":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        code = re.sub(r"\s+", "", message.text or "")
        if not re.fullmatch(r"\d{3,8}", code):
            bot.send_message(message.chat.id, "<b>أرسل كود Telegram كما وصلك.</b>")
            return
        run_async(sign_in_payment_code(message.chat.id, code))
        return

    if step == "owner_mtproto_2fa":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        password = message.text or ""
        if not password:
            bot.send_message(message.chat.id, "<b>أرسل كلمة مرور التحقق بخطوتين.</b>")
            return
        run_async(sign_in_payment_2fa(message.chat.id, password))
        return

    if step == "owner_stars_rate":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        try:
            rate = Decimal((message.text or "").strip().replace(",", "."))
            if not rate.is_finite() or rate <= 0 or rate > 100:
                raise ValueError
        except (InvalidOperation, TypeError, ValueError):
            bot.send_message(
                message.chat.id,
                "<b>أرسل سعراً صحيحاً أكبر من صفر وأقل من 100.</b>\n"
                "مثال: <code>0.013</code>")
            return
        set_setting("stars_usd_rate", format(rate, "f"))
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>تم تحديث سعر النجمة <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\n"
            f"السعر الجديد: <code>{format(rate.normalize(), 'f')}$</code>\n"
            "سيُستخدم في طلبات Telegram Stars وقيم Gift NFT الجديدة.",
            reply_markup=owner_mtproto_panel())
        return

    if step == "ton_usd_amount":
        try:
            requested_usd = float((message.text or "").strip().replace(",", "."))
            if not math.isfinite(requested_usd) or requested_usd <= 0:
                raise ValueError
        except (TypeError, ValueError):
            bot.send_message(message.chat.id, "<b>أرسل قيمة صحيحة أكبر من صفر بالدولار.</b>")
            return

        try:
            ton_price = get_ton_usd_rate(force=True)
        except Exception as exc:
            print(f"تعذر جلب سعر TON/USD: {exc}")
            bot.send_message(
                message.chat.id,
                "<b>تعذر جلب سعر TON/USD حالياً.</b>\n"
                "حاول مرة أخرى بعد قليل.",
                reply_markup=types.InlineKeyboardMarkup().row(
                    types.InlineKeyboardButton("إلغاء والرجوع", callback_data="back_main")))
            return

        expected_ton = math.ceil((requested_usd / ton_price) * 1_000_000_000) / 1_000_000_000
        comment = generate_ton_payment_comment()
        try:
            db_exec(
                "INSERT INTO ton_deposits "
                "(user_id, comment, requested_usd, expected_ton, quote_price, status) "
                "VALUES (?, ?, ?, ?, ?, 'pending')",
                (message.from_user.id, comment, requested_usd, expected_ton, ton_price))
        except sqlite3.IntegrityError:
            bot.send_message(message.chat.id, "<b>تعذر إنشاء الفاتورة، أعد المحاولة.</b>")
            return

        deposit = db_exec(
            "SELECT id FROM ton_deposits WHERE comment = ?", (comment,), "one")
        deposit_id = deposit[0] if deposit else None
        user_states.pop(message.chat.id, None)
        markup = types.InlineKeyboardMarkup(row_width=1)
        if deposit_id:
            markup.row(types.InlineKeyboardButton(
                "إلغاء الفاتورة", callback_data=f"ton_cancel_{deposit_id}", style="danger"))
        markup.row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="primary"))
        bot.send_message(
            message.chat.id,
            "<b>فاتورة TON جاهزة للدفع</b>\n\n"
            f"المبلغ المطلوب: <code>{format_user_money(message.from_user.id, requested_usd)}</code>\n"
            f"السعر العالمي الحالي: <code>{ton_price:.4f}$</code> لكل TON\n"
            "<b>المبلغ الجاهز للنسخ والإرسال:</b>\n"
            f"<code>{expected_ton:.9f}</code>\n"
            "اضغط مطولاً على الرقم لنسخه كما هو، ولا تقرّبه أو تغيّره.\n\n"
            f"<b>محفظة الاستلام:</b>\n<code>{get_ton_receive_address()}</code>\n\n"
            f"<b>التعليق الإلزامي:</b>\n<code>{comment}</code>\n\n"
            "أرسل المبلغ إلى المحفظة مع كتابة التعليق كما هو تماماً. "
            "سيتم الفحص تلقائياً وإضافة القيمة بالدولار بعد تأكيد التحويل.\n"
            f"<i>صلاحية الفاتورة: {TON_DEPOSIT_EXPIRY_MINUTES} دقيقة.</i>",
            reply_markup=markup)
        return

    if step == "owner_proof_channel":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return

        destination = message.text.strip()
        destination = re.sub(r"^(?:https?://)?t\.me/", "@", destination, flags=re.IGNORECASE)
        if re.fullmatch(r"-?\d+", destination):
            normalized_destination = destination
        elif re.fullmatch(r"@[A-Za-z0-9_]{5,32}", destination):
            normalized_destination = destination
        else:
            bot.send_message(
                message.chat.id,
                "<b>معرف غير صالح.</b>\n\n"
                "أرسل @username أو Chat ID رقمي مثل:\n"
                "<code></code>\n"
                "<code>-1001234567890</code>",
                reply_markup=types.InlineKeyboardMarkup().row(
                    types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back")))
            return

        try:
            bot.get_chat(normalized_destination)
        except Exception:
            bot.send_message(
                message.chat.id,
                "<b>تعذر الوصول إلى هذه الوجهة.</b>\n\n"
                "تأكد من صحة المعرف وأن البوت مضاف إلى القناة أو الجروب، "
                "ثم أرسل المعرف مرة أخرى.",
                reply_markup=types.InlineKeyboardMarkup().row(
                    types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_back")))
            return

        set_setting("proof_chat", normalized_destination)
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>تم تغيير قناة الإثباتات بنجاح.</b>\n\n"
            f"الوجهة الجديدة: <code>{html_escape(normalized_destination)}</code>",
            reply_markup=owner_panel())
        return

    if step == "owner_search":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        query = message.text.strip().lstrip("@")
        if not query:
            bot.send_message(message.chat.id, "<b>أرسل كلمة بحث أو أيدي مستخدم صالح.</b>")
            return
        pattern = f"%{query}%"
        rows = db_exec(
            "SELECT user_id, first_name, username, balance, is_banned "
            "FROM users WHERE CAST(user_id AS TEXT) LIKE ? OR first_name LIKE ? OR username LIKE ? "
            "ORDER BY created_at DESC LIMIT 30",
            (pattern, pattern, pattern), "all")
        markup = types.InlineKeyboardMarkup(row_width=1)
        for row in rows:
            status = "محظور" if row[4] else "نشط"
            username = f" @{row[2]}" if row[2] and row[2] != "لا يوجد" else ""
            markup.row(types.InlineKeyboardButton(
                f"{row[1] or 'غير معروف'}{username} - {status} - {format_money(float(row[3] or 0))}$",
                callback_data=f"owner_user_{row[0]}"))
        markup.row(owner_back_button())
        user_states.pop(message.chat.id, None)
        if rows:
            bot.send_message(
                message.chat.id,
                f"<b>نتائج البحث عن:</b> <code>{query}</code>\n"
                f"<i>تم العثور على {len(rows)} نتيجة</i>",
                reply_markup=markup)
        else:
            bot.send_message(
                message.chat.id,
                f"<b>لا توجد نتائج مطابقة لـ:</b> <code>{query}</code>",
                reply_markup=markup)
        return

    if step == "add_number_phone":
        phone = normalize_phone_input(message.text)
        if not phone:
            bot.send_message(message.chat.id, "<b>أرسل رقمًا دوليًا مع مفتاح الدولة، مثل +201001234567.</b>")
            return
        state["phone"] = phone
        countries = detect_country(phone)
        if countries is None:
            bot.send_message(
                message.chat.id,
                f"<b>لم يتم التعرف على الدولة من الرمز</b>\n\n<b>الرقم: {phone}</b>\n"
                "<b>أرسل اسم الدولة يدوياً:</b>",
                reply_markup=types.InlineKeyboardMarkup().row(
                    types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel")))
            state["step"] = "add_number_country_manual"
            user_states[message.chat.id] = state
            return
        if len(countries) == 1:
            country_name, emoji_id = countries[0]
            state["country"] = country_name
            state["country_emoji"] = emoji_id
            state["step"] = "add_number_platform"
            user_states[message.chat.id] = state
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.row(
                types.InlineKeyboardButton("تيليجرام", callback_data="owner_addnum_platform_telegram"),
                types.InlineKeyboardButton("واتساب", callback_data="owner_addnum_platform_whatsapp"))
            markup.row(types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel"))
            bot.send_message(message.chat.id,
                f"<b>تم اكتشاف الدولة تلقائياً</b>\n\nالرقم: <code>{phone}</code>\n"
                f"الدولة: {country_name}\n\n<b>اختر المنصة:</b>", reply_markup=markup)
        else:
            state["step"] = "add_number_country_choice"
            user_states[message.chat.id] = state
            markup = types.InlineKeyboardMarkup(row_width=2)
            for name, eid in countries:
                btn = types.InlineKeyboardButton(
                    name, callback_data=f"select_country_{name}_{eid or 'none'}", style="primary")
                markup.row(btn)
            markup.row(types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel"))
            bot.send_message(message.chat.id,
                f"<b>رمز الدولة {phone[:4]} مشترك بين عدة دول</b>\n\nالرقم: <code>{phone}</code>\n\n"
                "<b>اختر الدولة الصحيحة:</b>", reply_markup=markup)
        return

    if step == "add_number_country_manual":
        country = message.text.strip()
        state["country"] = country
        state["country_emoji"] = None
        state["step"] = "add_number_platform"
        user_states[message.chat.id] = state
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.row(
            types.InlineKeyboardButton("تيليجرام", callback_data="owner_addnum_platform_telegram"),
            types.InlineKeyboardButton("واتساب", callback_data="owner_addnum_platform_whatsapp"))
        markup.row(types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel"))
        bot.send_message(
            message.chat.id, f"<b>الدولة: {country}</b>\n<b>اختر المنصة:</b>",
            reply_markup=markup)
        return

    if step == "owner_add_category_name":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        category_name = (message.text or "").strip()
        platform = state.get("category_platform")
        if not category_name or len(category_name) > 64:
            bot.send_message(
                message.chat.id,
                "<b>اسم القسم غير صالح.</b>\nأرسل اسماً من 1 إلى 64 حرفاً.")
            return
        if platform not in ("telegram", "whatsapp"):
            user_states.pop(message.chat.id, None)
            bot.send_message(message.chat.id, "<b>تعذر تحديد المنصة. أعد المحاولة من لوحة المالك.</b>",
                             reply_markup=owner_panel())
            return
        duplicate = db_exec(
            "SELECT id FROM number_categories WHERE platform = ? AND name = ?",
            (platform, category_name), "one")
        if duplicate:
            bot.send_message(
                message.chat.id,
                "<b>هذا الاسم موجود بالفعل في نفس المنصة.</b>\nأرسل اسماً مختلفاً.")
            return
        state["category_name"] = category_name
        state["step"] = "owner_add_category_emoji"
        user_states[message.chat.id] = state
        bot.send_message(
            message.chat.id,
            f"<b>اسم القسم:</b> {html_escape(category_name)}\n\n"
            "<b>أرسل معرف الإيموجي المميز أو أرسل الإيموجي المميز نفسه.</b>\n"
            "لإنشاء القسم بدون إيموجي أرسل: <code>بدون</code>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_categories")))
        return

    if step == "owner_add_category_emoji":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        raw_emoji = (message.text or "").strip()
        emoji_id = parse_category_emoji(raw_emoji)
        if emoji_id is None:
            emoji_id = parse_custom_emoji_from_message(message)
        if emoji_id is None:
            bot.send_message(
                message.chat.id,
                "<b>الإيموجي غير صالح.</b>\n"
                "أرسل معرفاً رقمياً من 8 إلى 25 رقماً، أو أرسل الإيموجي المميز نفسه، "
                "أو أرسل <code>بدون</code>.")
            return
        platform = state.get("category_platform")
        category_name = state.get("category_name", "")
        next_order = db_exec(
            "SELECT COALESCE(MAX(sort_order), 0) + 1 FROM number_categories "
            "WHERE platform = ?", (platform,), "one")
        try:
            db_exec(
                "INSERT INTO number_categories "
                "(platform, name, emoji_id, is_visible, sort_order, button_full_row) VALUES (?, ?, ?, 1, ?, 0)",
                (platform, category_name, emoji_id, int(next_order[0] if next_order else 1)))
        except sqlite3.IntegrityError:
            bot.send_message(
                message.chat.id,
                "<b>تعذر إنشاء القسم لأن الاسم موجود بالفعل.</b>\nأرسل اسماً مختلفاً.",
                reply_markup=owner_panel())
            user_states.pop(message.chat.id, None)
            return
        user_states.pop(message.chat.id, None)
        platform_label = "تيليجرام" if platform == "telegram" else "واتساب"
        bot.send_message(
            message.chat.id,
            f"<b>تمت إضافة القسم بنجاح <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\n"
            f"المنصة: <b>{platform_label}</b>\n"
            f"الاسم: <b>{html_escape(category_name)}</b>\n"
            f"الإيموجي: <code>{html_escape(emoji_id or 'بدون')}</code>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton(
                    f"إدارة أقسام {platform_label}",
                    callback_data=f"owner_categories_{platform}")))
        return

    if step == "owner_category_rename":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        category_id = state.get("category_id")
        category = get_category(category_id)
        new_name = (message.text or "").strip()
        if not category:
            user_states.pop(message.chat.id, None)
            bot.send_message(message.chat.id, "<b>القسم غير موجود.</b>", reply_markup=owner_panel())
            return
        if not new_name or len(new_name) > 64:
            bot.send_message(message.chat.id, "<b>اسم القسم غير صالح.</b>\nأرسل اسماً من 1 إلى 64 حرفاً.")
            return
        duplicate = db_exec(
            "SELECT id FROM number_categories WHERE platform = ? AND name = ? AND id != ?",
            (category[1], new_name, category_id), "one")
        if duplicate:
            bot.send_message(
                message.chat.id,
                "<b>هذا الاسم موجود بالفعل في نفس المنصة.</b>\nأرسل اسماً مختلفاً.")
            return
        db_exec("UPDATE number_categories SET name = ? WHERE id = ?", (new_name, category_id))
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>تم تغيير اسم القسم بنجاح <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\nالاسم الجديد: "
            f"<b>{html_escape(new_name)}</b>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton(
                    "العودة إلى إدارة القسم",
                    callback_data=f"owner_category_{category_id}")))
        return

    if step == "owner_category_emoji":
        if not is_admin(message.from_user.id):
            user_states.pop(message.chat.id, None)
            return
        category_id = state.get("category_id")
        category = get_category(category_id)
        if not category:
            user_states.pop(message.chat.id, None)
            bot.send_message(message.chat.id, "<b>القسم غير موجود.</b>", reply_markup=owner_panel())
            return
        raw_emoji = (message.text or "").strip()
        emoji_id = parse_category_emoji(raw_emoji)
        if emoji_id is None:
            emoji_id = parse_custom_emoji_from_message(message)
        if emoji_id is None:
            bot.send_message(
                message.chat.id,
                "<b>الإيموجي غير صالح.</b>\n"
                "أرسل معرفاً رقمياً من 8 إلى 25 رقماً، أو أرسل الإيموجي المميز نفسه، "
                "أو أرسل <code>بدون</code>.")
            return
        db_exec("UPDATE number_categories SET emoji_id = ? WHERE id = ?", (emoji_id, category_id))
        user_states.pop(message.chat.id, None)
        bot.send_message(
            message.chat.id,
            f"<b>تم تغيير إيموجي القسم بنجاح <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>\n\n"
            f"الإيموجي: <code>{html_escape(emoji_id or 'بدون')}</code>",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton(
                    "العودة إلى إدارة القسم",
                    callback_data=f"owner_category_{category_id}")))
        return

    if step == "add_number_price":
        try:
            price = float(message.text.strip())
            if price <= 0:
                raise ValueError
        except:
            bot.send_message(message.chat.id, "<b>أرسل سعراً صحيحاً أكبر من صفر.</b>")
            return
        state["price"] = price
        state["step"] = "add_number_details"
        user_states[message.chat.id] = state
        bot.send_message(
            message.chat.id,
            "<b>أرسل تفاصيل الرقم الآن:</b>\n\n"
            "يمكنك تنسيق النص مباشرة من تيليجرام مثل العريض والمائل والتسطير، وسيتم الحفاظ على التنسيق عند العرض.\n"
            "لدعم إيموجي مميز اكتب المعرف بهذا الشكل: <code>[معرف_الإيموجي]</code>\n"
            "إذا لم توجد تفاصيل أرسل: لا توجد تفاصيل",
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel")))
        return

    if step == "add_number_details":
        state["platform"] = str(state.get("platform", "")).strip().lower()
        state["details"] = telegram_rich_text_to_html(
            message.text or "", getattr(message, "entities", None))
        if not state["details"].strip():
            state["details"] = "<i>لا توجد تفاصيل إضافية لهذا الرقم.</i>"
        user_states[message.chat.id] = state
        bot.send_message(
            message.chat.id,
            f"<b>ملخص الرقم</b>\n\n"
            f"الرقم: <code>{html_escape(state['phone'])}</code>\n"
            f"الدولة: {html_escape(str(state.get('country', 'غير معروف')))}\n"
            f"المنصة: {html_escape(str(state['platform']))}\n"
            f"القسم: {html_escape(str(state.get('category_name', 'غير محدد')))}\n"
            f"السعر: <code>{format_money(state['price'])}$</code>\n\n"
            f"<b>التفاصيل التي ستظهر للمستخدم:</b>\n{state['details']}\n\n"
            + ("<b>لن يتم طلب أي كود؛ تسليم واتساب يتم يدوياً عبر حساب الدعم .</b>"
               if state['platform'] == 'whatsapp' else "<b>سيتم الآن تسجيل الدخول للرقم على تيليجرام.</b>"),
            reply_markup=types.InlineKeyboardMarkup().row(
                types.InlineKeyboardButton("إلغاء والرجوع", callback_data="owner_add_cancel")))
        if str(state.get("platform", "")).strip().lower() == "whatsapp":
            if listed_number_duplicate(state.get("phone"), "whatsapp"):
                user_states.pop(message.chat.id, None)
                bot.send_message(
                    message.chat.id,
                    "<b>هذا الرقم معروض للبيع بالفعل ولا يمكن إضافته مرة أخرى.</b>",
                    reply_markup=owner_panel())
                return
            db_exec(
                "INSERT INTO numbers "
                "(country_code, phone, platform, price, session_file, password, details, status, category_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'available', ?)",
                (state.get("country"), state["phone"], state["platform"], state["price"],
                 None, None, state["details"], state.get("category_id")))
            user_states.pop(message.chat.id, None)
            bot.send_message(message.chat.id, "<b>تمت إضافة رقم واتساب إلى المخزون بنجاح <tg-emoji emoji-id='5805233236435015267'></tg-emoji></b>", reply_markup=owner_panel())
        elif str(state.get("platform", "")).strip().lower() == "telegram":
            run_async(start_telegram_session(message.chat.id, state["phone"]))
        else:
            user_states.pop(message.chat.id, None)
            bot.send_message(message.chat.id, "<b>تعذر تحديد منصة الرقم، تمت إعادة العملية.</b>", reply_markup=owner_panel())
        return

    if step == "add_number_code":
        run_async(sign_in_code(message.chat.id, message.text.strip())); return
    if step == "add_number_2fa":
        state["password"] = message.text.strip(); user_states[message.chat.id] = state
        run_async(sign_in_2fa(message.chat.id, state["password"])); return

    if step == "owner_addbal":
        try: amount = float(message.text.strip())
        except: bot.send_message(message.chat.id, "<b>رقم خطأ</b>"); return
        update_balance(state["target"], amount)
        bot.send_message(message.chat.id, f"<b>تم إضافة {amount}$ للمستخدم {state['target']}</b>")
        user_states.pop(message.chat.id, None); return

    if step == "owner_subbal":
        try: amount = float(message.text.strip())
        except: bot.send_message(message.chat.id, "<b>رقم خطأ</b>"); return
        update_balance(state["target"], -amount)
        bot.send_message(message.chat.id, f"<b>تم خصم {amount}$ من المستخدم {state['target']}</b>")
        user_states.pop(message.chat.id, None); return

    if step == "owner_msg":
        try:
            bot.send_message(state["target"], message.text)
            bot.send_message(message.chat.id, "<b>تم إرسال الرسالة.</b>")
        except Exception as e:
            bot.send_message(message.chat.id, f"<b>فشل الإرسال: {e}</b>")
        user_states.pop(message.chat.id, None); return

    if step == "awaiting_target":
        target_text = message.text.strip().replace("@", "")
        target_user = None
        try: target_user = get_user(int(target_text))
        except: target_user = get_user_by_username(target_text)
        if not target_user or target_user[1] == "غير معروف":
            try:
                target_id = int(target_text) if target_text.isdigit() else None
                if target_id:
                    user_info = bot.get_chat(target_id)
                    get_user(user_info.id, user_info.first_name, user_info.username)
                    target_user = get_user(user_info.id)
            except: pass
        if not target_user:
            bot.send_message(message.chat.id, "<b>لم يتم العثور على المستخدم. تأكد من اليوزر أو الأيدي ثم حاول مرة أخرى.</b>"); return
        if target_user[0] == message.from_user.id:
            bot.send_message(message.chat.id, "<b>لا يمكنك التحويل لنفسك.</b>"); return
        state["target_user"] = {"id": target_user[0], "first_name": target_user[1] or "غير معروف", "username": target_user[2] or "لا يوجد"}
        state["step"] = "awaiting_amount"; user_states[message.chat.id] = state
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger"))
        target_link = f'<a href="tg://user?id={target_user[0]}">{target_user[1] or "غير معروف"}</a>'
        bot.send_message(message.chat.id,
            f"<b>تـم إيـجاد المسـتخـدم</b>\n\n<b>إسـم المسـتخـدم  :  {target_link}</b>\n"
            f"<b>اليـوزر  :  {target_user[2] or 'لا يوجد'}</b>\n<b>الأيـدي  :  {target_user[0]}</b>\n\n"
            f"<b>عمـوله التحـويل هـي {get_transfer_commission():.2f} $ سيتم خصمـها من المبـلغ تلقـائياً</b>\n"
            f"<b>الآن قـم بارسـال المبـلغ الـذي تـود تحـويلـه له  :</b>", reply_markup=markup); return

    if step == "awaiting_amount":
        try:
            amount = float(message.text.strip())
            if amount <= 0: bot.send_message(message.chat.id, "<b>الرجاء إرسال رقم موجب.</b>"); return
        except:
            bot.send_message(message.chat.id, "<b>الرجاء إرسال رقم صحيح.</b>"); return
        target = state.get("target_user", {})
        sender_id = message.from_user.id; receiver_id = target.get("id")
        commission = get_transfer_commission(); final_amount = amount - commission
        if final_amount <= 0:
            bot.send_message(message.chat.id, f"<b>المبلغ المرسل صغير جداً. يجب أن يكون أكبر من {commission} $ لتغطية العمولة.</b>"); return
        settled, reason = settle_balance_transfer(sender_id, receiver_id, amount, commission)
        if not settled:
            if reason == "insufficient":
                current_balance = get_balance(sender_id)
                bot.send_message(message.chat.id, f"<b>رصيدك غير كافٍ.</b>\n\n<b>رصيدك الحالي: {current_balance} $</b>\n<b>المطلوب: {amount} $</b>")
            else:
                bot.send_message(message.chat.id, "<b>تعذر تنفيذ التحويل. تحقق من المستخدم وحاول مرة أخرى.</b>")
            return
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.row(types.InlineKeyboardButton("رجـوع", callback_data="back_main", style="danger"))
        bot.send_message(message.chat.id,
            f"<b>تـم تـحـويل الـرصـيد بنـجـاح</b>\n\n<b>المسـتخـدم  :  {target.get('first_name', 'غير معروف')}</b>\n"
            f"<b>المبلـغ  :  {amount} $</b>\n<b>العمـولـة  :  {commission} $</b>\n"
            f"<b>المبلـغ بعـد العمـولـة  :  {final_amount} $</b>", reply_markup=markup)
        user_states.pop(message.chat.id, None); return

async def complete_imported_session_listing_direct(message, session_id, category_id, price):
    """نسخة مباشرة من دالة العرض للبيع تستخدم message بدلاً من call"""
    row = db_exec("SELECT phone, country, session_file, account_name FROM imported_sessions WHERE id = ?", (session_id,), "one")
    if not row:
        bot.send_message(message.chat.id, "<b>الجلسة غير موجودة.</b>")
        return
    phone, country, session_file, account_name = row
    if listed_number_duplicate(phone, "telegram"):
        bot.send_message(message.chat.id, "<b>هذا الرقم معروض للبيع بالفعل ولا يمكن تكراره.</b>")
        return
    await stop_imported_session_monitor(session_id)
    repair_telethon_session_file(session_file)
    client = TelegramClient(session_file, API_ID, API_HASH, loop=_telethon_loop)
    try:
        await ensure_telethon_connected(client)
        if not await client.is_user_authorized():
            bot.send_message(message.chat.id, "<b>الجلسة غير مصادق عليها.</b>")
            await safe_telethon_disconnect(client)
            return
        from telethon.tl.functions.account import GetAuthorizationsRequest
        auths = await client(GetAuthorizationsRequest())
        if len(auths.authorizations) > 1:
            bot.send_message(message.chat.id, f"<b>لا يمكن العرض:</b> يجب جلسة واحدة فقط، الموجود {len(auths.authorizations)}.")
            await safe_telethon_disconnect(client)
            return
        db_exec("INSERT INTO numbers (country_code, phone, platform, price, session_file, password, details, status, category_id, seller_id) VALUES (?, ?, 'telegram', ?, ?, ?, ?, 'available', ?, ?)", (country or "غير معروف", phone, price, session_file, "", f"جلسة مستوردة - {account_name or 'غير معروف'}", category_id, message.from_user.id))
        number_row = db_exec("SELECT id FROM numbers WHERE phone = ? AND seller_id = ? AND status = 'available' ORDER BY id DESC LIMIT 1", (phone, message.from_user.id), "one")
        if number_row:
            db_exec("UPDATE imported_sessions SET status = 'listed', listed_number_id = ? WHERE id = ?", (number_row[0], session_id))
            start_listed_number_monitor(number_row[0], session_file, phone, client)
        else:
            await safe_telethon_disconnect(client)
        bot.send_message(message.chat.id, f"<b>تم عرض الجلسة #{session_id} للبيع بنجاح</b>\n\nالرقم: <code>{html_escape(str(phone or 'غير معروف'))}</code>\nالسعر: <code>{format_money(price)}$</code>", reply_markup=types.InlineKeyboardMarkup().row(owner_back_button("owner_sessions_list")))
    except Exception as exc:
        print(f"فشل عرض الجلسة: {exc}")
        try:
            await safe_telethon_disconnect(client)
        except Exception:
            pass
        bot.send_message(message.chat.id, "<b>فشل عرض الجلسة.</b>")

"""Arabic owner dashboard for the Telegram numbers bot.

The dashboard intentionally reads and writes the bot's existing SQLite schema directly,
so stock, categories, users and settings remain shared with the bot in real time.
"""

import hmac
import asyncio
import os
import re
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import Flask, abort, flash, g, jsonify, redirect, render_template, render_template_string, request, session, url_for, send_file
try:
    from telethon import TelegramClient
    from telethon.errors import (PhoneCodeExpiredError, PhoneCodeInvalidError,
                                 PhoneNumberInvalidError, SessionPasswordNeededError)
except ImportError:  # The basic web dashboard remains testable without Telegram extras installed.
    TelegramClient = None
    class PhoneCodeExpiredError(Exception): pass
    class PhoneCodeInvalidError(Exception): pass
    class PhoneNumberInvalidError(Exception): pass
    class SessionPasswordNeededError(Exception): pass

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DB_PATH = Path(os.getenv("BOT_DB_PATH", BASE_DIR / "bot_database.db")).expanduser().resolve()
OWNER_USERNAME = os.getenv("DASHBOARD_USERNAME", "").strip()
if not OWNER_USERNAME:
    raise RuntimeError("DASHBOARD_USERNAME مطلوب")
OWNER_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "").strip()
if len(OWNER_PASSWORD) < 20:
    raise RuntimeError("DASHBOARD_PASSWORD يجب ألا يقل عن 20 حرفاً")
SECRET_KEY = os.getenv("DASHBOARD_SECRET_KEY", "").strip()
if len(SECRET_KEY) < 40:
    raise RuntimeError("DASHBOARD_SECRET_KEY يجب ألا يقل عن 40 حرفاً")
PER_PAGE = 25

app = Flask(__name__)
app.config["SESSION_COOKIE_NAME"] = "primary_session"
app.config["SESSION_COOKIE_PATH"] = "/primary"
app.wsgi_app = _DashboardProxyFix(
    app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1
)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "1") == "1",
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)
_login_attempts: dict[str, list[float]] = {}
_blocked_path_parts = (".env", ".git", ".db", ".sqlite", ".py", ".session", "__pycache__", "backups")

@app.after_request
def apply_security_headers(response):
    """ترويسات أمان موحدة لكل صفحات لوحة Flask وواجهاتها العامة."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' https://flagcdn.com data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src https://www.youtube.com https://www.youtube-nocookie.com; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    if request.path.startswith("/miniapp/balance"):
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    if request.path.startswith("/miniapp/balance"):
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline' https://telegram.org https://unpkg.com; connect-src 'self' https: wss:; frame-src https://*.telegram.org https://*.tonkeeper.com https://*.tonhub.com https://*.ton.org; base-uri 'self'; form-action 'self'; frame-ancestors https://web.telegram.org https://*.telegram.org"
        response.headers.pop("X-Frame-Options", None)
        response.headers.pop("Cross-Origin-Opener-Policy", None)
        response.headers["Cross-Origin-Resource-Policy"] = "cross-origin"
    if request.path == "/login" or request.path.startswith(("/adhgg", "/settings", "/users", "/sessions", "/inventory", "/reports", "/calculator/rates", "/seller/")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

@app.before_request
def reject_sensitive_file_paths():
    """لا تسمح Flask بطلبات تبدو كأنها محاولة قراءة ملفات داخلية."""
    path = request.path.lower()
    if any(part in path for part in _blocked_path_parts):
        abort(404)

COUNTRY_PREFIXES = {
    "+1": "أمريكا / كندا", "+20": "مصر", "+27": "جنوب أفريقيا", "+30": "اليونان",
    "+31": "هولندا", "+32": "بلجيكا", "+33": "فرنسا", "+34": "إسبانيا",
    "+39": "إيطاليا", "+44": "بريطانيا", "+46": "السويد", "+49": "ألمانيا",
    "+52": "المكسيك", "+55": "البرازيل", "+60": "ماليزيا", "+61": "أستراليا",
    "+62": "إندونيسيا", "+63": "الفلبين", "+65": "سنغافورة", "+66": "تايلاند",
    "+81": "اليابان", "+82": "كوريا الجنوبية", "+86": "الصين", "+90": "تركيا",
    "+91": "الهند", "+92": "باكستان", "+93": "أفغانستان", "+94": "سريلانكا",
    "+98": "إيران", "+212": "المغرب", "+213": "الجزائر", "+216": "تونس",
    "+218": "ليبيا", "+220": "غامبيا", "+221": "السنغال", "+234": "نيجيريا",
    "+249": "السودان", "+251": "إثيوبيا", "+254": "كينيا", "+255": "تنزانيا",
    "+260": "زامبيا", "+351": "البرتغال", "+352": "لوكسمبورغ", "+353": "أيرلندا",
    "+354": "آيسلندا", "+380": "أوكرانيا", "+420": "التشيك", "+501": "بليز",
    "+502": "غواتيمالا", "+506": "كوستاريكا", "+591": "بوليفيا", "+880": "بنغلاديش",
    "+960": "المالديف", "+961": "لبنان", "+962": "الأردن", "+964": "العراق",
    "+965": "الكويت", "+966": "السعودية", "+967": "اليمن", "+968": "عُمان",
    "+970": "فلسطين", "+971": "الإمارات", "+973": "البحرين", "+974": "قطر",
    "+975": "بوتان", "+976": "منغوليا", "+977": "نيبال", "+992": "طاجيكستان",
    "+993": "تركمانستان", "+994": "أذربيجان", "+995": "جورجيا", "+996": "قيرغيزستان",
    "+998": "أوزبكستان",
}
STATUS_LABELS = {
    "available": "متاح", "hidden": "مخفي", "sold": "مباع", "rented": "مؤجر", "reserved": "محجوز",
}
PLATFORM_LABELS = {"telegram": "تيليجرام", "whatsapp": "واتساب"}
ROLE_LABELS = {
    "users": "إدارة المستخدمين", "inventory": "إدارة المخزون", "reports": "التقارير",
    "sessions": "إدارة الجلسات", "full": "كل الصلاحيات",
}


def money(value: Any) -> str:
    try:
        amount = Decimal(str(value if value is not None else 0))
    except (InvalidOperation, TypeError, ValueError):
        amount = Decimal("0")
    return f"{amount:,.2f} $"


def country_for_phone(phone: str) -> str:
    for prefix in sorted(COUNTRY_PREFIXES, key=len, reverse=True):
        if phone.startswith(prefix):
            return COUNTRY_PREFIXES[prefix]
    return "غير محددة"


def normalize_phone(value: str) -> str:
    phone = normalize_phone_input(value)
    if not phone:
        raise ValueError("أدخل رقمًا دوليًا صالحًا مع مفتاح الدولة، مثل +201001234567.")
    return phone


@contextmanager
def db_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    with db_connection() as conn:
        return conn.execute(sql, params).fetchall()


def fetch_one(sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
    with db_connection() as conn:
        return conn.execute(sql, params).fetchone()


def run(sql: str, params: tuple[Any, ...] = ()) -> int:
    with db_connection() as conn:
        return conn.execute(sql, params).rowcount


def scalar(sql: str, params: tuple[Any, ...] = (), default: Any = 0) -> Any:
    row = fetch_one(sql, params)
    return row[0] if row and row[0] is not None else default


def ensure_schema() -> None:
    """Create a minimal compatible schema when opened before the bot's first run."""
    with db_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, first_name TEXT, username TEXT, balance REAL DEFAULT 0,
            is_banned INTEGER DEFAULT 0, captcha_verified INTEGER DEFAULT 0,
            seller_earnings REAL DEFAULT 0, seller_earnings_reserved REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS numbers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, country_code TEXT, phone TEXT, platform TEXT,
            price REAL, session_file TEXT, password TEXT, details TEXT DEFAULT '',
            status TEXT DEFAULT 'available', buyer_id INTEGER, category_id INTEGER, seller_id INTEGER,
            sold_at TIMESTAMP, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS number_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT NOT NULL, name TEXT NOT NULL,
            emoji_id TEXT DEFAULT '', is_visible INTEGER DEFAULT 1, sort_order INTEGER DEFAULT 0,
            button_full_row INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(platform, name)
        );
        CREATE TABLE IF NOT EXISTS transfers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, sender_id INTEGER, receiver_id INTEGER,
            amount REAL, commission REAL, status TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS referrals (
            id INTEGER PRIMARY KEY AUTOINCREMENT, referrer_id INTEGER, referred_id INTEGER UNIQUE,
            reward REAL DEFAULT 0.001, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS bot_settings_primary (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mandatory_channels_primary (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS bot_managers_primary (
            user_id INTEGER PRIMARY KEY, role TEXT NOT NULL DEFAULT 'full',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS dashboard_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT NOT NULL, action TEXT NOT NULL,
            entity_type TEXT NOT NULL, entity_id TEXT, details TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS payment_deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, method TEXT NOT NULL,
            requested_usd REAL DEFAULT 0, expected_stars REAL DEFAULT 0, status TEXT DEFAULT 'pending',
            received_stars REAL, credited_usd REAL, external_id TEXT, sender_id INTEGER,
            gift_title TEXT, gift_value_stars REAL, gift_reference TEXT, paid_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS ton_deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, comment TEXT,
            requested_usd REAL DEFAULT 0, expected_ton REAL DEFAULT 0, quote_price REAL DEFAULT 0,
            status TEXT DEFAULT 'pending', received_ton REAL, credited_usd REAL, tx_hash TEXT,
            tx_lt TEXT, sender_address TEXT, paid_at TIMESTAMP, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS vodafone_deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, amount_egp REAL DEFAULT 0,
            amount_usd REAL DEFAULT 0, status TEXT DEFAULT 'pending', proof_file_id TEXT,
            review_message_id INTEGER, sender_phone TEXT, reviewed_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS imported_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, session_name TEXT NOT NULL,
            session_file TEXT NOT NULL, json_file TEXT, phone TEXT, country TEXT, country_emoji TEXT,
            account_name TEXT, account_username TEXT, account_id INTEGER, platform TEXT DEFAULT 'telegram',
            is_authorized INTEGER DEFAULT 0, monitor_active INTEGER DEFAULT 0, listed_number_id INTEGER,
            source_path TEXT, status TEXT DEFAULT 'active', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)
        if conn.execute("SELECT COUNT(*) FROM number_categories").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO number_categories(platform,name,sort_order) VALUES (?,?,?)",
                [("telegram", "عادي", 1), ("telegram", "مميز", 2), ("whatsapp", "شراء رقم", 1), ("whatsapp", "تأجير رقم", 2)],
            )


def audit(action: str, entity_type: str, entity_id: str | int | None = None, details: str = "") -> None:
    actor = str(session.get("dashboard_user", "system"))
    run(
        "INSERT INTO dashboard_audit_log(actor, action, entity_type, entity_id, details) VALUES (?,?,?,?,?)",
        (actor, action, entity_type, str(entity_id or ""), details[:1200]),
    )


def set_setting(key: str, value: str) -> None:
    run(
        "INSERT INTO bot_settings_primary(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )


def get_setting(key: str, default: str = "") -> str:
    row = fetch_one("SELECT value FROM bot_settings_primary WHERE key=?", (key,))
    return str(row["value"]) if row else default


COUNTRY_FLAG_ISO = {
    "مصر":"eg", "السعودية":"sa", "الإمارات":"ae", "الكويت":"kw", "قطر":"qa",
    "البحرين":"bh", "عمان":"om", "اليمن":"ye", "الأردن":"jo", "العراق":"iq",
    "فلسطين":"ps", "لبنان":"lb", "سوريا":"sy", "المغرب":"ma", "الجزائر":"dz",
    "تونس":"tn", "ليبيا":"ly", "السودان":"sd", "الصومال":"so", "نيجيريا":"ng",
    "غانا":"gh", "كينيا":"ke", "جنوب أفريقيا":"za", "أوغندا":"ug", "تنزانيا":"tz",
    "أمريكا":"us", "كندا":"ca", "المكسيك":"mx", "البرازيل":"br", "الأرجنتين":"ar",
    "تشيلي":"cl", "كولومبيا":"co", "فنزويلا":"ve", "بنما":"pa", "أوروغواي":"uy",
    "بريطانيا":"gb", "ألمانيا":"de", "فرنسا":"fr", "إيطاليا":"it", "إسبانيا":"es",
    "البرتغال":"pt", "هولندا":"nl", "بلجيكا":"be", "سويسرا":"ch", "النمسا":"at",
    "النرويج":"no", "السويد":"se", "فنلندا":"fi", "الدنمارك":"dk", "بولندا":"pl",
    "روسيا":"ru", "أوكرانيا":"ua", "تركيا":"tr", "اليونان":"gr", "رومانيا":"ro",
    "التشيك":"cz", "المجر":"hu", "صربيا":"rs", "كرواتيا":"hr", "بلغاريا":"bg",
    "الهند":"in", "باكستان":"pk", "بنغلاديش":"bd", "الصين":"cn", "اليابان":"jp",
    "كوريا الجنوبية":"kr", "إندونيسيا":"id", "ماليزيا":"my", "سنغافورة":"sg", "الفلبين":"ph",
    "تايلاند":"th", "فيتنام":"vn", "أستراليا":"au", "نيوزيلندا":"nz", "إيران":"ir",
}

def country_flag_iso(name: str) -> str:
    return COUNTRY_FLAG_ISO.get(str(name or '').strip(), '')

def country_flag_emoji(name: str) -> str:
    return COUNTRY_FLAG_EMOJI.get(str(name or '').strip(), '🌐')

def country_price_rows() -> list[dict[str, Any]]:
    prices = get_country_sell_prices()
    rows = []
    for code, price in sorted(prices.items(), key=lambda item: item[0]):
        names = COUNTRY_CODES.get(code) or []
        rows.append({"code": code, "name": names[0][0] if names else code, "flag_iso": country_flag_iso(names[0][0] if names else code), "price": price, "count": scalar(
            "SELECT COUNT(*) FROM numbers WHERE status='available' AND phone LIKE ?", (code + "%",))})
    return rows


def save_country_sell_prices(prices: dict[str, Decimal]) -> None:
    set_setting("country_sell_prices", json.dumps(
        {code: format(price, "f") for code, price in sorted(prices.items())},
        ensure_ascii=False, separators=(",", ":")))


def csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def validate_csrf() -> None:
    expected = session.get("csrf_token", "")
    received = request.form.get("csrf_token", "")
    if not expected or not hmac.compare_digest(expected, received):
        abort(400, "رمز الحماية غير صالح. حدّث الصفحة ثم أعد المحاولة.")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("dashboard_user"):
            return redirect(url_for("login", next=request.full_path))
        return view(*args, **kwargs)
    return wrapped


@app.before_request
def prepare_request() -> None:
    ensure_schema()
    g.csrf_token = csrf_token()


@app.context_processor
def template_utilities():
    return {
        "csrf_token": csrf_token(), "money": money, "status_labels": STATUS_LABELS,
        "platform_labels": PLATFORM_LABELS, "role_labels": ROLE_LABELS,
        "now": datetime.now(timezone.utc),
    }


@app.template_filter("money")
def money_filter(value: Any) -> str:
    return money(value)


@app.template_filter("status")
def status_filter(value: str) -> str:
    return STATUS_LABELS.get(value, value or "غير معروف")


@app.template_filter("platform")
def platform_filter(value: str) -> str:
    return PLATFORM_LABELS.get(value, value or "غير محدد")


def _balance_payment_button():
    base = str(PRICES_MINI_APP_URL or "").strip().rstrip("/")
    if base.startswith("https://"):
        return types.InlineKeyboardButton(
            "شراء رصيد", web_app=types.WebAppInfo(url=base + "/miniapp/balance"),
            style="primary", icon_custom_emoji_id=CUSTOM_EMOJI_BUY_BALANCE)
    return types.InlineKeyboardButton(
        "شراء رصيد", callback_data="buy_balance", style="primary",
        icon_custom_emoji_id=CUSTOM_EMOJI_BUY_BALANCE)


def _verified_balance_webapp_user(init_data):
    if not BOT_TOKEN or not init_data or len(init_data) > 8192:
        return None
    try:
        fields = dict(_how_urlparse.parse_qsl(init_data, keep_blank_values=True))
        received_hash = fields.pop("hash", "")
        if not re.fullmatch(r"[0-9a-f]{64}", received_hash):
            return None
        check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
        expected_hash = hmac.new(secret_key, check_string.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(received_hash, expected_hash):
            return None
        auth_date = int(fields.get("auth_date", "0"))
        if auth_date <= 0 or auth_date > int(time.time()) + 60 or int(time.time()) - auth_date > 3600:
            return None
        user = json.loads(fields.get("user", "{}"))
        user_id = int(user.get("id", 0))
        return (user_id, user) if user_id > 0 else None
    except (TypeError, ValueError, json.JSONDecodeError):
        return None


_BALANCE_MINIAPP_SHELL = r"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover"><meta name="theme-color" content="#eef7fb"><title>التحقق من Telegram | NUMS</title><script src="https://telegram.org/js/telegram-web-app.js"></script>
<style> *{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:20px;background:linear-gradient(145deg,#eaf5ff,#f5fafb 60%,#e9f8f3);font-family:system-ui,-apple-system,"Segoe UI",Tahoma,Arial,sans-serif;color:#172943}.card{width:min(100%,420px);background:#fff;border:1px solid #e7edf5;border-radius:22px;padding:28px 22px;text-align:center;box-shadow:0 18px 50px #203c6014}.logo{width:54px;height:54px;margin:0 auto 16px;border-radius:18px;display:grid;place-items:center;background:linear-gradient(145deg,#172943,#5269f5);color:#fff;font-weight:900;font-size:20px}h1{font-size:19px;margin:0 0 10px}p{font-size:13px;line-height:1.9;color:#71809a;margin:0}.spinner{width:22px;height:22px;margin:18px auto 0;border:3px solid #e7edf5;border-top-color:#5269f5;border-radius:50%;animation:spin .8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}</style></head>
<body><main class="card"><div class="logo">N</div><h1>التحقق من حساب Telegram</h1><p id="status">جارٍ التحقق من أن الصفحة مفتوحة من داخل بوت NUMS…</p><div class="spinner" id="spinner"></div></main>
<script>
const statusEl=document.getElementById('status'),spinner=document.getElementById('spinner'),tg=window.Telegram&&window.Telegram.WebApp;
if(!tg||!tg.initData){statusEl.textContent='هذه الصفحة لا تعمل خارج تطبيق Telegram. افتح زر «شراء رصيد» من البوت الرئيسي.';spinner.style.display='none';}
else{tg.ready();tg.expand();(async()=>{try{const res=await fetch({{ open_url|tojson }},{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({init_data:tg.initData})});const data=await res.json();if(!res.ok||!data.ok)throw new Error(data.error||'تعذر التحقق من حسابك. افتح الصفحة من البوت مرة أخرى.');document.open();document.write(data.html);document.close();}catch(e){statusEl.textContent=e.message||'تعذر التحقق من حساب Telegram.';spinner.style.display='none';}})();}
</script></body></html>"""


_BALANCE_MINIAPP_HTML = r"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover"><meta name="theme-color" content="#081b2a"><title>شحن رصيد NUMS</title><script src="https://telegram.org/js/telegram-web-app.js"></script><script src="https://unpkg.com/@tonconnect/ui@6.2.1/dist/tonconnect-ui.min.js" integrity="sha384-6xfuRIoLTGqjwjLnaxQ3sxo5Z2zKHcJdaVYzx2DVb3970lchGWg+spPkd0VBoVvr" crossorigin="anonymous"></script>
<style>
:root{--bg:#071724;--card:#102637;--card2:#132d40;--ink:#f3f8fb;--muted:#91a9b8;--line:#294253;--cyan:#53dbc4;--blue:#5f91ff;--yellow:#f5c95e;--red:#ff777d;--green:#68d5a9;--radius:20px}*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 90% -8%,#144552 0,transparent 34%),radial-gradient(ellipse at -5% 30%,#132d55 0,transparent 30%),var(--bg);color:var(--ink);font-family:system-ui,-apple-system,"Segoe UI",Tahoma,Arial,sans-serif;padding:calc(14px + env(safe-area-inset-top)) 15px calc(24px + env(safe-area-inset-bottom))}button,input{font:inherit}.wrap{max-width:620px;margin:auto}.nav{display:flex;align-items:center;justify-content:space-between;margin:2px 1px 17px}.brand{display:flex;align-items:center;gap:10px;font-size:14px;font-weight:900;letter-spacing:.2px}.mark{display:grid;place-items:center;width:39px;height:39px;border-radius:14px;background:linear-gradient(145deg,#53dbc4,#3b7ce0);color:#071724;font-size:19px;font-weight:1000;box-shadow:0 7px 24px #53dbc424}.secure{display:flex;align-items:center;gap:6px;border:1px solid #245244;border-radius:999px;padding:7px 10px;color:#8ee7c5;background:#102b2b;font-size:10px;font-weight:800}.secure i{width:7px;height:7px;border-radius:50%;background:var(--green)}.hero{position:relative;overflow:hidden;padding:22px 20px 20px;border:1px solid #25505a;border-radius:24px;background:linear-gradient(125deg,#133649,#102944 58%,#17284d);box-shadow:0 16px 42px #0003}.hero:after{content:"";position:absolute;left:-26px;bottom:-73px;width:190px;height:190px;border:1px solid #71ead326;border-radius:50%;box-shadow:0 0 0 22px #71ead30a,0 0 0 48px #71ead307}.eyebrow{display:inline-flex;align-items:center;gap:7px;color:#75e0ce;font-size:10px;font-weight:900;letter-spacing:.5px}.eyebrow:before{content:"";width:19px;height:2px;background:var(--cyan);border-radius:4px}.hero h1{position:relative;z-index:1;font-size:25px;line-height:1.45;margin:8px 0 5px;max-width:440px}.hero p{position:relative;z-index:1;color:#b0c5d1;font-size:12px;line-height:1.8;margin:0;max-width:410px}.identity{position:relative;z-index:1;display:inline-flex;align-items:center;gap:7px;margin-top:15px;padding:7px 10px;border:1px solid #ffffff16;border-radius:11px;background:#07172445;color:#c7d8df;font-size:10px}.identity b{color:#8ce8cb}.stepbar{display:flex;align-items:center;gap:9px;padding:18px 3px 11px;color:#d6e4eb;font-size:12px;font-weight:900}.stepnum{display:grid;place-items:center;width:24px;height:24px;border-radius:8px;background:#183b4b;color:#6de0cb;font-size:11px}.methods{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}.method{position:relative;min-height:108px;padding:13px 10px 11px;border:1px solid var(--line);border-radius:17px;background:linear-gradient(155deg,#102638,#0c2030);color:var(--ink);text-align:right;cursor:pointer;transition:transform .15s,border-color .15s,background .15s;overflow:hidden}.method:active{transform:scale(.98)}.method.active{border-color:#54cdb7;background:linear-gradient(155deg,#15394a,#103341);box-shadow:0 0 0 1px #54cdb72a,0 10px 27px #0002}.method.active:after{content:"✓";position:absolute;top:9px;left:9px;display:grid;place-items:center;width:17px;height:17px;border-radius:50%;background:var(--cyan);color:#08202a;font-size:10px;font-weight:1000}.micon{display:grid;place-items:center;width:35px;height:35px;margin-bottom:10px;border-radius:12px;background:#ffffff0b;font-size:19px}.method strong{display:block;font-size:11px}.method small{display:block;color:var(--muted);font-size:9px;line-height:1.5;margin-top:4px}.panel{margin-top:12px;padding:17px;border:1px solid var(--line);border-radius:var(--radius);background:linear-gradient(155deg,#102637,#0d2131);box-shadow:0 12px 30px #0002}.panelhead{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:14px}.panelhead h2{font-size:14px;margin:0}.tag{padding:5px 8px;border-radius:8px;color:#a7bcc8;background:#ffffff08;font-size:9px;font-weight:800}.field-label{display:flex;justify-content:space-between;align-items:center;gap:8px;margin:0 2px 7px;font-size:11px;font-weight:850}.unit{color:#829ba9;font-size:10px;font-weight:700}.inputbox{display:flex;align-items:center;min-height:52px;border:1px solid #345163;border-radius:13px;background:#091c29;padding:0 13px;transition:.15s}.inputbox:focus-within{border-color:#54cdb7;box-shadow:0 0 0 3px #54cdb71c}.inputbox input{width:100%;height:50px;border:0;outline:0;background:transparent;color:#f4fbfc;font-size:18px;font-weight:850}.inputbox input::placeholder{color:#526d7d}.suffix{white-space:nowrap;color:#82a0ae;font-size:11px;font-weight:800}.hint{margin:7px 2px 0;color:#8ba3b1;font-size:9px;line-height:1.7}.quote{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:13px;padding:13px;border:1px solid #2b4d56;border-radius:14px;background:linear-gradient(105deg,#112f3b,#112a3a)}.qcopy{min-width:0}.qtitle{color:#94abb7;font-size:10px;font-weight:750}.qsub{margin-top:4px;color:#c5d7df;font-size:10px;line-height:1.6}.qvalue{flex:none;color:#69dfc5;font-size:18px;font-weight:950;text-align:left;direction:ltr}.rate{margin:7px 2px 0;color:#6f8998;font-size:9px;line-height:1.65}.details{display:none;margin-top:13px;padding:14px;border:1px solid #385265;border-radius:15px;background:#0a1e2b}.details.show{display:block}.details h3{margin:0 0 7px;font-size:11px}.details p{margin:0;color:#a6bbc6;font-size:10px;line-height:1.8}.walletbox{display:none;margin-top:13px;padding:14px;border:1px solid #355264;border-radius:15px;background:#0a1e2b}.walletbox.show{display:block}.wallet-title{font-size:11px;font-weight:900;margin-bottom:9px}.wallet-info{margin-top:8px;color:#9bb1bd;font-size:9px;line-height:1.7}.walletbtn,.primary{width:100%;min-height:48px;border:0;border-radius:13px;font-size:12px;font-weight:900;cursor:pointer;transition:filter .15s,transform .15s}.walletbtn{margin-top:11px;background:linear-gradient(100deg,#647fff,#7599ff);color:#071724}.primary{margin-top:14px;background:linear-gradient(100deg,#55dbc1,#60c4d6);color:#08212a;box-shadow:0 9px 22px #48d3b51c}.primary:active,.walletbtn:active{transform:scale(.99)}.primary:disabled,.walletbtn:disabled{opacity:.5;cursor:not-allowed}.proof{display:none;margin-top:13px}.proof.show{display:block}.destination{padding:12px;border:1px solid #3d5663;border-radius:13px;background:#0a1e2b}.destrow{display:flex;justify-content:space-between;align-items:center;gap:8px}.destlabel{color:#9bb1bd;font-size:9px}.destnum{display:block;margin-top:5px;color:#f4fbfc;font-size:17px;font-weight:950;letter-spacing:.5px;direction:ltr;text-align:right}.copy{border:1px solid #36515d;border-radius:9px;padding:7px 9px;background:#132c3b;color:#8ce6cf;font-size:9px;font-weight:800;cursor:pointer}.upload{display:flex;align-items:center;justify-content:center;gap:8px;min-height:48px;margin-top:10px;border:1px dashed #547181;border-radius:12px;background:#0b202e;color:#a8d9cf;font-size:10px;font-weight:850;cursor:pointer}.upload input{display:none}.preview{display:none;align-items:center;gap:9px;margin-top:9px;padding:8px;border-radius:11px;background:#173244}.preview.show{display:flex}.preview img{width:48px;height:48px;object-fit:cover;border-radius:8px}.preview span{color:#b8ccd5;font-size:9px;line-height:1.5;word-break:break-word}.proofnote{margin:8px 2px 0;color:#8199a7;font-size:9px;line-height:1.7}.summary{margin-top:14px;padding:13px;border:1px solid #2b4150;border-radius:14px;background:#0a1d2a}.summaryhead{margin-bottom:6px;color:#c2d4dc;font-size:10px;font-weight:900}.row{display:flex;justify-content:space-between;gap:10px;padding:7px 0;color:#8ea6b3;font-size:10px}.row b{color:#dce8ed;text-align:left}.row.total{border-top:1px solid #29404f;margin-top:3px;padding-top:10px}.row.total b{color:#6fe0c4;font-size:14px}.toast{display:none;margin-top:11px;padding:11px 12px;border-radius:12px;font-size:10px;line-height:1.7}.toast.show{display:block}.toast.error{border:1px solid #713a47;background:#321c2a;color:#ffb3b3}.toast.ok{border:1px solid #286354;background:#143329;color:#a7edcf}.footnote{margin:12px 4px 2px;text-align:center;color:#708998;font-size:9px;line-height:1.7}.footer{text-align:center;padding:14px;color:#526d7d;font-size:9px}@media(min-width:560px){body{padding-top:26px}.hero{padding:27px 27px 24px}.hero h1{font-size:29px}.panel{padding:20px}.method{min-height:116px;padding:15px}.micon{width:39px;height:39px}}
</style></head><body><main class="wrap">
<header class="nav"><div class="brand"><span class="mark">N</span><span>NUMS <span style="color:#819aa7;font-weight:600">/ شحن الرصيد</span></span></div><span class="secure"><i></i> جلسة موثقة</span></header>
<section class="hero"><span class="eyebrow">إضافة رصيد لحسابك</span><h1>اختار طريقة الدفع<br>وكملها بخطوات واضحة.</h1><p>راجع القيمة قبل التأكيد. طلب الشحن مرتبط بحساب Telegram اللي فتح الصفحة.</p><div class="identity">◈ <span>الحساب المرتبط:</span> <b>حسابك الموثّق داخل Telegram</b></div></section>
<div class="stepbar"><span class="stepnum">١</span><span>اختار طريقة الدفع</span></div>
<div class="methods"><button class="method active" type="button" data-method="ton"><span class="micon">◇</span><strong>TON</strong><small>الدفع من محفظتك</small></button><button class="method" type="button" data-method="stars"><span class="micon">★</span><strong>Telegram Stars</strong><small>فاتورة رسمية داخل Telegram</small></button><button class="method" type="button" data-method="vodafone"><span class="micon">◉</span><strong>Vodafone Cash</strong><small>جنيه مصري مع صورة الإيصال</small></button></div>
<section class="panel"><div class="panelhead"><h2 id="panelTitle">٢. مبلغ الشحن</h2><span class="tag" id="methodTag">دفع بالمحفظة</span></div>
<div class="field-label"><label id="amountLabel" for="amount">قيمة الرصيد بالدولار</label><span class="unit" id="unitLabel">USD</span></div><div class="inputbox"><input id="amount" inputmode="decimal" type="number" min="0.01" step="0.01" value="10" placeholder="مثال: 10" autocomplete="off"><span class="suffix" id="amountSuffix">$</span></div><p class="hint" id="amountHint">اكتب قيمة الرصيد بالدولار. هتشوف مبلغ TON قبل فتح المحفظة.</p>
<div class="quote"><div class="qcopy"><div class="qtitle" id="quoteTitle">المبلغ التقريبي للدفع</div><div class="qsub" id="quoteEquivalent">أدخل المبلغ لحساب المقابل</div></div><div class="qvalue" id="quoteUsd">—</div></div><div class="rate" id="quoteRate"></div>
<div class="proof" id="proofWrap"><div class="destination"><div class="destrow"><div><span class="destlabel">حوّل المبلغ إلى رقم Vodafone Cash ده قبل رفع الإيصال</span><b class="destnum" id="vodaNumber"></b></div><button class="copy" id="copyNumber" type="button">نسخ الرقم</button></div></div><label class="upload" for="proofFile"><span>＋</span><span id="fileLabel">اختار صورة التحويل أو الإيصال</span><input id="proofFile" type="file" accept="image/jpeg,image/png,image/webp" capture="environment"></label><div class="preview" id="preview"><img id="previewImg" alt="معاينة الإيصال"><span id="previewName"></span></div><p class="proofnote">صورة JPG أو PNG أو WebP واضحة، بحد أقصى ٦ ميجابايت. الطلب بيروح للمراجعة، والرصيد يُضاف بعد الاعتماد.</p></div>
<div class="walletbox show" id="walletBox"><div class="wallet-title">كمّل الدفع من محفظة TON</div><div id="ton-connect"></div><div class="wallet-info" id="walletInfo">اختار محفظتك؛ هتراجع مبلغ التحويل وتوافق عليه من تطبيق المحفظة.</div><button id="tonPay" class="walletbtn" type="button" disabled>فتح المحفظة والدفع</button></div>
<div class="summary"><div class="summaryhead">ملخص الشحن</div><div class="row"><span>الطريقة</span><b id="summaryMethod">TON</b></div><div class="row"><span>القيمة المدخلة</span><b id="summaryAmount">10 USD</b></div><div class="row total"><span>الرصيد المتوقع</span><b id="summaryCredit">—</b></div></div>
<div id="toast" class="toast"></div><button id="submit" class="primary" type="button" style="display:none">إرسال الإيصال للمراجعة</button><p class="footnote">ما تشاركش كود الدخول أو عبارة استرداد المحفظة مع أي حد.</p></section><footer class="footer">NUMS · شحن مرتبط بحساب Telegram الموثّق</footer></main>
<script>
const tg=window.Telegram&&window.Telegram.WebApp;if(tg){tg.ready();tg.expand();}
const api={{api_urls|tojson}},minStars={{min_stars|tojson}},vodafoneNumber={{vodafone_number|tojson}};let method='ton',quoteTimer=null,quoteSeq=0,tonUi=null,quoteState=null,amountByMethod={ton:'10',stars:String(minStars),vodafone:''};
const input=document.getElementById('amount'),proofWrap=document.getElementById('proofWrap'),walletBox=document.getElementById('walletBox'),toast=document.getElementById('toast'),submitButton=document.getElementById('submit'),tonPay=document.getElementById('tonPay'),proofFile=document.getElementById('proofFile');
const cfg={ton:{name:'TON',tag:'دفع بالمحفظة',label:'قيمة الرصيد بالدولار',unit:'USD',suffix:'$',step:'0.01',min:'0.01',placeholder:'مثال: 10',hint:'اكتب قيمة الرصيد بالدولار. هتشوف مبلغ TON قبل فتح المحفظة.'},stars:{name:'Telegram Stars',tag:'فاتورة Telegram',label:'عدد النجوم',unit:'Stars',suffix:'★',step:'1',min:String(minStars),placeholder:'مثال: 500',hint:`اكتب عدد النجوم؛ هنعرضلك ما يعادلها بالدولار وبعدها نفتح فاتورة رسمية داخل Telegram.`},vodafone:{name:'Vodafone Cash',tag:'تحويل ومراجعة',label:'المبلغ بالجنيه المصري',unit:'EGP',suffix:'جنيه',step:'0.01',min:'1',placeholder:'مثال: 500',hint:'اكتب المبلغ اللي حوّلته بالجنيه وارفع صورة الإيصال للمراجعة.'}};
function showToast(text,type){toast.textContent=text;toast.className='toast show '+type;}
function updateSummary(){const c=cfg[method],v=input.value;document.getElementById('summaryMethod').textContent=c.name;document.getElementById('summaryAmount').textContent=v?`${v} ${c.unit}`:'—';document.getElementById('summaryCredit').textContent=quoteState&&quoteState.usd?`${quoteState.usd} USD`:'—';}
function setAmountFields(){const c=cfg[method];document.getElementById('panelTitle').textContent=method==='ton'?'٢. مبلغ الشحن':method==='stars'?'٢. عدد النجوم':'٢. قيمة التحويل والإيصال';document.getElementById('methodTag').textContent=c.tag;document.getElementById('amountLabel').textContent=c.label;document.getElementById('unitLabel').textContent=c.unit;document.getElementById('amountSuffix').textContent=c.suffix;document.getElementById('amountHint').textContent=c.hint;input.step=c.step;input.min=c.min;input.placeholder=c.placeholder;document.getElementById('vodaNumber').textContent=vodafoneNumber||'الرقم غير متاح حاليًا';proofWrap.classList.toggle('show',method==='vodafone');walletBox.classList.toggle('show',method==='ton');submitButton.style.display=method==='ton'?'none':'block';submitButton.textContent=method==='stars'?'فتح فاتورة Telegram Stars':'إرسال الإيصال للمراجعة';updateSummary();refreshQuote();}
async function refreshQuote(){const seq=++quoteSeq;quoteState=null;updateSummary();if(!input.value||Number(input.value)<=0){document.getElementById('quoteUsd').textContent='—';document.getElementById('quoteEquivalent').textContent='أدخل مبلغًا صحيحًا لحساب المقابل';document.getElementById('quoteRate').textContent='';return;}clearTimeout(quoteTimer);quoteTimer=setTimeout(async()=>{try{if(!tg||!tg.initData)throw new Error('افتح الصفحة من داخل Telegram.');const res=await fetch(api.quote,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({init_data:tg.initData,method,amount:input.value})});const data=await res.json();if(seq!==quoteSeq)return;if(!res.ok||!data.ok)throw new Error(data.error||'تعذر حساب القيمة الآن.');quoteState=data;document.getElementById('quoteTitle').textContent=data.title||'القيمة التقديرية';document.getElementById('quoteUsd').textContent=data.usd?`${data.usd} USD`:'—';document.getElementById('quoteEquivalent').textContent=data.equivalent||'';document.getElementById('quoteRate').textContent=data.rate||'';updateSummary();}catch(e){if(seq===quoteSeq){document.getElementById('quoteUsd').textContent='—';document.getElementById('quoteEquivalent').textContent=e.message||'تعذر حساب القيمة.';document.getElementById('quoteRate').textContent='';}}},260);}
document.querySelectorAll('.method').forEach(el=>el.addEventListener('click',()=>{amountByMethod[method]=input.value;document.querySelectorAll('.method').forEach(x=>x.classList.remove('active'));el.classList.add('active');method=el.dataset.method;input.value=amountByMethod[method]||'';if(method==='ton'&&!input.value)input.value='10';if(method==='stars'&&!input.value)input.value=String(minStars);toast.className='toast';setAmountFields();}));input.addEventListener('input',()=>{amountByMethod[method]=input.value;updateSummary();refreshQuote();});
document.getElementById('copyNumber').addEventListener('click',async()=>{try{await navigator.clipboard.writeText(vodafoneNumber);showToast('تم نسخ رقم Vodafone Cash.','ok');}catch(e){showToast('تعذر النسخ تلقائيًا؛ اضغط مطولًا على الرقم لنسخه.','error');}});
proofFile.addEventListener('change',()=>{const f=proofFile.files&&proofFile.files[0];if(!f){document.getElementById('preview').classList.remove('show');document.getElementById('fileLabel').textContent='اختار صورة التحويل أو الإيصال';return;}if((f.type&&!/^image\/(jpeg|png|webp)$/.test(f.type))||f.size>6*1024*1024){proofFile.value='';showToast('اختار صورة JPG أو PNG أو WebP أقل من ٦ ميجابايت.','error');return;}document.getElementById('fileLabel').textContent='تم اختيار صورة الإيصال';document.getElementById('previewImg').src=URL.createObjectURL(f);document.getElementById('previewName').textContent=f.name;document.getElementById('preview').classList.add('show');});
function bytesToBase64(bytes){let binary='';for(let i=0;i<bytes.length;i++)binary+=String.fromCharCode(bytes[i]);return btoa(binary);}function commentBocBase64(text){const textBytes=new TextEncoder().encode(text);if(textBytes.length>110)throw new Error('تعليق الفاتورة أطول من الحد المدعوم.');const body=new Uint8Array(4+textBytes.length);body.set(textBytes,4);const cell=new Uint8Array(2+body.length);cell[0]=0;cell[1]=body.length*2;cell.set(body,2);const boc=new Uint8Array(4+7+cell.length);boc.set([0xb5,0xee,0x9c,0x72,0x01,0x01,0x01,0x01,0x00,cell.length,0x00]);boc.set(cell,11);return bytesToBase64(boc);}
async function initTonConnect(){const lib=window.TON_CONNECT_UI;if(!lib||!lib.TonConnectUI){document.getElementById('walletInfo').textContent='تعذر تحميل ربط المحفظة. أعد فتح الصفحة بعد قليل.';return;}try{tonUi=new lib.TonConnectUI({manifestUrl:api.manifest,buttonRootId:'ton-connect'});tonUi.onStatusChange(wallet=>{tonPay.disabled=!(wallet&&input.value&&Number(input.value)>0);document.getElementById('walletInfo').textContent=wallet?`المحفظة متصلة: ${wallet.account.address.slice(0,8)}…${wallet.account.address.slice(-6)}. هتراجع العملية وتأكدها من محفظتك.`:'اختار محفظتك؛ هتراجع مبلغ التحويل وتوافق عليه من تطبيق المحفظة.';});}catch(e){document.getElementById('walletInfo').textContent='تعذر تهيئة المحفظة. تحقق من الاتصال ثم أعد فتح الصفحة.';}}
async function payTon(){if(!tg||!tg.initData){showToast('افتح الصفحة من زر شراء الرصيد داخل البوت الرئيسي.','error');return;}if(!input.value||Number(input.value)<=0){showToast('أدخل قيمة صحيحة بالدولار.','error');return;}if(!tonUi){showToast('مكوّن المحفظة غير جاهز. أعد فتح الصفحة.','error');return;}if(!tonUi.wallet){await tonUi.openModal();return;}tonPay.disabled=true;tonPay.textContent='جارٍ تجهيز طلب المحفظة…';try{const res=await fetch(api.tonInvoice,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({init_data:tg.initData,amount:input.value})});const invoice=await res.json();if(!res.ok||!invoice.ok)throw new Error(invoice.error||'تعذر تجهيز طلب TON.');document.getElementById('quoteUsd').textContent=`${invoice.usd} USD`;document.getElementById('quoteEquivalent').textContent=`المبلغ المطلوب: ${invoice.ton} TON`;document.getElementById('quoteRate').textContent=`السعر عند تجهيز الطلب: ${invoice.ton_price} USD لكل TON`;const payload=commentBocBase64(invoice.comment);await tonUi.sendTransaction({validUntil:Math.floor(Date.now()/1000)+300,network:'-239',messages:[{address:invoice.recipient,amount:invoice.amount_nanotons,payload}]});showToast('اتفتح طلب التحويل في محفظتك. الرصيد يُضاف بعد التحقق من المعاملة على الشبكة.','ok');tonPay.textContent='تم إرسال الطلب للمحفظة';}catch(e){showToast(e.message||'لم تكتمل العملية؛ يمكنك المحاولة مجددًا.','error');tonPay.disabled=!tonUi.wallet;tonPay.textContent='فتح المحفظة والدفع';}}
tonPay.addEventListener('click',payTon);
submitButton.addEventListener('click',async()=>{if(!tg||!tg.initData){showToast('افتح الصفحة من زر شراء الرصيد داخل البوت الرئيسي.','error');return;}if(method==='stars'&&typeof tg.openInvoice!=='function'){showToast('حدّث تطبيق Telegram لإتمام الدفع داخل الصفحة.','error');return;}if(!input.value||Number(input.value)<=0){showToast('أدخل قيمة صحيحة.','error');return;}if(method==='stars'&&Number(input.value)<minStars){showToast(`الحد الأدنى هو ${minStars} نجمة.`,'error');return;}if(method==='vodafone'&&(!proofFile.files||!proofFile.files[0])){showToast('حوّل المبلغ للرقم الظاهر ثم أرفق صورة الإيصال.','error');proofFile.click();return;}submitButton.disabled=true;submitButton.textContent=method==='stars'?'جارٍ إنشاء الفاتورة…':'جارٍ إرسال الإيصال…';try{let res;if(method==='stars'){res=await fetch(api.starsInvoice,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({init_data:tg.initData,amount:input.value})});}else{const fd=new FormData();fd.append('init_data',tg.initData);fd.append('method','vodafone');fd.append('amount',input.value);fd.append('proof',proofFile.files[0]);res=await fetch(api.submit,{method:'POST',body:fd});}const data=await res.json();if(!res.ok||!data.ok)throw new Error(data.error||'تعذر إرسال الطلب.');if(method==='stars'){if(!data.invoice_url)throw new Error('تعذر تجهيز رابط فاتورة Stars.');submitButton.textContent='جارٍ فتح فاتورة Telegram…';tg.openInvoice(data.invoice_url,(status)=>{if(status==='paid'){showToast('أكد Telegram دفعك. جاري إضافة الرصيد لحسابك.','ok');submitButton.textContent='تم الدفع';submitButton.disabled=true;}else if(status==='cancelled'){showToast('تم إلغاء الدفع؛ لم يتم تأكيد أي خصم.','error');submitButton.disabled=false;submitButton.textContent='فتح فاتورة Telegram Stars';}else{showToast('لم تكتمل عملية الدفع. يمكنك المحاولة مرة أخرى.','error');submitButton.disabled=false;submitButton.textContent='فتح فاتورة Telegram Stars';}});return;}else{showToast(data.message||'وصل الإيصال للمراجعة.','ok');submitButton.textContent='تم إرسال الإيصال للمراجعة';}}catch(e){showToast(e.message||'حدث خطأ؛ حاول مجددًا.','error');submitButton.disabled=false;submitButton.textContent=method==='stars'?'فتح فاتورة Telegram Stars':'إرسال الإيصال للمراجعة';}});
setAmountFields();initTonConnect();
</script></body></html>"""


@app.get("/miniapp/balance")
def balance_miniapp_page():
    return render_template_string(
        _BALANCE_MINIAPP_SHELL,
        open_url=url_for("balance_miniapp_open"),
    )


@app.get("/miniapp/balance/tonconnect-manifest.json")
def balance_tonconnect_manifest():
    base = str(PRICES_MINI_APP_URL or "").strip().rstrip("/")
    if not base.startswith("https://"):
        return jsonify(ok=False, error="واجهة TON Connect تتطلب رابط HTTPS."), 503
    response = jsonify(
        url=base,
        name="NUMS Balance",
        iconUrl=base + "/__logo.png",
    )
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


@app.post("/miniapp/balance/open")
def balance_miniapp_open():
    data = request.get_json(silent=True) or {}
    identity = _verified_balance_webapp_user(str(data.get("init_data", "")))
    if not identity:
        return jsonify(ok=False, error="افتح صفحة الشحن من داخل بوت NUMS الرئيسي في Telegram."), 401
    user_id, _tg_user = identity
    if is_banned(user_id):
        return jsonify(ok=False, error="لا يمكن فتح صفحة الشحن لهذا الحساب."), 403
    base = str(PRICES_MINI_APP_URL or "").strip().rstrip("/")
    api_urls = {
        "quote": base + "/miniapp/balance/quote",
        "submit": base + "/miniapp/balance/submit",
        "starsInvoice": base + "/miniapp/balance/stars/invoice",
        "tonInvoice": base + "/miniapp/balance/ton/invoice",
        "manifest": base + "/miniapp/balance/tonconnect-manifest.json",
    }
    page = render_template_string(
        _BALANCE_MINIAPP_HTML,
        api_urls=api_urls,
        min_stars=MIN_STARS_PER_PAYMENT,
        vodafone_number=get_vodafone_number(),
    )
    response = jsonify(ok=True, html=page)
    response.headers["Cache-Control"] = "no-store, private"
    return response


@app.post("/miniapp/balance/quote")
def balance_miniapp_quote():
    data = request.get_json(silent=True) or {}
    identity = _verified_balance_webapp_user(str(data.get("init_data", "")))
    if not identity:
        return jsonify(ok=False, error="تعذر التحقق من حساب Telegram."), 401
    user_id, _tg_user = identity
    if is_banned(user_id):
        return jsonify(ok=False, error="لا يمكن حساب طلب لهذا الحساب."), 403
    method = str(data.get("method", "")).strip()
    try:
        raw = str(data.get("amount", "")).strip().replace(",", ".").replace(" ", "")
        if method == "stars":
            if not re.fullmatch(r"\d{1,9}", raw):
                raise ValueError
            stars = int(raw)
            if stars < MIN_STARS_PER_PAYMENT:
                return jsonify(ok=False, error=f"الحد الأدنى هو {MIN_STARS_PER_PAYMENT} نجمة."), 400
            usd = stars_to_usd(stars)
            return jsonify(ok=True, title="القيمة التقريبية للنجوم", usd=format(usd, ".2f"),
                           equivalent=f"{stars:,} نجمة ≈ {format(usd, '.2f')} USD",
                           rate=f"سعر الاحتساب الحالي: {format_stars_usd_rate()} USD لكل نجمة.")
        if method == "vodafone":
            egp = Decimal(raw)
            if not egp.is_finite() or egp <= 0 or egp > Decimal("1000000"):
                raise ValueError
            amount_egp, usd = calculate_vodafone_usd(egp)
            return jsonify(ok=True, title="القيمة التقديرية للتحويل", usd=format(usd, ".2f"),
                           equivalent=f"{format(amount_egp, '.2f')} جنيه مصري ≈ {format(usd, '.2f')} USD",
                           rate=f"سعر الصرف الحالي: {format(get_vodafone_egp_per_usd_decimal(), '.4f')} جنيه لكل دولار.")
        if method == "ton":
            requested_usd = Decimal(raw)
            if not requested_usd.is_finite() or requested_usd <= 0 or requested_usd > Decimal("1000000"):
                raise ValueError
            ton_price = Decimal(str(get_ton_usd_rate()))
            nanotons = math.ceil(float(requested_usd / ton_price) * 1_000_000_000)
            ton_amount = nanotons / 1_000_000_000
            return jsonify(ok=True, title="قيمة التحويل التقديرية", usd=format(requested_usd, ".2f"),
                           equivalent=f"≈ {ton_amount:.9f} TON",
                           rate=f"سعر السوق الحالي: {ton_price:.4f} USD لكل TON. يُثبت السعر عند إنشاء الفاتورة.")
    except (InvalidOperation, TypeError, ValueError, ZeroDivisionError):
        return jsonify(ok=False, error="أدخل مبلغًا صحيحًا لحساب القيمة."), 400
    return jsonify(ok=False, error="طريقة الدفع غير صالحة."), 400


@app.post("/miniapp/balance/ton/invoice")
def balance_miniapp_ton_invoice():
    data = request.get_json(silent=True) or {}
    identity = _verified_balance_webapp_user(str(data.get("init_data", "")))
    if not identity:
        return jsonify(ok=False, error="تعذر التحقق من جلسة Telegram."), 401
    user_id, _tg_user = identity
    if is_banned(user_id):
        return jsonify(ok=False, error="لا يمكن إنشاء طلب لهذا الحساب."), 403
    if not db_exec("SELECT user_id FROM users WHERE user_id = ?", (user_id,), "one"):
        return jsonify(ok=False, error="ابدأ البوت أولًا ثم أعد فتح صفحة الشحن."), 403
    try:
        requested_usd = Decimal(str(data.get("amount", "")).strip().replace(",", "."))
        if not requested_usd.is_finite() or requested_usd <= 0 or requested_usd > Decimal("1000000"):
            raise ValueError
        ton_price = Decimal(str(get_ton_usd_rate(force=True)))
        nanotons = math.ceil(float(requested_usd / ton_price) * 1_000_000_000)
        expected_ton = nanotons / 1_000_000_000
        comment = generate_ton_payment_comment()
        db_exec(
            "INSERT INTO ton_deposits (user_id, comment, requested_usd, expected_ton, quote_price, status) VALUES (?, ?, ?, ?, ?, 'pending')",
            (user_id, comment, float(requested_usd), expected_ton, float(ton_price)))
        start_ton_payment_monitor()
        return jsonify(ok=True, usd=format(requested_usd, ".2f"),
                       ton=f"{expected_ton:.9f}", amount_nanotons=str(nanotons),
                       ton_price=f"{ton_price:.4f}", recipient=get_ton_receive_address(),
                       comment=comment)
    except (InvalidOperation, TypeError, ValueError, ZeroDivisionError):
        return jsonify(ok=False, error="المبلغ غير صالح أو تعذر جلب سعر TON الحالي."), 400
    except Exception as exc:
        print(f"تعذر إنشاء فاتورة TON للمحفظة: {exc}")
        return jsonify(ok=False, error="تعذر إنشاء فاتورة TON الآن."), 503


@app.post("/miniapp/balance/stars/invoice")
def balance_miniapp_stars_invoice():
    data = request.get_json(silent=True) or {}
    identity = _verified_balance_webapp_user(str(data.get("init_data", "")))
    if not identity:
        return jsonify(ok=False, error="تعذر التحقق من جلسة Telegram."), 401
    user_id, _tg_user = identity
    if is_banned(user_id):
        return jsonify(ok=False, error="لا يمكن إنشاء طلب لهذا الحساب."), 403
    if not db_exec("SELECT user_id FROM users WHERE user_id = ?", (user_id,), "one"):
        return jsonify(ok=False, error="ابدأ البوت أولًا ثم أعد فتح صفحة الشحن."), 403
    raw = str(data.get("amount", "")).strip().replace(",", "").replace(" ", "")
    if not re.fullmatch(r"\d{1,9}", raw):
        return jsonify(ok=False, error="أدخل عددًا صحيحًا من النجوم."), 400
    stars = int(raw)
    if stars < MIN_STARS_PER_PAYMENT:
        return jsonify(ok=False, error=f"الحد الأدنى هو {MIN_STARS_PER_PAYMENT} نجمة."), 400
    usd = stars_to_usd(stars)
    deposit = create_payment_deposit(
        user_id, "stars", requested_usd=float(usd), expected_stars=stars)
    if not deposit:
        return jsonify(ok=False, error="تعذر حفظ طلب الفاتورة."), 503
    deposit_id = int(deposit[0])
    payload = _miniapp_stars_invoice_payload(deposit_id, user_id, stars)
    try:
        invoice_url = bot.create_invoice_link(
            title="شحن رصيد NUMS",
            description=f"إضافة رصيد بقيمة {format(usd, '.2f')} USD إلى حسابك الموثق.",
            payload=payload,
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="رصيد NUMS", amount=stars)],
        )
        return jsonify(ok=True, invoice_url=invoice_url,
                       message="افتح فاتورة Telegram وأكّد الدفع من نافذة الدفع الآمنة.")
    except Exception as exc:
        db_exec("UPDATE payment_deposits SET status = 'cancelled' WHERE id = ? AND user_id = ? AND status = 'pending'",
                (deposit_id, user_id))
        print(f"تعذر إرسال فاتورة Stars من Mini App: {exc}")
        return jsonify(ok=False, error="تعذر إرسال فاتورة Stars الآن. حاول مرة أخرى من داخل Telegram."), 503


@app.post("/miniapp/balance/submit")
def balance_miniapp_submit():
    if request.content_length and request.content_length > 8 * 1024 * 1024:
        return jsonify(ok=False, error="حجم الطلب أكبر من الحد المسموح."), 413
    data = request.form if request.form else (request.get_json(silent=True) or {})
    identity = _verified_balance_webapp_user(str(data.get("init_data", "")))
    if not identity:
        return jsonify(ok=False, error="تعذر التحقق من جلسة Telegram. أغلق الصفحة وافتحها من البوت مرة أخرى."), 401
    user_id, tg_user = identity
    if is_banned(user_id):
        return jsonify(ok=False, error="لا يمكن إنشاء طلب لهذا الحساب."), 403
    if not db_exec("SELECT user_id FROM users WHERE user_id = ?", (user_id,), "one"):
        return jsonify(ok=False, error="ابدأ البوت أولًا ثم أعد فتح صفحة الشحن."), 403
    method = str(data.get("method", "")).strip()
    if method == "ton":
        return jsonify(ok=False, error="أكمل دفع TON من زر المحفظة داخل الصفحة."), 409
    try:
        if method == "stars":
            return jsonify(ok=False, error="استخدم زر فاتورة Telegram Stars الرسمية لإتمام الدفع."), 409
        elif method == "vodafone":
            upload = request.files.get("proof")
            if not upload or not upload.filename:
                return jsonify(ok=False, error="أرفق صورة التحويل أو الإيصال أولًا."), 400
            raw_bytes = upload.read(6 * 1024 * 1024 + 1)
            if len(raw_bytes) > 6 * 1024 * 1024:
                return jsonify(ok=False, error="حجم صورة الإيصال يجب ألا يتجاوز ٦ ميجابايت."), 413
            try:
                image = Image.open(BytesIO(raw_bytes))
                if image.format not in ("JPEG", "PNG", "WEBP") or image.width * image.height > 25_000_000:
                    raise ValueError
                image.verify()
                image = Image.open(BytesIO(raw_bytes))
                image.thumbnail((2400, 2400))
                if "A" in image.getbands() or "transparency" in image.info:
                    rgba = image.convert("RGBA")
                    background = Image.new("RGB", rgba.size, "white")
                    background.paste(rgba, mask=rgba.getchannel("A"))
                    image = background
                else:
                    image = image.convert("RGB")
                proof = BytesIO()
                image.save(proof, format="JPEG", quality=88, optimize=True)
                proof.seek(0)
                proof.name = "vodafone-receipt.jpg"
            except Exception:
                return jsonify(ok=False, error="تعذر قراءة الصورة. اختر صورة JPG أو PNG أو WebP واضحة."), 400
            raw_amount = str(data.get("amount", "")).strip().replace(",", ".")
            amount_egp, amount_usd = calculate_vodafone_usd(Decimal(raw_amount))
            if not amount_egp.is_finite() or amount_egp <= 0 or amount_egp > Decimal("1000000"):
                return jsonify(ok=False, error="أدخل مبلغًا صحيحًا بالجنيه المصري."), 400
            db_exec("INSERT INTO vodafone_deposits (user_id, amount_egp, amount_usd) VALUES (?, ?, ?)",
                    (user_id, format(amount_egp, "f"), format(amount_usd, "f")))
            deposit = db_exec("SELECT id FROM vodafone_deposits WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,), "one")
            if not deposit:
                return jsonify(ok=False, error="تعذر حفظ طلب Vodafone Cash."), 503
            deposit_id = deposit[0]
            username = str(tg_user.get("username") or "لا يوجد")
            first_name = str(tg_user.get("first_name") or "غير معروف")
            caption = ("<b>طلب Vodafone Cash جديد من Mini App</b>\n\n"
                       f"المعرف: <code>{user_id}</code>\n"
                       f"الاسم: {html_escape(first_name)}\n"
                       f"المستخدم: {html_escape('@'+username if username != 'لا يوجد' else username)}\n"
                       f"المبلغ بالجنيه: <code>{amount_egp:.2f}</code>\n"
                       f"المبلغ بالدولار: <code>{amount_usd:.2f}$</code>\n"
                       f"سعر التحويل: <code>{get_vodafone_egp_per_usd_decimal():.4f}</code> جنيه/دولار")
            review_markup = types.InlineKeyboardMarkup(row_width=2).row(
                types.InlineKeyboardButton("قبول", callback_data=f"vodafone_accept_{deposit_id}", style="success", icon_custom_emoji_id=CUSTOM_EMOJI_SUCCESS),
                types.InlineKeyboardButton("رفض", callback_data=f"vodafone_reject_{deposit_id}", style="danger", icon_custom_emoji_id=CUSTOM_EMOJI_FAILURE))
            try:
                review = bot.send_photo(VODAFONE_REVIEW_CHAT_ID, proof, caption=caption,
                                        reply_markup=review_markup, parse_mode="HTML")
                photo_id = review.photo[-1].file_id if getattr(review, "photo", None) else None
                db_exec("UPDATE vodafone_deposits SET proof_file_id = ?, review_message_id = ? WHERE id = ? AND status = 'pending'",
                        (photo_id, getattr(review, "message_id", None), deposit_id))
            except Exception as exc:
                db_exec("DELETE FROM vodafone_deposits WHERE id = ? AND user_id = ? AND status = 'pending'", (deposit_id, user_id))
                print(f"تعذر إرسال إيصال Vodafone للمراجعة: {exc}")
                return jsonify(ok=False, error="تعذر إرسال الإيصال للمراجعة الآن. لم يُحفظ طلب الدفع؛ حاول لاحقًا."), 503
            try:
                bot.send_message(user_id,
                    f"<b>تم استلام طلب Vodafone Cash</b>\n\nحوّل <code>{amount_egp:.2f} جنيه</code> إلى <code>{html_escape(get_vodafone_number())}</code>.\n"
                    f"المقابل التقديري: <code>{format_user_money(user_id, float(amount_usd))}</code>.\n"
                    "وصلت صورة الإيصال للمراجعة، وسيُضاف الرصيد بعد اعتماد الطلب.")
            except Exception:
                pass
            return jsonify(ok=True, message="تم إرسال الطلب وصورة الإيصال للمراجعة. سيُضاف الرصيد بعد اعتماده.")
        else:
            return jsonify(ok=False, error="اختر طريقة دفع من القائمة."), 400
    except (InvalidOperation, TypeError, ValueError):
        return jsonify(ok=False, error="المبلغ غير صالح. تحقق من القيمة وحاول مجددًا."), 400
    except Exception as exc:
        print(f"تعذر إنشاء طلب شحن من Mini App: {exc}")
        return jsonify(ok=False, error="تعذر إنشاء الطلب الآن. حاول مرة أخرى أو تواصل مع الدعم."), 503
    return jsonify(ok=True, message="تم إنشاء طلبك وإرسال تعليمات الدفع إلى محادثة البوت.")


def _miniapp_stars_invoice_payload(deposit_id, user_id, stars):
    value = f"{int(deposit_id)}:{int(user_id)}:{int(stars)}"
    signature = hmac.new(BOT_TOKEN.encode("utf-8"),
                         ("nums-stars-v1:" + value).encode("utf-8"),
                         hashlib.sha256).hexdigest()[:32]
    return f"nums-stars-v1:{value}:{signature}"


def _parse_miniapp_stars_invoice_payload(payload):
    try:
        prefix, deposit_raw, user_raw, stars_raw, signature = str(payload).split(":", 4)
        if prefix != "nums-stars-v1" or not re.fullmatch(r"[0-9a-f]{32}", signature):
            return None
        deposit_id, user_id, stars = int(deposit_raw), int(user_raw), int(stars_raw)
        if min(deposit_id, user_id, stars) <= 0:
            return None
        expected = _miniapp_stars_invoice_payload(deposit_id, user_id, stars).rsplit(":", 1)[1]
        if not hmac.compare_digest(signature, expected):
            return None
        return deposit_id, user_id, stars
    except (TypeError, ValueError):
        return None


def _miniapp_stars_deposit_matches(deposit_id, user_id, stars, allow_expired=False):
    row = db_exec(
        "SELECT user_id, expected_stars, status FROM payment_deposits "
        "WHERE id = ? AND method = 'stars'", (deposit_id,), "one")
    if not row or int(row[0]) != int(user_id) or int(float(row[1] or 0)) != int(stars):
        return False
    return row[2] == "pending" or (allow_expired and row[2] == "expired")


@bot.pre_checkout_query_handler(func=lambda query: True)
def miniapp_stars_pre_checkout(query):
    parsed = _parse_miniapp_stars_invoice_payload(getattr(query, "invoice_payload", ""))
    valid = bool(parsed)
    if valid:
        deposit_id, user_id, stars = parsed
        valid = (
            int(getattr(getattr(query, "from_user", None), "id", 0) or 0) == user_id
            and str(getattr(query, "currency", "")) == "XTR"
            and int(getattr(query, "total_amount", 0) or 0) == stars
            and _miniapp_stars_deposit_matches(deposit_id, user_id, stars)
        )
    try:
        bot.answer_pre_checkout_query(
            query.id, ok=valid,
            error_message=None if valid else "الفاتورة غير صالحة أو انتهت صلاحيتها. اطلب فاتورة جديدة من صفحة الشحن.")
    except Exception as exc:
        print(f"تعذر الرد على فحص فاتورة Stars: {exc}")


@bot.message_handler(content_types=["successful_payment"])
def miniapp_stars_successful_payment(message):
    payment = getattr(message, "successful_payment", None)
    if not payment or str(getattr(payment, "currency", "")) != "XTR":
        return
    parsed = _parse_miniapp_stars_invoice_payload(getattr(payment, "invoice_payload", ""))
    if not parsed:
        print("تم استلام successful_payment XTR بحمولة غير معروفة؛ لم يُضف رصيد تلقائيًا.")
        return
    deposit_id, user_id, expected_stars = parsed
    sender_id = int(getattr(getattr(message, "from_user", None), "id", 0) or 0)
    received_stars = int(getattr(payment, "total_amount", 0) or 0)
    charge_id = str(getattr(payment, "telegram_payment_charge_id", "") or "").strip()
    if (sender_id != user_id or received_stars != expected_stars or not charge_id):
        print(f"بيانات successful_payment XTR غير مطابقة للطلب {deposit_id}؛ لم يُضف رصيد تلقائيًا.")
        return
    if not _miniapp_stars_deposit_matches(deposit_id, user_id, expected_stars, allow_expired=True):
        print(f"فاتورة Stars {deposit_id} لا تطابق سجلًا معلقًا؛ لم يُضف رصيد تلقائيًا.")
        return
    db_exec("UPDATE payment_deposits SET status = 'pending' WHERE id = ? AND status = 'expired'",
            (deposit_id,))
    credited_usd = float(stars_to_usd(received_stars))
    settled_user = settle_payment_deposit(
        deposit_id=deposit_id,
        external_id=f"telegram-stars:{charge_id}",
        sender_id=sender_id,
        credited_usd=credited_usd,
        received_stars=received_stars,
    )
    if settled_user:
        try:
            bot.send_message(
                settled_user,
                "<b>تم تأكيد دفع Telegram Stars وإضافة الرصيد بنجاح.</b>\\n\\n"
                f"النجوم: <code>{received_stars:,}</code>\\n"
                f"الرصيد المضاف: <code>{format_user_money(settled_user, credited_usd)}</code>")
        except Exception as exc:
            print(f"تعذر إرسال تأكيد رصيد Stars للمستخدم {settled_user}: {exc}")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("dashboard_user"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        validate_csrf()
        client_key = request.remote_addr or "unknown"
        now = time.time()
        recent_attempts = [stamp for stamp in _login_attempts.get(client_key, []) if now - stamp < 900]
        if len(recent_attempts) >= 5:
            abort(429, "تم إيقاف محاولات الدخول مؤقتًا. حاول بعد 15 دقيقة.")
        recent_attempts.append(now)
        _login_attempts[client_key] = recent_attempts
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if hmac.compare_digest(username, OWNER_USERNAME) and hmac.compare_digest(password, OWNER_PASSWORD):
            _login_attempts.pop(client_key, None)
            session.clear()
            session["dashboard_user"] = OWNER_USERNAME
            session["csrf_token"] = secrets.token_urlsafe(32)
            audit("تسجيل الدخول", "جلسة")
            return redirect(request.form.get("next") or url_for("dashboard"))
        flash("بيانات الدخول غير صحيحة.", "error")
    return render_template("login.html")


def _session_dir() -> Path:
    directory = Path(os.getenv("SESSIONS_DIR", str(BASE_DIR / "sessions"))).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    return directory


async def _telegram_send_code(phone: str, session_path: str) -> str:
    if TelegramClient is None:
        raise RuntimeError("حزمة Telethon غير مثبتة. نفّذ pip install -r requirements.txt أولاً.")
    client = TelegramClient(session_path, API_ID, API_HASH)
    await client.connect()
    try:
        sent = await client.send_code_request(phone)
        return sent.phone_code_hash
    finally:
        await safe_telethon_disconnect(client)


async def _telegram_sign_in(phone: str, code: str, code_hash: str, session_path: str, password: str = "") -> dict[str, Any]:
    if TelegramClient is None:
        raise RuntimeError("حزمة Telethon غير مثبتة. نفّذ pip install -r requirements.txt أولاً.")
    client = TelegramClient(session_path, API_ID, API_HASH)
    await client.connect()
    try:
        try:
            await client.sign_in(phone=phone, code=code, phone_code_hash=code_hash)
        except SessionPasswordNeededError:
            if not password:
                return {"needs_password": True}
            await client.sign_in(password=password)
        me = await client.get_me()
        if not me:
            raise ValueError("لم تُرجع Telegram حساباً صالحاً بعد تسجيل الدخول.")
        return {"needs_password": False, "id": int(me.id), "phone": getattr(me, "phone", None) or phone.lstrip("+"), "first_name": getattr(me, "first_name", "") or "", "username": getattr(me, "username", "") or ""}
    finally:
        await safe_telethon_disconnect(client)


@app.route("/sessions/new", methods=["GET", "POST"])
@login_required
def session_new():
    pending = session.get("telegram_pending", {})
    if request.method == "POST":
        validate_csrf()
        action = request.form.get("action", "phone")
        try:
            if action == "phone":
                phone = normalize_phone(request.form.get("phone", ""))
                session_path = str(_session_dir() / f"dashboard_{uuid.uuid4().hex}")
                code_hash = asyncio.run(_telegram_send_code(phone, session_path))
                session["telegram_pending"] = {"phone": phone, "code_hash": code_hash, "session_path": session_path}
                pending = session["telegram_pending"]
                flash("تم إرسال كود Telegram فعلياً إلى الرقم. أدخله للمتابعة.", "success")
            elif action in {"code", "password"}:
                if not pending.get("phone") or not pending.get("code_hash") or not pending.get("session_path"):
                    raise ValueError("انتهت جلسة المصادقة. ابدأ بإدخال رقم الهاتف من جديد.")
                code = request.form.get("code", "").strip() or pending.get("code", "")
                password = request.form.get("password", "").strip() if action == "password" else ""
                if action == "code":
                    result = asyncio.run(_telegram_sign_in(pending["phone"], code, pending["code_hash"], pending["session_path"]))
                    if result.get("needs_password"):
                        pending["code"] = code
                        session["telegram_pending"] = pending
                        pending = session["telegram_pending"]
                        flash("الحساب محمي بالتحقق بخطوتين. أدخل كلمة مرور Telegram لإكمال المصادقة.", "success")
                    else:
                        _save_authenticated_session(result, pending)
                        session.pop("telegram_pending", None)
                        flash("تمت مصادقة جلسة Telegram وحفظها فعلياً.", "success")
                        return redirect(url_for("sessions"))
                else:
                    result = asyncio.run(_telegram_sign_in(pending["phone"], pending["code"], pending["code_hash"], pending["session_path"], password))
                    if result.get("needs_password"):
                        raise ValueError("كلمة مرور التحقق بخطوتين مطلوبة.")
                    _save_authenticated_session(result, pending)
                    session.pop("telegram_pending", None)
                    flash("تمت مصادقة جلسة Telegram وحفظها فعلياً.", "success")
                    return redirect(url_for("sessions"))
        except (PhoneCodeInvalidError, PhoneCodeExpiredError):
            flash("كود Telegram غير صحيح أو منتهي. اطلب كوداً جديداً.", "error")
        except PhoneNumberInvalidError:
            flash("رقم الهاتف غير مقبول من Telegram.", "error")
        except Exception as exc:
            flash(f"تعذر إكمال مصادقة Telegram: {str(exc)[:240]}", "error")
    return render_template("session_auth.html", pending=pending)


def _save_authenticated_session(result: dict[str, Any], pending: dict[str, Any]) -> None:
    user_id = int(globals().get("OWNER_ID", os.getenv("OWNER_ID", "0") or 0))
    session_file = pending["session_path"]
    with db_connection() as conn:
        conn.execute("""INSERT INTO imported_sessions
            (user_id, session_name, session_file, source_path, phone, account_name, account_username, account_id, platform, is_authorized, monitor_active, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'telegram', 1, 1, 'active')""",
            (user_id, Path(session_file).name, session_file, session_file, result["phone"], result["first_name"], result["username"], result["id"]))
    audit("إضافة جلسة Telegram", "جلسة", result["id"], result["phone"])


@app.get("/sessions")
@login_required
def sessions():
    rows = fetch_all("SELECT * FROM imported_sessions ORDER BY id DESC")
    return render_template("sessions.html", rows=rows)


@app.post("/sessions/<int:session_id>/delete")
@login_required
def session_delete(session_id: int):
    validate_csrf()
    row = fetch_one("SELECT session_file FROM imported_sessions WHERE id=?", (session_id,))
    if row:
        try: Path(row["session_file"]).unlink(missing_ok=True)
        except OSError: pass
        run("DELETE FROM imported_sessions WHERE id=?", (session_id,))
        audit("حذف جلسة Telegram", "جلسة", session_id)
        flash("تم حذف الجلسة وملفها المحلي.", "success")
    return redirect(url_for("sessions"))


@app.post("/logout")
@login_required
def logout():
    validate_csrf()
    audit("تسجيل الخروج", "جلسة")
    session.clear()
    flash("تم تسجيل الخروج بأمان.", "success")
    return redirect(url_for("login"))


@app.get("/adhgg")
@login_required
def dashboard():
    metrics = {
        "users": scalar("SELECT COUNT(*) FROM users"),
        "active_users": scalar("SELECT COUNT(*) FROM users WHERE COALESCE(is_banned,0)=0"),
        "new_users": scalar("SELECT COUNT(*) FROM users WHERE created_at >= datetime('now','-1 day')"),
        "available": scalar("SELECT COUNT(*) FROM numbers WHERE status='available'"),
        "sold": scalar("SELECT COUNT(*) FROM numbers WHERE status='sold'"),
        "hidden": scalar("SELECT COUNT(*) FROM numbers WHERE status='hidden'"),
        "sales": scalar("SELECT COALESCE(SUM(price),0) FROM numbers WHERE status IN ('sold','rented')"),
        "today_sales": scalar("SELECT COALESCE(SUM(price),0) FROM numbers WHERE status IN ('sold','rented') AND date(sold_at)=date('now')"),
        "balances": scalar("SELECT COALESCE(SUM(balance),0) FROM users"),
        "commission": scalar("SELECT COALESCE(SUM(commission),0) FROM transfers WHERE status='completed'"),
    }
    stock = fetch_all("""
        SELECT lower(platform) platform, COUNT(*) total,
        SUM(CASE WHEN status='available' THEN 1 ELSE 0 END) available,
        SUM(CASE WHEN status='sold' THEN 1 ELSE 0 END) sold
        FROM numbers GROUP BY lower(platform) ORDER BY platform
    """)
    recent = fetch_all("""
        SELECT n.id,n.phone,n.platform,n.price,n.status,n.created_at,c.name category
        FROM numbers n LEFT JOIN number_categories c ON c.id=n.category_id
        ORDER BY n.id DESC LIMIT 8
    """)
    activities = fetch_all("SELECT * FROM dashboard_audit_log ORDER BY id DESC LIMIT 8")
    return render_template("dashboard.html", metrics=metrics, stock=stock, recent=recent, activities=activities)


@app.get("/inventory")
@login_required
def inventory():
    platform = request.args.get("platform", "all")
    status = request.args.get("status", "all")
    search = request.args.get("q", "").strip()
    page = max(request.args.get("page", 1, type=int), 1)
    clauses, params = ["1=1"], []
    if platform in PLATFORM_LABELS:
        clauses.append("lower(n.platform)=?")
        params.append(platform)
    if status in STATUS_LABELS:
        clauses.append("n.status=?")
        params.append(status)
    if search:
        clauses.append("(n.phone LIKE ? OR n.country_code LIKE ? OR c.name LIKE ? OR CAST(n.id AS TEXT) LIKE ?)")
        params.extend([f"%{search}%"] * 4)
    where = " AND ".join(clauses)
    total = scalar(f"SELECT COUNT(*) FROM numbers n LEFT JOIN number_categories c ON c.id=n.category_id WHERE {where}", tuple(params))
    rows = fetch_all(f"""
        SELECT n.*,c.name category_name FROM numbers n
        LEFT JOIN number_categories c ON c.id=n.category_id
        WHERE {where} ORDER BY n.id DESC LIMIT ? OFFSET ?
    """, tuple(params + [PER_PAGE, (page - 1) * PER_PAGE]))
    return render_template("inventory.html", rows=rows, total=total, page=page, pages=max(1, (total + PER_PAGE - 1) // PER_PAGE), filters={"platform": platform, "status": status, "q": search})


@app.route("/inventory/new", methods=["GET", "POST"])
@login_required
def number_new():
    # الإضافة الجديدة متوقفة من الموقع فقط بناءً على طلب المالك؛ لا نمسح أو نعدّل الأرقام الحالية.
    abort(404)
    categories = fetch_all("SELECT * FROM number_categories ORDER BY platform,sort_order,id")
    if request.method == "POST":
        validate_csrf()
        try:
            phone = normalize_phone(request.form.get("phone", ""))
            platform = request.form.get("platform", "")
            if platform not in PLATFORM_LABELS:
                raise ValueError("اختر منصة صحيحة.")
            price = Decimal(request.form.get("price", "0").replace(",", "."))
            if not price.is_finite() or price <= 0:
                raise ValueError("السعر يجب أن يكون أكبر من صفر.")
            category_id = int(request.form.get("category_id", "0"))
            category = fetch_one("SELECT * FROM number_categories WHERE id=? AND platform=?", (category_id, platform))
            if not category:
                raise ValueError("اختر قسماً تابعاً للمنصة نفسها.")
            duplicate = fetch_one("SELECT id FROM numbers WHERE lower(platform)=? AND replace(replace(phone,' ',''),'-','')=replace(replace(?,' ',''),'-','') AND status='available'", (platform, phone))
            if duplicate:
                raise ValueError(f"هذا الرقم متاح بالفعل في المخزون (#{duplicate['id']}).")
            country = request.form.get("country", "").strip() or country_for_phone(phone)
            with db_connection() as conn:
                cursor = conn.execute("""
                    INSERT INTO numbers(country_code,phone,platform,price,session_file,password,details,status,category_id)
                    VALUES (?,?,?,?,?,?,?,?,?)
                """, (country, phone, platform, str(price), request.form.get("session_file", "").strip(), request.form.get("password", ""), request.form.get("details", "").strip(), "available", category_id))
                number_id = cursor.lastrowid
            audit("إضافة رقم", "رقم", number_id, f"{phone} | {platform} | {price}")
            flash("تمت إضافة الرقم إلى المخزون وهو ظاهر للمستخدمين الآن.", "success")
            return redirect(url_for("number_edit", number_id=number_id))
        except (ValueError, InvalidOperation) as exc:
            flash(str(exc), "error")
    return render_template("number_form.html", number=None, categories=categories, detected_country="", title="إضافة رقم جديد")


@app.route("/inventory/<int:number_id>/edit", methods=["GET", "POST"])
@login_required
def number_edit(number_id: int):
    number = fetch_one("SELECT * FROM numbers WHERE id=?", (number_id,))
    if not number:
        abort(404)
    categories = fetch_all("SELECT * FROM number_categories ORDER BY platform,sort_order,id")
    if request.method == "POST":
        validate_csrf()
        try:
            phone = normalize_phone(request.form.get("phone", ""))
            platform = request.form.get("platform", "")
            price = Decimal(request.form.get("price", "0").replace(",", "."))
            category_id = int(request.form.get("category_id", "0"))
            category = fetch_one("SELECT id FROM number_categories WHERE id=? AND platform=?", (category_id, platform))
            if platform not in PLATFORM_LABELS or not category or not price.is_finite() or price <= 0:
                raise ValueError("تحقق من المنصة والقسم والسعر.")
            country = request.form.get("country", "").strip() or country_for_phone(phone)
            run("""
                UPDATE numbers SET country_code=?,phone=?,platform=?,price=?,session_file=?,password=?,details=?,category_id=? WHERE id=?
            """, (country, phone, platform, str(price), request.form.get("session_file", "").strip(), request.form.get("password", ""), request.form.get("details", "").strip(), category_id, number_id))
            audit("تعديل رقم", "رقم", number_id, f"{phone} | {platform} | {price}")
            flash("تم حفظ تعديلات الرقم.", "success")
            return redirect(url_for("number_edit", number_id=number_id))
        except (ValueError, InvalidOperation) as exc:
            flash(str(exc), "error")
    number = fetch_one("SELECT * FROM numbers WHERE id=?", (number_id,))
    return render_template("number_form.html", number=number, categories=categories, detected_country="", title=f"إدارة الرقم #{number_id}")


@app.post("/inventory/<int:number_id>/action/<action>")
@login_required
def number_action(number_id: int, action: str):
    validate_csrf()
    number = fetch_one("SELECT id,phone,status FROM numbers WHERE id=?", (number_id,))
    if not number:
        abort(404)
    if action == "hide":
        run("UPDATE numbers SET status='hidden' WHERE id=? AND status='available'", (number_id,))
        flash("أُخفي الرقم من عرض المستخدمين.", "success")
    elif action == "show":
        run("UPDATE numbers SET status='available' WHERE id=? AND status='hidden'", (number_id,))
        flash("أُظهر الرقم للمستخدمين.", "success")
    elif action == "delete":
        run("DELETE FROM numbers WHERE id=?", (number_id,))
        audit("حذف رقم", "رقم", number_id, number["phone"] or "")
        flash("تم حذف الرقم من قاعدة البيانات.", "success")
        return redirect(url_for("inventory"))
    else:
        abort(404)
    audit("تغيير حالة رقم", "رقم", number_id, action)
    return redirect(url_for("number_edit", number_id=number_id))


@app.route("/categories", methods=["GET", "POST"])
@login_required
def categories():
    if request.method == "POST":
        validate_csrf()
        try:
            platform = request.form.get("platform", "")
            name = request.form.get("name", "").strip()
            emoji = request.form.get("emoji_id", "").strip()
            if platform not in PLATFORM_LABELS or not 1 <= len(name) <= 64:
                raise ValueError("أدخل منصة واسم قسم صحيحين.")
            order = scalar("SELECT COALESCE(MAX(sort_order),0)+1 FROM number_categories WHERE platform=?", (platform,), 1)
            with db_connection() as conn:
                cursor = conn.execute("INSERT INTO number_categories(platform,name,emoji_id,sort_order) VALUES (?,?,?,?)", (platform, name, emoji, order))
                new_id = cursor.lastrowid
            audit("إضافة قسم", "قسم", new_id, f"{platform}: {name}")
            flash("تمت إضافة القسم.", "success")
        except sqlite3.IntegrityError:
            flash("اسم القسم موجود بالفعل لهذه المنصة.", "error")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for("categories"))
    rows = fetch_all("""
        SELECT c.*,COUNT(n.id) stock_count,SUM(CASE WHEN n.status='available' THEN 1 ELSE 0 END) available_count
        FROM number_categories c LEFT JOIN numbers n ON n.category_id=c.id
        GROUP BY c.id ORDER BY c.platform,c.sort_order,c.id
    """)
    return render_template("categories.html", rows=rows)


@app.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@login_required
def category_edit(category_id: int):
    category = fetch_one("SELECT * FROM number_categories WHERE id=?", (category_id,))
    if not category:
        abort(404)
    if request.method == "POST":
        validate_csrf()
        name = request.form.get("name", "").strip()
        emoji = request.form.get("emoji_id", "").strip()
        try:
            layout = 1 if request.form.get("button_full_row") == "1" else 0
            visible = 1 if request.form.get("is_visible") == "1" else 0
            if not 1 <= len(name) <= 64:
                raise ValueError("اسم القسم يجب أن يكون بين 1 و64 حرفاً.")
            run("UPDATE number_categories SET name=?,emoji_id=?,is_visible=?,button_full_row=? WHERE id=?", (name, emoji, visible, layout, category_id))
            audit("تعديل قسم", "قسم", category_id, name)
            flash("تم حفظ القسم.", "success")
            return redirect(url_for("categories"))
        except (ValueError, sqlite3.IntegrityError) as exc:
            flash("اسم القسم مكرر أو غير صالح." if isinstance(exc, sqlite3.IntegrityError) else str(exc), "error")
    return render_template("category_form.html", category=category)


@app.post("/categories/<int:category_id>/action/<action>")
@login_required
def category_action(category_id: int, action: str):
    validate_csrf()
    category = fetch_one("SELECT * FROM number_categories WHERE id=?", (category_id,))
    if not category:
        abort(404)
    if action == "toggle":
        new_value = 0 if category["is_visible"] else 1
        run("UPDATE number_categories SET is_visible=? WHERE id=?", (new_value, category_id))
        audit("تبديل ظهور قسم", "قسم", category_id, str(new_value))
        flash("تم تغيير حالة ظهور القسم.", "success")
    elif action == "delete":
        run("UPDATE numbers SET category_id=NULL WHERE category_id=?", (category_id,))
        run("DELETE FROM number_categories WHERE id=?", (category_id,))
        audit("حذف قسم", "قسم", category_id, category["name"])
        flash("تم حذف القسم؛ الأرقام التابعة له أصبحت بلا قسم.", "success")
    else:
        abort(404)
    return redirect(url_for("categories"))


def build_user_activities(user_id: int) -> list[dict[str, object]]:
    """يبني كشفاً موحداً من جداول العمليات الفعلية، مع الاحتفاظ بمعرف المصدر للتفاصيل."""
    items: list[dict[str, object]] = []
    for row in fetch_all("""
        SELECT id, phone, platform, price, status, buyer_id, seller_id, sold_at, created_at,
               country_code, details, session_file, password
        FROM numbers WHERE buyer_id=? ORDER BY COALESCE(sold_at, created_at) DESC
    """, (user_id,)):
        items.append({
            "kind": "number", "id": row["id"], "activity": "شراء رقم",
            "description": f"{row['phone'] or 'رقم غير معروف'} · {PLATFORM_LABELS.get(row['platform'], row['platform'] or 'غير محدد')}",
            "value": row["price"] or 0, "created_at": row["sold_at"] or row["created_at"],
            "status": STATUS_LABELS.get(row["status"], row["status"] or "غير معروف"),
        })
    for row in fetch_all("""
        SELECT id, sender_id, receiver_id, amount, commission, status, created_at
        FROM transfers WHERE (sender_id=? OR receiver_id=?) ORDER BY created_at DESC
    """, (user_id, user_id)):
        direction = "تحويل صادر" if row["sender_id"] == user_id else "تحويل وارد"
        counterparty = row["receiver_id"] if row["sender_id"] == user_id else row["sender_id"]
        items.append({
            "kind": "transfer", "id": row["id"], "activity": direction,
            "description": f"إلى/من المستخدم {counterparty} · الحالة: {row['status'] or 'غير معروفة'}",
            "value": row["amount"] or 0, "created_at": row["created_at"],
            "status": row["status"] or "غير معروف",
        })
    for row in fetch_all("""
        SELECT id, referrer_id, referred_id, reward, created_at
        FROM referrals WHERE referrer_id=? OR referred_id=? ORDER BY created_at DESC
    """, (user_id, user_id)):
        is_referrer = row["referrer_id"] == user_id
        items.append({
            "kind": "referral", "id": row["id"],
            "activity": "حصل على إحالة" if is_referrer else "انضم عبر إحالة",
            "description": f"المستخدم {'المحال' if is_referrer else 'المحيل'}: {row['referred_id'] if is_referrer else row['referrer_id']}",
            "value": row["reward"] or 0, "created_at": row["created_at"], "status": "مكتملة",
        })
    for row in fetch_all("""
        SELECT id, method, status, requested_usd, credited_usd, received_stars, expected_stars, external_id,
               gift_title, gift_value_stars, gift_reference, paid_at, created_at
        FROM payment_deposits WHERE user_id=? ORDER BY COALESCE(paid_at, created_at) DESC
    """, (user_id,)):
        items.append({
            "kind": "payment", "id": row["id"], "activity": "شحن رصيد",
            "description": f"{row['method'] or 'دفع'} · {row['status'] or 'غير معروفة'}",
            "value": row["credited_usd"] or row["requested_usd"] if "requested_usd" in row.keys() else row["credited_usd"] or 0,
            "created_at": row["paid_at"] or row["created_at"], "status": row["status"] or "غير معروف",
        })
    for row in fetch_all("""
        SELECT id, status, requested_usd, received_ton, credited_usd, tx_hash, comment, paid_at, created_at
        FROM ton_deposits WHERE user_id=? ORDER BY COALESCE(paid_at, created_at) DESC
    """, (user_id,)):
        items.append({
            "kind": "ton", "id": row["id"], "activity": "شحن رصيد TON",
            "description": f"TON · {row['status'] or 'غير معروفة'}",
            "value": row["credited_usd"] or row["requested_usd"] or 0,
            "created_at": row["paid_at"] or row["created_at"], "status": row["status"] or "غير معروف",
        })
    for row in fetch_all("""
        SELECT id, status, amount_egp, amount_usd, sender_phone, reviewed_at, created_at
        FROM vodafone_deposits WHERE user_id=? ORDER BY COALESCE(reviewed_at, created_at) DESC
    """, (user_id,)):
        items.append({
            "kind": "vodafone", "id": row["id"], "activity": "شحن رصيد Vodafone Cash",
            "description": f"{row['amount_egp'] or 0:g} جنيه · {row['status'] or 'غير معروفة'}",
            "value": row["amount_usd"] or 0, "created_at": row["reviewed_at"] or row["created_at"],
            "status": row["status"] or "غير معروف",
        })
    for row in fetch_all("""
        SELECT id, action, entity_type, entity_id, details, created_at
        FROM dashboard_audit_log WHERE entity_type='مستخدم' AND entity_id=?
        ORDER BY created_at DESC
    """, (str(user_id),)):
        if row["action"] == "تعديل رصيد مستخدم":
            raw = row["details"] or "0"
            try: value = abs(float(raw))
            except (TypeError, ValueError): value = 0
            activity = "خصم رصيد" if str(raw).strip().startswith("-") else "حصل على رصيد"
        else:
            value = 0
            activity = row["action"]
        items.append({
            "kind": "audit", "id": row["id"], "activity": activity,
            "description": row["details"] or row["entity_type"], "value": value,
            "created_at": row["created_at"], "status": "مكتملة",
        })
    return sorted(items, key=lambda item: str(item.get("created_at") or ""), reverse=True)


def get_user_activity_detail(user_id: int, kind: str, record_id: int) -> dict[str, object] | None:
    """يعيد كل حقول العملية من مصدرها الأصلي لعرضها في صفحة التفاصيل."""
    queries = {
        "number": ("SELECT * FROM numbers WHERE id=? AND buyer_id=?", (record_id, user_id)),
        "transfer": ("SELECT * FROM transfers WHERE id=? AND (sender_id=? OR receiver_id=?)", (record_id, user_id, user_id)),
        "referral": ("SELECT * FROM referrals WHERE id=? AND (referrer_id=? OR referred_id=?)", (record_id, user_id, user_id)),
        "payment": ("SELECT * FROM payment_deposits WHERE id=? AND user_id=?", (record_id, user_id)),
        "ton": ("SELECT * FROM ton_deposits WHERE id=? AND user_id=?", (record_id, user_id)),
        "vodafone": ("SELECT * FROM vodafone_deposits WHERE id=? AND user_id=?", (record_id, user_id)),
        "audit": ("SELECT * FROM dashboard_audit_log WHERE id=? AND entity_type='مستخدم' AND entity_id=?", (record_id, str(user_id))),
    }
    query = queries.get(kind)
    if not query:
        return None
    row = fetch_one(query[0], query[1])
    return dict(row) if row else None


@app.get("/users")
@login_required
def users():
    search = request.args.get("q", "").strip()
    state = request.args.get("state", "all")
    page = max(request.args.get("page", 1, type=int), 1)
    clauses, params = ["1=1"], []
    if state == "banned":
        clauses.append("COALESCE(is_banned,0)=1")
    elif state == "active":
        clauses.append("COALESCE(is_banned,0)=0")
    if search:
        clauses.append("(CAST(user_id AS TEXT) LIKE ? OR first_name LIKE ? OR username LIKE ?)")
        params += [f"%{search}%"] * 3
    where = " AND ".join(clauses)
    total = scalar(f"SELECT COUNT(*) FROM users WHERE {where}", tuple(params))
    rows = fetch_all(f"SELECT * FROM users WHERE {where} ORDER BY created_at DESC LIMIT ? OFFSET ?", tuple(params + [PER_PAGE, (page - 1) * PER_PAGE]))
    return render_template("users.html", rows=rows, total=total, page=page, pages=max(1, (total + PER_PAGE - 1) // PER_PAGE), filters={"q": search, "state": state})


@app.route("/users/<int:user_id>", methods=["GET", "POST"])
@login_required
def user_detail(user_id: int):
    user = fetch_one("SELECT * FROM users WHERE user_id=?", (user_id,))
    if not user:
        abort(404)
    if request.method == "POST":
        validate_csrf()
        action = request.form.get("action")
        try:
            if action == "balance":
                amount = Decimal(request.form.get("amount", "0").replace(",", "."))
                if not amount.is_finite() or amount <= 0:
                    raise ValueError("أدخل مبلغاً موجباً.")
                sign = 1 if request.form.get("direction") == "add" else -1
                run("UPDATE users SET balance=MAX(0,COALESCE(balance,0)+?) WHERE user_id=?", (float(sign * amount), user_id))
                audit("تعديل رصيد مستخدم", "مستخدم", user_id, f"{sign * amount}")
                flash("تم تحديث الرصيد.", "success")
            elif action == "earnings":
                amount = Decimal(request.form.get("amount", "0").replace(",", "."))
                if not amount.is_finite() or amount <= 0:
                    raise ValueError("أدخل مبلغ أرباح موجباً.")
                sign = 1 if request.form.get("direction") == "add" else -1
                run(
                    "UPDATE users SET seller_earnings=MAX(0,COALESCE(seller_earnings,0)+?) "
                    "WHERE user_id=?",
                    (float(sign * amount), user_id))
                audit("تعديل أرباح مستخدم", "مستخدم", user_id, f"{sign * amount}")
                flash("تم تحديث أرباح البائع فقط، ولم يتغير الرصيد العام.", "success")
            elif action == "ban":
                new_value = 0 if user["is_banned"] else 1
                run("UPDATE users SET is_banned=? WHERE user_id=?", (new_value, user_id))
                audit("تبديل حظر مستخدم", "مستخدم", user_id, str(new_value))
                flash("تم تغيير حالة المستخدم.", "success")
            else:
                abort(400)
        except (InvalidOperation, ValueError) as exc:
            flash(str(exc), "error")
        return redirect(url_for("user_detail", user_id=user_id))
    activity = build_user_activities(user_id)[:12]
    stats = {
        "purchases": scalar("SELECT COUNT(*) FROM numbers WHERE buyer_id=?", (user_id,)),
        "sent": scalar("SELECT COUNT(*) FROM transfers WHERE sender_id=? AND status='completed'", (user_id,)),
        "received": scalar("SELECT COUNT(*) FROM transfers WHERE receiver_id=? AND status='completed'", (user_id,)),
        "referrals": scalar("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (user_id,)),
    }
    user = fetch_one("SELECT * FROM users WHERE user_id=?", (user_id,))
    return render_template("user_detail.html", user=user, stats=stats, activity=activity)


@app.get("/users/<int:user_id>/activity")
@login_required
def user_activity(user_id: int):
    user = fetch_one("SELECT * FROM users WHERE user_id=?", (user_id,))
    if not user:
        abort(404)
    activities = build_user_activities(user_id)
    return render_template("user_activity.html", user=user, activities=activities)


@app.get("/users/<int:user_id>/activity/<kind>/<int:record_id>")
@login_required
def user_activity_detail(user_id: int, kind: str, record_id: int):
    user = fetch_one("SELECT * FROM users WHERE user_id=?", (user_id,))
    detail = get_user_activity_detail(user_id, kind, record_id)
    if not user or not detail:
        abort(404)
    summary = next((item for item in build_user_activities(user_id) if item["kind"] == kind and item["id"] == record_id), None)
    return render_template("user_activity_detail.html", user=user, detail=detail, summary=summary or {})


@app.get("/reports")
@login_required
def reports():
    financial = {
        "sales": scalar("SELECT COALESCE(SUM(price),0) FROM numbers WHERE status IN ('sold','rented')"),
        "orders": scalar("SELECT COUNT(*) FROM numbers WHERE status IN ('sold','rented')"),
        "wallets": scalar("SELECT COALESCE(SUM(balance),0) FROM users"),
        "transfer_volume": scalar("SELECT COALESCE(SUM(amount),0) FROM transfers WHERE status='completed'"),
        "commission": scalar("SELECT COALESCE(SUM(commission),0) FROM transfers WHERE status='completed'"),
    }
    daily = fetch_all("""
        SELECT COALESCE(date(sold_at),date(created_at)) day,COUNT(*) orders,COALESCE(SUM(price),0) value
        FROM numbers WHERE status IN ('sold','rented') GROUP BY COALESCE(date(sold_at),date(created_at)) ORDER BY day DESC LIMIT 14
    """)
    categories_top = fetch_all("""
        SELECT COALESCE(c.name,'بلا قسم') label,COUNT(*) orders,COALESCE(SUM(n.price),0) value
        FROM numbers n LEFT JOIN number_categories c ON c.id=n.category_id
        WHERE n.status IN ('sold','rented') GROUP BY COALESCE(c.name,'بلا قسم') ORDER BY value DESC LIMIT 8
    """)
    countries_top = fetch_all("""
        SELECT COALESCE(country_code,'غير محددة') label,COUNT(*) orders,COALESCE(SUM(price),0) value
        FROM numbers WHERE status IN ('sold','rented') GROUP BY country_code ORDER BY value DESC LIMIT 8
    """)
    return render_template("reports.html", financial=financial, daily=daily, categories_top=categories_top, countries_top=countries_top)


SETTINGS = [
    ("start_message", "رسالة البدء", "textarea"), ("maintenance_message", "رسالة الصيانة", "textarea"),
    ("force_sub_message", "رسالة الاشتراك الإجباري", "textarea"), ("vodafone_transfer_number", "رقم Vodafone Cash", "text"),
    ("vodafone_egp_per_usd", "سعر الجنيه لكل دولار", "number"), ("eur_per_usd", "سعر اليورو لكل دولار", "number"),
    ("stars_usd_rate", "سعر Telegram Star بالدولار", "number"),
    ("mtproto_payment_username", "يوزر حساب دفع النجوم (يجب أن يطابق الحساب المرتبط)", "text"),
    ("ton_receive_address", "عنوان محفظة استلام TON", "text"),
    ("transfer_commission", "عمولة التحويل بالدولار", "number"),
    ("referral_reward", "مكافأة الإحالة بالدولار", "number"), ("sell_number_price", "سعر بيع الرقم بالدولار", "number"),
    ("proof_chat", "قناة الإثباتات", "text"),
]


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        validate_csrf()
        action = request.form.get("action")
        if action == "save":
            payment_username = request.form.get("mtproto_payment_username", "").strip()
            if payment_username:
                payment_username = payment_username.lstrip("@")
                if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", payment_username):
                    flash("أدخل يوزر Telegram صالحاً لحساب دفع النجوم.", "error")
                    return redirect(url_for("settings"))
                payment_username = "@" + payment_username
            ton_address = request.form.get("ton_receive_address", "").strip()
            if ton_address and not re.fullmatch(r"(?:-?\d+:[0-9A-Fa-f]{64}|[A-Za-z0-9_-]{48})", ton_address):
                flash("أدخل عنوان TON بصيغة محفظة صالحة.", "error")
                return redirect(url_for("settings"))
            for key, _label, _kind in SETTINGS:
                value = request.form.get(key, "").strip()
                if key == "mtproto_payment_username":
                    value = payment_username
                if key == "sell_number_price":
                    try:
                        parsed_price = Decimal(value.replace(",", "."))
                        if not parsed_price.is_finite() or parsed_price <= 0 or parsed_price > Decimal("1000000"):
                            raise ValueError
                        value = format(parsed_price, "f")
                    except (InvalidOperation, TypeError, ValueError):
                        flash("سعر بيع الرقم يجب أن يكون رقماً أكبر من صفر.", "error")
                        return redirect(url_for("settings"))
                if len(value) <= 4096:
                    set_setting(key, value)
            for key in ("maintenance_mode", "captcha_enabled", "referrals_enabled"):
                set_setting(key, "1" if request.form.get(key) == "1" else "0")
            audit("تحديث إعدادات", "إعدادات")
            flash("تم حفظ الإعدادات التي يقرأها البوت مباشرة.", "success")
        elif action == "add_channel":
            channel = request.form.get("channel", "").strip()
            if not re.fullmatch(r"@[A-Za-z0-9_]{5,32}", channel):
                flash("أدخل معرف قناة بصيغة @channel.", "error")
            else:
                try:
                    run("INSERT INTO mandatory_channels_primary(username) VALUES (?)", (channel,))
                    audit("إضافة قناة إجبارية", "قناة", details=channel)
                    flash("تمت إضافة القناة.", "success")
                except sqlite3.IntegrityError:
                    flash("هذه القناة مضافة بالفعل.", "error")
        elif action == "delete_channel":
            channel_id = request.form.get("channel_id", type=int)
            run("DELETE FROM mandatory_channels_primary WHERE id=?", (channel_id,))
            audit("حذف قناة إجبارية", "قناة", channel_id)
            flash("تم حذف القناة.", "success")
        elif action == "add_country_price":
            code = request.form.get("country_code", "").strip().replace(" ", "")
            if not code:
                code = request.form.get("country_code_manual", "").strip().replace(" ", "")
            raw_price = request.form.get("country_price", "").strip().replace(",", ".")
            try:
                price = Decimal(raw_price)
                if not re.fullmatch(r"\+\d{1,4}", code) or not price.is_finite() or price <= 0 or price > Decimal("1000000"):
                    raise ValueError
                prices = get_country_sell_prices()
                prices[code] = price
                save_country_sell_prices(prices)
                audit("حفظ سعر دولة", "سعر دولة", code, format(price, "f"))
                flash(f"تم حفظ سعر {code}.", "success")
            except (InvalidOperation, TypeError, ValueError):
                flash("أدخل رمز دولة بصيغة +20 وسعراً أكبر من صفر.", "error")
        elif action == "delete_country_price":
            code = request.form.get("country_code", "").strip()
            prices = get_country_sell_prices()
            if code in prices:
                prices.pop(code)
                save_country_sell_prices(prices)
                audit("حذف سعر دولة", "سعر دولة", code)
                flash("تم حذف السعر الخاص والعودة للسعر العام.", "success")
        return redirect(url_for("settings"))
    values = {key: get_setting(key) for key, _label, _kind in SETTINGS}
    values["mtproto_payment_username"] = values.get("mtproto_payment_username") or payment_account_username()
    values["ton_receive_address"] = values.get("ton_receive_address") or get_ton_receive_address()
    if not values.get("sell_number_price"):
        values["sell_number_price"] = format(SELL_NUMBER_FIXED_PRICE, "f")
    toggles = {key: get_setting(key, "0") == "1" for key in ("maintenance_mode", "captcha_enabled", "referrals_enabled")}
    channels = fetch_all("SELECT * FROM mandatory_channels_primary ORDER BY id")
    country_options = [
        {"code": code, "name": " / ".join(name for name, _emoji in countries)}
        for code, countries in sorted(COUNTRY_CODES.items())
    ]
    return render_template("settings.html", settings=SETTINGS, values=values, toggles=toggles,
                           channels=channels, country_prices=country_price_rows(),
                           country_options=country_options)


def store_login_bot_username():
    """اسم البوت المستخدم في Telegram Login Widget، دون تخزين token في HTML."""
    if STORE_LOGIN_BOT_USERNAME:
        return STORE_LOGIN_BOT_USERNAME
    try:
        response = requests.get(
            f"https://api.telegram.org/bot{STORE_LOGIN_BOT_TOKEN}/getMe", timeout=5)
        data = response.json()
        return str((data.get("result") or {}).get("username") or "")
    except Exception as exc:
        print(f"تعذر الحصول على اسم بوت تسجيل المتجر: {exc}")
        return ""


def verify_store_telegram_login(payload):
    """التحقق من Telegram Login Widget server-side قبل إنشاء جلسة المتجر."""
    received_hash = str(payload.get("hash") or "")
    auth_date = str(payload.get("auth_date") or "")
    user_id = str(payload.get("id") or "")
    if not received_hash or not auth_date or not user_id:
        return False
    try:
        if abs(time.time() - int(auth_date)) > 86400:
            return False
        if int(user_id) <= 0:
            return False
    except (TypeError, ValueError):
        return False
    check_string = "\n".join(
        f"{key}={payload[key]}" for key in sorted(payload)
        if key != "hash" and payload[key] is not None)
    secret_key = hashlib.sha256(STORE_LOGIN_BOT_TOKEN.encode("utf-8")).digest()
    expected_hash = hmac.new(secret_key, check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(received_hash, expected_hash)


def telegram_oidc_claims(id_token):
    """التحقق من ID Token عبر مفاتيح Telegram العامة قبل قبول المستخدم."""
    key_client = jwt.PyJWKClient(f"{TELEGRAM_OIDC_ISSUER}/.well-known/jwks.json")
    signing_key = key_client.get_signing_key_from_jwt(id_token).key
    claims = jwt.decode(
        id_token, signing_key,
        algorithms=["RS256", "ES256", "EdDSA", "ES256K"],
        options={"verify_aud": False, "verify_iss": False})
    issuer = str(claims.get("iss") or "").rstrip("/")
    if issuer != TELEGRAM_OIDC_ISSUER.rstrip("/"):
        raise ValueError(f"Telegram OIDC issuer غير صحيح: {issuer[:120]}")
    audience = claims.get("aud")
    expected_audience = str(TELEGRAM_LOGIN_CLIENT_ID)
    normalized_audience = [str(value) for value in audience] if isinstance(audience, list) else str(audience)
    valid_audience = (
        normalized_audience == expected_audience
        or normalized_audience == [expected_audience]
        or isinstance(normalized_audience, list) and expected_audience in normalized_audience)
    if not valid_audience:
        raise ValueError("Telegram OIDC audience لا يطابق Client ID")
    return claims


@app.get("/store")
def store_home():
    """متجر الويب البديل للبوت؛ يعرض الأرقام المتاحة فقط بعد تسجيل Telegram."""
    store_user_id = session.get("store_user_id")
    user = fetch_one("SELECT user_id, first_name, username, balance FROM users WHERE user_id=?", (store_user_id,)) if store_user_id else None
    platform = request.args.get("platform", "").strip().lower()
    category_id = request.args.get("category", type=int)
    conditions = ["n.status='available'"]
    params = []
    if platform in PLATFORM_LABELS:
        conditions.append("n.platform=?")
        params.append(platform)
    if category_id:
        conditions.append("n.category_id=?")
        params.append(category_id)
    numbers = fetch_all(
        "SELECT n.id,n.phone,n.country_code,n.platform,n.price,n.category_id,c.name,c.emoji_id "
        "FROM numbers n LEFT JOIN number_categories c ON c.id=n.category_id "
        f"WHERE {' AND '.join(conditions)} ORDER BY n.id DESC LIMIT 200", tuple(params))
    categories = fetch_all(
        "SELECT id,platform,name,emoji_id FROM number_categories WHERE is_visible=1 "
        "ORDER BY platform,sort_order,id")
    return render_template_string(r'''<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>المتجر | 𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</title>
<style>
:root{--navy:#101b35;--navy2:#1c2d54;--paper:#f5f7fb;--white:#fff;--ink:#14213d;--muted:#71809b;--line:#e5eaf3;--blue:#4d6fff;--blue-soft:#edf1ff;--teal:#15b8a6;--teal-soft:#e5faf5;--gold:#f4a63a;--shadow:0 12px 34px rgba(29,47,84,.08)}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 85% 0,#e9efff 0,transparent 30%),var(--paper);color:var(--ink);font-family:Alexandria,Tahoma,Arial,sans-serif;font-size:13px;line-height:1.7}.shell{min-height:100vh}.container{max-width:1220px;margin:auto;padding:0 28px 55px}.topbar{height:86px;display:flex;align-items:center;justify-content:space-between;gap:18px}.brand{display:flex;align-items:center;gap:11px}.brand img{width:42px;height:42px;display:block;border-radius:13px;box-shadow:0 7px 18px #6682ff35}.brand strong,.brand small{display:block;line-height:1.25}.brand strong{font-size:17px;color:var(--navy)}.brand small{font-size:9px;color:var(--muted);margin-top:4px}.top-actions{display:flex;align-items:center;gap:10px}.mini-nav{display:flex;gap:4px;background:#fff;border:1px solid var(--line);padding:4px;border-radius:11px}.mini-nav a{padding:7px 11px;border-radius:8px;color:#6d7b95;font-size:10px;text-decoration:none}.mini-nav a.active,.mini-nav a:hover{background:var(--blue-soft);color:var(--blue);font-weight:700}.user-chip{display:flex;align-items:center;gap:9px;background:#fff;border:1px solid var(--line);border-radius:11px;padding:7px 11px;color:#536483;font-size:10px}.user-chip a{color:var(--blue);text-decoration:none;font-weight:700}.hero{position:relative;overflow:hidden;background:linear-gradient(105deg,var(--navy),var(--navy2));border-radius:20px;padding:28px 32px;color:#fff;display:flex;align-items:center;justify-content:space-between;gap:28px;box-shadow:0 18px 40px rgba(16,27,53,.15);margin-bottom:20px}.hero:after{content:"";position:absolute;width:260px;height:260px;border-radius:50%;left:-70px;bottom:-170px;border:40px solid rgba(90,120,220,.14)}.hero-copy{position:relative;z-index:1}.eyebrow{font-size:10px;letter-spacing:.12em;color:#74e3d0;font-weight:800;margin:0 0 5px}.hero h1{font-size:clamp(22px,3vw,34px);line-height:1.45;margin:4px 0 8px;letter-spacing:-.7px}.hero p{margin:0;color:#b9c6df;font-size:11px;max-width:540px}.hero-stats{display:flex;gap:10px;position:relative;z-index:1}.hero-stat{min-width:125px;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.08);border-radius:13px;padding:13px 15px}.hero-stat small{display:block;color:#b9c6df;font-size:9px}.hero-stat strong{display:block;color:#fff;font-size:20px;direction:ltr;margin-top:2px}.alert-stack{display:grid;gap:8px;margin-bottom:18px}.alert{background:#e5faf5;color:#148a73;border:1px solid #b5ecdf;border-radius:10px;padding:10px 13px;font-size:11px}.alert.error{background:#fff0f2;color:#c33b50;border-color:#f4c4cc}.toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:22px 0 14px}.section-title h2{font-size:17px;letter-spacing:-.4px;margin:0}.section-title p{color:var(--muted);font-size:10px;margin:2px 0 0}.filters{display:flex;align-items:center;gap:7px;flex-wrap:wrap}.filters a{display:inline-flex;align-items:center;gap:6px;padding:8px 11px;border:1px solid var(--line);border-radius:9px;color:#64728b;background:#fff;text-decoration:none;font-size:10px;transition:.16s}.filters a:hover,.filters a.active{border-color:#b6c3ff;color:var(--blue);background:var(--blue-soft);font-weight:700}.filters .dot{width:6px;height:6px;border-radius:50%;background:var(--blue)}.product-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}.product{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px;box-shadow:var(--shadow);position:relative;transition:transform .16s,box-shadow .16s}.product:hover{transform:translateY(-3px);box-shadow:0 17px 35px rgba(29,47,84,.13)}.product-head{display:flex;align-items:center;justify-content:space-between;gap:8px}.platform{display:inline-flex;align-items:center;gap:6px;background:var(--teal-soft);color:#168d78;padding:5px 8px;border-radius:7px;font-size:9px;font-weight:700}.platform.telegram{background:var(--blue-soft);color:#4965d7}.stock-badge{color:#148a73;background:#e5faf5;border-radius:99px;padding:4px 7px;font-size:8px;font-weight:700}.phone{direction:ltr;text-align:right;color:var(--navy);font-size:19px;font-weight:800;letter-spacing:.3px;margin:18px 0 10px}.country-line{display:flex;align-items:center;gap:6px;color:var(--muted);font-size:10px}.country-line i{width:7px;height:7px;background:var(--teal);border-radius:50%;display:inline-block}.product-foot{display:flex;align-items:end;justify-content:space-between;gap:10px;border-top:1px solid var(--line);margin-top:15px;padding-top:13px}.category{color:var(--muted);font-size:9px;max-width:115px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.price-label{display:block;color:var(--muted);font-size:8px}.price{color:var(--gold);font-size:19px;font-weight:800;direction:ltr}.buy{width:100%;border:0;border-radius:9px;padding:9px;margin-top:13px;background:var(--blue);color:#fff;font-size:10px;font-weight:700;cursor:pointer;box-shadow:0 7px 15px rgba(77,111,255,.18)}.buy:hover{background:#3e5fe8}.buy:disabled{background:#e8edf5;color:#9aa6ba;box-shadow:none;cursor:not-allowed}.empty{grid-column:1/-1;text-align:center;background:#fff;border:1px dashed var(--line);border-radius:15px;padding:45px;color:var(--muted);font-size:12px}.footer{text-align:center;color:#9aa5b8;font-size:9px;margin-top:30px}@media(max-width:1000px){.product-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(max-width:760px){.container{padding:0 15px 35px}.topbar{height:74px}.mini-nav{display:none}.hero{display:block;padding:24px 21px}.hero-stats{margin-top:20px}.hero-stat{flex:1;min-width:0}.toolbar{display:block}.filters{margin-top:13px}.product-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.phone{font-size:16px}.user-chip{font-size:9px}}@media(max-width:480px){.product-grid{grid-template-columns:1fr}.hero-stats{gap:7px}.hero-stat{padding:10px}.hero-stat strong{font-size:17px}}
</style></head>
<body><main class="shell"><div class="container"><header class="topbar"><a class="brand" href="/store" style="text-decoration:none"><img src="/__logo.png" alt="𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><span><strong>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥 Store</strong><small>منصة الأرقام الموثوقة</small></span></a><div class="top-actions"><nav class="mini-nav"><a class="active" href="/store">المتجر</a><a href="/Numbers">الأسعار</a><a href="/calculator">الحاسبة</a></nav>{% if user %}<div class="user-chip"><span>{{ user['first_name'] or user['username'] or user['user_id'] }}</span><a href="/store/logout">خروج</a></div>{% endif %}</div></header>
{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}<div class="alert-stack">{% for category,message in messages %}<div class="alert {{ category }}">{{ message }}</div>{% endfor %}</div>{% endif %}{% endwith %}
<section class="hero"><div class="hero-copy"><p class="eyebrow">NUMBER PANEL · WEB STORE</p><h1>اختَر رقمك بثقة</h1><p>مخزون مرتب، أسعار واضحة، وشراء مباشر من رصيد حسابك المرتبط بتليجرام.</p></div><div class="hero-stats"><div class="hero-stat"><small>الأرقام المتاحة</small><strong>{{ numbers|length }}</strong></div><div class="hero-stat"><small>الرصيد الحالي</small><strong>{{ user['balance']|money if user else '—' }}{% if user %}$ {% endif %}</strong></div></div></section>
<div class="toolbar"><div class="section-title"><h2>المخزون المتاح</h2><p>اختر القسم والمنصة للوصول إلى الرقم المناسب</p></div><nav class="filters"><a href="/store" class="{{ 'active' if not platform and not category_id else '' }}"><span class="dot"></span>الكل</a>{% for cat in categories %}<a href="/store?category={{ cat['id'] }}" class="{{ 'active' if category_id == cat['id'] else '' }}">{{ cat['name'] }}</a>{% endfor %}</nav></div>
<section class="product-grid">{% for number in numbers %}<article class="product"><div class="product-head"><span class="platform {{ 'telegram' if number['platform']=='telegram' else '' }}">{{ platform_labels.get(number['platform'],number['platform']) }}</span><span class="stock-badge">متاح</span></div><div class="phone">{{ number['phone'] or 'رقم غير معروف' }}</div><div class="country-line"><i></i><span>{{ number['country_code'] or 'دولة غير محددة' }}</span></div><div class="product-foot"><span class="category">{{ number['name'] or 'قسم عام' }}</span><span><small class="price-label">السعر</small><b class="price">{{ number['price']|money }}$</b></span></div>{% if user %}<form method="post" action="/store/buy/{{ number['id'] }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="buy" type="submit">شراء الرقم</button></form>{% else %}<a class="buy" style="display:block;text-align:center;text-decoration:none" href="{{ login_url }}">تسجيل الدخول للشراء</a>{% endif %}</article>{% else %}<div class="empty">لا توجد أرقام متاحة حالياً في هذا القسم.</div>{% endfor %}</section><p class="footer">𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥 · متجر ويب آمن ومتكامل مع البوت</p></div></main></body></html>''', numbers=numbers, categories=categories, user=user, platform=platform, category_id=category_id, login_url=url_for("store_login"), platform_labels=PLATFORM_LABELS, csrf_token=csrf_token())


@app.get("/store/login")
def store_login():
    if not TELEGRAM_LOGIN_CLIENT_SECRET:
        abort(503, "لم يتم إعداد TELEGRAM_LOGIN_CLIENT_SECRET في Secrets")
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    session["store_oauth_state"] = state
    session["store_oauth_verifier"] = verifier
    redirect_uri = url_for("store_auth", _external=True)
    params = {"client_id": TELEGRAM_LOGIN_CLIENT_ID, "redirect_uri": redirect_uri,
              "response_type": "code", "scope": "openid profile", "state": state,
              "code_challenge": challenge, "code_challenge_method": "S256"}
    return redirect("https://oauth.telegram.org/auth?" + requests.compat.urlencode(params))


@app.get("/store/auth")
def store_auth():
    if request.args.get("error"):
        abort(403, "تم رفض تسجيل الدخول عبر Telegram")
    state = request.args.get("state", "")
    saved_state = session.pop("store_oauth_state", "")
    if not state or not saved_state or not hmac.compare_digest(state, saved_state):
        abort(403, "جلسة تسجيل الدخول غير صالحة")
    code = request.args.get("code", "")
    verifier = session.pop("store_oauth_verifier", "")
    if not code or not verifier or not TELEGRAM_LOGIN_CLIENT_SECRET:
        abort(403, "بيانات OAuth غير مكتملة")
    redirect_uri = url_for("store_auth", _external=True)
    token_response = requests.post(
        f"{TELEGRAM_OIDC_ISSUER}/token",
        data={"grant_type": "authorization_code", "code": code,
              "redirect_uri": redirect_uri, "client_id": TELEGRAM_LOGIN_CLIENT_ID,
              "code_verifier": verifier},
        auth=(TELEGRAM_LOGIN_CLIENT_ID, TELEGRAM_LOGIN_CLIENT_SECRET), timeout=10)
    token_response.raise_for_status()
    id_token = token_response.json().get("id_token")
    if not id_token:
        abort(403, "لم يرسل Telegram رمز هوية صالحاً")
    try:
        claims = telegram_oidc_claims(id_token)
    except Exception as exc:
        print(f"فشل التحقق من Telegram OIDC: {exc}")
        abort(403, "تعذر التحقق من هوية Telegram. أعد المحاولة من زر تسجيل الدخول.")
    user_id = int(claims.get("id") or claims.get("sub"))
    get_user(user_id, claims.get("given_name") or claims.get("name"), claims.get("preferred_username"))
    session["store_user_id"] = user_id
    session["csrf_token"] = secrets.token_urlsafe(32)
    return redirect(url_for("store_home"))


@app.get("/store/logout")
def store_logout():
    session.pop("store_user_id", None)
    session.pop("store_csrf_token", None)
    return redirect(url_for("store_home"))


@app.post("/store/buy/<int:number_id>")
def store_buy(number_id):
    user_id = session.get("store_user_id")
    if not user_id:
        return redirect(url_for("store_home"))
    expected = session.get("csrf_token", "")
    if not expected or not hmac.compare_digest(expected, request.form.get("csrf_token", "")):
        abort(400, "رمز الحماية غير صالح")
    try:
        success, reason, price, _seller_id = reserve_number_and_charge(number_id, user_id, "sold")
    except Exception as exc:
        print(f"فشل شراء المتجر للرقم #{number_id}: {exc}")
        flash("حدث خطأ أثناء الشراء. حاول مرة أخرى.", "error")
        return redirect(url_for("store_home"))
    if success and _seller_id and _seller_id != user_id:
        phone_row = db_exec(
            "SELECT phone FROM numbers WHERE id = ?", (number_id,), "one")
        notify_seller_of_sale(
            _seller_id, phone_row[0] if phone_row else "", price)
    messages = {"unavailable": "الرقم لم يعد متاحاً.", "insufficient": "رصيدك غير كافٍ لشراء الرقم."}
    flash("تم شراء الرقم بنجاح." if success else messages.get(reason, "تعذر إكمال الشراء."), "success" if success else "error")
    return redirect(url_for("store_home"))


@app.get("/")
@app.get("/Numbers")
@app.get("/numbers")
def public_numbers_prices():
    """صفحة عامة تعرض الأسعار فقط، دون أرقام أو بيانات جلسات."""
    return render_template("public_numbers.html", country_prices=country_price_rows(),
                           general_price=get_sell_number_price())


@app.get("/calculator")
def currency_calculator():
    """محول عملات عام بتصميم مالي حديث وأسعار البوت الحية."""
    stars_usd = get_stars_usd_rate_decimal()
    stars_rate = (Decimal("1") / stars_usd) if stars_usd > 0 else Decimal("0")
    try:
        ton_usd = Decimal(str(get_ton_usd_rate()))
        ton_rate = (Decimal("1") / ton_usd) if ton_usd > 0 else Decimal("0")
    except Exception:
        ton_rate = Decimal(str(ton_price_cache.get("units_per_usd", "0") or "0"))
    return render_template_string(r'''<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Currency Hub | 𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</title>
  <style>
    :root{--bg:#070d1d;--panel:#101a30;--panel2:#14223c;--line:#253552;--text:#f5f8ff;--muted:#9aabc7;--cyan:#62ead1;--blue:#7188ff;--gold:#ffc86b;--green:#5ee0b8;--shadow:0 26px 80px #02071380}
    *{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;min-height:100vh;background:radial-gradient(circle at 87% 2%,#183d4b 0,transparent 25%),radial-gradient(circle at 10% 85%,#1a2350 0,transparent 28%),var(--bg);color:var(--text);font-family:Inter,Tahoma,Arial,sans-serif;letter-spacing:.05px}
    body:before{content:"";position:fixed;inset:0;pointer-events:none;opacity:.22;background-image:linear-gradient(#ffffff08 1px,transparent 1px),linear-gradient(90deg,#ffffff08 1px,transparent 1px);background-size:48px 48px;mask-image:linear-gradient(to bottom,black,transparent 75%)}
    .page{max-width:1180px;margin:auto;padding:24px 22px 54px;position:relative}.topbar{display:flex;align-items:center;justify-content:space-between;gap:20px}.brand{display:flex;align-items:center;gap:12px;color:#fff;text-decoration:none}.brand img{width:43px;height:43px;border-radius:14px;box-shadow:0 10px 25px #617dff55}.brand strong,.brand small{display:block}.brand strong{font-size:17px;letter-spacing:.2px}.brand small{color:#8fa1bd;font-size:10px;margin-top:4px}.top-actions{display:flex;align-items:center;gap:10px}.live-pill,.back{display:flex;align-items:center;gap:8px;border:1px solid var(--line);border-radius:999px;padding:9px 13px;color:#c9d5e9;font-size:10px;background:#ffffff06;text-decoration:none}.live-dot{width:7px;height:7px;border-radius:50%;background:var(--cyan);box-shadow:0 0 0 0 #62ead166;animation:pulse 1.8s infinite}.back{color:#c9d5e9;border-radius:10px}.hero{display:grid;grid-template-columns:.9fr 1.1fr;align-items:center;gap:56px;padding:82px 0 64px}.eyebrow{color:var(--cyan);font-size:11px;font-weight:900;letter-spacing:1.5px;text-transform:uppercase}.hero h1{font-size:clamp(39px,6vw,72px);line-height:1.06;letter-spacing:-2.6px;margin:18px 0}.hero h1 span{color:var(--cyan)}.hero-copy{color:var(--muted);font-size:14px;line-height:2;max-width:470px}.trust{display:flex;gap:20px;flex-wrap:wrap;margin-top:28px;color:#c4d0e3;font-size:10px}.trust span{display:flex;align-items:center;gap:7px}.trust i{font-style:normal;color:var(--cyan);font-size:15px}.calc-card{background:linear-gradient(145deg,#14223ce8,#0e172be8);border:1px solid #2c4268;border-radius:28px;padding:25px;box-shadow:var(--shadow);backdrop-filter:blur(18px);position:relative;overflow:hidden}.calc-card:before{content:"";position:absolute;width:280px;height:280px;border-radius:50%;background:#62ead10d;left:-120px;top:-120px}.card-top{position:relative;display:flex;align-items:center;justify-content:space-between;margin-bottom:23px}.card-title{font-size:17px;font-weight:800}.card-sub{display:block;color:#8496b4;font-size:10px;margin-top:6px}.secure{color:#82e4cc;font-size:10px;display:flex;align-items:center;gap:6px}.money-box{position:relative;border:1px solid #314866;background:#0a1325;border-radius:17px;padding:16px 17px;margin-bottom:10px;transition:border .2s,box-shadow .2s}.money-box:focus-within{border-color:#62ead1;box-shadow:0 0 0 4px #62ead11c}.box-label{display:flex;justify-content:space-between;color:#8799b7;font-size:10px;margin-bottom:8px}.box-label b{color:#c4d1e5;font-weight:700}.money-line{display:flex;gap:12px;align-items:center}.money-line input{min-width:0;flex:1;border:0;background:transparent;color:#fff;font-size:28px;font-weight:800;outline:0;direction:ltr;text-align:left}.money-line select{width:158px;border:0;border-right:1px solid #2a3d5b;background:transparent;color:#fff;font-size:13px;font-weight:800;outline:0;cursor:pointer;padding:8px}.money-line select option{background:#101a30;color:#fff}.swap-wrap{height:28px;display:flex;justify-content:center;position:relative;z-index:2}.swap-wrap:before{content:"";position:absolute;top:13px;left:24px;right:24px;border-top:1px dashed #314866}.swap{position:relative;width:38px;height:38px;margin-top:-5px;border:1px solid #385477;border-radius:12px;background:#162842;color:var(--cyan);font-size:19px;cursor:pointer;box-shadow:0 7px 18px #02071366}.quick{display:flex;gap:7px;flex-wrap:wrap;margin:15px 0 20px}.quick button{border:1px solid #2b4161;background:#ffffff05;color:#aebdd3;border-radius:8px;padding:7px 11px;font-size:10px;cursor:pointer}.quick button:hover{border-color:var(--cyan);color:var(--cyan)}.answer{border-radius:18px;background:linear-gradient(130deg,#193d4a,#17285a);padding:18px 19px;display:flex;align-items:flex-end;justify-content:space-between;gap:16px}.answer small{display:block;color:#9cb1ca;font-size:10px;margin-bottom:8px}.answer strong{font-size:31px;letter-spacing:-1px;direction:ltr;display:block}.answer span{color:var(--cyan);font-size:11px;direction:ltr}.updated{color:#8ea1be;font-size:10px;margin-top:14px;display:flex;gap:7px;align-items:center}.updated em{font-style:normal;color:var(--cyan)}.section-head{display:flex;justify-content:space-between;align-items:end;margin-bottom:15px}.section-head h2{font-size:18px;margin:0}.section-head p{color:#8396b4;font-size:10px;margin:6px 0 0}.market{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}.market-card{border:1px solid #223653;background:#0d172a;border-radius:17px;padding:17px;transition:transform .2s,border .2s}.market-card:hover{transform:translateY(-4px);border-color:#42617f}.market-top{display:flex;align-items:center;justify-content:space-between;color:#8fa1bd;font-size:10px}.coin{display:flex;align-items:center;gap:8px;color:#dce6f5;font-weight:800}.coin-icon{width:28px;height:28px;border-radius:9px;display:grid;place-items:center;font-size:11px}.usd{background:#233c51;color:#78e4bf}.egp{background:#3b3327;color:#ffd27f}.eur{background:#282e57;color:#a8b5ff}.stars{background:#473b25;color:#ffd36e}.ton{background:#26335b;color:#7eacff}.market-value{direction:ltr;text-align:left;color:#fff;font-size:17px;font-weight:800;margin-top:16px;white-space:nowrap}.market-value small{color:#8297b5;font-size:10px;font-weight:400}.footer{text-align:center;color:#70829f;font-size:10px;margin-top:34px}
    @keyframes pulse{0%{box-shadow:0 0 0 0 #62ead166}70%{box-shadow:0 0 0 7px #62ead100}100%{box-shadow:0 0 0 0 #62ead100}}
    @media(max-width:850px){.hero{grid-template-columns:1fr;gap:32px;padding:56px 0 44px}.hero-copy{max-width:650px}.market{grid-template-columns:repeat(3,1fr)}}
    @media(max-width:560px){.page{padding:18px 14px 35px}.top-actions .live-pill{display:none}.hero{padding:48px 0 34px}.hero h1{font-size:44px;letter-spacing:-1.8px}.calc-card{padding:17px;border-radius:22px}.money-line input{font-size:24px}.money-line select{width:136px;font-size:11px}.market{grid-template-columns:1fr}.market-card{display:flex;align-items:center;justify-content:space-between}.market-value{margin:0}.trust{gap:12px}.trust span{font-size:9px}}
  </style>
</head>
<body><main class="page">
  <nav class="topbar"><a class="brand" href="/"><img src="/__logo.png" alt="𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><span><strong>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</strong><small>Smart currency tools</small></span></a><div class="top-actions"><span class="live-pill"><i class="live-dot"></i> LIVE RATES</span></div></nav>
  <section class="hero"><div><div class="eyebrow">𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥 · Currency Hub</div><h1>Move money<br><span>with clarity.</span></h1><p class="hero-copy">حوّل العملات بثقة باستخدام أسعار الصرف المعتمدة في البوت. تجربة سريعة، شفافة، ومصممة لتعمل بسلاسة على كل جهاز.</p><div class="trust"><span><i>✓</i> أسعار البوت نفسها</span><span><i>✓</i> تحديث حي</span><span><i>✓</i> بلا عمولات</span></div></div>
    <article class="calc-card"><div class="card-top"><div><div class="card-title">Currency converter</div><span class="card-sub">تحويل مباشر بين العملات</span></div><div class="secure"><i class="live-dot"></i><span id="liveStatus">متصل الآن</span></div></div>
      <div class="money-box"><div class="box-label"><span>أنت ترسل</span><b>FROM</b></div><div class="money-line"><input id="amount" type="number" min="0" step="any" value="1" inputmode="decimal"><select id="from" aria-label="العملة الأصلية"></select></div></div>
      <div class="swap-wrap"><button class="swap" id="swap" type="button" aria-label="تبديل العملات">⇄</button></div>
      <div class="money-box"><div class="box-label"><span>أنت تستلم</span><b>TO</b></div><div class="money-line"><input id="converted" type="text" readonly><select id="to" aria-label="العملة المستهدفة"></select></div></div>
      <div class="quick"><button type="button" data-amount="1">1</button><button type="button" data-amount="10">10</button><button type="button" data-amount="50">50</button><button type="button" data-amount="100">100</button><button type="button" data-amount="500">500</button></div>
      <div class="answer"><div><small id="formula">1 USD =</small><strong id="result">—</strong></div><span id="resultCode">—</span></div><div class="updated"><i class="live-dot"></i><span id="updatedText">تُحدّث الأسعار تلقائيًا</span></div>
    </article></section>
  <section><div class="section-head"><div><h2>Market rates</h2><p>السعر المرجعي مقابل دولار أمريكي واحد</p></div><span class="eyebrow">LIVE FX</span></div><div class="market"><div class="market-card"><div class="market-top"><span class="coin"><i class="coin-icon usd">$</i> USD</span><span>Base</span></div><div class="market-value">1.0000 <small>USD</small></div></div><div class="market-card"><div class="market-top"><span class="coin"><i class="coin-icon egp">ج</i> EGP</span><span>Egypt</span></div><div class="market-value" id="egpRate">{{ egp_rate }} <small>EGP</small></div></div><div class="market-card"><div class="market-top"><span class="coin"><i class="coin-icon eur">€</i> EUR</span><span>Europe</span></div><div class="market-value" id="eurRate">{{ eur_rate }} <small>EUR</small></div></div><div class="market-card"><div class="market-top"><span class="coin"><i class="coin-icon stars">★</i> Stars</span><span>Telegram</span></div><div class="market-value" id="starsRate">{{ stars_rate }} <small>Stars</small></div></div><div class="market-card"><div class="market-top"><span class="coin"><i class="coin-icon ton">◆</i> TON</span><span>Toncoin</span></div><div class="market-value" id="tonRate">{{ ton_rate }} <small>TON</small></div></div></div></section>
  <p class="footer">𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥 · أسعار إرشادية حسب إعدادات البوت · لا توجد عمولة إضافية</p>
</main>
<script>
const rates={USD:1,EGP:Number('{{ egp_rate }}'),EUR:Number('{{ eur_rate }}'),STARS:Number('{{ stars_rate }}'),TON:Number('{{ ton_rate }}')};const names={USD:'الدولار الأمريكي',EGP:'الجنيه المصري',EUR:'اليورو',STARS:'Telegram Stars',TON:'Toncoin'};const from=document.getElementById('from'),to=document.getElementById('to'),amount=document.getElementById('amount'),converted=document.getElementById('converted'),result=document.getElementById('result'),resultCode=document.getElementById('resultCode'),formula=document.getElementById('formula'),liveStatus=document.getElementById('liveStatus'),updatedText=document.getElementById('updatedText');
function options(s){s.innerHTML=Object.keys(names).map(c=>`<option value="${c}">${names[c]} (${c})</option>`).join('')}options(from);options(to);from.value='USD';to.value='EGP';
function calculate(){const n=Number(amount.value)||0;const v=n*rates[to.value]/rates[from.value];const text=v.toLocaleString('en-US',{maximumFractionDigits:2});converted.value=text;result.textContent=text;resultCode.textContent=to.value;formula.textContent=`${n.toLocaleString('en-US')} ${from.value} =`}
function refreshRates(){fetch('/calculator/rates',{cache:'no-store'}).then(r=>r.json()).then(d=>{rates.EGP=Number(d.EGP)||rates.EGP;rates.EUR=Number(d.EUR)||rates.EUR;rates.STARS=Number(d.STARS)||rates.STARS;rates.TON=Number(d.TON)||rates.TON;document.getElementById('egpRate').innerHTML=`${rates.EGP.toFixed(4)} <small>EGP</small>`;document.getElementById('eurRate').innerHTML=`${rates.EUR.toFixed(6)} <small>EUR</small>`;document.getElementById('starsRate').innerHTML=`${rates.STARS.toFixed(2)} <small>Stars</small>`;document.getElementById('tonRate').innerHTML=`${rates.TON.toFixed(6)} <small>TON</small>`;const now=new Date().toLocaleTimeString('ar-EG',{hour:'2-digit',minute:'2-digit'});liveStatus.textContent='متصل الآن';updatedText.textContent=`آخر تحديث ${now}`;calculate()}).catch(()=>{liveStatus.textContent='قراءة محلية';updatedText.textContent='تعذر الاتصال — نستخدم آخر سعر متاح'})}
amount.addEventListener('input',calculate);from.addEventListener('change',calculate);to.addEventListener('change',calculate);document.getElementById('swap').addEventListener('click',()=>{const x=from.value;from.value=to.value;to.value=x;calculate()});document.querySelectorAll('[data-amount]').forEach(b=>b.addEventListener('click',()=>{amount.value=b.dataset.amount;calculate()}));calculate();refreshRates();setInterval(refreshRates,30000);
</script></body></html>''', egp_rate=format(get_vodafone_egp_per_usd_decimal(), 'f'), eur_rate=format(get_eur_per_usd_decimal(), 'f'), stars_rate=format(stars_rate, 'f'), ton_rate=format(ton_rate, 'f'))


@app.get("/calculator/rates")
def currency_calculator_rates():
    """إرجاع أسعار الحاسبة الحالية لتحديث الواجهة دون إعادة تحميل الصفحة."""
    stars_usd = get_stars_usd_rate_decimal()
    stars_units = (Decimal("1") / stars_usd) if stars_usd > 0 else Decimal("0")
    try:
        ton_usd = Decimal(str(get_ton_usd_rate()))
        ton_units = (Decimal("1") / ton_usd) if ton_usd > 0 else Decimal("0")
    except Exception:
        ton_units = Decimal("0")
    return jsonify({"USD": 1, "EGP": float(get_vodafone_egp_per_usd_decimal()), "EUR": float(get_eur_per_usd_decimal()), "STARS": float(stars_units), "TON": float(ton_units), "updated_at": datetime.now(timezone.utc).isoformat()})

@app.get("/seller/<int:user_id>/<token>")
def seller_numbers_page(user_id, token):
    """صفحة عامة برابط طويل موقّع؛ لا تعرض إلا أرقام صاحب الرابط."""
    expected = seller_page_token(user_id)
    if not hmac.compare_digest(str(token), expected):
        abort(404)
    rows = fetch_all(
        "SELECT n.id, COALESCE(NULLIF(n.phone,''), NULLIF(sr.phone,'')), "
        "n.platform, n.price, n.status, n.sold_at, n.created_at, n.country_code, c.name "
        "FROM numbers n "
        "LEFT JOIN sell_requests sr ON sr.id = ("
        "SELECT sr2.id FROM sell_requests sr2 WHERE sr2.number_id = n.id "
        "AND sr2.user_id = ? ORDER BY sr2.id DESC LIMIT 1) "
        "LEFT JOIN number_categories c ON c.id = n.category_id "
        "WHERE (n.seller_id = ? OR sr.user_id = ?) "
        "AND n.status IN ('sold', 'rented') "
        "ORDER BY COALESCE(n.sold_at, n.created_at) DESC, n.id DESC",
        (user_id, user_id, user_id))
    total = sum(Decimal(str(row[3] or 0)) for row in rows
                if str(row[4]) in {"sold", "rented"})
    user = fetch_one("SELECT first_name, username FROM users WHERE user_id = ?", (user_id,))
    display_name = html_escape(str((user["first_name"] if user else "") or "البائع"))
    card_parts = []
    for row in rows:
        status_info = {
            "sold": ("تم البيع", "sold"),
            "rented": ("مؤجر", "rented"),
            "available": ("معروض للبيع", "available"),
            "reserved": ("محجوز", "reserved"),
            "hidden": ("مخفي", "hidden"),
        }.get(str(row[4]), ("غير معروف", "hidden"))
        status_label, status_class = status_info
        phone = str(row[1] or "رقم غير مسجل")
        card_parts.append(
            f'''<article class="number-card"><div class="number-main"><div class="number-heading"><span class="phone-icon">⌕</span><div><span class="label">الرقم</span><h3 dir="ltr">{html_escape(phone)}</h3></div></div></div><span class="status {status_class}">{status_label}</span></article>'''
        )
    cards = "".join(card_parts)
    if not cards:
        cards = '<div class="empty">لم تُسجّل أي مبيعات لهذا الحساب حتى الآن. ستظهر الأرقام هنا بعد إتمام البيع.</div>'
    return render_template_string(r'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow,noarchive"><title>أرقامي المبيعة | 𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</title><style>
    :root{--bg:#07101f;--panel:#111d32;--line:#243a5b;--text:#f4f7ff;--muted:#92a5c3;--accent:#62ead1;--gold:#ffd477}*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(circle at 90% 0,#164052 0,transparent 30%),var(--bg);color:var(--text);font-family:Inter,Tahoma,Arial,sans-serif}.wrap{max-width:1080px;margin:auto;padding:28px 18px 60px}.brand{display:flex;align-items:center;gap:12px;margin-bottom:46px}.brand img{width:43px;height:43px;border-radius:14px}.brand b{display:block;font-size:17px}.brand small{color:var(--muted);font-size:10px}.hero{display:flex;justify-content:space-between;gap:22px;align-items:end;margin-bottom:25px}.eyebrow{color:var(--accent);font-size:10px;letter-spacing:1.5px;font-weight:800}.hero h1{font-size:clamp(32px,6vw,56px);margin:12px 0 0;letter-spacing:-1.5px}.hero p{color:var(--muted);font-size:13px;line-height:1.9;margin:12px 0 0}.lock{border:1px solid #315272;background:#ffffff08;color:#a9c0d8;padding:10px 13px;border-radius:12px;font-size:10px;white-space:nowrap}.stats{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin:28px 0}.stat{background:linear-gradient(145deg,#142540,#0e192d);border:1px solid var(--line);border-radius:18px;padding:20px}.stat small{display:block;color:var(--muted);font-size:10px;margin-bottom:10px}.stat strong{font-size:25px;color:var(--accent);direction:ltr;display:block}.list{display:grid;gap:10px}.number-card{display:flex;align-items:center;justify-content:space-between;gap:24px;background:linear-gradient(145deg,#12223b,#0e192d);border:1px solid #294365;border-radius:19px;padding:20px 22px;box-shadow:0 12px 30px #02071335;transition:transform .2s,border .2s}.number-card:hover{transform:translateY(-3px);border-color:#4e6d91}.number-main{min-width:0;flex:1}.number-heading{display:flex;align-items:center;gap:12px}.phone-icon{width:36px;height:36px;display:grid;place-items:center;border-radius:11px;background:#203957;color:var(--accent);font-size:22px}.label{display:block;color:#86a0c0;font-size:9px;margin-bottom:4px}.number-card h3{font-size:21px;direction:ltr;text-align:right;letter-spacing:.4px;margin:0;color:#fff}.meta-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-top:18px}.meta-grid span{display:block;color:#d6e1f1;font-size:11px}.meta-grid b{display:block;color:#7890b2;font-size:9px;font-weight:500;margin-bottom:5px}.sale{text-align:left;min-width:105px}.sale b{display:block;color:var(--gold);font-size:18px;direction:ltr;margin-top:9px}.sale small{display:block;color:#7f94b1;font-size:9px;margin-top:4px}.status{display:inline-block;padding:6px 9px;border-radius:999px;font-size:9px;font-weight:800}.status.sold{background:#173c3b;color:#7ee4c6}.status.rented{background:#3b3322;color:#ffd477}.status.available{background:#173656;color:#8fc7ff}.status.reserved{background:#3b3322;color:#ffd477}.status.hidden{background:#3a2635;color:#ff9ab2}.empty{text-align:center;color:var(--muted);padding:40px;border:1px dashed #2b4261;border-radius:16px}.footer{text-align:center;color:#607595;font-size:10px;margin-top:28px}@media(max-width:560px){.hero{display:block}.lock{display:inline-block;margin-top:18px}.stats{grid-template-columns:1fr}.number-card{display:block;padding:16px}.number-card h3{font-size:17px}.meta-grid{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:15px}.sale{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:18px;text-align:right}.sale b{margin:0}.sale small{margin:0}}

.wrap{max-width:1120px;padding:30px 20px 64px}.brand{margin-bottom:30px}.brand img{box-shadow:0 10px 28px #0a203d55}
.hero{position:relative;overflow:hidden;margin-bottom:22px;padding:27px 30px;border:1px solid #28415f;border-radius:24px;background:radial-gradient(circle at 90% 0,#1a5b6170 0,transparent 39%),linear-gradient(140deg,#142742,#0c1729);box-shadow:0 20px 50px #0003}
.hero h1{font-size:clamp(30px,5vw,48px);line-height:1.2}.hero p{max-width:650px}.lock{border-color:#47717c;background:#0e2635;color:#b9d3df}
.stats{grid-template-columns:repeat(2,minmax(0,1fr));gap:15px;margin:18px 0 25px}.stat{position:relative;overflow:hidden;border-color:#2c4767;border-radius:20px;padding:22px 24px;background:linear-gradient(145deg,#172c47,#101c30);box-shadow:0 14px 34px #0002}.stat:after{content:"";position:absolute;inset-inline-end:-30px;bottom:-48px;width:110px;height:110px;border:1px solid #ffffff12;border-radius:50%;box-shadow:0 0 0 16px #ffffff06,0 0 0 32px #ffffff04}
.stat strong{font-size:clamp(24px,4vw,34px);line-height:1.2}.stat:first-child strong{color:#8df1db}.stat:nth-child(2) strong{color:#ffdb87}
.list{gap:13px}.number-card{position:relative;overflow:hidden;gap:24px;border-color:#2b4667;border-radius:20px;padding:21px 23px;background:linear-gradient(120deg,#152943,#101c30 70%);box-shadow:0 13px 32px #0002}.number-card:hover{transform:translateY(-2px);border-color:#58a7a4;box-shadow:0 18px 38px #0003}.phone-icon{width:42px;height:42px;border:1px solid #315674;background:#16334d}.number-card h3{font-variant-numeric:tabular-nums}.meta-grid{gap:12px}.meta-grid span{padding:9px 10px;border:1px solid #ffffff0a;border-radius:11px;background:#ffffff04}.sale{min-width:125px}.sale b{font-variant-numeric:tabular-nums}.status{border:1px solid #ffffff12}.status.sold{background:#123c3b;color:#9aefd8}.status.rented{background:#3a321f;color:#ffdf8e}
.empty{padding:48px 24px;border-color:#3a5778;background:#ffffff04;line-height:1.9}.footer{margin-top:34px}
@media(max-width:700px){.wrap{padding:18px 13px 42px}.brand{margin-bottom:22px}.hero{padding:21px 19px;border-radius:19px}.hero h1{font-size:clamp(28px,9vw,38px)}.stats{gap:10px}.stat{padding:17px}.number-card{padding:17px}.meta-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:420px){.stats{grid-template-columns:1fr}.number-card h3{font-size:16px}.meta-grid{grid-template-columns:1fr 1fr}.meta-grid span{padding:8px}}
@media(prefers-reduced-motion:reduce){.number-card{transition:none}}
    </style></head><body><main class="wrap"><div class="brand"><img src="/__logo.png" alt="𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><div><b>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</b><small>Seller dashboard</small></div></div><section class="hero"><div><span class="eyebrow">PRIVATE SELLER PAGE</span><h1>أرقامي المبيعة</h1><p>مرحباً {{ display_name }} — هذه قائمة الأرقام التي تم بيعها من رصيدك، مع تفاصيل كل عملية.</p></div><span class="lock">رابط خاص وموقّع</span></section><section class="stats"><div class="stat"><small>عدد الأرقام المبيعة</small><strong>{{ count }}</strong></div><div class="stat"><small>إجمالي قيمة المبيعات</small><strong>{{ total_text }}$</strong></div></section><section class="list">{{ cards|safe }}</section><p class="footer">𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥 · هذه الصفحة خاصة بالرابط المرسل إليك</p></main></body></html>''', display_name=display_name, count=len(rows), total_text=format_money(total))

@app.route("/managers", methods=["GET", "POST"])
@login_required
def managers():
    if request.method == "POST":
        validate_csrf()
        action = request.form.get("action")
        if action == "add":
            try:
                manager_id = int(request.form.get("user_id", ""))
                role = request.form.get("role", "")
                if manager_id <= 0 or role not in ROLE_LABELS:
                    raise ValueError
                run("INSERT INTO bot_managers_primary(user_id,role) VALUES (?,?) ON CONFLICT(user_id) DO UPDATE SET role=excluded.role", (manager_id, role))
                audit("حفظ مدير", "مدير", manager_id, role)
                flash("تم حفظ صلاحية المدير في البوت.", "success")
            except ValueError:
                flash("أدخل Telegram ID وصلاحية صحيحين.", "error")
        elif action == "delete":
            manager_id = request.form.get("user_id", type=int)
            run("DELETE FROM bot_managers_primary WHERE user_id=?", (manager_id,))
            audit("حذف مدير", "مدير", manager_id)
            flash("تم حذف المدير من صلاحيات البوت.", "success")
        return redirect(url_for("managers"))
    rows = fetch_all("SELECT * FROM bot_managers_primary ORDER BY created_at DESC")
    return render_template("managers.html", rows=rows)


@app.get("/health")
def health():
    return {"status": "ok", "database": str(DB_PATH.name), "time": datetime.now(timezone.utc).isoformat()}


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", title="طلب غير صالح", message=getattr(error, "description", "تعذر معالجة الطلب.")), 400


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", title="الصفحة غير موجودة", message="لا يوجد هذا المورد أو تم حذفه."), 404



# ===== Standalone one-file web assets =====
from jinja2 import DictLoader
from flask import Response
INLINE_TEMPLATES = {
    '_pagination.html': '{% if pages > 1 %}<nav class="pagination">{% set args = request.args.to_dict() %}{% if page > 1 %}{% set _ = args.update({\'page\':page-1}) %}<a href="{{ request.path }}?{{ args|urlencode }}">→ السابق</a>{% endif %}<span>صفحة {{ page }} من {{ pages }}</span>{% if page < pages %}{% set _ = args.update({\'page\':page+1}) %}<a href="{{ request.path }}?{{ args|urlencode }}">التالي ←</a>{% endif %}</nav>{% endif %}\n',
    'base.html': '<!doctype html>\n<html lang="ar" dir="rtl">\n<head>\n  <meta charset="utf-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1">\n  <meta name="theme-color" content="#101b35">\n  <title>{% block title %}𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥{% endblock %}</title>\n  <link rel="preconnect" href="https://fonts.googleapis.com">\n  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n  <link href="https://fonts.googleapis.com/css2?family=Alexandria:wght@400;500;600;700;800&display=swap" rel="stylesheet">\n  <link rel="stylesheet" href="/__inline_style.css">\n</head>\n<body>\n{% if session.dashboard_user %}\n<div class="app-shell">\n  <aside class="sidebar" id="sidebar">\n    <a class="brand" href="{{ url_for(\'dashboard\') }}"><img class="brand-logo" src="/__logo.png" alt="شعار 𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><span><strong>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</strong><small>لوحة المالك</small></span></a>\n    <nav class="nav-list" aria-label="التنقل الرئيسي">\n      <a href="{{ url_for(\'dashboard\') }}" class="{{ \'active\' if request.endpoint == \'dashboard\' else \'\' }}"><i>◈</i> الملخص العام</a>\n      <a href="{{ url_for(\'inventory\') }}" class="{{ \'active\' if request.endpoint in [\'inventory\',\'number_new\',\'number_edit\'] else \'\' }}"><i>▣</i> المخزون والأرقام</a>\n      <a href="{{ url_for(\'sessions\') }}" class="{{ \'active\' if request.endpoint in [\'sessions\',\'session_new\',\'session_delete\'] else \'\' }}"><i>⌁</i> جلسات Telegram</a>\n      <a href="{{ url_for(\'categories\') }}" class="{{ \'active\' if request.endpoint in [\'categories\',\'category_edit\'] else \'\' }}"><i>◫</i> الأقسام</a>\n      <a href="{{ url_for(\'users\') }}" class="{{ \'active\' if request.endpoint in [\'users\',\'user_detail\'] else \'\' }}"><i>◉</i> المستخدمون</a>\n      <a href="{{ url_for(\'reports\') }}" class="{{ \'active\' if request.endpoint == \'reports\' else \'\' }}"><i>↗</i> التقارير</a>\n      <a href="{{ url_for(\'settings\') }}" class="{{ \'active\' if request.endpoint == \'settings\' else \'\' }}"><i>⚙</i> إعدادات البوت</a>\n      <a href="{{ url_for(\'managers\') }}" class="{{ \'active\' if request.endpoint == \'managers\' else \'\' }}"><i>♙</i> المديرون والصلاحيات</a>\n    </nav>\n    <div class="sidebar-footer"><span class="live-dot"></span> متصل بقاعدة بيانات البوت</div>\n  </aside>\n  <main class="content">\n    <header class="topbar">\n      <button class="menu-toggle" type="button" aria-label="فتح القائمة" onclick="document.body.classList.toggle(\'menu-open\')">☰</button>\n      <div class="header-title"><p>إدارة مركزية</p><h1>{% block page_title %}لوحة تحكم المالك{% endblock %}</h1></div>\n      <div class="header-actions"><span class="user-chip">{{ session.dashboard_user }}</span><form action="{{ url_for(\'logout\') }}" method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="icon-button" title="تسجيل الخروج">←</button></form></div>\n    </header>\n    {% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}<section class="flash-stack">{% for category, message in messages %}<div class="flash {{ category }}"><span>{{ \'✓\' if category == \'success\' else \'!\' }}</span>{{ message }}</div>{% endfor %}</section>{% endif %}{% endwith %}\n    {% block content %}{% endblock %}\n  </main>\n</div>\n{% else %}{% block public_content %}{% endblock %}{% endif %}\n<script>\ndocument.addEventListener(\'click\', (e) => { if (e.target.matches(\'[data-confirm]\') && !confirm(e.target.dataset.confirm)) e.preventDefault(); });\n</script>\n</body>\n</html>\n',
    'categories.html': '{% extends \'base.html\' %}{% block page_title %}إدارة الأقسام{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">تنظيم العرض</p><h2>أقسام الأرقام</h2><p class="muted">تُحدد الأقسام كما تظهر للمستخدمين عند اختيار منصة الشراء في البوت.</p></div></div>\n<section class="split-page"><article class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">الأقسام الحالية</p><h3>تيليجرام وواتساب</h3></div></div><div class="table-wrap"><table><thead><tr><th>القسم</th><th>المنصة</th><th>الظهور</th><th>التخطيط</th><th>المخزون</th><th></th></tr></thead><tbody>{% for row in rows %}<tr><td><b>{{ row.name }}</b>{% if row.emoji_id %}<small class="block">معرف الإيموجي: {{ row.emoji_id }}</small>{% endif %}</td><td><span class="platform-tag {{ row.platform }}">{{ row.platform|platform }}</span></td><td><span class="badge {{ \'available\' if row.is_visible else \'hidden\' }}">{{ \'ظاهر\' if row.is_visible else \'مخفي\' }}</span></td><td>{{ \'سطر مستقل\' if row.button_full_row else \'ضمن صف\' }}</td><td><b>{{ row.available_count or 0 }}</b><small>/ {{ row.stock_count }}</small></td><td><a class="table-link" href="{{ url_for(\'category_edit\',category_id=row.id) }}">تعديل ←</a></td></tr>{% else %}<tr><td colspan="6" class="empty">لا توجد أقسام.</td></tr>{% endfor %}</tbody></table></div></article><aside class="panel form-panel compact"><p class="eyebrow">قسم جديد</p><h3>أضف تصنيفاً</h3><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><label>المنصة<select name="platform"><option value="telegram">تيليجرام</option><option value="whatsapp">واتساب</option></select></label><label>اسم القسم<input name="name" maxlength="64" required placeholder="مثال: حسابات مميزة"></label><label>معرف الإيموجي <span class="optional">اختياري</span><input name="emoji_id" placeholder="123456789"></label><button class="btn primary wide" type="submit">إضافة القسم</button></form></aside></section>\n{% endblock %}\n',
    'category_form.html': '{% extends \'base.html\' %}{% block page_title %}تعديل قسم{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">القسم #{{ category.id }}</p><h2>تعديل «{{ category.name }}»</h2></div><a class="btn soft" href="{{ url_for(\'categories\') }}">← العودة للأقسام</a></div><div class="form-layout"><section class="panel form-panel"><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><div class="form-grid"><label>المنصة<input value="{{ category.platform|platform }}" disabled></label><label>اسم القسم<input name="name" required maxlength="64" value="{{ category.name }}"></label><label>معرف الإيموجي <span class="optional">اختياري</span><input name="emoji_id" value="{{ category.emoji_id or \'\' }}"></label></div><div class="toggle-list"><label class="switch-line"><input type="checkbox" name="is_visible" value="1" {{ \'checked\' if category.is_visible }}><span class="switch"></span><span><b>إظهار للمستخدمين</b><small>يظهر القسم في قائمة الشراء داخل البوت.</small></span></label><label class="switch-line"><input type="checkbox" name="button_full_row" value="1" {{ \'checked\' if category.button_full_row }}><span class="switch"></span><span><b>زر بسطر مستقل</b><small>مفيد للأقسام المهمة أو ذات الاسم الطويل.</small></span></label></div><div class="form-actions"><button class="btn primary" type="submit">حفظ القسم</button><a class="btn soft" href="{{ url_for(\'categories\') }}">إلغاء</a></div></form></section><aside class="action-card"><p class="eyebrow">إجراء حذر</p><h3>حذف القسم</h3><p>لن تُحذف الأرقام، لكن سيُزال ارتباطها بهذا القسم وتصبح غير مصنفة.</p><form method="post" action="{{ url_for(\'category_action\',category_id=category.id,action=\'delete\') }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="btn danger wide" type="submit" data-confirm="سيتم حذف القسم نهائياً. هل أنت متأكد؟">حذف القسم نهائياً</button></form></aside></div>{% endblock %}\n',
    'dashboard.html': '{% extends \'base.html\' %}{% block page_title %}الملخص العام{% endblock %}{% block content %}\n<section class="hero-card"><div><p class="eyebrow">نظرة مباشرة</p><h2>أهلاً {{ session.dashboard_user }}، المخزون تحت السيطرة.</h2><p>هذه الأرقام تُقرأ من نفس قاعدة بيانات البوت لحظياً.</p></div><div class="hero-actions"><a class="btn primary" href="{{ url_for(\'number_new\') }}">＋ إضافة رقم</a><a class="btn soft" href="{{ url_for(\'inventory\') }}">عرض المخزون</a></div></section>\n<section class="metric-grid">\n  <article class="metric-card accent"><span class="metric-icon">▣</span><div><p>أرقام متاحة الآن</p><strong>{{ metrics.available }}</strong><small>{{ metrics.hidden }} رقم مخفي</small></div></article>\n  <article class="metric-card success"><span class="metric-icon">↗</span><div><p>المبيعات الكلية</p><strong>{{ metrics.sales|money }}</strong><small>{{ metrics.sold }} عملية بيع مؤكدة</small></div></article>\n  <article class="metric-card gold"><span class="metric-icon">◉</span><div><p>المستخدمون النشطون</p><strong>{{ metrics.active_users }}</strong><small>{{ metrics.new_users }} مستخدم جديد في 24 ساعة</small></div></article>\n  <article class="metric-card ink"><span class="metric-icon">$</span><div><p>أرصدة المستخدمين</p><strong>{{ metrics.balances|money }}</strong><small>العمولات: {{ metrics.commission|money }}</small></div></article>\n</section>\n<section class="two-col">\n  <article class="panel"><div class="panel-head"><div><p class="eyebrow">المخزون حسب المنصة</p><h3>حالة العرض</h3></div><a href="{{ url_for(\'inventory\') }}">كل الأرقام ←</a></div><div class="stock-list">{% for item in stock %}<div class="stock-row"><div class="stock-name"><span class="platform-dot {{ item.platform }}"></span><b>{{ item.platform|platform }}</b></div><div><strong>{{ item.available or 0 }}</strong><span> متاح</span></div><div class="progress"><i style="width: {{ ((item.available or 0) / (item.total or 1) * 100)|round }}%"></i></div><small>إجمالي {{ item.total }}</small></div>{% else %}<p class="empty">لا توجد أرقام بعد.</p>{% endfor %}</div></article>\n  <article class="panel"><div class="panel-head"><div><p class="eyebrow">سجل المالك</p><h3>آخر العمليات</h3></div></div><div class="activity-list">{% for item in activities %}<div class="activity"><span class="activity-icon">✓</span><div><b>{{ item.action }}</b><p>{{ item.details or item.entity_type }}{% if item.entity_id %} · #{{ item.entity_id }}{% endif %}</p></div><time>{{ item.created_at }}</time></div>{% else %}<p class="empty">سيظهر هنا سجل تعديلات لوحة التحكم.</p>{% endfor %}</div></article>\n</section>\n<section class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">إضافات حديثة</p><h3>آخر الأرقام في المخزون</h3></div><a href="{{ url_for(\'inventory\') }}">إدارة المخزون ←</a></div><div class="table-wrap"><table><thead><tr><th>الرقم</th><th>المنصة</th><th>القسم</th><th>السعر</th><th>الحالة</th><th></th></tr></thead><tbody>{% for row in recent %}<tr><td class="mono">{{ row.phone }}</td><td>{{ row.platform|platform }}</td><td>{{ row.category or \'بلا قسم\' }}</td><td>{{ row.price|money }}</td><td><span class="badge {{ row.status }}">{{ row.status|status }}</span></td><td><a class="table-link" href="{{ url_for(\'number_edit\',number_id=row.id) }}">إدارة</a></td></tr>{% else %}<tr><td colspan="6" class="empty">ابدأ بإضافة أول رقم إلى المخزون.</td></tr>{% endfor %}</tbody></table></div></section>\n{% endblock %}\n',
    'error.html': '{% extends \'base.html\' %}{% block page_title %}{{ title }}{% endblock %}{% block content %}<section class="error-card"><span>!</span><h2>{{ title }}</h2><p>{{ message }}</p><a class="btn primary" href="{{ url_for(\'dashboard\') if session.dashboard_user else url_for(\'login\') }}">العودة للوحة</a></section>{% endblock %}\n',
    'inventory.html': '{% extends \'base.html\' %}{% block page_title %}المخزون والأرقام{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">إدارة فورية</p><h2>المخزون <span class="count-pill">{{ total }}</span></h2></div></div>\n<form class="filter-bar" method="get"><div class="search-field"><span>⌕</span><input name="q" value="{{ filters.q }}" placeholder="ابحث بالرقم، الدولة، القسم أو المعرف"></div><select name="platform"><option value="all">كل المنصات</option><option value="telegram" {{ \'selected\' if filters.platform==\'telegram\' }}>تيليجرام</option><option value="whatsapp" {{ \'selected\' if filters.platform==\'whatsapp\' }}>واتساب</option></select><select name="status"><option value="all">كل الحالات</option>{% for key,label in status_labels.items() %}<option value="{{ key }}" {{ \'selected\' if filters.status==key }}>{{ label }}</option>{% endfor %}</select><button class="btn dark" type="submit">تصفية</button></form>\n<section class="panel table-panel"><div class="table-wrap"><table><thead><tr><th>#</th><th>الرقم / الدولة</th><th>المنصة</th><th>القسم</th><th>السعر</th><th>الحالة</th><th>أضيف في</th><th></th></tr></thead><tbody>{% for row in rows %}<tr><td class="subtle">{{ row.id }}</td><td><b class="mono">{{ row.phone }}</b><small class="block">{{ row.country_code or \'غير محددة\' }}</small></td><td><span class="platform-tag {{ row.platform }}">{{ row.platform|platform }}</span></td><td>{{ row.category_name or \'بلا قسم\' }}</td><td>{{ row.price|money }}</td><td><span class="badge {{ row.status }}">{{ row.status|status }}</span></td><td class="subtle">{{ row.created_at }}</td><td><a class="table-link" href="{{ url_for(\'number_edit\',number_id=row.id) }}">إدارة ←</a></td></tr>{% else %}<tr><td colspan="8" class="empty">لا توجد نتائج مطابقة.</td></tr>{% endfor %}</tbody></table></div>{% include \'_pagination.html\' %}</section>\n{% endblock %}\n',
    'login.html': '{% extends \'base.html\' %}\n{% block public_content %}\n<main class="login-page">\n  <section class="login-copy"><div class="brand inverse"><img class="brand-logo" src="/__logo.png" alt="شعار 𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><span><strong>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</strong><small>إدارة البوت من مكان واحد</small></span></div><div><p class="eyebrow">OWNER CONSOLE</p><h1>كل ما يحتاجه المالك،<br>بواجهة هادئة وواضحة.</h1><p>إدارة الأرقام والأقسام والمستخدمين وإعدادات البوت مباشرة من قاعدة البيانات نفسها.</p></div><div class="login-points"><span>✓ اتصال مباشر وآمن</span><span>✓ واجهة عربية كاملة</span><span>✓ سجل للتعديلات المهمة</span></div></section>\n  <section class="login-panel"><form method="post" class="login-card"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="next" value="{{ request.args.get(\'next\',\'\') }}"><p class="eyebrow">دخول آمن</p><h2>مرحباً بعودتك</h2><p class="muted">أدخل بيانات مالك لوحة التحكم.</p><label>اسم المستخدم<input name="username" autocomplete="username" autofocus required></label><label>كلمة المرور<input type="password" name="password" autocomplete="current-password" required></label><button class="btn primary wide" type="submit">تسجيل الدخول <span>←</span></button><p class="login-note">لا تشارك بيانات الدخول مع أي شخص.</p></form></section>\n</main>\n{% endblock %}\n',
    'managers.html': '{% extends \'base.html\' %}{% block page_title %}المديرون والصلاحيات{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">وصول الفريق</p><h2>مديرو البوت</h2><p class="muted">تُحفظ الصلاحيات في جدول البوت نفسه وتُطبق على لوحة Telegram.</p></div></div><section class="split-page"><article class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">الصلاحيات الحالية</p><h3>قائمة المديرين</h3></div></div><div class="table-wrap"><table><thead><tr><th>Telegram ID</th><th>الصلاحية</th><th>أضيف في</th><th></th></tr></thead><tbody>{% for row in rows %}<tr><td class="mono">{{ row.user_id }}</td><td><span class="role-pill">{{ role_labels.get(row.role,row.role) }}</span></td><td class="subtle">{{ row.created_at }}</td><td><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="delete"><input type="hidden" name="user_id" value="{{ row.user_id }}"><button class="table-link danger-link" type="submit" data-confirm="هل تريد إزالة هذا المدير؟">إزالة</button></form></td></tr>{% else %}<tr><td colspan="4" class="empty">لا يوجد مديرون إضافيون.</td></tr>{% endfor %}</tbody></table></div></article><aside class="panel form-panel compact"><p class="eyebrow">مدير جديد</p><h3>إضافة أو تعديل</h3><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="add"><label>Telegram ID<input type="number" name="user_id" required placeholder="0"></label><label>نوع الصلاحية<select name="role">{% for key,label in role_labels.items() %}<option value="{{ key }}">{{ label }}</option>{% endfor %}</select></label><button class="btn primary wide" type="submit">حفظ الصلاحية</button></form></aside></section>{% endblock %}\n',
    'number_form.html': '{% extends \'base.html\' %}{% block page_title %}{{ title }}{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">المخزون</p><h2>{{ title }}</h2><p class="muted">{{ \'تُحفظ البيانات مباشرة في جدول أرقام البوت.\' if not number else \'حدّث بيانات الرقم أو حالته دون التأثير على بقية المخزون.\' }}</p></div><a class="btn soft" href="{{ url_for(\'inventory\') }}">← العودة للمخزون</a></div>\n<div class="form-layout"><section class="panel form-panel"><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><div class="form-grid"><label>رقم الهاتف الدولي<input name="phone" required placeholder="+201001234567" value="{{ number.phone if number else \'\' }}"></label><label>الدولة<input name="country" placeholder="تُكتشف تلقائياً عند تركها فارغة" value="{{ number.country_code if number else detected_country }}"></label><label>المنصة<select name="platform" id="platform" required>{% for key,label in platform_labels.items() %}<option value="{{ key }}" {{ \'selected\' if number and number.platform==key }}>{{ label }}</option>{% endfor %}</select></label><label>القسم<select name="category_id" required>{% for category in categories %}<option data-platform="{{ category.platform }}" value="{{ category.id }}" {{ \'selected\' if number and number.category_id==category.id }}>{{ category.platform|platform }} — {{ category.name }}{{ \' (مخفي)\' if not category.is_visible }}</option>{% endfor %}</select></label><label>السعر بالدولار<input type="number" name="price" min="0.001" step="0.001" required value="{{ number.price if number else \'\' }}"></label><label>ملف الجلسة <span class="optional">اختياري</span><input name="session_file" value="{{ number.session_file if number else \'\' }}" placeholder="sessions/account.session"></label></div><label>كلمة المرور الإضافية <span class="optional">اختياري</span><input name="password" value="{{ number.password if number else \'\' }}"></label><label>تفاصيل تظهر للمشتري<textarea name="details" rows="6" placeholder="مثال: عمر الحساب، ملاحظات الاستخدام، معلومات إضافية...">{{ number.details if number else \'\' }}</textarea></label><div class="form-actions"><button class="btn primary" type="submit">{{ \'حفظ التعديلات\' if number else \'إضافة الرقم للمخزون\' }}</button><a class="btn soft" href="{{ url_for(\'inventory\') }}">إلغاء</a></div></form></section>\n{% if number %}<aside class="action-card"><p class="eyebrow">حالة الرقم</p><h3><span class="badge {{ number.status }}">{{ number.status|status }}</span></h3><p>إخفاء الرقم لا يحذفه؛ يزيله فقط من عرض المستخدمين داخل البوت.</p>{% if number.status == \'available\' %}<form method="post" action="{{ url_for(\'number_action\',number_id=number.id,action=\'hide\') }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="btn soft wide" type="submit">إخفاء من البيع</button></form>{% elif number.status == \'hidden\' %}<form method="post" action="{{ url_for(\'number_action\',number_id=number.id,action=\'show\') }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="btn primary wide" type="submit">إظهار للمستخدمين</button></form>{% endif %}<hr><p class="danger-note">الحذف نهائي من قاعدة البيانات. استخدمه فقط إذا كنت متأكداً.</p><form method="post" action="{{ url_for(\'number_action\',number_id=number.id,action=\'delete\') }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="btn danger wide" type="submit" data-confirm="سيتم حذف الرقم نهائياً. هل تريد المتابعة؟">حذف الرقم نهائياً</button></form></aside>{% endif %}</div>\n<script>const p=document.getElementById(\'platform\'), c=document.querySelector(\'[name=category_id]\'); function categories(){[...c.options].forEach(o=>{o.hidden=o.dataset.platform!==p.value});if(c.selectedOptions[0]?.hidden)c.value=[...c.options].find(o=>!o.hidden)?.value||\'\'}p?.addEventListener(\'change\',categories);categories();</script>\n{% endblock %}\n',
    'reports.html': '{% extends \'base.html\' %}{% block page_title %}التقارير{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">ملخص أعمال البوت</p><h2>التقارير المتقدمة</h2><p class="muted">أرقام مالية وتشغيلية مباشرة من معاملات ومبيعات البوت.</p></div></div><section class="metric-grid"><article class="metric-card success"><div><p>قيمة المبيعات</p><strong>{{ financial.sales|money }}</strong><small>{{ financial.orders }} بيع أو تأجير</small></div></article><article class="metric-card accent"><div><p>حجم التحويلات</p><strong>{{ financial.transfer_volume|money }}</strong><small>تحويلات مكتملة</small></div></article><article class="metric-card gold"><div><p>العمولات المحصلة</p><strong>{{ financial.commission|money }}</strong><small>من التحويلات</small></div></article><article class="metric-card ink"><div><p>التزامات الأرصدة</p><strong>{{ financial.wallets|money }}</strong><small>إجمالي أرصدة المستخدمين</small></div></article></section><section class="two-col equal"><article class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">أداء زمني</p><h3>آخر 14 يوماً</h3></div></div><div class="table-wrap"><table><thead><tr><th>اليوم</th><th>الطلبات</th><th>القيمة</th></tr></thead><tbody>{% for row in daily %}<tr><td>{{ row.day }}</td><td>{{ row.orders }}</td><td><b>{{ row.value|money }}</b></td></tr>{% else %}<tr><td colspan="3" class="empty">لا توجد مبيعات مسجلة بعد.</td></tr>{% endfor %}</tbody></table></div></article><article class="panel"><div class="panel-head"><div><p class="eyebrow">البلدان الأعلى</p><h3>حسب قيمة المبيعات</h3></div></div><div class="ranking-list">{% for row in countries_top %}<div class="rank-row"><span class="rank">{{ loop.index }}</span><div><b>{{ row.label }}</b><small>{{ row.orders }} طلب</small></div><strong>{{ row.value|money }}</strong></div>{% else %}<p class="empty">لا توجد بيانات.</p>{% endfor %}</div></article></section><section class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">الأقسام الأعلى</p><h3>الأداء حسب القسم</h3></div></div><div class="table-wrap"><table><thead><tr><th>القسم</th><th>عدد العمليات</th><th>قيمة المبيعات</th></tr></thead><tbody>{% for row in categories_top %}<tr><td><b>{{ row.label }}</b></td><td>{{ row.orders }}</td><td>{{ row.value|money }}</td></tr>{% else %}<tr><td colspan="3" class="empty">لا توجد بيانات.</td></tr>{% endfor %}</tbody></table></div></section>{% endblock %}\n',
    'session_auth.html': '{% extends \'base.html\' %}\n{% block page_title %}إضافة جلسة Telegram حقيقية{% endblock %}\n{% block content %}\n<div class="page-bar"><div><p class="eyebrow">مصادقة فعلية عبر Telegram</p><h2>إضافة جلسة جديدة</h2><p class="muted">لن يتم حفظ الجلسة إلا بعد نجاح كود Telegram والتحقق بخطوتين إن كان مفعلاً.</p></div><a class="btn soft" href="{{ url_for(\'sessions\') }}">← الجلسات المحفوظة</a></div>\n<div class="form-layout"><section class="panel form-panel"><div class="auth-steps"><span class="active">1. رقم الهاتف</span><span class="{{ \'active\' if pending.phone else \'\' }}">2. كود Telegram</span><span class="{{ \'active\' if pending.code else \'\' }}">3. كلمة مرور 2FA</span></div>\n<form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}">\n{% if not pending.phone %}<input type="hidden" name="action" value="phone"><label>رقم الهاتف بصيغة دولية<input name="phone" required autofocus placeholder="+201001234567"></label><div class="info-note">سيتم إرسال كود تسجيل الدخول إلى تطبيق Telegram الرسمي على هذا الرقم. لا تضع كوداً تجريبياً.</div><button class="btn primary" type="submit">إرسال كود Telegram فعلياً ←</button>\n{% elif not pending.code %}<input type="hidden" name="action" value="code"><label>الكود الذي أرسله Telegram<input name="code" inputmode="numeric" autocomplete="one-time-code" required autofocus placeholder="12345"></label><div class="info-note">أدخل الكود كما وصلك في Telegram. لن يتم حفظ كلمة مرور 2FA في قاعدة البيانات.</div><button class="btn primary" type="submit">تحقق من الكود والمتابعة ←</button>\n{% else %}<input type="hidden" name="action" value="password"><label>كلمة مرور التحقق بخطوتين<input type="password" name="password" autocomplete="current-password" required autofocus></label><div class="info-note">Telegram طلب كلمة مرور التحقق بخطوتين لهذا الحساب. تُستخدم مرة واحدة لإتمام المصادقة ولا تُخزن.</div><button class="btn primary" type="submit">إكمال المصادقة وحفظ الجلسة ←</button>{% endif %}\n</form></section><aside class="action-card"><p class="eyebrow">تنبيه أمني</p><h3>جلسة كاملة الصلاحية</h3><p>ملف Telethon الناتج حساس، وسيُحفظ على نفس الخادم لاستخدامه مع نظام البوت. لا تشاركه أو ترفعه إلى أي جهة خارجية.</p></aside></div>\n{% endblock %}\n',
    'sessions.html': '{% extends \'base.html\' %}\n{% block page_title %}جلسات Telegram{% endblock %}\n{% block content %}\n<div class="page-bar"><div><p class="eyebrow">جلسات مصادق عليها فعلياً</p><h2>جلسات Telegram</h2><p class="muted">هذه الجلسات ناتجة عن كود Telegram و2FA وليست بيانات نصية شكلية.</p></div><a class="btn primary" href="{{ url_for(\'session_new\') }}">+ إضافة جلسة حقيقية</a></div>\n<section class="panel table-panel"><table><thead><tr><th>#</th><th>الحساب</th><th>الهاتف</th><th>Telegram ID</th><th>الحالة</th><th>التاريخ</th><th></th></tr></thead><tbody>{% for row in rows %}<tr><td>{{ row.id }}</td><td><b>{{ row.account_name or \'بلا اسم\' }}</b><small>{% if row.account_username %}@{{ row.account_username }}{% else %}بدون username{% endif %}</small></td><td class="mono">+{{ row.phone }}</td><td class="mono">{{ row.account_id }}</td><td><span class="badge available">مصادق عليها</span></td><td>{{ row.created_at }}</td><td><form method="post" action="{{ url_for(\'session_delete\', session_id=row.id) }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="btn danger" type="submit" data-confirm="سيتم حذف ملف الجلسة نهائياً. هل تريد المتابعة؟">حذف</button></form></td></tr>{% else %}<tr><td colspan="7"><div class="empty-state">لا توجد جلسات. أضف جلسة Telegram ومرّر التحقق الحقيقي أولاً.</div></td></tr>{% endfor %}</tbody></table></section>\n{% endblock %}\n',
    'settings.html': '{% extends \'base.html\' %}{% block page_title %}إعدادات البوت{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">إعدادات حية</p><h2>إعدادات البوت</h2><p class="muted">كل قيمة تُحفظ في <span class="mono">bot_settings</span> ويقرأها البوت في التشغيل.</p></div></div><section class="panel form-panel settings-panel"><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="save"><div class="settings-head"><div><p class="eyebrow">التشغيل</p><h3>التحكم العام</h3></div></div><div class="toggle-grid"><label class="switch-line"><input type="checkbox" name="maintenance_mode" value="1" {{ \'checked\' if toggles.maintenance_mode }}><span class="switch"></span><span><b>وضع الصيانة</b><small>يعرض رسالة الصيانة بدلاً من وظائف البوت.</small></span></label><label class="switch-line"><input type="checkbox" name="captcha_enabled" value="1" {{ \'checked\' if toggles.captcha_enabled }}><span class="switch"></span><span><b>التحقق CAPTCHA</b><small>يطلب تحققاً إضافياً للمستخدمين.</small></span></label><label class="switch-line"><input type="checkbox" name="referrals_enabled" value="1" {{ \'checked\' if toggles.referrals_enabled }}><span class="switch"></span><span><b>نظام الإحالات</b><small>يفعل احتساب مكافآت الدعوات.</small></span></label></div><div class="settings-grid">{% for key,label,kind in settings %}<label class="{{ \'wide-field\' if kind==\'textarea\' else \'\' }}">{{ label }}{% if kind==\'textarea\' %}<textarea name="{{ key }}" rows="4">{{ values[key] }}</textarea>{% else %}<input name="{{ key }}" type="{{ kind }}" step="any" value="{{ values[key] }}">{% endif %}</label>{% endfor %}</div><div class="form-actions"><button class="btn primary" type="submit">حفظ إعدادات البوت</button></div></form></section><section class="split-page"><article class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">أسعار حسب الدولة</p><h3>الأسعار الخاصة</h3></div></div><div class="table-wrap"><table><thead><tr><th>رمز الدولة</th><th>الدولة</th><th>السعر</th><th>المتاح</th><th></th></tr></thead><tbody>{% for row in country_prices %}<tr><td class="mono">{{ row.code }}</td><td>{{ row.name }}</td><td>{{ row.price|money }}</td><td>{{ row.count }}</td><td><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="delete_country_price"><input type="hidden" name="country_code" value="{{ row.code }}"><button class="table-link danger-link" type="submit" data-confirm="حذف السعر الخاص لهذه الدولة؟">حذف</button></form></td></tr>{% else %}<tr><td colspan="5" class="empty">لا توجد أسعار خاصة؛ سيُستخدم السعر العام.</td></tr>{% endfor %}</tbody></table></div></article><aside class="panel form-panel compact"><p class="eyebrow">سعر دولة</p><h3>إضافة أو تعديل</h3><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="add_country_price"><label>ابحث عن الدولة أو الرمز<input id="country-search" type="search" placeholder="مثال: مصر أو +20" oninput="filterCountryOptions(this.value)"></label><label>الدولة<select id="country-select" name="country_code"><option value="">اختر الدولة</option>{% for option in country_options %}<option value="{{ option.code }}">{{ option.name }} ({{ option.code }})</option>{% endfor %}</select></label><label>أو أدخل كود الدولة يدويًا<input name="country_code_manual" placeholder="مثال: +20" pattern="\\+\\d{1,4}"></label><label>السعر بالدولار<input name="country_price" type="number" min="0.001" step="0.001" required placeholder="0.50"></label><button class="btn primary wide" type="submit">حفظ سعر الدولة</button></form><p class="muted">اختر الدولة ثم اكتب سعرها. إذا تركت الاختيار فارغًا، يمكنك استخدام الكود اليدوي مثل +20. هذا السعر يتغلب على السعر العام.</p></aside></section><section class="split-page"><article class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">الاشتراك الإجباري</p><h3>القنوات المطلوبة</h3></div></div><div class="table-wrap"><table><thead><tr><th>القناة</th><th>أضيفت في</th><th></th></tr></thead><tbody>{% for row in channels %}<tr><td class="mono">{{ row.username }}</td><td class="subtle">{{ row.created_at }}</td><td><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="delete_channel"><input type="hidden" name="channel_id" value="{{ row.id }}"><button class="table-link danger-link" type="submit" data-confirm="حذف القناة من الاشتراك الإجباري؟">حذف</button></form></td></tr>{% else %}<tr><td colspan="3" class="empty">لا توجد قنوات مضافة.</td></tr>{% endfor %}</tbody></table></div></article><aside class="panel form-panel compact"><p class="eyebrow">قناة جديدة</p><h3>إضافة قناة</h3><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="add_channel"><label>معرف القناة<input name="channel" required placeholder="@channel"></label><button class="btn primary wide" type="submit">إضافة القناة</button></form></aside></section>{% endblock %}\n',
    'user_detail.html': '{% extends \'base.html\' %}{% block page_title %}ملف المستخدم{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">TELEGRAM ID · {{ user.user_id }}</p><h2>{{ user.first_name or \'مستخدم بلا اسم\' }} <span class="badge {{ \'hidden\' if user.is_banned else \'available\' }}">{{ \'محظور\' if user.is_banned else \'نشط\' }}</span></h2><p class="muted">{{ \'@\'+user.username if user.username else \'لا يوجد اسم مستخدم\' }} · انضم {{ user.created_at }}</p></div><a class="btn soft" href="{{ url_for(\'users\') }}">← العودة للمستخدمين</a></div><section class="metric-grid small-metrics"><article class="metric-card accent"><div><p>الرصيد الحالي</p><strong>{{ user.balance|money }}</strong></div></article><article class="metric-card gold"><div><p>أرباح البائع</p><strong>{{ user.seller_earnings|money }}</strong></div></article><article class="metric-card success"><div><p>عمليات الشراء</p><strong>{{ stats.purchases }}</strong></div></article><article class="metric-card ink"><div><p>إحالات ناجحة</p><strong>{{ stats.referrals }}</strong></div></article></section><div class="form-layout user-layout"><section class="panel form-panel compact"><p class="eyebrow">الرصيد العام</p><h3>تعديل الرصيد العام</h3><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="balance"><label>المبلغ بالدولار<input type="number" min="0.001" step="0.001" name="amount" required></label><div class="form-actions"><button class="btn primary" name="direction" value="add">إضافة رصيد</button><button class="btn soft" name="direction" value="subtract">خصم رصيد</button></div></form></section><section class="panel form-panel compact"><p class="eyebrow">أرباح البائع</p><h3>تعديل رصيد الأرباح</h3><p class="muted">هذا الرصيد منفصل عن رصيد الشراء والتحويلات.</p><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="earnings"><label>مبلغ الأرباح بالدولار<input type="number" min="0.001" step="0.001" name="amount" required></label><div class="form-actions"><button class="btn primary" name="direction" value="add">إضافة أرباح</button><button class="btn soft" name="direction" value="subtract">خصم أرباح</button></div></form></section><aside class="action-card"><p class="eyebrow">حالة الحساب</p><h3>{{ \'فك الحظر\' if user.is_banned else \'حظر المستخدم\' }}</h3><p>{{ \'سيستطيع المستخدم العودة لاستخدام البوت.\' if user.is_banned else \'لن يستطيع المستخدم تنفيذ وظائف البوت حتى يُفك الحظر.\' }}</p><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input type="hidden" name="action" value="ban"><button class="btn {{ \'primary\' if user.is_banned else \'danger\' }} wide" type="submit" data-confirm="هل أنت متأكد من تغيير حالة هذا المستخدم؟">{{ \'فك الحظر\' if user.is_banned else \'حظر المستخدم\' }}</button></form></aside></div><section class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">سجل العمليات</p><h3>آخر العمليات</h3></div><a class="btn soft" href="{{ url_for(\'user_activity\', user_id=user.user_id) }}">عرض كل العمليات ←</a></div><div class="table-wrap"><table><thead><tr><th>العملية</th><th>الوصف</th><th>القيمة</th><th>الحالة</th><th>التاريخ</th></tr></thead><tbody>{% for item in activity %}<tr><td><a class="table-link" href="{{ url_for(\'user_activity_detail\', user_id=user.user_id, kind=item.kind, record_id=item.id) }}">{{ item.activity }}</a></td><td>{{ item.description }}</td><td>{{ item.value|money }}</td><td>{{ item.status }}</td><td class="subtle">{{ item.created_at }}</td></tr>{% else %}<tr><td colspan="5" class="empty">لا يوجد نشاط مسجل لهذا المستخدم.</td></tr>{% endfor %}</tbody></table></div></section>{% endblock %}',
    'user_activity.html': '{% extends \'base.html\' %}{% block page_title %}كل عمليات المستخدم{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">كشف تفصيلي</p><h2>كل عمليات {{ user.first_name or \'المستخدم\' }}</h2><p class="muted">الأيدي: {{ user.user_id }} · يتم تجميع البيانات من جداول الشحن والشراء والتحويلات والإحالات.</p></div><a class="btn soft" href="{{ url_for(\'user_detail\', user_id=user.user_id) }}">← ملف المستخدم</a></div>\n<section class="panel table-panel"><div class="table-wrap"><table><thead><tr><th>العملية</th><th>الوصف</th><th>القيمة</th><th>الحالة</th><th>التاريخ</th><th></th></tr></thead><tbody>{% for item in activities %}<tr><td><b>{{ item.activity }}</b></td><td>{{ item.description }}</td><td>{{ item.value|money }}</td><td>{{ item.status }}</td><td class="subtle">{{ item.created_at }}</td><td><a class="table-link" href="{{ url_for(\'user_activity_detail\', user_id=user.user_id, kind=item.kind, record_id=item.id) }}">التفاصيل ←</a></td></tr>{% else %}<tr><td colspan="6" class="empty">لا توجد عمليات مسجلة.</td></tr>{% endfor %}</tbody></table></div></section>{% endblock %}',
    'user_activity_detail.html': '{% extends \'base.html\' %}{% block page_title %}تفاصيل العملية{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">تفاصيل كاملة</p><h2>{{ summary.activity or \'تفاصيل العملية\' }}</h2><p class="muted">المستخدم: {{ user.first_name or \'غير معروف\' }} · {{ user.user_id }} · {{ summary.created_at or detail.created_at }}</p></div><a class="btn soft" href="{{ url_for(\'user_activity\', user_id=user.user_id) }}">← كل العمليات</a></div>\n<section class="panel"><div class="panel-head"><div><p class="eyebrow">المصدر الأصلي</p><h3>{{ summary.description or \'بيانات العملية\' }}</h3></div><span class="badge available">{{ summary.status or \'مسجلة\' }}</span></div><div class="table-wrap"><table><tbody>{% for key, value in detail.items() %}<tr><th>{{ key }}</th><td class="mono">{{ value if value is not none and value != \'\' else \'—\' }}</td></tr>{% endfor %}</tbody></table></div></section>{% endblock %}',
    'users.html': '{% extends \'base.html\' %}{% block page_title %}إدارة المستخدمين{% endblock %}{% block content %}\n<div class="page-bar"><div><p class="eyebrow">حسابات البوت</p><h2>المستخدمون <span class="count-pill">{{ total }}</span></h2></div></div><form class="filter-bar" method="get"><div class="search-field"><span>⌕</span><input name="q" value="{{ filters.q }}" placeholder="ابحث بالاسم أو @username أو Telegram ID"></div><select name="state"><option value="all">كل الحالات</option><option value="active" {{ \'selected\' if filters.state==\'active\' }}>نشط</option><option value="banned" {{ \'selected\' if filters.state==\'banned\' }}>محظور</option></select><button class="btn dark" type="submit">بحث</button></form><section class="panel table-panel"><div class="table-wrap"><table><thead><tr><th>المستخدم</th><th>Telegram ID</th><th>الرصيد</th><th>أرباح البائع</th><th>الحالة</th><th>تاريخ الانضمام</th><th></th></tr></thead><tbody>{% for row in rows %}<tr><td><b>{{ row.first_name or \'مستخدم بلا اسم\' }}</b><small class="block">{{ \'@\'+row.username if row.username else \'بدون اسم مستخدم\' }}</small></td><td class="mono">{{ row.user_id }}</td><td>{{ row.balance|money }}</td><td>{{ row.seller_earnings|money }}</td><td><span class="badge {{ \'hidden\' if row.is_banned else \'available\' }}">{{ \'محظور\' if row.is_banned else \'نشط\' }}</span></td><td class="subtle">{{ row.created_at }}</td><td><a class="table-link" href="{{ url_for(\'user_detail\',user_id=row.user_id) }}">فتح ←</a></td></tr>{% else %}<tr><td colspan="7" class="empty">لا توجد نتائج.</td></tr>{% endfor %}</tbody></table></div>{% include \'_pagination.html\' %}</section>{% endblock %}\n',    'public_numbers.html': '<!doctype html>\n<html lang="ar" dir="rtl">\n<head>\n<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n<title>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</title>\n<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n<link href="https://fonts.googleapis.com/css2?family=Alexandria:wght@400;500;600;700;800&display=swap" rel="stylesheet">\n<link rel="stylesheet" href="/__inline_style.css">\n<style>\n:root{--navy:#101b35;--navy2:#1c2d54;--blue:#6682ff;--teal:#15b8a6;--gold:#f4a63a;--paper:#f5f7fb;--ink:#14213d;--muted:#71809b;--line:#e5eaf3}\n*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 85% 0,#e9efff 0,transparent 30%),var(--paper);color:var(--ink);font-family:Alexandria,Tahoma,sans-serif}.public-wrap{max-width:1080px;margin:auto;padding:28px 22px 60px}.public-nav{display:flex;align-items:center;justify-content:space-between;margin-bottom:48px}.public-brand{display:flex;align-items:center;gap:12px}.public-brand img{width:48px;height:48px;border-radius:15px;box-shadow:0 10px 22px #6682ff35}.public-brand strong{display:block;font-size:18px;color:var(--navy)}.public-brand small{display:block;color:var(--muted);font-size:10px;margin-top:2px}.nav-pill{background:#fff;border:1px solid var(--line);padding:10px 16px;border-radius:11px;color:#536483;font-size:11px;font-weight:700}.hero{display:grid;grid-template-columns:1.1fr .9fr;gap:34px;align-items:center;margin-bottom:38px}.eyebrow{color:var(--teal);font-size:11px;font-weight:800;letter-spacing:.3px}.hero h1{font-size:clamp(27px,4.5vw,48px);line-height:1.45;margin:10px 0 13px;color:var(--navy)}.hero h1 span{color:var(--blue)}.hero p{color:var(--muted);font-size:13px;line-height:2;max-width:570px}.hero-card{background:linear-gradient(145deg,var(--navy),var(--navy2));border-radius:28px;padding:28px;color:white;box-shadow:0 22px 45px #14213d22;position:relative;overflow:hidden}.hero-card:after{content:"";position:absolute;width:180px;height:180px;border-radius:50%;background:#15b8a633;left:-50px;bottom:-80px}.hero-card img{width:70px;height:70px;border-radius:21px;margin-bottom:22px}.hero-card b{display:block;font-size:25px;color:#fff}.hero-card small{color:#b9c6df;font-size:10px}.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:30px}.stat{background:#fff;border:1px solid var(--line);border-radius:16px;padding:17px 19px;box-shadow:0 8px 22px #1d2f5410}.stat strong{display:block;font-size:22px;color:var(--navy)}.stat span{font-size:10px;color:var(--muted)}.price-box{background:#fff;border:1px solid var(--line);border-radius:23px;overflow:hidden;box-shadow:0 12px 32px #1d2f5410}.box-head{display:flex;justify-content:space-between;align-items:center;padding:22px 25px;border-bottom:1px solid var(--line)}.box-head h2{margin:0;color:var(--navy);font-size:17px}.box-head p{margin:4px 0 0;color:var(--muted);font-size:10px}.badge{background:#e9fbf7;color:#128a78;border-radius:20px;padding:7px 12px;font-size:10px;font-weight:700}.table-wrap{overflow:auto}.price-table{width:100%;border-collapse:collapse;min-width:560px}.price-table th,.price-table td{text-align:right;padding:17px 25px;border-bottom:1px solid #edf0f5}.price-table th{background:#fafbfe;color:#78869e;font-size:10px}.price-table td{color:#263856;font-size:12px}.price-table tr:last-child td{border-bottom:0}.country{display:flex;align-items:center;gap:10px;font-weight:700}.country-icon{width:31px;height:31px;border-radius:10px;display:grid;place-items:center;background:#eef1ff;color:var(--blue);font-weight:800}.code{font-family:monospace;direction:ltr;display:inline-block;color:#63728b}.price{font-size:17px!important;font-weight:800;color:var(--blue)!important}.empty{text-align:center;color:#8b98ab;padding:38px!important}.footer{text-align:center;margin-top:28px;color:#98a5b8;font-size:10px}@media(max-width:720px){.public-wrap{padding:20px 14px 40px}.public-nav{margin-bottom:30px}.nav-pill{display:none}.hero{grid-template-columns:1fr;gap:20px}.hero h1{font-size:30px}.hero-card{padding:23px}.stats{grid-template-columns:1fr 1fr}.stat:last-child{grid-column:span 2}.box-head{padding:18px 16px}.price-table th,.price-table td{padding:14px 16px}}\n</style><style>.public-wrap{max-width:1220px;padding:18px 20px 35px}.public-nav{margin-bottom:22px}.public-brand img{width:40px;height:40px}.hero{grid-template-columns:1fr 280px;gap:22px;margin-bottom:20px}.hero h1{font-size:clamp(24px,3.3vw,36px);margin:5px 0 8px}.hero p{font-size:11px;line-height:1.7}.hero-card{padding:18px;border-radius:20px}.hero-card img{width:48px;height:48px;margin-bottom:8px}.hero-card b{font-size:20px}.stats{gap:10px;margin-bottom:18px}.stat{padding:10px 14px;border-radius:12px}.stat strong{font-size:17px}.price-box{border-radius:16px}.box-head{padding:12px 17px}.box-head h2{font-size:14px}.price-table th,.price-table td{padding:9px 16px;font-size:10px}.price-table td.price{font-size:14px!important}.country-icon{width:25px;height:25px}.footer{margin-top:14px}@media(max-width:720px){.public-wrap{padding:14px 10px 25px}.hero{grid-template-columns:1fr;gap:10px}.hero-card{display:flex;align-items:center;gap:14px}.hero-card img{margin:0}.stats{gap:7px}.stat{padding:8px 10px}.stat strong{font-size:15px}.price-table th,.price-table td{padding:8px 10px}}</style><style>.country-card-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;padding:18px}.country-price-card{position:relative;overflow:hidden;min-height:145px;border-radius:20px;padding:18px 19px;color:#fff;background:linear-gradient(145deg,#101b35,#1c3562);box-shadow:0 12px 24px rgba(16,27,53,.16)}.country-price-card:after{content:"";position:absolute;width:150px;height:150px;border-radius:50%;background:rgba(21,184,166,.14);left:-55px;bottom:-82px}.country-card-top,.country-card-bottom{position:relative;z-index:1;display:flex;align-items:center;justify-content:space-between;gap:8px}.country-card-name{display:flex;align-items:center;gap:8px}.country-card-name strong{font-size:12px}.country-price-card .country-icon{width:28px;height:28px;border-radius:9px;background:rgba(255,255,255,.14);color:#67e3d2;font-size:12px}.country-price-card .code{color:#aebbd4;font-size:11px}.country-card-price{position:relative;z-index:1;margin:18px 0 10px;color:#fff;font-size:24px;font-weight:800;direction:ltr;text-align:right}.country-card-bottom{color:#b9c6df;font-size:9px}.country-card-bottom span:last-child{color:#67e3d2;font-weight:700}.hero-card{min-height:145px}.hero-card b{direction:ltr}.hero-card small{display:block}@media(max-width:900px){.country-card-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:12px}}@media(max-width:560px){.country-card-grid{grid-template-columns:1fr;padding:10px}.country-price-card{min-height:125px}.country-card-price{margin:12px 0 7px;font-size:22px}}</style><style>.flag-frame{display:inline-flex;align-items:center;justify-content:center;overflow:hidden;background:transparent;border:0}.flag-frame img{display:block;width:28px;height:20px;object-fit:cover}.country-price-card{transition:transform .2s ease,box-shadow .2s ease}.country-price-card:hover{transform:translateY(-4px);box-shadow:0 18px 30px rgba(16,27,53,.24)}</style></head>\n<body><main class="public-wrap">\n<nav class="public-nav"><a class="public-brand" href="/"><img src="/__logo.png" alt="شعار 𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><span><strong>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</strong><small>منصة بيع الأرقام الموثوقة</small></span></a><span class="nav-pill">أسعار الدول</span></nav>\n<section class="hero"><div><p class="eyebrow">اختيارك أسهل مع أسعار واضحة</p><h1>اعثر على الرقم المناسب<br><span>بالسعر المناسب</span></h1><p>استعرض أسعار الأرقام حسب الدولة والمنصة في مكان واحد. اختر الدولة المناسبة لك وتعرّف على السعر قبل إتمام طلبك بسهولة.</p></div><div class="hero-card"><img src="/__logo.png" alt="𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><b>{{ general_price|money }}</b><small>السعر العام للرقم</small></div></section>\n<section class="stats"><div class="stat"><strong>{{ country_prices|length }}</strong><span>دولة لها سعر خاص</span></div><div class="stat"><strong>24/7</strong><span>عرض الأسعار</span></div></section>\n<section class="price-box"><header class="box-head"><div><h2>أسعار الأرقام حسب الدولة</h2><p>اختر الدولة المناسبة لك</p></div><span class="badge">متاح الآن</span></header><div class="country-card-grid">{% for row in country_prices %}<article class="country-price-card"><div class="country-card-top"><div class="country-card-name"><span class="country-icon flag-frame">{% if row.flag_iso %}<img src="https://flagcdn.com/{{ row.flag_iso }}.svg" alt="علم {{ row.name }}">{% else %}🌐{% endif %}</span><strong>{{ row.name }}</strong></div><span class="code">{{ row.code }}</span></div><div class="country-card-price">{{ row.price|money }}</div><div class="country-card-bottom"><span>سعر الرقم</span></div></article>{% else %}<div class="empty">لا توجد أسعار خاصة مضافة حاليًا؛ يُستخدم السعر العام لجميع الدول.</div>{% endfor %}</div></section>\n<p class="footer">𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥 — للطلب والاستفسار، تواصل معنا عبر البوت.</p>\n<script>function filterCountryOptions(query){const q=(query||\'\').trim().toLowerCase();const select=document.getElementById(\'country-select\');if(!select)return;let firstVisible=null;Array.from(select.options).forEach((option,index)=>{if(index===0){option.hidden=false;return;}const label=(option.textContent+\' \'+option.value).toLowerCase();const visible=!q||label.includes(q);option.hidden=!visible;if(visible&&!firstVisible)firstVisible=option;});if(q&&firstVisible){select.value=firstVisible.value;}else if(!q){select.value=\'\';}}</script></main></body></html>',

}
INLINE_STYLE = ':root{--navy:#101b35;--navy2:#1a2a4d;--paper:#f5f7fb;--white:#fff;--ink:#14213d;--muted:#72809b;--line:#e8edf5;--blue:#4d6fff;--teal:#15b8a6;--gold:#f4a63a;--red:#e65666;--radius:18px;--shadow:0 12px 34px rgba(29,47,84,.07)}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:Alexandria,Tahoma,sans-serif;font-size:13px;line-height:1.7}a{text-decoration:none;color:inherit}button,input,select,textarea{font:inherit}button{cursor:pointer}.app-shell{min-height:100vh;display:flex}.sidebar{width:258px;background:var(--navy);padding:28px 18px;display:flex;flex-direction:column;flex:none;color:#aebbd4;position:sticky;top:0;height:100vh}.brand{display:flex;align-items:center;gap:11px;color:#fff;margin:0 10px 35px}.brand-mark{width:38px;height:38px;display:grid;place-items:center;border-radius:12px;background:linear-gradient(135deg,#6682ff,#31d3c0);font-weight:800;font-size:17px;box-shadow:0 7px 18px rgba(66,104,255,.35)}.brand-logo{width:42px;height:42px;display:block;border-radius:13px;box-shadow:0 7px 18px rgba(66,104,255,.35)}.brand strong,.brand small{display:block;line-height:1.2}.brand strong{font-size:17px}.brand small{font-size:9px;color:#aebbd4;margin-top:4px}.nav-list{display:grid;gap:5px}.nav-list a{padding:11px 12px;border-radius:10px;display:flex;align-items:center;gap:12px;font-weight:500;transition:.16s ease}.nav-list a i{font-style:normal;color:#8ea0c8;font-size:17px;width:18px;text-align:center}.nav-list a:hover,.nav-list a.active{background:#203258;color:#fff}.nav-list a.active i{color:#67e3d2}.sidebar-footer{border-top:1px solid rgba(255,255,255,.1);margin-top:auto;padding:18px 9px 0;font-size:10px;color:#8ea0c8}.live-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#53d4a5;margin-left:6px}.content{flex:1;min-width:0;padding:0 38px 42px}.topbar{height:97px;display:flex;align-items:center;justify-content:space-between}.header-title p,.eyebrow{font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:#8491aa;font-weight:700;margin:0 0 2px}.header-title h1{font-size:18px;margin:0;letter-spacing:-.5px}.header-actions{display:flex;align-items:center;gap:10px}.user-chip{padding:7px 12px;border-radius:20px;background:#e8ecf4;color:#465578;font-size:11px}.icon-button{border:1px solid var(--line);background:#fff;border-radius:10px;width:34px;height:34px;font-size:18px;color:#687694}.menu-toggle{display:none}.hero-card{background:linear-gradient(105deg,#15254a,#233969);border-radius:var(--radius);padding:26px 30px;min-height:150px;color:#fff;display:flex;align-items:center;justify-content:space-between;position:relative;overflow:hidden;margin-bottom:20px}.hero-card:after{content:"";position:absolute;width:220px;height:220px;border-radius:50%;left:-35px;bottom:-130px;border:35px solid rgba(90,120,220,.14)}.hero-card h2{font-size:21px;letter-spacing:-.8px;margin:3px 0 5px}.hero-card p:not(.eyebrow){margin:0;color:#b8c7e3}.hero-card .eyebrow{color:#74e3d0}.hero-actions{display:flex;gap:8px;position:relative;z-index:1}.btn{display:inline-flex;align-items:center;justify-content:center;gap:9px;border:0;border-radius:10px;padding:10px 15px;font-weight:700;font-size:12px;transition:transform .16s,box-shadow .16s}.btn:hover{transform:translateY(-1px)}.btn:active{transform:scale(.97)}.btn.primary{background:var(--blue);color:#fff;box-shadow:0 7px 18px rgba(77,111,255,.22)}.hero-card .btn.primary{background:#fff;color:var(--navy);box-shadow:none}.btn.soft{background:#edf1f9;color:#364664}.hero-card .btn.soft{background:rgba(255,255,255,.11);color:#fff}.btn.dark{background:var(--navy);color:#fff}.btn.danger{background:#fff0f2;color:#c33b50}.wide{width:100%}.metric-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin-bottom:20px}.metric-card{min-height:124px;background:#fff;border-radius:15px;padding:18px;display:flex;align-items:flex-start;gap:13px;box-shadow:var(--shadow);border:1px solid rgba(235,239,247,.7);position:relative;overflow:hidden}.metric-card:before{content:"";position:absolute;height:3px;left:0;right:0;top:0;background:var(--blue)}.metric-card.success:before{background:var(--teal)}.metric-card.gold:before{background:var(--gold)}.metric-card.ink:before{background:var(--navy)}.metric-icon{width:36px;height:36px;display:grid;place-items:center;border-radius:10px;background:#ebefff;color:var(--blue);font-size:18px;font-weight:800}.success .metric-icon{background:#e5faf5;color:var(--teal)}.gold .metric-icon{background:#fff4de;color:var(--gold)}.ink .metric-icon{background:#edf0f7;color:var(--navy)}.metric-card p{color:var(--muted);font-size:11px;margin:0 0 2px}.metric-card strong{font-size:20px;letter-spacing:-.8px;line-height:1.4;display:block;white-space:nowrap}.metric-card small{font-size:10px;color:#9aa5ba}.two-col{display:grid;grid-template-columns:1.04fr .96fr;gap:18px;margin-bottom:20px}.two-col.equal{grid-template-columns:1fr 1fr}.panel{background:#fff;border:1px solid rgba(235,239,247,.9);box-shadow:var(--shadow);border-radius:var(--radius);padding:20px}.panel-head,.page-bar{display:flex;align-items:flex-start;justify-content:space-between;gap:15px;margin-bottom:15px}.panel-head h3,.page-bar h2{font-size:16px;letter-spacing:-.5px;margin:2px 0}.panel-head a,.table-link{color:var(--blue);font-weight:700;font-size:11px}.stock-list{display:grid;gap:12px}.stock-row{display:grid;grid-template-columns:120px 52px 1fr 55px;align-items:center;gap:9px}.stock-name{display:flex;align-items:center;gap:7px}.platform-dot{width:8px;height:8px;border-radius:50%;display:inline-block;background:var(--blue)}.platform-dot.whatsapp{background:var(--teal)}.stock-row strong{font-size:15px}.stock-row span,.stock-row small{font-size:10px;color:var(--muted)}.progress{height:6px;background:#eef1f7;border-radius:99px;overflow:hidden}.progress i{display:block;height:100%;background:var(--blue);border-radius:99px}.activity-list{display:grid;gap:11px}.activity{display:grid;grid-template-columns:28px 1fr auto;gap:9px;align-items:center}.activity-icon{width:26px;height:26px;border-radius:8px;background:#e5faf5;color:var(--teal);display:grid;place-items:center;font-weight:800}.activity b{font-size:11px}.activity p{margin:0;color:var(--muted);font-size:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:220px}.activity time{font-size:9px;color:#9ca7b9;white-space:nowrap}.table-panel{padding:0}.table-panel .panel-head{padding:20px 20px 0}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;text-align:right}th{background:#f9faff;color:#8995ab;font-size:10px;font-weight:700;white-space:nowrap}th,td{padding:12px 16px;border-bottom:1px solid var(--line)}td{font-size:11px;white-space:nowrap}tr:last-child td{border-bottom:0}.block{display:block;font-size:9px;color:var(--muted);margin-top:1px}.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;direction:ltr;display:inline-block}.subtle{color:#94a0b4;font-size:10px}.badge{font-size:10px;font-weight:700;border-radius:99px;padding:4px 8px;display:inline-block}.badge.available{background:#e3faf2;color:#148a73}.badge.hidden{background:#f4e7eb;color:#ad4c5d}.badge.sold{background:#e8edff;color:#526bd7}.badge.rented,.badge.reserved{background:#fff3dd;color:#b37d20}.platform-tag{font-size:10px;font-weight:700;padding:4px 8px;border-radius:6px;background:#eaf0ff;color:#4965d7}.platform-tag.whatsapp{background:#e3faf3;color:#168d78}.empty{text-align:center;color:#99a5b7;padding:27px!important}.page-bar{margin-bottom:19px}.page-bar h2{font-size:21px}.page-bar .muted{margin:3px 0 0}.count-pill{font-size:11px;background:#e8edff;color:var(--blue);padding:3px 8px;border-radius:99px;vertical-align:3px}.muted{color:var(--muted);font-size:11px}.filter-bar{background:#fff;border-radius:13px;border:1px solid var(--line);padding:9px;display:flex;gap:8px;margin-bottom:18px;box-shadow:0 5px 20px rgba(29,47,84,.035)}.filter-bar select,.filter-bar input{height:37px;border:1px solid var(--line);border-radius:8px;color:var(--ink);background:#fff;padding:0 10px;outline:none}.filter-bar select:focus,.filter-bar input:focus,input:focus,textarea:focus,select:focus{border-color:#98aaff;box-shadow:0 0 0 3px #eef0ff}.search-field{flex:1;display:flex;position:relative}.search-field span{position:absolute;right:11px;top:7px;font-size:18px;color:#91a0b8}.search-field input{width:100%;padding-right:31px}.pagination{display:flex;align-items:center;justify-content:center;gap:15px;padding:17px;font-size:11px}.pagination a{color:var(--blue);font-weight:700}.form-layout{display:grid;grid-template-columns:minmax(0,1fr) 280px;gap:18px;align-items:start}.form-panel{padding:24px}.form-grid,.settings-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}.form-panel label{display:grid;gap:6px;font-size:11px;font-weight:700;color:#4c5a73;margin-bottom:15px}.optional{color:#a1abbd;font-size:9px;font-weight:500}.form-panel input,.form-panel select,.form-panel textarea{border:1px solid #dde4ef;border-radius:9px;background:#fff;padding:10px 11px;color:var(--ink);outline:none;width:100%;font-weight:500;resize:vertical}.form-panel textarea{line-height:1.8}.form-actions{display:flex;gap:9px;margin-top:20px}.action-card{background:#fff;border-radius:var(--radius);border:1px solid var(--line);padding:22px;box-shadow:var(--shadow)}.action-card h3{margin:3px 0 9px}.action-card p{color:var(--muted);font-size:11px;margin:0 0 15px}.action-card hr{border:0;border-top:1px solid var(--line);margin:19px 0}.danger-note{color:#c55d69!important}.split-page{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:18px;align-items:start}.compact h3{font-size:16px;margin-top:2px}.toggle-list,.toggle-grid{display:grid;gap:9px;margin-top:12px}.toggle-grid{grid-template-columns:repeat(3,1fr);margin-bottom:22px}.switch-line{display:flex!important;grid-template-columns:34px 1fr;align-items:center;gap:10px;background:#f8faff;border:1px solid #edf0f5;border-radius:11px;padding:10px!important;margin:0!important;cursor:pointer}.switch-line input{display:none}.switch{width:30px;height:17px;background:#c6cfde;border-radius:99px;position:relative;transition:.16s}.switch:before{content:"";width:13px;height:13px;background:#fff;border-radius:50%;position:absolute;top:2px;right:2px;box-shadow:0 1px 4px #91a0b9;transition:.16s}.switch-line input:checked+.switch{background:var(--teal)}.switch-line input:checked+.switch:before{right:15px}.switch-line b{display:block;font-size:11px}.switch-line small{display:block;font-weight:400;font-size:9px;color:var(--muted);line-height:1.5}.settings-grid{margin-top:17px}.wide-field{grid-column:span 2}.settings-head{border-bottom:1px solid var(--line);padding-bottom:13px}.ranking-list{display:grid;gap:3px}.rank-row{display:grid;grid-template-columns:29px 1fr auto;align-items:center;gap:9px;padding:9px 0;border-bottom:1px solid var(--line)}.rank-row:last-child{border:0}.rank{background:#edf0ff;color:#546ed8;font-weight:800;width:24px;height:24px;display:grid;place-items:center;border-radius:7px}.rank-row b,.rank-row small{display:block}.rank-row small{font-size:9px;color:var(--muted)}.rank-row strong{font-size:11px}.role-pill{font-size:10px;padding:5px 8px;background:#edf1f9;color:#4c5e81;border-radius:6px}.danger-link{border:0;background:none;color:#d05262}.flash-stack{position:fixed;top:18px;left:20px;z-index:10;display:grid;gap:7px;max-width:380px}.flash{background:#fff;border:1px solid var(--line);box-shadow:var(--shadow);border-radius:10px;padding:10px 13px;font-size:11px;display:flex;gap:8px;align-items:center}.flash span{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;background:#e4faf2;color:#148a73;font-weight:800}.flash.error span{background:#fce8eb;color:#c94f60}.error-card{margin:100px auto;max-width:430px;background:#fff;padding:35px;text-align:center;border-radius:var(--radius);box-shadow:var(--shadow)}.error-card>span{display:grid;place-items:center;margin:auto;width:45px;height:45px;border-radius:50%;background:#fff0f2;color:#d35463;font-size:22px;font-weight:800}.error-card h2{margin:10px}.error-card p{color:var(--muted);margin-bottom:20px}.login-page{min-height:100vh;display:grid;grid-template-columns:1.1fr .9fr;background:var(--navy)}.login-copy{color:#fff;padding:70px clamp(30px,8vw,130px);background:radial-gradient(circle at 10% 90%,#254883 0,transparent 34%),linear-gradient(135deg,#101b35,#172953);display:flex;flex-direction:column;justify-content:space-between}.brand.inverse{margin:0}.login-copy h1{font-size:clamp(28px,3.4vw,48px);line-height:1.45;margin:16px 0}.login-copy p:not(.eyebrow){color:#aebbd4;max-width:520px;font-size:14px}.login-copy .eyebrow{color:#6be7d2}.login-points{display:flex;gap:22px;color:#adc0df;font-size:11px}.login-panel{background:#f7f8fc;display:grid;place-items:center;padding:30px}.login-card{background:#fff;width:min(390px,100%);padding:35px;border-radius:20px;box-shadow:0 15px 45px rgba(10,24,56,.1)}.login-card h2{margin:1px 0 3px;font-size:22px}.login-card label{display:grid;gap:6px;color:#4b5a72;font-weight:700;font-size:11px;margin-top:18px}.login-card input{border:1px solid #dfe5ef;border-radius:9px;padding:11px;outline:none}.login-card .btn{margin-top:22px}.login-note{text-align:center;color:#9aa5b8;font-size:9px;margin:14px 0 0}@media(max-width:1050px){.content{padding:0 22px 35px}.metric-grid{grid-template-columns:repeat(2,1fr)}.sidebar{width:215px}.nav-list a{font-size:11px}.stock-row{grid-template-columns:100px 45px 1fr 45px}.toggle-grid{grid-template-columns:1fr}}@media(max-width:760px){.sidebar{position:fixed;z-index:20;right:-270px;width:255px;transition:right .2s}.menu-open .sidebar{right:0}.menu-open:after{content:"";position:fixed;inset:0;background:rgba(10,20,40,.35);z-index:10}.content{padding:0 15px 25px}.menu-toggle{display:block;border:0;background:#fff;border-radius:8px;width:35px;height:35px;font-size:18px}.topbar{height:78px}.header-title p{display:none}.header-title h1{font-size:15px}.user-chip{display:none}.hero-card{padding:22px;display:block}.hero-card h2{font-size:17px}.hero-actions{margin-top:15px}.metric-grid{grid-template-columns:1fr 1fr;gap:10px}.metric-card{min-height:108px;padding:13px}.metric-card strong{font-size:16px}.metric-icon{display:none}.two-col,.two-col.equal,.split-page,.form-layout{grid-template-columns:1fr}.panel{padding:15px}.table-panel{padding:0}.table-panel .panel-head{padding:15px 15px 0}.filter-bar{flex-wrap:wrap}.search-field{flex-basis:100%}.filter-bar select{flex:1;min-width:130px}.form-grid,.settings-grid{grid-template-columns:1fr}.wide-field{grid-column:auto}.topbar .header-actions form{display:block}.login-page{grid-template-columns:1fr}.login-copy{padding:35px;min-height:45vh}.login-copy h1{font-size:27px}.login-points{display:grid;gap:6px}.login-panel{padding:22px}.login-card{padding:26px}.activity time{display:none}.stock-row{grid-template-columns:90px 40px 1fr 39px}.page-bar{align-items:center}.page-bar .muted{display:none}}\n:root{--navy:#101b35;--navy2:#1a2a4d;--paper:#f5f7fb;--white:#fff;--ink:#14213d;--muted:#72809b;--line:#e8edf5;--blue:#4d6fff;--teal:#15b8a6;--gold:#f4a63a;--red:#e65666;--radius:18px;--shadow:0 12px 34px rgba(29,47,84,.07)}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:Alexandria,Tahoma,sans-serif;font-size:13px;line-height:1.7}a{text-decoration:none;color:inherit}button,input,select,textarea{font:inherit}button{cursor:pointer}.app-shell{min-height:100vh;display:flex}.sidebar{width:258px;background:var(--navy);padding:28px 18px;display:flex;flex-direction:column;flex:none;color:#aebbd4;position:sticky;top:0;height:100vh}.brand{display:flex;align-items:center;gap:11px;color:#fff;margin:0 10px 35px}.brand-mark{width:38px;height:38px;display:grid;place-items:center;border-radius:12px;background:linear-gradient(135deg,#6682ff,#31d3c0);font-weight:800;font-size:17px;box-shadow:0 7px 18px rgba(66,104,255,.35)}.brand strong,.brand small{display:block;line-height:1.2}.brand strong{font-size:17px}.brand small{font-size:9px;color:#aebbd4;margin-top:4px}.nav-list{display:grid;gap:5px}.nav-list a{padding:11px 12px;border-radius:10px;display:flex;align-items:center;gap:12px;font-weight:500;transition:.16s ease}.nav-list a i{font-style:normal;color:#8ea0c8;font-size:17px;width:18px;text-align:center}.nav-list a:hover,.nav-list a.active{background:#203258;color:#fff}.nav-list a.active i{color:#67e3d2}.sidebar-footer{border-top:1px solid rgba(255,255,255,.1);margin-top:auto;padding:18px 9px 0;font-size:10px;color:#8ea0c8}.live-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#53d4a5;margin-left:6px}.content{flex:1;min-width:0;padding:0 38px 42px}.topbar{height:97px;display:flex;align-items:center;justify-content:space-between}.header-title p,.eyebrow{font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:#8491aa;font-weight:700;margin:0 0 2px}.header-title h1{font-size:18px;margin:0;letter-spacing:-.5px}.header-actions{display:flex;align-items:center;gap:10px}.user-chip{padding:7px 12px;border-radius:20px;background:#e8ecf4;color:#465578;font-size:11px}.icon-button{border:1px solid var(--line);background:#fff;border-radius:10px;width:34px;height:34px;font-size:18px;color:#687694}.menu-toggle{display:none}.hero-card{background:linear-gradient(105deg,#15254a,#233969);border-radius:var(--radius);padding:26px 30px;min-height:150px;color:#fff;display:flex;align-items:center;justify-content:space-between;position:relative;overflow:hidden;margin-bottom:20px}.hero-card:after{content:"";position:absolute;width:220px;height:220px;border-radius:50%;left:-35px;bottom:-130px;border:35px solid rgba(90,120,220,.14)}.hero-card h2{font-size:21px;letter-spacing:-.8px;margin:3px 0 5px}.hero-card p:not(.eyebrow){margin:0;color:#b8c7e3}.hero-card .eyebrow{color:#74e3d0}.hero-actions{display:flex;gap:8px;position:relative;z-index:1}.btn{display:inline-flex;align-items:center;justify-content:center;gap:9px;border:0;border-radius:10px;padding:10px 15px;font-weight:700;font-size:12px;transition:transform .16s,box-shadow .16s}.btn:hover{transform:translateY(-1px)}.btn:active{transform:scale(.97)}.btn.primary{background:var(--blue);color:#fff;box-shadow:0 7px 18px rgba(77,111,255,.22)}.hero-card .btn.primary{background:#fff;color:var(--navy);box-shadow:none}.btn.soft{background:#edf1f9;color:#364664}.hero-card .btn.soft{background:rgba(255,255,255,.11);color:#fff}.btn.dark{background:var(--navy);color:#fff}.btn.danger{background:#fff0f2;color:#c33b50}.wide{width:100%}.metric-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin-bottom:20px}.metric-card{min-height:124px;background:#fff;border-radius:15px;padding:18px;display:flex;align-items:flex-start;gap:13px;box-shadow:var(--shadow);border:1px solid rgba(235,239,247,.7);position:relative;overflow:hidden}.metric-card:before{content:"";position:absolute;height:3px;left:0;right:0;top:0;background:var(--blue)}.metric-card.success:before{background:var(--teal)}.metric-card.gold:before{background:var(--gold)}.metric-card.ink:before{background:var(--navy)}.metric-icon{width:36px;height:36px;display:grid;place-items:center;border-radius:10px;background:#ebefff;color:var(--blue);font-size:18px;font-weight:800}.success .metric-icon{background:#e5faf5;color:var(--teal)}.gold .metric-icon{background:#fff4de;color:var(--gold)}.ink .metric-icon{background:#edf0f7;color:var(--navy)}.metric-card p{color:var(--muted);font-size:11px;margin:0 0 2px}.metric-card strong{font-size:20px;letter-spacing:-.8px;line-height:1.4;display:block;white-space:nowrap}.metric-card small{font-size:10px;color:#9aa5ba}.two-col{display:grid;grid-template-columns:1.04fr .96fr;gap:18px;margin-bottom:20px}.two-col.equal{grid-template-columns:1fr 1fr}.panel{background:#fff;border:1px solid rgba(235,239,247,.9);box-shadow:var(--shadow);border-radius:var(--radius);padding:20px}.panel-head,.page-bar{display:flex;align-items:flex-start;justify-content:space-between;gap:15px;margin-bottom:15px}.panel-head h3,.page-bar h2{font-size:16px;letter-spacing:-.5px;margin:2px 0}.panel-head a,.table-link{color:var(--blue);font-weight:700;font-size:11px}.stock-list{display:grid;gap:12px}.stock-row{display:grid;grid-template-columns:120px 52px 1fr 55px;align-items:center;gap:9px}.stock-name{display:flex;align-items:center;gap:7px}.platform-dot{width:8px;height:8px;border-radius:50%;display:inline-block;background:var(--blue)}.platform-dot.whatsapp{background:var(--teal)}.stock-row strong{font-size:15px}.stock-row span,.stock-row small{font-size:10px;color:var(--muted)}.progress{height:6px;background:#eef1f7;border-radius:99px;overflow:hidden}.progress i{display:block;height:100%;background:var(--blue);border-radius:99px}.activity-list{display:grid;gap:11px}.activity{display:grid;grid-template-columns:28px 1fr auto;gap:9px;align-items:center}.activity-icon{width:26px;height:26px;border-radius:8px;background:#e5faf5;color:var(--teal);display:grid;place-items:center;font-weight:800}.activity b{font-size:11px}.activity p{margin:0;color:var(--muted);font-size:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:220px}.activity time{font-size:9px;color:#9ca7b9;white-space:nowrap}.table-panel{padding:0}.table-panel .panel-head{padding:20px 20px 0}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;text-align:right}th{background:#f9faff;color:#8995ab;font-size:10px;font-weight:700;white-space:nowrap}th,td{padding:12px 16px;border-bottom:1px solid var(--line)}td{font-size:11px;white-space:nowrap}tr:last-child td{border-bottom:0}.block{display:block;font-size:9px;color:var(--muted);margin-top:1px}.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;direction:ltr;display:inline-block}.subtle{color:#94a0b4;font-size:10px}.badge{font-size:10px;font-weight:700;border-radius:99px;padding:4px 8px;display:inline-block}.badge.available{background:#e3faf2;color:#148a73}.badge.hidden{background:#f4e7eb;color:#ad4c5d}.badge.sold{background:#e8edff;color:#526bd7}.badge.rented,.badge.reserved{background:#fff3dd;color:#b37d20}.platform-tag{font-size:10px;font-weight:700;padding:4px 8px;border-radius:6px;background:#eaf0ff;color:#4965d7}.platform-tag.whatsapp{background:#e3faf3;color:#168d78}.empty{text-align:center;color:#99a5b7;padding:27px!important}.page-bar{margin-bottom:19px}.page-bar h2{font-size:21px}.page-bar .muted{margin:3px 0 0}.count-pill{font-size:11px;background:#e8edff;color:var(--blue);padding:3px 8px;border-radius:99px;vertical-align:3px}.muted{color:var(--muted);font-size:11px}.filter-bar{background:#fff;border-radius:13px;border:1px solid var(--line);padding:9px;display:flex;gap:8px;margin-bottom:18px;box-shadow:0 5px 20px rgba(29,47,84,.035)}.filter-bar select,.filter-bar input{height:37px;border:1px solid var(--line);border-radius:8px;color:var(--ink);background:#fff;padding:0 10px;outline:none}.filter-bar select:focus,.filter-bar input:focus,input:focus,textarea:focus,select:focus{border-color:#98aaff;box-shadow:0 0 0 3px #eef0ff}.search-field{flex:1;display:flex;position:relative}.search-field span{position:absolute;right:11px;top:7px;font-size:18px;color:#91a0b8}.search-field input{width:100%;padding-right:31px}.pagination{display:flex;align-items:center;justify-content:center;gap:15px;padding:17px;font-size:11px}.pagination a{color:var(--blue);font-weight:700}.form-layout{display:grid;grid-template-columns:minmax(0,1fr) 280px;gap:18px;align-items:start}.form-panel{padding:24px}.form-grid,.settings-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}.form-panel label{display:grid;gap:6px;font-size:11px;font-weight:700;color:#4c5a73;margin-bottom:15px}.optional{color:#a1abbd;font-size:9px;font-weight:500}.form-panel input,.form-panel select,.form-panel textarea{border:1px solid #dde4ef;border-radius:9px;background:#fff;padding:10px 11px;color:var(--ink);outline:none;width:100%;font-weight:500;resize:vertical}.form-panel textarea{line-height:1.8}.form-actions{display:flex;gap:9px;margin-top:20px}.action-card{background:#fff;border-radius:var(--radius);border:1px solid var(--line);padding:22px;box-shadow:var(--shadow)}.action-card h3{margin:3px 0 9px}.action-card p{color:var(--muted);font-size:11px;margin:0 0 15px}.action-card hr{border:0;border-top:1px solid var(--line);margin:19px 0}.danger-note{color:#c55d69!important}.split-page{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:18px;align-items:start}.compact h3{font-size:16px;margin-top:2px}.toggle-list,.toggle-grid{display:grid;gap:9px;margin-top:12px}.toggle-grid{grid-template-columns:repeat(3,1fr);margin-bottom:22px}.switch-line{display:flex!important;grid-template-columns:34px 1fr;align-items:center;gap:10px;background:#f8faff;border:1px solid #edf0f5;border-radius:11px;padding:10px!important;margin:0!important;cursor:pointer}.switch-line input{display:none}.switch{width:30px;height:17px;background:#c6cfde;border-radius:99px;position:relative;transition:.16s}.switch:before{content:"";width:13px;height:13px;background:#fff;border-radius:50%;position:absolute;top:2px;right:2px;box-shadow:0 1px 4px #91a0b9;transition:.16s}.switch-line input:checked+.switch{background:var(--teal)}.switch-line input:checked+.switch:before{right:15px}.switch-line b{display:block;font-size:11px}.switch-line small{display:block;font-weight:400;font-size:9px;color:var(--muted);line-height:1.5}.settings-grid{margin-top:17px}.wide-field{grid-column:span 2}.settings-head{border-bottom:1px solid var(--line);padding-bottom:13px}.ranking-list{display:grid;gap:3px}.rank-row{display:grid;grid-template-columns:29px 1fr auto;align-items:center;gap:9px;padding:9px 0;border-bottom:1px solid var(--line)}.rank-row:last-child{border:0}.rank{background:#edf0ff;color:#546ed8;font-weight:800;width:24px;height:24px;display:grid;place-items:center;border-radius:7px}.rank-row b,.rank-row small{display:block}.rank-row small{font-size:9px;color:var(--muted)}.rank-row strong{font-size:11px}.role-pill{font-size:10px;padding:5px 8px;background:#edf1f9;color:#4c5e81;border-radius:6px}.danger-link{border:0;background:none;color:#d05262}.flash-stack{position:fixed;top:18px;left:20px;z-index:10;display:grid;gap:7px;max-width:380px}.flash{background:#fff;border:1px solid var(--line);box-shadow:var(--shadow);border-radius:10px;padding:10px 13px;font-size:11px;display:flex;gap:8px;align-items:center}.flash span{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;background:#e4faf2;color:#148a73;font-weight:800}.flash.error span{background:#fce8eb;color:#c94f60}.error-card{margin:100px auto;max-width:430px;background:#fff;padding:35px;text-align:center;border-radius:var(--radius);box-shadow:var(--shadow)}.error-card>span{display:grid;place-items:center;margin:auto;width:45px;height:45px;border-radius:50%;background:#fff0f2;color:#d35463;font-size:22px;font-weight:800}.error-card h2{margin:10px}.error-card p{color:var(--muted);margin-bottom:20px}.login-page{min-height:100vh;display:grid;grid-template-columns:1.1fr .9fr;background:var(--navy)}.login-copy{color:#fff;padding:70px clamp(30px,8vw,130px);background:radial-gradient(circle at 10% 90%,#254883 0,transparent 34%),linear-gradient(135deg,#101b35,#172953);display:flex;flex-direction:column;justify-content:space-between}.brand.inverse{margin:0}.login-copy h1{font-size:clamp(28px,3.4vw,48px);line-height:1.45;margin:16px 0}.login-copy p:not(.eyebrow){color:#aebbd4;max-width:520px;font-size:14px}.login-copy .eyebrow{color:#6be7d2}.login-points{display:flex;gap:22px;color:#adc0df;font-size:11px}.login-panel{background:#f7f8fc;display:grid;place-items:center;padding:30px}.login-card{background:#fff;width:min(390px,100%);padding:35px;border-radius:20px;box-shadow:0 15px 45px rgba(10,24,56,.1)}.login-card h2{margin:1px 0 3px;font-size:22px}.login-card label{display:grid;gap:6px;color:#4b5a72;font-weight:700;font-size:11px;margin-top:18px}.login-card input{border:1px solid #dfe5ef;border-radius:9px;padding:11px;outline:none}.login-card .btn{margin-top:22px}.login-note{text-align:center;color:#9aa5b8;font-size:9px;margin:14px 0 0}@media(max-width:1050px){.content{padding:0 22px 35px}.metric-grid{grid-template-columns:repeat(2,1fr)}.sidebar{width:215px}.nav-list a{font-size:11px}.stock-row{grid-template-columns:100px 45px 1fr 45px}.toggle-grid{grid-template-columns:1fr}}@media(max-width:760px){.sidebar{position:fixed;z-index:20;right:-270px;width:255px;transition:right .2s}.menu-open .sidebar{right:0}.menu-open:after{content:"";position:fixed;inset:0;background:rgba(10,20,40,.35);z-index:10}.content{padding:0 15px 25px}.menu-toggle{display:block;border:0;background:#fff;border-radius:8px;width:35px;height:35px;font-size:18px}.topbar{height:78px}.header-title p{display:none}.header-title h1{font-size:15px}.user-chip{display:none}.hero-card{padding:22px;display:block}.hero-card h2{font-size:17px}.hero-actions{margin-top:15px}.metric-grid{grid-template-columns:1fr 1fr;gap:10px}.metric-card{min-height:108px;padding:13px}.metric-card strong{font-size:16px}.metric-icon{display:none}.two-col,.two-col.equal,.split-page,.form-layout{grid-template-columns:1fr}.panel{padding:15px}.table-panel{padding:0}.table-panel .panel-head{padding:15px 15px 0}.filter-bar{flex-wrap:wrap}.search-field{flex-basis:100%}.filter-bar select{flex:1;min-width:130px}.form-grid,.settings-grid{grid-template-columns:1fr}.wide-field{grid-column:auto}.topbar .header-actions form{display:block}.login-page{grid-template-columns:1fr}.login-copy{padding:35px;min-height:45vh}.login-copy h1{font-size:27px}.login-points{display:grid;gap:6px}.login-panel{padding:22px}.login-card{padding:26px}.activity time{display:none}.stock-row{grid-template-columns:90px 40px 1fr 39px}.page-bar{align-items:center}.page-bar .muted{display:none}}\n:root{--navy:#101b35;--navy2:#1a2a4d;--paper:#f5f7fb;--white:#fff;--ink:#14213d;--muted:#72809b;--line:#e8edf5;--blue:#4d6fff;--teal:#15b8a6;--gold:#f4a63a;--red:#e65666;--radius:18px;--shadow:0 12px 34px rgba(29,47,84,.07)}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:Alexandria,Tahoma,sans-serif;font-size:13px;line-height:1.7}a{text-decoration:none;color:inherit}button,input,select,textarea{font:inherit}button{cursor:pointer}.app-shell{min-height:100vh;display:flex}.sidebar{width:258px;background:var(--navy);padding:28px 18px;display:flex;flex-direction:column;flex:none;color:#aebbd4;position:sticky;top:0;height:100vh}.brand{display:flex;align-items:center;gap:11px;color:#fff;margin:0 10px 35px}.brand-mark{width:38px;height:38px;display:grid;place-items:center;border-radius:12px;background:linear-gradient(135deg,#6682ff,#31d3c0);font-weight:800;font-size:17px;box-shadow:0 7px 18px rgba(66,104,255,.35)}.brand strong,.brand small{display:block;line-height:1.2}.brand strong{font-size:17px}.brand small{font-size:9px;color:#aebbd4;margin-top:4px}.nav-list{display:grid;gap:5px}.nav-list a{padding:11px 12px;border-radius:10px;display:flex;align-items:center;gap:12px;font-weight:500;transition:.16s ease}.nav-list a i{font-style:normal;color:#8ea0c8;font-size:17px;width:18px;text-align:center}.nav-list a:hover,.nav-list a.active{background:#203258;color:#fff}.nav-list a.active i{color:#67e3d2}.sidebar-footer{border-top:1px solid rgba(255,255,255,.1);margin-top:auto;padding:18px 9px 0;font-size:10px;color:#8ea0c8}.live-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#53d4a5;margin-left:6px}.content{flex:1;min-width:0;padding:0 38px 42px}.topbar{height:97px;display:flex;align-items:center;justify-content:space-between}.header-title p,.eyebrow{font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:#8491aa;font-weight:700;margin:0 0 2px}.header-title h1{font-size:18px;margin:0;letter-spacing:-.5px}.header-actions{display:flex;align-items:center;gap:10px}.user-chip{padding:7px 12px;border-radius:20px;background:#e8ecf4;color:#465578;font-size:11px}.icon-button{border:1px solid var(--line);background:#fff;border-radius:10px;width:34px;height:34px;font-size:18px;color:#687694}.menu-toggle{display:none}.hero-card{background:linear-gradient(105deg,#15254a,#233969);border-radius:var(--radius);padding:26px 30px;min-height:150px;color:#fff;display:flex;align-items:center;justify-content:space-between;position:relative;overflow:hidden;margin-bottom:20px}.hero-card:after{content:"";position:absolute;width:220px;height:220px;border-radius:50%;left:-35px;bottom:-130px;border:35px solid rgba(90,120,220,.14)}.hero-card h2{font-size:21px;letter-spacing:-.8px;margin:3px 0 5px}.hero-card p:not(.eyebrow){margin:0;color:#b8c7e3}.hero-card .eyebrow{color:#74e3d0}.hero-actions{display:flex;gap:8px;position:relative;z-index:1}.btn{display:inline-flex;align-items:center;justify-content:center;gap:9px;border:0;border-radius:10px;padding:10px 15px;font-weight:700;font-size:12px;transition:transform .16s,box-shadow .16s}.btn:hover{transform:translateY(-1px)}.btn:active{transform:scale(.97)}.btn.primary{background:var(--blue);color:#fff;box-shadow:0 7px 18px rgba(77,111,255,.22)}.hero-card .btn.primary{background:#fff;color:var(--navy);box-shadow:none}.btn.soft{background:#edf1f9;color:#364664}.hero-card .btn.soft{background:rgba(255,255,255,.11);color:#fff}.btn.dark{background:var(--navy);color:#fff}.btn.danger{background:#fff0f2;color:#c33b50}.wide{width:100%}.metric-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin-bottom:20px}.metric-card{min-height:124px;background:#fff;border-radius:15px;padding:18px;display:flex;align-items:flex-start;gap:13px;box-shadow:var(--shadow);border:1px solid rgba(235,239,247,.7);position:relative;overflow:hidden}.metric-card:before{content:"";position:absolute;height:3px;left:0;right:0;top:0;background:var(--blue)}.metric-card.success:before{background:var(--teal)}.metric-card.gold:before{background:var(--gold)}.metric-card.ink:before{background:var(--navy)}.metric-icon{width:36px;height:36px;display:grid;place-items:center;border-radius:10px;background:#ebefff;color:var(--blue);font-size:18px;font-weight:800}.success .metric-icon{background:#e5faf5;color:var(--teal)}.gold .metric-icon{background:#fff4de;color:var(--gold)}.ink .metric-icon{background:#edf0f7;color:var(--navy)}.metric-card p{color:var(--muted);font-size:11px;margin:0 0 2px}.metric-card strong{font-size:20px;letter-spacing:-.8px;line-height:1.4;display:block;white-space:nowrap}.metric-card small{font-size:10px;color:#9aa5ba}.two-col{display:grid;grid-template-columns:1.04fr .96fr;gap:18px;margin-bottom:20px}.two-col.equal{grid-template-columns:1fr 1fr}.panel{background:#fff;border:1px solid rgba(235,239,247,.9);box-shadow:var(--shadow);border-radius:var(--radius);padding:20px}.panel-head,.page-bar{display:flex;align-items:flex-start;justify-content:space-between;gap:15px;margin-bottom:15px}.panel-head h3,.page-bar h2{font-size:16px;letter-spacing:-.5px;margin:2px 0}.panel-head a,.table-link{color:var(--blue);font-weight:700;font-size:11px}.stock-list{display:grid;gap:12px}.stock-row{display:grid;grid-template-columns:120px 52px 1fr 55px;align-items:center;gap:9px}.stock-name{display:flex;align-items:center;gap:7px}.platform-dot{width:8px;height:8px;border-radius:50%;display:inline-block;background:var(--blue)}.platform-dot.whatsapp{background:var(--teal)}.stock-row strong{font-size:15px}.stock-row span,.stock-row small{font-size:10px;color:var(--muted)}.progress{height:6px;background:#eef1f7;border-radius:99px;overflow:hidden}.progress i{display:block;height:100%;background:var(--blue);border-radius:99px}.activity-list{display:grid;gap:11px}.activity{display:grid;grid-template-columns:28px 1fr auto;gap:9px;align-items:center}.activity-icon{width:26px;height:26px;border-radius:8px;background:#e5faf5;color:var(--teal);display:grid;place-items:center;font-weight:800}.activity b{font-size:11px}.activity p{margin:0;color:var(--muted);font-size:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:220px}.activity time{font-size:9px;color:#9ca7b9;white-space:nowrap}.table-panel{padding:0}.table-panel .panel-head{padding:20px 20px 0}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;text-align:right}th{background:#f9faff;color:#8995ab;font-size:10px;font-weight:700;white-space:nowrap}th,td{padding:12px 16px;border-bottom:1px solid var(--line)}td{font-size:11px;white-space:nowrap}tr:last-child td{border-bottom:0}.block{display:block;font-size:9px;color:var(--muted);margin-top:1px}.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;direction:ltr;display:inline-block}.subtle{color:#94a0b4;font-size:10px}.badge{font-size:10px;font-weight:700;border-radius:99px;padding:4px 8px;display:inline-block}.badge.available{background:#e3faf2;color:#148a73}.badge.hidden{background:#f4e7eb;color:#ad4c5d}.badge.sold{background:#e8edff;color:#526bd7}.badge.rented,.badge.reserved{background:#fff3dd;color:#b37d20}.platform-tag{font-size:10px;font-weight:700;padding:4px 8px;border-radius:6px;background:#eaf0ff;color:#4965d7}.platform-tag.whatsapp{background:#e3faf3;color:#168d78}.empty{text-align:center;color:#99a5b7;padding:27px!important}.page-bar{margin-bottom:19px}.page-bar h2{font-size:21px}.page-bar .muted{margin:3px 0 0}.count-pill{font-size:11px;background:#e8edff;color:var(--blue);padding:3px 8px;border-radius:99px;vertical-align:3px}.muted{color:var(--muted);font-size:11px}.filter-bar{background:#fff;border-radius:13px;border:1px solid var(--line);padding:9px;display:flex;gap:8px;margin-bottom:18px;box-shadow:0 5px 20px rgba(29,47,84,.035)}.filter-bar select,.filter-bar input{height:37px;border:1px solid var(--line);border-radius:8px;color:var(--ink);background:#fff;padding:0 10px;outline:none}.filter-bar select:focus,.filter-bar input:focus,input:focus,textarea:focus,select:focus{border-color:#98aaff;box-shadow:0 0 0 3px #eef0ff}.search-field{flex:1;display:flex;position:relative}.search-field span{position:absolute;right:11px;top:7px;font-size:18px;color:#91a0b8}.search-field input{width:100%;padding-right:31px}.pagination{display:flex;align-items:center;justify-content:center;gap:15px;padding:17px;font-size:11px}.pagination a{color:var(--blue);font-weight:700}.form-layout{display:grid;grid-template-columns:minmax(0,1fr) 280px;gap:18px;align-items:start}.form-panel{padding:24px}.form-grid,.settings-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}.form-panel label{display:grid;gap:6px;font-size:11px;font-weight:700;color:#4c5a73;margin-bottom:15px}.optional{color:#a1abbd;font-size:9px;font-weight:500}.form-panel input,.form-panel select,.form-panel textarea{border:1px solid #dde4ef;border-radius:9px;background:#fff;padding:10px 11px;color:var(--ink);outline:none;width:100%;font-weight:500;resize:vertical}.form-panel textarea{line-height:1.8}.form-actions{display:flex;gap:9px;margin-top:20px}.action-card{background:#fff;border-radius:var(--radius);border:1px solid var(--line);padding:22px;box-shadow:var(--shadow)}.action-card h3{margin:3px 0 9px}.action-card p{color:var(--muted);font-size:11px;margin:0 0 15px}.action-card hr{border:0;border-top:1px solid var(--line);margin:19px 0}.danger-note{color:#c55d69!important}.split-page{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:18px;align-items:start}.compact h3{font-size:16px;margin-top:2px}.toggle-list,.toggle-grid{display:grid;gap:9px;margin-top:12px}.toggle-grid{grid-template-columns:repeat(3,1fr);margin-bottom:22px}.switch-line{display:flex!important;grid-template-columns:34px 1fr;align-items:center;gap:10px;background:#f8faff;border:1px solid #edf0f5;border-radius:11px;padding:10px!important;margin:0!important;cursor:pointer}.switch-line input{display:none}.switch{width:30px;height:17px;background:#c6cfde;border-radius:99px;position:relative;transition:.16s}.switch:before{content:"";width:13px;height:13px;background:#fff;border-radius:50%;position:absolute;top:2px;right:2px;box-shadow:0 1px 4px #91a0b9;transition:.16s}.switch-line input:checked+.switch{background:var(--teal)}.switch-line input:checked+.switch:before{right:15px}.switch-line b{display:block;font-size:11px}.switch-line small{display:block;font-weight:400;font-size:9px;color:var(--muted);line-height:1.5}.settings-grid{margin-top:17px}.wide-field{grid-column:span 2}.settings-head{border-bottom:1px solid var(--line);padding-bottom:13px}.ranking-list{display:grid;gap:3px}.rank-row{display:grid;grid-template-columns:29px 1fr auto;align-items:center;gap:9px;padding:9px 0;border-bottom:1px solid var(--line)}.rank-row:last-child{border:0}.rank{background:#edf0ff;color:#546ed8;font-weight:800;width:24px;height:24px;display:grid;place-items:center;border-radius:7px}.rank-row b,.rank-row small{display:block}.rank-row small{font-size:9px;color:var(--muted)}.rank-row strong{font-size:11px}.role-pill{font-size:10px;padding:5px 8px;background:#edf1f9;color:#4c5e81;border-radius:6px}.danger-link{border:0;background:none;color:#d05262}.flash-stack{position:fixed;top:18px;left:20px;z-index:10;display:grid;gap:7px;max-width:380px}.flash{background:#fff;border:1px solid var(--line);box-shadow:var(--shadow);border-radius:10px;padding:10px 13px;font-size:11px;display:flex;gap:8px;align-items:center}.flash span{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;background:#e4faf2;color:#148a73;font-weight:800}.flash.error span{background:#fce8eb;color:#c94f60}.error-card{margin:100px auto;max-width:430px;background:#fff;padding:35px;text-align:center;border-radius:var(--radius);box-shadow:var(--shadow)}.error-card>span{display:grid;place-items:center;margin:auto;width:45px;height:45px;border-radius:50%;background:#fff0f2;color:#d35463;font-size:22px;font-weight:800}.error-card h2{margin:10px}.error-card p{color:var(--muted);margin-bottom:20px}.login-page{min-height:100vh;display:grid;grid-template-columns:1.1fr .9fr;background:var(--navy)}.login-copy{color:#fff;padding:70px clamp(30px,8vw,130px);background:radial-gradient(circle at 10% 90%,#254883 0,transparent 34%),linear-gradient(135deg,#101b35,#172953);display:flex;flex-direction:column;justify-content:space-between}.brand.inverse{margin:0}.login-copy h1{font-size:clamp(28px,3.4vw,48px);line-height:1.45;margin:16px 0}.login-copy p:not(.eyebrow){color:#aebbd4;max-width:520px;font-size:14px}.login-copy .eyebrow{color:#6be7d2}.login-points{display:flex;gap:22px;color:#adc0df;font-size:11px}.login-panel{background:#f7f8fc;display:grid;place-items:center;padding:30px}.login-card{background:#fff;width:min(390px,100%);padding:35px;border-radius:20px;box-shadow:0 15px 45px rgba(10,24,56,.1)}.login-card h2{margin:1px 0 3px;font-size:22px}.login-card label{display:grid;gap:6px;color:#4b5a72;font-weight:700;font-size:11px;margin-top:18px}.login-card input{border:1px solid #dfe5ef;border-radius:9px;padding:11px;outline:none}.login-card .btn{margin-top:22px}.login-note{text-align:center;color:#9aa5b8;font-size:9px;margin:14px 0 0}@media(max-width:1050px){.content{padding:0 22px 35px}.metric-grid{grid-template-columns:repeat(2,1fr)}.sidebar{width:215px}.nav-list a{font-size:11px}.stock-row{grid-template-columns:100px 45px 1fr 45px}.toggle-grid{grid-template-columns:1fr}}@media(max-width:760px){.sidebar{position:fixed;z-index:20;right:-270px;width:255px;transition:right .2s}.menu-open .sidebar{right:0}.menu-open:after{content:"";position:fixed;inset:0;background:rgba(10,20,40,.35);z-index:10}.content{padding:0 15px 25px}.menu-toggle{display:block;border:0;background:#fff;border-radius:8px;width:35px;height:35px;font-size:18px}.topbar{height:78px}.header-title p{display:none}.header-title h1{font-size:15px}.user-chip{display:none}.hero-card{padding:22px;display:block}.hero-card h2{font-size:17px}.hero-actions{margin-top:15px}.metric-grid{grid-template-columns:1fr 1fr;gap:10px}.metric-card{min-height:108px;padding:13px}.metric-card strong{font-size:16px}.metric-icon{display:none}.two-col,.two-col.equal,.split-page,.form-layout{grid-template-columns:1fr}.panel{padding:15px}.table-panel{padding:0}.table-panel .panel-head{padding:15px 15px 0}.filter-bar{flex-wrap:wrap}.search-field{flex-basis:100%}.filter-bar select{flex:1;min-width:130px}.form-grid,.settings-grid{grid-template-columns:1fr}.wide-field{grid-column:auto}.topbar .header-actions form{display:block}.login-page{grid-template-columns:1fr}.login-copy{padding:35px;min-height:45vh}.login-copy h1{font-size:27px}.login-points{display:grid;gap:6px}.login-panel{padding:22px}.login-card{padding:26px}.activity time{display:none}.stock-row{grid-template-columns:90px 40px 1fr 39px}.page-bar{align-items:center}.page-bar .muted{display:none}}\n.auth-steps{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 22px}.auth-steps span{padding:8px 10px;border-radius:9px;background:#f1f4f9;color:#9aa7ba;font-size:10px}.auth-steps span.active{background:#e8efff;color:#526dff;font-weight:700}.info-note{margin:12px 0 18px;padding:12px 14px;border-radius:10px;background:#eef8ff;color:#60728e;font-size:10px;line-height:1.8}.table-panel{overflow:auto}.table-panel table{min-width:760px}.table-panel td small{display:block;color:#98a5b8;font-size:10px;margin-top:4px}\n'
app.jinja_loader = DictLoader(INLINE_TEMPLATES)

SITE_REFRESH_CSS = '\n:root{--paper:#f4f7fc;--line:#e1e8f2;--shadow:0 14px 38px rgba(23,43,79,.075);--radius:20px}\nbody{background:linear-gradient(145deg,#f8faff 0%,#f2f6fc 55%,#eef3fa 100%)}\n.app-shell{background:transparent}\n.sidebar{background:linear-gradient(180deg,#101b35 0%,#13284b 100%);box-shadow:8px 0 28px rgba(13,28,57,.08);z-index:40}\n.brand-logo{object-fit:cover;background:#fff}\n.nav-list{gap:7px}\n.nav-list a{min-height:44px;border:1px solid transparent;transition:background .18s ease,border-color .18s ease,transform .18s ease}\n.nav-list a:hover{transform:translateX(-2px);border-color:rgba(255,255,255,.08)}\n.nav-list a.active{background:linear-gradient(100deg,#293d69,#203258);box-shadow:inset -3px 0 #67e3d2}\n.content{padding-inline:clamp(20px,3vw,46px);padding-bottom:48px}\n.topbar{min-height:88px}\n.header-title h1{font-size:clamp(20px,2vw,26px);letter-spacing:-.35px}\n.user-chip{border:1px solid #e1e8f2;background:rgba(255,255,255,.82);box-shadow:0 4px 12px rgba(29,47,84,.04)}\n.hero-card{border:1px solid rgba(255,255,255,.12);border-radius:24px;box-shadow:0 20px 45px rgba(16,27,53,.15);padding:clamp(22px,3vw,34px)}\n.hero-card h2{font-size:clamp(22px,2.4vw,31px);line-height:1.45}\n.metric-grid{gap:16px}\n.metric-card,.panel,.table-panel,.form-panel,.action-card{border:1px solid rgba(222,231,243,.92);border-radius:20px;box-shadow:var(--shadow);transition:box-shadow .18s ease,transform .18s ease}\n.metric-card{min-width:0;padding:20px;background:linear-gradient(155deg,#fff,#fbfcff)}\n.metric-card:hover{transform:translateY(-2px);box-shadow:0 18px 42px rgba(29,47,84,.11)}\n.metric-card strong{overflow-wrap:anywhere}\n.panel,.table-panel,.form-panel,.action-card{background:rgba(255,255,255,.96)}\n.panel{padding:21px}\n.panel-head{padding-bottom:13px;border-bottom:1px solid #edf1f6;margin-bottom:15px}\n.page-bar{position:relative;overflow:hidden;margin:0 0 20px;padding:22px 26px;border:1px solid #e1e8f2;border-radius:22px;background:radial-gradient(circle at 4% 0,#e9efff 0,transparent 42%),linear-gradient(135deg,#fff,#f7f9ff 70%,#effaf8);box-shadow:var(--shadow)}\n.page-bar h2{font-size:clamp(22px,2.6vw,30px);letter-spacing:-.4px}\n.page-bar .muted{max-width:780px;line-height:1.8}\n.table-panel{overflow:hidden}\n.table-panel .panel-head{padding:18px 20px 13px}\n.table-wrap{border:1px solid #e7edf5;border-radius:14px;overflow:auto;-webkit-overflow-scrolling:touch}\n.table-panel table{border-collapse:separate;border-spacing:0;min-width:720px}\n.table-panel thead th{position:sticky;top:0;background:#f3f6fb;z-index:1;color:#566782;font-size:10px}\n.table-panel tbody tr{transition:background .15s ease}\n.table-panel tbody tr:hover{background:#f7f9fe}\n.table-panel tbody td{padding-block:13px;border-top:1px solid #edf1f6}\n.form-panel label{line-height:1.7}\n.form-panel input,.form-panel select,.form-panel textarea{min-height:44px;border-color:#dce5f0;border-radius:11px;background:#fff;transition:border-color .18s,box-shadow .18s}\n.form-panel textarea{min-height:110px}\n.form-panel input:focus,.form-panel select:focus,.form-panel textarea:focus,.filter-bar input:focus,.filter-bar select:focus{border-color:#7388f5;box-shadow:0 0 0 3px rgba(83,111,242,.13);outline:0}\n.btn{min-height:42px;border-radius:11px;font-weight:700;transition:transform .18s ease,box-shadow .18s ease,filter .18s ease}\n.btn:hover{transform:translateY(-1px);box-shadow:0 9px 20px rgba(31,52,90,.12)}\n.table-link{min-height:34px;border-radius:9px}\n.badge{font-weight:700}\n.flash{border-radius:13px;box-shadow:0 8px 20px rgba(29,47,84,.08)}\n.login-card{border:1px solid #e4eaf3;box-shadow:0 24px 65px rgba(13,30,63,.12);border-radius:24px}\n.login-copy{background:radial-gradient(circle at 18% 86%,rgba(56,111,214,.28),transparent 32%),linear-gradient(145deg,#0e1a34,#172d55 68%,#1e3f70)}\n.login-card input{min-height:46px;border-radius:11px}\n.login-card .btn{min-height:46px}\n.how-videos-layout .panel{border-radius:22px;box-shadow:var(--shadow)}\n.how-videos-layout .form-panel{position:static}\n.how-videos-layout .table-wrap{border-radius:15px}\n.how-videos-layout .table-link{min-height:36px}\n.shell .container,main>.container{max-width:1320px}\n.shell .topbar,main>.container .topbar{min-height:82px}\n.shell .brand img,main>.container .brand img{object-fit:cover;background:#fff}\n.shell .mini-nav,main>.container .mini-nav{box-shadow:0 6px 18px rgba(29,47,84,.05)}\n.shell .hero{border:1px solid rgba(255,255,255,.16);border-radius:24px;box-shadow:0 20px 44px rgba(16,27,53,.17);padding:clamp(24px,4vw,42px)}\n.shell .hero h1{font-size:clamp(28px,4vw,42px);letter-spacing:-.5px}\n.shell .hero p{font-size:13px;line-height:1.9}\n.shell .hero-badge{border-radius:18px;backdrop-filter:blur(8px)}\n.shell .filters{padding:12px;border:1px solid #e2e9f3;border-radius:16px;background:rgba(255,255,255,.78);box-shadow:0 8px 22px rgba(29,47,84,.045)}\n.shell .search-box input,.shell .filters select{min-height:46px;border-radius:12px}\n.shell .search-box input:focus,.shell .filters select:focus{border-color:#7185f6;box-shadow:0 0 0 3px rgba(91,113,241,.13);outline:0}\n.shell .filter-btn{min-height:46px;border-radius:12px;padding-inline:22px;box-shadow:0 8px 17px rgba(77,111,255,.2)}\n.shell .featured-card,.shell .video-card,.shell .side-panel,.shell .steps{border-radius:21px;box-shadow:var(--shadow)}\n.shell .featured-card{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(280px,.88fr)}\n.shell .featured-card .thumb{height:100%;min-height:240px;aspect-ratio:auto}\n.shell .featured-info{padding:clamp(20px,3vw,34px)}\n.shell .featured-info h2{font-size:clamp(21px,2.6vw,30px);line-height:1.5}\n.shell .video-grid{gap:20px}\n.shell .video-card{border-color:#e3e9f2;transition:transform .2s ease,box-shadow .2s ease,border-color .2s ease}\n.shell .video-card:hover{transform:translateY(-5px);border-color:#cbd6ff;box-shadow:0 22px 48px rgba(29,47,84,.14)}\n.shell .thumb{background:linear-gradient(135deg,#17294c,#36558d)}\n.shell .play-badge span{width:56px;height:56px;transition:transform .2s ease}\n.shell .video-card:hover .play-badge span{transform:scale(1.08)}\n.shell .video-content{padding:18px 19px 20px}\n.shell .video-content h3{font-size:16px}\n.shell .video-content p{font-size:12px;line-height:1.8}\n.shell .tag{border:1px solid #c9f1e8}\n.shell .side-panel,.shell .steps{padding:21px}\n.shell .side-panel a{min-height:42px;border-radius:10px;font-size:12px}\n.shell .step{border-radius:14px;padding:15px;background:linear-gradient(145deg,#f8faff,#f3f7ff)}\n.shell .empty-videos{padding:55px 24px;border-radius:20px;background:linear-gradient(145deg,#fff,#f9fbff);font-size:13px}\nmain>.container .watch-layout{gap:24px;grid-template-columns:minmax(0,1fr) minmax(280px,340px)}\nmain>.container .watch-player{border:1px solid #182744;border-radius:22px;overflow:hidden;box-shadow:0 22px 55px rgba(6,15,33,.2)}\nmain>.container .watch-player video{width:100%;max-height:min(68vh,760px);aspect-ratio:16/9;object-fit:contain}\nmain>.container .player-controls{padding:13px 16px;gap:12px;background:linear-gradient(90deg,#0b1529,#101e38)}\nmain>.container .player-controls button{width:40px;height:40px;border:1px solid rgba(255,255,255,.12);border-radius:12px;background:rgba(255,255,255,.08)}\nmain>.container .player-progress,main>.container .player-volume{accent-color:#6a80ff}\nmain>.container .watch-info{border-radius:21px;padding:24px;box-shadow:var(--shadow)}\nmain>.container .watch-info h1{font-size:clamp(22px,3vw,32px);line-height:1.45}\nmain>.container .watch-info p{font-size:13px;line-height:1.9}\nmain>.container .side-panel{border-radius:21px;box-shadow:var(--shadow)}\nmain>.container .related-card{border-radius:12px;padding:10px;transition:background .16s ease,transform .16s ease}\nmain>.container .related-card:hover{background:#f5f7ff;transform:translateX(-2px)}\n.how-videos-page-bar{min-height:136px}\n.how-videos-layout .form-panel form{gap:16px}\n.how-videos-layout .form-panel input[type=file]{min-height:48px}\n.how-videos-layout .form-grid .switch-line{min-height:58px}\n:focus-visible{outline:3px solid #8092ff!important;outline-offset:3px!important}\n@media(max-width:1050px){.content{padding-inline:24px}.sidebar{width:236px}.shell .video-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}\n@media(max-width:900px){main>.container .watch-layout{grid-template-columns:1fr}main>.container .side-panel{position:static}}\n@media(max-width:760px){.content{padding-inline:18px}.topbar{height:auto;min-height:76px;gap:12px;flex-wrap:wrap;padding-block:12px}.header-actions{flex-wrap:wrap}.metric-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.metric-card{padding:16px}.panel{padding:17px}.page-bar{padding:19px 20px}.hero-card{border-radius:19px}.shell .topbar{flex-wrap:wrap;height:auto;padding-block:12px}.shell .mini-nav,main>.container .mini-nav{display:flex;max-width:100%;overflow-x:auto;white-space:nowrap}.shell .mini-nav a,main>.container .mini-nav a{flex:none;min-height:38px}.shell .featured-card{grid-template-columns:1fr}.shell .featured-card .thumb{min-height:0;aspect-ratio:16/8}.shell .video-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.shell .video-content{padding:14px}.shell .video-content h3{font-size:14px}}\n@media(max-width:520px){.content{padding-inline:14px}.header-title{max-width:58%}.header-actions{gap:6px}.user-chip{max-width:130px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.metric-grid{grid-template-columns:1fr}.metric-card{padding:15px}.page-bar{padding:17px;border-radius:17px}.table-panel .panel-head{padding:15px}.form-actions .btn{flex:1}.shell .container,main>.container{padding-inline:14px}.shell .hero{padding:22px 19px;border-radius:19px}.shell .hero-badge{min-width:0;text-align:right;display:flex;align-items:center;gap:12px}.shell .hero-badge strong{font-size:21px}.shell .mini-nav,main>.container .mini-nav{width:100%;justify-content:flex-start}.shell .mini-nav a,main>.container .mini-nav a{padding:7px 10px;font-size:10px}.shell .video-grid{grid-template-columns:1fr}.shell .filters{display:grid;grid-template-columns:1fr;gap:8px}.shell .search-box{min-width:0;flex-wrap:wrap}.shell .filter-btn,.shell .filters select{width:100%}.shell .steps{padding:16px}main>.container .player-controls{gap:6px;padding:8px}main>.container .player-volume{width:48px}main>.container .player-time{font-size:8px}}\n@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}\n'
@app.get("/__site_refresh.css")
def site_refresh_css():
    return Response(SITE_REFRESH_CSS, mimetype="text/css", headers={"Cache-Control": "no-cache"})

@app.after_request
def attach_site_refresh_css(response):
    if response.mimetype == "text/html":
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        body = response.get_data()
        if b"</head>" in body and b"site-refresh-css" not in body:
            href = url_for("site_refresh_css")
            link = f'<link id="site-refresh-css" rel="stylesheet" href="{href}">'.encode("utf-8")
            response.set_data(body.replace(b"</head>", link + b"</head>", 1))
    return response
LOGO_PNG_PATH = Path(__file__).with_name("logo.png")
@app.get("/__logo.png")
def logo_png():
    if not LOGO_PNG_PATH.exists():
        abort(404, "ملف الشعار الشفاف غير موجود بجانب ملف البوت")
    return send_file(LOGO_PNG_PATH, mimetype="image/png", max_age=3600)

@app.get("/__inline_style.css")
def inline_style():
    return Response(INLINE_STYLE, mimetype="text/css")


# ===== مكتبة الشروحات: فيديوهات لوحة المالك فقط =====
HOW_VIDEO_DIR = Path(BASE_DIR) / "how_videos"
HOW_VIDEO_TYPES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".ogg": "video/ogg",
    ".ogv": "video/ogg",
    ".mov": "video/quicktime",
}


def _ensure_how_video_schema():
    HOW_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    with db_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS how_videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                tag TEXT DEFAULT '',
                filename TEXT NOT NULL UNIQUE,
                original_name TEXT DEFAULT '',
                mime_type TEXT DEFAULT 'video/mp4',
                is_active INTEGER DEFAULT 1,
                sort_order INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                thumbnail_filename TEXT DEFAULT '',
                thumbnail_original_name TEXT DEFAULT '',
                duration TEXT DEFAULT '',
                views INTEGER DEFAULT 0,
                is_featured INTEGER DEFAULT 0
            )
        """)
        existing_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(how_videos)").fetchall()
        }
        migrations = {
            "thumbnail_filename": "TEXT DEFAULT ''",
            "thumbnail_original_name": "TEXT DEFAULT ''",
            "duration": "TEXT DEFAULT ''",
            "views": "INTEGER DEFAULT 0",
            "is_featured": "INTEGER DEFAULT 0",
            "video_url": "TEXT DEFAULT ''",
        }
        for column, definition in migrations.items():
            if column not in existing_columns:
                conn.execute(f"ALTER TABLE how_videos ADD COLUMN {column} {definition}")


def _how_video_path(filename):
    if not filename or Path(filename).name != str(filename):
        return None
    root = HOW_VIDEO_DIR.resolve()
    candidate = (HOW_VIDEO_DIR / filename).resolve()
    if candidate.parent != root:
        return None
    return candidate


def _delete_how_video_file(filename):
    path = _how_video_path(filename)
    if path:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def _save_how_thumbnail_upload(upload):
    if not upload or not upload.filename:
        return "", ""
    extension = Path(upload.filename).suffix.lower()
    if extension not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        raise ValueError("صورة الغلاف يجب أن تكون JPG أو PNG أو WebP أو GIF.")
    filename = f"{uuid.uuid4().hex}{extension}"
    upload.save(HOW_VIDEO_DIR / filename)
    return filename, Path(upload.filename).name


def _delete_how_thumbnail_file(filename):
    path = _how_video_path(filename)
    if path:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


@app.get("/how/video/<path:filename>")
def how_video_file(filename):
    _ensure_how_video_schema()
    path = _how_video_path(filename)
    if not path or not path.is_file():
        abort(404)
    row = fetch_one(
        "SELECT mime_type FROM how_videos WHERE filename=? AND is_active=1",
        (filename,),
    )
    if not row:
        abort(404)
    return send_file(path, mimetype=row["mime_type"], conditional=True, max_age=3600)


@app.get("/how/thumbnail/<path:filename>")
def how_video_thumbnail(filename):
    _ensure_how_video_schema()
    path = _how_video_path(filename)
    if not path or not path.is_file():
        abort(404)
    row = fetch_one(
        "SELECT thumbnail_filename FROM how_videos WHERE thumbnail_filename=? AND is_active=1",
        (filename,),
    )
    if not row:
        abort(404)
    return send_file(path, conditional=True, max_age=3600)


@app.get("/how/watch/<int:video_id>")
def how_video_watch(video_id):
    _ensure_how_video_schema()
    video = fetch_one(
        "SELECT * FROM how_videos WHERE id=? AND is_active=1",
        (video_id,),
    )
    if not video:
        abort(404)
    run("UPDATE how_videos SET views=COALESCE(views,0)+1 WHERE id=?", (video_id,))
    related = fetch_all(
        "SELECT * FROM how_videos WHERE is_active=1 AND id<>? "
        "ORDER BY (tag=? ) DESC, is_featured DESC, sort_order ASC, id DESC LIMIT 8",
        (video_id, video["tag"]),
    )
    video_url = _validate_how_video_url(video["video_url"] or "")
    embed_url = _how_video_embed_url(video_url)
    direct_video_url = _how_video_direct_url(video_url)
    return render_template_string(r"""
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{ video.title }} | 𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</title>
<style>
:root{--navy:#101b35;--paper:#f5f7fb;--ink:#14213d;--muted:#71809b;--line:#e5eaf3;--blue:#4d6fff;--teal:#15b8a6;--shadow:0 12px 34px rgba(29,47,84,.08)}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 85% 0,#e9efff 0,transparent 30%),var(--paper);color:var(--ink);font-family:Alexandria,Tahoma,Arial,sans-serif;font-size:13px;line-height:1.7}.container{max-width:1260px;margin:auto;padding:0 28px 55px}.topbar{height:86px;display:flex;align-items:center;justify-content:space-between;gap:18px}.brand{display:flex;align-items:center;gap:11px;text-decoration:none}.brand img{width:42px;height:42px;border-radius:13px;box-shadow:0 7px 18px #6682ff35}.brand strong,.brand small{display:block;line-height:1.25}.brand strong{font-size:17px;color:var(--navy)}.brand small{font-size:9px;color:var(--muted);margin-top:4px}.mini-nav{display:flex;gap:4px;background:#fff;border:1px solid var(--line);padding:4px;border-radius:11px}.mini-nav a{padding:7px 11px;border-radius:8px;color:#6d7b95;font-size:10px;text-decoration:none}.mini-nav a.active,.mini-nav a:hover{background:#edf1ff;color:var(--blue);font-weight:700}.watch-layout{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:20px;align-items:start}.watch-player{background:#07101f;border-radius:17px;overflow:hidden;position:relative;box-shadow:0 14px 35px rgba(16,27,53,.15)}.watch-player video{width:100%;max-height:620px;display:block;background:#07101f}.player-controls{display:flex;align-items:center;gap:8px;padding:10px 12px;background:#07101f}.player-controls button{border:0;background:transparent;color:#fff;cursor:pointer;font-size:16px;padding:2px 5px}.player-controls button:hover{color:#74e3d0}.player-progress{min-width:0;flex:1;accent-color:#4d6fff;cursor:pointer}.player-volume{width:75px;accent-color:#15b8a6;cursor:pointer}.player-time{color:#e5ecfb;font-size:9px;direction:ltr;white-space:nowrap}.watch-info{background:#fff;border:1px solid var(--line);border-radius:17px;padding:19px 22px;margin-top:14px;box-shadow:var(--shadow)}.back-link{display:inline-block;color:var(--blue);text-decoration:none;font-size:10px;margin-bottom:8px}.tag{display:inline-block;background:#e5faf5;color:#168d78;padding:5px 9px;border-radius:7px;font-size:9px;font-weight:700}.watch-info h1{font-size:23px;line-height:1.5;margin:10px 0 5px}.watch-info p{color:var(--muted);font-size:11px;margin:0;white-space:pre-line}.video-meta{display:flex;gap:14px;color:#98a5b8;font-size:9px;margin-top:13px}.side-panel{background:#fff;border:1px solid var(--line);border-radius:17px;padding:17px;box-shadow:var(--shadow);position:sticky;top:18px}.side-panel h2{font-size:15px;margin:0 0 13px}.related-card{display:flex;gap:10px;text-decoration:none;color:inherit;padding:9px 0;border-bottom:1px solid #eef1f6}.related-card:last-child{border-bottom:0}.related-thumb{width:108px;height:67px;flex:0 0 108px;border-radius:9px;background:linear-gradient(135deg,#152547,#314b80);overflow:hidden;position:relative}.related-thumb img{width:100%;height:100%;object-fit:cover}.related-thumb span{position:absolute;inset:0;display:grid;place-items:center;color:#fff;font-size:18px;background:rgba(4,10,24,.22)}.related-card h3{font-size:11px;line-height:1.5;margin:1px 0 4px}.related-card small{font-size:9px;color:var(--muted)}.empty-related{color:var(--muted);font-size:10px}@media(max-width:900px){.watch-layout{grid-template-columns:1fr}.side-panel{position:static}}@media(max-width:600px){.container{padding:0 15px 35px}.topbar{height:74px}.mini-nav{display:none}.watch-info h1{font-size:18px}.player-volume{width:48px}}
</style></head>
<body><main><div class="container"><header class="topbar"><a class="brand" href="/"><img src="/__logo.png" alt="𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><span><strong>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</strong><small>مركز الشروحات والدعم</small></span></a><nav class="mini-nav"><a href="/Numbers">الأسعار</a><a href="/calculator">الحاسبة</a><a class="active" href="/how">الشروحات</a></nav></header>
<div class="watch-layout"><section><a class="back-link" href="{{ url_for('how_to_use') }}">← العودة إلى مكتبة الشروحات</a><div class="watch-player">
{% if embed_url %}<iframe title="{{ video.title }}" src="{{ embed_url }}" style="width:100%;aspect-ratio:16/9;border:0;display:block;background:#07101f" allow="accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
{% elif video_url and not direct_video_url %}<div class="external-video-link" style="min-height:280px;display:grid;place-items:center;padding:28px;text-align:center;background:#07101f;color:#fff"><a href="{{ video_url }}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;padding:14px 22px;border-radius:12px;background:#4d6fff;color:#fff;text-decoration:none;font-weight:700">مشاهدة الفيديو عبر الرابط ↗</a></div>
{% else %}<video id="watch-video" playsinline preload="metadata"><source src="{{ direct_video_url or url_for('how_video_file', filename=video.filename) }}" type="{{ video.mime_type }}"></video><div class="player-controls"><button type="button" id="watch-play" aria-label="تشغيل">▶</button><input id="watch-progress" class="player-progress" type="range" min="0" max="100" value="0" aria-label="التقدم"><span id="watch-time" class="player-time">00:00 / 00:00</span><input id="watch-volume" class="player-volume" type="range" min="0" max="1" step=".05" value="1" aria-label="الصوت"><button type="button" id="watch-fullscreen" aria-label="ملء الشاشة">⛶</button></div>{% endif %}</div><article class="watch-info"><span class="tag">{{ video.tag or "شرح" }}</span><h1>{{ video.title }}</h1><p>{{ video.description or "شرح مرئي من مكتبة الدعم." }}</p><div class="video-meta"><span>{{ (video.views or 0) + 1 }} مشاهدة</span>{% if video.duration %}<span>{{ video.duration }}</span>{% endif %}<span>شرح رسمي</span></div></article></section><aside class="side-panel"><h2>شروحات مقترحة</h2>{% for item in related %}<a class="related-card" href="{{ url_for('how_video_watch', video_id=item.id) }}"><div class="related-thumb">{% if item.thumbnail_filename %}<img src="{{ url_for('how_video_thumbnail', filename=item.thumbnail_filename) }}" alt="{{ item.title }}">{% endif %}<span>▶</span></div><div><h3>{{ item.title }}</h3><small>{{ item.views or 0 }} مشاهدة · {{ item.tag or "شرح" }}</small></div></a>{% else %}<p class="empty-related">لا توجد شروحات مقترحة حالياً.</p>{% endfor %}</aside></div></div></main>
<script>
const video=document.getElementById("watch-video");
if(video){
 const play=document.getElementById("watch-play"),progress=document.getElementById("watch-progress"),volume=document.getElementById("watch-volume"),time=document.getElementById("watch-time"),full=document.getElementById("watch-fullscreen"),fmt=function(value){if(!isFinite(value))return "00:00";value=Math.max(0,Math.floor(value));return String(Math.floor(value/60)).padStart(2,"0")+":"+String(value%60).padStart(2,"0")};
 const update=function(){progress.value=video.duration?(video.currentTime/video.duration*100):0;time.textContent=fmt(video.currentTime)+" / "+fmt(video.duration)};
 play.onclick=function(){if(video.paused)video.play();else video.pause()};video.onplay=function(){play.textContent="❚❚"};video.onpause=function(){play.textContent="▶"};video.ontimeupdate=update;video.onloadedmetadata=update;progress.oninput=function(){if(video.duration)video.currentTime=Number(progress.value)/100*video.duration};volume.oninput=function(){video.volume=Number(volume.value)};full.onclick=function(){if(video.requestFullscreen)video.requestFullscreen();else if(video.webkitEnterFullscreen)video.webkitEnterFullscreen()};
}
</script></body></html>
""", video=video, related=related, video_url=video_url, embed_url=embed_url, direct_video_url=direct_video_url)


@app.get("/how")
def how_to_use():
    _ensure_how_video_schema()
    query = request.args.get("q", "").strip()
    selected_tag = request.args.get("category", "").strip()
    filters = ["is_active=1"]
    params = []
    if query:
        filters.append("(title LIKE ? OR description LIKE ? OR tag LIKE ?)")
        params.extend([f"%{query}%", f"%{query}%", f"%{query}%"])
    if selected_tag:
        filters.append("tag=?")
        params.append(selected_tag)
    videos = fetch_all(
        "SELECT * FROM how_videos WHERE " + " AND ".join(filters) +
        " ORDER BY is_featured DESC, sort_order ASC, id DESC",
        tuple(params),
    )
    categories = fetch_all(
        "SELECT DISTINCT tag FROM how_videos "
        "WHERE is_active=1 AND tag IS NOT NULL AND TRIM(tag)<>'' "
        "ORDER BY tag COLLATE NOCASE"
    )
    featured = (
        videos[0]
        if videos and not query and not selected_tag and videos[0]["is_featured"]
        else None
    )
    grid_videos = videos[1:] if featured else videos
    return render_template_string(r"""
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>شرح استخدام البوت | 𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</title>
<style>
:root{--navy:#101b35;--navy2:#1c2d54;--paper:#f5f7fb;--white:#fff;--ink:#14213d;--muted:#71809b;--line:#e5eaf3;--blue:#4d6fff;--blue-soft:#edf1ff;--teal:#15b8a6;--teal-soft:#e5faf5;--gold:#f4a63a;--shadow:0 12px 34px rgba(29,47,84,.08)}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 85% 0,#e9efff 0,transparent 30%),var(--paper);color:var(--ink);font-family:Alexandria,Tahoma,Arial,sans-serif;font-size:13px;line-height:1.7}.shell{min-height:100vh}.container{max-width:1260px;margin:auto;padding:0 28px 55px}.topbar{height:86px;display:flex;align-items:center;justify-content:space-between;gap:18px}.brand{display:flex;align-items:center;gap:11px;text-decoration:none}.brand img{width:42px;height:42px;display:block;border-radius:13px;box-shadow:0 7px 18px #6682ff35}.brand strong,.brand small{display:block;line-height:1.25}.brand strong{font-size:17px;color:var(--navy)}.brand small{font-size:9px;color:var(--muted);margin-top:4px}.mini-nav{display:flex;gap:4px;background:#fff;border:1px solid var(--line);padding:4px;border-radius:11px}.mini-nav a{padding:7px 11px;border-radius:8px;color:#6d7b95;font-size:10px;text-decoration:none}.mini-nav a.active,.mini-nav a:hover{background:var(--blue-soft);color:var(--blue);font-weight:700}.hero{position:relative;overflow:hidden;background:linear-gradient(105deg,var(--navy),var(--navy2));border-radius:20px;padding:30px 34px;color:#fff;display:flex;align-items:center;justify-content:space-between;gap:28px;box-shadow:0 18px 40px rgba(16,27,53,.15);margin-bottom:22px}.hero:after{content:"";position:absolute;width:260px;height:260px;border-radius:50%;left:-70px;bottom:-170px;border:40px solid rgba(90,120,220,.14)}.hero-copy{position:relative;z-index:1}.eyebrow{font-size:10px;letter-spacing:.12em;color:#74e3d0;font-weight:800;margin:0 0 5px}.hero h1{font-size:clamp(23px,3vw,36px);line-height:1.45;margin:4px 0 8px}.hero p{margin:0;color:#b9c6df;font-size:11px;max-width:600px}.hero-badge{position:relative;z-index:1;min-width:145px;text-align:center;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.08);border-radius:14px;padding:15px}.hero-badge strong{display:block;color:#fff;font-size:25px}.hero-badge span{color:#b9c6df;font-size:9px}.watch-layout{display:grid;grid-template-columns:minmax(0,1fr) 290px;gap:20px;align-items:start}.watch-layout.single{display:block}.featured-card{background:#fff;border:1px solid var(--line);border-radius:18px;overflow:hidden;box-shadow:var(--shadow);margin-bottom:24px}.featured-card .thumb{aspect-ratio:16/7}.featured-info{padding:19px 22px}.featured-info h2{font-size:21px;margin:8px 0 4px}.featured-info p{margin:0;color:var(--muted);font-size:11px}.toolbar{display:flex;align-items:end;justify-content:space-between;gap:12px;margin:24px 0 14px}.section-title h2{font-size:18px;margin:0}.section-title p{color:var(--muted);font-size:10px;margin:2px 0 0}.filters{display:flex;gap:8px;align-items:center;margin:18px 0 21px;flex-wrap:wrap}.search-box{display:flex;flex:1;min-width:230px;gap:7px}.search-box input,.filters select{border:1px solid var(--line);background:#fff;border-radius:10px;padding:10px 12px;font:inherit;font-size:11px;color:var(--ink);outline:0}.search-box input{width:100%}.search-box input:focus,.filters select:focus{border-color:var(--blue)}.filter-btn{border:0;border-radius:10px;background:var(--blue);color:#fff;padding:10px 16px;cursor:pointer;font:inherit;font-size:11px;font-weight:700}.clear-filter{color:var(--muted);text-decoration:none;font-size:10px}.video-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.video-card{background:#fff;border:1px solid var(--line);border-radius:17px;overflow:hidden;box-shadow:var(--shadow);transition:.18s;text-decoration:none;color:inherit;display:block}.video-card:hover{transform:translateY(-3px);box-shadow:0 17px 35px rgba(29,47,84,.13)}.thumb{aspect-ratio:16/9;background:linear-gradient(135deg,#152547,#314b80);position:relative;overflow:hidden}.thumb img{width:100%;height:100%;display:block;object-fit:cover}.thumb:after{content:"";position:absolute;inset:0;background:linear-gradient(transparent 48%,rgba(4,10,24,.62))}.play-badge{position:absolute;z-index:1;inset:0;display:grid;place-items:center}.play-badge span{width:48px;height:48px;border-radius:50%;display:grid;place-items:center;background:rgba(255,255,255,.94);color:var(--blue);font-size:19px;padding-right:2px;box-shadow:0 9px 25px rgba(0,0,0,.2)}.duration{position:absolute;z-index:2;bottom:9px;left:10px;background:rgba(4,10,24,.8);color:#fff;padding:2px 6px;border-radius:5px;font-size:9px;direction:ltr}.video-content{padding:14px 15px 16px}.video-top{display:flex;align-items:center;justify-content:space-between;gap:8px}.tag{background:var(--teal-soft);color:#168d78;padding:5px 9px;border-radius:7px;font-size:9px;font-weight:700}.video-content h3{font-size:14px;margin:10px 0 5px;line-height:1.55}.video-content p{color:var(--muted);font-size:10px;margin:0;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.video-meta{display:flex;gap:10px;color:#98a5b8;font-size:9px;margin-top:10px}.side-panel{background:#fff;border:1px solid var(--line);border-radius:17px;padding:17px;box-shadow:var(--shadow);position:sticky;top:18px}.side-panel h3{margin:0 0 11px;font-size:14px}.side-panel a{display:flex;justify-content:space-between;gap:10px;padding:9px 10px;border-radius:9px;text-decoration:none;color:#60718d;font-size:10px}.side-panel a:hover,.side-panel a.active{background:var(--blue-soft);color:var(--blue);font-weight:700}.side-panel small{color:#9ca8b8}.empty-videos{background:#fff;border:1px dashed #cfd8e8;border-radius:17px;padding:40px;text-align:center;color:var(--muted);box-shadow:var(--shadow)}.steps{margin-top:22px;background:#fff;border:1px solid var(--line);border-radius:17px;padding:20px;box-shadow:var(--shadow)}.steps h3{margin:0 0 13px;font-size:15px}.step-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.step{background:#f8faff;border:1px solid #e9eef8;border-radius:12px;padding:12px}.step b{color:var(--blue);font-size:16px}.step strong{display:block;font-size:11px;margin-top:3px}.step span{display:block;color:var(--muted);font-size:9px;margin-top:2px}.footer{text-align:center;color:#9aa5b8;font-size:9px;margin-top:30px}.watch-player{background:#07101f;border-radius:16px;overflow:hidden;position:relative}.watch-player video{width:100%;max-height:580px;display:block;background:#07101f}.player-controls{display:flex;align-items:center;gap:8px;padding:9px 11px;background:#07101f}.player-controls button{border:0;background:transparent;color:#fff;cursor:pointer;font-size:15px;padding:2px 5px}.player-controls button:hover{color:#74e3d0}.player-progress{min-width:0;flex:1;accent-color:#4d6fff;cursor:pointer}.player-volume{width:70px;accent-color:#15b8a6;cursor:pointer}.player-time{color:#e5ecfb;font-size:9px;direction:ltr;white-space:nowrap}.watch-title{background:#fff;border:1px solid var(--line);border-radius:16px;padding:17px 20px;margin-top:13px}.watch-title h1{font-size:21px;margin:7px 0 5px}.watch-title p{color:var(--muted);font-size:11px;margin:0}.back-link{display:inline-block;color:var(--blue);text-decoration:none;font-size:10px;margin-bottom:12px}@media(max-width:900px){.video-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.watch-layout{grid-template-columns:1fr}.side-panel{position:static}}@media(max-width:600px){.container{padding:0 15px 35px}.topbar{height:74px}.mini-nav{display:none}.hero{display:block;padding:24px 21px}.hero-badge{margin-top:18px}.toolbar{display:block}.video-grid{grid-template-columns:1fr}.filters{display:block}.search-box{margin-bottom:8px}.filters select,.filter-btn{width:100%}.step-grid{grid-template-columns:1fr}.player-volume{width:48px}.watch-title h1{font-size:17px}}
</style></head>
<body><main class="shell"><div class="container"><header class="topbar"><a class="brand" href="/"><img src="/__logo.png" alt="𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥"><span><strong>𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥</strong><small>مركز الشروحات والدعم</small></span></a><nav class="mini-nav"><a href="/Numbers">الأسعار</a><a href="/calculator">الحاسبة</a><a class="active" href="/how">الشروحات</a></nav></header>
<section class="hero"><div class="hero-copy"><p class="eyebrow">NUMBER PANEL · HELP CENTER</p><h1>مكتبة الشروحات</h1><p>اختر الشرح الذي تحتاجه، وابحث داخل المكتبة حسب العنوان أو التصنيف، ثم شاهد الفيديو في مشغل خاص داخل الموقع.</p></div><div class="hero-badge"><strong>{{ videos|length }}</strong><span>شـروحات منشورة</span></div></section>
<form class="filters" method="get"><div class="search-box"><input name="q" value="{{ query }}" placeholder="ابحث عن شرح، خدمة، أو كلمة..."><button class="filter-btn" type="submit">بحث</button></div><select name="category" aria-label="التصنيف"><option value="">كل التصنيفات</option>{% for category in categories %}<option value="{{ category.tag }}" {{ "selected" if selected_tag == category.tag }}>{{ category.tag }}</option>{% endfor %}</select>{% if query or selected_tag %}<a class="clear-filter" href="{{ url_for('how_to_use') }}">مسح الفلاتر</a>{% endif %}</form>
{% if featured %}<section class="featured-card"><a class="thumb" href="{{ url_for('how_video_watch', video_id=featured.id) }}">{% if featured.thumbnail_filename %}<img src="{{ url_for('how_video_thumbnail', filename=featured.thumbnail_filename) }}" alt="{{ featured.title }}">{% endif %}<span class="play-badge"><span>▶</span></span>{% if featured.duration %}<span class="duration">{{ featured.duration }}</span>{% endif %}</a><div class="featured-info"><span class="tag">شرح مميز</span><h2>{{ featured.title }}</h2><p>{{ featured.description }}</p><div class="video-meta"><span>{{ featured.views or 0 }} مشاهدة</span><span>{{ featured.tag or "عام" }}</span></div></div></section>{% endif %}
<div class="watch-layout{% if not videos %} single{% endif %}"><section><div class="toolbar"><div class="section-title"><h2>{{ "نتائج البحث" if query or selected_tag else "كل الشروحات" }}</h2><p>{{ videos|length }} فيديو متاح للاختيار</p></div></div>{% if grid_videos %}<section class="video-grid">{% for video in grid_videos %}<a class="video-card" href="{{ url_for('how_video_watch', video_id=video.id) }}"><div class="thumb">{% if video.thumbnail_filename %}<img src="{{ url_for('how_video_thumbnail', filename=video.thumbnail_filename) }}" alt="{{ video.title }}">{% endif %}<span class="play-badge"><span>▶</span></span>{% if video.duration %}<span class="duration">{{ video.duration }}</span>{% endif %}</div><div class="video-content"><div class="video-top"><span class="tag">{{ video.tag or "شرح" }}</span></div><h3>{{ video.title }}</h3><p>{{ video.description }}</p><div class="video-meta"><span>{{ video.views or 0 }} مشاهدة</span><span>مشاهدة الآن ←</span></div></div></a>{% endfor %}</section>{% elif not featured %}<div class="empty-videos">لا توجد نتائج مطابقة حالياً.</div>{% endif %}</section><aside class="side-panel"><h3>التصنيفات</h3><a href="{{ url_for('how_to_use') }}" class="{{ 'active' if not selected_tag }}">كل الشروحات <small>{{ videos|length }}</small></a>{% for category in categories %}<a href="{{ url_for('how_to_use', category=category.tag, q=query) }}" class="{{ 'active' if selected_tag == category.tag }}">{{ category.tag }} <small>›</small></a>{% endfor %}</aside></div>
<section class="steps"><h3>ابدأ بهذه الخطوات</h3><div class="step-grid"><div class="step"><b>01</b><strong>ابحث عن الشرح</strong><span>استخدم البحث أو اختر تصنيفاً من القائمة.</span></div><div class="step"><b>02</b><strong>افتح الفيديو</strong><span>اضغط على أي بطاقة لفتح صفحة المشاهدة.</span></div><div class="step"><b>03</b><strong>طبّق الخطوات</strong><span>شاهد الشرح ثم ارجع للمكتبة لأي فيديو آخر.</span></div></div></section><p class="footer">𝗕𝗢𝗧 | 𝗡𝗨𝗠𝗦 | 𝗝 𝗫 𝗥 · مركز الشروحات الرسمي</p></div></main></body></html>
""", videos=videos, categories=categories, query=query,
        selected_tag=selected_tag, featured=featured, grid_videos=grid_videos
    )


def _validate_how_video_url(raw):
    value = (raw or "").strip()
    if not value:
        return ""
    if len(value) > 2048 or any(ord(char) < 32 for char in value):
        raise ValueError("رابط الفيديو طويل أو غير صالح.")
    try:
        parsed = _how_urlparse.urlsplit(value)
        host = parsed.hostname
    except ValueError:
        host = None
        parsed = None
    if (not parsed or parsed.scheme.lower() != "https" or not host
            or parsed.username or parsed.password):
        raise ValueError("استخدم رابط فيديو عاماً وآمناً يبدأ بـ https://.")
    return value

def _how_video_embed_url(value):
    if not value:
        return ""
    try:
        parsed = _how_urlparse.urlsplit(value)
        host = (parsed.hostname or "").lower()
    except ValueError:
        return ""
    host = host[4:] if host.startswith("www.") else host
    video_id = ""
    if host == "youtu.be":
        video_id = parsed.path.strip("/").split("/")[0]
    elif host in {"youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"}:
        if parsed.path.rstrip("/") == "/watch":
            video_id = (_how_urlparse.parse_qs(parsed.query).get("v") or [""])[0]
        else:
            parts = [part for part in parsed.path.split("/") if part]
            if len(parts) >= 2 and parts[0] in {"embed", "shorts", "live"}:
                video_id = parts[1]
    if video_id and _how_re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
        return "https://www.youtube-nocookie.com/embed/" + video_id
    if host in {"vimeo.com", "player.vimeo.com"}:
        match = _how_re.search(r"/(?:video/)?([0-9]{5,12})(?:/|$)", parsed.path)
        if match:
            return "https://player.vimeo.com/video/" + match.group(1)
    return ""

def _how_video_direct_url(value):
    if not value:
        return ""
    try:
        suffix = Path(_how_urlparse.urlsplit(value).path).suffix.lower()
    except ValueError:
        return ""
    return value if suffix in {".mp4", ".webm", ".ogg", ".ogv", ".mov"} else ""

def _how_video_url_mime_type(value):
    try:
        suffix = Path(_how_urlparse.urlsplit(value).path).suffix.lower()
    except ValueError:
        return ""
    return {".mp4": "video/mp4", ".webm": "video/webm", ".ogg": "video/ogg",
            ".ogv": "video/ogg", ".mov": "video/quicktime"}.get(suffix, "")

def _save_how_video_upload(upload):
    if not upload or not upload.filename:
        raise ValueError("اختر ملف فيديو أولاً.")
    extension = Path(upload.filename).suffix.lower()
    mime_type = HOW_VIDEO_TYPES.get(extension)
    if not mime_type:
        raise ValueError("صيغة الفيديو المسموحة: MP4 أو WebM أو OGG أو MOV.")
    filename = f"{uuid.uuid4().hex}{extension}"
    path = HOW_VIDEO_DIR / filename
    upload.save(path)
    return filename, mime_type, Path(upload.filename).name


def _how_videos_template(video=None, videos=()):
    return render_template_string(r"""
{% extends "base.html" %}
{% block page_title %}فيديوهات صفحة الشروحات{% endblock %}
{% block content %}
<div class="page-bar"><div><p class="eyebrow">إدارة المحتوى</p><h2>إدارة فيديوهات الشروحات</h2><p class="muted">أضف فيديوهات المكتبة العامة، وانشرها للزوار أو احفظها كمسودات.</p></div></div>
<div class="form-layout"><section class="panel form-panel"><h3>{{ "تعديل فيديو" if video else "نشر فيديو جديد" }}</h3><form method="post" enctype="multipart/form-data"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><label>العنوان<input name="title" required maxlength="180" value="{{ video.title if video else '' }}" placeholder="مثال: طريقة شراء رقم"></label><label>الوصف<textarea name="description" rows="4" maxlength="1000" placeholder="اكتب وصفاً مختصراً للفيديو">{{ video.description if video else '' }}</textarea></label><label>التصنيف أو الوسم<input name="tag" maxlength="60" value="{{ video.tag if video else '' }}" placeholder="مثال: الشراء"></label><label>رابط الفيديو الخارجي <span class="optional">لا يستهلك مساحة على الخادم</span><input type="url" name="video_url" maxlength="2048" value="{{ video.video_url if video else '' }}" placeholder="https://..." dir="ltr"></label><label>أو ملف فيديو محلي <span class="optional">اختياري</span><input type="file" name="video" accept=".mp4,.webm,.ogg,.ogv,.mov,video/*"></label><label class="switch-line"><input type="checkbox" name="is_active" value="1" {{ "checked" if not video or video.is_active }}><span class="switch"></span><span><b>نشر الفيديو للعامة</b><small>عند إلغاء الاختيار يُحفظ كمسودة ولا يظهر في /how.</small></span></label><div class="form-actions"><button class="btn primary" type="submit">{{ "حفظ التعديلات" if video else "نشر الفيديو" }}</button>{% if video %}<a class="btn soft" href="{{ url_for('how_videos') }}">إلغاء</a>{% endif %}</div></form></section><aside class="action-card"><p class="eyebrow">المشغل</p><h3>مشغل خاص بالصفحة</h3><p>أدخل رابط HTTPS من YouTube أو Vimeo أو رابط ملف فيديو مباشر، أو ارفع ملفاً محلياً.</p><p class="muted">الفيديوهات المرتبطة تُعرض من مصدرها ولا تُخزّن على الخادم.</p></aside></div>
<section class="panel table-panel"><div class="panel-head"><div><p class="eyebrow">المكتبة الحالية</p><h3>الفيديوهات <span class="count-pill">{{ videos|length }}</span></h3></div></div><div class="table-wrap"><table><thead><tr><th>العنوان</th><th>التصنيف</th><th>الحالة</th><th>المصدر</th><th>أضيف في</th><th></th></tr></thead><tbody>{% for item in videos %}<tr><td><b>{{ item.title }}</b><small>{{ item.description }}</small></td><td>{{ item.tag or "شرح" }}</td><td><span class="badge {{ "available" if item.is_active else "hidden" }}">{{ "منشور" if item.is_active else "مسودة" }}</span></td><td class="mono">{{ "رابط خارجي" if item.video_url else (item.original_name or item.filename) }}</td><td class="subtle">{{ item.created_at }}</td><td><a class="table-link" href="{{ url_for('how_video_edit', video_id=item.id) }}">تعديل</a> <form method="post" action="{{ url_for('how_video_toggle', video_id=item.id) }}" style="display:inline"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="table-link" type="submit">{{ "إخفاء" if item.is_active else "نشر" }}</button></form> <form method="post" action="{{ url_for('how_video_delete', video_id=item.id) }}" style="display:inline"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="table-link danger-link" type="submit" data-confirm="سيتم حذف الفيديو أو رابطه نهائياً. هل تريد المتابعة؟">حذف</button></form></td></tr>{% else %}<tr><td colspan="6" class="empty">لا توجد فيديوهات مضافة بعد.</td></tr>{% endfor %}</tbody></table></div></section>
{% endblock %}
""", video=video, videos=videos)


_original_how_videos_template = _how_videos_template


def _how_videos_template(video=None, videos=()):
    html = _original_how_videos_template(video=video, videos=videos)
    html = html.replace(
        '<div class="page-bar">',
        '<div class="page-bar how-videos-page-bar">',
        1,
    ).replace(
        '<div class="form-layout">',
        '<div class="form-layout how-videos-layout">',
        1,
    )
    video_admin_styles = r"""
<style id="how-videos-admin-refresh">
.how-videos-page-bar{position:relative;overflow:hidden;margin:0 0 22px;padding:25px 28px;border:1px solid #dce5f4;border-radius:22px;background:radial-gradient(circle at 5% 0,#e6edff 0,transparent 42%),linear-gradient(135deg,#fff 0%,#f7f9ff 65%,#effaf8 100%);box-shadow:0 15px 38px rgba(29,47,84,.07)}
.how-videos-page-bar:after{content:"▶";position:absolute;inset-inline-end:28px;top:50%;transform:translateY(-50%);width:64px;height:64px;display:grid;place-items:center;border:1px solid #d9e4fb;border-radius:20px;background:#fff;color:#526df4;font-size:24px;box-shadow:0 12px 25px rgba(65,90,180,.12)}
.how-videos-page-bar h2{margin:4px 84px 5px 0;font-size:clamp(21px,3vw,30px);letter-spacing:-.5px}
.how-videos-page-bar .muted{max-width:680px;margin:0 84px 0 0;line-height:1.8}
.how-videos-page-bar .eyebrow{color:#586de0;font-weight:800;letter-spacing:.08em}
.how-videos-layout{display:grid;grid-template-columns:minmax(300px,.82fr) minmax(0,1.18fr);align-items:start;gap:20px}
.how-videos-layout .panel{min-width:0;padding:22px;border:1px solid #e2e8f2;border-radius:21px;background:linear-gradient(160deg,#fff,#fbfcff);box-shadow:0 14px 34px rgba(25,42,76,.06)}
.how-videos-layout .form-panel{position:static}
.how-videos-layout .panel h3{margin:0 0 18px;color:#172746;font-size:17px}
.how-videos-layout .form-panel form{display:grid;gap:14px}
.how-videos-layout .form-panel label{display:grid;gap:7px;color:#253653;font-size:12px;font-weight:700}
.how-videos-layout .form-panel input:not([type=checkbox]),.how-videos-layout .form-panel textarea{width:100%;min-height:42px;padding:10px 12px;border:1px solid #dce4f0;border-radius:11px;background:#fff;color:#172746;font:inherit;outline:none;transition:border-color .18s,box-shadow .18s}
.how-videos-layout .form-panel textarea{min-height:100px;resize:vertical}
.how-videos-layout .form-panel input[type=file]{padding:9px;background:#f8faff}
.how-videos-layout .form-panel input:focus,.how-videos-layout .form-panel textarea:focus{border-color:#7185f6;box-shadow:0 0 0 3px rgba(91,113,241,.13)}
.how-videos-layout .form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
.how-videos-layout .form-grid .switch-line{grid-column:1/-1;display:flex;align-items:center;gap:10px;padding:12px;border:1px solid #e2e8f4;border-radius:12px;background:#f8faff}
.how-videos-layout .form-grid .switch-line small{display:block;color:#75829a;font-weight:400}
.how-videos-layout .table-panel{overflow:hidden}
.how-videos-layout .panel-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px}
.how-videos-layout .panel-head h3{margin:0}
.how-videos-layout .count-pill{display:inline-grid;min-width:27px;height:27px;place-items:center;margin-inline-start:5px;padding:0 7px;border-radius:999px;background:#edf1ff;color:#5269e9;font-size:12px}
.how-videos-layout .table-wrap{overflow:auto;border:1px solid #e5eaf2;border-radius:14px}
.how-videos-layout table{width:100%;min-width:680px;border-collapse:separate;border-spacing:0}
.how-videos-layout thead th{position:sticky;top:0;padding:12px 11px;background:#f4f7fc;color:#65738d;font-size:10px;text-align:right;white-space:nowrap}
.how-videos-layout tbody td{padding:13px 11px;border-top:1px solid #edf0f5;color:#273754;vertical-align:middle}
.how-videos-layout tbody tr:hover{background:#f8faff}
.how-videos-layout tbody td:first-child b,.how-videos-layout tbody td:first-child small{display:block}
.how-videos-layout tbody td:first-child small{max-width:270px;margin-top:4px;color:#8591a5;line-height:1.6}
.how-videos-layout .badge{display:inline-flex;padding:5px 9px;border-radius:999px;font-size:10px;font-weight:800}
.how-videos-layout .table-link{display:inline-flex;align-items:center;justify-content:center;min-height:32px;padding:5px 10px;border:1px solid #dce4fb;border-radius:9px;background:#f5f7ff;color:#4d63dc;font-weight:700;text-decoration:none}
.how-videos-layout .table-link:hover{background:#eaf0ff}
.how-videos-layout button[type=submit]{min-height:40px;padding:9px 15px;border:0;border-radius:11px;background:linear-gradient(135deg,#526df4,#725cf2);color:#fff;font:inherit;font-weight:800;cursor:pointer;box-shadow:0 8px 18px rgba(82,109,244,.2);transition:transform .18s,filter .18s}
.how-videos-layout button[type=submit]:hover{transform:translateY(-1px);filter:brightness(1.04)}
.how-videos-layout :focus-visible,.how-videos-page-bar a:focus-visible{outline:3px solid #8294ff;outline-offset:3px}
/* Keep the page header in normal flow; the upload card must never float over it while scrolling. */
.how-videos-page-bar{position:relative;z-index:2}
.how-videos-layout .form-panel{position:static!important;top:auto!important}
@media(max-width:1200px){.how-videos-layout{grid-template-columns:minmax(0,1fr)}}
@media(max-width:1000px){.how-videos-layout{grid-template-columns:1fr}.how-videos-layout .form-panel{position:static}}
@media(max-width:600px){.how-videos-page-bar{padding:20px 18px}.how-videos-page-bar:after{inset-inline-end:15px;width:44px;height:44px;border-radius:14px;font-size:18px}.how-videos-page-bar h2{margin-inline-end:52px}.how-videos-page-bar .muted{margin-inline-end:0}.how-videos-layout{gap:14px}.how-videos-layout .panel{padding:16px;border-radius:17px}.how-videos-layout .form-grid{grid-template-columns:1fr}.how-videos-layout .form-grid .switch-line{grid-column:auto}}
@media(prefers-reduced-motion:reduce){.how-videos-layout *{scroll-behavior:auto!important;transition:none!important}}
</style>
"""
    html = html.replace("</head>", video_admin_styles + "</head>", 1)
    current_featured = bool(video and video["is_featured"])
    current_duration = str(video["duration"] if video else "")
    current_duration = (
        current_duration.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    current_order = video["sort_order"] if video else 0
    manager_fields = f"""<div class="form-grid">
<label>صورة الغلاف <span class="optional">اختياري</span><input type="file" name="thumbnail" accept=".jpg,.jpeg,.png,.webp,.gif,image/*"></label>
<label>مدة الفيديو <span class="optional">مثال: 04:32</span><input name="duration" maxlength="20" value="{current_duration or ''}" placeholder="04:32"></label>
<label>ترتيب العرض <input type="number" name="sort_order" min="0" step="1" value="{current_order or 0}"></label>
<label class="switch-line"><input type="checkbox" name="is_featured" value="1" {"checked" if current_featured else ""}><span class="switch"></span><span><b>فيديو مميز</b><small>يظهر في أعلى مكتبة الشروحات.</small></span></label>
</div>"""
    return html.replace("</form>", manager_fields + "</form>", 1)


@app.route("/how/videos", methods=["GET", "POST"])
@login_required
def how_videos():
    _ensure_how_video_schema()
    if request.method == "POST":
        validate_csrf()
        filename = None
        thumbnail_filename = None
        try:
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            tag = request.form.get("tag", "").strip()
            duration = request.form.get("duration", "").strip()[:20]
            try:
                sort_order = max(0, int(request.form.get("sort_order", "0") or 0))
            except ValueError:
                sort_order = 0
            if not title:
                raise ValueError("اكتب عنوان الفيديو.")
            video_url = _validate_how_video_url(request.form.get("video_url", ""))
            upload = request.files.get("video")
            if video_url:
                filename = f"external-{uuid.uuid4().hex}.url"
                mime_type = _how_video_url_mime_type(video_url)
                original_name = "رابط خارجي"
            elif upload and upload.filename:
                filename, mime_type, original_name = _save_how_video_upload(upload)
            else:
                raise ValueError("أدخل رابط HTTPS للفيديو أو ارفع ملف فيديو.")
            thumbnail_filename, thumbnail_original_name = _save_how_thumbnail_upload(
                request.files.get("thumbnail")
            )
            with db_connection() as conn:
                cursor = conn.execute(
                    "INSERT INTO how_videos(title,description,tag,filename,original_name,mime_type,video_url,"
                    "is_active,sort_order,thumbnail_filename,thumbnail_original_name,duration,is_featured) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (title, description, tag, filename, original_name, mime_type, video_url,
                     1 if request.form.get("is_active") == "1" else 0, sort_order,
                     thumbnail_filename, thumbnail_original_name, duration,
                     1 if request.form.get("is_featured") == "1" else 0),
                )
                video_id = cursor.lastrowid
            if request.form.get("is_featured") == "1":
                run("UPDATE how_videos SET is_featured=0 WHERE id<>?", (video_id,))
            audit("نشر فيديو شرح", "فيديو", video_id, title)
            flash("تم حفظ الفيديو في مكتبة الشروحات.", "success")
            return redirect(url_for("how_videos"))
        except (ValueError, OSError) as exc:
            if filename:
                _delete_how_video_file(filename)
            if thumbnail_filename:
                _delete_how_thumbnail_file(thumbnail_filename)
            flash(str(exc), "error")
    videos = fetch_all("SELECT * FROM how_videos ORDER BY sort_order ASC, id DESC")
    return _how_videos_template(videos=videos)


@app.route("/how/videos/<int:video_id>/edit", methods=["GET", "POST"])
@login_required
def how_video_edit(video_id):
    _ensure_how_video_schema()
    video = fetch_one("SELECT * FROM how_videos WHERE id=?", (video_id,))
    if not video:
        abort(404)
    if request.method == "POST":
        validate_csrf()
        new_filename = None
        new_thumbnail_filename = None
        old_filename = video["filename"]
        old_thumbnail_filename = video["thumbnail_filename"]
        try:
            title = request.form.get("title", "").strip()
            if not title:
                raise ValueError("اكتب عنوان الفيديو.")
            description = request.form.get("description", "").strip()
            tag = request.form.get("tag", "").strip()
            duration = request.form.get("duration", "").strip()[:20]
            try:
                sort_order = max(0, int(request.form.get("sort_order", "0") or 0))
            except ValueError:
                sort_order = 0
            video_url = _validate_how_video_url(request.form.get("video_url", ""))
            upload = request.files.get("video")
            if video_url:
                if video_url == (video["video_url"] or "") and not (upload and upload.filename):
                    new_filename = old_filename
                else:
                    new_filename = f"external-{uuid.uuid4().hex}.url"
                mime_type = _how_video_url_mime_type(video_url)
                original_name = "رابط خارجي"
            elif upload and upload.filename:
                new_filename, mime_type, original_name = _save_how_video_upload(upload)
                video_url = ""
            else:
                new_filename, mime_type, original_name = old_filename, video["mime_type"], video["original_name"]
                video_url = video["video_url"] or ""
            thumbnail_upload = request.files.get("thumbnail")
            if thumbnail_upload and thumbnail_upload.filename:
                new_thumbnail_filename, thumbnail_original_name = _save_how_thumbnail_upload(
                    thumbnail_upload
                )
            else:
                new_thumbnail_filename = old_thumbnail_filename
                thumbnail_original_name = video["thumbnail_original_name"]
            run(
                "UPDATE how_videos SET title=?,description=?,tag=?,filename=?,original_name=?,mime_type=?,video_url=?,"
                "is_active=?,sort_order=?,thumbnail_filename=?,thumbnail_original_name=?,duration=?,is_featured=? WHERE id=?",
                (title, description, tag, new_filename, original_name, mime_type, video_url,
                 1 if request.form.get("is_active") == "1" else 0, sort_order,
                 new_thumbnail_filename, thumbnail_original_name, duration,
                 1 if request.form.get("is_featured") == "1" else 0, video_id),
            )
            if new_filename != old_filename:
                _delete_how_video_file(old_filename)
            if new_thumbnail_filename != old_thumbnail_filename:
                _delete_how_thumbnail_file(old_thumbnail_filename)
            if request.form.get("is_featured") == "1":
                run("UPDATE how_videos SET is_featured=0 WHERE id<>?", (video_id,))
            audit("تعديل فيديو شرح", "فيديو", video_id, title)
            flash("تم حفظ تعديلات الفيديو.", "success")
            return redirect(url_for("how_videos"))
        except (ValueError, OSError) as exc:
            if new_filename and new_filename != old_filename:
                _delete_how_video_file(new_filename)
            if new_thumbnail_filename and new_thumbnail_filename != old_thumbnail_filename:
                _delete_how_thumbnail_file(new_thumbnail_filename)
            flash(str(exc), "error")
            video = fetch_one("SELECT * FROM how_videos WHERE id=?", (video_id,))
    videos = fetch_all("SELECT * FROM how_videos ORDER BY sort_order ASC, id DESC")
    return _how_videos_template(video=video, videos=videos)


@app.post("/how/videos/<int:video_id>/toggle")
@login_required
def how_video_toggle(video_id):
    _ensure_how_video_schema()
    validate_csrf()
    video = fetch_one("SELECT title,is_active FROM how_videos WHERE id=?", (video_id,))
    if not video:
        abort(404)
    new_status = 0 if video["is_active"] else 1
    run("UPDATE how_videos SET is_active=? WHERE id=?", (new_status, video_id))
    audit("تغيير نشر فيديو شرح", "فيديو", video_id, video["title"])
    flash("تم نشر الفيديو." if new_status else "تم إخفاء الفيديو.", "success")
    return redirect(url_for("how_videos"))


@app.post("/how/videos/<int:video_id>/delete")
@login_required
def how_video_delete(video_id):
    _ensure_how_video_schema()
    validate_csrf()
    video = fetch_one(
        "SELECT filename,title,thumbnail_filename FROM how_videos WHERE id=?",
        (video_id,),
    )
    if not video:
        abort(404)
    run("DELETE FROM how_videos WHERE id=?", (video_id,))
    _delete_how_video_file(video["filename"])
    _delete_how_thumbnail_file(video["thumbnail_filename"])
    audit("حذف فيديو شرح", "فيديو", video_id, video["title"])
    flash("تم حذف الفيديو وملفه.", "success")
    return redirect(url_for("how_videos"))


try:
    _base_template = INLINE_TEMPLATES.get("base.html", "")
    if "how_videos" not in _base_template:
        _base_template = _base_template.replace(
            '<a href="{{ url_for(\'sessions\') }}"',
            '<a href="{{ url_for(\'how_videos\') }}" class="{{ \'active\' if request.endpoint in [\'how_videos\',\'how_video_edit\'] else \'\' }}"><i>▶</i> فيديوهات الشروحات</a>\n      <a href="{{ url_for(\'sessions\') }}"',
            1,
        )
        INLINE_TEMPLATES["base.html"] = _base_template
        app.jinja_loader = DictLoader(INLINE_TEMPLATES)
except Exception as _template_feature_error:
    print(f"تعذر إضافة رابط فيديوهات الشروحات إلى اللوحة: {_template_feature_error}")

app.config["MAX_CONTENT_LENGTH"] = 512 * 1024 * 1024

def _backup_local_managed_sessions():
    rows = db_exec(
        "SELECT session_file FROM numbers WHERE session_file IS NOT NULL AND session_file != ''",
        fetch="all") or []
    rows += db_exec(
        "SELECT session_file FROM imported_sessions WHERE session_file IS NOT NULL AND session_file != ''",
        fetch="all") or []
    root = os.path.abspath(SESSIONS_DIR)
    paths = set()
    for row in rows:
        if not row or not row[0]:
            continue
        resolved = os.path.abspath(resolve_session_name(str(row[0])))
        try:
            if os.path.commonpath((resolved, root)) == root:
                paths.add(str(row[0]))
        except ValueError:
            continue
    success = sum(1 for path in paths if backup_session_file(path))
    return success, len(paths) - success, len(paths)


def _session_backup_once():
    try:
        success, failed, total = _backup_local_managed_sessions()
        if total:
            print(f"نسخ جلسات هذا البوت: {success}/{total}؛ المتعذر: {failed}", flush=True)
    except Exception as exc:
        print(f"تعذر النسخ الدوري لجلسات هذا البوت: {type(exc).__name__}", flush=True)


def _session_backup_loop():
    while True:
        time.sleep(300)
        _session_backup_once()


def _start_periodic_session_backups():
    _session_backup_once()
    threading.Thread(
        target=_session_backup_loop, name="managed-session-backup", daemon=True
    ).start()


# ===== تشغيل موحد: Telegram bot + Flask owner dashboard =====
def run_merged_services():
    init_db()
    _start_periodic_session_backups()
    repair_historical_sales()
    _start_loop()
    signal.signal(signal.SIGTERM, graceful_shutdown)
    signal.signal(signal.SIGINT, graceful_shutdown)
    run_async(restore_listed_number_monitors())
    run_async(restore_imported_sessions_monitors())
    start_ton_payment_monitor()
    start_payment_account_monitor()
    dashboard_thread = threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=int(os.getenv("PORT", "20048")), debug=False, use_reloader=False),
        name="owner-dashboard", daemon=True
    )
    dashboard_thread.start()
    print(f"البوت ولوحة المالك يعملان معاً؛ قاعدة البيانات: {DB_NAME}")
    while True:
        try:
            bot.infinity_polling(timeout=30, long_polling_timeout=20, none_stop=True, skip_pending=True)
        except KeyboardInterrupt:
            graceful_shutdown()
            break
        except Exception as exc:
            print(f"خطأ في Telegram polling: {exc}")
            time.sleep(5)

if __name__ == "__main__":
    run_merged_services()
