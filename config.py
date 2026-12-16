import os
from datetime import timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN .env faylida ko'rsatilmagan!")

_raw_admins = os.getenv("ADMIN_IDS", "")
ADMIN_IDS: set[int] = {
    int(x.strip()) for x in _raw_admins.split(",") if x.strip().isdigit()
}

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "ovoz_bot")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

VOTING_DEADLINE_DEFAULT = os.getenv("VOTING_DEADLINE", "2026-12-23 23:59:59")
TASHKENT_TZ = timezone(timedelta(hours=5))

ITEMS_PER_PAGE = 10

ANNOUNCEMENT_TEXT = (
    "🏆 <b>QÖŞTEPA TUMANIDAGI ENG FAOL MAKTABGAÇA TAʼLIM TAŞKILOTI ANIQLANMOQDA!</b>\n\n"
    "Qöştepa tumanidagi maktabgaça taʼlim taşkilotlari örtasida taʼlim sifati, "
    "taşabbuskorlik, ilğor tajriba va faoliyat samaradorligini baholaş maqsadida "
    "oçiq onlayn sörovnoma ötkazilmoqda.\n\n"
    "Sörovnoma orqali tumanimizdagi eng faol, ilğor va samarali faoliyat yuritayotgan "
    "maktabgaça taʼlim taşkiloti jamoasini aniqlaş közda tutilgan.\n\n"
    "🗳 Fuqarolar özlari munosib deb bilgan taʼlim taşkiloti uçun ovoz berişlari mumkin.\n\n"
    "🎁 <b>Tanlov ğoliblari uçun esdalik sovğalari!</b>\n"
    "Sörovnoma yakunlariga köra, 1-, 2- va 3-örinlarni egallagan maktabgaça taʼlim "
    "taşkilotlariga esdalik sovğalari topşiriladi.\n\n"
    "📅 <b>Ovoz beriş muddati:</b> 23-dekabr kuni soat 23:59 ga qadar.\n"
    "📢 <b>Sörovnoma natijalari:</b> 25-dekabr kuni rasman eʼlon qilinadi.\n\n"
    "Barça fuqarolarni sörovnomada faol iştirok etişga hamda özlari munosib deb bilgan "
    "taʼlim taşkiloti jamoasini qöllab-quvvatlaşga çorlaymiz!\n\n"
    "🌟 <b>Qöştepa tezkor</b>\n"
    '📱 <a href="https://t.me/qoshtepatezkor">Telegram</a> | '
    '📱 <a href="https://www.instagram.com/qoshtepa.tezkor?evlk=MXVicjl5OG1ra3g4aw%3D%3D&utm_source=qr">Instagram</a> | '
    '📱 <a href="https://youtube.com/@qoshtepa.tezkor?si=YH6tm7icYcld681M">YouTube</a>'
)
