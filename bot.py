import logging
import sys

import telebot

import config
import database as db
from handlers import register_admin_handlers, register_user_handlers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def main() -> None:
    logger.info("PostgreSQL bazaga ulanilmoqda...")
    db.init_db()
    logger.info("Baza jadvallari va boshlang'ich ma'lumotlar tayyor.")

    bot = telebot.TeleBot(config.BOT_TOKEN, parse_mode="HTML")

    register_admin_handlers(bot)
    register_user_handlers(bot)

    logger.info("Bot ishga tushdi! Adminlar: %s", sorted(config.ADMIN_IDS))
    try:
        bot.delete_webhook(drop_pending_updates=True)
        bot.infinity_polling(timeout=30, long_polling_timeout=30)
    except KeyboardInterrupt:
        logger.info("Bot to'xtatildi.")
    finally:
        db.close_pool()


if __name__ == "__main__":
    main()
