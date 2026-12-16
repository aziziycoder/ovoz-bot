from typing import Any

from telebot import types

import config


# ---------------- USER KEYBOARDS ---------------- #

def main_menu_kb(is_admin_user: bool = False) -> types.ReplyKeyboardMarkup:
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(types.KeyboardButton("🗳 Ovoz berish"))
    kb.row(types.KeyboardButton("📊 Natijalar"), types.KeyboardButton("ℹ️ Tanlov haqida"))
    if is_admin_user:
        kb.row(types.KeyboardButton("🛠 Admin panel"))
    return kb


def subscription_kb(
    channels: list[dict[str, Any]],
    pending_org_id: int | None = None,
) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    for ch in channels:
        kb.add(
            types.InlineKeyboardButton(
                text=f"📢 {ch['title']}",
                url=ch["url"],
            )
        )
    cb_data = f"check_sub:{pending_org_id}" if pending_org_id else "check_sub"
    kb.add(
        types.InlineKeyboardButton(
            text="✅ Obunani tekshirish",
            callback_data=cb_data,
        )
    )
    return kb


def channel_post_kb(
    orgs_with_votes: list[dict[str, Any]],
    bot_username: str,
) -> types.InlineKeyboardMarkup:
    """Inline URL buttons for a Telegram channel post: each button deep-links into the bot."""
    kb = types.InlineKeyboardMarkup(row_width=1)
    for org in orgs_with_votes:
        mfy_part = f" — {org['mfy']}" if org.get("mfy") else ""
        label = f"{org['number']}-sonli MTT{mfy_part} ({org['vote_count']})"
        url = f"https://t.me/{bot_username}?start=vote_{org['id']}"
        kb.add(types.InlineKeyboardButton(text=label[:64], url=url))
    return kb


def organizations_page_kb(
    orgs: list[dict[str, Any]],
    page: int = 0,
) -> tuple[types.InlineKeyboardMarkup, int]:
    per_page = config.ITEMS_PER_PAGE
    total_pages = max(1, (len(orgs) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))

    start = page * per_page
    end = start + per_page
    page_orgs = orgs[start:end]

    kb = types.InlineKeyboardMarkup(row_width=1)
    for org in page_orgs:
        mfy_label = f" — {org['mfy']}" if org.get("mfy") else ""
        btn_text = f"🏫 {org['number']}-sonli MTT{mfy_label}"
        kb.add(
            types.InlineKeyboardButton(
                text=btn_text[:64],
                callback_data=f"org_view:{org['id']}:{page}",
            )
        )

    nav_buttons: list[types.InlineKeyboardButton] = []
    if page > 0:
        nav_buttons.append(
            types.InlineKeyboardButton("⬅️ Oldingi", callback_data=f"org_page:{page - 1}")
        )
    nav_buttons.append(
        types.InlineKeyboardButton(f"📄 {page + 1}/{total_pages}", callback_data="noop")
    )
    if page < total_pages - 1:
        nav_buttons.append(
            types.InlineKeyboardButton("Keyingi ➡️", callback_data=f"org_page:{page + 1}")
        )
    kb.row(*nav_buttons)

    kb.add(
        types.InlineKeyboardButton(
            text="🔍 Raqam yoki MFY bo‘yicha qidirish",
            callback_data="org_search",
        )
    )
    return kb, total_pages


def search_results_kb(orgs: list[dict[str, Any]]) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    for org in orgs:
        mfy_label = f" — {org['mfy']}" if org.get("mfy") else ""
        kb.add(
            types.InlineKeyboardButton(
                text=f"🏫 {org['number']}-sonli MTT{mfy_label}"[:64],
                callback_data=f"org_view:{org['id']}:0",
            )
        )
    kb.add(
        types.InlineKeyboardButton("🔍 Qayta qidirish", callback_data="org_search"),
        types.InlineKeyboardButton("📋 Barcha ro‘yxat", callback_data="org_page:0"),
    )
    return kb


def organization_confirm_kb(org_id: int, page: int = 0) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton(
            text="✅ Ha, shu tashkilotga ovoz beraman",
            callback_data=f"vote_confirm:{org_id}",
        ),
        types.InlineKeyboardButton(
            text="🔙 Ro‘yxatga qaytish",
            callback_data=f"org_page:{page}",
        ),
    )
    return kb


# ---------------- ADMIN KEYBOARDS ---------------- #

def admin_menu_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.row(
        types.InlineKeyboardButton("📊 Statistika", callback_data="adm:stats"),
        types.InlineKeyboardButton("🏆 To‘liq reyting", callback_data="adm:full_results"),
    )
    kb.row(
        types.InlineKeyboardButton("📣 Kanalga post tashlash", callback_data="adm:post_menu"),
    )
    kb.row(
        types.InlineKeyboardButton("📥 Excel (CSV) eksport", callback_data="adm:export_csv"),
    )
    kb.row(
        types.InlineKeyboardButton("📢 Kanallar", callback_data="adm:channels"),
        types.InlineKeyboardButton("🏫 Tashkilotlar", callback_data="adm:orgs:0"),
    )
    kb.row(
        types.InlineKeyboardButton("⚙️ Sozlamalar", callback_data="adm:settings"),
        types.InlineKeyboardButton("📨 Xabar tarqatish", callback_data="adm:broadcast"),
    )
    return kb


def admin_post_menu_kb(
    channels: list[dict[str, Any]],
    posts_count: int,
) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    for ch in channels:
        kb.add(
            types.InlineKeyboardButton(
                text=f"📣 Joylash: {ch['title']} ({ch['username']})",
                callback_data=f"adm:post_target:{ch['id']}",
            )
        )
    kb.add(
        types.InlineKeyboardButton(
            text="✍️ Boshqa kanalga joylash (@username / ID)",
            callback_data="adm:post_target:custom",
        )
    )
    if posts_count > 0:
        kb.add(
            types.InlineKeyboardButton(
                text=f"🔄 Postlardagi ovozlarni yangilash ({posts_count} ta)",
                callback_data="adm:post_refresh",
            )
        )
    kb.add(types.InlineKeyboardButton("🔙 Admin menyuga qaytish", callback_data="adm:home"))
    return kb


def admin_post_photo_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("⏭ Rasmsiz (faqat matn)", callback_data="adm:post_no_photo"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="adm:post_cancel"),
    )
    return kb


def admin_post_text_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton(
            "📝 Tayyor eʼlon matnidan foydalanish",
            callback_data="adm:post_default_text",
        ),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="adm:post_cancel"),
    )
    return kb


def admin_back_kb() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🔙 Admin menyuga qaytish", callback_data="adm:home"))
    return kb


def admin_channels_kb(channels: list[dict[str, Any]]) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    for ch in channels:
        kb.add(
            types.InlineKeyboardButton(
                text=f"🗑 O‘chirish: {ch['username']}",
                callback_data=f"adm:ch_del:{ch['id']}",
            )
        )
    kb.add(
        types.InlineKeyboardButton("➕ Yangi kanal qo‘shish", callback_data="adm:ch_add"),
        types.InlineKeyboardButton("🔙 Admin menyuga qaytish", callback_data="adm:home"),
    )
    return kb


def admin_settings_kb(
    voting_open: bool,
    show_results: bool,
) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=1)
    vote_label = "🔴 Ovoz berishni yopish" if voting_open else "🟢 Ovoz berishni ochish"
    res_label = (
        "🙈 Natijalarni foydalanuvchilardan yashirish"
        if show_results
        else "👁 Natijalarni foydalanuvchilarga ko‘rsatish"
    )
    kb.add(
        types.InlineKeyboardButton(vote_label, callback_data="adm:toggle_voting"),
        types.InlineKeyboardButton(res_label, callback_data="adm:toggle_results"),
        types.InlineKeyboardButton("📅 Muddatni o‘zgartirish", callback_data="adm:set_deadline"),
        types.InlineKeyboardButton("🔙 Admin menyuga qaytish", callback_data="adm:home"),
    )
    return kb


def admin_orgs_kb(
    orgs: list[dict[str, Any]],
    page: int = 0,
) -> tuple[types.InlineKeyboardMarkup, int]:
    per_page = 10
    total_pages = max(1, (len(orgs) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))

    start = page * per_page
    page_orgs = orgs[start : start + per_page]

    kb = types.InlineKeyboardMarkup(row_width=1)
    for org in page_orgs:
        status_icon = "✅" if org["is_active"] else "❌"
        mfy_label = f" ({org['mfy']})" if org.get("mfy") else ""
        kb.add(
            types.InlineKeyboardButton(
                text=f"{status_icon} {org['number']}-sonli MTT{mfy_label}"[:64],
                callback_data=f"adm:org_toggle:{org['id']}:{page}",
            )
        )

    nav: list[types.InlineKeyboardButton] = []
    if page > 0:
        nav.append(types.InlineKeyboardButton("⬅️", callback_data=f"adm:orgs:{page - 1}"))
    nav.append(types.InlineKeyboardButton(f"{page + 1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        nav.append(types.InlineKeyboardButton("➡️", callback_data=f"adm:orgs:{page + 1}"))
    kb.row(*nav)

    kb.add(
        types.InlineKeyboardButton("➕ Yangi tashkilot qo‘shish", callback_data="adm:org_add"),
        types.InlineKeyboardButton("🔙 Admin menyuga qaytish", callback_data="adm:home"),
    )
    return kb, total_pages
