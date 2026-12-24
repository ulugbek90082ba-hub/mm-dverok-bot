"""Mijozlar uchun Telegram bot-katalog: bo'lim tugmasi -> ma'lumot, narx, video, raqam qoldirish.

Alohida bot (MIJOZ_BOT_TOKEN). Egasi panelidagi /katalog shu menyuni o'ziga ko'rsatadi.
"""
import asyncio
import logging
import re
import time

import httpx

from . import config, db, eslatma

log = logging.getLogger("mijoz")
REEL = "https://www.instagram.com/reel/"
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


def sahifa(kalit: str) -> tuple[str, list]:
    """Bo'lim matni va tugmalari: [[(yozuv, callback yoki havola)]]."""
    if kalit not in BOLIM:
        bosh = [k for k, b in BOLIM.items() if b[4] == "bosh"]
        return SALOM, [[(BOLIM[k][0], k)] for k in bosh] + [[RAQAM]]
    _, matn, ichki, video, ota = BOLIM[kalit]
    tugma = [[(BOLIM[k][0], k)] for k in ichki]
    if video:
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
        if kalit == "raqam":
            await _yoz(chat, "📞 Pastdagi tugmani bosing yoki raqamingizni yozib yuboring. Menejerimiz o'zi qo'ng'iroq qiladi.",
                       {"keyboard": [[{"text": "📞 Raqamimni yuborish", "request_contact": True}]],
                        "resize_keyboard": True, "one_time_keyboard": True})
            return
        if kalit in BOLIM and kalit != "manzil":
            db.kv_set(f"mijoz_bolim:{chat}", kalit)
        matn, tugma = sahifa(kalit)
        r = await _call("editMessageText", chat_id=chat, message_id=msg.get("message_id"), text=matn,
                        disable_web_page_preview=True, reply_markup=klaviatura(tugma))
        if not r.get("ok") and "not modified" not in str(r.get("description")):
            await _yoz(chat, matn, klaviatura(tugma))
        return
    frm, text = msg.get("from") or {}, (msg.get("text") or "").strip()
    tel = _raqam(("+" + (msg["contact"].get("phone_number") or "").lstrip("+")) if msg.get("contact") else text)
    if tel:
        await _raqam_oldi(chat, frm, tel, "" if msg.get("contact") else text, egasiga)
    elif not text or text.startswith("/"):
        await _bosh(chat)
    else:
        soat = f"mijoz_savol:{chat}:{int(time.time() // 3600)}"
        n = (db.kv_get(soat) or 0) + 1
        db.kv_set(soat, n)
        if n <= 5:  # bitta odam egasini xabarga ko'mib tashlamasin
            await egasiga(f"❓ Katalog botda savol\n👤 {_kim(frm)}\n{text[:500]}")
        await _yoz(chat, "Savolingizni menejerimizga yetkazdik. Raqamingizni yozib qoldiring, o'zi qo'ng'iroq qiladi.\n"
                         f"📞 {config.PHONE}")
        await _bosh(chat)


async def forever(egasiga):
    if not config.MIJOZ_BOT_TOKEN or config.MIJOZ_BOT_TOKEN == config.TELEGRAM_BOT_TOKEN:
        return
    try:
        me = (await _call("getMe")).get("result") or {}
        await _call("setMyCommands", commands=[{"command": "start", "description": "Bosh menyu"}])
        if me.get("username") and db.first_time(f"mijoz_bot:{me['username']}"):
            await egasiga(f"✅ Mijozlar boti ishga tushdi: https://t.me/{me['username']}")
    except Exception as e:
        log.warning("Mijozlar boti sozlanmadi: %s", type(e).__name__)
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
