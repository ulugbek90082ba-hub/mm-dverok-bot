"""Egasi uchun ishlar ro'yxati va eslatmalar (Telegram orqali, Toshkent vaqti)."""
import asyncio
import logging
import re
import time
from datetime import datetime, timedelta, timezone

from . import db, savdo

log = logging.getLogger("eslatma")
TZ = timezone(timedelta(hours=5))

# Boshlang'ich ishlar rejasi (bir marta qo'shiladi)
REJA = [
    "Telegram botga 'Tahlil' deb yozib, natijani Claude'ga yuborish",
    "GitHub'dagi mm-dverok-bot'ni Private (yopiq) qilish",
    "Targetolog tugagach: mm.dverok'ni o'z Facebook sahifasiga ulash (Claude bilan)",
    "Kreditlar ro'yxati (bank, qoldiq, oylik, foiz) va oylik savdoni Claude'ga yuborish",
    "Har bir bankka kreditni qayta tuzish (restrukturizatsiya) arizasini topshirish",
    "Bank kreditlari bo'yicha yurist bilan maslahatlashish",
    "Ustalar va prorablar bilan 5% agent kelishuvi (har kuni 2-3 ta usta)",
    "Yangi qurilayotgan binolar ro'yxati, quruvchi firmalar bilan uchrashuv",
    "Ombordagi turib qolgan tovarni chegirma bilan sotish",
    "Akfa / yetkazib beruvchi bilan nasiya yoki kechiktirib to'lashni gaplashish",
    "2 ta 'Yozish' reklamani Claude bilan tayyorlab, 'ha' deb yoqish",
]

# Bir martalik eslatmalar: (sana-vaqt Toshkent, matn)
BIR_MARTA = [
    ("2026-12-20 10:00", "📊 Botga 'Tahlil' deb yozing va natijasini Claude'ga yuboring."),
    ("2026-12-20 18:00", "📣 Targetolog reklamasi tugadimi? Tugagan bo'lsa Claude'ga yozing: "
                         "mm.dverok'ni o'z sahifangizga ulaymiz va o'z reklamamizni tayyorlaymiz."),
    ("2026-12-21 10:00", "🏦 Bugun dushanba! Kreditlar ro'yxatini Claude'ga yozing: "
                         "bank — qoldiq — oylik to'lov — foiz. Va oxirgi oylardagi oylik savdo."),
    ("2026-12-22 10:00", "🏦 Bank arizalari tayyormi? Firma blankasida, muhr bilan. "
                         "Bugun eng katta oylik to'lovli bankka boring."),
]

# Egasi 2026-12-20 da qo'shgan ishlar (bir marta qo'shiladi va Telegram'ga yuboriladi)
YANGI_ISHLAR_V2 = [
    "Jasur bilan Versal bo'yicha ko'rishish",
    "Bekzoddan 770 pulni olish",
    "Imzo'dan shishalarni oldirish",
    "Banklardan kredit qarzlarini surishtirish",
    "Quruvchilar ro'yxatini tuzish va stroy bilan gaplashish",
]

YANGI_ISHLAR_V3 = [
    "Ishonch, Alif va boshqa nasiya kompaniyalari bilan bo'lib to'lash shartnomasini tuzish",
]

# Savdo qo'llanmasidan kelib chiqqan ishlar (/savdo)
YANGI_ISHLAR_V4 = [
    "Bahorgi oldindan buyurtma aksiyasini e'lon qilish (30% → narx qotiriladi)",
    "Eski mijozlarga tavsiya aksiyasini yuborish (/savdo → Aksiya matnlari)",
    "20 ta eski mijozdan 'nega bizni tanladingiz?' deb so'rash",
    "OLX.uz'ga e'lonlar, Google va Yandex xaritaga do'konni qo'shish",
    "Har kuni lid → o'lchash → buyurtma raqamlarini yozib borish",
    "Ombordagi turib qolgan tovar ro'yxatini tuzish",
]

KUNLIK = ("☀️ Xayrli tong! Bugungi kundalik ishlar:\n"
          "1. Bot yig'gan raqamlarga 1 soat ichida qo'ng'iroq (/raqamlar)\n"
          "2. 10 ta eski mijozga qo'ng'iroq: 'tanishingizni olib keling, sovg'a bor'\n"
          "3. 2-3 ta usta/prorab bilan gaplashish (5% agent)\n"
          "4. Instagram'ga 1 ta video: o'rnatish, issiq oyna, xursand mijoz\n")


# --- Raqam qoldirib, buyurtma bermagan lidlarga qayta qo'ng'iroq eslatmasi ---
QONGIROQ_KECHIKISH = 48 * 3600   # raqam qoldirgandan 2 kun keyin eslatamiz
QONGIROQ_MAX = 3                 # tugma bosilmasa, ko'pi bilan 3 marta (har kuni) eslatamiz

db.q("""CREATE TABLE IF NOT EXISTS qongiroq (
    id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT UNIQUE, username TEXT, channel TEXT,
    question TEXT, ts REAL, due REAL, status TEXT, tries INTEGER DEFAULT 0)""")


def _tel(phone: str) -> str:
    d = re.sub(r"\D", "", phone or "")
    return d[-9:] if len(d) >= 9 else ""


def raqam_qosh(phone: str, username: str, channel: str, question: str, ts: float | None = None):
    """Lid raqam qoldirganda chaqiriladi. Bir raqam bir marta yoziladi."""
    tel = _tel(phone)
    if not tel:
        return
    ts = ts or time.time()
    db.q("INSERT OR IGNORE INTO qongiroq(phone, username, channel, question, ts, due, status) "
         "VALUES(?,?,?,?,?,?, 'ochiq')", (tel, username, channel, (question or "")[:500], ts,
                                          ts + QONGIROQ_KECHIKISH))


def qongiroq_holat(i: int, status: str, kun: int = 0):
    if kun:
        db.q("UPDATE qongiroq SET due=?, tries=0 WHERE id=?", (time.time() + kun * 86400, i))
    else:
        db.q("UPDATE qongiroq SET status=? WHERE id=?", (status, i))


def _qongiroq_seed():
    """Birinchi ishga tushishda oxirgi 7 kunda raqam qoldirganlarni ham ro'yxatga olamiz."""
    if db.kv_get("qongiroq_seed_v1"):
        return
    for r in db.leads_since(time.time() - 7 * 86400):
        if r.get("phone"):
            raqam_qosh(r["phone"], r.get("username"), r.get("channel"), r.get("question"), r["ts"])
    db.kv_set("qongiroq_seed_v1", 1)


async def _qongiroq_tekshir(send):
    now_local = datetime.now(TZ)
    if not 9 <= now_local.hour < 20:
        return  # kechasi bezovta qilmaymiz
    rows = db.q("SELECT * FROM qongiroq WHERE status='ochiq' AND due<=? ORDER BY due LIMIT 5", (time.time(),))
    for r in rows:
        r = dict(r)
        kun = max(1, int((time.time() - r["ts"]) // 86400))
        await send(
            f"📞 QAYTA QO'NG'IROQ QILING\n"
            f"@{r['username']} ({r['channel']}) {kun} kun oldin raqam qoldirgan: +998{r['phone']}\n"
            f"❓ U so'ragan edi: {r['question']}\n\n"
            "Buyurtma berdimi? Qo'ng'iroq qilib, natijani belgilang:",
            buttons=[[("✅ Sotildi", f"qng_ok:{r['id']}"), ("❌ Olmadi", f"qng_no:{r['id']}")],
                     [("🤔 O'ylayapti — 2 kundan keyin", f"qng_wait:{r['id']}")]])
        tries = r["tries"] + 1
        if tries >= QONGIROQ_MAX:
            db.q("UPDATE qongiroq SET tries=?, status='eskirdi' WHERE id=?", (tries, r["id"]))
        else:
            db.q("UPDATE qongiroq SET tries=?, due=? WHERE id=?", (tries, time.time() + 86400, r["id"]))


def _parse(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=TZ).timestamp()


def seed():
    if db.kv_get("eslatma_seed_v1"):
        return
    db.kv_set("ishlar", [{"id": i + 1, "t": t, "done": False} for i, t in enumerate(REJA)])
    db.kv_set("eslatmalar", [{"id": i + 1, "ts": _parse(w), "t": t, "sent": False}
                             for i, (w, t) in enumerate(BIR_MARTA)])
    db.kv_set("eslatma_seed_v1", 1)


def ishlar() -> list:
    return db.kv_get("ishlar", [])


def ishlar_text() -> tuple[str, list]:
    items = ishlar()
    open_ = [x for x in items if not x["done"]]
    done = [x for x in items if x["done"]]
    lines = ["📋 ISHLAR REJASI"]
    for x in open_:
        lines.append(f"⬜ {x['id']}. {x['t']}")
    if done:
        lines.append("")
        for x in done:
            lines.append(f"✅ {x['id']}. {x['t']}")
    lines.append("\nBajarsangiz tugmani bosing. Yangi ish: /qosh <matn>")
    buttons = [[(f"✅ {x['id']}", f"ish_ok:{x['id']}") for x in open_[i:i + 4]]
               for i in range(0, len(open_), 4)]
    return "\n".join(lines), buttons


def add_ish(t: str) -> int:
    items = ishlar()
    nid = max([x["id"] for x in items] + [0]) + 1
    items.append({"id": nid, "t": t, "done": False})
    db.kv_set("ishlar", items)
    return nid


def done_ish(i: int) -> str | None:
    items = ishlar()
    for x in items:
        if x["id"] == i:
            x["done"] = True
            db.kv_set("ishlar", items)
            return x["t"]
    return None


def add_eslatma(ts: float, t: str) -> int:
    items = db.kv_get("eslatmalar", [])
    nid = max([x["id"] for x in items] + [0]) + 1
    items.append({"id": nid, "ts": ts, "t": t, "sent": False})
    db.kv_set("eslatmalar", items)
    return nid


def snooze(i: int, minutes: int = 60):
    items = db.kv_get("eslatmalar", [])
    for x in items:
        if x["id"] == i:
            x["ts"] = time.time() + minutes * 60
            x["sent"] = False
    db.kv_set("eslatmalar", items)


async def forever(send):
    """Har 30 soniyada muddati kelgan eslatmalarni, har kuni 09:00 da kunlik rejani yuboradi."""
    seed()
    _qongiroq_seed()
    yangi = []
    if not db.kv_get("ishlar_v2"):
        yangi += YANGI_ISHLAR_V2
        db.kv_set("ishlar_v2", 1)
    if not db.kv_get("ishlar_v3"):
        yangi += YANGI_ISHLAR_V3
        db.kv_set("ishlar_v3", 1)
    if not db.kv_get("ishlar_v4"):
        yangi += YANGI_ISHLAR_V4
        db.kv_set("ishlar_v4", 1)
    if yangi:
        for t in yangi:
            add_ish(t)
        try:
            text, buttons = ishlar_text()
            await send("🆕 Yangi ishlar qo'shildi!\n\n" + text, buttons=buttons)
        except Exception as e:
            log.error("Yangi ishlar yuborilmadi: %s", e)
    if not db.kv_get("esl_uygotish_v1"):
        db.kv_set("esl_uygotish_v1", 1)
        if time.time() < _parse("2026-12-21 08:00"):
            add_eslatma(_parse("2026-12-21 08:00"),
                        "☀️ Xayrli tong, Yashulli! Soat 8:00 — turish vaqti.\n\n"
                        "Bugungi asosiy ish — TARGET:\n"
                        "1. Telefonda Gmail (u...0@gmail.com) ochiqmi tekshiring. Yo'q bo'lsa: "
                        "accounts.google.com/signin/recovery → SMS kod → yangi parol → 'Пароли'ga saqlang.\n"
                        "2. business.facebook.com → '+ Добавить' → 'Предоставить себе доступ к Страницам' → "
                        "hamma tugmalarni yoqing → 'Назначить объекты' → Google bilan tasdiqlang.\n"
                        "3. Claude'ga 'tayyor' deb yozing — u targetni yaratadi.\n\n"
                        "Yoki tezkor yo'l: Instagram → video → 'Продвигать' (Claude bilan).")
    if not db.kv_get("savdo_elon_v1"):
        db.kv_set("savdo_elon_v1", 1)
        try:
            await send(savdo.bolim("asosiy"))
            await send("📘 Botga SAVDO QO'LLANMASI qo'shildi: qo'ng'iroq skripti, e'tirozlarga javob, tayyor aksiya "
                       "matnlari, nasiya, hamkorlar, bepul kanallar, video rejasi, nazorat raqamlari, bank, kunlik tartib.\n"
                       "Istalgan vaqt /savdo deb yozing. Har kuni ertalab bitta maslahat ham keladi.",
                       buttons=savdo.menu())
        except Exception as e:
            log.error("Savdo qo'llanmasi e'loni yuborilmadi: %s", e)
    while True:
        try:
            await _qongiroq_tekshir(send)
            now = time.time()
            items = db.kv_get("eslatmalar", [])
            changed = False
            for x in items:
                if not x["sent"] and x["ts"] <= now:
                    await send("⏰ ESLATMA\n" + x["t"],
                               buttons=[[("✅ Bajardim", f"esl_ok:{x['id']}"),
                                         ("⏰ 1 soatdan keyin", f"esl_snz:{x['id']}")]])
                    x["sent"] = True
                    changed = True
            if changed:
                db.kv_set("eslatmalar", items)
            today = datetime.now(TZ)
            key = today.strftime("%Y-%m-%d")
            if today.hour >= 9 and db.kv_get("kunlik_reja_sent") != key:
                db.kv_set("kunlik_reja_sent", key)
                text, buttons = ishlar_text()
                await send(KUNLIK + "\n" + savdo.bugungi_maslahat() + "\n\n" + text, buttons=buttons)
        except Exception as e:
            log.exception("Eslatma xatosi: %s", e)
        await asyncio.sleep(30)
