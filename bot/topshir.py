"""Topshirish-qabul qilish boti (qog'oz akt o'rniga). Alohida bot: TOPSHIR_BOT_TOKEN.

Usta: mijoz ma'lumoti -> ish rasmlari -> dumaloq video "topshirdim" -> mijozga havola.
Mijoz: havola -> raqamini tasdiqlaydi -> bo'limlarni belgilaydi -> yuzi va ishni dumaloq videoda ko'rsatadi -> baho, fikr -> "Qabul qildim".
Egasi: hamma aktlar, videolar, ustalar ro'yxati.

Dumaloq video (video_note) tanlangan: uni Telegram'da galereyadan yuklab bo'lmaydi, shu yerda kamerada olinadi.
Bot yuz KO'RINISHINI tekshiradi, kimligini aniqlamaydi (bank Face ID'si emas).
"""
import asyncio
import base64
import json
import logging
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import httpx

from . import config, db

log = logging.getLogger("topshir")
TZ = timezone(timedelta(hours=5))
db.q("CREATE TABLE IF NOT EXISTS akt (id INTEGER PRIMARY KEY AUTOINCREMENT, kod TEXT UNIQUE, holat TEXT, usta_chat TEXT, usta_ism TEXT, "
     "mijoz TEXT, tel TEXT, manzil TEXT, ish TEXT, usta_video TEXT, mijoz_chat TEXT, mijoz_tel TEXT, fio TEXT, belgi TEXT DEFAULT '[]', "
     "kamchilik TEXT, mijoz_video TEXT, tekshiruv TEXT, baho INTEGER, fikr TEXT, yaratildi REAL, topshirildi REAL, rozi REAL, qabul REAL)")
db.q("CREATE TABLE IF NOT EXISTS akt_media (id INTEGER PRIMARY KEY AUTOINCREMENT, akt INTEGER, turi TEXT, file_id TEXT)")
db.q("CREATE TABLE IF NOT EXISTS akt_usta (chat TEXT PRIMARY KEY, ism TEXT, ts REAL)")

BELGILAR = ["Hammasi to'liq o'rnatildi", "Oyna va romlar butun, tirnalmagan", "Yaxshi ochilib-yopiladi", "Joyi tozalab berildi"]
HOLAT = {"yozilmoqda": "✏️ yozilmoqda", "kutilmoqda": "⏳ mijozni kutyapti", "kamchilik": "⚠️ kamchilik bor", "qabul": "✅ qabul qilindi"}
SAVOLLAR = {  # usta to'ldiradigan qadamlar: maydon -> (savol, keyingisi)
    "mijoz": ("👤 Mijozning ismi va familiyasi?", "tel"),
    "tel": ("📞 Mijozning telefon raqami?\nMasalan: 90 123 45 67", "manzil"),
    "manzil": ("📍 Manzili? (tuman, mahalla)", "ish"),
    "ish": ("🪟 Nima o'rnatildi?\nMasalan: 4 ta Akfa oyna-rom, 1 ta temir eshik", "rasm"),
}
RASM_SAVOL = "📸 O'rnatilgan ishning rasm yoki videolarini yuboring. Bo'lgach \"Tayyor\"ni bosing."
DUMALOQ = "Yozish maydoni yonidagi 🎤 belgini bir marta bosing, u 📷 bo'ladi. Keyin uni bosib turib gapiring."
QAYTA_VIDEO = 2  # yuz ko'rinmasa shuncha marta qayta so'raymiz, keyin belgi qo'yib o'tkazamiz


def _tugma(qatorlar) -> dict:
    return {"inline_keyboard": [[{"text": t, **({"url": d} if d.startswith("http") else {"callback_data": d})}
                                 for t, d in q] for q in qatorlar]}


async def _call(method: str, **payload) -> dict:
    async with httpx.AsyncClient(timeout=20) as http:
        r = (await http.post(f"https://api.telegram.org/bot{config.TOPSHIR_BOT_TOKEN}/{method}", json=payload)).json()
    if not r.get("ok"):
        log.error("Telegram %s: %s", method, str(r.get("description"))[:200])
    return r


async def _yoz(chat, matn: str, tugma=None, **markup):
    if tugma:
        markup["reply_markup"] = _tugma(tugma)
    return await _call("sendMessage", chat_id=chat, text=matn[:4000], disable_web_page_preview=True, **markup)


def _egasimi(chat: str) -> bool:
    return bool(config.TELEGRAM_CHAT_ID) and chat == str(config.TELEGRAM_CHAT_ID)


def _ustami(chat: str) -> bool:
    return _egasimi(chat) or bool(db.q("SELECT 1 FROM akt_usta WHERE chat=?", (chat,)))


def _akt(id_) -> dict | None:
    r = db.q("SELECT * FROM akt WHERE id=?", (id_,))
    return dict(r[0]) if r else None


def _yangila(id_: int, **m):
    db.q(f"UPDATE akt SET {', '.join(k + '=?' for k in m)} WHERE id=?", (*m.values(), id_))


def _holat(chat: str) -> dict:
    return db.kv_get(f"akt_holat:{chat}") or {}


def _qoy(chat: str, qadam: str | None = None, akt: int | None = None, **k):
    db.kv_set(f"akt_holat:{chat}", {"qadam": qadam, "akt": akt, **k} if qadam else None)


def _vaqt(ts) -> str:
    return datetime.fromtimestamp(ts, TZ).strftime("%d.%m.%Y %H:%M") if ts else "-"


def _raqam(text: str) -> str:
    d = re.sub(r"\D", "", text or "")
    if len(d) == 9:
        d = "998" + d
    return "+" + d if len(d) == 12 and d.startswith("998") else ""


def _usta_kod() -> str:
    kod = db.kv_get("akt_usta_kod")
    if not kod:
        kod = secrets.token_urlsafe(9)
        db.kv_set("akt_usta_kod", kod)
    return kod


def _havola(start: str) -> str:
    return f"https://t.me/{db.kv_get('akt_bot')}?start={start}"


def matn(a: dict) -> str:
    """Aktning to'liq matni (egasi va mijozga)."""
    out = [f"📄 TOPSHIRISH-QABUL QILISH №{a['id']}", f"Holati: {HOLAT[a['holat']]}", "",
           f"👤 Mijoz: {a['mijoz']}", f"📞 {a['tel']}", f"📍 {a['manzil']}", f"🪟 Ish: {a['ish']}",
           f"👷 Topshirdi: {a['usta_ism']}, {_vaqt(a['topshirildi'])}"]
    if a["mijoz_tel"]:
        mos = "✅ mos" if a["mijoz_tel"] == a["tel"] else "⚠️ usta yozgan raqamdan boshqa"
        out.append(f"📱 Telegram raqami: {a['mijoz_tel']} ({mos})")
    if a["kamchilik"]:
        out.append(f"⚠️ Aytilgan kamchilik: {a['kamchilik']}")
    if a["qabul"]:
        out += [""] + [f"✅ {b}" for b in BELGILAR] + [
            f"✍️ Qabul qildi: {a['fio']}, {_vaqt(a['qabul'])}", f"⭐ Baho: {a['baho']}/5", f"💬 Fikr: {a['fikr'] or '-'}"]
    return "\n".join(out)


async def _media_yubor(chat: str, a: dict):
    media = [dict(r) for r in db.q("SELECT turi, file_id FROM akt_media WHERE akt=? ORDER BY id LIMIT 30", (a["id"],))]
    for i in range(0, len(media), 10):
        b = media[i:i + 10]
        if len(b) == 1:
            await _call("sendVideo" if b[0]["turi"] == "video" else "sendPhoto", chat_id=chat, **{b[0]["turi"]: b[0]["file_id"]})
        else:
            await _call("sendMediaGroup", chat_id=chat, media=[{"type": m["turi"], "media": m["file_id"]} for m in b])
    if a["usta_video"]:
        await _call("sendVideoNote", chat_id=chat, video_note=a["usta_video"])


async def _toliq(chat: str, a: dict):
    await _yoz(chat, matn(a) + (f"\n🔎 Video tekshiruvi: {a['tekshiruv']}" if a["tekshiruv"] and _egasimi(chat) else ""))
    await _media_yubor(chat, a)
    if a["mijoz_video"]:
        await _yoz(chat, "🎥 Mijozning qabul qilish videosi:")
        await _call("sendVideoNote", chat_id=chat, video_note=a["mijoz_video"])


# ---------------- VIDEO TEKSHIRUVI ----------------
async def _tekshir(file_id: str) -> dict | None:
    """Kadrlarda odam yuzi va rom/eshik ko'rinadimi. Tekshirib bo'lmasa None."""
    from . import brain, media
    try:
        yol = (await _call("getFile", file_id=file_id))["result"]["file_path"]
        async with httpx.AsyncClient(timeout=60) as http:
            r = await http.get(f"https://api.telegram.org/file/bot{config.TOPSHIR_BOT_TOKEN}/{yol}")
            r.raise_for_status()
        kadrlar = await asyncio.to_thread(media._kadrlar, r.content, 6, 480)
        if not kadrlar:
            return None
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                "data": base64.b64encode(k).decode()}} for k in kadrlar]
        content.append({"type": "text", "text": "Shu video kadrlarini tekshir."})
        raw = await asyncio.wait_for(brain._call(
            [{"role": "user", "content": content}],
            "Bitta qisqa videoning kadrlari beriladi. Odam kimligini aniqlama va ta'riflama. Faqat ayt: yuz — kamida bitta kadrda "
            "odam yuzi ochiq va aniq ko'rinadimi; ish — kamida bitta kadrda o'rnatilgan oyna, rom yoki eshik ko'rinadimi.",
            "low", 1000, schema={"type": "object", "additionalProperties": False, "required": ["yuz", "ish"],
                                 "properties": {"yuz": {"type": "boolean"}, "ish": {"type": "boolean"}}}), 60)
        return json.loads(raw)
    except Exception as e:
        log.error("Video tekshirilmadi: %s", type(e).__name__)  # xato matnida token bo'lishi mumkin
        return None


# ---------------- USTA ----------------
async def _usta_menyu(chat: str):
    _qoy(chat)
    if _egasimi(chat):
        await _yoz(chat, "📄 TOPSHIRISH-QABUL QILISH BOTI\n\n/aktlar — hamma topshirilgan ishlar\n/ustalar — ustalar ro'yxati\n\n"
                   f"👷 Ustalarga shu havolani yuboring, bir marta bossa usta bo'lib qo'shiladi:\n{_havola('usta_' + _usta_kod())}\n\n"
                   "Mijozga bu havolani yubormang.", [[("📦 Ish topshirish", "yangi")], [("📋 Aktlar", "aktlar"), ("👷 Ustalar", "ustalar")]])
    else:
        await _yoz(chat, "Ish bitdimi? Pastdagini bosing 👇", [[("📦 Ish topshirish", "yangi")], [("📋 Mening ishlarim", "aktlar")]])


async def _aktlar(chat: str):
    rows = db.q("SELECT * FROM akt WHERE holat!='yozilmoqda'" + ("" if _egasimi(chat) else " AND usta_chat=?") + " ORDER BY id DESC LIMIT 20",
                () if _egasimi(chat) else (chat,))
    if not rows:
        return await _yoz(chat, "Hali topshirilgan ish yo'q.")
    await _yoz(chat, "📋 Oxirgi ishlar. Ko'rish uchun bosing:",
               [[(f"№{r['id']} {HOLAT[r['holat']].split()[0]} {r['mijoz']}"[:60], f"a:{r['id']}")] for r in rows])


async def _ustalar(chat: str):
    rows = db.q("SELECT * FROM akt_usta ORDER BY ts")
    await _yoz(chat, "👷 Ustalar. Chiqarish uchun bosing:" if rows else "Hali usta qo'shilmagan. /start dagi havolani ustalarga yuboring.",
               [[(f"🗑 {r['ism']}", f"ud:{r['chat']}")] for r in rows])


async def _topshirildi(chat: str, a: dict):
    _yangila(a["id"], holat="kutilmoqda", topshirildi=time.time())
    _qoy(chat)
    link = _havola("q_" + a["kod"])
    ulash = f"https://t.me/share/url?url={quote(link)}&text={quote('MM DVEROK: ishni qabul qilish uchun shu havolani bosing')}"
    await _yoz(chat, f"✅ №{a['id']} topshirildi.\n\nEndi shu havolani mijozga ({a['mijoz']}) yuboring. "
               f"U o'z telefonida bosib, qabul qiladi:\n{link}", [[("📤 Mijozga yuborish", ulash)]])
    if not _egasimi(chat):
        await _yoz(config.TELEGRAM_CHAT_ID, f"📦 {a['usta_ism']} ish topshirdi: №{a['id']}, {a['mijoz']}, {a['manzil']}. Mijoz qabul qilishini kutyapmiz.",
                   [[("👁 Ko'rish", f"a:{a['id']}")]])


# ---------------- MIJOZ ----------------
def _belgi_tugma(a: dict) -> list:
    bor = json.loads(a["belgi"])
    return [[(f"{'✅' if i in bor else '⬜'} {b}", f"b:{a['id']}:{i}")] for i, b in enumerate(BELGILAR)] + [
        [("⚠️ Kamchilik bor", f"k:{a['id']}")]]


async def _belgi_sora(chat: str, a: dict):
    _qoy(chat, "belgi", a["id"])
    await _yoz(chat, "Ishni tekshirib, har birini bosib belgilang 👇\nBiror joyi yoqmasa, \"Kamchilik bor\"ni bosing.", _belgi_tugma(a))


async def _mijoz_ochdi(chat: str, kod: str):
    r = db.q("SELECT * FROM akt WHERE kod=?", (kod,))
    a = dict(r[0]) if r else None
    if not a or a["holat"] == "yozilmoqda":
        return await _yoz(chat, f"Bu havola ishlamaydi. Savol bo'lsa: {config.PHONE}")
    if a["mijoz_chat"] and a["mijoz_chat"] != chat:
        return await _yoz(chat, f"Bu ish boshqa Telegram orqali ochilgan. Savol bo'lsa: {config.PHONE}")
    if a["usta_chat"] == chat and not _egasimi(chat):  # egasi sinab ko'rishi mumkin
        return await _yoz(chat, "Bu havola mijoz uchun. Uni mijozga yuboring, u o'z telefonida ochadi.")
    if a["holat"] == "qabul":
        return await _toliq(chat, a)
    if a["holat"] == "kamchilik":
        return await _yoz(chat, "Kamchilikni ustaga aytdik. Tuzatilgach, sizga shu yerda xabar keladi.")
    if a["mijoz_chat"]:
        return await _belgi_sora(chat, a)
    _qoy(chat, "kontakt", a["id"])
    await _yoz(chat, "Assalomu alaykum! Bu MM DVEROK. Ishni qabul qilish 2 daqiqa oladi.\n\n"
               "Avval raqamingizni tasdiqlang: pastdagi tugmani bosing 👇",
               reply_markup={"keyboard": [[{"text": "📱 Raqamimni tasdiqlash", "request_contact": True}]],
                             "resize_keyboard": True, "one_time_keyboard": True})


async def _mijoz_video(chat: str, a: dict, file_id: str, urinish: int):
    await _yoz(chat, "⏳ Videoni tekshiryapman...")
    t = await _tekshir(file_id)
    if t and not (t["yuz"] and t["ish"]) and urinish < QAYTA_VIDEO:
        yoq = " va ".join(n for n, bor in (("yuzingiz", t["yuz"]), ("o'rnatilgan ish", t["ish"])) if not bor)
        _qoy(chat, "mvideo", a["id"], urinish=urinish + 1)
        return await _yoz(chat, f"Videoda {yoq} aniq ko'rinmadi. Yorug'roq joyda yana bir marta oling.\n\n{DUMALOQ}")
    izoh = "tekshirib bo'lmadi, o'zingiz ko'ring" if not t else (
        f"yuz {'ko`rinadi ✅' if t['yuz'] else 'ko`rinmadi ⚠️'}, ish {'ko`rinadi ✅' if t['ish'] else 'ko`rinmadi ⚠️'}").replace("`", "'")
    _yangila(a["id"], mijoz_video=file_id, tekshiruv=izoh)
    _qoy(chat, "baho", a["id"])
    await _yoz(chat, "✅ Video olindi.\n\nIshimizga necha baho berasiz?", [[(f"{n} ⭐", f"y:{a['id']}:{n}") for n in range(1, 6)]])


async def _yakun_sora(chat: str, id_: int):
    a = _akt(id_)
    _qoy(chat, "yakun", id_)
    await _yoz(chat, f"Oxirgi qadam.\n\nMen, {a['fio']}, \"{a['ish']}\" ishini to'liq qabul qilib oldim.\n\nTo'g'ri bo'lsa, tasdiqlang 👇",
               [[("✅ QABUL QILDIM", f"ok:{id_}")], [("⚠️ Kamchilik bor", f"k:{id_}")]])


# ---------------- TUGMALAR ----------------
async def _bosildi(c: dict):
    chat, data = str(c["from"]["id"]), c.get("data") or ""
    await _call("answerCallbackQuery", callback_query_id=c["id"])
    st = _holat(chat)
    if data in ("yangi", "tayyor", "bekor", "aktlar"):
        if not _ustami(chat):
            return
        if data == "yangi":
            f = c["from"]
            ism = " ".join(x for x in (f.get("first_name"), f.get("last_name")) if x)
            kod = secrets.token_urlsafe(9)
            db.q("INSERT INTO akt(kod, holat, usta_chat, usta_ism, yaratildi) VALUES(?,?,?,?,?)", (kod, "yozilmoqda", chat, ism, time.time()))
            _qoy(chat, "mijoz", db.q("SELECT id FROM akt WHERE kod=?", (kod,))[0]["id"])
            await _yoz(chat, SAVOLLAR["mijoz"][0], [[("✖️ Bekor qilish", "bekor")]])
        elif data == "aktlar":
            await _aktlar(chat)
        elif data == "bekor":
            await _usta_menyu(chat)
        elif st.get("qadam") == "rasm":
            if not db.q("SELECT 1 FROM akt_media WHERE akt=?", (st["akt"],)):
                return await _yoz(chat, "Avval kamida bitta rasm yuboring 📸")
            _qoy(chat, "uvideo", st["akt"])
            await _yoz(chat, "🎥 Endi dumaloq video oling: o'zingizni va ishni ko'rsatib, \"Ishni topshirdim\" deng.\n\n" + DUMALOQ)
        return
    if data == "ustalar" or data.startswith("ud:"):
        if _egasimi(chat):
            if data.startswith("ud:"):
                db.q("DELETE FROM akt_usta WHERE chat=?", (data[3:],))
                db.kv_set("akt_usta_kod", None)  # chiqarilgan usta eski havola bilan qaytib kirmasin
                await _yoz(chat, "Usta chiqarildi. Qo'shish havolasi ham yangilandi: /start")
            await _ustalar(chat)
        return
    q = data.split(":")
    a = _akt(q[1]) if len(q) > 1 and q[1].isdigit() else None
    if not a:
        return
    if q[0] == "a":
        if _egasimi(chat) or (a["usta_chat"] == chat and _ustami(chat)):
            await _toliq(chat, a)
        return
    if q[0] == "t":  # usta kamchilikni tuzatdi
        if chat == a["usta_chat"] and a["holat"] == "kamchilik":
            _yangila(a["id"], holat="kutilmoqda", belgi="[]")
            await _yoz(chat, "👍 Mijozga xabar berdik, qayta tekshirib qabul qiladi.")
            await _yoz(a["mijoz_chat"], "🔧 Usta kamchilikni tuzatganini aytdi. Qayta tekshirib ko'ring.")
            await _belgi_sora(a["mijoz_chat"], _akt(a["id"]))
        return
    # Qolgani faqat shu aktning mijoziga va hali qabul qilinmagan bo'lsa
    if chat != a["mijoz_chat"] or a["holat"] != "kutilmoqda":
        return
    qadam = st.get("qadam") if st.get("akt") == a["id"] else None
    if q[0] == "k":
        _qoy(chat, "kamchilik", a["id"])
        await _yoz(chat, "Nimasi yoqmadi? Yozib yuboring, ustaga darhol yetkazamiz.")
    elif q[0] == "b" and qadam == "belgi":
        a["belgi"] = json.dumps(sorted(set(json.loads(a["belgi"])) ^ {int(q[2])}))
        _yangila(a["id"], belgi=a["belgi"])
        await _call("editMessageReplyMarkup", chat_id=chat, message_id=c["message"]["message_id"], reply_markup=_tugma(_belgi_tugma(a)))
        if len(json.loads(a["belgi"])) == len(BELGILAR):
            _qoy(chat, "fio", a["id"])
            await _yoz(chat, "✍️ Ismingiz va familiyangizni to'liq yozing:")
    elif q[0] == "r" and qadam == "rozi":
        _yangila(a["id"], rozi=time.time())
        _qoy(chat, "mvideo", a["id"], urinish=0)
        await _yoz(chat, "🎥 Dumaloq video oling:\n1) avval yuzingizni ko'rsating\n2) keyin o'rnatilgan ishni ko'rsating\n"
                   f"3) \"Men, {a['fio']}, ishni qabul qildim\" deng\n\n{DUMALOQ}")
    elif q[0] == "y" and qadam == "baho" and q[2] in "12345":
        _yangila(a["id"], baho=int(q[2]))
        _qoy(chat, "fikr", a["id"])
        await _yoz(chat, "💬 Fikringizni yozing: ishimiz, ustalarimiz qanday bo'ldi?", [[("O'tkazib yuborish", f"fo:{a['id']}")]])
    elif q[0] == "fo" and qadam == "fikr":
        await _yakun_sora(chat, a["id"])
    elif q[0] == "ok" and qadam == "yakun":
        _yangila(a["id"], holat="qabul", qabul=time.time())
        _qoy(chat)
        a = _akt(a["id"])
        await _yoz(chat, matn(a) + f"\n\nRahmat! Bu xabar sizda hujjat bo'lib qoladi. Savol bo'lsa: {config.PHONE}")
        if a["usta_chat"] != str(config.TELEGRAM_CHAT_ID):
            await _yoz(a["usta_chat"], f"🎉 №{a['id']}: {a['mijoz']} ishni qabul qildi. Baho: {a['baho']}/5")
        await _toliq(str(config.TELEGRAM_CHAT_ID), a)


# ---------------- XABARLAR ----------------
async def _xabar(msg: dict):
    if (msg.get("chat") or {}).get("type") != "private":
        return
    chat, text = str(msg["chat"]["id"]), (msg.get("text") or "").strip()
    st = _holat(chat)
    qadam, a = st.get("qadam"), _akt(st["akt"]) if st.get("akt") else None
    if text.startswith("/"):
        cmd, _, arg = text.partition(" ")
        if cmd == "/start" and arg.startswith("q_"):
            return await _mijoz_ochdi(chat, arg[2:])
        if cmd == "/start" and arg.startswith("usta_") and secrets.compare_digest(arg[5:].encode(), _usta_kod().encode()):
            if not _ustami(chat):
                f = msg["from"]
                ism = " ".join(x for x in (f.get("first_name"), f.get("last_name")) if x)
                db.q("INSERT INTO akt_usta VALUES(?,?,?)", (chat, ism, time.time()))
                await _yoz(chat, "✅ Siz usta sifatida qo'shildingiz.")
                await _yoz(config.TELEGRAM_CHAT_ID, f"👷 Yangi usta qo'shildi: {ism}. Tanimasangiz /ustalar dan chiqaring.")
            return await _usta_menyu(chat)
        if _ustami(chat):
            if cmd == "/aktlar":
                return await _aktlar(chat)
            if cmd == "/ustalar" and _egasimi(chat):
                return await _ustalar(chat)
            return await _usta_menyu(chat)
        return await _yoz(chat, f"Ishni qabul qilish uchun usta yuborgan havolani bosing. Savol bo'lsa: {config.PHONE}")
    if not a:
        if _ustami(chat):
            return await _usta_menyu(chat)
        return await _yoz(chat, f"Ishni qabul qilish uchun usta yuborgan havolani bosing. Savol bo'lsa: {config.PHONE}")

    dumaloq = msg.get("video_note")
    if qadam in ("uvideo", "mvideo"):
        if not dumaloq:
            return await _yoz(chat, "Bu yerga faqat dumaloq video kerak.\n\n" + DUMALOQ)
        if msg.get("forward_origin") or msg.get("forward_date"):
            return await _yoz(chat, "Boshqa joydan uzatilgan video bo'lmaydi. Hozir shu yerda oling.\n\n" + DUMALOQ)

    # --- usta qadamlari ---
    if a["usta_chat"] == chat and a["holat"] == "yozilmoqda":
        if qadam in SAVOLLAR:
            if not text:
                return await _yoz(chat, SAVOLLAR[qadam][0])
            qiymat = _raqam(text) if qadam == "tel" else text[:300]
            if not qiymat:
                return await _yoz(chat, "Raqam to'liq emas. Masalan: 90 123 45 67")
            _yangila(a["id"], **{qadam: qiymat})
            keyingi = SAVOLLAR[qadam][1]
            _qoy(chat, keyingi, a["id"])
            if keyingi == "rasm":
                return await _yoz(chat, RASM_SAVOL, [[("✅ Tayyor", "tayyor")], [("✖️ Bekor qilish", "bekor")]])
            return await _yoz(chat, SAVOLLAR[keyingi][0], [[("✖️ Bekor qilish", "bekor")]])
        if qadam == "rasm":
            turi, fid = ("photo", msg["photo"][-1]["file_id"]) if msg.get("photo") else (
                "video", msg["video"]["file_id"]) if msg.get("video") else (None, None)
            if not fid:
                return await _yoz(chat, RASM_SAVOL, [[("✅ Tayyor", "tayyor")]])
            db.q("INSERT INTO akt_media(akt, turi, file_id) VALUES(?,?,?)", (a["id"], turi, fid))
            guruh = msg.get("media_group_id")
            if not guruh or db.first_time(f"akt_guruh:{guruh}"):  # albomga bitta javob
                await _yoz(chat, "Oldim 👍 Yana bo'lsa yuboring, bo'lmasa:", [[("✅ Tayyor", "tayyor")]])
            return
        if qadam == "uvideo":
            _yangila(a["id"], usta_video=dumaloq["file_id"])
            return await _topshirildi(chat, _akt(a["id"]))

    # --- mijoz qadamlari ---
    if a["holat"] != "kutilmoqda":
        _qoy(chat)
        return await _yoz(chat, f"Hozircha sizdan hech narsa kerak emas. Savol bo'lsa: {config.PHONE}")
    if qadam == "kontakt":
        k = msg.get("contact")
        if not k or str(k.get("user_id")) != chat:  # birovning kontakti o'tmaydi
            return await _yoz(chat, "Pastdagi \"📱 Raqamimni tasdiqlash\" tugmasini bosing 👇")
        if a["mijoz_chat"] and a["mijoz_chat"] != chat:
            _qoy(chat)
            return await _yoz(chat, f"Bu ish boshqa Telegram orqali ochilgan. Savol bo'lsa: {config.PHONE}")
        _yangila(a["id"], mijoz_chat=chat, mijoz_tel=_raqam(k["phone_number"]) or k["phone_number"])
        a = _akt(a["id"])
        await _yoz(chat, f"✅ Rahmat!\n\n🪟 Ish: {a['ish']}\n📍 {a['manzil']}\n👷 Topshirdi: {a['usta_ism']}, {_vaqt(a['topshirildi'])}",
                   reply_markup={"remove_keyboard": True})
        await _media_yubor(chat, a)
        return await _belgi_sora(chat, a)
    if a["mijoz_chat"] != chat:
        return
    if qadam == "kamchilik" and text:
        _yangila(a["id"], holat="kamchilik", kamchilik=" | ".join(x for x in (a["kamchilik"], text[:800]) if x))
        _qoy(chat)
        await _yoz(chat, "Tushundik, ustaga yetkazdik. Tuzatilgach sizga xabar keladi va qayta tekshirib qabul qilasiz.")
        x = f"⚠️ №{a['id']} {a['mijoz']} ({a['tel']}) kamchilik aytdi:\n{text[:800]}"
        await _yoz(a["usta_chat"], x + "\n\nTuzatgach pastdagini bosing.", [[("🔧 Tuzatdim", f"t:{a['id']}")]])
        if a["usta_chat"] != str(config.TELEGRAM_CHAT_ID):
            await _yoz(config.TELEGRAM_CHAT_ID, x)
    elif qadam == "fio" and text:
        if len(text.split()) < 2:
            return await _yoz(chat, "Ism va familiyani birga yozing. Masalan: Karimov Anvar")
        _yangila(a["id"], fio=text[:100])
        _qoy(chat, "rozi", a["id"])
        await _yoz(chat, "Imzo o'rniga qisqa video olasiz: yuzingiz va o'rnatilgan ish ko'rinadi.\n\nVideo, ism va raqamingiz ishni qabul "
                   "qilganingiz isboti sifatida MM DVEROK'da saqlanadi. Yuz va ish ko'rinishini dastur (sun'iy intellekt) tekshiradi. "
                   "Hech qayerga reklama uchun qo'yilmaydi.", [[("✅ Roziman", f"r:{a['id']}")]])
    elif qadam == "mvideo":
        await _mijoz_video(chat, a, dumaloq["file_id"], st.get("urinish", 0))
    elif qadam == "fikr" and text:
        _yangila(a["id"], fikr=text[:1000])
        await _yakun_sora(chat, a["id"])
    else:
        await _yoz(chat, "Yuqoridagi tugmalardan birini bosing 👆")


async def yangilik(u: dict):
    if u.get("callback_query"):
        await _bosildi(u["callback_query"])
    elif u.get("message"):
        await _xabar(u["message"])


async def forever(egasiga):
    if not config.TOPSHIR_BOT_TOKEN or config.TOPSHIR_BOT_TOKEN in (config.TELEGRAM_BOT_TOKEN, config.MIJOZ_BOT_TOKEN):
        return
    while True:  # bot nomisiz havola yasab bo'lmaydi, shuning uchun olinguncha kutamiz
        try:
            nom = ((await _call("getMe")).get("result") or {}).get("username")
            if nom:
                break
        except Exception as e:
            log.error("Topshirish boti ulanmadi: %s", type(e).__name__)
        await asyncio.sleep(30)
    db.kv_set("akt_bot", nom)
    try:
        await _call("setMyCommands", commands=[{"command": "start", "description": "Boshlash"}])
        await _call("setMyDescription", description="MM DVEROK: o'rnatilgan ishni topshirish va qabul qilish.\n\nPastdagi START ni bosing 👇")
        if db.first_time(f"topshir_bot:{nom}"):
            await egasiga(f"✅ Topshirish-qabul qilish boti ishga tushdi: https://t.me/{nom}\nKirib START ni bosing, ustalar havolasi o'sha yerda.")
    except Exception as e:
        log.warning("Topshirish boti sozlanmadi: %s", type(e).__name__)
    offset = db.kv_get("topshir_offset", 0)
    async with httpx.AsyncClient(timeout=70) as http:
        while True:
            try:
                data = (await http.get(f"https://api.telegram.org/bot{config.TOPSHIR_BOT_TOKEN}/getUpdates",
                                       params={"offset": offset, "timeout": 50})).json()
                if not data.get("ok"):
                    log.error("Topshirish boti xatosi: %s", data.get("description"))
                    await asyncio.sleep(30)
                    continue
                for u in data.get("result", []):
                    offset = u["update_id"] + 1
                    db.kv_set("topshir_offset", offset)
                    try:
                        await yangilik(u)
                    except Exception as e:
                        log.error("Topshirish xabari xatosi: %s", type(e).__name__)
            except Exception as e:
                log.error("Topshirish boti uzildi: %s", type(e).__name__)
                await asyncio.sleep(5)
