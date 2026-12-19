"""Egasi uchun ishlar ro'yxati va eslatmalar (Telegram orqali, Toshkent vaqti)."""
import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone

from . import db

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

KUNLIK = ("☀️ Xayrli tong! Bugungi kundalik ishlar:\n"
          "1. Bot yig'gan raqamlarga 1 soat ichida qo'ng'iroq (/raqamlar)\n"
          "2. 10 ta eski mijozga qo'ng'iroq: 'tanishingizni olib keling, sovg'a bor'\n"
          "3. 2-3 ta usta/prorab bilan gaplashish (5% agent)\n"
          "4. Instagram'ga 1 ta video: o'rnatish, issiq oyna, xursand mijoz\n")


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
    while True:
        try:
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
                await send(KUNLIK + "\n" + text, buttons=buttons)
        except Exception as e:
            log.exception("Eslatma xatosi: %s", e)
        await asyncio.sleep(30)
