"""Mijozlar uchun Telegram bot-katalog: bo'lim tugmasi -> ma'lumot, narx, video, raqam qoldirish.

Butunlay alohida bot (MIJOZ_BOT_TOKEN), egasi paneliga (YORDAMCHI) qo'shilmaydi.
"""
import asyncio
import base64
import json
import logging
import os
import re
import time

import httpx

from . import config, db, eslatma, ig

log = logging.getLogger("mijoz")
REEL = "https://www.instagram.com/reel/"
ALBOM = 10  # Telegram bitta albomda ko'pi bilan 10 ta rasm/video qabul qiladi
db.q("CREATE TABLE IF NOT EXISTS mijoz_media (id INTEGER PRIMARY KEY AUTOINCREMENT, bolim TEXT, turi TEXT, "
     "file_id TEXT, izoh TEXT, ts REAL)")
# Kim kirgani, nimani ko'rgani va yoqqan-yoqmagani (egasining o'zi hisobga olinmaydi)
db.q("CREATE TABLE IF NOT EXISTS mijoz_odam (chat TEXT PRIMARY KEY, ism TEXT, username TEXT, tel TEXT, birinchi REAL, oxirgi REAL)")
db.q("CREATE TABLE IF NOT EXISTS mijoz_korish (chat TEXT, bolim TEXT, ts REAL)")
db.q("CREATE TABLE IF NOT EXISTS mijoz_baho (chat TEXT, bolim TEXT, baho TEXT, izoh TEXT, ts REAL, PRIMARY KEY(chat, bolim))")
BAHO = {"zor": "😍", "yoqdi": "👍", "oyla": "🤔", "yoq": "👎"}
BAHO_NOMI = {"zor": "juda yoqdi", "yoqdi": "yoqdi", "oyla": "o'ylab ko'radi", "yoq": "yoqmadi"}
# Instagram'dagi videolar bot birinchi yonganda o'zi yuklab olinadi: (post, bo'lim, izoh)
INSTADAN = [
    ("18135173278810375", "temir12", "Temir eshik, 12 sm. 8 000 000 so'm, dostavka va ustanovka ichida"),
    ("18114922628118600", "temirb", "Temir eshik. 8 000 000 so'm, dostavka va ustanovka ichida"),
    ("18345491068278782", "mdf", "MDF eshiklar. 1 200 000 so'mdan, hammasi ichida"),
    ("17969913332981366", "akfa7", "Akfa oyna-rom. 1 kv.m 950 000 so'mdan"),
    ("18111834830222300", "akfa7", "Oyna-rom sifatini pul bilan tekshirish"),
    ("18139918645647928", "engel", "Engelberg oyna-rom, kalyonniy shisha bilan. Hazoraspdagi ishimiz"),
    ("18136642840816235", "akfa", "Akfa oyna-rom, premium seriya. Mijozimiz uyidagi ish"),
    ("17895094023619207", "akfa", "Akfa oyna-rom. Mijozimiz uyidagi ish"),
    ("18139478848572897", "mdf", "Oq MDF eshiklar, ampir uslubi. Xonqadagi ishimiz"),
]
SALOM = ("Assalomu alaykum! 👋 MM DVEROK'ga xush kelibsiz.\nEshik va oyna-romlar, Urganch. Xorazm bo'ylab o'rnatamiz.\n\n"
         "Sizga nima kerak? Pastdan tanlang 👇")

# Repodagi tayyor rasmlar (Akfa kompaniyasining rasmiy saytidan), bir marta yuklanadi
TAYYOR = [("surilma1.jpg", "surilma", "Surilma tizim namunasi. Rasm: Akfa"), ("surilma2.jpg", "surilma", "Surilma tizim namunasi. Rasm: Akfa"),
          ("surilma3.jpg", "surilma", "Surilma tizim namunasi. Rasm: Akfa"), ("rom1.jpg", "akfa65", "Rangli rom, namuna. Rasm: Akfa"),
          ("rom2.jpg", "akfa65", "Rangli rom, namuna. Rasm: Akfa")]
db.q("CREATE TABLE IF NOT EXISTS mijoz_model (id INTEGER PRIMARY KEY AUTOINCREMENT, bolim TEXT, nomi TEXT, narx TEXT, "
     "razmer TEXT, izoh TEXT, ts REAL)")
MODELLI = ("mdf", "temirb")  # modellar ro'yxati bo'ladigan bo'limlar
MODEL_BET = 10


class _Bolimlar(dict):
    """Doimiy bo'limlar + egasi qo'shgan modellar: "m12" kaliti bazadagi 12-model."""

    def _model(self, k):
        m = db.q("SELECT * FROM mijoz_model WHERE id=?", (int(k[1:]),)) if re.fullmatch(r"m\d+", str(k)) else None
        return dict(m[0]) if m else None

    def __contains__(self, k):
        return dict.__contains__(self, k) or self._model(k) is not None

    def get(self, k, default=None):
        return self[k] if k in self else default

    def __missing__(self, k):
        m = self._model(k)
        if not m:
            raise KeyError(k)
        mdf = m["bolim"] == "mdf"
        matn = f"🚪 {m['nomi'].upper()}\n\n💰 Narxi: {m['narx'] or 'raqamingizni qoldiring, menejerimiz aytadi'}"
        if mdf:
            matn += "\n✅ Ichida: korobka, nalichnik, ruchka, petlya, dostavka, ustanovka"
        if m["razmer"]:
            matn += f"\n📏 Eni: {m['razmer']} sm"
            if mdf:
                matn += "\n📐 Bo'yi: 200 sm. Devordagi joy eni eshikdan 8 sm katta, bo'yi 208–210 sm bo'lsin"
        if m["izoh"]:
            matn += f"\n\n{m['izoh']}"
        return (m["nomi"] + (f", {m['narx']}" if m["narx"] else ""))[:60], matn, [], "", m["bolim"]


# kalit: (tugma, matn, ichki bo'limlar, video, ota bo'lim). Narx o'zgarsa, faqat shu yerda o'zgaradi (kb.md bilan bir xil bo'lsin).
BOLIM = _Bolimlar({
    "temir": ("🚪 Temir eshik", "🚪 TEMIR ESHIKLAR\n\nHammasi zavod eshigi. Qaysi birini ko'rasiz?",
              ["temir12", "temirb"], "", "bosh"),
    "temir12": ("12 sm, 12 joydan qulflanadi", "🚪 TEMIR ESHIK, 12 sm\n\n💰 Narxi: 8 000 000 so'm\n"
                "🚚 Dostavka va ustanovka ichida\n\n• Qalinligi 12 sm, 2 qavat metall\n• 12 joydan qulflanadi\n"
                "• Ichi mineral vata va steklovata: sovuq va shovqin o'tkazmaydi\n• 5 yil rasmiy kafolat (talon bilan)",
                [], "DgiHP6aIxYD", "temir"),
    "temirb": ("Boshqa temir eshiklar", "🚪 BOSHQA TEMIR ESHIKLAR\n\n💰 Narxi: 2 500 000 so'mdan\n\n"
               "• Zavod eshiklari: Xitoy va Rossiya\n• Kafolat modeliga qarab 1, 3 yoki 5 yil\n\n"
               "Raqamingizni qoldiring, menejerimiz model va o'lchamga qarab aniq narxini aytadi.", [], "", "temir"),
    "mdf": ("🚪 MDF eshik", "🚪 MDF ICHKI ESHIKLAR\n\n💰 Narxi: donasi 1 200 000 so'mdan, modeliga qarab\n\n"
            "✅ Narx ichida hammasi bor:\nkorobka, nalichnik, ruchka, petlya, dostavka, ustanovka\n\n"
            "• 50 xil model, zavod eshiklari: Rossiya va Xitoy\n• Eni 40, 60, 70, 80, 90 sm\n• Uyingizga borib, bepul o'lchab beramiz",
            [], "DgxOOdCIkDP", "bosh"),
    "akfa": ("🪟 Akfa oyna-rom", "🪟 AKFA OYNA-ROM VA ESHIKLAR\n\nQaysi seriya kerak?", ["akfa7", "akfa65", "thermo"], "", "bosh"),
    "akfa7": ("Akfa 7000", "🪟 AKFA 7000 QUATRO\n\n💰 1 kv.m narxi:\n• Oq: 950 000 so'm\n• Bir tomoni rangli: 1 200 000 so'm\n"
              "• Ikki tomoni rangli: 1 400 000 so'm\n🚚 Dostavka va ustanovka ichida\n\n• 7 sm profil, 5 kamerali\n"
              "• Oyna-rom ham, plastik eshik ham ishlanadi\n• 5 yil kafolat\n🎁 Moskit setka sovg'a", [], "DgmhItkIeme", "akfa"),
    "akfa65": ("Akfa 6500", "🪟 AKFA 6500 PENTA\n\n💰 1 kv.m narxi:\n• Oq: 900 000 so'm\n• Bir tomoni rangli: 1 000 000 so'm\n"
               "• Ikki tomoni rangli: 1 200 000 so'm\n🚚 Dostavka va ustanovka ichida\n\n• 6,5 sm profil, 5 kamerali\n"
               "• Faqat oyna-rom uchun\n• 5 yil kafolat\n🎁 Moskit setka sovg'a", [], "", "akfa"),
    "thermo": ("Thermo 70 (alyuminiy)", "🪟 THERMO 70, ISSIQ ALYUMINIY\n\n• Katta eshiklar uchun: bo'yi 270 sm gacha ochiladi\n"
               "• Sovuqni 85% ushlab qoladi\n• Energiya tejovchi oyna\n\n💰 Narxi o'lchamga qarab hisoblanadi. Raqamingizni "
               "qoldiring, menejerimiz aytadi.", [], "", "akfa"),
    "engel": ("⭐ Engelberg (premium)", "⭐ ENGELBERG OYNA-ROM\n\n💰 Narxi: 1 kv.m 1 600 000 so'mdan, o'lchamga qarab\n\n"
              "• Premium profil\n• Kalyonniy, energiya tejovchi shisha\n• Dvoynoy mexanizm va ichki setka bilan\n"
              "• Chang, sovuq va shovqindan 85–90% himoya\n• Profilga 15 yil kafolat", [], "", "bosh"),
    "surilma": ("↔️ Surilma tizim", "↔️ SURILMA TIZIM (termo seriya)\n\n💰 Narxi: 3 400 000 so'mdan, o'lcham va loyihaga qarab\n\n"
                "Raqamingizni qoldiring, menejerimiz o'lchamga qarab aniq hisoblab beradi.", [], "", "bosh"),
    "manzil": ("📍 Manzil va telefon", f"📍 MM DVEROK, Urganch shahri\n🚚 O'rnatish Xorazm bo'ylab\n\n📞 {config.PHONE}\n"
               "Telegram: t.me/mmdverok_akfa\nInstagram: instagram.com/mm.dverok", [], "", "bosh"),
})
RAQAM = ("📞 Raqam qoldirish", "raqam")


def rasmlar(bolim: str) -> list[dict]:
    """Bo'limning rasm-videolari; ichki bo'limlari bo'lsa (Temir, Akfa), ularniki ham birga."""
    kalitlar = [bolim] + (BOLIM[bolim][2] if bolim in BOLIM else [])
    return [dict(r) for r in db.q(f"SELECT * FROM mijoz_media WHERE bolim IN ({','.join('?' * len(kalitlar))}) ORDER BY id",
                                  kalitlar)]


def modellar(bolim: str) -> list[dict]:
    return [dict(m) for m in db.q("SELECT * FROM mijoz_model WHERE bolim=? ORDER BY nomi", (bolim,))]


def model_tugmalari(bolim: str, bosh: int = 0) -> list:
    hammasi = modellar(bolim)
    tugma = [[("🚪 " + BOLIM[f"m{m['id']}"][0], f"m{m['id']}")] for m in hammasi[bosh:bosh + MODEL_BET]]
    if len(hammasi) > bosh + MODEL_BET:
        tugma.append([(f"➡️ Yana modellar ({len(hammasi) - bosh - MODEL_BET} ta)", f"mdl:{bolim}:{bosh + MODEL_BET}")])
    return tugma


def sahifa(kalit: str) -> tuple[str, list]:
    """Bo'lim matni va tugmalari: [[(yozuv, callback yoki havola)]]."""
    if kalit not in BOLIM:
        bosh = [k for k, b in BOLIM.items() if b[4] == "bosh"]
        return SALOM, [[(BOLIM[k][0], k)] for k in bosh] + [[RAQAM]]
    _, matn, ichki, video, ota = BOLIM[kalit]
    tugma = [[(BOLIM[k][0], k)] for k in ichki] + model_tugmalari(kalit)
    modelli = bool(modellar(kalit))
    if modelli:
        matn += "\n\n📋 Modelni tanlang, rasmi, narxi va razmeri chiqadi 👇"
    if video and not rasmlar(kalit):
        tugma.append([("🎬 Videosini ko'rish", REEL + video + "/")])
    if not ichki:
        if kalit != "manzil" and not modelli:
            matn += "\n\n❤️ Sizga yoqdimi? Pastdan bosing 👇"
            tugma.append([(emoji, f"baho:{b}:{kalit}") for b, emoji in BAHO.items()])
        tugma.append([RAQAM])
    tugma.append([("⬅️ Orqaga", ota)] + ([("🏠 Bosh menyu", "bosh")] if ota != "bosh" else []))
    return matn, tugma


def klaviatura(tugma: list) -> dict:
    return {"inline_keyboard": [[{"text": t, **({"url": d} if d.startswith("http") else {"callback_data": d})}
                                 for t, d in qator] for qator in tugma]}


async def _call(method: str, **payload) -> dict:
    async with httpx.AsyncClient(timeout=20) as http:
        return (await http.post(f"https://api.telegram.org/bot{config.MIJOZ_BOT_TOKEN}/{method}", json=payload)).json()


async def _yoz(chat: str, matn: str, markup: dict | None = None):
    r = await _call("sendMessage", chat_id=chat, text=matn, disable_web_page_preview=True,
                    **({"reply_markup": markup} if markup else {}))
    if not r.get("ok"):
        log.error("Mijozga yuborilmadi: %s", str(r)[:200])


async def _albom(chat: str, media: list[dict]):
    """1-10 ta rasm/video. Bittasi alohida, ko'pi albom bo'lib ketadi."""
    if len(media) == 1:
        m = media[0]
        res = await _call("sendVideo" if m["turi"] == "video" else "sendPhoto", chat_id=chat,
                          caption=m["izoh"] or "", **{m["turi"]: m["file_id"]})
    else:
        res = await _call("sendMediaGroup", chat_id=chat, media=[
            {"type": m["turi"], "media": m["file_id"], "caption": m["izoh"] or ""} for m in media])
    if not res.get("ok"):
        log.error("Rasmlar yuborilmadi: %s", str(res)[:200])


async def _bolim_korsat(chat: str, kalit: str, bosh: int = 0):
    """Rasm-videolari bor bo'lim: avval albom, tagida narx va tugmalar."""
    hammasi = rasmlar(kalit)
    await _albom(chat, hammasi[bosh:bosh + ALBOM])
    matn, tugma = sahifa(kalit)
    qoldi = len(hammasi) - bosh - ALBOM
    if qoldi > 0:
        tugma = [[(f"📸 Yana ko'rish ({qoldi} ta)", f"yana:{kalit}:{bosh + ALBOM}")]] + tugma
    await _yoz(chat, matn, klaviatura(tugma))


# ---------------- EGASI: rasm va video qo'shish ----------------
MODEL_NAMUNA = "Cloud\n1 800 000\n60 70 80 90"
YORDAM = ("📸 KATALOGNI TO'LDIRISH (buni faqat siz ko'rasiz)\n\n"
          "Shu yerga rasm yoki video tashlang, birdaniga 10 tagacha bo'ladi. Men qaysi bo'limga qo'yishni so'rayman, "
          "bitta tugma bosasiz.\n\nTagiga izoh yozsangiz, mijoz ham ko'radi. Masalan: Cloud modeli, 1 800 000 so'm\n\n"
          "🚪 MODEL QO'SHISH: eshik rasmlarini tashlang, tagiga nomi, narxi va razmerini yozing, MDF ni bosing:\n"
          f"{MODEL_NAMUNA}\n\n/modellar — modellar ro'yxati, tuzatish, qo'shish\n"
          "/rasmlar — qo'yilganlarni ko'rish va o'chirish\n"
          "/statistika — nechta odam kirdi, nimani ko'rdi, yoqdimi\n/mijozlar — kimlar kirgani")
_kutish: dict[str, asyncio.Task] = {}


def _egasimi(chat: str) -> bool:
    return bool(config.TELEGRAM_CHAT_ID) and chat == config.TELEGRAM_CHAT_ID


def _barglar() -> list[str]:
    """Rasm qo'yiladigan bo'limlar (ichki bo'limi yo'qlari)."""
    return [k for k, b in BOLIM.items() if not b[2] and k != "manzil"]


def _nomi(k: str) -> str:
    b = BOLIM[k]
    if k[1:].isdigit():
        return f"{BOLIM[b[4]][0]}: {b[0].split(',')[0]}"
    return b[0] if b[4] == "bosh" else f"{BOLIM[b[4]][0]}: {b[0]}"


def _media_ol(msg: dict) -> dict | None:
    izoh = (msg.get("caption") or "")[:900]
    if msg.get("photo"):
        return {"turi": "photo", "file_id": msg["photo"][-1]["file_id"], "izoh": izoh}
    if msg.get("video"):
        return {"turi": "video", "file_id": msg["video"]["file_id"], "izoh": izoh}
    return None


NARX_RE = re.compile(r"\d{1,3}(?:[ .,]\d{3}){1,3}|\d{6,}|\d+(?:[.,]\d+)?\s*(?:mln|млн|million)", re.I)


def model_oqi(text: str, mdf: bool = True) -> dict | None:
    """Egasi yozgan matndan model: birinchi qator nomi, keyin narxi, razmerlari va qo'shimcha gap."""
    text = re.sub(r"\bnarxi?\s*:?\s*|\brazmer\w*\s*:?\s*|\s*(?:so['ʻʼ’`]?m|сум|сўм|sum)(?:dan|дан)?\b", " ", (text or "").strip(), flags=re.I)
    m = NARX_RE.search(text)
    narx = ""
    if m:
        narx = m.group(0).strip()
        if re.search(r"[a-zа-я]", narx, re.I):
            narx = str(round(float(re.match(r"[\d.,]+", narx).group(0).replace(",", ".")) * 1_000_000))
        narx = f"{int(re.sub(r'[^0-9]', '', narx)):,}".replace(",", " ") + " so'm"
        text = text[:m.start()] + "\n" + text[m.end():]
    qator = [q.strip(" ,.;:-") for q in text.split("\n")]
    qator = [q for q in qator if q]
    if not qator:
        return None
    razmer, izoh = [], []
    nomi = qator[0]
    t = re.search(r"[\s,]+((?:\d{2,3}[\s,/]+)+\d{2,3})\s*(?:sm|см)?$", nomi)  # "Cloud 60 70 80" bitta qatorda
    if t:
        razmer, nomi = re.findall(r"\d{2,3}", t.group(1)), nomi[:t.start()].strip(" ,")
    for q in qator[1:]:
        if re.fullmatch(r"(?:\d{2,3}(?:\s*(?:sm|см))?[\s,/.+-]*(?:va\s+)?)+", q, re.I):
            razmer += re.findall(r"\d{2,3}", q)
        else:
            izoh.append(q)
    if not re.search(r"[^\W\d_]", nomi):
        return None
    return {"nomi": nomi[:40], "narx": narx, "razmer": ", ".join(dict.fromkeys(razmer)) or ("40, 60, 70, 80, 90" if mdf else ""),
            "izoh": "\n".join(izoh)[:600]}


def _model_saqla(bolim: str, m: dict) -> str:
    """Shu nomli model bo'lsa yangilaydi, bo'lmasa qo'shadi. Kalitini qaytaradi."""
    bor = next((x for x in modellar(bolim) if x["nomi"].lower() == m["nomi"].lower()), None)
    if bor:
        db.q("UPDATE mijoz_model SET narx=?, razmer=?, izoh=? WHERE id=?",
             (m["narx"] or bor["narx"], m["razmer"] or bor["razmer"], m["izoh"] or bor["izoh"], bor["id"]))
        return f"m{bor['id']}"
    db.q("INSERT INTO mijoz_model(bolim, nomi, narx, razmer, izoh, ts) VALUES(?,?,?,?,?,?)",
         (bolim, m["nomi"], m["narx"], m["razmer"], m["izoh"], time.time()))
    return f"m{db.q('SELECT MAX(id) AS i FROM mijoz_model')[0]['i']}"


def _kutganni_qoy(kalit: str, izohsiz: bool = False) -> int:
    """Egasi tashlab, joyini kutayotgan rasmlarni bo'lim yoki modelga qo'yadi."""
    kutgan = db.kv_get("katalog_kutilyapti") or []
    db.kv_set("katalog_kutilyapti", [])
    for m in kutgan:
        db.q("INSERT INTO mijoz_media(bolim, turi, file_id, izoh, ts) VALUES(?,?,?,?,?)",
             (kalit, m["turi"], m["file_id"], "" if izohsiz else m["izoh"], time.time()))
    return len(kutgan)


async def _model_tayyor(chat: str, kalit: str, soni: int):
    await _yoz(chat, f"✅ Saqlandi: {_nomi(kalit)}\n📸 Rasmlari: {len(rasmlar(kalit))} ta"
               + ("" if soni else "\n\nRasm qo'shish: rasmni tashlang va shu modelni tanlang.")
               + "\n\nMijoz shunday ko'radi:\n\n" + BOLIM[kalit][1],
               klaviatura([[("👀 Mijoz ko'zi bilan ko'rish", kalit)], [("✏️ Tuzatish", f"mtah:{kalit}"), ("🗑 O'chirish", f"moch:{kalit}")],
                           [("➕ Yana model qo'shish", f"myan:{BOLIM[kalit][4]}")]]))


async def _model_soraymiz(chat: str, bolim: str):
    """Rasm modelli bo'limga tushdi: qaysi model?"""
    izoh = next((m["izoh"] for m in db.kv_get("katalog_kutilyapti") or [] if m["izoh"]), "")
    m = model_oqi(izoh, bolim == "mdf") if izoh else None
    if m:  # rasm tagiga nomi va narxi yozilgan
        kalit = _model_saqla(bolim, m)
        await _model_tayyor(chat, kalit, _kutganni_qoy(kalit, izohsiz=True))
        return
    await _yoz(chat, "Qaysi model?", klaviatura(
        [[("➕ Yangi model", f"myan:{bolim}")]] + [[("🚪 " + x["nomi"], f"mqoy:m{x['id']}")] for x in modellar(bolim)[-60:]]
        + [[("Modelsiz, umumiy bo'limga", f"umum:{bolim}")], [("❌ Bekor qilish", "qoy:-")]]))


async def _qaysi_bolim(chat: str):
    await asyncio.sleep(2)  # albom rasmlari bittalab keladi, hammasini kutamiz
    n = len(db.kv_get("katalog_kutilyapti") or [])
    if n:
        await _yoz(chat, f"📥 {n} ta rasm/video keldi. Qaysi bo'limga qo'yay?",
                   klaviatura([[(_nomi(k), f"qoy:{k}")] for k in _barglar()] + [[("❌ Bekor qilish", "qoy:-")]]))


async def _egasi_tugma(chat: str, data: str):
    amal, _, arg = data.partition(":")
    if amal == "qoy":
        kutgan = db.kv_get("katalog_kutilyapti") or []
        if arg in MODELLI and kutgan:
            await _model_soraymiz(chat, arg)
            return
        db.kv_set("katalog_kutilyapti", [])
        if arg not in _barglar():
            await _yoz(chat, "❌ Bekor qilindi, hech narsa qo'yilmadi.")
        elif not kutgan:
            await _yoz(chat, "Bular allaqachon qo'yilgan. Yangi rasm tashlang.")
        else:
            for m in kutgan:
                db.q("INSERT INTO mijoz_media(bolim, turi, file_id, izoh, ts) VALUES(?,?,?,?,?)",
                     (arg, m["turi"], m["file_id"], m["izoh"], time.time()))
            await _yoz(chat, f"✅ {len(kutgan)} ta qo'yildi: {_nomi(arg)}\nBu bo'limda jami {len(rasmlar(arg))} ta. "
                             "Yana tashlayvering.", klaviatura([[("👀 Mijoz ko'zi bilan ko'rish", arg)]]))
    elif amal == "umum" and arg in MODELLI:
        await _yoz(chat, f"✅ {_kutganni_qoy(arg)} ta qo'yildi: {_nomi(arg)}")
    elif amal == "mqoy" and arg in BOLIM:
        await _model_tayyor(chat, arg, _kutganni_qoy(arg, izohsiz=True))
    elif amal in ("myan", "mtah") and arg in BOLIM:
        db.kv_set("katalog_model_kut", {"amal": amal, "kalit": arg, "ts": time.time()})
        await _yoz(chat, ("➕ Yangi model" if amal == "myan" else f"✏️ {_nomi(arg)}") + ". Shunday yozib yuboring:\n\n" + MODEL_NAMUNA
                   + "\n\n1-qator nomi, 2-qator narxi, 3-qator razmerlari. Qo'shimcha gap bo'lsa, tagidan yozasiz.")
    elif amal == "moch" and arg in BOLIM:
        await _yoz(chat, f"{_nomi(arg)} va uning {len(rasmlar(arg))} ta rasmi katalogdan o'chsinmi?",
                   klaviatura([[("🗑 Ha, o'chir", f"moch2:{arg}"), ("Yo'q, qolsin", arg)]]))
    elif amal == "moch2" and arg in BOLIM and arg[1:].isdigit():
        db.q("DELETE FROM mijoz_media WHERE bolim=?", (arg,))
        db.q("DELETE FROM mijoz_model WHERE id=?", (int(arg[1:]),))
        await _yoz(chat, "🗑 Model o'chirildi.")
    elif amal == "mroy" and arg in BOLIM:
        await _model_tayyor(chat, arg, 1)
    elif amal == "roy" and arg in BOLIM:
        for m in rasmlar(arg):
            await _call("sendVideo" if m["turi"] == "video" else "sendPhoto", chat_id=chat, caption=m["izoh"] or "",
                        reply_markup=klaviatura([[("🗑 O'chirish", f"och:{m['id']}")]]), **{m["turi"]: m["file_id"]})
    elif amal == "och" and arg.isdigit():
        db.q("DELETE FROM mijoz_media WHERE id=?", (int(arg),))
        await _yoz(chat, "🗑 Katalogdan olindi.")


async def _egasi_matn(chat: str, text: str) -> bool:
    """Egasi yangi model yoki tuzatish yozyaptimi? Saqlasa True."""
    kut = db.kv_get("katalog_model_kut")
    if not kut or time.time() - kut["ts"] > 1800 or text.startswith("/") or kut["kalit"] not in BOLIM:
        return False
    tuzatish = kut["amal"] == "mtah"
    bolim = BOLIM[kut["kalit"]][4] if tuzatish else kut["kalit"]
    m = model_oqi(text, bolim == "mdf")
    if not m:
        await _yoz(chat, "Nomini topolmadim. Shunday yozing:\n\n" + MODEL_NAMUNA)
        return True
    db.kv_set("katalog_model_kut", None)
    if tuzatish:
        kalit = kut["kalit"]
        db.q("UPDATE mijoz_model SET nomi=?, narx=?, razmer=?, izoh=? WHERE id=?",
             (m["nomi"], m["narx"], m["razmer"], m["izoh"], int(kalit[1:])))
    else:
        kalit = _model_saqla(bolim, m)
    await _model_tayyor(chat, kalit, _kutganni_qoy(kalit, izohsiz=True))
    return True


async def _egasi_modellar(chat: str):
    q = [[("➕ MDF model qo'shish", "myan:mdf")], [("➕ Temir eshik modeli qo'shish", "myan:temirb")]]
    q += [[(f"{_nomi(k)} · 📸{len(rasmlar(k))}", f"mroy:{k}")] for b in MODELLI for k in [f"m{m['id']}" for m in modellar(b)]]
    await _yoz(chat, "📋 MODELLAR\n\nTuzatish yoki o'chirish uchun modelni bosing." if len(q) > 2 else "📋 Hali model yo'q. Birinchisini qo'shamiz 👇",
               klaviatura(q[:90]))


async def _egasi_royxat(chat: str):
    await _yoz(chat, "📂 Qaysi bo'limni ko'ramiz? Har birining tagida 🗑 tugmasi bo'ladi.",
               klaviatura([[(f"{_nomi(k)} ({len(rasmlar(k))} ta)", f"roy:{k}")] for k in BOLIM if k != "manzil"]))


_insta_qulf = asyncio.Lock()


async def _joyla(turi: str, fayl: bytes, bolim: str, izoh: str) -> bool:
    """Faylni egasining chatiga yuklaydi (tagida 🗑 tugma) va katalog bo'limiga qo'yadi."""
    async with httpx.AsyncClient(timeout=180) as http:
        r = (await http.post(
            f"https://api.telegram.org/bot{config.MIJOZ_BOT_TOKEN}/{'sendVideo' if turi == 'video' else 'sendPhoto'}",
            data={"chat_id": config.TELEGRAM_CHAT_ID, "disable_notification": "true", "supports_streaming": "true",
                  "caption": f"✅ Katalogga qo'yildi: {_nomi(bolim)}\n{izoh}".strip()},
            files={turi: ("video.mp4", fayl, "video/mp4") if turi == "video" else ("rasm.jpg", fayl, "image/jpeg")})).json()
    xabar = r.get("result") or {}
    f = xabar.get(turi)
    if not f:
        log.error("Telegramga yuklanmadi: %s", str(r.get("description"))[:200])
        return False
    file_id = f[-1]["file_id"] if turi == "photo" else f["file_id"]
    db.q("INSERT INTO mijoz_media(bolim, turi, file_id, izoh, ts) VALUES(?,?,?,?,?)", (bolim, turi, file_id, izoh, time.time()))
    i = db.q("SELECT MAX(id) AS i FROM mijoz_media WHERE file_id=?", (file_id,))[0]["i"]
    await _call("editMessageReplyMarkup", chat_id=config.TELEGRAM_CHAT_ID, message_id=xabar.get("message_id"),
                reply_markup=klaviatura([[("🗑 Bu yerga mos emas, olib tashla", f"och:{i}")]]))
    return True


async def _video_joyla(post: str, bolim: str, izoh: str, fayl: bytes):
    if db.kv_get(f"katalog_insta:{post}"):
        return
    if len(fayl) > 49 * 1024 * 1024:  # Telegram bot chegarasi 50 MB
        db.kv_set(f"katalog_insta:{post}", "katta")
    elif await _joyla("video", fayl, bolim, izoh):
        db.kv_set(f"katalog_insta:{post}", True)


TANLASH = """Sen MM DVEROK (eshik va oyna-rom do'koni) mijozlar katalogi uchun rasm tanlaysan. Instagram postining sarlavhasi,
tahlili va raqamlangan kadrlari beriladi.
1) bolim: ko'rsatilgan ASOSIY mahsulot qaysi bo'limga tegishli. Bo'limlar:
%s
Engelberg, Akfa 6500, Thermo 70 yoki surilma deb faqat sarlavha/tahlilda yoki kadrda shu nom aniq bo'lsa ayt. Oddiy oq/rangli plastik
rom, seriyasi noma'lum: akfa7. 12 sm li deb aytilmagan temir eshik: temirb. Bir nechta mahsulot aralash, mahsulot ko'rinmaydigan yoki
ishonching yo'q bo'lsa: yoq.
2) rasmlar: katalogga yaraydigan 0-4 ta kadr raqami, eng chiroylisi birinchi. Faqat shu bo'limdagi mahsulot kadrda katta, tiniq va
to'liq ko'ringan bo'lsin. Odam yuzi asosiy o'rinda bo'lgan, xira, qorong'i, katta yozuv/subtitr to'sib qo'ygan, chala qurilish axlati
ko'ringan yoki bir-biriga juda o'xshash kadrlarni olma. Yaraydigani bo'lmasa, bo'sh qoldir."""


async def _tanla(row: dict, kadrlar: list[bytes]) -> dict:
    from . import brain
    content = []
    for n, k in enumerate(kadrlar):
        content += [{"type": "text", "text": f"Kadr {n}:"},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                 "data": base64.b64encode(k).decode()}}]
    content.append({"type": "text", "text": f"SARLAVHA: {row.get('caption') or '-'}\n\nTAHLIL:\n{(row.get('analysis') or '-')[:2500]}"})
    raw = await brain._call(
        [{"role": "user", "content": content}], TANLASH % "\n".join(f"- {k}: {_nomi(k)}" for k in _barglar()), "medium", 3000,
        schema={"type": "object", "additionalProperties": False, "required": ["bolim", "rasmlar"], "properties": {
            "bolim": {"type": "string", "enum": _barglar() + ["yoq"]},
            "rasmlar": {"type": "array", "items": {"type": "integer"}}}})
    return json.loads(raw)


async def instadan_ol():
    """Katalogni Instagram'dan to'ldiradi: video va undan olingan eng yaxshi kadrlar. Har post bir marta ishlanadi."""
    from . import media
    async with _insta_qulf:
        aniq = {post: (bolim, izoh) for post, bolim, izoh in INSTADAN}
        qatorlar = {r["media_id"]: r for r in db.recent_media(200)}
        yangi = 0
        for nom, bolim, izoh in TAYYOR:
            if db.kv_get(f"katalog_tayyor:{nom}"):
                continue
            try:
                with open(os.path.join(os.path.dirname(__file__), "rasm", nom), "rb") as f:
                    if await _joyla("photo", f.read(), bolim, izoh):
                        db.kv_set(f"katalog_tayyor:{nom}", True)
                        yangi += 1
            except Exception as e:
                log.error("Tayyor rasm qo'yilmadi %s: %s", nom, type(e).__name__)
        for post in list(aniq) + [i for i in qatorlar if i not in aniq]:
            urinish = db.kv_get(f"katalog_urinish:{post}") or 0
            if db.kv_get(f"katalog_rasm:{post}") or urinish >= 3:
                continue
            db.kv_set(f"katalog_urinish:{post}", urinish + 1)
            try:
                m = await ig.get_media(post)
                fayl = await ig.download(m.get("media_url") or m["thumbnail_url"])
                video = m.get("media_type") == "VIDEO"
                bolim, izoh = aniq.get(post, ("", ""))
                if bolim and video:
                    await _video_joyla(post, bolim, izoh, fayl)
                kadrlar = await asyncio.to_thread(media._kadrlar, fayl, 14, 1080)
                t = await _tanla(qatorlar.get(post) or m, kadrlar)
                if not bolim and t["bolim"] in _barglar():
                    bolim = t["bolim"]
                    if video:
                        await _video_joyla(post, bolim, "", fayl)
                if bolim and t["bolim"] != "yoq":
                    for n in list(dict.fromkeys(t["rasmlar"]))[:4]:
                        if 0 <= n < len(kadrlar):
                            yangi += await _joyla("photo", kadrlar[n], bolim, "")
                            await asyncio.sleep(1)
                db.kv_set(f"katalog_rasm:{post}", True)
            except Exception as e:
                log.error("Katalogga olinmadi %s: %s", post, type(e).__name__)
        if yangi:
            await _yoz(config.TELEGRAM_CHAT_ID, "📸 KATALOG TO'LDIRILDI\n\n" + "\n".join(
                f"{'✅' if rasmlar(k) else '❗'} {_nomi(k)}: {len(rasmlar(k)) or 'bo`sh'}" for k in _barglar())
                + "\n\nMos kelmagan rasm tagidagi 🗑 ni bosing. Bo'sh bo'limga rasmni shu yerga tashlang.")


async def _bosh(chat: str):
    matn, tugma = sahifa("bosh")
    await _yoz(chat, matn, klaviatura(tugma))


def _raqam(text: str) -> str:
    m = re.search(r"\+?\d[\d\s()\-]{7,16}\d", text or "")
    d = re.sub(r"\D", "", m.group(0)) if m else ""
    if len(d) == 9:
        d = "998" + d
    return "+" + d if len(d) == 12 and d.startswith("998") else ""


def _kim(f: dict) -> str:
    return f.get("username") or " ".join(x for x in (f.get("first_name"), f.get("last_name")) if x) or str(f.get("id") or "")


def _tola(o: dict) -> str:
    return o["ism"] + (f" (@{o['username']})" if o["username"] else "")


async def _tanish(chat: str, frm: dict, egasiga):
    """Mijozni ro'yxatga oladi, birinchi marta kirgan bo'lsa egasiga aytadi."""
    if _egasimi(chat):
        return
    ism = " ".join(x for x in (frm.get("first_name"), frm.get("last_name")) if x)[:80] or "Ismsiz"
    yangi = not db.q("SELECT 1 FROM mijoz_odam WHERE chat=?", (chat,))
    hozir = time.time()
    db.q("INSERT INTO mijoz_odam(chat, ism, username, tel, birinchi, oxirgi) VALUES(?,?,?,'',?,?) "
         "ON CONFLICT(chat) DO UPDATE SET ism=excluded.ism, username=excluded.username, oxirgi=excluded.oxirgi",
         (chat, ism, frm.get("username") or "", hozir, hozir))
    if yangi:
        jami = db.q("SELECT COUNT(*) AS n FROM mijoz_odam")[0]["n"]
        await egasiga(f"👤 Katalogga yangi mijoz kirdi: {ism}" + (f" (@{frm['username']})" if frm.get("username") else "")
                      + f"\nJami: {jami} kishi")


async def _baho(chat: str, frm: dict, baho: str, bolim: str, egasiga):
    """Mijoz 😍 👍 🤔 👎 bosdi: saqlaymiz, egasiga aytamiz, izoh so'raymiz."""
    if baho not in BAHO or bolim not in BOLIM:
        return
    if _egasimi(chat):
        await _yoz(chat, "Siz egasisiz, bahoyingiz hisobga olinmaydi. Mijozda shu tugmalar ishlaydi 👌")
        return
    eski = db.q("SELECT baho FROM mijoz_baho WHERE chat=? AND bolim=?", (chat, bolim))
    db.q("INSERT INTO mijoz_baho(chat, bolim, baho, izoh, ts) VALUES(?,?,?,'',?) "
         "ON CONFLICT(chat, bolim) DO UPDATE SET baho=excluded.baho, ts=excluded.ts", (chat, bolim, baho, time.time()))
    if eski and eski[0]["baho"] == baho:
        return
    db.kv_set(f"mijoz_izoh:{chat}", {"bolim": bolim, "ts": time.time()})
    await egasiga(f"{BAHO[baho]} Katalogda baho: {BAHO_NOMI[baho]}\n👤 {_kim(frm)}\n🛒 {_nomi(bolim)}")
    await _yoz(chat, {"zor": "😍 Rahmat! Raqamingizni qoldiring, menejerimiz qo'ng'iroq qilib, bepul o'lchab beradi.",
                      "yoqdi": "👍 Rahmat! Yana nimani bilmoqchisiz? Shu yerga yozing yoki raqamingizni qoldiring.",
                      "oyla": "🤔 Bemalol o'ylab ko'ring. Qaysi joyi o'ylantiryapti: narximi, rangimi, o'lchamimi? Shu yerga yozing.",
                      "yoq": "🙏 Rostini aytganingiz uchun rahmat. Nimasi yoqmadi? Shu yerga yozing, mosini topib beramiz."}[baho],
               klaviatura([[RAQAM], [("🏠 Bosh menyu", "bosh")]]))


def _kun_boshi(ts: float) -> float:
    return (ts + 5 * 3600) // 86400 * 86400 - 5 * 3600  # Toshkent vaqti bilan


def statistika() -> str:
    hozir = time.time()
    son = lambda sql, *a: db.q(sql, a)[0]["n"]
    kirgan = lambda ts: son("SELECT COUNT(*) AS n FROM mijoz_odam WHERE oxirgi>=?", ts)
    yangi = lambda ts: son("SELECT COUNT(*) AS n FROM mijoz_odam WHERE birinchi>=?", ts)
    bugun, hafta = _kun_boshi(hozir), hozir - 7 * 86400
    q = [f"📊 KATALOG STATISTIKASI\n\n👥 Jami mijozlar: {yangi(0)} kishi",
         f"• Bugun kirgan: {kirgan(bugun)}, shundan yangi: {yangi(bugun)}",
         f"• 7 kunda kirgan: {kirgan(hafta)}, shundan yangi: {yangi(hafta)}",
         "📞 Raqam qoldirgan: " + str(son("SELECT COUNT(*) AS n FROM mijoz_odam WHERE tel<>''")), "\n👀 Nimani ko'rishyapti (odam):"]
    korish = db.q("SELECT bolim, COUNT(DISTINCT chat) AS n FROM mijoz_korish GROUP BY bolim ORDER BY n DESC")
    q += [f"• {_nomi(r['bolim'])}: {r['n']}" for r in korish if r["bolim"] in BOLIM] or ["• hali yo'q"]
    q.append("\n❤️ Yoqdimi:")
    baho: dict = {}
    for r in db.q("SELECT bolim, baho, COUNT(*) AS n FROM mijoz_baho GROUP BY bolim, baho"):
        baho.setdefault(r["bolim"], {})[r["baho"]] = r["n"]
    q += [f"• {_nomi(b)}: " + "  ".join(f"{BAHO[k]} {v[k]}" for k in BAHO if k in v) for b, v in baho.items() if b in BOLIM] or ["• hali baho yo'q"]
    izohlar = db.q("SELECT b.*, o.ism, o.username FROM mijoz_baho b LEFT JOIN mijoz_odam o ON o.chat=b.chat "
                   "WHERE b.izoh<>'' ORDER BY b.ts DESC LIMIT 5")
    if izohlar:
        q.append("\n💬 Oxirgi izohlar:")
        q += [f"• {BAHO[r['baho']]} {r['ism'] or 'Mijoz'}: {r['izoh'][:150]}" for r in izohlar]
    return "\n".join(q) + "\n\nKimligini ko'rish: /mijozlar"


def mijozlar_royxati(soni: int = 20) -> str:
    out = []
    for o in map(dict, db.q("SELECT * FROM mijoz_odam ORDER BY oxirgi DESC LIMIT ?", (soni,))):
        korgan = [r["bolim"] for r in db.q("SELECT bolim, MAX(ts) AS t FROM mijoz_korish WHERE chat=? GROUP BY bolim "
                                          "ORDER BY t DESC LIMIT 4", (o["chat"],))]
        baho = {r["bolim"]: BAHO[r["baho"]] for r in db.q("SELECT bolim, baho FROM mijoz_baho WHERE chat=?", (o["chat"],))}
        vaqt = time.strftime("%d.%m %H:%M", time.gmtime(o["oxirgi"] + 5 * 3600))
        out.append(f"👤 {_tola(o)}, {vaqt}" + (f"\n📞 {o['tel']}" if o["tel"] else "")
                   + ("\n👀 " + ", ".join(re.sub(r"^\W+", "", BOLIM[b][0]) + (f" {baho[b]}" if b in baho else "")
                                         for b in korgan if b in BOLIM) if korgan else ""))
    return f"👥 OXIRGI {len(out)} TA MIJOZ\n\n" + "\n\n".join(out) if out else "👥 Hali mijoz kirmagan."


async def _raqam_oldi(chat: str, frm: dict, tel: str, savol: str, egasiga):
    bolim = BOLIM.get(db.kv_get(f"mijoz_bolim:{chat}") or "")
    nima = re.sub(r"^\W+", "", bolim[0]) if bolim else "mahsulot tanlamagan"
    db.q("UPDATE mijoz_odam SET tel=? WHERE chat=?", (tel, chat))
    if db.first_time(f"mijoz_raqam:{tel}:{nima}"):
        eslatma.raqam_qosh(tel, _kim(frm), "Telegram bot", nima)
        db.log_lead(channel="Telegram bot", username=_kim(frm), media_id=None, question=f"{nima}. {savol}".strip(),
                    reply="", temperature="issiq", phone=tel, note=nima)
        await egasiga(f"🔥 KATALOG BOTDAN MIJOZ!\n👤 {_kim(frm)}\n📞 {tel} — qo'ng'iroq qiling!\n🛒 {nima}"
                      + (f"\n❓ {savol[:500]}" if savol else ""))
    await _yoz(chat, "✅ Rahmat! Raqamingizni oldik, menejerimiz tez orada qo'ng'iroq qiladi.\n"
                     f"Tezroq kerak bo'lsa: {config.PHONE}", {"remove_keyboard": True})
    await _bosh(chat)


async def yangilik(u: dict, egasiga):
    """Bitta Telegram yangiligi: tugma, kontakt yoki matn."""
    cb = u.get("callback_query")
    msg = u.get("message") or (cb or {}).get("message") or {}
    if msg.get("chat", {}).get("type") != "private":
        return
    chat = str(msg["chat"]["id"])
    if cb:
        await _call("answerCallbackQuery", callback_query_id=cb["id"])
        kalit = cb.get("data") or "bosh"
        await _tanish(chat, cb.get("from") or {}, egasiga)
        if kalit.startswith("baho:"):
            await _baho(chat, cb.get("from") or {}, *kalit.split(":")[1:3], egasiga)
            return
        if kalit.split(":")[0] in ("qoy", "roy", "och", "umum", "mqoy", "myan", "mtah", "moch", "moch2", "mroy"):
            if _egasimi(chat):
                await _egasi_tugma(chat, kalit)
            return
        if kalit.startswith("mdl:"):
            _, bolim, bosh = kalit.split(":")
            if bolim in MODELLI and bosh.isdigit():
                await _yoz(chat, f"📋 {_nomi(bolim)}: boshqa modellar 👇", klaviatura(
                    model_tugmalari(bolim, int(bosh)) + [[RAQAM], [("⬅️ Orqaga", bolim), ("🏠 Bosh menyu", "bosh")]]))
            return
        if kalit.startswith("yana:"):
            _, bolim, bosh = kalit.split(":")
            if bolim in BOLIM and bosh.isdigit() and rasmlar(bolim)[int(bosh):]:
                await _bolim_korsat(chat, bolim, int(bosh))
            return
        if kalit == "raqam":
            await _yoz(chat, "📞 Pastdagi tugmani bosing yoki raqamingizni yozib yuboring. Menejerimiz o'zi qo'ng'iroq qiladi.",
                       {"keyboard": [[{"text": "📞 Raqamimni yuborish", "request_contact": True}]],
                        "resize_keyboard": True, "one_time_keyboard": True})
            return
        if kalit in BOLIM and kalit != "manzil":
            db.kv_set(f"mijoz_bolim:{chat}", kalit)
            if not _egasimi(chat):
                db.q("INSERT INTO mijoz_korish(chat, bolim, ts) VALUES(?,?,?)", (chat, kalit, time.time()))
        if rasmlar(kalit):
            await _bolim_korsat(chat, kalit)
            return
        matn, tugma = sahifa(kalit)
        r = await _call("editMessageText", chat_id=chat, message_id=msg.get("message_id"), text=matn,
                        disable_web_page_preview=True, reply_markup=klaviatura(tugma))
        if not r.get("ok") and "not modified" not in str(r.get("description")):
            await _yoz(chat, matn, klaviatura(tugma))
        return
    frm, text = msg.get("from") or {}, (msg.get("text") or "").strip()
    await _tanish(chat, frm, egasiga)
    if _egasimi(chat):
        m = _media_ol(msg)
        if m:
            db.kv_set("katalog_kutilyapti", (db.kv_get("katalog_kutilyapti") or []) + [m])
            if chat in _kutish:
                _kutish[chat].cancel()
            _kutish[chat] = asyncio.create_task(_qaysi_bolim(chat))
            return
        if (msg.get("document") or {}).get("mime_type", "").startswith(("image/", "video/")):
            await _yoz(chat, "Buni fayl qilib emas, oddiy rasm yoki video qilib yuboring, shunda mijozga chiroyli chiqadi.")
            return
        if text and not msg.get("contact") and await _egasi_matn(chat, text):
            return
        if text.startswith("/modellar"):
            await _egasi_modellar(chat)
            return
        if text.startswith("/statistika"):
            await _yoz(chat, statistika()[:4000])
            return
        if text.startswith("/mijozlar"):
            await _yoz(chat, mijozlar_royxati()[:4000])
            return
        if text.startswith("/rasmlar"):
            await _egasi_royxat(chat)
            return
        if text.startswith("/"):
            await _yoz(chat, YORDAM)
    tel = _raqam(("+" + (msg["contact"].get("phone_number") or "").lstrip("+")) if msg.get("contact") else text)
    if tel:
        await _raqam_oldi(chat, frm, tel, "" if msg.get("contact") else text, egasiga)
    elif not text or text.startswith("/"):
        await _bosh(chat)
    else:
        kut = db.kv_get(f"mijoz_izoh:{chat}")
        if kut and time.time() - kut["ts"] < 900:  # bahodan keyin yozgani izoh bo'lib ham saqlanadi
            db.q("UPDATE mijoz_baho SET izoh=? WHERE chat=? AND bolim=?", (text[:500], chat, kut["bolim"]))
            db.kv_set(f"mijoz_izoh:{chat}", None)
        t = asyncio.create_task(_savol(chat, frm, text, egasiga))  # javob 10 soniyacha yoziladi, boshqalar kutmasin
        _savollar.add(t)
        t.add_done_callback(_savollar.discard)


_savollar: set = set()
SAVOL_KUNIGA = 20  # bitta odamga bir kunda bot o'zi javob beradigan savollar


async def _savol(chat: str, frm: dict, text: str, egasiga):
    """Mijozning savoliga bot o'zi javob beradi, egasiga xabar boradi. Bo'lmasa, menejerga yo'naltiradi."""
    from . import brain
    kun = f"mijoz_savol:{chat}:{int(time.time() // 86400)}"
    n = (db.kv_get(kun) or 0) + 1
    db.kv_set(kun, n)
    javob, izoh, thread = "", "", f"tg:{chat}"
    if n <= SAVOL_KUNIGA and not db.kv_get("paused"):
        kalit = db.kv_get(f"mijoz_bolim:{chat}") or ""
        extra = ("Bu Instagram emas, Telegram'dagi MIJOZLAR KATALOG BOTI. Reklama va video haqida gapirma. Qisqa javob ber.\n"
                 + (f"MIJOZ HOZIR SHU BO'LIMNI KO'RYAPTI (narxni aynan shundan ayt):\n{sahifa(kalit)[0]}" if kalit in BOLIM
                    else "Mijoz hali bo'lim tanlamagan."))
        bor = [BOLIM[f"m{m['id']}"][0] + (f" (eni {m['razmer']} sm)" if m["razmer"] else "") for b in MODELLI for m in modellar(b)]
        if bor:
            extra += "\nKATALOGDAGI MODELLAR (nomi, narxi):\n" + "\n".join(bor[:80])
        try:
            await _call("sendChatAction", chat_id=chat, action="typing")
            res = await brain.make_reply("dm", _kim(frm), text[:1500], None, db.get_history(thread), extra)
            javob, izoh = res["reply"].strip(), res["owner_note"]
            db.add_history(thread, "user", text[:1500])
            if javob:
                db.add_history(thread, "assistant", javob)
        except Exception as e:
            log.error("Katalog savoliga javob chiqmadi: %s", type(e).__name__)
    if n <= SAVOL_KUNIGA:
        await egasiga(f"❓ Katalog botda savol\n👤 {_kim(frm)}\n{text[:500]}\n"
                      + (f"💬 Bot javobi: {javob}\n📝 {izoh}" if javob else "⚠️ Bot javob bermadi, menejerga yo'naltirdi."))
    await _yoz(chat, javob or "Savolingizni menejerimizga yetkazdik. Raqamingizni yozib qoldiring, o'zi qo'ng'iroq qiladi.\n"
                              f"📞 {config.PHONE}", klaviatura([[RAQAM], [("🏠 Bosh menyu", "bosh")]]))


async def forever(egasiga):
    if not config.MIJOZ_BOT_TOKEN or config.MIJOZ_BOT_TOKEN == config.TELEGRAM_BOT_TOKEN:
        return
    try:
        me = (await _call("getMe")).get("result") or {}
        await _call("setMyCommands", commands=[{"command": "start", "description": "Bosh menyu"}])
        if config.TELEGRAM_CHAT_ID:  # bu buyruqlar faqat egasining menyusida ko'rinadi
            await _call("setMyCommands", scope={"type": "chat", "chat_id": config.TELEGRAM_CHAT_ID}, commands=[
                {"command": c, "description": d} for c, d in (
                    ("start", "Bosh menyu"), ("statistika", "Nechta odam kirdi, nima yoqdi"),
                    ("mijozlar", "Kimlar kirdi"), ("modellar", "Modellar: qo'shish, tuzatish"),
                    ("rasmlar", "Rasm va videolarni ko'rish, o'chirish"))])
        # Start bosishdan oldin mijoz ko'radigan yozuv va profildagi qisqa izoh
        await _call("setMyDescription", description="MM DVEROK katalogi, Urganch 🚪🪟\n\nTemir eshik, MDF eshik, Akfa va Engelberg "
                    "oyna-romlar: rasmi, videosi va narxi. Xorazm bo'ylab yetkazib, o'rnatib beramiz.\n\nPastdagi START ni bosing 👇")
        await _call("setMyShortDescription", short_description=f"Eshik va oyna-romlar katalogi, narxlari. Urganch. {config.PHONE}")
        if me.get("username") and db.first_time(f"mijoz_bot:{me['username']}"):
            await egasiga(f"✅ Mijozlar boti ishga tushdi: https://t.me/{me['username']}")
    except Exception as e:
        log.warning("Mijozlar boti sozlanmadi: %s", type(e).__name__)
    if config.TELEGRAM_CHAT_ID:
        if db.first_time("katalog_yordam2"):
            await _yoz(config.TELEGRAM_CHAT_ID, YORDAM)
        yuklash = asyncio.create_task(instadan_ol())  # noqa: F841 (havola saqlansin, vazifa yo'qolmasin)
    offset = db.kv_get("mijoz_offset", 0)
    async with httpx.AsyncClient(timeout=70) as http:
        while True:
            try:
                data = (await http.get(f"https://api.telegram.org/bot{config.MIJOZ_BOT_TOKEN}/getUpdates",
                                       params={"offset": offset, "timeout": 50})).json()
                if not data.get("ok"):
                    log.error("Mijozlar boti xatosi: %s (MIJOZ_BOT_TOKEN to'g'rimi?)", data.get("description"))
                    await asyncio.sleep(30)
                    continue
                for u in data.get("result", []):
                    offset = u["update_id"] + 1
                    db.kv_set("mijoz_offset", offset)
                    try:
                        await yangilik(u, egasiga)
                    except Exception as e:
                        log.error("Mijoz xabari xatosi: %s", type(e).__name__)
            except Exception as e:
                log.error("Mijozlar boti uzildi: %s", type(e).__name__)  # xato matnida token bo'lishi mumkin
                await asyncio.sleep(5)
