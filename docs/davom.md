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

## 2026-12-19 kechqurun: bot to'liq ishga tushdi
- Kalit: Facebook turidagi (EAA...), bot o'zi graph.facebook.com ga o'tadi (bot/ig.py, fb_mode).
- Webhook: Meta ilovasida qo'lda ulandi (verify so'zi "mmdverok2026"), comments + messages yoqildi, mm.dverok uchun "Подписка на Webhooks" Вкл.
- Ilova e'lon qilindi (Опубликовано) — shundan keyin Direct ham kela boshladi.
- Rejim Telegram'dan: /jonli (haqiqiy), /sinovrejim. Hozir: jonli.
- Narx qonuni: faqat bitta "...dan boshlanadi" narx.
- Windsor orqali soatlik tekshiruv o'chirildi (trig_01Bw5aKXeGwU1r6GK8jmj7NH, enabled=false).
- Qolgan: IG_APP_SECRET (imzo tekshiruvi uchun, Chrome'da eski FB paroli saqlangan), Telegram token /revoke, repo Private.
- Tekshirish kerak: Direct javobidan keyin Telegram hisoboti kelmadi (b5d7d3a da log qo'shildi).

## 2026-12-20 (tun)
- Targetolog tahlili (IG statistika): 1–9 dek 73 obunachi / ~31k ko'rish; 10–18 dek 630 obunachi / ~130k ko'rish.
  2 mln so'm ÷ ~560 qo'shimcha obunachi ≈ 3 600 so'm/obunachi. Profil havolasi bosish atigi 7. Direct soni: /tahlil kutilmoqda.
- Foyda: oyna-rom ~20% (~300k/buyurtma), MDF ~10% (~150k). Reklama faqat oyna-rom va temir eshikka. Chegara: 1 lid ≤10–15k so'm.
- Qarz: jami ~1,8 mlrd so'm, oylik to'lov ~70 mln, hammasi FIRMA nomida. Bankka restrukturizatsiya arizasi namunasi berildi.
  Kreditlar ro'yxati (bank/qoldiq/oylik/foiz) va oylik savdo — egasi DUSHANBA yuboradi.
- Ad account 989339790320757: MasterCard ···· 3927 ulandi (USD), umumiy limit 100 $ qo'yildi.
- Keyingi: targetolog tugagach (≈20 dek) mm.dverok'ni Mshop'dan o'z sahifasiga ("Mm Dverok Sifatni Qadirlovchilar Uchun") ulash,
  keyin 2 ta "Yozish" (messages) reklama: temir eshik DgiHP6aIxYD + oyna-rom DgmhItkIeme, Xorazm, 25–60, 5 $/kun. "ha" olmasdan yoqilmaydi.
- Bot: Direct ≤600 belgi + bo'laklab yuborish, zaxira javob, raqam+tuman so'rash, buyruqlar / siz ham ishlaydi, /tahlil.

## 2026-12-19 (tun): target yoqishga urinish
- Kampaniya yaratildi (o'chiq, bo'sh): 120253814895390560 "MM DVEROK — Direct yozish (Xorazm)", OUTCOME_ENGAGEMENT.
- Ad set yaratilmadi: Meta xatosi "Недостаточно прав доступа к Странице" (sahifa 1467727666429701).
- Egasi qiladi: Business → Страницы → sahifaga ad account 989339790320757 ni qo'shish; mm.dverok'ni shu sahifaga ulash.
  Keyin ham xato bo'lsa — Windsor'da Facebook'ni qayta ulash.
- Tayyor sozlamalar: Xorazm region key 3917, 25–60, faqat Instagram, INSTAGRAM_DIRECT, CONVERSATIONS, 500 (=5 $)/kun har biriga.
  Videolar: temir eshik 18135173278810375 (DgiHP6aIxYD), oyna-rom 17969913332981366 (DgmhItkIeme).

## 2026-12-21 (tun, 02:10): target — sabab topildi
- Windsor Facebook qayta ulandi (ad account 989339790320757 tanlangan), lekin ad set yaratishda xato o'sha: sahifaga ruxsat yo'q.
- SABAB: sahifa "Mm Dverok Sifatni Qadirlovchilar Uchun" "mm.dverok" BIZNES-PORTFOLIOSIGA tegishli;
  "Доступ к Странице"da shaxslar ro'yxati bo'sh, ad account portfolioga ulanmagan.
- QILISH KERAK (business.facebook.com/settings, portfolio mm.dverok):
  1) Страницы → sahifa → Назначить людей → Ulugbek Saidov → Полный контроль (yoki kamida Реклама).
  2) Рекламные аккаунты → Добавить → 989339790320757; unda ham Ulugbek Saidov'ga Полный контроль.
- To'siq: Business Suite ochishda Meta Google orqali shaxsni tasdiqlashni so'radi (u...0@gmail.com);
  egasi Google parolini eslamaydi; Google "Подтверждение не отправлено" xatosini berdi. Kunduzi qayta urinish
  yoki "Попробовать другой способ".
- Windsor'ga kirish: Safari ODDIY rejimda (Частный доступ emas), "Continue with Claude", iCloud pochtaga havola.
- 02:35: FB ilovasida sahifa → Доступ к Странице → "уровень задач" orqali "Ulugbek Saidov"ga ruxsat berishga urinildi.
  Qidiruvda chiqqan "Ulugbek Saidov" — MASHINA (akfa) rasmli BOSHQA profil (asosiy profil M DVEROK logotipli).
  Parol tasdiqlash "noto'g'ri parol" berdi (egasi parolni almashtirgan, ehtimol boshqa profilga). To'xtatildi.
- KEYINGI: (a) business.facebook.com/settings orqali M DVEROK profilga Полный контроль (Google/SMS tasdiq bilan),
  yoki (b) Instagram ilovasidan "Продвигать" → "Больше сообщений", Xorazm 25–60, 5 $/kun (oddiy yo'l).

## 2026-12-23 (tun, 03:50): Direct yopilib qolgani
- Sabab: Instagram'da "Разрешить доступ к сообщениям" o'chiq edi (Сообщения и ответы на истории → Папка "Запросы на переписку"). Egasi yoqdi.
- bot/nazorat.py qo'shildi: har 10 daqiqada Direct tekshiriladi; yopilsa Telegram'ga ogohlantirish;
  oxirgi 24 soatdagi javobsiz lidlarga bot o'zi yozadi, 7 kungacha eskirog'i egasiga ro'yxat bo'ladi. /holat da Direct holati ko'rinadi.
- Kommentlar ham har 10 daqiqada tekshiriladi (oxirgi ~30 post, 7 kungacha): javobsiz qolganiga bot o'zi javob yozadi, xato bo'lsa 3 martagacha urinadi.
- 04:08: ASOSIY SABAB — botning Facebook kaliti (EAAb..., 259 belgi) mm.dverok'ni ko'rmayapti (code 100, missing permissions).
  /ulanish buyrug'i va ishga tushishdagi tashxis qaysi ruxsat uzilganini ko'rsatadi. Yangi kalit kerak bo'lishi mumkin (Render: IG_ACCESS_TOKEN).
- 04:32: yangi kalit (EAAbD..., Unified login, Instagram orqali kirilgan) Render'ga qo'yildi. Kommentlar ishladi (18 ta javobsiz topildi),
  Direct'ni o'qish hali xato berdi. /ulanish endi Direct xatosining aniq matnini ko'rsatadi.
- 04:39: Render'da OPENAI_API_KEY yo'q, yangi videolar ovozi matnga aylanmagan; bot kommentda "videoni ko'rmayapman" deb yozgan.
  Endi videodan 10 ta kadr olinib Claude'ga ko'rsatiladi (media.py), bunday gap yozish taqiqlandi (brain.py, 13-qoida).
- 04:43: Direct o'qish ishladi (/ulanish: hammasi ✅). Egasi target yoqilganini aytdi.
- Bir martalik tuzatish: 04:33-04:41 dagi "videoni ko'rmayapman" javoblari o'rniga to'g'risi yoziladi, eskisi o'chiriladi.
- Egasi faqat salom yozib, 10 daqiqa jim tursa, lid savoliga bot javob beradi.

## 2026-12-23
- 2 ta video matni qo'shildi (18139478848572897, 18143790991713770). 18136642840816235 va 17895094023619207 ni Instagram yuklab olishga bermaydi.
- SAVOL: videoda (DgmhcNXhlWH) "kafolat 10 yil", bazada Akfa 5 yil, Engelberg 15 yil. Egasidan so'rash kerak.
- Repo'ni Private qilish: proxy ruxsat bermadi, egasi qo'lda qiladi.
- Target (kabinet 4687506991484566): egasi tasdiqladi, 2 ta alohida guruh 3 $/kundan yoqildi (umumiy guruh 3 $ bilan qoldi, jami 9 $/kun):
  "5 yil kafolat" guruh 120258607813120091 / reklama 120258607816380091;
  27-oktabr temir eshik (post 18114922628118600) guruh 120258607869920091 / reklama 120258607874590091.
- 2-3 kundan keyin narxini solishtirish kerak. Botga havola tashlansa, video raqamini aytadi.
- Reklamani tanish qo'shildi: bot/reklama.json (reklama nusxasi -> asl post, ad_id, reklama matni), bot/reklama.py.
  Yangi reklama ochilsa yoki matni o'zgarsa, reklama.json ga ham yozish kerak. Reklama ostidagi kommentlar har 10 daqiqada tekshiriladi
  (nazorat.tekshir_reklama); /holat da "Reklama kommentlari: N/N" ko'rinadi.
- 18114922628118600 (27-oktabr) videosining ovoz matni hali yo'q, bot uni kadrlardan biladi.

## 2026-12-24
- Meta bot ilovasini bloklagan: "API access blocked", code 200, subcode 5258005 (09:29 dan ham oldin). Direct ham, komment ham ishlamaydi.
  Egasi developers.facebook.com/apps dagi ogohlantirishni skrinshot qilishi kerak; ochilgach yangi kalit kerak bo'lishi mumkin.
- Vaqtincha: Windsor orqali Direct o'qiladi (message_* maydonlari) va javob yuboriladi (reply_to_message). 10 ta lidga shunday javob yozildi.
- Nasiya/kredit savoli: egasi "telefonda kelishiladi" dedi. brain.py 14-qoida: bot bor ham, yo'q ham demaydi, menejerga qo'ng'iroq qilishni aytadi.
- Blok sababi aniq: developers.facebook.com "Требуется подтверждение аккаунта" (необычные действия). Safari'da o'tmadi
  ("Продолжите на компьютере или в приложении Facebook"); kompyuterda yoki Facebook ilovasida tasdiqlash kerak.
- Meta bloki paytida bot endi bitta tushunarli xabar yuboradi (ig.BLOK, nazorat.blok_ogoh, 3 soatda bir marta).
- MDF eshik narxi: egasi tasdiqladi, 1 200 000 so'mdan (oldin bazada 1 800 000 edi). kb.md to'g'rilandi.
- Blok paytida soatlik Direct tekshiruvi: trig_016zrvY9KQUeYJpdjDw8MtVV (8:17-23:17). Blok ochilgach o'chirish kerak.
- Temir eshik narxi: egasi tasdiqladi, 7 500 000 so'mdan (oldin 8 500 000 edi). kb.md to'g'rilandi, 8,5 mln deyilgan lidlarga yangi narx yozildi.
- Narxlar (egasi, 21:40 dan keyin): temir eshik 2,5-11 mln; MDF 1,2-5,5 mln; Engelberg 1,6-2,2 mln; surilma tizim 3,4-6,7 mln. kb.md yangilandi.
  Aniqlash kerak: surilma narxi 1 kv.m uchunmi; 2,5 mln lik temir eshikda o'rnatish ichidami; Engelberg Termo narxi.
- ManyChat Pro sinovi yoqildi (39 $/oy). Birinchi to'lov 2027-01-07; kerak bo'lmasa 5-yanvargacha bekor qilish.
  "Instagram Default Reply": o'zbekcha matn + 6 ta tugma (mahsulotlar), har biriga alohida javob. Hali yoqilmagan.
  ManyChat yoki bot o'zi javob bera boshlagach, soatlik tekshiruvni o'chirish kerak.
- Til qoidasi (egasi): lidlarga doim faqat o'zbekcha javob, ruscha umuman yo'q. brain.py 4-qoida, kb.md va soatlik tekshiruv shunga moslandi.
- QATTIQ TOPSHIRIQ (egasi): har target videosiga faqat o'sha videoning ma'lumoti va narxi, o'zbekcha; narx aytilmagan bo'lsa eng kam-eng ko'p.
  Umumiy ro'yxat yozilmaydi. brain.py 7-qoida va reklama.json matnlari shunga moslandi. ManyChat umumiy javobi (23:18 da yoqildi) buni qilmaydi.
- 23:35: META BLOKI OCHILDI. Egasi kompyuterda developers.facebook.com/apps da captcha + telefon kodi bilan tasdiqladi. Kalit almashtirilmadi.
  23:38 /ulanish: kalit, Instagram, Direct hammasi ✅. Soatlik tekshiruv (trig_016zrv...) o'chirildi.
- ManyChat endi kerak emas (egasi xohlamaydi): Default Reply'ni o'chirish, obunani 5-yanvargacha bekor qilish (egasi qo'lda).
  Bot javobi "thread owner" xatosi bilan ketmasa, ManyChat'dan mm.dverok'ni uzish kerak.
- 23:50: egasi buyrug'i: bot faqat YANGI lidlarga yozsin. nazorat.YANGI_DAN = 2026-12-24 23:45 (Toshkent): undan oldingi xabar va kommentlarga
  javob yozilmaydi; undan oldin boshlangan Direct suhbatlari 7 kunga egasiga qoldirildi (takeover), lid yana yozsa Telegram'ga xabar keladi.
  Sinov akkauntlari (SINOVCHI) bundan mustasno.
- YAKUNIY NARX QOIDASI (egasi): bitta video = shu videoda aytilgan to'liq ma'lumot + egasi aytgan bitta narx. Oraliq (falondan falongacha) yozilmaydi.
  Narx reklama.json "narx" da yoki Telegram /narx da (kv video_narx:<post>, ustun). Narx yo'q bo'lsa bot narx yozmaydi, raqam so'raydi.
  Egasidan kutilyapti: 5 ta target videosining narxi (27-oktabr temir eshik narxi yo'q; "5 yil kafolat" 7,5 mln yoki 8,5 mln).
- KELISHUV (egasi): targetga yangi video yoqishdan OLDIN Claude egasidan shu videoning narxi va narx ichida nima borligini so'raydi, keyin saqlaydi.
  Bot egasidan narx SO'RAMAYDI (egasi xohlamadi): hammasi oldindan Claude bilan reklama.json ga kiritiladi, target o'chsa ham qoladi.
  Videosiz kelgan Direct lidga so'ragan mahsulotining umumiy narxi aytiladi (oraliq mumkin).
- 25-dekabr 00:10: egasi: "23:56 dan kim yozsa, videosiga qarab javob ber". Avval yozgan lidlarga 7 kunlik jimlik olindi; YANGI_DAN dan oldingi
  xabarlarga baribir yozilmaydi. Xodim gaplashayotgan suhbatda ham lid yangi video/reklamadan so'rasa, bot shu video narxini aytadi.
- Target videolari: 1 DgiHP6aIxYD, 2 DgmhItkIeme, 3 Dg2DmgYBl_C, 4 DgxOOdCIkDP, 5 De_5N8AufRP (egasi har biriga narx va ma'lumot aytadi).
- 25-dekabr: egasi 5 ta video narxini aytdi (reklama.json): 1) 4-dekabr temir 8 mln; 2) 6-dekabr rom 950 000 dan, seriya/razmerga qarab, batafsil menejer;
  3) 12-dekabr rom: bir xil gap "MM DVEROK'da shunday romlar ishlanadi" + raqam, narx so'ralsa 950 000 dan; 4) MDF umumiy ma'lumot + 1 200 000 dan;
  5) 27-oktabr temir 8 mln + kafolat (yili aytilmagan, so'raldi).
- 25-dekabr 00:50: 27-oktabr temir eshik 8 mln ichida dostavka va ustanovka bor (egasi tasdiqladi). Kafolat yili hali aytilmagan. Bot jonli ishladi (komment + Direct to'g'ri narx bilan).
- 25-dekabr: MIJOZLAR BOTI (bot/mijoz.py): bo'limli katalog (temir, MDF, Akfa, Engelberg, surilma), narx, video, raqam qoldirish -> egasiga xabar.
  Alohida bot: @BotFather /newbot -> token Render'da MIJOZ_BOT_TOKEN. Egasi buni YORDAMCHI'ga qo'shmaslikni aytdi. Keyingi: egasi uchun ilova (lidlar, qo'ng'iroq, savdo).
- 25-dekabr 01:30: mijozlar boti ishga tushdi (t.me/mmdverok_katalog_bot). Rasm/video qo'shish: EGASI o'sha botning o'ziga tashlaydi -> bo'lim tugmasi.
  /rasmlar bilan o'chiradi (mijoz_media jadvali). 5 ta target videosi Instagram'dan avtomatik yuklanadi (INSTADAN).
- 25-dekabr 01:40: katalogni bot o'zi to'ldiradi (mijoz.instadan_ol): tahlil qilingan Instagram postlari -> Claude bo'lim va 0-4 ta kadr tanlaydi; har birining tagida egasiga 🗑.
- 25-dekabr 01:28: katalog botda savolga Claude o'zi javob beradi (_savol). Branch'da tayyor, main'ga katalog to'lib bo'lgach yuboriladi (qayta yonish rasm olishni uzib qo'ymasin).
- Katalog bot: mijozlar hisobi (mijoz_odam, mijoz_korish), baho 😍👍🤔👎 + izoh (mijoz_baho); egasiga /statistika va /mijozlar (o'sha botda, faqat unga).
- 25-dekabr 01:55: katalogda MODELLAR (mijoz_model): egasi rasm + izoh "Cloud / 1 800 000 / 60 70 80 90" tashlab MDF ni bosadi; /modellar bilan tuzatadi.
  Surilma va Akfa 6500 ga akfaaluminium.com rasmlari (bot/rasm, "Rasm: Akfa" deb yozilgan, namuna). Egasidan MDF modellar nomi, narxi, rasmi kutilyapti.
- 25-dekabr: katalogda AVTOMATIK SARALASH: egasi rasmlarni aralash tashlaydi, Claude bo'limga ajratadi (mijoz_navbat), tanimaganini so'raydi.
  Seriyasi noma'lum rom "akfa" umumiyga tushadi. /rasmlar = sortirovka (ko'chirish, o'chirish). Rasmlar tushgach, egasi bilan modellarga ajratamiz.
- Egasi Claude'ga bergan modellar bot/modellar.json + bot/rasm da (birinchisi: RD 3, NJ Doors, 2 000 000). Yangi model shu faylga qo'shiladi.
- MDF modellarida kafolat haqida YOZILMAYDI (egasi aytdi).
- OSTATKA (bot/ostatka.py): NJ Doors "ostatka sklad" kanali YOPIQ (egasi admin emas). Ikki yo'l: egasi postlarni katalog botga forward qiladi
  (24 soat amal qiladi) yoki kanal admini @mmdverok_katalog_bot ni admin qiladi (tahrirlar o'zi keladi, 7 kun). Mijozga faqat o'lchami
  borligi aytiladi, soni va $ narxi emas. /ostatka egasiga.
- MDF bo'limi vitrina: avval har modelning rasmi (nomi va tugma), narxi va ma'lumoti faqat ichiga kirganda (egasining talabi).
- Egasi narxni '2500.000' deb yozadi = 2 500 000. Albom tagida nom+narx bo'lsa, hamma rasm-video shu modelga tushadi (_albom_modeli).

- 25-dekabr: JAMOA ILOVASI (bot/ilova.py, bot/ilova.html): egasi "bot emas, ilova, telefonda yoki Telegram'da, ishlatish oson" dedi. Telegram Mini App,
  manzili /ilova; botdagi "Buyurtmalar" tugmasi yoki /ilova. Telefon ekraniga o'rnatish: ilova ichidagi "O'rnatish" (kalitli havola, #k=...).
  Bosqichlar faqat ketma-ket: Qo'ng'iroq -> O'lchov (razmersiz o'tmaydi) -> Narx va avans (narxsiz o'tmaydi) -> Tayyorlash -> O'rnatish ->
  Hisob-kitob (qarz qolsa yopilmaydi) -> Tugadi. Xodim botda "Buyurtmalar"ni bossa, egasidan ruxsat so'raladi; xodim narx va to'lovni ko'rmaydi.
  "Lidlar" bo'limi qongiroq jadvalidan. 25-dekabr 03:15 dan keyin egasi "ha" dedi, main'ga yuborildi.
- 25-dekabr: ILOVA TALABLARI (egasi): buyurtma = mijoz ismi + telefoni, tagida razmer, tayyor shablonli proyektlar, oyna va profil rangi, setka, podokonnik;
  2-bo'lim tovar rasxodi (el, techka, zet...); 3-bo'lim holati. Hammasi qilindi: buyurtma ichida 3 ta bo'lim. Yana talab qo'shishi mumkin.
  bot/rasxod.py: 16 shablon, profil metri, kesish ro'yxati, 6 metrlik profil soni, oyna, furnitura. ME'YORLAR TAXMINIY (el/techka/zet eni): egasi ustasidan
  aniq raqam olib "Me'yorlar" ga yozishi kerak, saqlanmaguncha ilova ogohlantiradi. Me'yor hozir hamma seriya uchun bitta.
- ROMCHI (Google Play: com.conamobile.romchi2, sayti oynachi.uz, Telegram t.me/romchi_rasmiy, dasturchi DavronXolikov): ochiq API topilmadi. Hozir: Romchi rasxodi skrinshoti yoki
  PDF ilovaga tashlanadi, Claude o'qib ro'yxat qiladi (hali haqiqiy Romchi skrinshotida sinalmagan). To'g'ridan-to'g'ri ulanish uchun dasturchisi bilan gaplashish kerak.
- 25-dekabr: egasi ilovaga ALOHIDA Telegram bot so'radi: ILOVA_BOT_TOKEN (Render). Egasi @BotFather'da ochadi, tokenni faqat Render'ga qo'yadi (chatga emas).
  Token bo'lmasa ilova lidlar botida ochiladi. Bot xabarlari ilova botidan, egasi uni hali ochmagan bo'lsa lidlar botidan keladi.
- 25-dekabr 03:20: ilova egasida ochildi ("yomon emas"), ertaga batafsil ko'riladi. Direct nazorati: "MM DVEROK Direct nazorati" rejali ishi, 9:47, 13:47, 17:47, 21:47, faqat o'qiydi.
- TOPILDI (tuzatilmagan): reklamadan kelgan "Можно узнать об этом подробнее?" lidlariga (eshyozova.k 23:50, owl.66028403, brustam7577) bot videoni tanimay "qaysi mahsulot
  kerak?" deb umumiy javob bergan. Windsor'da reklama biriktirmasi bo'sh ko'rinadi. Tekshirish kerak: webhook "referral" keladimi (ad_id reklama.json da bormi), nazorat orqali
  topilgan lidda referral yo'qligi. Yangi narxlardan (00:11) keyin reklamadan haqiqiy yangi lid kelmagan, video bo'yicha javob hali real lidda ko'rilmagan.
- Windsor: hozir Trial; bot unga bog'liq emas. Render va Anthropic API balansi muhim. ManyChat 5-yanvargacha bekor qilinsin.
- 25-dekabr 03:30: egasi "ekonomik variantga o'tkazamiz" dedi: tez rejim o'chirildi (CLAUDE_FAST standarti "0"), sarf hisoblagichi: bot/xarajat.py, Telegram /xarajat.
  Taxmin: 75 javob/kun = ~1,5 $/kun, ~45 $/oy (oldin 2 barobar). Bir necha kundan keyin /xarajat va console bilan solishtirish. 1 soatlik kesh to'g'ri: lidlar orasi ko'pincha 5-60 daqiqa.
- ManyChat eslatmasi har kuni 11:24, 14:24, 17:24, 20:24; egasi "o'chirdim" desa rejali ish o'chiriladi. Keyin ilovani mukammallashtirish.
- 25-dekabr 09:50: tungi Direct: hammasiga ~15 soniyada javob, video narxi to'g'ri (feya_19_853, umarbek_223, momin701: 8 mln). jahongir_jumaniyozovv videosi tanilmagan.
  Tuzatish: _shared_media_id endi ig_post_media_id, id, asset_id va sarlavha bo'yicha ham taniydi; tanilmasa Telegram hisobotida "🔎 Videosi tanilmadi (...)" sababi chiqadi.
- 25-dekabr 12:00: egasi botni yanada tejamkor qilishni so'radi (o'chirmasdan). Lidga javob JAVOB_MODEL (claude-sonnet-5-6, 2 barobar arzon, ~22 $/oy), video tahlili CLAUDE_MODEL da.
  /solishtir savol: ikki model javobi yonma-yon; /tejamkor, /aqlli: almashtirish. Haqiqiy API bilan sinalmagan, serverga chiqqach /solishtir bilan ko'rish.
- Reklama (3 kun): 27-oktabr temir 0,12 $/yozgan, 5 yil 0,27, 6-dekabr 0,26, MDF 0,35, 12-dekabr 0,80; Shaydo Sharm 0,65, Naftalan 1,03. Naftalan'ni to'xtatish egasidan so'ralgan, "ha" demagan.
- 25-dekabr: Naftalan guruhi (120258606757250091) egasining roziligi bilan to'xtatildi (3 kunda 3,09 $, 3 kishi yozgan). Qayta yoqish: enable_adset, faqat egasi aytsa.
- 25-dekabr: tejamkor model serverga chiqdi (cfa345f). Egasi: "qoidalar o'zgarmasin"; /solishtir skrinshotlari kutilmoqda.
- 25-dekabr: ILOVANI MUKAMMALLASHTIRISH, tartib: rasmlar ✓, ertalabki reja ✓, ishga mas'ul odam, mijozga hisob varaqasi, oylik hisobot.
  Rasmlar: buyurtma_rasm, fayllar /data/rasm da (DB_PATH yonida), havola imzoli va ertasigacha ishlaydi, buyurtmaga 40 tagacha, disk 150 MB dan kam qolsa rad etadi.
  Reja: ilova.ertalab(), har kuni 8:00, egasi + ishchilar (ishchiga pulsiz), ish bo'lmasa yozmaydi. Ilovada "Bugun" filtri (kechikkanlar bilan). Serverga egasi "ha" desa chiqadi.
- 25-dekabr 14:00: TOPILDI va tuzatildi: bot javob yozayotganda lid yana yozsa, oldingi xabari (telefon raqami ham) yo'qolardi, egasiga raqam bormasdi (hamza_kuryazov 09:59).
  Endi xabarlar birlashtirib javob olinadi, yuborilayotgan javob to'xtatilmaydi (_dm_yuborilyapti). Serverga egasi "ha" desa chiqadi.
