"""Direct va komment nazorati: ulanish yopilib qolsa egasini ogohlantiradi, javobsiz qolgan lidlarni topadi."""
import asyncio
import json
import logging
import re
import time
from datetime import datetime, timedelta, timezone

from . import brain, config, db, ig, media, reklama, telegram

log = logging.getLogger("nazorat")
TZ = timezone(timedelta(hours=5))
HAR = 600                  # 10 daqiqa
KUTISH = 300               # yangi xabarga avval webhook orqali javob berilsin
OYNA = 23.5 * 3600         # Instagram 24 soatdan keyin yozishga ruxsat bermaydi
ROYXAT = 7 * 86400         # eskiroqlari: 7 kungacha, egasiga ro'yxat
TAKROR = 3 * 3600          # muammo davom etsa, qayta eslatish
# Egasi (2026-12-24 23:45, Toshkent): bot faqat shu vaqtdan keyingi yangi lidlarga yozsin, eskilariga yozmasin.
YANGI_DAN = 1798137900
SINOVCHI = {"yurist_ush", "ulugbek_busines"}  # egasining sinov akkauntlari

YOPIQ = ("🚨 Instagram Direct botga YOPIQ! Lidlarga javob yozilmayapti.\n\n"
         "Instagram → ☰ → Сообщения и ответы на истории → Папка \"Запросы на переписку\" → "
         "\"Разрешить доступ к сообщениям\" ni yoqing.\n"
         "Yoqilgach, oxirgi 24 soatdagi javobsiz lidlarga bot o'zi yozadi.")


def _bizniki(m: dict) -> bool:
    f = m.get("from") or {}
    ids = {str(x) for x in (db.kv_get("own_id"), ig.ig_id(), ig.DEFAULT_IG_ID, db.kv_get("fb_page_id")) if x}
    return str(f.get("id")) in ids or (bool(f.get("username")) and f["username"] == db.kv_get("own_username"))


def _edge(x) -> list:
    return (x.get("data") or []) if isinstance(x, dict) else (x or [])


def _webhook_shakli(m: dict) -> dict:
    """API xabarini webhook xabari ko'rinishiga keltiradi (answer_dm shuni kutadi)."""
    att = [{"type": "share", "payload": {"url": s.get("link") or ""}} for s in _edge(m.get("shares"))]
    att += [{"type": "fayl", "payload": {}} for _ in _edge(m.get("attachments"))] if not att else []
    return {"mid": m["id"], "text": m.get("message") or "", "attachments": att}


_SOZ = (r"(va|ва|v?a*s+alom\w*|salom\w*|v?a+l[ae]y?kum|v?aalaykum|[ао]?с+алом\w*|салом\w*|ва?а+л[ае]й?кум|ал[ае]й?кум"
        r"|здравствуйте|привет|добрый|день|вечер|утро|доброе)")
SALOM = re.compile(rf"^[\W_]*{_SOZ}([\W_]+{_SOZ})*[\W_]*$", re.I)


def _faqat_salom(m: dict) -> bool:
    return (bool(SALOM.match(m.get("message") or "")) and not db.was_sent_by_bot(m["id"])
            and time.time() - m["ts"] >= HAR)


def _javobsiz(thread: dict):
    """(lid id, username, javobsiz xabarlar eskidan yangiga) yoki None."""
    yangi = []
    xabarlar = list(thread["messages"])
    # Egasi faqat salom yozib, savolga javob bermagan bo'lsa, suhbatni bot davom ettiradi
    while xabarlar and _bizniki(xabarlar[0]) and _faqat_salom(xabarlar[0]):
        xabarlar.pop(0)
    salomli = len(xabarlar) < len(thread["messages"])
    for m in xabarlar:
        if _bizniki(m):
            break
        yangi.append(m)
    if not yangi or yangi[0]["ts"] < YANGI_DAN:
        return None
    f = yangi[0].get("from") or {}
    sid = str(f.get("id") or "")
    if not sid:
        return None
    msgs = [_webhook_shakli(m) for m in reversed(yangi)]
    if not any(x["attachments"] or re.search(r"\w", x["text"]) for x in msgs):
        return None  # faqat smaylik
    # Bot bu xabarni ko'rib chiqqan bo'lsa tarixda yozuvi bor (javob ketmay qolgani bundan mustasno)
    korilgan = db.q("SELECT 1 FROM history WHERE thread=? AND role='user' AND ts>=? LIMIT 1",
                    (f"dm:{sid}", yangi[0]["ts"] - 5))
    if korilgan and not db.kv_get(f"dm_ketmadi:{sid}"):
        return None
    return sid, f.get("username") or sid, msgs, yangi[0]["ts"], salomli


async def blok_ogoh():
    """Meta bloki haqida bitta tushunarli xabar, 3 soatda ko'pi bilan bir marta."""
    db.kv_set("direct_holat", "xato")  # ochilganda "Direct yana ochildi" xabari kelsin
    if time.time() - (db.kv_get("blok_ogoh_ts") or 0) < TAKROR:
        return
    db.kv_set("blok_ogoh_ts", time.time())
    await telegram.send(ig.BLOK)


async def _ulanish_xatosi(e: Exception):
    if ig.bloklangan(e):
        log.error("Meta ilovani bloklagan")
        await blok_ogoh()
        return
    yopiq = ig.direct_yopiq(e)
    n = (db.kv_get("direct_xato_soni") or 0) + 1
    db.kv_set("direct_xato_soni", n)
    log.error("Direct tekshiruvi xatosi (%d): %s", n, e if isinstance(e, ig.IGError) else type(e).__name__)
    if not yopiq and n < 3:
        return  # vaqtinchalik uzilish bo'lishi mumkin
    holat = "yopiq" if yopiq else "xato"
    if db.kv_get("direct_holat") == holat and time.time() - (db.kv_get("direct_ogoh_ts") or 0) < TAKROR:
        return
    db.kv_set("direct_holat", holat)
    db.kv_set("direct_ogoh_ts", time.time())
    await telegram.send(YOPIQ if yopiq else
                        "⚠️ Bot Direct'ni tekshira olmayapti (3 marta ketma-ket). Lidlar javobsiz qolayotgan "
                        "bo'lishi mumkin, Direct'ni qo'lda ham ko'ring va Claude'ga ayting.\n"
                        f"Xato: {e if isinstance(e, ig.IGError) else type(e).__name__}")


def _belgini_ol(threads: list[dict]):
    """Bir martalik: egasi "23:56 dan kim yozsa, videosiga qarab javob ber" dedi. Avval yozgan lidlarga qo'yilgan
    7 kunlik jimlik olinadi; undan keyin yozib, javobsiz qolganlari shu tekshiruvda javob oladi."""
    if db.kv_get("eski_belgi_olindi"):
        return
    db.q("DELETE FROM takeover WHERE until>?", (time.time() + 13 * 3600,))
    for t in threads:
        f = next((m.get("from") or {} for m in t["messages"] if not _bizniki(m)), {})
        if not f.get("id") or t["messages"][0]["ts"] < YANGI_DAN:
            continue
        if _bizniki(t["messages"][0]):
            if not db.was_sent_by_bot(t["messages"][0]["id"]):  # hozir xodim gaplashyapti
                db.set_takeover(f"dm:{f['id']}", config.OWNER_TAKEOVER_HOURS)
        elif db.kv_get("eski_suhbatlar_belgilandi") and min(m["ts"] for m in t["messages"]) < YANGI_DAN:
            db.kv_set(f"dm_ketmadi:{f['id']}", True)
    db.kv_set("eski_belgi_olindi", True)


async def tekshir(answer_dm, band):
    """Bitta tekshiruv. answer_dm(sender, msgs) javob yozadi; band(sender): hozir javob yozilyaptimi."""
    try:
        threads = await ig.recent_threads(time.time() - ROYXAT)
    except Exception as e:
        await _ulanish_xatosi(e)
        return
    _belgini_ol(threads)
    if db.kv_get("direct_holat") in ("yopiq", "xato"):
        await telegram.send("✅ Direct yana ochildi, bot xabarlarni ko'ryapti.")
    db.kv_set("direct_holat", "ok")
    db.kv_set("blok_ogoh_ts", 0)
    db.kv_set("direct_xato_soni", 0)
    if db.kv_get("paused") or ig.dry_run():
        return
    yangi, eski = [], []
    for t in threads:
        j = _javobsiz(t)
        if not j:
            continue
        sid, username, msgs, ts, salomli = j
        yosh = time.time() - ts
        if yosh < KUTISH or band(sid):
            continue
        if yosh <= OYNA:
            if db.first_time(f"qayta:{msgs[-1]['mid']}"):
                yangi.append((sid, username, msgs))
                if salomli:
                    db.q("DELETE FROM takeover WHERE thread=?", (f"dm:{sid}",))
        elif db.first_time(f"eski:{msgs[-1]['mid']}"):
            eski.append((username, msgs, ts))
    if eski:
        await telegram.send(
            "📋 24 soatdan oldin yozib, javobsiz qolgan lidlar. Instagram botga ularga yozishga ruxsat bermaydi, "
            "o'zingiz yozing:\n\n" + "\n".join(
                f"• @{u} ({datetime.fromtimestamp(ts, TZ):%d.%m %H:%M}): "
                f"{' '.join(m['text'] for m in msgs if m['text'])[:150] or '[video/rasm yuborgan]'}"
                for u, msgs, ts in eski))
    if yangi:
        await telegram.send(f"🔁 Javobsiz qolgan {len(yangi)} ta lid topildi, hozir javob yozyapman: "
                            + ", ".join(f"@{u}" for _, u, _ in yangi))
    for sid, _, msgs in yangi:
        if band(sid):
            continue
        for m in msgs:
            db.first_time(f"m:{m['mid']}")  # webhook kechikib kelsa, ikki marta javob bermaslik uchun
        db.kv_set(f"dm_ketmadi:{sid}", False)
        await answer_dm(sid, msgs)


def _vaqt(c: dict) -> float:
    return datetime.strptime(c["timestamp"], "%Y-%m-%dT%H:%M:%S%z").timestamp()


def _egasi(c: dict) -> dict:
    f = c.get("from") or {}
    return {"id": f.get("id"), "username": f.get("username") or c.get("username") or ""}


def _komment_korilgan(cid: str, username: str, media_id: str) -> bool:
    r = db.q("SELECT ts FROM seen WHERE key=?", (f"c:{cid}",))
    if not r:
        return False
    if (time.time() - r[0]["ts"] < 900 or (db.kv_get(f"komment_urinish:{cid}") or 0) >= 3
            or db.q("SELECT 1 FROM history WHERE thread IN (?,?) AND ts>=? LIMIT 1",
                    (f"c:{username}:{media_id}", f"c:{username}:{reklama.asl(media_id)}", r[0]["ts"]))):
        return True
    # javob yozilayotganda bot qayta ishga tushib, komment qolib ketgan
    db.q("DELETE FROM seen WHERE key=?", (f"c:{cid}",))
    return False


def _javobsiz_kommentlar(c: dict) -> list[dict]:
    """Komment va uning ostidagi javoblardan bizdan javob olmaganlari."""
    javoblar = (c.get("replies") or {}).get("data", [])
    # egasi ko'rinmasa bizniki deb olamiz: ikki marta javob yozgandan ko'ra shu xavfsiz
    biz = max((_vaqt(r) for r in javoblar
               if not _egasi(r)["username"] or _bizniki({"from": _egasi(r)})), default=0)
    out = []
    for x in [c] + javoblar:
        e = _egasi(x)
        if (_vaqt(x) < YANGI_DAN or x.get("hidden") or not e["username"] or _bizniki({"from": e}) or _vaqt(x) <= biz
                or not re.search(r"\w", re.sub(r"@[\w.]+", "", x.get("text") or ""))
                or _komment_korilgan(x["id"], e["username"], c["media_id"])):
            continue
        if KUTISH <= time.time() - _vaqt(x) <= ROYXAT:
            out.append({"id": x["id"], "text": x["text"], "from": e, "media": {"id": c["media_id"]}})
    return out


async def tekshir_komment(handle_comment):
    try:
        kommentlar = await ig.recent_comments()
    except Exception as e:
        if ig.bloklangan(e):
            db.kv_set("komment_holat", "xato")
            await blok_ogoh()
            return
        xato = str(e) if isinstance(e, ig.IGError) else type(e).__name__
        n = (db.kv_get("komment_xato_soni") or 0) + 1
        db.kv_set("komment_xato_soni", n)
        log.error("Komment tekshiruvi xatosi (%d): %s", n, xato)
        if n >= 3 and time.time() - (db.kv_get("komment_ogoh_ts") or 0) >= TAKROR:
            db.kv_set("komment_holat", "xato")
            db.kv_set("komment_ogoh_ts", time.time())
            await telegram.send("⚠️ Bot kommentlarni tekshira olmayapti (3 marta ketma-ket). Kommentlarni qo'lda "
                                f"ham ko'ring va Claude'ga ayting.\nXato: {xato}")
        return
    if db.kv_get("komment_holat") == "xato":
        await telegram.send("✅ Kommentlar yana ko'rinyapti.")
        db.kv_set("komment_ogoh_ts", 0)
    db.kv_set("komment_holat", "ok")
    db.kv_set("komment_xato_soni", 0)
    if db.kv_get("paused") or ig.dry_run():
        return
    topildi = [x for c in kommentlar for x in _javobsiz_kommentlar(c)]
    if topildi:
        await telegram.send(f"🔁 Javobsiz qolgan {len(topildi)} ta komment topildi, hozir javob yozyapman: "
                            + ", ".join(f"@{x['from']['username']}" for x in topildi))
    for x in topildi:
        await handle_comment(x, str(db.kv_get("own_id") or ""))


async def tekshir_reklama(handle_comment):
    """Reklama nusxalari ostidagi javobsiz kommentlar (ular oddiy postlar ro'yxatida ko'rinmaydi)."""
    hammasi, xatolar, topildi = reklama.nusxalar(), {}, {}
    for mid, nomi in hammasi.items():
        try:
            for c in await ig.post_comments(mid):
                for x in _javobsiz_kommentlar(c):
                    topildi.setdefault(x["id"], x)
        except Exception as e:
            xatolar[mid] = str(e) if isinstance(e, ig.IGError) else type(e).__name__
            log.error("Reklama kommentlari olinmadi (%s): %s", nomi, xatolar[mid])
    db.kv_set("reklama_holat", {"jami": len(hammasi), "ok": len(hammasi) - len(xatolar)})
    n = (db.kv_get("reklama_xato_soni") or 0) + 1 if xatolar else 0
    db.kv_set("reklama_xato_soni", n)
    if xatolar and any(ig.bloklangan(x) for x in xatolar.values()):
        await blok_ogoh()
    elif n >= 3 and time.time() - (db.kv_get("reklama_ogoh_ts") or 0) >= 86400:
        db.kv_set("reklama_ogoh_ts", time.time())
        await telegram.send("⚠️ Bot ba'zi reklamalar ostidagi kommentlarni tekshira olmayapti: "
                            + ", ".join(hammasi[m] for m in xatolar) + ". Ularni qo'lda ham ko'ring va shu xabarni "
                            "Claude'ga yuboring.\nXato: " + " | ".join(dict.fromkeys(xatolar.values())))
    if db.kv_get("paused") or ig.dry_run():
        return
    if topildi:
        await telegram.send(f"🔁 Reklama ostida javobsiz qolgan {len(topildi)} ta komment topildi, hozir javob yozyapman: "
                            + ", ".join(f"@{x['from']['username']}" for x in topildi.values()))
    for x in topildi.values():
        await handle_comment(x, str(db.kv_get("own_id") or ""))
    for r in reklama.ROYXAT:  # birinchi lid kutib qolmasin: video oldindan tahlil qilinadi
        if not db.get_media(r["post"]):
            await media.ensure_analyzed(r["post"], notify=False)


# 2026-12-23 04:33-04:41 (Toshkent): bot videolarni tushunmay, "videoni ko'rmayapman" deb yozgan javoblar.
XATO_OYNA = (1797982380, 1797982860)


async def _xatolarni_top(javoblar: list[str]) -> list[int]:
    raw = await brain._call(
        [{"role": "user", "content": "\n\n".join(f"[{i}] {t}" for i, t in enumerate(javoblar))}],
        "Do'konning Instagram kommentlariga yozgan javoblari raqamlangan. Faqat videoni ko'rmagani, qaysi video yoki "
        "undagi mahsulot qaysi ekanini bilmagani/aniqlay olmagani aytilgan javoblarning raqamlarini qaytar. "
        "Oddiy savol, rahmat yoki to'liq javoblarni kiritma.",
        "low", 1000, schema={"type": "object", "properties": {"raqamlar": {"type": "array", "items": {"type": "integer"}}},
                             "required": ["raqamlar"], "additionalProperties": False})
    return [i for i in json.loads(raw)["raqamlar"] if 0 <= i < len(javoblar)]


async def xato_javoblarni_tuzat():
    """Bir martalik: o'sha oynadagi xato javob o'rniga to'g'risini yozadi, keyin xatosini o'chiradi."""
    if db.kv_get("xato_javoblar_tuzatildi") or db.kv_get("paused") or ig.dry_run():
        return
    qatorlar = [dict(r) for r in db.q("SELECT * FROM leads WHERE channel='komment' AND ts BETWEEN ? AND ?", XATO_OYNA)]
    nomzod = []
    for c in await ig.recent_comments():
        javoblar = (c.get("replies") or {}).get("data", [])
        for r in javoblar:
            if not (_bizniki({"from": _egasi(r)}) and XATO_OYNA[0] <= _vaqt(r) <= XATO_OYNA[1]):
                continue
            lid = next((q for q in qatorlar if q["reply"].strip() == (r.get("text") or "").strip()), None)
            savol = lid and next((x for x in [c] + javoblar if _egasi(x)["username"] == lid["username"]
                                  and x.get("text") == lid["question"]), None)
            if savol and not db.kv_get(f"tuzatildi:{r['id']}"):
                nomzod.append((r, lid, savol, c["media_id"]))
    xato = await _xatolarni_top([n[0]["text"] for n in nomzod]) if nomzod else []
    ok, hisobot = 0, []
    for i in xato:
        r, lid, savol, media_id = nomzod[i]
        try:
            m = await media.ensure_analyzed(media_id, notify=False)
            res = await brain.make_reply("comment", lid["username"], lid["question"], m, [])
            yangi = res["reply"].strip()
            if res["skip"] or not yangi or await _xatolarni_top([yangi]):
                hisobot.append(f"⚠️ @{lid['username']}: yangi javob chiqmadi, qo'lda to'g'rilang")
                continue
            await ig.reply_comment(savol["id"], yangi)
            db.kv_set(f"tuzatildi:{r['id']}", True)
            db.q("UPDATE leads SET reply=? WHERE id=?", (yangi, lid["id"]))
            db.add_history(f"c:{lid['username']}:{media_id}", "assistant", yangi)
            try:
                await ig.delete_comment(r["id"])
                ok += 1
                hisobot.append(f"✅ @{lid['username']}: {yangi}")
            except Exception as e:
                log.error("Xato javob o'chmadi: %s", e)
                hisobot.append(f"⚠️ @{lid['username']}: to'g'ri javob yozildi, lekin eskisi o'chmadi, qo'lda o'chiring: "
                               f"{r['text'][:80]}")
        except Exception as e:
            log.error("Javob tuzatilmadi: %s", e if isinstance(e, ig.IGError) else type(e).__name__)
            hisobot.append(f"⚠️ @{lid['username']}: to'g'rilab bo'lmadi, qo'lda ko'ring")
    db.kv_set("xato_javoblar_tuzatildi", True)
    await telegram.send(f"🧹 Tekshirildi: {len(nomzod)} ta javob, xatosi {len(xato)} ta, to'g'rilandi {ok} ta.\n\n"
                        + "\n\n".join(hisobot))


async def forever(answer_dm, band, handle_comment):
    await asyncio.sleep(10)
    while True:
        for ish in (lambda: tekshir(answer_dm, band), xato_javoblarni_tuzat, lambda: tekshir_komment(handle_comment),
                    lambda: tekshir_reklama(handle_comment)):
            try:
                await ish()
            except Exception as e:
                log.exception("Nazorat xatosi: %s", type(e).__name__)
        await asyncio.sleep(HAR)
