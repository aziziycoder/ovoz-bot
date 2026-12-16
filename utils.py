import csv
import html
import io
import logging
import threading
import time
from typing import Any

import telebot
from telebot.apihelper import ApiTelegramException

import config
import database as db
import keyboards as kb

logger = logging.getLogger(__name__)

SUBSCRIBED_STATUSES = {"member", "administrator", "creator"}

_bot_username_cache: str | None = None
_refresh_lock = threading.Lock()
_refresh_timer: threading.Timer | None = None
_last_refresh_ts: float = 0.0
REFRESH_COOLDOWN_SEC = 4.0


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


def _normalize_chat_id(username_or_id: str) -> int | str:
    raw = username_or_id.strip()
    if raw.lstrip("-").isdigit():
        return int(raw)
    return raw


def get_unsubscribed_channels(bot: telebot.TeleBot, user_id: int) -> list[dict[str, Any]]:
    """Returns active mandatory channels that the user has NOT joined yet."""
    channels = db.get_active_channels()
    missing: list[dict[str, Any]] = []

    for ch in channels:
        chat_id = _normalize_chat_id(ch["username"])
        try:
            member = bot.get_chat_member(chat_id, user_id)
            if member.status not in SUBSCRIBED_STATUSES:
                missing.append(ch)
        except ApiTelegramException as exc:
            logger.warning(
                "Kanal obunasini tekshirishda xatolik (%s, user=%s): %s",
                ch["username"],
                user_id,
                exc,
            )
            missing.append(ch)
        except Exception as exc:
            logger.exception("Kutilmagan xatolik (%s): %s", ch["username"], exc)
            missing.append(ch)

    return missing


def format_results_chunks(
    results: list[dict[str, Any]],
    total_votes: int,
    title: str = "📊 <b>So‘rovnoma natijalari</b>",
    limit: int | None = None,
) -> list[str]:
    """Formats leaderboard into Telegram-safe message chunks (< 4000 chars)."""
    items = results[:limit] if limit else results
    header = f"{title}\n🗳 Jami ovozlar: <b>{total_votes}</b>\n\n"

    if not items:
        return [header + "Hozircha tashkilotlar mavjud emas."]

    chunks: list[str] = []
    current = header

    for idx, org in enumerate(items, start=1):
        votes = org["vote_count"]
        pct = (votes / total_votes * 100) if total_votes > 0 else 0.0
        if idx == 1 and votes > 0:
            medal = "🥇"
        elif idx == 2 and votes > 0:
            medal = "🥈"
        elif idx == 3 and votes > 0:
            medal = "🥉"
        else:
            medal = f"{idx}."

        mfy_part = f" ({html.escape(org['mfy'])})" if org.get("mfy") else ""
        line = (
            f"{medal} <b>{org['number']}-sonli MTT</b>{mfy_part} — "
            f"<b>{votes}</b> ovoz ({pct:.1f}%)\n"
        )

        if len(current) + len(line) > 3800:
            chunks.append(current)
            current = line
        else:
            current += line

    if current:
        chunks.append(current)

    return chunks


def get_bot_username(bot: telebot.TeleBot) -> str:
    global _bot_username_cache
    if not _bot_username_cache:
        _bot_username_cache = bot.get_me().username
    return _bot_username_cache


def refresh_channel_posts_now(bot: telebot.TeleBot) -> tuple[int, int]:
    """Immediately updates reply_markup vote counts on all tracked channel posts."""
    posts = db.get_channel_posts()
    if not posts:
        return 0, 0

    orgs = db.get_organizations_with_votes()
    bot_username = get_bot_username(bot)
    markup = kb.channel_post_kb(orgs, bot_username)

    updated = 0
    failed = 0
    for post in posts:
        chat_id = _normalize_chat_id(post["chat_id"])
        msg_id = int(post["message_id"])
        try:
            bot.edit_message_reply_markup(
                chat_id=chat_id,
                message_id=msg_id,
                reply_markup=markup,
            )
            updated += 1
        except ApiTelegramException as exc:
            desc = str(exc).lower()
            if "message is not modified" in desc:
                updated += 1
            elif "message to edit not found" in desc or "chat not found" in desc:
                logger.info("O'chirilgan kanal posti ro'yxatdan olib tashlandi: %s/%s", chat_id, msg_id)
                db.delete_channel_post(post["id"])
                failed += 1
            else:
                logger.warning("Kanal postini yangilashda xatolik (%s/%s): %s", chat_id, msg_id, exc)
                failed += 1
        except Exception as exc:
            logger.exception("Kanal postini yangilashda kutilmagan xatolik: %s", exc)
            failed += 1

    return updated, failed


def schedule_channel_posts_refresh(bot: telebot.TeleBot) -> None:
    """Debounced background refresh so rapid votes don't hit Telegram rate limits."""
    global _refresh_timer, _last_refresh_ts

    def _run() -> None:
        global _refresh_timer, _last_refresh_ts
        with _refresh_lock:
            _refresh_timer = None
            _last_refresh_ts = time.monotonic()
        refresh_channel_posts_now(bot)

    with _refresh_lock:
        if _refresh_timer is not None:
            return
        elapsed = time.monotonic() - _last_refresh_ts
        delay = max(0.5, REFRESH_COOLDOWN_SEC - elapsed)
        _refresh_timer = threading.Timer(delay, _run)
        _refresh_timer.daemon = True
        _refresh_timer.start()


def generate_results_csv(results: list[dict[str, Any]], total_votes: int) -> bytes:
    """Generates a UTF-8 BOM CSV file that opens cleanly in Microsoft Excel."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "O'rin",
            "MTT raqami",
            "Tashkilot nomi",
            "MFY",
            "Manzil",
            "Direktor",
            "Ovozlar soni",
            "Foiz (%)",
            "Holati",
        ]
    )

    for idx, org in enumerate(results, start=1):
        votes = org["vote_count"]
        pct = (votes / total_votes * 100) if total_votes > 0 else 0.0
        writer.writerow(
            [
                idx,
                org["number"],
                org["name"],
                org.get("mfy", ""),
                org.get("address", ""),
                org.get("director", ""),
                votes,
                f"{pct:.2f}",
                "Faol" if org.get("is_active", True) else "Nofaol",
            ]
        )

    return output.getvalue().encode("utf-8-sig")
