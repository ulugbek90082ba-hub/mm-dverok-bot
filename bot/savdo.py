"""Savdoni kuchaytirish qo'llanmasi: /savdo buyrug'i va har kungi maslahat (egasi uchun)."""
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=5))

# (kalit, sarlavha, matn)
BOLIMLAR = [
    ("asosiy", "🚨 Eng muhim xulosa", """🚨 ENG MUHIM XULOSA (SWOT, 2026-12-20)

Raqamlar: savdo ~50 mln/oy, foyda ~5 mln, kredit to'lovi ~70 mln/oy.
➡️ Kredit to'lovi foydadan 14 baravar katta. Savdoni 2 baravar oshirsak ham buni yopib bo'lmaydi.
➡️ 1-ish: BANKLAR BILAN QARZNI QAYTA TUZISH (muddatni cho'zish, imtiyozli davr). Maqsad: oylik to'lov 10–15 mln.
➡️ 2-ish: har kuni savdo uchun harakat — quyidagi bo'limlar.

💪 Eng katta kuchimiz: 11 yil tajriba + hammasi bir joyda (temir eshik, Akfa rom, Thermo, MDF) + 5 yil kafolat, o'lchash/dostavka/o'rnatish bepul.
🩹 Eng og'riqli joy: qarz va hamma ish egasiga bog'liq.
🚀 Eng katta imkoniyat: ipoteka va uy savdosi o'smoqda — yangi uy egalari eshik-rom oladi.
⚠️ Eng xavfli: to'lov kechiksa bank garovni olishi.

⛔ TO'XTATAMIZ: eski qarzni yangi qarz bilan yopishni; obunachi uchun reklama (2 mln → atigi 7 ta profil bosish).
▶️ BOSHLAYMIZ: har bir lid, buyurtma va reklama so'mini yozib borish.
🔝 KUCHAYTIRAMIZ: oyna-rom va temir eshik (foyda ~20%), MDF emas (~10%)."""),

    ("qongiroq", "📞 Qo'ng'iroq skripti", """📞 QO'NG'IROQ SKRIPTI

QOIDA: lid raqam qoldirsa — 15 daqiqada qo'ng'iroq. 1 soat kechiksak, u Imzo/Paradisga yozadi.
MAQSAD: narx aytish emas — USTANI UYGA BORISHGA VAQT BELGILASH. Usta borsa sotuv ehtimoli bir necha baravar oshadi.

1) Salom: "Assalomu alaykum, MM Dverokdan, ismim ___. Instagramda eshik/rom so'ragan edingiz."
2) Savol: "Uy yangimi yoki ta'mirmi? Nechta rom/eshik kerak? Qaysi tuman?"
3) Qiymat: "Biz 11 yildan beri ishlaymiz, 5 yil kafolat, o'lchash, dostavka va o'rnatish narx ichida."
4) Taklif: "Yangi yil aksiyasi: dvoynoy mexanizm bepul. Ustamiz bepul borib o'lchab bersin — ertaga 10:00 yoki 15:00, qaysi qulay?"
   (Ikkita vaqt taklif qiling, "qachon qulay?" deb so'ramang.)
5) Yakun: vaqt, manzil, mo'ljalni yozib oling. Kechqurun "ertaga kelamiz" deb SMS/Telegram yuboring.

Bot eslatadi: raqam qoldirgan, lekin buyurtma bermaganlarga 2 kundan keyin qayta qo'ng'iroq."""),

    ("etiroz", "🛡 E'tirozlarga javob", """🛡 E'TIROZLARGA JAVOB

❓ "Qimmat ekan"
✅ "Nimaga solishtiryapsiz? Bizda narx ichida dostavka, o'rnatish, moskit setka va 5 yil kafolat bor. Boshqalarda bularni alohida so'rang. Bepul o'lchab, aniq hisob qilib beraylik."

❓ "Imzo/Paradis arzonroq"
✅ "Bir xil narsani solishtiraylik: profil qalinligi (7 sm / 6,5 sm), kamera soni, armatura, kafolat yili, o'rnatish narxga kiradimi. Shundan keyin farq qolsa — gaplashamiz."

❓ "O'ylab ko'raman"
✅ "Albatta. Nimani o'ylab ko'rmoqchisiz — narxnimi, rangnimi? ... O'lchash bepul va hech narsaga majbur qilmaydi, ustamiz borib aniq hisob qilsin, keyin bemalol o'ylaysiz."

❓ "Pulim hozir yo'q"
✅ "Bo'lib to'lash (nasiya) bor (shartnoma tuzilgach). Yoki 30% oldindan bering — narxni qotiramiz, bahorda o'rnatamiz."

❓ "Bahorda qilaman"
✅ "Bahorda navbat uzun va dollar ko'tarilishi mumkin. Hozir 30% bilan narxni qotirib qo'yamiz — o'rnatish xohlagan vaqtingizda."

QOIDA: e'tirozdan keyin har doim keyingi qadamni taklif qiling (o'lchash, oldindan to'lov)."""),

    ("aksiya", "🎁 Tayyor aksiya matnlari", """🎁 TAYYOR AKSIYA MATNLARI
(/aksiya <matn> bilan doimiy mijozlarga yuboriladi)

1) TAVSIYA:
"Assalomu alaykum! MM Dverok sizni Yangi yil bilan tabriklaydi 🎄 Tanishingiz yoki qarindoshingiz bizdan eshik yoki rom buyurtma qilsa — sizga 200 000 so'm sovg'a. Ismingizni aytishlari kifoya. Tel: +998 33 005 66 66"

2) BAHORGI OLDINDAN BUYURTMA:
"Bahorda ta'mir qilasizmi? Narxni hozir qotiring: 30% oldindan to'lasangiz, dollar qancha ko'tarilmasin, narx o'zgarmaydi. O'rnatish bahorda. Tel: +998 33 005 66 66"

3) QISHKI ISSIQLIK:
"Uyingizdan issiqlik qochyaptimi? Akfa 7000 Quatro — sovuqning 65% ini ushlab qoladi. Bepul o'lchash, 5 yil kafolat, Yangi yil aksiyasida dvoynoy mexanizm sovg'a."

4) UY UCHUN TO'PLAM:
"Yangi uy oldingizmi? Kirish eshigi + oyna-romlar + ichki eshiklar — hammasi bir joyda, bitta usta, bitta kafolat. To'plamga maxsus narx."

Sovg'a miqdorini foydaga qarab belgilang: oyna-rom buyurtmasidan ~300 ming foyda qoladi — sovg'a undan oshmasin."""),

    ("oldindan", "💰 Bahorgi oldindan buyurtma", """💰 BAHORGI OLDINDAN BUYURTMA (qishda pul kiritish)

Nima: mijoz hozir 30% to'laydi, narx qotiriladi, o'rnatish bahorda.
Nega: qishda savdo sust, kreditga pul kerak. Bu pulni hozir kiritadi.

Qanday:
1. Instagramga post + story: "Narxni hozir qotiring".
2. /raqamlar dagi va o'tgan oylarda narx so'raganlarga qo'ng'iroq.
3. Doimiy mijozlarga /aksiya bilan xabar.
4. Har to'lovga SHARTNOMA yozing: summa, o'lcham, model, o'rnatish oyi, narx qotirilgani.

⚠️ Ehtiyot: oldindan olingan pulni kreditga to'liq sarflab yubormang — bahorda tovar olish uchun kerak bo'ladi. Avval tovar tannarxini chetga ajrating."""),

    ("agent", "🤝 Ustalar, prorablar, quruvchilar", """🤝 HAMKORLAR ORQALI SOTISH

1) USTA VA PRORABLAR (eng tez kanal)
- Ta'mirchi, kafelchi, elektrik, gipsokartonchi — mijozga "romni qayerdan olay" degan savolga ular javob beradi.
- Taklif: har bir buyurtmadan 5% (pul buyurtma to'langach).
- Har kuni 2–3 ta usta bilan gaplashing. Raqamini, ismini yozib boring.
- Har bir ustaga 10 ta vizitka va Instagram/telefon.

2) QURUVCHILAR (STROY) VA RIELTORLAR
- Urganchda qurilayotgan binolar ro'yxatini tuzing (qurilish joylarini aylanib chiqing).
- Quruvchiga: "Kvartira egalariga eshik-rom bo'yicha bizni tavsiya qiling — har buyurtmadan foiz yoki ulgurji narx."
- Rieltorga: uy sotib olgan mijozni yuborsa — foiz.
- Ipoteka o'smoqda (2026 II chorak: 7,4 trln so'm, +48%, CBU) — yangi uy egalari = mijoz.

3) HISOB
Har bir hamkor bo'yicha: nechta mijoz yubordi, nechta sotildi, qancha foiz to'landi."""),

    ("nasiya", "💳 Nasiya (bo'lib to'lash)", """💳 NASIYA (BO'LIB TO'LASH)

Nega: o'rtacha buyurtma ~5 mln — ko'p odam birdan to'lay olmaydi. Nasiya bo'lsa "pulim yo'q" e'tirozi yo'qoladi.

Qadamlar:
1. Ishonch, Alif, Uzum Nasiya va boshqa kompaniyalar bilan gaplashing.
2. Har biridan so'rang: komissiya necha foiz? Pul sizga necha kunda tushadi? Qanday hujjat kerak (YaTT/MChJ, bank rekviziti)? Muddatlar (3/6/12 oy)?
3. Solishtiring va 1–2 tasini tanlang.
4. Komissiyani narxga qo'shing yoki faqat oyna-rom/temir eshikka bering (MDF foydasi kam).
5. Instagram bio va har bir postga: "Bo'lib to'lash bor".

⚠️ Komissiya foydadan ko'p yemasin: oyna-rom foydasi ~20%. Komissiya 10%+ bo'lsa — narxga qo'shing."""),

    ("chek", "📈 Har buyurtmani kattalashtirish", """📈 HAR BUYURTMADAN KO'PROQ

1) QO'SHIMCHA SOTISH (har o'lchashda taklif qiling):
- Rom bilan: podokonnik, otkos, jalyuzi, qo'shimcha moskit setka, dvoynoy mexanizm.
- Temir eshik bilan: qo'shimcha qulf, yopqich (dovodchik), nalichnik, ichki eshik.
- Maqsad: o'rtacha chek 5 mln → 5,5–6 mln.

2) TO'PLAM:
"Kirish eshigi + barcha romlar + ichki eshiklar" — bir mijozdan 3 ta buyurtma.

3) BUTUN UYNI O'LCHANG:
Usta bitta rom uchun borsa ham, uydagi hamma rom va eshiklarni ko'rib, "bularni ham almashtirish kerakmi?" deb so'rasin.

4) TEZ SOTILMAGAN TOVAR:
Omborda turib qolgan eshiklarni chegirma bilan soting — muzlab yotgan pul kreditga kerak."""),

    ("bepul", "🆓 Bepul mijoz kanallari", """🆓 BEPUL KANALLAR

1. OLX.uz — har bir mahsulotga alohida e'lon (temir eshik, Akfa rom, MDF). Rasmlar haqiqiy bo'lsin. Har hafta yangilang.
2. Google Maps va Yandex Maps — do'konni qo'shing, manzil, telefon, ish vaqti, rasm. Har mijozdan baho yozishni so'rang.
3. Telegram — Urganch/Xorazm e'lon guruhlariga haftada 2 marta post.
4. WhatsApp/Telegram status — har kuni o'rnatilgan ish rasmi.
5. Eski mijozlar — tavsiya sovg'asi (Aksiya bo'limi).
6. Do'kon oldiga katta banner: "Bo'lib to'lash · 5 yil kafolat · Bepul o'lchash"."""),

    ("video", "🎬 Instagram video rejasi", """🎬 INSTAGRAM VIDEO REJASI (haftasiga kamida 3 ta)

Ishlaydigan videolar:
1. "Qanday edi → qanday bo'ldi" — eski rom/eshik va yangisi.
2. Mijoz fikri — 10 soniya: "MM Dverok o'rnatdi, issiq bo'ldi, rahmat".
3. Taqqoslash — sifatli va sifatsiz profil kesimi (qalinlik, kamera, armatura).
4. Egasi gapiradi — "11 yildan beri ishlaymiz, men o'zim kelaman".
5. Narx bilan — "Akfa 7000 Quatro 1 kv.m 950 000 so'mdan, dostavka va o'rnatish ichida".

Har videoda: narx "...dan boshlanadi", telefon, "Direct'ga yozing".
Reklama: faqat "Yozish" (Direct) maqsadi bilan, faqat oyna-rom va temir eshikka. 1 lid ≤ 10–15 ming so'm."""),

    ("raqam", "📊 Har kuni nazorat raqamlari", """📊 NAZORAT RAQAMLARI (har kuni daftar yoki /hisobot)

Har kuni yozing:
- Nechta lid keldi (Direct, komment, qo'ng'iroq)?
- Nechtasiga qo'ng'iroq qilindi?
- Nechta o'lchashga borildi?
- Nechta buyurtma, qancha summa?
- Reklamaga qancha pul ketdi?

Hisoblang (haftada 1 marta):
- 1 ta buyurtma reklamada necha so'mga tushdi?
- O'lchashdan buyurtmaga necha foiz o'tdi? (past bo'lsa — narx/taklif muammo)
- Lid → o'lchash necha foiz? (past bo'lsa — qo'ng'iroq muammo)
- Har buyurtmadan sof foyda.

Bilmagan narsani yaxshilab bo'lmaydi. Mijoz nega bizni tanlaganini 20 ta eski mijozdan so'rang va shu yerga yozing."""),

    ("qarz", "🏦 Bank va qarz", """🏦 BANK VA QARZ

1. Ro'yxat: har bir kredit — bank, qoldiq, oylik to'lov, foiz, muddat, garov.
2. Har bir bankka yozma ariza: muddatni cho'zish, 3–6 oy faqat foiz to'lash (imtiyozli davr). Sababni ko'rsating: savdo pasaygan, mavsumiy.
3. Eng katta oylik to'lovli bankdan boshlang.
4. To'lovni kechiktirishdan OLDIN bankka boring — kechikkandan keyin gaplashish qiyinroq.
5. Yurist bilan maslahat (garov va firmaning javobgarligi bo'yicha).
6. Yangi qarz faqat eski qarzni arzonroq foiz bilan almashtirish uchun. Kredit to'lash uchun yangi kredit — yo'q.

Claude'ga kreditlar ro'yxatini yuboring — har bir bank uchun ariza matnini tayyorlab beradi."""),

    ("kunlik", "🗓 Kunlik va haftalik tartib", """🗓 KUNLIK TARTIB

09:00 — bot ertalabki rejasini o'qish, /raqamlar
09:30 — kecha raqam qoldirganlarga qo'ng'iroq (o'lchashga vaqt belgilash)
10:00–13:00 — o'lchash va o'rnatish
14:00 — 2–3 ta usta/prorab yoki quruvchi bilan uchrashuv
16:00 — 5–10 ta eski mijozga qo'ng'iroq (tavsiya, oldindan buyurtma)
18:00 — Instagram: 1 ta video yoki story
19:00 — kunlik raqamlarni yozish

HAFTALIK:
Dushanba — banklar va to'lovlar
Chorshanba — yangi hamkorlar (quruvchi, rieltor, nasiya)
Shanba — hafta raqamlari tahlili, keyingi hafta rejasi

Ishni topshiring: o'lchash va o'rnatishni ishonchli ustaga bering — egasi sotish va hamkorlarga vaqt ajratsin."""),
]

MASLAHATLAR = [
    "Raqam qoldirgan lidga 15 daqiqada qo'ng'iroq qiling — maqsad o'lchashga vaqt belgilash.",
    "Bugun 5 ta eski mijozga qo'ng'iroq: 'Tanishingiz buyurtma bersa, sizga sovg'a bor'.",
    "Har o'lchashda butun uydagi rom va eshiklarni ko'ring — qo'shimcha buyurtma so'rang.",
    "Bugun 2 ta usta yoki prorabga: 'Mijoz olib kelsang — 5%'.",
    "'Qimmat' desa — narx ichidagi narsalarni sanang: dostavka, o'rnatish, setka, 5 yil kafolat.",
    "Bahorgi oldindan buyurtma: 30% to'lasa narx qotiriladi. Qishda pul kiritadi.",
    "Instagramga bugun 'qanday edi → qanday bo'ldi' video qo'ying.",
    "Kechagi raqamlarni yozdingizmi? Lid → o'lchash → buyurtma.",
    "Mijozga ikki vaqt taklif qiling: 'ertaga 10:00 yoki 15:00?' — 'qachon qulay' demang.",
    "Har mijozdan Google/Yandex xaritada baho yozib berishni so'rang.",
    "Reklama pulini faqat oyna-rom va temir eshikka sarflang — MDF foydasi kam.",
    "Bankka to'lov kechikishidan OLDIN boring.",
    "O'rnatish tugagach, mijoz bilan 10 soniyalik video fikr oling.",
    "Bugun bitta quruvchi yoki rieltor bilan gaplashing.",
]


def menu():
    return [[(BOLIMLAR[i][1], f"sv:{BOLIMLAR[i][0]}")] for i in range(len(BOLIMLAR))]


def bolim(key: str) -> str:
    for k, _, t in BOLIMLAR:
        if k == key:
            return t
    return "Bo'lim topilmadi. /savdo"


def bugungi_maslahat() -> str:
    d = datetime.now(TZ).toordinal()
    return "💡 Bugungi savdo maslahati: " + MASLAHATLAR[d % len(MASLAHATLAR)]
