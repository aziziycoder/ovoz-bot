import html
import io
import logging
import time
from datetime import datetime

import telebot
from telebot import types
from telebot.apihelper import ApiTelegramException

import config
import database as db
import keyboards as kb
import utils

logger = logging.getLogger(__name__)

# Temporary in-memory drafts for admin channel posting: {admin_user_id: {"target": str, "photo_id": str | None}}
_post_drafts: dict[int, dict] = {}


def _admin_home_text() -> str:
    users_count = db.get_users_count()
    votes_count = db.get_total_votes()
    voting_open = db.get_setting("voting_open", "true").lower() == "true"
    show_results = db.get_setting("show_results_to_users", "true").lower() == "true"
    deadline = db.get_setting("deadline", config.VOTING_DEADLINE_DEFAULT)

    return (
        "🛠 <b>Admin panel</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{users_count}</b>\n"
        f"🗳 Jami ovozlar: <b>{votes_count}</b>\n"
        f"📌 Ovoz berish: <b>{'🟢 Ochiq' if voting_open else '🔴 Yopiq'}</b>\n"
        f"👁 Natijalar ko‘rinishi: <b>{'Ochiq' if show_results else 'Yashirin'}</b>\n"
        f"📅 Muddat: <b>{html.escape(deadline)}</b>"
    )


def _settings_text() -> tuple[str, bool, bool]:
    voting_open = db.get_setting("voting_open", "true").lower() == "true"
    show_results = db.get_setting("show_results_to_users", "true").lower() == "true"
    deadline = db.get_setting("deadline", config.VOTING_DEADLINE_DEFAULT)

    text = (
        "⚙️ <b>Bot sozlamalari</b>\n\n"
        f"📌 Ovoz berish holati: <b>{'🟢 Ochiq' if voting_open else '🔴 Yopiq'}</b>\n"
        f"👁 Foydalanuvchilarga natijalar: <b>{'Ko‘rinadi' if show_results else 'Yashirin'}</b>\n"
        f"📅 Ovoz berish muddati: <b>{html.escape(deadline)}</b> (Toshkent vaqti)"
    )
    return text, voting_open, show_results


def _channels_text(channels: list[dict]) -> str:
    if not channels:
        return "📢 <b>Majburiy obuna kanallari</b>\n\nHozircha kanallar qo‘shilmagan."
    lines = ["📢 <b>Majburiy obuna kanallari</b>\n"]
    for idx, ch in enumerate(channels, start=1):
        lines.append(
            f"{idx}. <b>{html.escape(ch['title'])}</b> — {html.escape(ch['username'])}\n"
            f"   🔗 {html.escape(ch['url'])}"
        )
    lines.append("\n<i>Eslatma: Bot ushbu kanallarda admin bo‘lishi shart!</i>")
    return "\n".join(lines)


def register_admin_handlers(bot: telebot.TeleBot) -> None:
    @bot.message_handler(commands=["admin"])
    @bot.message_handler(func=lambda m: m.text == "🛠 Admin panel")
    def handle_admin_entry(message: types.Message) -> None:
        if not utils.is_admin(message.from_user.id):
            bot.send_message(message.chat.id, "⛔️ Sizda admin huquqi yo‘q.")
            return
        bot.send_message(
            message.chat.id,
            _admin_home_text(),
            parse_mode="HTML",
            reply_markup=kb.admin_menu_kb(),
        )

    @bot.callback_query_handler(func=lambda c: c.data.startswith("adm:"))
    def handle_admin_callbacks(call: types.CallbackQuery) -> None:
        if not utils.is_admin(call.from_user.id):
            bot.answer_callback_query(call.id, "⛔️ Ruxsat yo‘q!", show_alert=True)
            return

        action = call.data
        chat_id = call.message.chat.id
        msg_id = call.message.message_id

        # ---- HOME ---- #
        if action == "adm:home":
            try:
                bot.edit_message_text(
                    _admin_home_text(),
                    chat_id,
                    msg_id,
                    parse_mode="HTML",
                    reply_markup=kb.admin_menu_kb(),
                )
            except ApiTelegramException:
                pass
            bot.answer_callback_query(call.id)
            return

        # ---- STATS (TOP 10) ---- #
        if action == "adm:stats":
            users_count = db.get_users_count()
            total_votes = db.get_total_votes()
            results = db.get_results(include_inactive=False)
            participation = (total_votes / users_count * 100) if users_count > 0 else 0.0

            header = (
                "📊 <b>Statistika (Top 10)</b>\n"
                f"👥 Foydalanuvchilar: <b>{users_count}</b>\n"
                f"🗳 Ovoz berganlar: <b>{total_votes}</b> ({participation:.1f}%)\n"
            )
            chunks = utils.format_results_chunks(results, total_votes, title=header, limit=10)
            try:
                bot.edit_message_text(
                    chunks[0],
                    chat_id,
                    msg_id,
                    parse_mode="HTML",
                    reply_markup=kb.admin_back_kb(),
                )
            except ApiTelegramException:
                pass
            bot.answer_callback_query(call.id)
            return

        # ---- FULL RESULTS ---- #
        if action == "adm:full_results":
            bot.answer_callback_query(call.id, "To‘liq reyting yuborilmoqda...")
            results = db.get_results(include_inactive=False)
            total_votes = db.get_total_votes()
            chunks = utils.format_results_chunks(
                results, total_votes, title="🏆 <b>To‘liq reyting (barcha MTTlar)</b>"
            )
            for chunk in chunks:
                bot.send_message(chat_id, chunk, parse_mode="HTML")
            return

        # ---- EXPORT CSV ---- #
        if action == "adm:export_csv":
            bot.answer_callback_query(call.id, "Fayl tayyorlanmoqda...")
            results = db.get_results(include_inactive=True)
            total_votes = db.get_total_votes()
            csv_bytes = utils.generate_results_csv(results, total_votes)

            now_str = datetime.now(config.TASHKENT_TZ).strftime("%Y%m%d_%H%M")
            file_obj = io.BytesIO(csv_bytes)
            file_obj.name = f"ovoz_natijalar_{now_str}.csv"

            bot.send_document(
                chat_id,
                file_obj,
                caption=f"📥 So‘rovnoma natijalari (Jami ovozlar: <b>{total_votes}</b>)",
                parse_mode="HTML",
            )
            return

        # ---- CHANNELS ---- #
        if action == "adm:channels":
            channels = db.get_active_channels()
            try:
                bot.edit_message_text(
                    _channels_text(channels),
                    chat_id,
                    msg_id,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                    reply_markup=kb.admin_channels_kb(channels),
                )
            except ApiTelegramException:
                pass
            bot.answer_callback_query(call.id)
            return

        if action.startswith("adm:ch_del:"):
            ch_id = int(action.split(":")[2])
            db.remove_channel(ch_id)
            channels = db.get_active_channels()
            bot.answer_callback_query(call.id, "🗑 Kanal o‘chirildi.")
            try:
                bot.edit_message_text(
                    _channels_text(channels),
                    chat_id,
                    msg_id,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                    reply_markup=kb.admin_channels_kb(channels),
                )
            except ApiTelegramException:
                pass
            return

        if action == "adm:ch_add":
            bot.answer_callback_query(call.id)
            msg = bot.send_message(
                chat_id,
                "➕ <b>Yangi kanal qo‘shish</b>\n\n"
                "Quyidagi formatda yuboring:\n"
                "<code>@kanal_username | Kanal nomi</code>\n\n"
                "Yoki yopiq kanal bo‘lsa:\n"
                "<code>-1001234567890 | Kanal nomi | https://t.me/+inviteLink</code>\n\n"
                "Bekor qilish uchun /cancel yuboring.",
                parse_mode="HTML",
            )
            bot.register_next_step_handler(msg, _process_add_channel)
            return

        # ---- ORGANIZATIONS ---- #
        if action.startswith("adm:orgs:"):
            page = int(action.split(":")[2])
            orgs = db.get_all_organizations()
            markup, _ = kb.admin_orgs_kb(orgs, page=page)
            active_cnt = sum(1 for o in orgs if o["is_active"])
            text = (
                "🏫 <b>Tashkilotlarni boshqarish</b>\n\n"
                f"Jami: <b>{len(orgs)}</b> ta (Faol: <b>{active_cnt}</b> ta)\n"
                "<i>Faol/nofaol holatini o‘zgartirish uchun tashkilot ustiga bosing:</i>"
            )
            try:
                bot.edit_message_text(
                    text, chat_id, msg_id, parse_mode="HTML", reply_markup=markup
                )
            except ApiTelegramException:
                pass
            bot.answer_callback_query(call.id)
            return

        if action.startswith("adm:org_toggle:"):
            parts = action.split(":")
            org_id = int(parts[2])
            page = int(parts[3])
            new_state = db.toggle_organization_active(org_id)
            bot.answer_callback_query(
                call.id,
                "✅ Faollashtirildi" if new_state else "❌ Nofaol qilindi",
            )
            orgs = db.get_all_organizations()
            markup, _ = kb.admin_orgs_kb(orgs, page=page)
            active_cnt = sum(1 for o in orgs if o["is_active"])
            text = (
                "🏫 <b>Tashkilotlarni boshqarish</b>\n\n"
                f"Jami: <b>{len(orgs)}</b> ta (Faol: <b>{active_cnt}</b> ta)\n"
                "<i>Faol/nofaol holatini o‘zgartirish uchun tashkilot ustiga bosing:</i>"
            )
            try:
                bot.edit_message_text(
                    text, chat_id, msg_id, parse_mode="HTML", reply_markup=markup
                )
            except ApiTelegramException:
                pass
            return

        if action == "adm:org_add":
            bot.answer_callback_query(call.id)
            msg = bot.send_message(
                chat_id,
                "➕ <b>Yangi tashkilot qo‘shish</b>\n\n"
                "Quyidagi formatda yuboring:\n"
                "<code>raqam | MFY | Manzil | Direktor</code>\n\n"
                "Masalan:\n"
                "<code>47 | Yangi MFY | Yangi MFY, Gulzor ko‘chasi 5-uy | Karimova Dilnoza</code>\n\n"
                "Bekor qilish uchun /cancel yuboring.",
                parse_mode="HTML",
            )
            bot.register_next_step_handler(msg, _process_add_org)
            return

        # ---- SETTINGS ---- #
        if action == "adm:settings":
            text, voting_open, show_results = _settings_text()
            try:
                bot.edit_message_text(
                    text,
                    chat_id,
                    msg_id,
                    parse_mode="HTML",
                    reply_markup=kb.admin_settings_kb(voting_open, show_results),
                )
            except ApiTelegramException:
                pass
            bot.answer_callback_query(call.id)
            return

        if action == "adm:toggle_voting":
            current = db.get_setting("voting_open", "true").lower() == "true"
            db.set_setting("voting_open", "false" if current else "true")
            text, voting_open, show_results = _settings_text()
            bot.answer_callback_query(
                call.id,
                "🟢 Ovoz berish ochildi!" if voting_open else "🔴 Ovoz berish yopildi!",
            )
            try:
                bot.edit_message_text(
                    text,
                    chat_id,
                    msg_id,
                    parse_mode="HTML",
                    reply_markup=kb.admin_settings_kb(voting_open, show_results),
                )
            except ApiTelegramException:
                pass
            return

        if action == "adm:toggle_results":
            current = db.get_setting("show_results_to_users", "true").lower() == "true"
            db.set_setting("show_results_to_users", "false" if current else "true")
            text, voting_open, show_results = _settings_text()
            bot.answer_callback_query(
                call.id,
                "👁 Natijalar ko‘rsatildi!" if show_results else "🙈 Natijalar yashirildi!",
            )
            try:
                bot.edit_message_text(
                    text,
                    chat_id,
                    msg_id,
                    parse_mode="HTML",
                    reply_markup=kb.admin_settings_kb(voting_open, show_results),
                )
            except ApiTelegramException:
                pass
            return

        if action == "adm:set_deadline":
            bot.answer_callback_query(call.id)
            current_dl = db.get_setting("deadline", config.VOTING_DEADLINE_DEFAULT)
            msg = bot.send_message(
                chat_id,
                "📅 <b>Ovoz berish muddatini o‘zgartirish</b>\n\n"
                f"Hozirgi muddat: <code>{html.escape(current_dl)}</code>\n\n"
                "Yangi muddatni <code>YYYY-MM-DD HH:MM:SS</code> formatida yuboring:\n"
                "<i>Masalan: 2026-12-23 23:59:59</i>\n\n"
                "Bekor qilish uchun /cancel yuboring.",
                parse_mode="HTML",
            )
            bot.register_next_step_handler(msg, _process_set_deadline)
            return

        # ---- CHANNEL POST MENU ---- #
        if action == "adm:post_menu":
            channels = db.get_active_channels()
            posts = db.get_channel_posts()
            text = (
                "📣 <b>Kanalga ovoz berish postini tashlash</b>\n\n"
                "Post ostiga barcha faol MTTlarning ovoz berish tugmalari "
                "(<code>1-sonli MTT (0)</code> ko‘rinishida) avtomatik qo‘shiladi "
                "va har bir yangi ovozda raqamlar jonli yangilanib boradi.\n\n"
                f"📌 Kuzatilayotgan postlar: <b>{len(posts)}</b> ta\n\n"
                "Qaysi kanalga post joylamoqchisiz?"
            )
            try:
                bot.edit_message_text(
                    text,
                    chat_id,
                    msg_id,
                    parse_mode="HTML",
                    reply_markup=kb.admin_post_menu_kb(channels, len(posts)),
                )
            except ApiTelegramException:
                pass
            bot.answer_callback_query(call.id)
            return

        if action == "adm:post_refresh":
            bot.answer_callback_query(call.id, "Yangilanmoqda...")
            updated, failed = utils.refresh_channel_posts_now(bot)
            bot.send_message(
                chat_id,
                f"🔄 <b>Kanal postlari yangilandi!</b>\n\n"
                f"✅ Yangilandi: <b>{updated}</b>\n"
                f"❌ Xatolik / o‘chirilgan: <b>{failed}</b>",
                parse_mode="HTML",
                reply_markup=kb.admin_back_kb(),
            )
            return

        if action.startswith("adm:post_target:"):
            target_key = action.split(":")[2]
            bot.answer_callback_query(call.id)
            if target_key == "custom":
                msg = bot.send_message(
                    chat_id,
                    "✍️ Post joylamoqchi bo‘lgan kanalning <b>@username</b> yoki <b>chat ID</b> sini yuboring:\n"
                    "<i>Masalan: @qoshtepatezkor yoki -1001234567890</i>\n\n"
                    "<i>Eslatma: Bot ushbu kanalda admin bo‘lishi shart!</i>\n"
                    "Bekor qilish uchun /cancel yuboring.",
                    parse_mode="HTML",
                )
                bot.register_next_step_handler(msg, _process_post_custom_target)
                return

            channels = db.get_active_channels()
            chosen = next((c for c in channels if str(c["id"]) == target_key), None)
            if not chosen:
                bot.send_message(chat_id, "⚠️ Kanal topilmadi.", reply_markup=kb.admin_back_kb())
                return

            _start_post_photo_step(chat_id, call.from_user.id, chosen["username"])
            return

        if action == "adm:post_cancel":
            bot.clear_step_handler_by_chat_id(chat_id)
            _post_drafts.pop(call.from_user.id, None)
            bot.answer_callback_query(call.id, "Bekor qilindi.")
            try:
                bot.edit_message_text(
                    "❌ Kanalga post tashlash bekor qilindi.",
                    chat_id,
                    msg_id,
                    reply_markup=kb.admin_back_kb(),
                )
            except ApiTelegramException:
                pass
            return

        if action == "adm:post_no_photo":
            bot.clear_step_handler_by_chat_id(chat_id)
            draft = _post_drafts.get(call.from_user.id)
            if not draft:
                bot.answer_callback_query(call.id, "Sessiya tugagan, qaytadan boshlang.", show_alert=True)
                return
            draft["photo_id"] = None
            bot.answer_callback_query(call.id)
            _start_post_text_step(chat_id, call.from_user.id)
            return

        if action == "adm:post_default_text":
            bot.clear_step_handler_by_chat_id(chat_id)
            draft = _post_drafts.pop(call.from_user.id, None)
            if not draft:
                bot.answer_callback_query(call.id, "Sessiya tugagan, qaytadan boshlang.", show_alert=True)
                return
            bot.answer_callback_query(call.id, "Kanalga joylanmoqda...")
            _publish_channel_post(chat_id, draft["target"], draft.get("photo_id"), config.ANNOUNCEMENT_TEXT)
            return

        # ---- BROADCAST ---- #
        if action == "adm:broadcast":
            bot.answer_callback_query(call.id)
            msg = bot.send_message(
                chat_id,
                "📨 <b>Barcha foydalanuvchilarga xabar yuborish</b>\n\n"
                "Tarqatmoqchi bo‘lgan xabaringizni (matn, rasm, video va h.k.) yuboring.\n"
                "Bekor qilish uchun /cancel yuboring.",
                parse_mode="HTML",
            )
            bot.register_next_step_handler(msg, _process_broadcast)
            return

    def _process_add_channel(message: types.Message) -> None:
        if not utils.is_admin(message.from_user.id):
            return
        if not message.text or message.text.strip() == "/cancel":
            bot.send_message(message.chat.id, "❌ Bekor qilindi.", reply_markup=kb.admin_back_kb())
            return

        parts = [p.strip() for p in message.text.split("|")]
        username = parts[0]
        if not username:
            bot.send_message(message.chat.id, "⚠️ Noto‘g‘ri format.", reply_markup=kb.admin_back_kb())
            return

        if len(parts) >= 3:
            title, url = parts[1], parts[2]
        elif len(parts) == 2:
            title = parts[1]
            clean = username.lstrip("@")
            url = f"https://t.me/{clean}"
        else:
            clean = username.lstrip("@")
            title = username
            url = f"https://t.me/{clean}"

        ok, msg_text = db.add_channel(username, title, url)
        prefix = "✅" if ok else "❌"
        bot.send_message(
            message.chat.id,
            f"{prefix} {html.escape(msg_text)}",
            parse_mode="HTML",
            reply_markup=kb.admin_back_kb(),
        )

    def _process_add_org(message: types.Message) -> None:
        if not utils.is_admin(message.from_user.id):
            return
        if not message.text or message.text.strip() == "/cancel":
            bot.send_message(message.chat.id, "❌ Bekor qilindi.", reply_markup=kb.admin_back_kb())
            return

        parts = [p.strip() for p in message.text.split("|")]
        if not parts or not parts[0].isdigit():
            bot.send_message(
                message.chat.id,
                "⚠️ Birinchi qiymat MTT raqami bo‘lishi kerak (masalan: <code>47 | Yangi MFY | Manzil | Direktor</code>).",
                parse_mode="HTML",
                reply_markup=kb.admin_back_kb(),
            )
            return

        number = int(parts[0])
        name = f"{number}-sonli maktabgacha taʼlim tashkiloti"
        mfy = parts[1] if len(parts) > 1 else ""
        address = parts[2] if len(parts) > 2 else mfy
        director = parts[3] if len(parts) > 3 else ""

        ok, msg_text = db.add_organization(number, name, mfy, address, director)
        prefix = "✅" if ok else "❌"
        bot.send_message(
            message.chat.id,
            f"{prefix} {html.escape(msg_text)}",
            parse_mode="HTML",
            reply_markup=kb.admin_back_kb(),
        )

    def _process_set_deadline(message: types.Message) -> None:
        if not utils.is_admin(message.from_user.id):
            return
        if not message.text or message.text.strip() == "/cancel":
            bot.send_message(message.chat.id, "❌ Bekor qilindi.", reply_markup=kb.admin_back_kb())
            return

        raw = message.text.strip()
        try:
            datetime.strptime(raw, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            bot.send_message(
                message.chat.id,
                "⚠️ Noto‘g‘ri format! <code>YYYY-MM-DD HH:MM:SS</code> ko‘rinishida yuboring.",
                parse_mode="HTML",
                reply_markup=kb.admin_back_kb(),
            )
            return

        db.set_setting("deadline", raw)
        bot.send_message(
            message.chat.id,
            f"✅ Ovoz berish muddati yangilandi: <b>{html.escape(raw)}</b>",
            parse_mode="HTML",
            reply_markup=kb.admin_back_kb(),
        )

    def _start_post_photo_step(chat_id: int, admin_id: int, target: str) -> None:
        _post_drafts[admin_id] = {"target": target, "photo_id": None}
        msg = bot.send_message(
            chat_id,
            f"📣 <b>Tanlangan kanal:</b> <code>{html.escape(target)}</code>\n\n"
            "🖼 Post uchun <b>rasm</b> yuboring.\n"
            "• Agar rasmga <b>izoh (caption)</b> ham yozsangiz, post darhol o‘sha matn bilan joylanadi.\n"
            "• Faqat rasm yuborsangiz, keyingi qadamda tayyor eʼlon matnini tanlashingiz mumkin.\n"
            "• Rasmsiz joylash uchun pastdagi tugmani bosing.",
            parse_mode="HTML",
            reply_markup=kb.admin_post_photo_kb(),
        )
        bot.register_next_step_handler(msg, _process_post_photo)

    def _process_post_custom_target(message: types.Message) -> None:
        if not utils.is_admin(message.from_user.id):
            return
        if not message.text or message.text.strip() == "/cancel":
            bot.send_message(message.chat.id, "❌ Bekor qilindi.", reply_markup=kb.admin_back_kb())
            return

        target = message.text.strip()
        if not target.startswith("@") and not target.lstrip("-").isdigit():
            target = f"@{target}"
        _start_post_photo_step(message.chat.id, message.from_user.id, target)

    def _process_post_photo(message: types.Message) -> None:
        admin_id = message.from_user.id
        if not utils.is_admin(admin_id):
            return
        if message.text and message.text.strip() == "/cancel":
            _post_drafts.pop(admin_id, None)
            bot.send_message(message.chat.id, "❌ Bekor qilindi.", reply_markup=kb.admin_back_kb())
            return

        draft = _post_drafts.get(admin_id)
        if not draft:
            bot.send_message(message.chat.id, "⚠️ Qaytadan urinib ko‘ring.", reply_markup=kb.admin_back_kb())
            return

        if message.photo:
            photo_id = message.photo[-1].file_id
            draft["photo_id"] = photo_id
            if message.caption and message.caption.strip():
                _post_drafts.pop(admin_id, None)
                _publish_channel_post(
                    message.chat.id,
                    draft["target"],
                    photo_id,
                    message.html_caption or message.caption,
                )
                return
            _start_post_text_step(message.chat.id, admin_id)
            return

        msg = bot.send_message(
            message.chat.id,
            "⚠️ Iltimos, rasm yuboring yoki «⏭ Rasmsiz (faqat matn)» tugmasini bosing.",
            reply_markup=kb.admin_post_photo_kb(),
        )
        bot.register_next_step_handler(msg, _process_post_photo)

    def _start_post_text_step(chat_id: int, admin_id: int) -> None:
        msg = bot.send_message(
            chat_id,
            "📝 Post matnini yuboring yoki <b>«📝 Tayyor eʼlon matnidan foydalanish»</b> tugmasini bosing.\n\n"
            "<i>Eslatma: Rasm bilan post joylanganda Telegram matn uzunligi 1024 belgidan oshmasligi kerak.</i>",
            parse_mode="HTML",
            reply_markup=kb.admin_post_text_kb(),
        )
        bot.register_next_step_handler(msg, _process_post_text)

    def _process_post_text(message: types.Message) -> None:
        admin_id = message.from_user.id
        if not utils.is_admin(admin_id):
            return
        if message.text and message.text.strip() == "/cancel":
            _post_drafts.pop(admin_id, None)
            bot.send_message(message.chat.id, "❌ Bekor qilindi.", reply_markup=kb.admin_back_kb())
            return

        draft = _post_drafts.pop(admin_id, None)
        if not draft:
            bot.send_message(message.chat.id, "⚠️ Qaytadan urinib ko‘ring.", reply_markup=kb.admin_back_kb())
            return

        if not message.text:
            bot.send_message(message.chat.id, "⚠️ Matn yuborilmadi.", reply_markup=kb.admin_back_kb())
            return

        _publish_channel_post(
            message.chat.id,
            draft["target"],
            draft.get("photo_id"),
            message.html_text or message.text,
        )

    def _publish_channel_post(
        admin_chat_id: int,
        target: str,
        photo_id: str | None,
        text: str,
    ) -> None:
        orgs = db.get_organizations_with_votes()
        if not orgs:
            bot.send_message(
                admin_chat_id,
                "⚠️ Faol tashkilotlar topilmadi.",
                reply_markup=kb.admin_back_kb(),
            )
            return

        bot_username = utils.get_bot_username(bot)
        markup = kb.channel_post_kb(orgs, bot_username)
        chat_target = int(target) if target.lstrip("-").isdigit() else target

        try:
            if photo_id:
                sent = bot.send_photo(
                    chat_target,
                    photo=photo_id,
                    caption=text,
                    parse_mode="HTML",
                    reply_markup=markup,
                )
            else:
                sent = bot.send_message(
                    chat_target,
                    text,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                    reply_markup=markup,
                )
        except ApiTelegramException as exc:
            logger.error("Kanalga post tashlashda xatolik (%s): %s", target, exc)
            bot.send_message(
                admin_chat_id,
                "❌ <b>Kanalga post tashlab bo‘lmadi!</b>\n\n"
                f"Sabab: <code>{html.escape(str(exc))}</code>\n\n"
                "Tekshiring:\n"
                "• Bot ushbu kanalda <b>admin</b> va xabar yuborish huquqiga ega ekanligini;\n"
                "• Rasm bilan yuborilganda matn 1024 belgidan oshmaganligini.",
                parse_mode="HTML",
                reply_markup=kb.admin_back_kb(),
            )
            return

        db.save_channel_post(sent.chat.id, sent.message_id)
        bot.send_message(
            admin_chat_id,
            "✅ <b>Post kanalga muvaffaqiyatli joylandi!</b>\n\n"
            f"📣 Kanal: <code>{html.escape(str(target))}</code>\n"
            f"🏫 Tugmalar soni: <b>{len(orgs)}</b> ta MTT\n"
            "🔄 Har bir yangi ovozda postdagi raqamlar avtomatik yangilanib boradi.",
            parse_mode="HTML",
            reply_markup=kb.admin_back_kb(),
        )

    def _process_broadcast(message: types.Message) -> None:
        if not utils.is_admin(message.from_user.id):
            return
        if message.text and message.text.strip() == "/cancel":
            bot.send_message(message.chat.id, "❌ Xabar tarqatish bekor qilindi.", reply_markup=kb.admin_back_kb())
            return

        user_ids = db.get_all_user_ids()
        status_msg = bot.send_message(
            message.chat.id,
            f"⏳ Xabar tarqatish boshlandi... (Jami: {len(user_ids)} ta foydalanuvchi)",
        )

        sent = 0
        failed = 0
        for uid in user_ids:
            try:
                bot.copy_message(uid, message.chat.id, message.message_id)
                sent += 1
            except ApiTelegramException as exc:
                if exc.error_code == 429:
                    retry_after = exc.result_json.get("parameters", {}).get("retry_after", 2)
                    time.sleep(retry_after)
                    try:
                        bot.copy_message(uid, message.chat.id, message.message_id)
                        sent += 1
                    except Exception:
                        failed += 1
                else:
                    failed += 1
            except Exception:
                failed += 1
            time.sleep(0.04)

        try:
            bot.edit_message_text(
                f"✅ <b>Xabar tarqatish yakunlandi!</b>\n\n"
                f"📤 Yuborildi: <b>{sent}</b>\n"
                f"❌ Yetib bormadi: <b>{failed}</b>",
                message.chat.id,
                status_msg.message_id,
                parse_mode="HTML",
                reply_markup=kb.admin_back_kb(),
            )
        except ApiTelegramException:
            bot.send_message(
                message.chat.id,
                f"✅ Xabar tarqatish yakunlandi! Yuborildi: {sent}, Yetib bormadi: {failed}",
                reply_markup=kb.admin_back_kb(),
            )
