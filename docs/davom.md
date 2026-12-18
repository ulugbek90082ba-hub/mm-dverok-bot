# Qayerda to'xtadik (2026-12-19, 02:10)

## Tayyor ✅
- Render: mm-dverok-bot ishlayapti (Live), kod 5294021.
- Telegram bot @mmdverok_lidlar_bot ulandi, TELEGRAM_CHAT_ID qo'yildi, "bot ishga tushdi" xabari keldi.
- Meta developers: dasturchi akkaunt ochildi, "MM DVEROK bot" ilovasi yaratildi,
  "Instagram'da xabar va kontentni boshqarish" maqsadi tanlangan.

## Keyingi qadamlar
1. business.facebook.com da Google orqali shaxsni tasdiqlash.
2. developers.facebook.com → MM DVEROK bot → Сценарии использования → Instagram ✏️
   → "API setup with Unified login" → "+ Бизнес-портфолио" → mm.dverok.
3. "Generate access tokens" → mm.dverok akkauntini qo'shish → token.
4. Render Environment ga: IG_ACCESS_TOKEN, IG_APP_SECRET (skrinshotsiz!).
5. Sinov uchun avval DRY_RUN=1 (javoblar faqat Telegramga), keyin 0.
6. Webhook: https://mm-dverok-bot.onrender.com/webhook, verify token = Render'dagi WEBHOOK_VERIFY_TOKEN;
   comments + messages ga obuna.
7. Privacy URL: https://mm-dverok-bot.onrender.com/privacy, ilovani Live rejimga o'tkazish.
8. Oxirida: Telegram tokenini /revoke qilib yangilash, GitHub repo'ni Private qilish.
