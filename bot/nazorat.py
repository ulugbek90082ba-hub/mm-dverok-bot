"""Direct va komment nazorati: ulanish yopilib qolsa egasini ogohlantiradi, javobsiz qolgan lidlarni topadi."""
import asyncio
import logging
import re
import time
from datetime import datetime, timedelta, timezone

from . import db, ig, telegram

log = logging.getLogger("nazorat")
TZ = timezone(timedelta(hours=5))
HAR = 600                  # 10 daqiqa
KUTISH = 300               # yangi xabarga avval webhook orqali javob berilsin
OYNA = 23.5 * 3600         # Instagram 24 soatdan keyin yozishga ruxsat bermaydi
ROYXAT = 7 * 86400         # eskiroqlari: 7 kungacha, egasiga ro'yxat
TAKROR = 3 * 3600          # muammo davom etsa, qayta eslatish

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


def _javobsiz(thread: dict):
    """(lid id, username, javobsiz xabarlar eskidan yangiga) yoki None."""
    yangi = []
    for m in thread["messages"]:
        if _bizniki(m):
            break
        yangi.append(m)
    if not yangi:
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
    return sid, f.get("username") or sid, msgs, yangi[0]["ts"]


async def _ulanish_xatosi(e: Exception):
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


async def tekshir(answer_dm, band):
    """Bitta tekshiruv. answer_dm(sender, msgs) javob yozadi; band(sender): hozir javob yozilyaptimi."""
    try:
        threads = await ig.recent_threads(time.time() - ROYXAT)
    except Exception as e:
        await _ulanish_xatosi(e)
        return
    if db.kv_get("direct_holat") in ("yopiq", "xato"):
        await telegram.send("✅ Direct yana ochildi, bot xabarlarni ko'ryapti.")
    db.kv_set("direct_holat", "ok")
    db.kv_set("direct_xato_soni", 0)
    if db.kv_get("paused") or ig.dry_run():
        return
    yangi, eski = [], []
    for t in threads:
        j = _javobsiz(t)
        if not j:
            continue
        sid, username, msgs, ts = j
        yosh = time.time() - ts
        if yosh < KUTISH or band(sid):
            continue
        if yosh <= OYNA:
            if db.first_time(f"qayta:{msgs[-1]['mid']}"):
                yangi.append((sid, username, msgs))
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


def _javobsiz_kommentlar(c: dict) -> list[dict]:
    """Komment va uning ostidagi javoblardan bizdan javob olmaganlari."""
    javoblar = (c.get("replies") or {}).get("data", [])
    # egasi ko'rinmasa bizniki deb olamiz: ikki marta javob yozgandan ko'ra shu xavfsiz
    biz = max((_vaqt(r) for r in javoblar
               if not _egasi(r)["username"] or _bizniki({"from": _egasi(r)})), default=0)
    out = []
    for x in [c] + javoblar:
        e = _egasi(x)
        if (x.get("hidden") or not e["username"] or _bizniki({"from": e}) or _vaqt(x) <= biz
                or not re.search(r"\w", re.sub(r"@[\w.]+", "", x.get("text") or ""))
                or db.q("SELECT 1 FROM seen WHERE key=?", (f"c:{x['id']}",))):
            continue
        if KUTISH <= time.time() - _vaqt(x) <= ROYXAT:
            out.append({"id": x["id"], "text": x["text"], "from": e, "media": {"id": c["media_id"]}})
    return out


async def tekshir_komment(handle_comment):
    try:
        kommentlar = await ig.recent_comments()
    except Exception as e:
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


async def forever(answer_dm, band, handle_comment):
    await asyncio.sleep(60)
    while True:
        for ish in (lambda: tekshir(answer_dm, band), lambda: tekshir_komment(handle_comment)):
            try:
                await ish()
            except Exception as e:
                log.exception("Nazorat xatosi: %s", type(e).__name__)
        await asyncio.sleep(HAR)
