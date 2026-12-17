# MM DVEROK bot — ishga tushirish yo'riqnomasi

Bot nima qiladi:
- Instagram'da yangi video chiqsa, ovozini matnga aylantiradi va tahlil qiladi (qaysi mahsulot, qanday ma'lumot).
- Komment yoki Direct xabar kelishi bilan (2–5 soniyada) o'sha video + bilimlar bazasi asosida individual javob yozadi.
- Kommentga javobdan keyin lidning Direct'iga ham shaxsiy xabar yuboradi.
- Har bir suhbatni Telegram'da sizga yuboradi. Har kuni soat 21:00 da kunlik hisobot beradi: kim raqam qoldirdi, kim issiq lid.
- Siz Direct'da o'zingiz yozsangiz, bot o'sha suhbatga 12 soat aralashmaydi.

Telegram panel (faqat sizga ishlaydi, begonalarga javob bermaydi):
- /menu — tugmali asosiy menyu
- /baza — bilimlar bazasi: har bir mahsulot alohida tugma, "Hammasi" tugmasi butun baza
- /videolar — bot tahlil qilgan videolar (tahlil + ovozdan matn, "Qayta tahlil" tugmasi)
- /lidlar, /raqamlar — oxirgi suhbatlar va telefon qoldirganlar
- /hisobot — bugungi hisobot (har kuni 21:00 da o'zi ham keladi)
- /qonun <matn>, /qonunlar, /ochir <raqam> — o'zgarmas qonunlar
- /sinov <savol> — lid bo'lib yozib, bot javobini oldindan ko'rish (shunchaki savol yozsangiz ham bo'ladi)
- /pauza, /davom, /holat

---

## 1-qadam. Telegram bot (5 daqiqa, bepul)
1. Telegram'da @BotFather ga yozing va /newbot buyrug'ini bering. Nomini kiriting, masalan "MM Dverok hisobot".
2. BotFather bergan **tokenni** saqlang (TELEGRAM_BOT_TOKEN).

## 2-qadam. Claude API kaliti (botning "miyasi")
1. console.anthropic.com saytida ro'yxatdan o'ting.
2. "Billing" bo'limidan kartani ulab, 20 dollar balans qo'ying.
3. "API Keys" bo'limida yangi kalit yarating (ANTHROPIC_API_KEY).

## 3-qadam. OpenAI kaliti (faqat video ovozini matnga aylantirish uchun)
1. platform.openai.com saytida ro'yxatdan o'ting va 5 dollar balans qo'ying.
2. "API keys" bo'limida kalit yarating (OPENAI_API_KEY).
3. Narxi: 1 daqiqa ovoz taxminan 0,006 dollar.

## 4-qadam. Meta (Instagram) ilovasi
1. developers.facebook.com saytiga Facebook akkaunt bilan kiring. "My Apps" → "Create App" ni bosing.
2. Foydalanish maqsadi sifatida Instagram xabarlari va kontentini boshqarishni tanlang ("Manage messaging & content on Instagram").
3. Ilova ichida "Instagram" → "API setup with Instagram login" bo'limiga o'ting.
4. "Generate access tokens" qismida **mm.dverok** akkauntini qo'shing va ruxsatlarni bering. Chiqqan **tokenni** saqlang (IG_ACCESS_TOKEN).
5. Shu sahifadagi **Instagram app secret** ni ham saqlang (IG_APP_SECRET).
6. Webhook (5-qadamdan keyin):
   - Callback URL: `https://<server-manzili>/webhook`
   - Verify token: serverdagi WEBHOOK_VERIFY_TOKEN qiymati
   - Obuna bo'ladigan maydonlar: **comments** va **messages**
7. "App settings" → "Basic" bo'limi:
   - Privacy Policy URL: `https://<server-manzili>/privacy`
   - Keyin ilovani **Live** rejimiga o'tkazing. Aks holda oddiy mijozlarning xabarlari botga kelmaydi.

## 5-qadam. Server (bot kechayu kunduz ishlaydigan joy)
1. Bot kodi GitHub'dagi yopiq (private) repozitoriyga joylanadi.
2. render.com saytida ro'yxatdan o'ting, "New" → "Blueprint" ni tanlang va repozitoriyni ulang.
3. 1–4-qadamlarda olingan kalitlarni kiriting. Narxi oyiga taxminan 7–8 dollar.
4. Render bergan manzilni (`https://mm-dverok-bot.onrender.com` kabi) 4-qadamdagi webhook va privacy joylariga yozing.

## 6-qadam. Sinov
1. Avval `DRY_RUN=1` qo'ying. Bunda bot Instagram'ga hech narsa yubormaydi, faqat qanday javob yozmoqchi ekanini Telegram'ga yuboradi.
2. 1 kun kuzating. Javoblar yoqsa, `DRY_RUN=0` qiling va bot jonli ishlay boshlaydi.

Taxminiy oylik xarajat: server 7–8 dollar + Claude 10–30 dollar + OpenAI 1 dollar.
