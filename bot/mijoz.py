"""Mijozlar uchun Telegram bot-katalog: bo'lim tugmasi -> ma'lumot, narx, video, raqam qoldirish.

Butunlay alohida bot (MIJOZ_BOT_TOKEN), egasi paneliga (YORDAMCHI) qo'shilmaydi.
"""
import asyncio
import base64
import json
import logging
import re
import time

import httpx

from . import config, db, eslatma, ig

log = logging.getLogger("mijoz")
REEL = "https://www.instagram.com/reel/"
ALBOM = 10  # Telegram bitta albomda ko'pi bilan 10 ta rasm/video qabul qiladi
db.q("CREATE TABLE IF NOT EXISTS mijoz_media (id INTEGER PRIMARY KEY AUTOINCREMENT, bolim TEXT, turi TEXT, "
     "file_id TEXT, izoh TEXT, ts REAL)")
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

# kalit: (tugma, matn, ichki bo'limlar, video, ota bo'lim). Narx o'zgarsa, faqat shu yerda o'zgaradi (kb.md bilan bir xil bo'lsin).
BOLIM = {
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
}
RAQAM = ("📞 Raqam qoldirish", "raqam")


def rasmlar(bolim: str) -> list[dict]:
    """Bo'limning rasm-videolari; ichki bo'limlari bo'lsa (Temir, Akfa), ularniki ham birga."""
    kalitlar = [bolim] + (BOLIM[bolim][2] if bolim in BOLIM else [])
    return [dict(r) for r in db.q(f"SELECT * FROM mijoz_media WHERE bolim IN ({','.join('?' * len(kalitlar))}) ORDER BY id",
                                  kalitlar)]


def sahifa(kalit: str) -> tuple[str, list]:
    """Bo'lim matni va tugmalari: [[(yozuv, callback yoki havola)]]."""
    if kalit not in BOLIM:
        bosh = [k for k, b in BOLIM.items() if b[4] == "bosh"]
        return SALOM, [[(BOLIM[k][0], k)] for k in bosh] + [[RAQAM]]
    _, matn, ichki, video, ota = BOLIM[kalit]
    tugma = [[(BOLIM[k][0], k)] for k in ichki]
    if video and not rasmlar(kalit):
        tugma.append([("🎬 Videosini ko'rish", REEL + video + "/")])
    if not ichki:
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
YORDAM = ("📸 KATALOGNI TO'LDIRISH (buni faqat siz ko'rasiz)\n\n"
          "Shu yerga rasm yoki video tashlang, birdaniga 10 tagacha bo'ladi. Men qaysi bo'limga qo'yishni so'rayman, "
          "bitta tugma bosasiz.\n\nTagiga izoh yozsangiz, mijoz ham ko'radi. Masalan: Cloud modeli, 1 800 000 so'm\n\n"
          "/rasmlar — qo'yilganlarni ko'rish va o'chirish")
_kutish: dict[str, asyncio.Task] = {}


def _egasimi(chat: str) -> bool:
    return bool(config.TELEGRAM_CHAT_ID) and chat == config.TELEGRAM_CHAT_ID


def _barglar() -> list[str]:
    """Rasm qo'yiladigan bo'limlar (ichki bo'limi yo'qlari)."""
    return [k for k, b in BOLIM.items() if not b[2] and k != "manzil"]


def _nomi(k: str) -> str:
    b = BOLIM[k]
    return b[0] if b[4] == "bosh" else f"{BOLIM[b[4]][0]}: {b[0]}"


def _media_ol(msg: dict) -> dict | None:
    izoh = (msg.get("caption") or "")[:900]
    if msg.get("photo"):
        return {"turi": "photo", "file_id": msg["photo"][-1]["file_id"], "izoh": izoh}
    if msg.get("video"):
        return {"turi": "video", "file_id": msg["video"]["file_id"], "izoh": izoh}
    return None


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
    elif amal == "roy" and arg in BOLIM:
        for m in rasmlar(arg):
            await _call("sendVideo" if m["turi"] == "video" else "sendPhoto", chat_id=chat, caption=m["izoh"] or "",
                        reply_markup=klaviatura([[("🗑 O'chirish", f"och:{m['id']}")]]), **{m["turi"]: m["file_id"]})
    elif amal == "och" and arg.isdigit():
        db.q("DELETE FROM mijoz_media WHERE id=?", (int(arg),))
        await _yoz(chat, "🗑 Katalogdan olindi.")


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


async def _raqam_oldi(chat: str, frm: dict, tel: str, savol: str, egasiga):
    bolim = BOLIM.get(db.kv_get(f"mijoz_bolim:{chat}") or "")
    nima = re.sub(r"^\W+", "", bolim[0]) if bolim else "mahsulot tanlamagan"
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
        if kalit.split(":")[0] in ("qoy", "roy", "och"):
            if _egasimi(chat):
                await _egasi_tugma(chat, kalit)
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
        # Start bosishdan oldin mijoz ko'radigan yozuv va profildagi qisqa izoh
        await _call("setMyDescription", description="MM DVEROK katalogi, Urganch 🚪🪟\n\nTemir eshik, MDF eshik, Akfa va Engelberg "
                    "oyna-romlar: rasmi, videosi va narxi. Xorazm bo'ylab yetkazib, o'rnatib beramiz.\n\nPastdagi START ni bosing 👇")
        await _call("setMyShortDescription", short_description=f"Eshik va oyna-romlar katalogi, narxlari. Urganch. {config.PHONE}")
        if me.get("username") and db.first_time(f"mijoz_bot:{me['username']}"):
            await egasiga(f"✅ Mijozlar boti ishga tushdi: https://t.me/{me['username']}")
    except Exception as e:
        log.warning("Mijozlar boti sozlanmadi: %s", type(e).__name__)
    if config.TELEGRAM_CHAT_ID:
        if db.first_time("katalog_yordam"):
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
