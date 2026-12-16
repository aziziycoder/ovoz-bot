# Qo‘shtepa tumani MTT Ovoz Berish Boti

Qo‘shtepa tumanidagi 40 ta maktabgacha taʼlim tashkiloti (MTT) o‘rtasida onlayn so‘rovnoma o‘tkazish uchun Telegram bot (`pyTelegramBotAPI` + `PostgreSQL`).

## Imkoniyatlar

- **Majburiy obuna tekshiruvi:** `@qoshtepatumanhokimligi` va `@qoshtepatezkor` kanallariga aʼzolikni avtomatik tekshiradi.
- **Bir martalik ovoz berish:** PostgreSQL `UNIQUE (user_id)` cheklovi orqali har bir foydalanuvchi faqat 1 marta ovoz berishi kafolatlanadi.
- **Qulay tanlash va qidirish:** 40 ta MTT sahifalangan ro‘yxat + raqam yoki MFY nomi bo‘yicha qidiruv.
- **Muddat nazorati:** 23-dekabr 23:59 (Toshkent vaqti) dan keyin ovoz berish avtomatik yopiladi.
- **Admin panel (`/admin`):**
  - Statistika va Top 10 reyting
  - Barcha 40 ta MTT bo‘yicha to‘liq reyting
  - Excel (CSV) formatda eksport
  - Majburiy obuna kanallarini qo‘shish / o‘chirish
  - Tashkilotlarni faollashtirish / o‘chirish / yangisini qo‘shish
  - Ovoz berishni ochish/yopish, natijalarni yashirish/ko‘rsatish, muddatni o‘zgartirish
  - Barcha foydalanuvchilarga xabar tarqatish (broadcast)

## Ishga tushirish

1. **PostgreSQL da baza yarating:**
   ```sql
   CREATE DATABASE ovoz_bot;
   ```

2. **Virtual muhit yarating va kutubxonalarni o‘rnating:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **`.env` faylini sozlang:**
   `.env.example` faylidan nusxa olib `.env` nomlang va o‘z maʼlumotlaringizni kiriting:
   ```env
   BOT_TOKEN=123456:ABC...
   ADMIN_IDS=123456789
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=ovoz_bot
   DB_USER=postgres
   DB_PASSWORD=parolingiz
   VOTING_DEADLINE=2026-12-23 23:59:59
   ```

4. **Botni majburiy kanallarga admin qiling:**
   Obuna tekshiruvi to‘g‘ri ishlashi uchun botni `@qoshtepatumanhokimligi` va `@qoshtepatezkor` kanallariga **admin** qilib qo‘shing.

5. **Botni ishga tushiring:**
   ```powershell
   python bot.py
   ```
   Bot birinchi ishga tushganda barcha jadvallarni, 40 ta MTT ro‘yxatini va 2 ta kanalni bazaga avtomatik yozadi.
