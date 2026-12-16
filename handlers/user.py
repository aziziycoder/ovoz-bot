import html
import logging

import telebot
from telebot import types
from telebot.apihelper import ApiTelegramException

import config
import database as db
import keyboards as kb
import utils

logger = logging.getLogger(__name__)

MAIN_MENU_BUTTONS = {"🗳 Ovoz berish", "📊 Natijalar", "ℹ️ Tanlov haqida", "🛠 Admin panel"}


def _get_full_name(user: types.User) -> str:
    parts = [user.first_name or "", user.last_name or ""]
    return " ".join(p for p in parts if p).strip() or "Foydalanuvchi"


def _send_voting_list(
    bot: telebot.TeleBot,
    chat_id: int,
    user_id: int,
    edit_message_id: int | None = None,
) -> None:
    allowed, reason = db.is_voting_allowed()
    if not allowed:
        if edit_message_id:
            try:
                bot.edit_message_text(reason, chat_id, edit_message_id, parse_mode="HTML")
                return
            except ApiTelegramException:
                pass
        bot.send_message(chat_id, reason, parse_mode="HTML")
        return

    missing = utils.get_unsubscribed_channels(bot, user_id)
    if missing:
        text = (
            "📢 <b>Ovoz berish uchun quyidagi kanallarga obuna bo‘ling!</b>\n\n"
            "Barcha kanallarga aʼzo bo‘lgach, <b>«✅ Obunani tekshirish»</b> tugmasini bosing."
        )
        markup = kb.subscription_kb(missing)
        if edit_message_id:
            try:
                bot.edit_message_text(
                    text, chat_id, edit_message_id, reply_markup=markup, parse_mode="HTML"
                )
                return
            except ApiTelegramException:
                pass
        bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")
        return

    existing_vote = db.get_user_vote(user_id)
    if existing_vote:
        mfy_part = f" ({html.escape(existing_vote['mfy'])})" if existing_vote.get("mfy") else ""
        text = (
            "✅ <b>Siz allaqachon ovoz bergansiz!</b>\n\n"
            f"🏫 Tanlangan tashkilot: <b>{html.escape(existing_vote['name'])}</b>{mfy_part}\n\n"
            "ℹ️ Har bir foydalanuvchi faqat <b>bir marta</b> ovoz berishi mumkin."
        )
        if edit_message_id:
            try:
                bot.edit_message_text(text, chat_id, edit_message_id, parse_mode="HTML")
                return
            except ApiTelegramException:
                pass
        bot.send_message(chat_id, text, parse_mode="HTML")
        return

    orgs = db.get_active_organizations()
    if not orgs:
        bot.send_message(chat_id, "⚠️ Hozircha ovoz berish uchun tashkilotlar mavjud emas.")
        return

    markup, _ = kb.organizations_page_kb(orgs, page=0)
    text = (
        "🗳 <b>Ovoz bermoqchi bo‘lgan maktabgacha taʼlim tashkilotini tanlang:</b>\n\n"
        "<i>Tez topish uchun pastdagi «🔍 Raqam yoki MFY bo‘yicha qidirish» tugmasidan foydalanishingiz mumkin.</i>"
    )
    if edit_message_id:
        try:
            bot.edit_message_text(
                text, chat_id, edit_message_id, reply_markup=markup, parse_mode="HTML"
            )
            return
        except ApiTelegramException:
            pass
    bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")


def _send_org_confirmation(
    bot: telebot.TeleBot,
    chat_id: int,
    user_id: int,
    org_id: int,
    page: int = 0,
    edit_message_id: int | None = None,
) -> None:
    allowed, reason = db.is_voting_allowed()
    if not allowed:
        if edit_message_id:
            try:
                bot.edit_message_text(reason, chat_id, edit_message_id, parse_mode="HTML")
                return
            except ApiTelegramException:
                pass
        bot.send_message(chat_id, reason, parse_mode="HTML")
        return

    missing = utils.get_unsubscribed_channels(bot, user_id)
    if missing:
        text = (
            "📢 <b>Ovoz berish uchun quyidagi kanallarga obuna bo‘ling!</b>\n\n"
            "Barcha kanallarga aʼzo bo‘lgach, <b>«✅ Obunani tekshirish»</b> tugmasini bosing."
        )
        markup = kb.subscription_kb(missing, pending_org_id=org_id)
        if edit_message_id:
            try:
                bot.edit_message_text(
                    text, chat_id, edit_message_id, reply_markup=markup, parse_mode="HTML"
                )
                return
            except ApiTelegramException:
                pass
        bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")
        return

    existing_vote = db.get_user_vote(user_id)
    if existing_vote:
        mfy_part = f" ({html.escape(existing_vote['mfy'])})" if existing_vote.get("mfy") else ""
        text = (
            "✅ <b>Siz allaqachon ovoz bergansiz!</b>\n\n"
            f"🏫 Tanlangan tashkilot: <b>{html.escape(existing_vote['name'])}</b>{mfy_part}\n\n"
            "ℹ️ Har bir foydalanuvchi faqat <b>bir marta</b> ovoz berishi mumkin."
        )
        if edit_message_id:
            try:
                bot.edit_message_text(text, chat_id, edit_message_id, parse_mode="HTML")
                return
            except ApiTelegramException:
                pass
        bot.send_message(chat_id, text, parse_mode="HTML")
        return

    org = db.get_organization_by_id(org_id)
    if not org or not org["is_active"]:
        bot.send_message(chat_id, "⚠️ Ushbu tashkilot topilmadi yoki faol emas.")
        return

    address_line = f"📍 <b>Manzil:</b> {html.escape(org['address'])}\n" if org.get("address") else ""
    text = (
        f"🏫 <b>{html.escape(org['name'])}</b>\n\n"
        f"{address_line}"
        "\n⚠️ <b>Diqqat:</b> Siz faqat <b>bir marta</b> ovoz berishingiz mumkin, "
        "keyinchalik ovozni o‘zgartirib bo‘lmaydi.\n\n"
        "Ushbu tashkilotga ovoz berishni tasdiqlaysizmi?"
    )
    markup = kb.organization_confirm_kb(org_id, page)
    if edit_message_id:
        try:
            bot.edit_message_text(
                text, chat_id, edit_message_id, reply_markup=markup, parse_mode="HTML"
            )
            return
        except ApiTelegramException:
            pass
    bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")


def register_user_handlers(bot: telebot.TeleBot) -> None:
    @bot.message_handler(commands=["start"])
    def handle_start(message: types.Message) -> None:
        user = message.from_user
        db.upsert_user(user.id, user.username, _get_full_name(user))

        # Check deep-link payload: /start vote_<org_id>
        parts = (message.text or "").split(maxsplit=1)
        if len(parts) == 2 and parts[1].startswith("vote_"):
            raw_id = parts[1].removeprefix("vote_").strip()
            if raw_id.isdigit():
                bot.send_message(
                    message.chat.id,
                    "🗳 <b>So‘rovnomaga xush kelibsiz!</b>",
                    parse_mode="HTML",
                    reply_markup=kb.main_menu_kb(utils.is_admin(user.id)),
                )
                _send_org_confirmation(bot, message.chat.id, user.id, int(raw_id))
                return

        bot.send_message(
            message.chat.id,
            config.ANNOUNCEMENT_TEXT,
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=kb.main_menu_kb(utils.is_admin(user.id)),
        )

    @bot.message_handler(func=lambda m: m.text == "ℹ️ Tanlov haqida")
    def handle_about(message: types.Message) -> None:
        db.upsert_user(message.from_user.id, message.from_user.username, _get_full_name(message.from_user))
        bot.send_message(
            message.chat.id,
            config.ANNOUNCEMENT_TEXT,
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=kb.main_menu_kb(utils.is_admin(message.from_user.id)),
        )

    @bot.message_handler(func=lambda m: m.text == "🗳 Ovoz berish")
    def handle_vote_button(message: types.Message) -> None:
        db.upsert_user(message.from_user.id, message.from_user.username, _get_full_name(message.from_user))
        _send_voting_list(bot, message.chat.id, message.from_user.id)

    @bot.message_handler(func=lambda m: m.text == "📊 Natijalar")
    def handle_results_button(message: types.Message) -> None:
        user_id = message.from_user.id
        db.upsert_user(user_id, message.from_user.username, _get_full_name(message.from_user))

        show_results = db.get_setting("show_results_to_users", "true").lower() == "true"
        if not show_results and not utils.is_admin(user_id):
            bot.send_message(
                message.chat.id,
                "📢 So‘rovnoma natijalari hozircha yashirilgan.\n"
                "Natijalar <b>25-dekabr</b> kuni rasman eʼlon qilinadi!",
                parse_mode="HTML",
            )
            return

        results = db.get_results(include_inactive=False)
        total_votes = db.get_total_votes()
        chunks = utils.format_results_chunks(results, total_votes)
        for chunk in chunks:
            bot.send_message(message.chat.id, chunk, parse_mode="HTML")

    @bot.callback_query_handler(func=lambda c: c.data == "check_sub" or c.data.startswith("check_sub:"))
    def handle_check_sub(call: types.CallbackQuery) -> None:
        user_id = call.from_user.id
        pending_org_id: int | None = None
        if ":" in call.data:
            raw = call.data.split(":", 1)[1]
            if raw.isdigit():
                pending_org_id = int(raw)

        missing = utils.get_unsubscribed_channels(bot, user_id)
        if missing:
            bot.answer_callback_query(
                call.id,
                "❌ Siz hali barcha kanallarga obuna bo‘lmadingiz!",
                show_alert=True,
            )
            try:
                bot.edit_message_reply_markup(
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=kb.subscription_kb(missing, pending_org_id=pending_org_id),
                )
            except ApiTelegramException:
                pass
            return

        bot.answer_callback_query(call.id, "✅ Obuna tasdiqlandi!")
        if pending_org_id:
            _send_org_confirmation(
                bot,
                call.message.chat.id,
                user_id,
                pending_org_id,
                edit_message_id=call.message.message_id,
            )
        else:
            _send_voting_list(
                bot,
                call.message.chat.id,
                user_id,
                edit_message_id=call.message.message_id,
            )

    @bot.callback_query_handler(func=lambda c: c.data == "noop")
    def handle_noop(call: types.CallbackQuery) -> None:
        bot.answer_callback_query(call.id)

    @bot.callback_query_handler(func=lambda c: c.data.startswith("org_page:"))
    def handle_org_page(call: types.CallbackQuery) -> None:
        try:
            page = int(call.data.split(":")[1])
        except (IndexError, ValueError):
            page = 0

        orgs = db.get_active_organizations()
        if not orgs:
            bot.answer_callback_query(call.id, "Tashkilotlar topilmadi.", show_alert=True)
            return

        markup, _ = kb.organizations_page_kb(orgs, page=page)
        text = (
            "🗳 <b>Ovoz bermoqchi bo‘lgan maktabgacha taʼlim tashkilotini tanlang:</b>\n\n"
            "<i>Tez topish uchun pastdagi «🔍 Raqam yoki MFY bo‘yicha qidirish» tugmasidan foydalanishingiz mumkin.</i>"
        )
        try:
            bot.edit_message_text(
                text,
                call.message.chat.id,
                call.message.message_id,
                reply_markup=markup,
                parse_mode="HTML",
            )
        except ApiTelegramException:
            pass
        bot.answer_callback_query(call.id)

    @bot.callback_query_handler(func=lambda c: c.data == "org_search")
    def handle_org_search_prompt(call: types.CallbackQuery) -> None:
        bot.answer_callback_query(call.id)
        msg = bot.send_message(
            call.message.chat.id,
            "🔍 Qidirmoqchi bo‘lgan MTT <b>raqami</b> yoki <b>MFY nomini</b> yozing:\n"
            "<i>Masalan: 15 yoki Qorajiyda</i>",
            parse_mode="HTML",
        )
        bot.register_next_step_handler(msg, _process_org_search)

    def _process_org_search(message: types.Message) -> None:
        if not message.text:
            bot.send_message(message.chat.id, "⚠️ Iltimos, matn yoki raqam kiriting.")
            return

        text = message.text.strip()
        if text.startswith("/") or text in MAIN_MENU_BUTTONS:
            bot.send_message(
                message.chat.id,
                "Qidiruv bekor qilindi. Kerakli tugmani qayta bosing.",
                reply_markup=kb.main_menu_kb(utils.is_admin(message.from_user.id)),
            )
            return

        found = db.search_organizations(text)
        if not found:
            bot.send_message(
                message.chat.id,
                f"❌ <b>«{html.escape(text)}»</b> bo‘yicha tashkilot topilmadi.",
                parse_mode="HTML",
                reply_markup=kb.search_results_kb([]),
            )
            return

        bot.send_message(
            message.chat.id,
            f"🔍 <b>«{html.escape(text)}»</b> bo‘yicha topilgan tashkilotlar:",
            parse_mode="HTML",
            reply_markup=kb.search_results_kb(found),
        )

    @bot.callback_query_handler(func=lambda c: c.data.startswith("org_view:"))
    def handle_org_view(call: types.CallbackQuery) -> None:
        parts = call.data.split(":")
        try:
            org_id = int(parts[1])
            page = int(parts[2]) if len(parts) > 2 else 0
        except (IndexError, ValueError):
            bot.answer_callback_query(call.id, "Xatolik yuz berdi.", show_alert=True)
            return

        org = db.get_organization_by_id(org_id)
        if not org or not org["is_active"]:
            bot.answer_callback_query(call.id, "Ushbu tashkilot topilmadi.", show_alert=True)
            return

        address_line = f"📍 <b>Manzil:</b> {html.escape(org['address'])}\n" if org.get("address") else ""
        text = (
            f"🏫 <b>{html.escape(org['name'])}</b>\n\n"
            f"{address_line}"
            "\n⚠️ <b>Diqqat:</b> Siz faqat <b>bir marta</b> ovoz berishingiz mumkin, "
            "keyinchalik ovozni o‘zgartirib bo‘lmaydi.\n\n"
            "Ushbu tashkilotga ovoz berishni tasdiqlaysizmi?"
        )
        try:
            bot.edit_message_text(
                text,
                call.message.chat.id,
                call.message.message_id,
                reply_markup=kb.organization_confirm_kb(org_id, page),
                parse_mode="HTML",
            )
        except ApiTelegramException:
            pass
        bot.answer_callback_query(call.id)

    @bot.callback_query_handler(func=lambda c: c.data.startswith("vote_confirm:"))
    def handle_vote_confirm(call: types.CallbackQuery) -> None:
        user_id = call.from_user.id
        try:
            org_id = int(call.data.split(":")[1])
        except (IndexError, ValueError):
            bot.answer_callback_query(call.id, "Xatolik yuz berdi.", show_alert=True)
            return

        allowed, reason = db.is_voting_allowed()
        if not allowed:
            bot.answer_callback_query(call.id, "Ovoz berish yopilgan!", show_alert=True)
            try:
                bot.edit_message_text(reason, call.message.chat.id, call.message.message_id, parse_mode="HTML")
            except ApiTelegramException:
                pass
            return

        missing = utils.get_unsubscribed_channels(bot, user_id)
        if missing:
            bot.answer_callback_query(
                call.id,
                "❌ Ovoz berish uchun barcha kanallarga obuna bo‘lishingiz shart!",
                show_alert=True,
            )
            try:
                bot.edit_message_text(
                    "📢 <b>Ovoz berish uchun quyidagi kanallarga obuna bo‘ling!</b>",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=kb.subscription_kb(missing),
                    parse_mode="HTML",
                )
            except ApiTelegramException:
                pass
            return

        org = db.get_organization_by_id(org_id)
        if not org or not org["is_active"]:
            bot.answer_callback_query(call.id, "Ushbu tashkilot topilmadi.", show_alert=True)
            return

        db.upsert_user(user_id, call.from_user.username, _get_full_name(call.from_user))
        recorded = db.cast_vote(user_id, org_id)

        if not recorded:
            existing = db.get_user_vote(user_id)
            existing_name = html.escape(existing["name"]) if existing else "boshqa tashkilot"
            bot.answer_callback_query(
                call.id,
                "❌ Siz allaqachon ovoz bergansiz!",
                show_alert=True,
            )
            try:
                bot.edit_message_text(
                    f"✅ <b>Siz allaqachon ovoz bergansiz!</b>\n\n"
                    f"🏫 Sizning ovozingiz: <b>{existing_name}</b>",
                    call.message.chat.id,
                    call.message.message_id,
                    parse_mode="HTML",
                )
            except ApiTelegramException:
                pass
            return

        mfy_part = f" ({html.escape(org['mfy'])})" if org.get("mfy") else ""
        bot.answer_callback_query(call.id, "✅ Ovozingiz qabul qilindi!", show_alert=True)
        try:
            bot.edit_message_text(
                "🎉 <b>Ovozingiz muvaffaqiyatli qabul qilindi!</b>\n\n"
                f"🏫 Tanlangan tashkilot: <b>{html.escape(org['name'])}</b>{mfy_part}\n\n"
                "Ishtirokingiz uchun rahmat! Natijalar <b>25-dekabr</b> kuni rasman eʼlon qilinadi.",
                call.message.chat.id,
                call.message.message_id,
                parse_mode="HTML",
            )
        except ApiTelegramException:
            pass

        # Update live vote counts on any published channel posts
        utils.schedule_channel_posts_refresh(bot)
