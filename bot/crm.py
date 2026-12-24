"""Doimiy mijozlar bazasi: Telegram kontakt orqali qo'shish, tug'ilgan kun, oylik xabar, aksiya."""
import asyncio
import logging
import re
import time
from datetime import datetime, timedelta, timezone

from . import config, db

log = logging.getLogger("crm")
TZ = timezone(timedelta(hours=5))

db.q("""CREATE TABLE IF NOT EXISTS mijozlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ism TEXT, tel TEXT UNIQUE, tuman TEXT, mahsulot TEXT, tugilgan TEXT,
    izoh TEXT, tg_id TEXT, created REAL, last_touch REAL
)""")

KALIT = re.compile(r"\b(q|k)l?[iy]?ent\b|\bklient\b|\bkliyent\b|\bmijoz\b|\bклиент\b", re.I)
TUMANLAR = {
    "urganch": "Urganch", "gurlan": "Gurlan", "xiva": "Xiva", "hiva": "Xiva", "xonqa": "Xonqa",
    "honqa": "Xonqa", "hazorasp": "Hazorasp", "xazorasp": "Hazorasp", "bogot": "Bog'ot",
    "bog'ot": "Bog'ot", "yangiariq": "Yangiariq", "yangibozor": "Yangibozor",
    "qoshkopir": "Qo'shko'pir", "qo'shko'pir": "Qo'shko'pir", "koshkopir": "Qo'shko'pir",
    "shovot": "Shovot", "tuproqqala": "Tuproqqal'a", "tuproqqal'a": "Tuproqqal'a",
    "pitnak": "Tuproqqal'a", "xorazm": "Xorazm", "nukus": "Nukus", "beruniy": "Beruniy",
}
MAHSULOT = {
    "akfa": "Akfa", "engelberg": "Engelberg", "englberg": "Engelberg", "termo": "Thermo",
    "thermo": "Thermo", "bkt": "BKT", "penta": "Penta", "mdf": "MDF eshik",
    "temir": "Temir eshik", "metal": "Temir eshik", "eshik": "Eshik", "oyna": "Oyna-rom",
    "rom": "Oyna-rom", "deraza": "Oyna-rom", "aluminiy": "Alyuminiy", "alyuminiy": "Alyuminiy",
}
SANA = re.compile(r"\b(\d{1,2})[./-](\d{1,2})(?:[./-](\d{2,4}))?\b")


def toza_tel(t: str) -> str:
    d = re.sub(r"\D", "", t or "")
    if len(d) == 9:
        d = "998" + d
    return "+" + d if d else ""


def parse(nom: str) -> dict:
    """'Ulugbek oga qlent gurlan akfa 15.03' -> ism, tuman, mahsulot, tug'ilgan kun."""
    s = nom or ""
    low = s.lower().replace("ʻ", "'").replace("’", "'")
    tuman = next((v for k, v in TUMANLAR.items() if re.search(rf"\b{re.escape(k)}\b", low)), "")
    mahs = []
    for k, v in MAHSULOT.items():
        if re.search(rf"\b{re.escape(k)}", low) and v not in mahs:
            mahs.append(v)
    tug = ""
    m = SANA.search(s)
    if m and 1 <= int(m.group(1)) <= 31 and 1 <= int(m.group(2)) <= 12:
        tug = f"{int(m.group(2)):02d}-{int(m.group(1)):02d}"  # MM-DD
    # ism: kalit so'zdan oldingi qism
    ism = re.split(KALIT, s)[0].strip() if KALIT.search(s) else s
    ism = SANA.sub("", ism).strip(" ,.-") or s.strip()
    return {"ism": ism, "tuman": tuman, "mahsulot": ", ".join(mahs), "tugilgan": tug}


def is_mijoz_nomi(nom: str) -> bool:
    return bool(KALIT.search(nom or ""))


def qosh(ism, tel, tuman="", mahsulot="", tugilgan="", izoh="", tg_id="") -> tuple[int, bool]:
    tel = toza_tel(tel)
    old = db.q("SELECT id FROM mijozlar WHERE tel=?", (tel,)) if tel else []
    if old:
        db.q("""UPDATE mijozlar SET ism=?, tuman=COALESCE(NULLIF(?,''),tuman),
                mahsulot=COALESCE(NULLIF(?,''),mahsulot), tugilgan=COALESCE(NULLIF(?,''),tugilgan),
                tg_id=COALESCE(NULLIF(?,''),tg_id) WHERE id=?""",
             (ism, tuman, mahsulot, tugilgan, tg_id, old[0]["id"]))
        return old[0]["id"], False
    db.q("""INSERT INTO mijozlar(ism, tel, tuman, mahsulot, tugilgan, izoh, tg_id, created, last_touch)
            VALUES(?,?,?,?,?,?,?,?,?)""",
         (ism, tel or None, tuman, mahsulot, tugilgan, izoh, tg_id, time.time(), time.time()))
    return db.q("SELECT max(id) AS i FROM mijozlar")[0]["i"], True


def barchasi() -> list[dict]:
    return [dict(r) for r in db.q("SELECT * FROM mijozlar ORDER BY id DESC")]


def bitta(i: int) -> dict | None:
    r = db.q("SELECT * FROM mijozlar WHERE id=?", (i,))
    return dict(r[0]) if r else None


def ochir(i: int):
    db.q("DELETE FROM mijozlar WHERE id=?", (i,))


def tug_qoy(i: int, sana: str) -> bool:
    m = SANA.search(sana)
    if not m:
        return False
    db.q("UPDATE mijozlar SET tugilgan=? WHERE id=?", (f"{int(m.group(2)):02d}-{int(m.group(1)):02d}", i))
    return True


def touched(i: int):
    db.q("UPDATE mijozlar SET last_touch=? WHERE id=?", (time.time(), i))


def karta(m: dict) -> str:
    tug = ""
    if m.get("tugilgan"):
        mm, dd = m["tugilgan"].split("-")
        tug = f"\n🎂 {dd}.{mm}"
    return (f"👤 {m['id']}. {m['ism']}\n📞 {m.get('tel') or '-'}"
            f"\n📍 {m.get('tuman') or '-'}   🛠 {m.get('mahsulot') or '-'}{tug}")


# ---------- AI matn ----------
async def matn(turi: str, m: dict, qoshimcha: str = "") -> str:
    from . import brain
    vazifa = {
        "tugilgan": "Mijozni tug'ilgan kuni bilan samimiy, chiroyli tabrikla. Sotuv taklifi qilma, "
                    "faqat oxirida 'MM DVEROK oilasi' deb imzola.",
        "oylik": "Mijozdan hol-ahvol so'ra: o'rnatilgan eshik/derazalardan qishda shamol kirmayaptimi, "
                 "hammasi yaxshi ishlayaptimi. Muammo bo'lsa usta bepul ko'rib berishini ayt. "
                 "Mehribon, qisqa, ortiqcha reklama qilma.",
        "aksiya": "Mijozga yangi aksiya/video haqida qisqa, qiziqarli xabar yoz. Havola bo'lsa qo'sh.",
        "youtube": "Mijozga yangi YouTube videomiz haqida qisqa, qiziqtiradigan xabar yoz va havolani qo'sh.",
    }[turi]
    prompt = (f"Sen MM DVEROK (Urganch, eshik va derazalar) nomidan doimiy mijozga xabar yozasan.\n"
              f"Vazifa: {vazifa}\n"
              f"Mijoz: {m.get('ism')}; tumani: {m.get('tuman') or '-'}; olgan mahsuloti: {m.get('mahsulot') or '-'}.\n"
              f"{qoshimcha}\n"
              f"Qoidalar: o'zbek tilida, lotin alifbosida, 2-4 gap, 400 belgidan oshmasin, "
              f"'oga/opa' kabi hurmat bilan murojaat qil (ismdagi 'oga' bo'lsa saqla). "
              f"Narx aytma. Oxirida telefon: {config.PHONE}. Faqat xabar matnini qaytar.")
    try:
        r = await brain.client.messages.create(model=config.CLAUDE_MODEL, max_tokens=400,
                                               messages=[{"role": "user", "content": prompt}])
        brain.xarajat.yoz(r, "boshqa")
        return "".join(b.text for b in r.content if getattr(b, "type", "") == "text").strip()
    except Exception as e:
        log.exception("CRM matn xatosi: %s", e)
        return ""


# ---------- kunlik ish ----------
OYLIK_KUN = 30
OYLIK_LIMIT = 5  # kuniga nechta mijozga oylik xabar


async def kunlik(send):
    """Har kuni 10:00 da: tug'ilgan kunlar va oylik hol-ahvol xabarlari."""
    while True:
        try:
            now = datetime.now(TZ)
            key = now.strftime("%Y-%m-%d")
            if now.hour >= 10 and db.kv_get("crm_kunlik") != key:
                db.kv_set("crm_kunlik", key)
                await _bugun(send, now)
        except Exception as e:
            log.exception("CRM kunlik xatosi: %s", e)
        await asyncio.sleep(60)


async def _bugun(send, now):
    from . import yuborish
    bugun = now.strftime("%m-%d")
    for m in [dict(r) for r in db.q("SELECT * FROM mijozlar WHERE tugilgan=?", (bugun,))]:
        t = await matn("tugilgan", m)
        if t:
            await yuborish.mijozga(m, t, "🎂 Tug'ilgan kun", send)
    chegara = time.time() - OYLIK_KUN * 86400
    rows = db.q("SELECT * FROM mijozlar WHERE last_touch < ? ORDER BY last_touch LIMIT ?",
                (chegara, OYLIK_LIMIT))
    for m in [dict(r) for r in rows]:
        t = await matn("oylik", m)
        if t:
            await yuborish.mijozga(m, t, "🌬 Oylik hol-ahvol", send)


async def hammaga(turi: str, qoshimcha: str, send) -> int:
    """Aksiya yoki YouTube video: barcha mijozlarga shaxsiy xabar."""
    from . import yuborish
    n = 0
    for m in barchasi():
        t = await matn(turi, m, qoshimcha)
        if t:
            await yuborish.mijozga(m, t, "📣 " + ("YouTube video" if turi == "youtube" else "Aksiya"), send)
            n += 1
            await asyncio.sleep(1)
    return n
